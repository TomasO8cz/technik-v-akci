"""Namluví texty zdarma na počítači hlasem Supertonic 3 (ženský hlas F4).

    pip install supertonic==1.3.1 soundfile imageio-ffmpeg faster-whisper
    python zdarma.py texty.json vystup        texty.json: [{"id": "...", "mluveno": "..."}]
    python zdarma.py --katalog                dorobí chybějící karty z katalog.json do master/ a web/

Výstup má stejný formát jako ostatní dabing: vystup/master/<id>.mp3 (44,1 kHz mono 64 kb/s)
a vystup/web/<id>.mp3 (22,05 kHz mono 32 kb/s), hlasitost kolem -17 LUFS.
Čísla, jednotky, zkratky a anglická slova musí být v textu rozepsaná česky slovy.
Model (Supertone/supertonic-3, licence OpenRAIL-M) se při prvním spuštění stáhne z Hugging Face.
Model občas zopakuje nebo vynechá kus věty. S nainstalovaným faster-whisper se proto každá nahrávka
přepíše zpátky na text, a když v ní něco nesedí, namluví se znovu (nejlepší z až šesti pokusů).
"""
import difflib
import json
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

import numpy as np
from supertonic import TTS

HLAS, KROKY, TEMPO, HLASITOST = "F4", 12, 1.05, -17.0
DABING = Path(__file__).resolve().parent


def ffmpeg_cesta():
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        return shutil.which("ffmpeg")


def slova(text):
    bez = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))
    return re.sub(r"[^\w\s]", " ", bez).split()


def opakovani(w):
    return [tuple(w[i : i + n]) for n in range(1, 9) for i in range(len(w) - 2 * n + 1)
            if w[i : i + n] == w[i + n : i + 2 * n] and (n > 1 or len(w[i]) > 1)]


def hodnoceni(model, ffmpeg, x, sr, text):
    """(počet opakování navíc, neshoda 0 až 1) podle přepisu nahrávky; menší je lepší."""
    pcm = subprocess.run([ffmpeg, "-v", "error", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-",
                          "-f", "f32le", "-ar", "16000", "-"], input=x.tobytes(), capture_output=True, check=True).stdout
    useky, _ = model.transcribe(np.frombuffer(pcm, dtype=np.float32).copy(), language="cs",
                                condition_on_previous_text=False, beam_size=5)
    slysim, zneni = slova(" ".join(u.text for u in useky)), slova(text)
    navic = set(opakovani(slysim)) - set(opakovani(zneni))
    shoda = difflib.SequenceMatcher(None, "".join(zneni), "".join(slysim), autojunk=False).ratio()
    return len(navic), round(1 - shoda, 3)


def main():
    if sys.argv[1:] == ["--katalog"]:
        katalog = json.loads((DABING / "katalog.json").read_text(encoding="utf-8"))
        texty = [z for z in katalog["karty"] if z["nastroj"] == "supertonic"]
        vystup = DABING
    elif len(sys.argv) == 3:
        texty = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
        vystup = Path(sys.argv[2])
    else:
        sys.exit(__doc__)
    ffmpeg = ffmpeg_cesta()
    for d in ("master", "web"):
        (vystup / d).mkdir(parents=True, exist_ok=True)
    tts = TTS(auto_download=True)
    styl = tts.get_voice_style(voice_name=HLAS)
    sr = tts.sample_rate
    pcm = ["-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-"]
    try:
        from faster_whisper import WhisperModel

        prepis = WhisperModel("large-v3-turbo", device="cpu", compute_type="int8")
    except ImportError:
        prepis = None
        print("POZOR: chybí faster-whisper, nahrávky se nezkontrolují. Poslechni si je.")

    for z in texty:
        cile = [vystup / "master" / f"{z['id']}.mp3", vystup / "web" / f"{z['id']}.mp3"]
        if all(c.exists() for c in cile):
            continue
        text = re.sub("[„“”‚‘]", "", z["mluveno"])  # české uvozovky model neumí
        nej = None
        for tempo, kus in ((TEMPO, None), (TEMPO, None), (TEMPO, 140), (1.0, None), (1.1, 140), (1.1, None)):
            vlna, _ = tts.synthesize(text, voice_style=styl, lang="cs", total_steps=KROKY, speed=tempo,
                                     max_chunk_length=kus)
            x = vlna[0].astype(np.float32)
            znamka = hodnoceni(prepis, ffmpeg, x, sr, text) if prepis else (0, 0.0)
            if nej is None or znamka < nej[0]:
                nej = znamka, x
            if znamka[0] == 0 and znamka[1] <= 0.07:
                break
        znamka, x = nej
        if znamka[0]:
            print("POZOR:", z["id"], "v nahrávce se něco opakuje, poslechni si ji")
        # oříznout ticho na krajích a krátce ztlumit začátek a konec
        hop = sr // 100
        n = len(x) // hop
        db = 20 * np.log10(np.sqrt((x[: n * hop].reshape(n, hop) ** 2).mean(axis=1) + 1e-12))
        slyset = np.where(db > -45)[0]
        x = x[max(0, slyset[0] * hop - int(0.06 * sr)) : min(len(x), (slyset[-1] + 1) * hop + int(0.15 * sr))].copy()
        f = int(0.008 * sr)
        x[:f] *= np.linspace(0, 1, f)
        x[-f:] *= np.linspace(1, 0, f)
        mereni = subprocess.run([ffmpeg, "-nostats", "-hide_banner", *pcm, "-af", "ebur128", "-f", "null", "-"],
                                input=x.tobytes(), capture_output=True, check=True)
        lufs = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", mereni.stderr.decode("utf-8", "ignore"))[-1])
        for cil, ar, br in ((cile[0], 44100, "64k"), (cile[1], 22050, "32k")):
            subprocess.run([ffmpeg, "-v", "error", "-y", *pcm,
                            "-af", f"volume={HLASITOST - lufs:.2f}dB,alimiter=limit=0.84:level=false",
                            "-ar", str(ar), "-ac", "1", "-b:a", br, "-map_metadata", "-1", str(cil)],
                           input=x.tobytes(), check=True)
        print(z["id"], f"{len(x) / sr:.1f} s", flush=True)


if __name__ == "__main__":
    main()
