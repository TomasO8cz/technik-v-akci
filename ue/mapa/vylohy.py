"""Vlastní návrh výloh a vývěsních štítů: textury kreslené kódem, žádná cizí loga.

Výstup vedle vrstvy obchodů:
  styly.json            barvy cedule, výchozí nápis, textura výlohy a ikona pro každý typ
  textury/vyloha_*.png  výloha s dveřmi, 1024 × 640 (asi 3,2 × 2,4 m)
  textury/stit_*.png    vývěsní štít kolmo na fasádu, 256 × 256 s průhledností
Název provozovny dokreslí hra na ceduli nad výlohou.

Obrázek s ukázkou: python -I mapa/vylohy.py --nahled vylohy.png
"""
import argparse
import json
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))

# typ: (nápis, barva cedule, barva písma, písmo, rám výlohy, co je ve výloze, ikona štítu)
STYLY = {
    "potraviny": ("POTRAVINY", "#2f6b3a", "#fdf6e3", "bezpatkove", "#e8e4d8", "ovoce", "jablko"),
    "supermarket": ("SUPERMARKET", "#1f5c99", "#ffffff", "bezpatkove", "#b9bec2", "regaly", None),
    "pekarna": ("PEKÁRNA", "#6b4226", "#f7e3b5", "patkove", "#5a3a22", "pecivo", "chleb"),
    "cukrarna": ("CUKRÁRNA", "#b0567a", "#fff1f5", "patkove", "#f3dbe2", "pecivo", "salek"),
    "odevy": ("ODĚVY", "#1d1d1f", "#f2f2f2", "bezpatkove", "#2b2b2d", "odevy", "raminko"),
    "obuv": ("OBUV", "#4a2f2a", "#f4e9dc", "patkove", "#3a2b26", "obuv", None),
    "elektro": ("ELEKTRO", "#123a6b", "#ffd23f", "bezpatkove", "#c3c7cc", "elektro", "zarovka"),
    "drogerie": ("DROGERIE", "#7b2d8e", "#ffffff", "bezpatkove", "#d9d9dd", "regaly", None),
    "lekarna": ("LÉKÁRNA", "#f4f6f4", "#107a3d", "bezpatkove", "#e9ece9", "lekarna", "kriz"),
    "optika": ("OPTIKA", "#e9eef2", "#1c3d5a", "bezpatkove", "#9aa4ab", "regaly", None),
    "kvetinarstvi": ("KVĚTINY", "#2e5d45", "#fce9d2", "patkove", "#2e5d45", "kvetiny", "kvet"),
    "trafika": ("TRAFIKA", "#c4322b", "#ffffff", "bezpatkove", "#8d8f92", "regaly", None),
    "knihy": ("KNIHY", "#5b1f24", "#f1dfb5", "patkove", "#4a2a20", "knihy", "kniha"),
    "klenoty": ("KLENOTY", "#14213d", "#d9b65d", "patkove", "#14213d", "regaly", None),
    "sport": ("SPORT", "#e2672a", "#ffffff", "bezpatkove", "#45484c", "odevy", None),
    "nabytek": ("NÁBYTEK", "#3f4a3c", "#eee8da", "bezpatkove", "#54584f", "restaurace", None),
    "hobby": ("ŽELEZÁŘSTVÍ", "#e0a100", "#1a1a1a", "bezpatkove", "#5d5f63", "regaly", None),
    "domaci_potreby": ("DOMÁCÍ POTŘEBY", "#2b6777", "#ffffff", "bezpatkove", "#c8d0d0", "regaly", None),
    "zverimex": ("CHOVATELSKÉ POTŘEBY", "#4d7c32", "#fdf7e4", "bezpatkove", "#6d7f55", "regaly", None),
    "auto": ("AUTOSERVIS", "#23262b", "#ff6a3d", "bezpatkove", "#5a5f66", "regaly", None),
    "obchod": ("OBCHOD", "#5c6470", "#ffffff", "bezpatkove", "#a7abb0", "regaly", None),
    "kadernictvi": ("KADEŘNICTVÍ", "#2a2a33", "#f0c9d4", "patkove", "#d8d4d0", "kadernictvi", "nuzky"),
    "kosmetika": ("KOSMETIKA", "#d9a7a0", "#3a2226", "patkove", "#eadbd6", "kadernictvi", None),
    "fitness": ("FITNESS", "#111111", "#c6f432", "bezpatkove", "#303236", "odevy", None),
    "restaurace": ("RESTAURACE", "#3d2415", "#efd9a0", "patkove", "#4b2e1c", "restaurace", "pribor"),
    "obcerstveni": ("OBČERSTVENÍ", "#b3261e", "#fff3d6", "bezpatkove", "#6f7276", "restaurace", "pribor"),
    "kavarna": ("KAVÁRNA", "#1f3b35", "#e8d8b8", "patkove", "#24433c", "kavarna", "salek"),
    "bar": ("HOSPODA", "#4a1c12", "#f3c969", "patkove", "#3b2116", "bar", "pullitr"),
    "banka": ("BANKA", "#0f2d52", "#ffffff", "bezpatkove", "#98a2ad", "prazdna", None),
    "posta": ("ČESKÁ POŠTA", "#f2c200", "#12315e", "bezpatkove", "#c9a200", "prazdna", None),
    "sluzby": ("SLUŽBY", "#46586a", "#ffffff", "bezpatkove", "#b4bac0", "prazdna", None),
    "kultura": ("KULTURA", "#2b1b3d", "#f1e6ff", "patkove", "#3b2b4d", "prazdna", None),
    "nakupni_centrum": ("NÁKUPNÍ CENTRUM", "#202a33", "#ffffff", "bezpatkove", "#6c757d", "odevy", None),
    "cerpaci_stanice": ("ČERPACÍ STANICE", "#1b4f8a", "#ffffff", "bezpatkove", "#8d9298", "regaly", None),
    "trznice": ("TRŽNICE", "#3e6b2f", "#fff8e1", "patkove", "#6b5538", "ovoce", "jablko"),
}

W, H = 1024, 640
BARVY = ["#c0392b", "#2980b9", "#f1c40f", "#27ae60", "#8e44ad", "#e67e22", "#ecf0f1", "#16a085"]


def _shelves(d, box, rnd, item):
    x0, y0, x1, y1 = box
    for y in range(y0 + 130, y1 + 1, 130):
        d.rectangle([x0 + 12, y - 8, x1 - 12, y], fill="#8b7355")
        x = x0 + 24
        while x < x1 - 70:
            x += item(d, x, y - 8, rnd) + rnd.randint(6, 16)


def _box_item(d, x, y, rnd):
    w, h = rnd.randint(28, 56), rnd.randint(45, 100)
    d.rectangle([x, y - h, x + w, y], fill=rnd.choice(BARVY), outline="#00000055")
    d.rectangle([x + 5, y - h * 0.7, x + w - 5, y - h * 0.4], fill="#ffffffaa")
    return w


def _bread(d, x, y, rnd):
    w = rnd.randint(70, 110)
    d.ellipse([x, y - w * 0.55, x + w, y], fill=rnd.choice(["#c98a3d", "#b8742c", "#dba85a"]))
    for k in range(1, 4):
        d.line([x + w * k / 4 - 8, y - w * 0.45, x + w * k / 4 + 8, y - w * 0.2], fill="#f0d29a", width=5)
    return w


def _book(d, x, y, rnd):
    w, h = rnd.randint(16, 30), rnd.randint(70, 105)
    d.rectangle([x, y - h, x + w, y], fill=rnd.choice(BARVY))
    d.line([x + 4, y - h + 15, x + w - 4, y - h + 15], fill="#f5e6b8", width=4)
    return w


def _bottle(d, x, y, rnd):
    c = rnd.choice(["#2e5d34", "#6b3f1d", "#b07d2b", "#dfe8ea"])
    d.rounded_rectangle([x, y - 70, x + 28, y], 8, fill=c)
    d.rectangle([x + 9, y - 98, x + 19, y - 68], fill=c)
    return 28


def _shoe(d, x, y, rnd):
    c = rnd.choice(["#5a3825", "#1c1c1c", "#a53b32", "#d8c3a5", "#31456b"])
    d.pieslice([x, y - 55, x + 80, y + 40], 180, 270, fill=c)
    d.rounded_rectangle([x + 30, y - 28, x + 105, y], 14, fill=c)
    return 105


def _flower(d, x, y, rnd):
    d.polygon([(x + 8, y - 45), (x + 52, y - 45), (x + 44, y), (x + 16, y)], fill="#a0522d")
    for _ in range(14):
        cx, cy = x + rnd.randint(0, 60), y - rnd.randint(50, 110)
        d.line([x + 30, y - 45, cx, cy], fill="#3c7a3c", width=3)
        d.ellipse([cx - 10, cy - 10, cx + 10, cy + 10], fill=rnd.choice(["#e74c3c", "#f39cc3", "#f7d046", "#fff"]))
    return 62


def _content(d, kind, box, rnd):
    x0, y0, x1, y1 = box
    if kind in ("regaly", "lekarna"):
        _shelves(d, box, rnd, _box_item)
        if kind == "lekarna":
            cx, cy = (x0 + x1) // 2, y0 + 70
            d.rectangle([cx - 55, cy - 18, cx + 55, cy + 18], fill="#16a34a")
            d.rectangle([cx - 18, cy - 55, cx + 18, cy + 55], fill="#16a34a")
    elif kind == "pecivo":
        _shelves(d, box, rnd, _bread)
    elif kind == "knihy":
        _shelves(d, box, rnd, _book)
    elif kind == "obuv":
        _shelves(d, box, rnd, _shoe)
    elif kind == "kvetiny":
        _shelves(d, box, rnd, _flower)
    elif kind == "bar":
        _shelves(d, box, rnd, _bottle)
    elif kind == "ovoce":
        _shelves(d, (x0, y0, x1, y1 - 140), rnd, _box_item)
        for k in range(4):
            cx = x0 + 30 + k * (x1 - x0 - 60) // 4
            d.polygon([(cx, y1 - 90), (cx + 140, y1 - 90), (cx + 126, y1 - 4), (cx + 14, y1 - 4)], fill="#a67c52")
            color = ["#d6342c", "#f08c1e", "#7fb43a", "#f2cf2e"][k]
            for row in range(3):
                for i in range(5 - row):
                    d.ellipse([cx + 12 + i * 24 + row * 12, y1 - 115 - row * 20,
                               cx + 40 + i * 24 + row * 12, y1 - 87 - row * 20], fill=color, outline="#00000033")
    elif kind == "elektro":
        for k, (tx, ty, tw) in enumerate([(30, 40, 290), (350, 60, 220)]):          # televize
            d.rectangle([x0 + tx, y0 + ty, x0 + tx + tw, y0 + ty + tw * 0.6], fill="#111318", outline="#555", width=6)
            d.polygon([(x0 + tx + 12, y0 + ty + tw * 0.55), (x0 + tx + tw * 0.45, y0 + ty + 30),
                       (x0 + tx + tw * 0.7, y0 + ty + tw * 0.4), (x0 + tx + tw - 12, y0 + ty + tw * 0.55)],
                      fill=["#2e86c1", "#28b463"][k])
        for k in range(3):                                                             # pračky
            wx = x0 + 30 + k * 200
            d.rounded_rectangle([wx, y1 - 200, wx + 170, y1 - 8], 10, fill="#eef0f2", outline="#9aa0a6", width=4)
            d.ellipse([wx + 30, y1 - 150, wx + 140, y1 - 40], fill="#4b5560", outline="#c7ccd1", width=12)
            d.rectangle([wx + 14, y1 - 188, wx + 90, y1 - 170], fill="#9aa0a6")
        for k in range(5):                                                             # žárovky
            bx = x0 + 60 + k * 130
            d.line([bx, y0, bx, y0 + 22], fill="#333", width=4)
            d.ellipse([bx - 15, y0 + 18, bx + 15, y0 + 52], fill="#ffe27a")
    elif kind == "odevy":
        for k in range(3):
            cx = x0 + 120 + k * (x1 - x0 - 240) // 2
            c = rnd.choice(["#b03a2e", "#1f618d", "#d4ac0d", "#566573", "#e8e2d6", "#1e8449"])
            d.ellipse([cx - 28, y0 + 60, cx + 28, y0 + 120], fill="#d8c8b8")
            d.polygon([(cx - 80, y0 + 135), (cx + 80, y0 + 135), (cx + 110, y0 + 260), (cx + 70, y0 + 270),
                       (cx + 55, y0 + 200), (cx + 65, y0 + 340), (cx - 65, y0 + 340), (cx - 55, y0 + 200),
                       (cx - 70, y0 + 270), (cx - 110, y0 + 260)], fill=c)
            d.line([cx, y0 + 340, cx, y1 - 14], fill="#777", width=8)
            d.ellipse([cx - 60, y1 - 30, cx + 60, y1 - 6], fill="#666")
    elif kind in ("restaurace", "kavarna"):
        cloth = "#f3efe6" if kind == "restaurace" else "#7a5134"
        for k in range(3):
            cx = x0 + 120 + k * (x1 - x0 - 240) // 2
            d.line([cx, y0, cx, y0 + 80], fill="#222", width=4)
            d.pieslice([cx - 50, y0 + 55, cx + 50, y0 + 155], 180, 360, fill="#e0a43a")
            d.ellipse([cx - 85, y1 - 175, cx + 85, y1 - 130], fill=cloth)
            d.line([cx, y1 - 140, cx, y1 - 14], fill="#3a2a1c", width=14)
            for s in (-1, 1):
                d.rectangle([cx + s * 100 - 26, y1 - 130, cx + s * 100 + 26, y1 - 114], fill="#5a3a22")
                d.line([cx + s * 122, y1 - 220, cx + s * 122, y1 - 14], fill="#5a3a22", width=10)
                d.line([cx + s * 80, y1 - 120, cx + s * 80, y1 - 14], fill="#5a3a22", width=10)
            d.ellipse([cx - 14, y1 - 200, cx + 14, y1 - 165], fill="#fff", outline="#999")
    elif kind == "kadernictvi":
        for k in range(2):
            cx = x0 + 180 + k * 320
            d.rounded_rectangle([cx - 90, y0 + 40, cx + 90, y0 + 280], 60, fill="#cfe3ea", outline="#8a6d4b", width=10)
            d.rounded_rectangle([cx - 60, y1 - 190, cx + 60, y1 - 70], 25, fill="#2b2b30")
            d.line([cx, y1 - 70, cx, y1 - 14], fill="#888", width=14)
            d.ellipse([cx - 55, y1 - 28, cx + 55, y1 - 6], fill="#777")


def storefront(typ, seed=1):
    _text, _bg, _fg, _font, frame, kind, _icon = STYLY[typ]
    rnd = random.Random(f"{typ}{seed}")
    img = Image.new("RGB", (W, H), frame)
    d = ImageDraw.Draw(img, "RGBA")
    warm = kind in ("restaurace", "kavarna", "bar", "pecivo")
    window = (34, 30, 690, H - 84)
    d.rectangle(window, fill="#6d5640" if warm else "#aebcc4")
    d.rectangle([window[0], window[1], window[2], window[1] + 120], fill="#00000030")
    _content(d, kind, window, rnd)
    door = (728, 30, W - 34, H - 12)
    d.rectangle(door, fill="#3c4750")
    d.rectangle([door[0] + 18, door[1] + 18, door[2] - 18, door[3] - 70], fill="#8fa3ae")
    d.rectangle([door[0] + 34, door[1] + 260, door[0] + 46, door[1] + 370], fill="#d9d9d9")
    for x0, y0, x1, y1 in (window, (door[0] + 18, door[1] + 18, door[2] - 18, door[3] - 70)):   # odlesk skla
        for off, width, alpha in ((0.15, 70, 34), (0.45, 30, 24), (0.8, 110, 18)):
            sx = x0 + (x1 - x0) * off
            d.polygon([(sx, y0), (sx + width, y0), (max(sx + width - 150, x0), y1), (max(sx - 150, x0), y1)],
                      fill=(255, 255, 255, alpha))
        d.rectangle([x0, y0, x1, y1], outline="#1f2326", width=8)
    d.line([window[0] + 328, window[1], window[0] + 328, window[3]], fill="#1f2326", width=8)
    d.rectangle([34, H - 76, 690, H - 12], fill="#00000055")                                     # sokl
    return img


def blade_sign(typ):
    _text, bg, fg, _font, _frame, _kind, icon = STYLY[typ]
    img = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([8, 8, 248, 248], fill=bg, outline=fg, width=10)
    if icon == "chleb":
        d.ellipse([48, 80, 208, 180], fill=fg)
        for x in (88, 124, 160):
            d.line([x - 8, 98, x + 12, 134], fill=bg, width=10)
    elif icon == "jablko":
        d.ellipse([62, 82, 138, 196], fill=fg)
        d.ellipse([118, 82, 194, 196], fill=fg)
        d.line([128, 92, 144, 46], fill=fg, width=12)
    elif icon == "zarovka":
        d.ellipse([76, 40, 180, 148], fill=fg)
        d.rectangle([102, 130, 154, 180], fill=fg)
        for y in (188, 204):
            d.line([104, y, 152, y], fill=fg, width=10)
        d.line([112, 100, 128, 130, 144, 100], fill=bg, width=8)
    elif icon == "raminko":
        d.arc([108, 56, 152, 100], 160, 100, fill=fg, width=12)
        d.line([128, 100, 128, 116], fill=fg, width=12)
        d.line([128, 116, 46, 170, 210, 170, 128, 116], fill=fg, width=12, joint="curve")
    elif icon == "kriz":
        d.rectangle([60, 104, 196, 152], fill=fg)
        d.rectangle([104, 60, 152, 196], fill=fg)
    elif icon == "salek":
        d.pieslice([60, 40, 170, 190], 0, 180, fill=fg)
        d.rectangle([60, 100, 170, 118], fill=fg)
        d.arc([150, 108, 205, 160], 270, 90, fill=fg, width=12)
        d.line([50, 204, 190, 204], fill=fg, width=12)
        for x in (90, 115, 140):
            d.line([x, 56, x + 8, 72, x, 90], fill=fg, width=7)
    elif icon == "pullitr":
        d.rectangle([76, 90, 162, 200], fill=fg)
        d.arc([142, 108, 200, 176], 270, 90, fill=fg, width=14)
        for x in (74, 100, 128):
            d.ellipse([x, 62, x + 42, 104], fill="#fff8e7")
    elif icon == "pribor":
        d.line([92, 130, 92, 204], fill=fg, width=16)
        for x in (72, 92, 112):
            d.line([x, 52, x, 112], fill=fg, width=9)
        d.rectangle([68, 104, 116, 132], fill=fg)
        d.pieslice([136, 46, 196, 190], 90, 270, fill=fg)
        d.line([164, 130, 164, 204], fill=fg, width=16)
    elif icon == "nuzky":
        d.line([80, 52, 164, 172], fill=fg, width=14)
        d.line([176, 52, 92, 172], fill=fg, width=14)
        for x in (58, 150):
            d.ellipse([x, 158, x + 48, 206], outline=fg, width=12)
    elif icon == "kvet":
        for x, y in ((128, 70), (175, 108), (158, 166), (98, 166), (81, 108)):
            d.ellipse([x - 30, y - 30, x + 30, y + 30], fill=fg)
        d.ellipse([104, 98, 152, 146], fill="#e0a100")
    elif icon == "kniha":
        d.polygon([(48, 72), (122, 90), (122, 196), (48, 178)], fill=fg)
        d.polygon([(208, 72), (134, 90), (134, 196), (208, 178)], fill=fg)
    return img


def build(outdir):
    tex = outdir / "textury"
    tex.mkdir(parents=True, exist_ok=True)
    styles = {}
    for typ, (text, bg, fg, font, frame, _kind, icon) in STYLY.items():
        storefront(typ).save(tex / f"vyloha_{typ}.png")
        styles[typ] = {"napis": text, "cedule": bg, "pismo_barva": fg, "pismo": font, "ram": frame,
                       "vyloha": f"textury/vyloha_{typ}.png"}
        if icon:
            blade_sign(typ).save(tex / f"stit_{typ}.png")
            styles[typ]["stit"] = f"textury/stit_{typ}.png"
    (outdir / "styly.json").write_text(json.dumps(styles, ensure_ascii=False, indent=1), encoding="utf-8")


def font(kind, size):
    for name in (("DejaVuSerif-Bold.ttf", "timesbd.ttf") if kind == "patkove" else
                 ("DejaVuSans-Bold.ttf", "arialbd.ttf")):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size)


def preview(path, types=("potraviny", "pekarna", "elektro", "odevy", "restaurace", "kavarna")):
    """Sestaví ukázku: cedule s nápisem, výloha a vývěsní štít pro vybrané typy."""
    cw, ch, pad = 1200, 800, 30
    sheet = Image.new("RGB", (pad + 2 * (cw + pad), pad + ((len(types) + 1) // 2) * (ch + pad)), "#d9d4ca")
    for k, typ in enumerate(types):
        text, bg, fg, kind, _frame, _content_kind, icon = STYLY[typ]
        card = Image.new("RGB", (cw, ch), "#cdbb9c")
        d = ImageDraw.Draw(card)
        d.rectangle([20, 20, W + 20, 140], fill=bg)
        size = 76
        while d.textlength(text, font=font(kind, size)) > W - 60:
            size -= 4
        d.text((20 + W / 2, 80), text, font=font(kind, size), fill=fg, anchor="mm")
        card.paste(storefront(typ), (20, 140))
        if icon:
            d.line([W + 20, 190, W + 150, 190], fill="#222", width=8)
            sign = blade_sign(typ).resize((140, 140))
            card.paste(sign, (W + 30, 195), sign)
        sheet.paste(card, (pad + (k % 2) * (cw + pad), pad + (k // 2) * (ch + pad)))
    sheet.resize((sheet.width // 2, sheet.height // 2)).save(path, quality=90)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--nahled", required=True, help="kam uložit obrázek s ukázkou")
    preview(ap.parse_args().nahled)
