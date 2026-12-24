#!/usr/bin/env python3
"""MHD, učivo, zastávky a média -> _build/{mhd,obsah,zast,media}.bin (vše gzip).

Data ostatních vláken se jen čtou v jejich formátech (viz spolecne.VETVE).
"""
import collections
import gzip
import heapq
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np
from pyproj import Transformer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from spolecne import BUILD, E0, N0, RAW, REPO, git, git_text  # noqa: E402

TR = Transformer.from_crs("EPSG:4326", "EPSG:5514", always_xy=True)


def lokal(lat, lon):
    E, N = TR.transform(lon, lat)
    return round(E - E0, 1), round(N0 - N, 1)


def gz(jmeno, obj):
    b = obj if isinstance(obj, bytes) else json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode()
    z = gzip.compress(b, 9, mtime=0)
    open(os.path.join(BUILD, jmeno), "wb").write(z)
    print(f"{jmeno}: {len(z) / 1e6:.2f} MB ({len(b) / 1e6:.2f} MB)")


# ------------------------------------------------------------------ kolejová síť
class Koleje:
    """Tramvajová síť z OSM: uzly (výhybky a konce) a hrany se směrem jízdy."""

    def __init__(self):
        import osmium
        ways = []
        stupen = collections.Counter()
        fp = osmium.FileProcessor(os.path.join(RAW, "brno.osm.pbf")).with_locations()
        for o in fp:
            if not o.is_way() or o.tags.get("railway") != "tram":
                continue
            try:
                ll = [(n.ref, n.location.lat, n.location.lon) for n in o.nodes]
            except osmium.InvalidLocationError:
                continue
            ow = o.tags.get("oneway")
            smer = 1 if ow == "yes" else -1 if ow == "-1" else 0
            if smer == -1:
                ll.reverse()
                smer = 1
            ways.append((ll, smer))
        for ll, _ in ways:
            for i, n in enumerate(ll):
                stupen[n[0]] += 2 if 0 < i < len(ll) - 1 else 1
                if i in (0, len(ll) - 1):
                    stupen[n[0]] += 1
        self.uzly, idx = [], {}
        self.hrany = []                    # (a, b, body[n,2], oneway)

        def uzel(n):
            if n[0] not in idx:
                idx[n[0]] = len(self.uzly)
                self.uzly.append(lokal(n[1], n[2]))
            return idx[n[0]]

        for ll, smer in ways:
            i0 = 0
            for i in range(1, len(ll)):
                if stupen[ll[i][0]] > 2 or i == len(ll) - 1:
                    pts = np.array([lokal(n[1], n[2]) for n in ll[i0:i + 1]])
                    self.hrany.append((uzel(ll[i0]), uzel(ll[i]), pts, smer))
                    i0 = i
        self.delky = [float(np.hypot(*np.diff(h[2], axis=0).T).sum()) for h in self.hrany]
        self.z_uzlu = collections.defaultdict(list)   # uzel -> [(hrana, dopředu)]
        for i, (a, b, _, smer) in enumerate(self.hrany):
            self.z_uzlu[a].append((i, True))
            self.z_uzlu[b].append((i, False))
        # úsečky pro hledání nejbližšího místa
        seg = []
        for i, (_, _, pts, _) in enumerate(self.hrany):
            d = 0.0
            for k in range(len(pts) - 1):
                L = float(np.linalg.norm(pts[k + 1] - pts[k]))
                if L > 1e-6:
                    seg.append((i, d, pts[k], pts[k + 1], L))
                    d += L
        self.seg = seg
        self.a = np.array([s[2] for s in seg])
        self.d = np.array([s[3] - s[2] for s in seg])
        self.L = np.array([s[4] for s in seg])
        print(f"koleje: {len(self.uzly)} uzlů, {len(self.hrany)} hran, {sum(self.delky) / 1000:.0f} km")

    def smer_tecna(self, hrana, dopredu, na_konci):
        pts = self.hrany[hrana][2]
        if not dopredu:
            pts = pts[::-1]
        v = pts[-1] - pts[-2] if na_konci else pts[1] - pts[0]
        n = np.linalg.norm(v)
        return v / n if n else np.array([1.0, 0.0])

    def kandidati(self, p, smer, maxd=30.0):
        """Místa na síti blízko bodu p jízdou ve směru smer: [(cena, hrana, dopředu, poloha po hraně)]."""
        w = p - self.a
        t = np.clip((w * self.d).sum(1) / (self.L ** 2), 0, 1)
        q = self.a + self.d * t[:, None]
        dist = np.hypot(*(p - q).T)
        out = []
        nej = {}
        for k in np.nonzero(dist < maxd)[0]:
            i, d0, a, b, L = self.seg[k]
            u = (b - a) / L
            kos = float(u @ smer)
            oneway = self.hrany[i][3]
            for dopredu in (True, False):
                c = kos if dopredu else -kos
                if c < 0.5 or (oneway and not dopredu):
                    continue
                s = d0 + t[k] * L
                if not dopredu:
                    s = self.delky[i] - s
                cena = float(dist[k]) + (1 - c) * 8
                # vpravo ve směru jízdy je správná kolej (souřadnice x východ, z jih)
                vpravo = np.array([-smer[1], smer[0]])
                cena -= float(np.clip((q[k] - p) @ vpravo, -3, 3)) * 0.6
                key = (int(i), dopredu)
                if key not in nej or cena < nej[key][0]:
                    nej[key] = (cena, int(i), dopredu, float(s))
        return sorted(nej.values())[:6]

    def cesta(self, start, cile, limit, volne=False):
        """Nejkratší jízda bez couvání od místa start k některému z cílů."""
        _, h0, d0, s0 = start
        cil = {(h, d): (s, cena) for cena, h, d, s in cile}
        nejlepsi = None
        if (h0, d0) in cil and cil[(h0, d0)][0] >= s0 - 0.5:
            nejlepsi = (cil[(h0, d0)][0] - s0 + cil[(h0, d0)][1] * 3, [(h0, d0)], cil[(h0, d0)][0])
        fronta = [(self.delky[h0] - s0, 0, h0, d0, ((h0, d0),))]
        videno = {}
        n = 0
        while fronta:
            dist, _, h, dopredu, cesta = heapq.heappop(fronta)
            if dist > limit or (nejlepsi and dist > nejlepsi[0]):
                break
            a, b = self.hrany[h][0], self.hrany[h][1]
            u = b if dopredu else a
            t1 = self.smer_tecna(h, dopredu, True)
            for h2, d2 in self.z_uzlu[u]:
                if h2 == h or (self.hrany[h2][3] and not d2 and not volne):
                    continue
                if float(t1 @ self.smer_tecna(h2, d2, False)) < (-0.2 if volne else 0.35):
                    continue
                if (h2, d2) in cil:
                    s, cena = cil[(h2, d2)]
                    skore = dist + s + cena * 3
                    if nejlepsi is None or skore < nejlepsi[0]:
                        nejlepsi = (skore, list(cesta) + [(h2, d2)], s)
                nd = dist + self.delky[h2]
                if videno.get((h2, d2), 1e18) > nd:
                    videno[(h2, d2)] = nd
                    n += 1
                    heapq.heappush(fronta, (nd, n, h2, d2, cesta + ((h2, d2),)))
        return nejlepsi

    def body_useku(self, hrana, dopredu, od, do):
        pts = self.hrany[hrana][2]
        if not dopredu:
            pts = pts[::-1]
        d = np.r_[0, np.cumsum(np.hypot(*np.diff(pts, axis=0).T))]
        od, do = max(0.0, od), min(float(d[-1]), do)
        out = [np.array([np.interp(od, d, pts[:, 0]), np.interp(od, d, pts[:, 1])])]
        out += [pts[k] for k in range(len(pts)) if od + 0.05 < d[k] < do - 0.05]
        out.append(np.array([np.interp(do, d, pts[:, 0]), np.interp(do, d, pts[:, 1])]))
        return out


def po_trase(body, d, s):
    return np.array([np.interp(s, d, body[:, 0]), np.interp(s, d, body[:, 1])])


def prilep_trasu(kol, body, vzdalenost):
    """Přenese tramvajovou trasu na koleje: (nové body, nové vzdálenosti zastávek) nebo None."""
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(body, axis=0).T))]
    kand = []
    for s in vzdalenost:
        s = min(s, d[-1])
        v = po_trase(body, d, min(d[-1], s + 8)) - po_trase(body, d, max(0, s - 8))
        v = v / (np.linalg.norm(v) or 1)
        k = kol.kandidati(po_trase(body, d, s), v) or kol.kandidati(po_trase(body, d, s), v, 80)
        kand.append(k)
    if any(not k for k in kand):
        return None
    out, zast = [], [0.0]
    cur = kand[0][0]
    delka = 0.0
    for i in range(1, len(vzdalenost)):
        primo = vzdalenost[i] - vzdalenost[i - 1]
        r = kol.cesta(cur, kand[i], primo * 1.6 + 250)
        if r is None and i == 1:
            for alt in kand[0][1:]:
                r = kol.cesta(alt, kand[i], primo * 1.6 + 250)
                if r:
                    cur = alt
                    break
        if r is None:
            # místa, kde OSM značí jen obvyklý směr nebo má ostrý lom
            r = kol.cesta(cur, kand[i], primo * 1.6 + 400, volne=True)
        if r is None:
            return None
        _, hrany, s1 = r
        useky = []
        for j, (h, dopredu) in enumerate(hrany):
            od = cur[3] if j == 0 else 0.0
            do = s1 if j == len(hrany) - 1 else kol.delky[h]
            useky += kol.body_useku(h, dopredu, od, do)
        for p in useky:
            if out and np.linalg.norm(p - out[-1]) < 0.05:
                continue
            if out:
                delka += float(np.linalg.norm(p - out[-1]))
            out.append(p)
        zast.append(delka)
        h, dopredu = hrany[-1]
        cur = (0, h, dopredu, s1)
    return np.array(out), zast


def mhd():
    d = json.loads(git_text("dpmb", "ue/dpmb/dpmb.json"))
    kol = Koleje()
    m = lambda cm: round(cm / 100, 1)
    trasy = []
    for t in d["trasy"]:
        b = t["body"]
        out, px, pz = [], 0, 0
        for i in range(0, len(b), 2):
            x, z = round(b[i] / 10), round(b[i + 1] / 10)   # po 10 cm, jako rozdíly
            out += [x - px, z - pz]
            px, pz = x, z
        r = {"p": out}
        if t.get("skryte"):
            r["skryte"] = [[m(a), m(b2)] for a, b2 in t["skryte"]]
        trasy.append(r)
    vzory = [[v["linka"], v["trasa"], v["cil"], v["zastavky"], v["cas"], [m(x) for x in v["vzdalenost"]]] for v in d["vzory"]]
    # tramvaje přesně po kolejích
    prilepene, ok, chyba = {}, 0, 0
    for i, v in enumerate(vzory):
        linka, trasa, _, zast, _, vzd = v
        if d["linky"][linka]["typ"] != "tram":
            continue
        klic = (trasa, tuple(zast))
        if klic not in prilepene:
            body = np.array(d["trasy"][trasa]["body"], float).reshape(-1, 2) / 100
            r = prilep_trasu(kol, body, vzd)
            if r is None:
                prilepene[klic] = None
            else:
                pts, zs = r
                q = np.round(pts * 10).astype(int)
                rozd = np.diff(np.vstack([[0, 0], q]), axis=0)
                trasy.append({"p": rozd.ravel().tolist(), "koleje": 1})
                prilepene[klic] = (len(trasy) - 1, [round(x, 1) for x in zs])
        if prilepene[klic]:
            v[1], v[5] = prilepene[klic]
            ok += 1
        else:
            chyba += 1
    print(f"tramvajové vzory na kolejích: {ok}, mimo: {chyba}")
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
        "trasy": trasy, "vzory": vzory, "jizdy": jizdy,
        "koleje": {"uzly": [[round(x, 1), round(z, 1)] for x, z in kol.uzly],
                   "hrany": [[a, b, smer, [round(float(c), 1) for p in pts[1:-1] for c in p]] for a, b, pts, smer in kol.hrany]},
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
    gz("obsah.bin", {"hra": index.get("hra"), "kapitoly": kapitoly})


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


def main():
    os.makedirs(BUILD, exist_ok=True)
    mhd()
    obsah()
    zast()
    media(open(os.path.join(BUILD, "obsah.bin"), "rb").read())


if __name__ == "__main__":
    main()
