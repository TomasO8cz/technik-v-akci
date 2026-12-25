"""Sestřih filmové scény z hotových záběrů: python3 sestrih.py <scena.json> <složka se záběry> <výstup>
Záběry mají 24 snímků/s a 1280 × 720. Vyrobí: <id>.mp4 (720p s hlasem), <id>_bez_hlasu.mp4, <id>_smycka.mp4,
web/<id>.mp4 a web/<id>_smycka.mp4 (480p), <id>.vtt, <id>.json (titulky a časy) a <id>.jpg (první obrázek)."""
import json, os, subprocess, sys

FPS = 24
scena, zab, ven = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3]
sl = os.path.dirname(os.path.abspath(sys.argv[1])); ID = scena["id"]
os.makedirs(f"{ven}/web", exist_ok=True)
hlas = {h["id"]: h for h in json.load(open(f"{sl}/hlas/hlas.json"))}


def ff(*a): subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, a)], check=True)


# --- obraz a ruch na pozadí
vst, f, t, prev = [], [], 0.0, None
hlasy = []
for i, z in enumerate(scena["zabery"]):
    a, b = z["od"], z["do"]; d = b - a; x = z.get("prolnuti", 0)
    vst += ["-i", f"{zab}/{z['soubor']}"]
    f.append(f"[{i}:v]trim={a}:{b},setpts=PTS-STARTPTS,fps={FPS},scale=1280:720,format=yuv420p,settb=1/{FPS}[v{i}]")
    f.append(f"[{i}:a]atrim={a}:{b},asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo,volume={z.get('zisk', 0)}dB,"
             f"afade=t=in:d=0.04,afade=t=out:st={d - .04}:d=0.04[a{i}]")
    if i == 0: f.append("[v0]null[V0]"); f.append("[a0]anull[A0]"); start = 0
    elif x:
        start = t - x
        f.append(f"[V{i-1}][v{i}]xfade=duration={x}:offset={start:.5f}[V{i}]"); f.append(f"[A{i-1}][a{i}]acrossfade=d={x}[A{i}]")
    else:
        start = t
        f.append(f"[V{i-1}][v{i}]concat=n=2:v=1:a=0,settb=1/{FPS}[V{i}]"); f.append(f"[A{i-1}][a{i}]concat=n=2:v=0:a=1[A{i}]")
    t = start + d
    if "hlas" in z: hlasy.append((z["hlas"], round(start + z.get("hlas_od", .3), 3)))
n = len(scena["zabery"]) - 1; CELK = t
f.append(f"[V{n}]fade=t=in:d=0.5[obraz]")
f.append(f"[A{n}]afade=t=in:d=0.5,afade=t=out:st={CELK - 2}:d=2[ruch]")

# --- hlas: každá věta na svém místě, ruch pod ním ztichne
k0 = len(scena["zabery"])
for j, (h, s) in enumerate(hlasy):
    vst += ["-i", f"{sl}/hlas/{h}.mp3"]
    f.append(f"[{k0+j}:a]aresample=48000,aformat=channel_layouts=stereo,loudnorm=I=-17:TP=-2:LRA=7,aresample=48000,adelay={int(s*1000)}:all=1[h{j}]")
f.append("".join(f"[h{j}]" for j in range(len(hlasy))) + f"amix=inputs={len(hlasy)}:normalize=0,apad=whole_dur={CELK},atrim=0:{CELK},asplit[hl][klic]")
f.append("[ruch]asplit[r1][r2]")
f.append("[r1][klic]sidechaincompress=threshold=0.02:ratio=6:attack=80:release=500[rt]")
f.append("[rt][hl]amix=inputs=2:normalize=0,alimiter=limit=0.9[mix]")
PUVOD = ("Filmová scéna vytvořená umělou inteligencí (Higgsfield Muse Video 2.0, hlas ElevenLabs). "
         "http://cv.iptc.org/newscodes/digitalsourcetype/compositeWithTrainedAlgorithmicMedia")
V = ["-metadata", f"comment={PUVOD}", "-c:v", "libx264", "-preset", "slow", "-profile:v", "high", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-r", FPS]
ff(*vst, "-filter_complex", ";".join(f), "-map", "[obraz]", "-map", "[mix]", "-map", "[r2]",
   "-c:v", "libx264", "-preset", "veryfast", "-crf", "10", "-c:a", "pcm_s16le", f"{ven}/_master.mkv")
M = f"{ven}/_master.mkv"
ff("-i", M, "-map", "0:v", "-map", "0:a:0", *V, "-crf", scena.get("crf", 21), "-c:a", "aac", "-b:a", "160k", f"{ven}/{ID}.mp4")
ff("-i", M, "-map", "0:v", "-map", "0:a:1", *V, "-crf", scena.get("crf", 21), "-c:a", "aac", "-b:a", "128k", f"{ven}/{ID}_bez_hlasu.mp4")
ff("-i", M, "-map", "0:v", "-map", "0:a:0", *V, "-crf", scena.get("crf_web", 30), "-vf", "scale=854:480:flags=lanczos", "-c:a", "aac", "-b:a", "80k", f"{ven}/web/{ID}.mp4")
ff("-ss", "2", "-i", M, "-frames:v", "1", "-q:v", "4", f"{ven}/{ID}.jpg")

# --- smyčka: začíná přesně tam, kde scéna skončila, a konec záběru se prolne do jeho začátku
z = scena["zabery"][-1]; S = scena["smycka"]; konec, p = S["konec"], S["prolnuti"]; s = z["do"]
ff("-i", f"{zab}/{z['soubor']}", "-filter_complex",
   f"[0:v]fps={FPS},scale=1280:720,format=yuv420p,split[a][b];[a]trim={s}:{konec},setpts=PTS-STARTPTS,settb=1/{FPS}[x];"
   f"[b]trim=0:{s},setpts=PTS-STARTPTS,settb=1/{FPS}[y];[x][y]xfade=duration={p}:offset={konec - s - p}[v]",
   "-map", "[v]", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "10", f"{ven}/_smycka.mkv")
ff("-i", f"{ven}/_smycka.mkv", *V, "-crf", scena.get("crf", 21), f"{ven}/{ID}_smycka.mp4")
ff("-i", f"{ven}/_smycka.mkv", *V, "-crf", scena.get("crf_web", 30), "-vf", "scale=854:480:flags=lanczos", f"{ven}/web/{ID}_smycka.mp4")

# --- titulky: po větách, krátké věty dohromady, nejvýš dva řádky


def radky(x):
    if len(x) <= 42: return x
    m = min((abs(i - len(x) / 2), i) for i, c in enumerate(x)
             if c == " " and len(x[:i].split()[-1]) > 1)[1]            # předložka nezůstane na konci řádku
    return x[:m] + "\n" + x[m + 1:]


tit = []
for h, s in hlasy:
    vety, akt = [], []
    for w in hlas[h]["slova"]:
        akt.append(w)
        if w[0][-1] in ".!?" and akt[-1][2] - akt[0][1] > 1.6: vety.append(akt); akt = []
    if akt: vety.append(akt)
    if len(" ".join(w[0] for w in hlas[h]["slova"])) <= 58: vety = [hlas[h]["slova"]]
    for v in vety: tit.append([round(s + v[0][1], 2), round(s + v[-1][2] + .45, 2), radky(" ".join(w[0] for w in v))])
for a, b in zip(tit, tit[1:]): a[1] = min(a[1], round(b[0] - .04, 2))
tit[-1][1] = min(tit[-1][1], round(CELK, 2))
cas = lambda x: f"{int(x//3600):02d}:{int(x%3600//60):02d}:{x%60:06.3f}"
open(f"{ven}/{ID}.vtt", "w").write("WEBVTT\n\n" + "\n\n".join(f"{cas(a)} --> {cas(b)}\n{x}" for a, b, x in tit) + "\n")
json.dump({"id": ID, "delka_s": round(CELK, 3), "smycka_s": round(konec - p, 3), "snimku_za_s": FPS,
           "titulky": [{"od": a, "do": b, "text": x} for a, b, x in tit],
           "hlas": [{"id": h, "od": s, "delka": hlas[h]["delka"], "text": hlas[h]["text"]} for h, s in hlasy]},
          open(f"{ven}/{ID}.json", "w"), ensure_ascii=False, indent=1)
print(f"{ID}: {CELK:.2f} s, smyčka {konec - p:.2f} s, titulků {len(tit)}")
