"""Dabing cut scén s intonací: věty zvlášť, melodie (otázka stoupá, zvolání s důrazem), emoce na repliku, nádechy.
Piper TTS (hlas cs_CZ „jirka“, CC0) + ffmpeg rubberband s měnící se výškou (asendcmd)."""
import re, json, subprocess, html, os, wave, random
import numpy as np
ROOT = "/home/user/it-technik-topologie"; T = "/home/user/tts/tmp2"; os.makedirs(T, exist_ok=True)
MODEL = "/home/user/tts/voices/cs_CZ-jirka-medium.onnx"; PIPER = "/home/user/tts/venv/bin/piper"
SR = 22050
src = open(f"{ROOT}/game.js", encoding="utf-8").read()

# hlas postavy: výška, tempo, efekt
CHAR = {
  "ty":        dict(pitch=1.10, speed=1.04, fx=""),
  "petr":      dict(pitch=1.00, speed=1.00, fx=""),
  "viktor":    dict(pitch=0.90, speed=1.02, fx=",aecho=0.8:0.6:40:0.10"),
  "plechacek": dict(pitch=0.84, speed=1.00, fx=",vibrato=f=5.5:d=0.10"),
  "sefova":    dict(pitch=1.32, speed=1.02, fx=",highpass=f=320,lowpass=f=3300,volume=1.6"),
  "marta":     dict(pitch=1.32, speed=0.98, fx=""),
  "bilkova":   dict(pitch=1.36, speed=1.02, fx=""),
  "stastna":   dict(pitch=1.27, speed=1.04, fx=""),
  "kos":       dict(pitch=0.95, speed=0.96, fx=""),
  "vlk":       dict(pitch=0.88, speed=0.92, fx=",vibrato=f=4.5:d=0.05"),
  "profesor":  dict(pitch=1.05, speed=1.10, fx=""),
  "ridic":     dict(pitch=0.93, speed=1.06, fx=",acompressor=threshold=0.1:ratio=4,volume=1.2"),
}
# výchozí nálada postavy v rozhovorech
SPEAKER_MOOD = {"ty": "neutral", "petr": "neutral", "sefova": "energetic", "bilkova": "friendly", "kos": "worried",
  "vlk": "warm", "stastna": "serious", "profesor": "energetic", "ridic": "upset", "plechacek": "warm", "viktor": "smug", "marta": "firm"}
# emoce: posun výšky, tempo, hlasitost (dB), rozkmit melodie, nádech na začátku
EMO = {
  "neutral":   dict(p=1.00, s=1.00, g=0,  var=0.035, breath=False),
  "shock":     dict(p=1.09, s=1.12, g=3,  var=0.060, breath=True),
  "urgent":    dict(p=1.06, s=1.10, g=2,  var=0.050, breath=True),
  "worried":   dict(p=1.04, s=1.02, g=0,  var=0.045, breath=False),
  "tense":     dict(p=0.97, s=0.90, g=-1, var=0.030, breath=True),
  "realize":   dict(p=1.02, s=0.96, g=1,  var=0.060, breath=True),
  "nostalgic": dict(p=0.97, s=0.92, g=-2, var=0.040, breath=True),
  "sad":       dict(p=0.95, s=0.92, g=-2, var=0.035, breath=True),
  "grim":      dict(p=0.94, s=0.94, g=-1, var=0.030, breath=True),
  "serious":   dict(p=0.98, s=1.00, g=0,  var=0.040, breath=True),
  "energetic": dict(p=1.05, s=1.10, g=2,  var=0.060, breath=True),
  "joy":       dict(p=1.10, s=1.08, g=3,  var=0.075, breath=True),
  "smug":      dict(p=0.96, s=0.90, g=0,  var=0.050, breath=False),
  "upset":     dict(p=1.06, s=1.08, g=2,  var=0.060, breath=True),
  "bitter":    dict(p=0.96, s=0.95, g=0,  var=0.050, breath=True),
  "firm":      dict(p=1.00, s=1.00, g=1,  var=0.045, breath=True),
  "warm":      dict(p=0.99, s=0.95, g=0,  var=0.045, breath=True),
  "friendly":  dict(p=1.03, s=1.00, g=1,  var=0.055, breath=False),
  "hesitant":  dict(p=1.00, s=0.90, g=-1, var=0.050, breath=True),
}
MOOD = {"alarm-1": "shock", "alarm-2": "urgent", "alarm-3": "worried", "alarm-4": "tense", "alarm-5": "realize",
        "alarm-6": "worried", "alarm-8": "nostalgic", "alarm-9": "sad", "alarm-10": "grim", "alarm-11": "serious",
        "alarm-12": "energetic", "finale-0": "joy", "finale-1": "smug", "finale-2": "upset", "finale-3": "bitter",
        "finale-4": "firm", "finale-5": "warm", "finale-6": "firm", "finale-7": "friendly", "finale-8": "hesitant",
        "finale-9": "joy"}
SAY = [(r"v\.zamek", "vé zámek"), (r"NetCore", "Netkór"), (r"[♻️⭐📒💬🚗]", ""), (r"„|“", ""), (r"\.\.\.|…", "…"),
  (r"n·\(n−1\)/2", "en krát en mínus jedna, lomeno dvěma"), (r"10Base2", "deset bejs dva"), (r"CSMA/CD", "cé es em á, cé dé"),
  (r"Token Ring", "tóken ring"), (r"token passing", "tóken pásink"), (r"\btoken", "tóken"), (r"\bIBM\b", "í bí em"), (r"\bFDDI\b", "ef dé dé í"),
  (r"single point of failure", "singl pojnt of fejljr"), (r"\bLAN\b", "lan"), (r"\bWAN\b", "van"), (r"WiFi", "vajfaj"), (r"Zigbee", "zigbí"),
  (r"Ethernet", "ízrnet"), (r"[Ss]witch", "svič"), (r"\b[Ff]ull mesh", "ful meš"), (r"\b[Pp]artial mesh", "paršl meš"), (r"\b[Mm]esh", "meš"),
  (r"\bhub", "hab"), (r"router", "routr"), (r"hardware", "hárdvér"), (r"\bcampus", "kempus"), (r"offline", "oflajn"),
  (r"klávesou N\b", "klávesou en"), (r"\bPC\b", "pécé"), (r"\bIT\b", "í tý"), (r"Hmpf", "Hmm")]

def clean(t):
    t = html.unescape(re.sub(r"<[^>]+>", "", t))
    for a, b in SAY: t = re.sub(a, b, t)
    return re.sub(r"\s+", " ", t).strip()

def read(p):
    with wave.open(p) as w: return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
def write(p, x):
    with wave.open(p, "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())

def breath(dur=0.34, level=0.035):
    n = int(SR * dur); x = np.random.randn(n)
    # zabarvení nádechu: dolní a horní propust (jednoduché filtry)
    for a in (0.55, 0.55): x = np.convolve(x, [1 - a, a], "same")
    x = x - np.convolve(x, np.ones(40) / 40, "same")
    env = np.sin(np.linspace(0, np.pi, n)) ** 1.6 * np.linspace(0.6, 1, n)
    return x / (np.abs(x).max() + 1e-9) * level * env

def contour(kind, n, var, rnd):
    """Melodie věty: hodnoty výšky v čase (n bodů)."""
    t = np.linspace(0, 1, n)
    if kind == "?":   c = 0.98 - 0.02 * t + 0.28 * np.clip((t - 0.55) / 0.45, 0, 1) ** 1.3   # otázka na konci stoupá
    elif kind == "!": c = 1.07 - 0.10 * t + 0.09 * np.exp(-((t - 0.22) / 0.12) ** 2)                    # zvolání: důraz na začátku
    elif kind == "…": c = 0.99 - 0.06 * t                                                                # výpustka: klesá, váhá
    else:             c = 1.04 - 0.09 * t + 0.04 * np.exp(-((t - 0.3) / 0.15) ** 2)                    # oznamovací věta: přirozený pokles
    drift = np.cumsum(rnd.randn(n)); drift = np.convolve(drift - drift.mean(), np.ones(5) / 5, "same")
    drift = drift / (np.abs(drift).max() + 1e-9) * var
    return c * (1 + drift)

def sentence(text, key, idx, ch, emo, rnd):
    kind = "?" if text.endswith("?") else "!" if text.endswith("!") else "…" if text.endswith("…") or text.startswith("…") else "."
    raw = f"{T}/{key}-{idx}.wav"
    spd = ch["speed"] * emo["s"] * (1.06 if kind == "!" else 0.92 if kind == "…" else 1)
    subprocess.run([PIPER, "-m", MODEL, "-f", raw, "--length-scale", f"{1 / spd:.3f}", "--noise-scale", "0.72",
                    "--noise-w-scale", "0.9", "--sentence-silence", "0"], input=text.encode(), check=True, capture_output=True)
    a0 = read(raw); dur = len(a0) / SR
    write(raw, np.concatenate([a0, np.zeros(int(SR * 0.5))]))   # ticho na konec: rubberband stihne zpracovat i poslední změny výšky
    step = 0.06; n = max(4, int(dur / step) + 1); n2 = n + int(0.5 / step)
    base = ch["pitch"] * emo["p"] * (1.03 if kind == "!" else 0.98 if kind == "…" else 1)
    vals = base * contour(kind, n, emo["var"], rnd); vals = np.concatenate([vals, np.full(n2 - n, vals[-1])])
    cmd = f"{T}/{key}-{idx}.cmd"
    open(cmd, "w").write("\n".join(f"{i * step:.2f} rubberband pitch {v:.4f};" for i, v in enumerate(vals)))
    gain = emo["g"] + (2 if kind == "!" else -1.5 if kind == "…" else 0)
    out = f"{T}/{key}-{idx}-p.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-af",
                    f"asendcmd=f={cmd},rubberband=pitch={vals[0]:.4f}:formant=shifted:pitchq=quality,volume={gain}dB",
                    "-ar", str(SR), "-ac", "1", out], check=True)
    return read(out)[: int(dur * SR) + int(SR * 0.04)], kind, len(text.split())


def render(key, who, text, mood, outdir, bitrate="48k"):
    rnd = np.random.RandomState(abs(hash(key)) % 2**31); np.random.seed(abs(hash(key + "b")) % 2**31)
    ch, emo = CHAR[who], EMO[mood]
    parts = [p for p in re.split(r"(?<=[.!?…:])\s+", text) if p.strip()]
    out = [np.zeros(int(SR * 0.05))]
    if emo["breath"]: out += [breath(0.32, 0.03), np.zeros(int(SR * 0.06))]
    for j, p in enumerate(parts):
        a, kind, words = sentence(p, key, j, ch, emo, rnd)
        out.append(a)
        if j < len(parts) - 1:
            pause = {"…": 0.45, "?": 0.32, "!": 0.28, ".": 0.26}[kind] + rnd.uniform(-0.04, 0.06)
            if words >= 4 and rnd.rand() < 0.75:
                out += [np.zeros(int(SR * pause * 0.35)), breath(0.28, 0.025), np.zeros(int(SR * pause * 0.3))]
            else: out.append(np.zeros(int(SR * pause)))
    out.append(np.zeros(int(SR * 0.12)))
    wav = f"{T}/{key}-full.wav"; write(wav, np.concatenate(out))
    mp3 = f"{outdir}/{key}.mp3"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-af", f"loudnorm=I=-16:TP=-1.5{ch['fx']}",
                    "-ac", "1", "-ar", "22050", "-b:a", bitrate, mp3], check=True)
    return round(float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", mp3], capture_output=True, text=True).stdout), 2)
