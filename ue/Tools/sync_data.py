"""Poskládá data od jednotlivých vláken do Content/Data (hra čte jen odtud).

Spuštění:  .venv\\Scripts\\python Tools\\sync_data.py
"""
import json
import shutil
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
    print("kapitol s učivem:", hotove)


def katalogy():
    copy(UE / "dpmb" / "dpmb.json", DATA / "dpmb" / "dpmb.json")
    copy(UE / "postavy" / "katalog.json", DATA / "postavy" / "katalog.json")
    copy(UE / "vozy" / "katalog.json", DATA / "vozy" / "katalog.json")
    copy(UE / "doprava" / "koleje.json", DATA / "doprava" / "koleje.json")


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
    zvuky()
    media()
