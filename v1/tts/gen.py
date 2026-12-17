"""Vygeneruje dabing cut scén z titulků v game.js (Piper, hlas cs_CZ jirka, CC0)."""
import re, json, subprocess, html, os, wave, sys
ROOT = "/home/user/it-technik-topologie"
src = open(f"{ROOT}/game.js", encoding="utf-8").read()
MODEL = "/home/user/tts/voices/cs_CZ-jirka-medium.onnx"
OUT = f"{ROOT}/voice"; TMP = "/home/user/tts/tmp"; os.makedirs(TMP, exist_ok=True)

# barva hlasu každé postavy: (výška – poměr, rychlost Piperu, efekty ffmpeg)
VOICE = {
  "ty":        dict(pitch=1.10, speed=1.00, fx=""),
  "petr":      dict(pitch=1.00, speed=0.95, fx=""),
  "viktor":    dict(pitch=0.90, speed=1.08, fx=",aecho=0.8:0.6:40:0.12"),
  "plechacek": dict(pitch=0.84, speed=1.15, fx=",vibrato=f=5.5:d=0.12"),
  "sefova":    dict(pitch=1.34, speed=0.95, fx=",highpass=f=320,lowpass=f=3300,volume=1.6"),  # telefon
  "marta":     dict(pitch=1.34, speed=0.95, fx=""),
}
SAY = [(r"v\.zamek", "vé zámek"), (r"NetCore", "Netkór"), (r"\bmesh\b", "meš"), (r"[♻️⭐]", ""), (r"…", "... "), (r"„|“", "")]

def clean(t):
    t = html.unescape(re.sub(r"<[^>]+>", "", t))
    for a, b in SAY: t = re.sub(a, b, t)
    return t.strip()

lines = []
for scene in ("alarm", "finale"):
    m = re.search(rf"\n    {scene}\(\) {{(.*?)\n    }}", src, re.S)
    body = m.group(1)
    shots = re.split(r"\n\s*\{ dur:", body.split("shots: [", 1)[1])[1:]
    for i, s in enumerate(shots):
        sub = re.search(r'sub: \["(\w+)", "((?:[^"\\]|\\.)*)"\]', s.split("\n          {", 1)[0])
        if sub: lines.append((f"{scene}-{i}", sub.group(1), clean(sub.group(2))))

meta = {}
for key, who, text in lines:
    v = VOICE[who]
    raw = f"{TMP}/{key}.wav"
    subprocess.run([sys.executable.replace("python3", "piper") if False else "/home/user/tts/venv/bin/piper", "-m", MODEL, "-f", raw,
                    "--length-scale", str(round(1 / v["speed"], 3)), "--sentence-silence", "0.25"], input=text.encode(), check=True, capture_output=True)
    mp3 = f"{OUT}/{key}.mp3"
    filt = f"rubberband=pitch={v['pitch']}:formant=shifted,loudnorm=I=-16:TP=-1.5{v['fx']}"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-af", filt, "-ac", "1", "-ar", "24000", "-b:a", "48k", mp3], check=True)
    d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", mp3], capture_output=True, text=True).stdout)
    meta[key] = round(d, 2)
    print(f"{key:10} {who:10} {d:5.2f}s  {text}")

open(f"{ROOT}/voices.js", "w", encoding="utf-8").write(
  "/* Dabing cut scén – vygenerováno z titulků (Piper TTS, hlas cs_CZ „jirka“, licence CC0). Klíč = scéna-záběr, hodnota = délka v s. */\n"
  f"const VOICES = {json.dumps(meta, ensure_ascii=False)};\n")
