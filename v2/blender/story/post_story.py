"""Střih cut scény: snímky z Blenderu + dabing (ElevenLabs) + zvuky + titulky -> hra/video/<jméno>.mp4

Spuštění (z blender/):  python3 story/post_story.py alarm      (nebo finale)
Potřebuje ffmpeg, numpy a Pillow. Časování bere ze story/shots.py.
"""
import os, re, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from shots import SHOTS, FPS, TEXT, SPEAKERS, frames

NAME = sys.argv[1] if len(sys.argv) > 1 else "alarm"
OUT = os.path.join(HERE, "..", "out")
SRC = os.environ.get("STORY_SRC") or os.path.join(OUT, "story", NAME)
TMP = os.path.join(OUT, "story", "post_" + NAME); os.makedirs(TMP, exist_ok=True)
VOICE = os.path.join(HERE, "..", "..", "hra", "voice")
DEST = os.environ.get("STORY_DEST") or os.path.join(HERE, "..", "..", "hra", "video"); os.makedirs(DEST, exist_ok=True)
FONTS = os.path.join(OUT, "post", "fonts")
W, H, BAR = 960, 540, 46
SR = 44100
shots, R = SHOTS[NAME], frames(NAME)
T0 = [(a - 1) / FPS for a, b in R]               # začátek záběru v s
DUR = R[-1][1] / FPS


def font(n, s):
    return ImageFont.truetype(os.path.join(FONTS, n), s)


F_TXT, F_BOLD, F_TITLE = font("space-grotesk-500-normal.ttf", 25), font("space-grotesk-700-normal.ttf", 25), font("unbounded-800-normal.ttf", 50)
F_NAME, F_SUB = font("space-grotesk-700-normal.ttf", 20), font("space-grotesk-700-normal.ttf", 22)


def hexrgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


# ---------------------------------------------------------------- titulky (PNG přes celý obraz)
def subtitle_png(who, text, path):
    """jméno mluvčího v barvě postavy + text, tučné pojmy žlutě, zalomeno na šířku"""
    name, col = SPEAKERS[who]
    runs = [(p[3:-4], True) if p.startswith("<b>") else (p, False) for p in re.split(r"(<b>.*?</b>)", text) if p]
    words = []
    for t, b in runs:
        words += [(w, b) for w in t.split()]
    lines, cur, cw, maxw = [], [], 0, W - 140
    sp = F_TXT.getlength(" ")
    for w, b in words:
        glue = bool(re.match(r"^[!?.,…:;“]+$", w))  # interpunkce za tučným slovem bez mezery
        lw = (F_BOLD if b else F_TXT).getlength(w)
        gap = 0 if (glue or not cur) else sp
        if cur and not glue and cw + gap + lw > maxw:
            lines.append((cur, cw)); cur, cw, gap = [], 0, 0
        cw += gap + lw; cur.append((w, b, lw, gap))
    if cur:
        lines.append((cur, cw))
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    lh = 32; bh = 30 + lh * len(lines) + 14
    y0 = H - BAR - bh + 18
    bw = max(cw for _, cw in lines) + 48
    bw = max(bw, F_NAME.getlength(name.upper()) + 48)
    x0 = (W - bw) / 2
    d.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), 12, fill=(8, 12, 22, 190))
    d.text((x0 + 24, y0 + 10), name.upper(), font=F_NAME, fill=hexrgb(col))
    y = y0 + 36
    for ws, lw_ in lines:
        x = (W - lw_) / 2
        for w, b, wl, gap in ws:
            x += gap
            d.text((x, y), w, font=F_BOLD if b else F_TXT, fill=(253, 224, 71) if b else (245, 247, 250))
            x += wl
        y += lh
    im.save(path)


def title_png(big, small, path):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    f = F_TITLE
    while f.getlength(big) > W - 80:
        f = ImageFont.truetype(f.path, f.size - 4)
    for dx, dy, c in ((0, 4, (0, 0, 0, 150)), (0, 0, (255, 255, 255, 255))):
        d.text((W / 2 + dx, H * 0.42 + dy), big, font=f, fill=c, anchor="mm")
        if small:
            d.text((W / 2 + dx, H * 0.42 + 52 + dy), small, font=F_SUB, fill=c if c[0] == 0 else (251, 191, 36, 255), anchor="mm")
    im.save(path)


overlays = []  # (soubor, od, do, prolínání)
for i, s in enumerate(shots):
    a, b = T0[i], T0[i] + s["dur"]
    if "title" in s:
        p = os.path.join(TMP, f"title_{i}.png"); title_png(*s["title"], p)
        overlays.append((p, a + 0.25, b - 0.1, True))
    if "say" in s:
        who, k = s["say"][:2]
        p = os.path.join(TMP, f"sub_{i}.png"); subtitle_png(who, TEXT[k], p)
        off = s["say"][2] if len(s["say"]) > 2 else 0.4
        overlays.append((p, a + off - 0.1, b - 0.05, False))

# ---------------------------------------------------------------- zvuky (syntéza) + dabing
n = int(DUR * SR) + SR
fx = np.zeros(n)
t_all = np.arange(n) / SR


def add(sig, at, gain=1.0):
    i = int(at * SR); j = min(n, i + len(sig))
    if i < n:
        fx[i:j] += sig[: j - i] * gain


def env(L, att=0.005, rel=0.2):
    t = np.arange(int(L * SR)) / SR
    return np.minimum(1, t / att) * np.exp(-t / rel)


def tone(f, L, kind="sine"):
    t = np.arange(int(L * SR)) / SR
    if kind == "square":
        return np.sign(np.sin(2 * np.pi * f * t)) * 0.5
    if kind == "saw":
        return 2 * (t * f % 1) - 1
    return np.sin(2 * np.pi * f * t)


rng = np.random.default_rng(3)
# podkladový ambient: tichý dron (poplach = napětí, finále = dur akord)
if NAME == "alarm":
    pad = 0.05 * (np.sin(2 * np.pi * 55 * t_all) + 0.6 * np.sin(2 * np.pi * 82.4 * t_all)) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.25 * t_all))
else:
    pad = 0.035 * sum(np.sin(2 * np.pi * f * t_all) for f in (110, 138.6, 164.8, 220)) * (0.8 + 0.2 * np.sin(2 * np.pi * 0.2 * t_all))
fx += pad
if NAME == "alarm":
    for i, s in enumerate(shots):
        a, b = T0[i], T0[i] + s["dur"]
        if s.get("fb") or i in (4, 13):
            continue
        t = a + 0.1
        while t < b - 0.3:  # dvoutónová siréna
            add(tone(880, 0.22, "square") * env(0.22, 0.005, 0.15), t, 0.07)
            add(tone(660, 0.22, "square") * env(0.22, 0.005, 0.15), t + 0.3, 0.07)
            t += 1.25
    for k in range(3):  # paprsky nad městem
        add(tone(220 - k * 30, 0.6, "saw") * env(0.6, 0.01, 0.3), T0[4] + 0.8 + k * 1.6, 0.12)
    sp = T0[9] + 1.0  # jiskry a výpadek
    noise = rng.normal(0, 1, int(0.9 * SR)) * env(0.9, 0.002, 0.25)
    crack = (rng.random(int(0.9 * SR)) > 0.995) * rng.normal(0, 3, int(0.9 * SR))
    add(noise * 0.35 + crack * 0.4, sp)
    add(tone(50, 1.2) * env(1.2, 0.01, 0.5), sp, 0.4)  # „bum“ výpadku
    for k, f in enumerate((523, 659, 784, 1047)):  # bonusové mise
        add(tone(f, 0.5) * env(0.5, 0.005, 0.25), T0[13] + 0.3 + k * 0.12, 0.12)
else:
    for k in range(2):  # tabule naskočí
        for f in (1320, 1760):
            add(tone(f, 0.8) * env(0.8, 0.002, 0.3), T0[0] + 1.0 + k * 1.2, 0.07)
    eng = np.sin(2 * np.pi * (40 + 25 * np.linspace(1, 0.2, int(3.6 * SR))) * np.arange(int(3.6 * SR)) / SR)
    eng = (eng + 0.3 * rng.normal(0, 1, len(eng))) * np.linspace(0.2, 1, len(eng)) * np.minimum(1, np.linspace(6, 0, len(eng)))
    add(eng, T0[6], 0.12)
    add(rng.normal(0, 1, int(0.08 * SR)) * env(0.08, 0.001, 0.02), T0[6] + 3.9, 0.3)  # dveře auta
    for k, f in enumerate((392, 523, 659, 784, 1047)):  # závěr
        add(tone(f, 0.7) * env(0.7, 0.005, 0.35), T0[9] + 0.5 + k * 0.14, 0.11)
fx = np.clip(fx, -1, 1)
fxp = os.path.join(TMP, "fx.wav")
with wave.open(fxp, "wb") as wv:
    wv.setnchannels(1); wv.setsampwidth(2); wv.setframerate(SR)
    wv.writeframes((fx * 32000).astype(np.int16).tobytes())

voices = []
for i, s in enumerate(shots):
    if "say" in s:
        off = s["say"][2] if len(s["say"]) > 2 else 0.4
        voices.append((os.path.join(VOICE, s["say"][1] + ".mp3"), T0[i] + off))

# ---------------------------------------------------------------- ffmpeg
inp = ["-framerate", str(FPS), "-i", os.path.join(SRC, "%04d.png"), "-i", fxp]
for v, _ in voices:
    inp += ["-i", v]
for p, *_ in overlays:
    inp += ["-loop", "1", "-framerate", str(FPS), "-t", str(DUR), "-i", p]
vf = ["[0:v]scale=%d:%d,format=yuv420p" % (W, H)]
# flashback: teplý vybledlý nádech + vinětace
for i, s in enumerate(shots):
    if s.get("fb"):
        a, b = T0[i], T0[i] + s["dur"]
        vf.append("colorchannelmixer=.70:.38:.09:0:.17:.68:.08:0:.14:.27:.57:enable='between(t,%.3f,%.3f)'" % (a, b))
        vf.append("vignette=PI/4.5:enable='between(t,%.3f,%.3f)'" % (a, b))
vf.append("drawbox=x=0:y=0:w=iw:h=%d:color=black:t=fill,drawbox=x=0:y=ih-%d:w=iw:h=%d:color=black:t=fill" % (BAR, BAR, BAR))
vf.append("fade=t=in:st=0:d=0.6,fade=t=out:st=%.2f:d=0.7[base]" % (DUR - 0.7))
graph = [",".join(vf)]
last = "base"
nv = len(voices)
for k, (p, a, b, fade) in enumerate(overlays):
    idx = 2 + nv + k
    src = "[%d:v]format=rgba" % idx
    if fade:
        src += ",fade=t=in:st=%.2f:d=0.6:alpha=1,fade=t=out:st=%.2f:d=0.5:alpha=1" % (a, b - 0.5)
    graph.append(src + "[o%d]" % k)
    graph.append("[%s][o%d]overlay=0:0:enable='between(t,%.3f,%.3f)'[v%d]" % (last, k, a, b, k))
    last = "v%d" % k
# zvuk: dabing (+ trochu hlasitěji), efekty ztlumené pod hlasem
for k, (v, at) in enumerate(voices):
    ms = int(at * 1000)
    graph.append("[%d:a]aresample=%d,adelay=%d|%d,volume=1.3[vo%d]" % (2 + k, SR, ms, ms, k))
graph.append("".join("[vo%d]" % k for k in range(nv)) + "amix=inputs=%d:normalize=0:duration=longest,apad,asplit=2[vox][sc]" % nv)
graph.append("[1:a]volume=0.9[fxa]")
graph.append("[fxa][sc]sidechaincompress=threshold=0.04:ratio=5:attack=15:release=350[duck]")
graph.append("[duck][vox]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.9:level=false,afade=t=out:st=%.2f:d=0.8[a]" % (DUR - 0.8))
out = os.path.join(DEST, NAME + ".mp4")
cmd = ["ffmpeg", "-v", "error", "-y", *inp, "-filter_complex", ";".join(graph), "-map", "[%s]" % last, "-map", "[a]",
       "-t", "%.3f" % DUR, "-c:v", "libx264", "-preset", "slow", "-crf", "25", "-pix_fmt", "yuv420p", "-r", str(FPS),
       "-c:a", "aac", "-b:a", "96k", "-ac", "1", "-movflags", "+faststart", out]
subprocess.run(cmd, check=True)
print(out, round(os.path.getsize(out) / 1048576, 1), "MB", round(DUR, 1), "s")
