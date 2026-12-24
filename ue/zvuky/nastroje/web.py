"""Z WAV souborů udělá malé MP3 pro webovou verzi a katalog ../web/katalog.json.

Smyčky se ukládají s přesahem (konec + smyčka + začátek), takže posun, který přidá MP3 kodek,
neudělá ve smyčce díru: stačí nastavit loopStart a loopEnd z katalogu.
"""
import json
import shutil
import subprocess
import wave
from pathlib import Path

import numpy as np

ZVUKY = Path(__file__).resolve().parent.parent
WEB = ZVUKY / "web"
PRESAH = 0.1  # s


def nacti(cesta):
    with wave.open(str(cesta)) as w:
        sr, ch = w.getframerate(), w.getnchannels()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").reshape(-1, ch)
    return x, sr, ch


def mp3(x, sr, ch, cil: Path, kbps: int):
    cil.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(sr), "-ac", str(ch), "-i", "-",
                    "-c:a", "libmp3lame", "-b:a", f"{kbps}k", "-map_metadata", "-1", str(cil)],
                   input=x.tobytes(), check=True)


def main():
    shutil.rmtree(WEB, ignore_errors=True)
    katalog = json.loads((ZVUKY / "katalog.json").read_text(encoding="utf-8"))
    web = {}
    for klic, z in katalog.items():
        x, sr, ch = nacti(ZVUKY / z["soubor"])
        polozka = {"soubor": klic + ".mp3", "hlasitost": z["hlasitost"], "smycka": None}
        if z["smycka"]:
            n = int(PRESAH * sr)
            polozka["smycka"] = [PRESAH, round(PRESAH + len(x) / sr, 5)]
            x = np.concatenate([x[-n:], x, x[:n]])
        mp3(x, sr, ch, WEB / polozka["soubor"], 96 if ch == 1 else 128)
        web[klic] = polozka
    hlaseni = json.loads((ZVUKY / "hlaseni.json").read_text(encoding="utf-8"))
    for cesta in hlaseni["texty"]:
        x, sr, ch = nacti(ZVUKY / cesta)
        mp3(x, sr, ch, (WEB / cesta).with_suffix(".mp3"), 40)
    for oddil, polozky in hlaseni.items():
        if oddil != "texty":
            hlaseni[oddil] = {k: v[:-4] + ".mp3" for k, v in polozky.items()}
    del hlaseni["texty"]
    (WEB / "katalog.json").write_text(json.dumps(web, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (WEB / "hlaseni.json").write_text(json.dumps(hlaseni, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print("web:", len(web), "zvuků a", sum(len(v) for v in hlaseni.values()), "položek hlášení")


if __name__ == "__main__":
    main()
