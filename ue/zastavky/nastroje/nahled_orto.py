#!/usr/bin/env python3
"""Kontrola od oka: nástupiště a mobiliář přes ortofoto ČÚZK (CC BY 4.0). Obrázky nepatří do repa.

    python nahled_orto.py VYSTUP.jpg INDEX [INDEX…]     # indexy zastávek z dpmb.json

Červeně hrana, žlutě plocha nástupiště, barevné body mobiliář, zelená šipka směr jízdy.
Potřebuje Pillow.
"""
import io
import json
import math
import os
import sys
import time
import urllib.parse
import urllib.request

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORTO = "https://ags.cuzk.gov.cz/arcgis1/rest/services/ORTOFOTO/MapServer/export"
BARVY = {"oznacnik": (0, 120, 255), "pristresek": (255, 0, 255), "lavicka": (160, 90, 20), "kos": (0, 220, 220),
         "zabradli": (255, 255, 255), "panel": (255, 128, 0), "automat": (0, 255, 0)}


def orto(e, n, r, px):
    q = urllib.parse.urlencode(dict(bbox=f"{e - r},{n - r},{e + r},{n + r}", bboxSR=5514, imageSR=5514,
                                    size=f"{px},{px}", format="jpg", f="image"))
    for i in range(4):
        try:
            req = urllib.request.Request(ORTO + "?" + q, headers={"User-Agent": "technik-v-akci-stops/1.0"})
            return Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=90).read())).convert("RGB")
        except Exception:
            time.sleep(3 * (i + 1))
    raise RuntimeError("ortofoto nejde stáhnout")


def load(name):
    return json.load(open(os.path.join(HERE, name), encoding="utf-8"))["features"]


def main():
    out, ids = sys.argv[1], [int(a) for a in sys.argv[2:]]
    zast, nast, mob = load("zastavky.geojson"), load("nastupiste.geojson"), load("mobiliar.geojson")
    by = {f["properties"]["zastavka"]: f for f in zast}
    px, r = 700, 32.0
    cols = min(3, len(ids))
    sheet = Image.new("RGB", (px * cols, px * math.ceil(len(ids) / cols)), "white")
    for k, i in enumerate(ids):
        z = by[i]
        e, n = z["geometry"]["coordinates"]
        im = orto(e, n, r, px)
        d = ImageDraw.Draw(im)

        def P(c):
            return ((c[0] - e + r) / (2 * r) * px, (n + r - c[1]) / (2 * r) * px)

        for f in nast:
            g = f["geometry"]
            if g["type"] == "Polygon":
                d.line([P(c) for c in g["coordinates"][0]], fill=(255, 230, 0), width=2)
        for f in nast:
            g = f["geometry"]
            if g["type"] == "LineString":
                d.line([P(c) for c in g["coordinates"]], fill=(255, 0, 0), width=3)
        for f in mob:
            x, y = P(f["geometry"]["coordinates"])
            if not (0 <= x < px and 0 <= y < px):
                continue
            p = f["properties"]
            c = BARVY[p["model"].split("_")[0]]
            a = math.radians(p["yaw_ue"])
            fx, fy = math.cos(a), math.sin(a)         # obrázek má y dolů jako Unreal
            if p["model"].startswith("pristresek"):
                L, W = p["delka_m"] / 2 * px / (2 * r), 0.75 * px / (2 * r)
                rohy = [(x + fx * W * a_ - fy * L * b_, y + fy * W * a_ + fx * L * b_)
                        for a_, b_ in ((1, 1), (1, -1), (-1, -1), (-1, 1))]
                d.polygon(rohy, outline=c, width=2)
                d.line([(x, y), (x + fx * 14, y + fy * 14)], fill=c, width=2)
            else:
                s = 2 if p["model"] == "zabradli" else 5
                d.ellipse([x - s, y - s, x + s, y + s], outline=c, width=2)
        a = math.radians(z["properties"]["smer_ue"])
        x, y = P((e, n))
        d.line([(x, y), (x + 40 * math.cos(a), y + 40 * math.sin(a))], fill=(0, 255, 0), width=3)
        q = z["properties"]
        d.rectangle([0, 0, px, 16], fill=(0, 0, 0))
        try:
            pismo = ImageFont.truetype("DejaVuSans.ttf", 12)
        except OSError:
            pismo = ImageFont.load_default()
        d.text((4, 2), font=pismo, text=f"{i} {q['nazev']} [{q['typ']}] {'/'.join(q['druhy'])} odj {q['odjezdu_vsedni']} "
                       f"{'pristresek ' + q['pristresek']['typ'] + ' ' + q['pristresek']['zdroj'] if q['pristresek'] else 'bez pristresku'}",
               fill=(255, 255, 255))
        sheet.paste(im, ((k % cols) * px, (k // cols) * px))
    sheet.save(out, quality=88)
    print(out)


if __name__ == "__main__":
    main()
