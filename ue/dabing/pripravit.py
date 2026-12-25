"""Zapojí dabing z ue/dabing do dat hry. Spouštět po Tools/sync_data.py, ze složky ue:

    .venv\\Scripts\\python dabing\\pripravit.py

- master/*.mp3 převede na WAV (mono, 16 bit) do Content/Data/voice/, odkud hra přehrává.
- Do kapitol v Content/Data/obsah doplní k replikám klíč "hlas". Učivo v obsah/ nemění.
- Karty výkladu převede také; klíč nahrávky je id karty, do JSON se nic nedoplňuje.

Když se text repliky od nahrání změnil, nahrávka se do hry nedostane a skript ji vypíše.
Repliky "problem" a "krok" nemají v JSON místo pro "hlas", klíč si hra musí složit v kódu (README.md).
"""
import argparse
import json
import re
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DABING = Path(__file__).resolve().parent
DATA = DABING.parent / "Content" / "Data"


def cisty(text):
    return " ".join(re.sub(r"</?b>", "", text).split())


def repliky(kapitola):
    """(sekce, index) -> (text, záznam v JSON, kam jde doplnit "hlas", nebo None)."""
    out = {}
    for sekce in ("uvod", "zaver"):
        for i, r in enumerate(kapitola.get(sekce) or []):
            out[sekce, i] = (r["text"], r)
    for m in kapitola.get("mise") or []:
        mid = m["id"]
        out[mid + "-problem", 0] = (m.get("problem", ""), None)
        for i, r in enumerate(m.get("rozhovor") or []):
            out[mid + "-rozhovor", i] = (r["text"], r)
        for i, s in enumerate(m.get("kroky") or []):
            out[mid + "-krok", i] = (f"{s['nazev']}. {s['hlaska']}", None)
        hotovo = m.get("dokonceno")
        if hotovo:
            if isinstance(hotovo, str):
                hotovo = [hotovo]
            m["dokonceno"] = [r if isinstance(r, dict) else {"kdo": "", "text": r} for r in hotovo]
            for i, r in enumerate(m["dokonceno"]):
                out[mid + "-dokonceno", i] = (r["text"], r)
    return out


def dopln_hlasy(katalog):
    """Doplní "hlas" do kapitol a vrátí (nahrávky se shodným textem, id se změněným textem)."""
    podle = {}
    for z in katalog:
        podle.setdefault(z["kapitola"], []).append(z)
    index = json.loads((DATA / "obsah" / "index.json").read_text(encoding="utf-8"))
    platne, zmenene, doplneno = [], [], 0
    for k in index["kapitoly"]:
        cesta = DATA / "obsah" / k["soubor"] if k.get("soubor") else None
        if cesta is None or not cesta.exists():
            continue
        kapitola = json.loads(cesta.read_text(encoding="utf-8"))
        mista = repliky(kapitola)
        for z in podle.get(k["id"], []):
            text, zaznam = mista.get((z["sekce"], z["index"]), (None, None))
            if text is None or cisty(text) != cisty(z["text"]):
                zmenene.append(z["id"])
                continue
            platne.append(z["id"])
            if zaznam is not None and not zaznam.get("hlas"):
                zaznam["hlas"] = z["id"]
                doplneno += 1
        cesta.write_text(json.dumps(kapitola, ensure_ascii=False, indent=1), encoding="utf-8")
    print("doplněno hlasů do kapitol:", doplneno)
    return platne, zmenene


def karty_ve_hre():
    """id karty -> text, jaký má hra teď (výklad v kapitolách a karty miniher)."""
    out = {}
    obsah = DATA / "obsah"
    index = json.loads((obsah / "index.json").read_text(encoding="utf-8"))
    for k in index["kapitoly"]:
        cesta = obsah / k["soubor"] if k.get("soubor") else None
        if cesta is not None and cesta.exists():
            for karta in json.loads(cesta.read_text(encoding="utf-8")).get("vyklad") or []:
                out[karta["id"]] = karta["text"]
    minihry = obsah / "minihry.json"
    if not minihry.exists():
        minihry = DABING.parent / "obsah" / "minihry.json"

    def projdi(o):
        if isinstance(o, dict):
            karta = o.get("karta")
            if isinstance(karta, dict):
                out[karta["id"]] = karta["text"]
            for v in o.values():
                projdi(v)
        elif isinstance(o, list):
            for v in o:
                projdi(v)

    if minihry.exists():
        projdi(json.loads(minihry.read_text(encoding="utf-8")))
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--rate", type=int, default=22050, help="vzorkovací kmitočet WAV (výchozí 22050)")
    rate = p.parse_args().rate
    katalog = json.loads((DABING / "katalog.json").read_text(encoding="utf-8"))
    platne, zmenene = dopln_hlasy(katalog["repliky"])
    ve_hre = karty_ve_hre()
    for z in katalog.get("karty", []):
        text = ve_hre.get(z["id"])
        # karta, která v datech hry ještě není, se převede; změněný text do hry nesmí
        (zmenene if text is not None and cisty(text) != cisty(z["text"]) else platne).append(z["id"])
    try:
        import imageio_ffmpeg

        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        ffmpeg = shutil.which("ffmpeg")
    voice = DATA / "voice"
    voice.mkdir(parents=True, exist_ok=True)
    for i in zmenene:
        (voice / f"{i}.wav").unlink(missing_ok=True)

    def preved(i):
        src, dst = DABING / "master" / f"{i}.mp3", voice / f"{i}.wav"
        if dst.exists() and dst.stat().st_mtime >= src.stat().st_mtime:
            return 0
        subprocess.run([ffmpeg, "-v", "error", "-y", "-i", str(src), "-ac", "1", "-ar", str(rate),
                        "-c:a", "pcm_s16le", "-map_metadata", "-1", str(dst)], check=True)
        return 1

    with ThreadPoolExecutor(8) as pool:
        print("převedeno WAV:", sum(pool.map(preved, platne)), "z", len(platne))
    if zmenene:
        print(f"POZOR: u {len(zmenene)} replik a karet se změnil text, znovu nahrát:", ", ".join(zmenene[:50]))


if __name__ == "__main__":
    main()
