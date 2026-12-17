"""Sestaví v2 do jednoho HTML souboru (mapa, modely, dabing i hudba uvnitř).

Použití:  python3 build_html.py <music.js> [skladba.mp3 ...] <výstup.html>
  NO_VIDEO=1 python3 build_html.py ...   – bez vložených videí cut scén (hledají se ve video/ vedle stránky)
  skladby se berou ze složky hra/music/ (soukromé buildy); bez skladeb = veřejná verze.
"""
import base64, glob, os, json, sys

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hra") + "/"
musicjs, tracks, out = sys.argv[1], sys.argv[2:-1], sys.argv[-1]
h = open(D + "index.html", encoding="utf-8").read()


def js(path):
    return "<script>\n" + open(path, encoding="utf-8").read().replace("</script", "<\\/script") + "\n</script>"


def b64(f, mime):
    return "data:%s;base64," % mime + base64.b64encode(open(f, "rb").read()).decode()


h = h.replace('<link rel="stylesheet" href="style.css">', "<style>\n" + open(D + "style.css", encoding="utf-8").read() + "\n</style>")
vd = {os.path.basename(f)[:-4]: b64(f, "audio/mpeg") for f in sorted(glob.glob(D + "voice/*.mp3"))}
md = {"music/" + t: b64(D + "music/" + t, "audio/mpeg") for t in tracks}
# NO_VIDEO=1: videa se nevkládají (online verze je má jako samostatné soubory vedle stránky)
vid = {} if os.environ.get("NO_VIDEO") else {os.path.relpath(f, D): b64(f, "video/mp4") for f in sorted(glob.glob(D + "video/*.mp4"))}
models = {}
for f in sorted(glob.glob(D + "models/**/*.glb", recursive=True)):
    models[os.path.relpath(f, D)] = b64(f, "model/gltf-binary")
for f in sorted(glob.glob(D + "models/*.json")):
    models[os.path.relpath(f, D)] = json.load(open(f, encoding="utf-8"))
for p in ["lib/three.min.js", "lib/GLTFLoader.js", "lib/SkeletonUtils.js", "questions.js", "story.js", "game.js"]:
    h = h.replace('<script src="%s"></script>' % p, js(D + p))
h = h.replace('<script src="voices.js"></script>', js(D + "voices.js") + "\n<script>const VOICE_DATA = " + json.dumps(vd) + ";</script>")
h = h.replace('<script src="music.js"></script>', js(musicjs) + "\n<script>const MUSIC_DATA = " + json.dumps(md) + ";</script>")
h = h.replace('<script src="boot.js"></script>', "<script>const VIDEO_DATA = " + json.dumps(vid) + ";</script>\n<script>const MODEL_DATA = " + json.dumps(models, ensure_ascii=False) + ";</script>\n" + js(D + "boot.js"))
ic = base64.b64encode(open(D + "icons/icon-192.png", "rb").read()).decode()
h = h.replace('  <link rel="manifest" href="manifest.webmanifest">\n', "").replace('href="icons/icon-192.png"', 'href="data:image/png;base64,' + ic + '"')
h = h.replace('  <link rel="apple-touch-icon" href="icons/icon-512.png">\n', "")
assert '<script src="' not in h, [l for l in h.splitlines() if '<script src="' in l]
open(out, "w", encoding="utf-8").write(h)
print(out, round(len(h) / 1048576, 1), "MB")
