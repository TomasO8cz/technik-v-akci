"""Poskládá data od jednotlivých vláken do Content/Data (hra čte jen odtud).

Spuštění:  .venv\\Scripts\\python Tools\\sync_data.py
"""
import json
import shutil
import struct
import sys
import subprocess
from pathlib import Path

UE = Path(__file__).resolve().parent.parent
REPO = UE.parent
DATA = UE / "Content" / "Data"
# kapitoly s vyšším pořadím zůstanou ve hře zamčené (neprošly zkouškou)
POSLEDNI_OVERENA = 29


def copy(src: Path, dst: Path):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def obsah():
    out = DATA / "obsah"
    shutil.rmtree(out, ignore_errors=True)
    index = json.loads((UE / "obsah" / "index.json").read_text(encoding="utf-8"))
    hotove = 0
    for k in index["kapitoly"]:
        if k.get("poradi", 0) > POSLEDNI_OVERENA:
            k["stav"], k["soubor"] = "osnova", ""
        elif k.get("stav") != "osnova" and k.get("soubor"):
            copy(UE / "obsah" / k["soubor"], out / k["soubor"])
            hotove += 1
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    # zápisník jako materiál k výuce: text pro hru a hotové PDF a Word k uložení
    for f in (UE / "obsah" / "zapisnik").iterdir():
        if f.suffix in (".json", ".pdf", ".docx"):
            copy(f, out / "zapisnik" / f.name)
    for f in (UE / "obsah" / "zapisnik" / "obrazky").glob("*.png"):
        copy(f, out / "zapisnik" / "obrazky" / f.name)
    print("kapitol s učivem:", hotove)


def katalogy():
    copy(UE / "dpmb" / "dpmb.json", DATA / "dpmb" / "dpmb.json")
    copy(UE / "postavy" / "katalog.json", DATA / "postavy" / "katalog.json")
    copy(UE / "vozy" / "katalog.json", DATA / "vozy" / "katalog.json")
    copy(UE / "vozy" / "linky.json", DATA / "vozy" / "linky.json")
    copy(UE / "vozy" / "pohyb.json", DATA / "vozy" / "pohyb.json")
    copy(UE / "doprava" / "koleje.json", DATA / "doprava" / "koleje.json")
    copy(UE / "auta" / "katalog.json", DATA / "auta" / "katalog.json")
    copy(UE / "doprava" / "znacky.json", DATA / "doprava" / "znacky.json")
    copy(UE / "doprava" / "semafory.json", DATA / "doprava" / "semafory.json")
    copy(UE / "doprava" / "modely" / "katalog.json", DATA / "doprava" / "znacky_katalog.json")


def silnice():
    """Síť pro auta (jednosměrky, pruhy, odbočení, rychlosti) jako malý binární soubor pro hru."""
    useky = json.loads((UE / "doprava" / "sit.json").read_text(encoding="utf-8"))["useky"]
    smery = {"rovne": 0, "vlevo": 1, "vpravo": 2, "otocit": 3}
    out = bytearray(b"TVAS" + struct.pack("<II", 1, len(useky)))
    for u in useky:
        priznaky = (bool(u.get("tunel")) * 1 | bool(u.get("jen_cil")) * 2 | bool(u.get("uzka")) * 4
                    | (u.get("sit", 3) & 3) * 8 | bool(u.get("most")) * 32)
        limit = int(u.get("limit", u["v"]))
        out += struct.pack("<f6BH", u["sirka"], u["vpred"], u["vzad"], limit,
                           int(u.get("limit_zpet", limit)), priznaky, int(u["v"]), len(u["body"]) // 2)
        out += struct.pack("<%df" % len(u["body"]), *u["body"])
        for klic in ("dal_b", "dal_a"):
            dal = u.get(klic, [])[:255]
            out += struct.pack("<B", len(dal))
            for d in dal:
                out += struct.pack("<iBB", d[0], int(d[1]), smery.get(d[2], 0))
    (DATA / "map").mkdir(parents=True, exist_ok=True)
    (DATA / "map" / "sit.bin").write_bytes(out)
    print("úseků silnic:", len(useky))


def provoz():
    """Řízení křižovatek a fáze semaforů pro auta v provozu; úseky ve stejném pořadí jako sit.bin."""
    useky = json.loads((UE / "doprava" / "sit.json").read_text(encoding="utf-8"))["useky"]
    krizovatky = json.loads((UE / "doprava" / "semafory.json").read_text(encoding="utf-8"))["krizovatky"]
    typy = {"volno": 0, "hlavni": 1, "dej": 2, "stop": 3, "zprava": 4, "semafor": 5}
    poradi = {k["id"]: i for i, k in enumerate(krizovatky)}
    out = bytearray(b"TVAP" + struct.pack("<II", 1, len(useky)))
    for u in useky:
        for klic in ("rizeni_b", "rizeni_a"):
            r = u.get(klic) or {}
            out += struct.pack("<BfhB", typy.get(r.get("typ"), 0), float(r.get("stop", 0)),
                               poradi.get(r.get("krizovatka"), -1), int(r.get("skupina", 0)))
    out += struct.pack("<I", len(krizovatky))
    for k in krizovatky:
        out += struct.pack("<ffB", k["cyklus"], k.get("posun", 0), len(k["skupiny"]))
        for g in k["skupiny"]:
            out += struct.pack("<iff", g["id"], *g["zelena"])
    (DATA / "map" / "provoz.bin").write_bytes(out)
    print("křižovatek se semafory:", len(krizovatky))


def zvuky():
    """Zvuky vozidel, města a hlášení (bez webové verze a výrobních skriptů)."""
    src, out = UE / "zvuky", DATA / "zvuky"
    shutil.rmtree(out, ignore_errors=True)
    for name in ("katalog.json", "hlaseni.json"):
        copy(src / name, out / name)
    n = 0
    for f in src.rglob("*.wav"):
        rel = f.relative_to(src)
        if rel.parts[0] in ("vozidla", "mesto", "hlaseni"):
            copy(f, out / rel)
            n += 1
    print("zvuků:", n)


def filmy():
    """Úvod při načítání a úvody kapitol: video do Content/Movies, titulky do Content/Data/film."""
    src, out = UE / "film", DATA / "film"
    shutil.rmtree(out, ignore_errors=True)
    seznam = [(src / "uvod" / "uvod.mp4", "uvod"), (src / "uvod" / "uvod_smycka.mp4", "uvod_smycka")]
    seznam += [(f, "film_" + f.stem) for f in sorted((src / "kapitoly").glob("*.mp4"))]
    n = 0
    for video, name in seznam:
        if video.exists():
            copy(video, UE / "Content" / "Movies" / f"{name}.mp4")
            if video.with_suffix(".json").exists():
                copy(video.with_suffix(".json"), out / f"{name}.json")
            n += 1
    print("filmů:", n)


def media():
    import imageio_ffmpeg

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    voice = DATA / "voice"
    voice.mkdir(parents=True, exist_ok=True)
    n = 0
    for src in sorted((REPO / "v2" / "hra" / "voice").glob("*.mp3")):
        dst = voice / (src.stem + ".wav")
        if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime:
            subprocess.run([ffmpeg, "-v", "error", "-y", "-i", str(src), "-ac", "1", "-ar", "32000",
                            "-c:a", "pcm_s16le", "-map_metadata", "-1", str(dst)], check=True)
            n += 1
    for src in (REPO / "v2" / "hra" / "video").glob("*.mp4"):
        copy(src, UE / "Content" / "Movies" / src.name)
    print("převedené hlasy:", n)


if __name__ == "__main__":
    obsah()
    katalogy()
    silnice()
    provoz()
    zvuky()
    filmy()
    media()
    # dabing doplní hlasy do právě zkopírovaných kapitol, proto až nakonec
    subprocess.run([sys.executable, "-I", str(UE / "dabing" / "pripravit.py")], check=True)
