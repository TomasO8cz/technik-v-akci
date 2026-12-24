"""Kontrolní obrázek: vrstvy mapy nakreslené přes ortofoto (vedle čistého ortofota).

  .venv/Scripts/python.exe -I mapa/nahled.py -297_-582 [--vyrez E N strana] [--out nahled.png]
"""
import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from povrchy import TRIDY  # noqa: E402
from spolecne import BLOCK, RAW  # noqa: E402
from stromy import ortho_path  # noqa: E402

BARVY = {"pole": (196, 170, 110), "louka": (150, 176, 96), "les": (54, 92, 52), "zahrada": (128, 160, 90),
         "travnik": (110, 180, 90), "kere": (62, 122, 62), "zivy_plot": (38, 98, 48), "zahon": (196, 100, 140),
         "hlina": (150, 122, 92), "sterk": (160, 150, 140), "pisek": (226, 206, 150), "mlat": (200, 150, 110),
         "umely_povrch": (190, 90, 70), "beton": (178, 178, 170), "dlazba": (206, 180, 160),
         "asfalt_plocha": (120, 120, 126), "parkoviste": (100, 104, 140), "chodnik": (214, 206, 196),
         "vozovka": (70, 70, 78), "koleje": (130, 90, 70), "schody": (240, 220, 120), "voda": (70, 120, 190)}
LINIE = {"obrubnik": (255, 255, 0), "obrubnik_snizeny": (255, 160, 0), "plot": (255, 255, 255),
         "zed": (255, 60, 60), "operna_zed": (200, 40, 40), "kolej_tram": (0, 0, 0),
         "kolej_zeleznice": (20, 20, 20), "trolej_tram": (0, 220, 255), "trolej_trolejbus": (0, 160, 255),
         "prevesny_drat": (0, 255, 220), "most": (255, 0, 255), "tunel": (120, 0, 160), "zivy_plot": (0, 90, 20)}
BODY = {"lampa": (255, 240, 0), "lampa_sadova": (255, 200, 0), "stozar_trakcni": (0, 255, 255),
        "lavicka": (160, 82, 45), "kos": (0, 0, 0), "kontejner": (0, 90, 255), "parkovaci_misto": (255, 255, 255),
        "hrob": (90, 90, 90)}


def load(layer, name):
    p = RAW / layer / f"{name}.geojson"
    return json.loads(p.read_text(encoding="utf-8"))["features"] if p.exists() else []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("blok")
    ap.add_argument("--vyrez", nargs=3, type=float, help="levý dolní roh E N a strana v metrech")
    ap.add_argument("--px", type=int, default=1400)
    ap.add_argument("--out", default="nahled.png")
    args = ap.parse_args()
    bx, by = (int(v) for v in args.blok.split("_"))
    e0, n0, side = args.vyrez or (bx * BLOCK, by * BLOCK, BLOCK)
    s = args.px / side

    def px(c):
        return (c[0] - e0) * s, (n0 + side - c[1]) * s

    ortho = Image.open(ortho_path((bx, by))).convert("RGB")
    ppm = ortho.width / BLOCK
    box = ((e0 - bx * BLOCK) * ppm, ((by + 1) * BLOCK - n0 - side) * ppm,
           (e0 - bx * BLOCK + side) * ppm, ((by + 1) * BLOCK - n0) * ppm)
    base = ortho.resize((args.px, args.px), Image.LANCZOS, box=box)
    img = base.copy()
    d = ImageDraw.Draw(img, "RGBA")
    for f in load("povrchy", args.blok):
        rings = f["geometry"]["coordinates"]
        color = BARVY[f["properties"]["typ"]]
        d.polygon([px(c) for c in rings[0]], fill=color + (215,))
        for hole in rings[1:]:
            pts = [px(c) for c in hole]
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            crop = (int(min(xs)), int(min(ys)), int(max(xs)) + 2, int(max(ys)) + 2)
            if crop[2] - crop[0] < 3 or crop[3] - crop[1] < 3:
                continue
            m = Image.new("L", (crop[2] - crop[0], crop[3] - crop[1]), 0)
            ImageDraw.Draw(m).polygon([(x - crop[0], y - crop[1]) for x, y in pts], fill=255)
            img.paste(base.crop(crop), crop[:2], m)
            d = ImageDraw.Draw(img, "RGBA")
    for f in load("znaceni", args.blok):
        d.polygon([px(c) for c in f["geometry"]["coordinates"][0]], fill=(255, 255, 255, 255))
    for f in load("linie", args.blok):
        typ = f["properties"]["typ"]
        if typ in LINIE:
            d.line([px(c) for c in f["geometry"]["coordinates"]], fill=LINIE[typ], width=max(1, int(s * 0.35)))
    trees = load("stromy", args.blok)
    for f in trees:
        x, y = px(f["geometry"]["coordinates"])
        r = max(1.5, f["properties"]["koruna"] / 2 * s)
        color = (30, 200, 60) if f["properties"]["zdroj"] == "pasport" else (170, 255, 120)
        d.ellipse([x - r, y - r, x + r, y + r], outline=color + (255,), width=1)
    for f in load("mobiliar", args.blok):
        typ = f["properties"]["typ"]
        x, y = px(f["geometry"]["coordinates"])
        r = max(1.5, 0.55 * s)
        d.ellipse([x - r, y - r, x + r, y + r], fill=BODY.get(typ, (255, 0, 0)) + (255,))
    both = Image.new("RGB", (args.px * 2 + 20, args.px), (255, 255, 255))
    both.paste(base, (0, 0))
    both.paste(img, (args.px + 20, 0))
    both.save(args.out)
    print(args.out, "tříd povrchu:", len(TRIDY))


if __name__ == "__main__":
    main()
