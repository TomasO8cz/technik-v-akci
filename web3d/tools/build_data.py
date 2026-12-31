#!/usr/bin/env python3
"""MHD, učivo, zastávky a média -> _build/{mhd,obsah,zast,media}.bin (vše gzip).

Data ostatních vláken se jen čtou v jejich formátech (viz spolecne.VETVE).
"""
import gzip
import io
import zipfile
import json
import math
import os
import subprocess
import sys
import tempfile

import numpy as np
from pyproj import Transformer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from spolecne import BUILD, E0, N0, git, git_bytes, git_ls, git_text  # noqa: E402
import dabing  # noqa: E402
import koleje_trasy  # noqa: E402

TR = Transformer.from_crs("EPSG:4326", "EPSG:5514", always_xy=True)


def lokal(lat, lon):
    E, N = TR.transform(lon, lat)
    return round(E - E0, 1), round(N0 - N, 1)


def gz(jmeno, obj):
    b = obj if isinstance(obj, bytes) else json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode()
    z = gzip.compress(b, 9, mtime=0)
    open(os.path.join(BUILD, jmeno), "wb").write(z)
    print(f"{jmeno}: {len(z) / 1e6:.2f} MB ({len(b) / 1e6:.2f} MB)")


# ------------------------------------------------------------------ koleje a MHD
DOPRAVA = "origin/claude/project-thread-1xmxfo"
SMERY = {"vlevo": 0, "rovne": 1, "vpravo": 2}


class Vysky:
    """Výška koleje: terén z build_map (s náspy a podjezdy) a mostovky tramvajových mostů."""

    def __init__(self):
        d = np.load(os.path.join(BUILD, "teren.npz"))
        self.g, self.x0, self.z0 = d["g"], float(d["x0"]), float(d["z0"])
        m = d["mosty"]
        husto = []
        for a, b in zip(m[:-1], m[1:]):
            L = math.dist(a[:2], b[:2])
            if L < 25:
                for f in np.arange(0, 1, 2.0 / max(L, 2.0)):
                    husto.append(a + (b - a) * f)
        self.m = np.array(husto) if husto else m

    def teren(self, x, z):
        x, z = (x - self.x0) / 10.0, (z - self.z0) / 10.0
        c = np.clip(np.floor(x).astype(int), 0, self.g.shape[1] - 2)
        r = np.clip(np.floor(z).astype(int), 0, self.g.shape[0] - 2)
        fx, fz = x - c, z - r
        g = self.g
        return ((g[r, c] * (1 - fx) + g[r, c + 1] * fx) * (1 - fz)
                + (g[r + 1, c] * (1 - fx) + g[r + 1, c + 1] * fx) * fz)

    def kolej(self, pts, most):
        h = self.teren(pts[:, 0], pts[:, 1])
        if most and len(self.m):
            for i, p in enumerate(pts):
                d = (self.m[:, 0] - p[0]) ** 2 + (self.m[:, 1] - p[1]) ** 2
                j = int(np.argmin(d))
                if d[j] < 36:
                    h[i] = self.m[j, 2]
        return h


def delta(q):
    return np.diff(np.vstack([np.zeros((1, q.shape[1]), int), q]), axis=0).ravel().tolist()


def koleje():
    d = json.loads(git(["show", DOPRAVA + ":ue/doprava/koleje.json"]))
    vysky = Vysky()
    hrany = []
    for k in d["koleje"]:
        pts = np.array(k["body"], float).reshape(-1, 2) / 100
        h = vysky.kolej(pts, k.get("most"))
        q = np.round(np.column_stack([pts[:, 0] * 10, pts[:, 1] * 10, h * 20])).astype(int)
        hrany.append([k["smer"], (1 if k.get("most") else 0) | (2 if k.get("tunel") else 0), k.get("v", 50),
                      [a * 2 + o for a, o in k.get("dal_a", [])], [a * 2 + o for a, o in k.get("dal_b", [])], delta(q)])
    vyh = [[v["z"]["kolej"] * 2 + v["z"]["obracene"],
            [[m["kolej"] * 2 + m["obracene"], SMERY.get(m["smer"], 1)] for m in v["moznosti"]],
            v.get("vychozi", 0), str(v.get("cislo", ""))] for v in d["vyhybky"]]
    trasy = [[round(t["zacatek"] / 100, 1), [a * 2 + o for a, o in t["koleje"]], [round(x / 100, 1) for x in t["s"]],
              t.get("zastavky")] for t in d["trasy"]]
    vzory = {v["vzor"]: v["trasa"] for v in d["vzory"]}
    return {"h": hrany, "vyh": vyh, "trasy": trasy}, vzory


def mhd():
    d = json.loads(git_text("dpmb", "ue/dpmb/dpmb.json"))
    m = lambda cm: round(cm / 100, 1)
    kol, kvzory = koleje()
    trasy = []
    for t in d["trasy"]:
        b = np.array(t["body"], float).reshape(-1, 2)
        r = {"p": delta(np.round(b / 10).astype(int))}            # po 10 cm, jako rozdíly
        if t.get("skryte"):
            r["skryte"] = [[m(a), m(b2)] for a, b2 in t["skryte"]]
        trasy.append(r)
    vzory = []
    ok = chyba = 0
    for i, v in enumerate(d["vzory"]):
        rec = [v["linka"], v["trasa"], v["cil"], v["zastavky"], v["cas"], [m(x) for x in v["vzdalenost"]]]
        if d["linky"][v["linka"]]["typ"] == "tram":
            t = kol["trasy"][kvzory[i]] if i in kvzory else None
            if t and len(t[2]) == len(v["zastavky"]):
                rec.append(kvzory[i])
                rec[5] = [round(t[0] + x, 1) for x in t[2]]
                ok += 1
            else:
                chyba += 1
        vzory.append(rec)
    print(f"tramvajové vzory na kolejích: {ok}, mimo: {chyba}")
    koleje_trasy.oprav(kol, vzory, d)
    jizdy = {}
    for den, js in d["jizdy"].items():
        js = sorted(js, key=lambda j: j[1])
        out, ps = [], 0
        for vzor, start in js:
            out += [vzor, start - ps]
            ps = start
        jizdy[den] = out
    gz("mhd.bin", {
        "zdroj": d["zdroj"], "stazeno": d["stazeno"],
        "zastavky": [[z["nazev"], m(z["x"]), m(z["y"])] for z in d["zastavky"]],
        "linky": [[l["cislo"], l["typ"], l["barva"], 1 if l.get("nocni") else 0] for l in d["linky"]],
        "trasy": trasy, "vzory": vzory, "jizdy": jizdy, "koleje": kol,
    })


def obsah():
    index = json.loads(git_text("obsah", "ue/obsah/index.json"))
    kapitoly = []
    for k in sorted(index["kapitoly"], key=lambda k: k["poradi"]):
        d = json.loads(git_text("obsah", "ue/obsah/" + k["soubor"]))
        d["poradi"] = k["poradi"]
        d["blok"] = k.get("blok", "")
        d.setdefault("popis", k.get("popis", ""))
        for mise in d["mise"]:
            mi = mise.get("misto", {})
            if "lat" in mi:
                mi["x"], mi["z"] = lokal(mi["lat"], mi["lon"])
        kapitoly.append(d)
    minihry = json.loads(git_text("obsah", "ue/obsah/minihry.json"))
    dabing.pripoj(kapitoly, minihry)
    gz("obsah.bin", {"hra": index.get("hra"), "kapitoly": kapitoly, "minihry": minihry})


def zapisnik():
    """Studijní zápisy kapitol (ue/obsah/zapisnik): text a obrázky do hry, PDF a Word ke stažení. Bez řešení otázek."""
    from PIL import Image
    data, kapitoly, obrazky = bytearray(), {}, {}

    def pridej(b):                      # zarovnání na 3 bajty, ať jde z base64 vyříznout jen jeden soubor
        off = len(data)
        data.extend(b)
        data.extend(b"\0" * (-len(data) % 3))
        return [off, len(b)]

    def cti(cesta):
        return git_bytes("obsah", "ue/obsah/zapisnik/" + cesta)

    def mensi_docx(b):                  # schémata jsou plošné kresby: paleta 256 barev je okem k nerozeznání
        src, ven = zipfile.ZipFile(io.BytesIO(b)), io.BytesIO()
        with zipfile.ZipFile(ven, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as cil:
            for info in src.infolist():
                d = src.read(info.filename)
                if info.filename.endswith(".png"):
                    buf = io.BytesIO()
                    Image.open(io.BytesIO(d)).convert("RGB").quantize(256, dither=Image.Dither.NONE).save(buf, "PNG", optimize=True)
                    d = min(d, buf.getvalue(), key=len)
                cil.writestr(info.filename, d)
        return ven.getvalue()

    for cesta in git_ls("obsah", "ue/obsah/zapisnik"):
        jmeno = os.path.basename(cesta)
        if not jmeno.endswith(".json") or jmeno == "index.json":
            continue
        z = json.loads(cti(jmeno))
        for t in z["temata"]:
            o = t.get("obrazek", {}).get("soubor")
            if o and o not in obrazky:
                buf = io.BytesIO()
                Image.open(io.BytesIO(cti(o))).convert("RGB").save(buf, "WEBP", quality=82, method=6)
                obrazky[o] = pridej(buf.getvalue())
        for q in z.get("otazky", []):
            q.pop("spravna", None)
            q.pop("vysvetleni", None)
        kapitoly[z["id"]] = {"text": pridej(json.dumps(z, ensure_ascii=False, separators=(",", ":")).encode()),
                             "pdf": pridej(cti(z["pdf"])), "docx": pridej(mensi_docx(cti(z["docx"])))}
    open(os.path.join(BUILD, "zapis.bin"), "wb").write(bytes(data))
    open(os.path.join(BUILD, "zapis.json"), "w", encoding="utf-8").write(json.dumps({"kapitoly": kapitoly, "obrazky": obrazky}))
    print(f"zápisník: {len(kapitoly)} kapitol, {len(obrazky)} obrázků, {len(data) / 1e6:.2f} MB")


def zast():
    try:
        z = json.loads(git_text("zastavky", "ue/zastavky/zastavky.geojson"))
        mob = json.loads(git_text("zastavky", "ue/zastavky/mobiliar.geojson"))
        nas = json.loads(git_text("zastavky", "ue/zastavky/nastupiste.geojson"))
    except subprocess.CalledProcessError:
        gz("zast.bin", {"stanoviste": [], "mobiliar": [], "nastupiste": [], "modely": []})
        return
    loc = lambda c: (round(c[0] - E0, 2), round(N0 - c[1], 2))
    stan = []
    for f in z["features"]:
        p = f["properties"]
        x, zz = loc(f["geometry"]["coordinates"])
        stan.append([p["zastavka"], x, zz, p.get("smer_ue", 0), {"chodnik": 0, "z_vozovky": 1, "ostruvek": 2}.get(p.get("typ"), 0)])
    modely = sorted({f["properties"]["model"] for f in mob["features"]})
    mb = []
    for f in mob["features"]:
        p = f["properties"]
        x, zz = loc(f["geometry"]["coordinates"])
        mb.append([modely.index(p["model"]), x, zz, p.get("yaw_ue", 0), p.get("zastavka", -1), p.get("delka_m", 0)])
    np_ = []
    for f in nas["features"]:
        g = f["geometry"]
        if g["type"] == "Polygon":
            np_.append([1, [loc(c) for c in g["coordinates"][0]]])
        elif g["type"] == "LineString":
            np_.append([0, [loc(c) for c in g["coordinates"]]])
    gz("zast.bin", {"stanoviste": stan, "mobiliar": mb, "modely": modely, "nastupiste": np_})


def media(obsah_b):
    """Dabing kapitoly Topologie a obě cut scény z webové verze, zmenšené."""
    kapitoly = json.loads(gzip.decompress(obsah_b))["kapitoly"]
    klice = set()

    def projdi(o):
        if isinstance(o, dict):
            if isinstance(o.get("hlas"), str):
                klice.add(o["hlas"])
            for v in o.values():
                projdi(v)
        elif isinstance(o, list):
            for v in o:
                projdi(v)

    projdi(kapitoly)
    cache = os.path.join(BUILD, "media")
    os.makedirs(cache, exist_ok=True)
    soubory = set(git(["ls-tree", "-r", "--name-only", "origin/main", "--", "v2/hra/voice", "v2/hra/video"]).decode().split())
    out = []
    blob = bytearray()

    def pridej(jmeno, mime, data):
        out.append({"jmeno": jmeno, "mime": mime, "off": len(blob), "len": len(data)})
        blob.extend(data)

    def preved(src, cil, args):
        p = os.path.join(cache, cil)
        if not os.path.exists(p):
            with tempfile.NamedTemporaryFile(suffix=os.path.splitext(src)[1], delete=False) as t:
                t.write(git(["show", "origin/main:" + src]))
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", t.name] + args + [p], check=True)
            os.unlink(t.name)
        return open(p, "rb").read()

    chybi = 0
    for k in sorted(klice):
        src = f"v2/hra/voice/{k}.mp3"
        if src not in soubory:
            chybi += 1
            continue
        pridej("hlas/" + k, "audio/mpeg", preved(src, f"{k}.mp3", ["-ac", "1", "-ar", "22050", "-b:a", "32k"]))
    for v in ("alarm", "finale"):
        src = f"v2/hra/video/{v}.mp4"
        if src in soubory:
            pridej("video/" + v, "video/mp4", preved(src, f"{v}.mp4", [
                "-vf", "scale=480:-2,fps=24", "-c:v", "libx264", "-crf", "32", "-preset", "slow", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-ac", "1", "-b:a", "48k", "-movflags", "+faststart"]))
    hl = json.dumps(out).encode()
    vse = len(hl).to_bytes(4, "little") + hl + bytes(blob)
    open(os.path.join(BUILD, "media.bin"), "wb").write(vse)       # už je komprimované
    print(f"media.bin: {len(vse) / 1e6:.2f} MB, hlasů {len(klice) - chybi}, bez nahrávky {chybi}")


def film():
    """Čekací smyčka k načítání (před ní běží film k Židenicím)."""
    velikost = 0
    for zdroj, cil in (("uvod_smycka.mp4", "film_smycka.mp4"),):
        b = git_bytes("film", "ue/film/web/" + zdroj)
        open(os.path.join(BUILD, cil), "wb").write(b)
        velikost += len(b)
    print(f"film: {velikost / 1e6:.2f} MB")


def filmy_kapitol():
    """Filmové úvody kapitol (kdo je hotový, ten je ve hře; ostatní mají dál rozhovor) a vzhled zákazníků z filmů."""
    data, filmy = bytearray(), {}

    def pridej(b):                      # zarovnání na 3 bajty, ať jde z base64 vyříznout jen jeden film
        off = len(data)
        data.extend(b)
        data.extend(b"\0" * (-len(data) % 3))
        return [off, len(b)]

    for cesta in git_ls("film", "ue/film/web/kapitoly"):
        if not cesta.endswith(".mp4"):
            continue
        popis = json.loads(git_text("film", cesta[:-4] + ".json"))
        filmy[os.path.basename(cesta)[:-4]] = {
            "film": pridej(git_bytes("film", cesta)), "obrazek": pridej(git_bytes("film", cesta[:-4] + ".jpg")),
            "titulky": popis["titulky"], "hlas": [h["id"] for h in popis.get("hlas", [])]}
    klienti = json.loads(git_text("film", "ue/film/klienti.json"))["klienti"]
    open(os.path.join(BUILD, "filmy.bin"), "wb").write(bytes(data))
    open(os.path.join(BUILD, "filmy.json"), "w", encoding="utf-8").write(json.dumps({"filmy": filmy, "klienti": klienti}, ensure_ascii=False))
    print(f"filmy kapitol: {len(filmy)}, {len(data) / 1e6:.2f} MB")


def main():
    os.makedirs(BUILD, exist_ok=True)
    film()
    filmy_kapitol()
    mhd()
    obsah()
    zapisnik()
    zast()
    media(open(os.path.join(BUILD, "obsah.bin"), "rb").read())


if __name__ == "__main__":
    main()
