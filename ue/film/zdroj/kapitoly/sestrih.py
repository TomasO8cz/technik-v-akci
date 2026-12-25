"""Sestřih úvodu kapitoly: python3 sestrih.py <id kapitoly>…  (záběry zabery/<id>_<díl>.mp4, hlasy hlas/, výstup ven/)
Najde skutečné střihy v dílech, ke každé replice přiloží její záběry, pod hlasem ztlumí ruch a vyrobí titulky.
opravy.json: {"<id>": {"<pořadí záběru>": {"soubor", "od"(s), "do"(s), "zisk"(dB), "zvuk_od"(s, ruch odjinud z téhož dílu)}}} přebije automatický výběr."""
import json, math, os, re, subprocess, sys
import numpy as np
from zadani import D, S, MEZ, casy, dily, rep
FPS = 24
OPR = json.load(open(D + "/opravy.json")) if os.path.exists(D + "/opravy.json") else {}
REP = json.load(open(D + "/repliky.json")); JM = {}
HL = {"finale": ("29", "zaver")}
KDO = json.load(open(D + "/jmena.json"))
PUVOD = ("Filmová scéna vytvořená umělou inteligencí (Higgsfield Muse Video 2.0, hlasy ElevenLabs). "
         "http://cv.iptc.org/newscodes/digitalsourcetype/compositeWithTrainedAlgorithmicMedia")


def ff(*a): subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, a)], check=True)


def snimky(f):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-vf", f"fps={FPS},scale=96:54,format=rgb24", "-f", "rawvideo", "-"], capture_output=True).stdout
    return np.frombuffer(r, np.uint8).reshape(-1, 54, 96, 3).astype(np.int16)


def strihy(f, ocek):
    """Skutečné časy střihů nejblíž očekávaným (v sekundách)."""
    v = snimky(f); d = np.abs(np.diff(v, axis=0)).mean((1, 2, 3)); med = np.median(d) + .5
    h = np.stack([np.histogram(x, 32, (0, 256))[0] for x in v]).astype(float); hd = np.abs(np.diff(h, axis=0)).sum(1) / (54 * 96 * 3)
    s = d / med * (.3 + hd); out, dno = [], 0
    for t in ocek:
        a, b = max(dno + 12, int((t - 1.6) * FPS)), min(len(d), int((t + 1.6) * FPS)); w = s[a:b]
        if not len(w): out.append((None, 0)); continue
        i = a + int(w.argmax()); out.append(((i + 1) / FPS, round(float(d[i] / med), 1))); dno = i
    return out, len(v) / FPS


def radky(x):
    if len(x) <= 42: return x
    m = min((abs(i - len(x) / 2), i) for i, c in enumerate(x) if c == " " and len(x[:i].split()[-1]) > 1)[1]
    return x[:m] + "\n" + x[m + 1:]


def ticha(f):
    e = subprocess.run(["ffmpeg", "-i", f, "-af", "silencedetect=noise=-38dB:d=0.12", "-f", "null", "-"], capture_output=True, text=True).stderr
    a = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", e)]; b = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", e)]
    return [(x, y) for x, y in zip(a, b)]


def titulky(text, f, od, delka):
    """Rozdělí repliku po větách (dlouhé i po čárkách); hranice posune do nejbližší pomlky v nahrávce."""
    v = re.findall(r"[^.!?…]+[.!?…]+(?:\s|$)|[^.!?…]+$", text); v = [x.strip() for x in v if x.strip()]; k = []
    for x in v:
        if len(x) > 84:
            c = [m.start() + 1 for m in re.finditer(r"[,:;]\s", x)]; c = min(c, key=lambda i: abs(i - len(x) / 2)) if c else None
            k += [x[:c].strip(), x[c:].strip()] if c and 18 < c < len(x) - 18 else [x]
        else: k.append(x)
    o = []
    for x in k:
        if o and len(o[-1]) + len(x) < 62: o[-1] += " " + x
        else: o.append(x)
    if len(o) == 1: return [[od, od + delka + .3, radky(o[0])]]
    tich = ticha(f); n = [len(x) + 6 for x in o]; hr = [0.]
    for i in range(1, len(o)):
        t = delka * sum(n[:i]) / sum(n); kand = [(abs((a + b) / 2 - t) - min(b - a, .5) * 1.5, b - .04) for a, b in tich if hr[-1] + .5 < b < delka - .4]
        hr.append(min(kand)[1] if kand and min(kand)[0] < 1.2 else t)
    hr.append(delka + .3); return [[od + hr[i], od + hr[i + 1] - (.04 if i < len(o) - 1 else 0), radky(x)] for i, x in enumerate(o)]


def plan(kid):
    z, usek, celk = casy(kid); out, i, zpr = [], 0, []
    for n, d in enumerate(dily(kid)):
        f = f"{kid}_{n}.mp4"; cum = np.cumsum([x for _, x in d])
        s, konec = strihy(f"{D}/zabery/{f}", [float(x) for x in cum[:-1]]); hr = [0.] + [x[0] for x in s] + [konec]
        for j, (q, _) in enumerate(d):
            L = usek[q][1] - usek[q][0]; a, b = hr[j] + (2 / FPS if j else 0), hr[j + 1] - 2 / FPS; o = OPR.get(kid, {}).get(str(q), {})
            zab = {"soubor": o.get("soubor", f), "od": o.get("od", a), "ma": o.get("do", b) - o.get("od", a), "delka": L, "zisk": o.get("zisk", 0), "zvuk_od": o.get("zvuk_od"), "k": S[kid][q][0]}
            if zab["ma"] > L + .25 and "od" not in o: zab["od"] += min(.15, zab["ma"] - L)
            out.append(zab); zpr.append(f"{q}[{S[kid][q][0]}] {n}:{hr[j]:.2f}-{hr[j+1]:.2f} ma {zab['ma']:.1f}/{L:.1f}" + (f" střih×{s[j-1][1]}" if j else "") + (" KRÁTKÝ" if zab["ma"] < L - .02 else ""))
    print(kid, round(celk, 2), *zpr, sep="\n  "); return z, out, celk


def sestrih(kid):
    z, zab, celk = plan(kid); W = f"{D}/ven"; os.makedirs(W + "/web", exist_ok=True)
    pre, sek = HL.get(kid, (kid[:2], "uvod")); k = next(x for x in REP if x["id"] == (kid if kid != "finale" else "29-brno-stred"))
    r = [x for x in k["repliky"] if x["sekce"] == sek and x["mluveno"]]
    vst, f, n = [], [], 0
    # celkové snímky na hranicích, aby se nesčítala zaokrouhlení
    hr = [0]; t = 0
    for x in zab: t += x["delka"]; hr.append(round(t * FPS))
    for i, x in enumerate(zab):
        L = (hr[i + 1] - hr[i]) / FPS; q = max(1., L / x["ma"]); a, b = x["od"], x["od"] + L / q; za = a if x["zvuk_od"] is None else x["zvuk_od"]
        vst += ["-i", f"{D}/zabery/{x['soubor']}"]
        f.append(f"[{i}:v]trim={a:.4f}:{b + .2:.4f},setpts=(PTS-STARTPTS)*{q:.5f},fps={FPS},trim=end_frame={hr[i+1]-hr[i]},tpad=stop_mode=clone:stop=6,trim=end_frame={hr[i+1]-hr[i]},scale=1280:720,format=yuv420p,setpts=N/{FPS}/TB,settb=1/{FPS}[v{i}]")
        f.append(f"[{i}:a]atrim={za:.4f}:{za + b - a:.4f},asetpts=PTS-STARTPTS,atempo={1/q:.5f},aresample=48000,aformat=channel_layouts=stereo,volume={x['zisk']}dB,apad=whole_dur={L:.4f},atrim=0:{L:.4f},afade=t=in:d=0.06,afade=t=out:st={L-.06:.4f}:d=0.06[a{i}]")
    m = len(zab); C = hr[-1] / FPS
    f.append("".join(f"[v{i}]" for i in range(m)) + f"concat=n={m}:v=1:a=0,fade=t=in:d=0.4,fade=t=out:st={C-.5:.3f}:d=0.5[obraz]")
    f.append("".join(f"[a{i}]" for i in range(m)) + f"concat=n={m}:v=0:a=1,loudnorm=I=-27:TP=-6:LRA=11,aresample=48000,afade=t=in:d=0.4,afade=t=out:st={C-1:.3f}:d=1[ruch]")
    tit, hlas = [], []
    for j, (x, s) in enumerate(zip(r, z)):
        h = f"{pre}-{sek}-{x['i']}"; vst += ["-i", f"{D}/hlas/{h}.mp3"]
        f.append(f"[{m+j}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={round(s*1000)}:all=1[h{j}]")
        tit += [[*y, x["kdo"]] for y in titulky(x["text"], f"{D}/hlas/{h}.mp3", s, x["delka"])]
        hlas.append({"id": h, "od": s, "delka": x["delka"], "kdo": x["kdo"], "text": x["text"]})
    f.append("".join(f"[h{j}]" for j in range(len(r))) + f"amix=inputs={len(r)}:normalize=0,apad=whole_dur={C},atrim=0:{C},asplit[hl][klic]")
    f.append("[ruch]asplit[r1][r2];[r1][klic]sidechaincompress=threshold=0.02:ratio=5:attack=80:release=450[rt];[rt][hl]amix=inputs=2:normalize=0,alimiter=limit=0.9[mix]")
    M = f"{W}/_{kid}.mkv"
    ff(*vst, "-filter_complex", ";".join(f), "-map", "[obraz]", "-map", "[mix]", "-map", "[r2]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "10", "-c:a", "pcm_s16le", M)
    V = ["-metadata", f"comment={PUVOD}", "-metadata", f"title={'Finále' if kid=='finale' else k['nazev']}", "-c:v", "libx264", "-preset", "slow", "-profile:v", "high", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-r", FPS]
    ff("-i", M, "-map", "0:v", "-map", "0:a:0", *V, "-crf", 24, "-c:a", "aac", "-b:a", "128k", f"{W}/{kid}.mp4")
    ff("-i", M, "-map", "0:v", "-map", "0:a:0", *V, "-crf", 30, "-vf", "scale=640:360:flags=lanczos", "-ac", "1", "-c:a", "aac", "-b:a", "56k", f"{W}/web/{kid}.mp4")
    ff("-ss", f"{min(2, zab[0]['delka']/2):.2f}", "-i", M, "-frames:v", "1", "-vf", "scale=960:-1", "-q:v", "5", f"{W}/{kid}.jpg")
    for a, b in zip(tit, tit[1:]): a[1] = min(a[1], b[0] - .04)
    cas = lambda x: f"{int(x//3600):02d}:{int(x%3600//60):02d}:{x%60:06.3f}"
    open(f"{W}/{kid}.vtt", "w").write("WEBVTT\n\n" + "\n\n".join(f"{cas(a)} --> {cas(b)}\n<v {KDO.get(kid, {}).get(w, KDO['*'].get(w, w))}>{x}" for a, b, x, w in tit) + "\n")
    json.dump({"id": kid, "nazev": "Finále" if kid == "finale" else k["nazev"], "delka_s": round(C, 3), "smycka_s": 0, "snimku_za_s": FPS,
               "titulky": [{"od": round(a, 2), "do": round(b, 2), "text": x, "kdo": w, "jmeno": KDO.get(kid, {}).get(w, KDO["*"].get(w, w))} for a, b, x, w in tit],
               "hlas": hlas, "zabery": [{"replika": x["k"], "soubor": x["soubor"], "od": round(x["od"], 3), "delka": round((hr[i+1]-hr[i])/FPS, 3)} for i, x in enumerate(zab)]},
              open(f"{W}/{kid}.json", "w"), ensure_ascii=False, indent=1)
    # kontrolní arch: tři snímky z každého záběru
    c = [t for i in range(m) for t in (hr[i] + 3, (hr[i] + hr[i + 1]) // 2, hr[i + 1] - 4)]
    ff("-i", M, "-map", "0:v", "-vf", "select='" + "+".join(f"eq(n\\,{x})" for x in c) + f"',scale=426:240,tile=6x{math.ceil(len(c)/6)}", "-vsync", "0", "-frames:v", "1", "-q:v", "4", f"{W}/_{kid}.jpg")
    print(f"  {kid}: {C:.2f} s, titulků {len(tit)}, 720p {os.path.getsize(f'{W}/{kid}.mp4')/1e6:.1f} MB, web {os.path.getsize(f'{W}/web/{kid}.mp4')/1e6:.2f} MB")


if __name__ == "__main__":
    for x in sys.argv[1:]: sestrih(x)
