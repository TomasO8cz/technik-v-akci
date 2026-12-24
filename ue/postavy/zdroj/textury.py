"""Úprava textur: přebarvení látek, odstranění log, zapečení stínů, převod normál pro UE (DirectX)."""
import os, colorsys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

SIZE = 2048


def load(p, size=SIZE, mode="RGB"):
    im = Image.open(p)
    if im.mode == "LA" and mode == "L":
        im = im.convert("RGBA").convert("L")
    return np.asarray(im.convert(mode).resize((size, size), Image.LANCZOS)).astype(np.float32) / 255


def save(a, p, q=92):
    im = Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8))
    if p.endswith(".jpg"):
        im.save(p, quality=q, subsampling=0)
    else:
        im.save(p, optimize=True)
    return p


def hsv(a):
    mx = a.max(2); mn = a.min(2); d = mx - mn + 1e-6
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) / 6
    return h, np.where(mx > 0, d / np.maximum(mx, 1e-6), 0), mx


def blur(m, r):
    return np.asarray(Image.fromarray((np.clip(m, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r))).astype(np.float32) / 255


def noise(size=SIZE, seed=1, amp=.05):
    """Jemná tkanina, aby jednobarevné plochy nepůsobily plastově."""
    r = np.random.default_rng(seed)
    n = r.normal(0, 1, (size, size)).astype(np.float32)
    k = np.array([1, 2, 1]) / 4
    n = np.apply_along_axis(lambda v: np.convolve(v, k, "same"), 0, n)
    y, x = np.mgrid[0:size, 0:size]
    w = (((x + y) // 2) % 4 < 2).astype(np.float32) - .5
    big = np.asarray(Image.fromarray((r.random((48, 48)) * 255).astype(np.uint8)).resize((size, size), Image.BICUBIC)).astype(np.float32) / 255 - .5
    return 1 + amp * (.5 * n + .5 * w) + amp * 1.2 * big


def rgb(c):
    return np.array(c, dtype=np.float32) / 255


def tint(a, mask, color, detail=1., keep=None):
    """Přebarví masku na barvu a nechá původní švy a záhyby (poměr jasu k mediánu)."""
    L = a @ np.array([.3, .59, .11], dtype=np.float32)
    med = np.median(L[mask > .5]) if (mask > .5).any() else .5
    k = np.clip(L / max(med, 1e-3), .25, 1.7) ** detail
    t = np.clip(rgb(color)[None, None] * k[..., None], 0, 1)
    m = mask[..., None]
    return a * (1 - m) + t * m


def flat(a, mask, color, seed=1, amp=.05):
    t = rgb(color)[None, None] * noise(a.shape[0], seed, amp)[..., None]
    m = mask[..., None]
    return a * (1 - m) + t * m


def rect(x0, y0, x1, y1, size=SIZE, soft=0):
    m = np.zeros((size, size), np.float32); m[int(y0 * size):int(y1 * size), int(x0 * size):int(x1 * size)] = 1
    return blur(m, soft) if soft else m


def ao(a, p, k=.6, size=SIZE):
    o = load(p, size, "L"); return a * (1 - k + k * o)[..., None]


def normal_dx(src, dst, size=SIZE, strength=1., q=94):
    """OpenGL → DirectX (UE): otočí zelený kanál."""
    a = load(src, size) * 2 - 1
    a[..., :2] *= strength; a[..., 2] = np.sqrt(np.clip(1 - (a[..., :2] ** 2).sum(2), 0.02, 1))
    a[..., 1] *= -1
    return save(a * .5 + .5, dst, q)


def font(sz, bold=True):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default(sz)


# ---------------------------------------------------------------- paleta doplňků (jedna textura pro všechny postavy)
PALETA = {
    # název: (barva, drsnost, kov)
    "zluta": ((245, 190, 20), .38, 0), "bila": ((236, 238, 240), .4, 0), "oranzova": ((240, 104, 22), .5, 0), "cervena": ((196, 34, 32), .42, 0),
    "modra": ((28, 88, 190), .45, 0), "tyrkys": ((24, 170, 180), .45, 0), "zelena": ((60, 150, 60), .5, 0), "reflex_zluta": ((206, 238, 30), .7, 0),
    "reflex_oranz": ((255, 112, 24), .7, 0), "odraz": ((200, 205, 210), .28, .55), "cerna": ((24, 25, 28), .6, 0), "seda": ((92, 97, 104), .6, 0),
    "svetleseda": ((165, 170, 176), .55, 0), "kuze": ((98, 60, 34), .62, 0), "kuze_tmava": ((52, 36, 26), .6, 0), "ocel": ((178, 182, 188), .28, 1),
    "mosaz": ((206, 160, 70), .3, 1), "antracit": ((44, 48, 54), .5, .2), "guma": ((16, 16, 18), .85, 0), "sklo": ((30, 40, 52), .08, 0),
    "displej": ((120, 190, 150), .15, 0), "ruzova": ((226, 82, 140), .5, 0), "fialova": ((112, 72, 190), .5, 0), "namornicka": ((26, 38, 70), .7, 0),
    "robot_bila": ((226, 231, 236), .3, .1), "robot_oranz": ((244, 124, 24), .32, .1), "kloub": ((58, 62, 70), .38, .85), "svit_tyrkys": ((60, 235, 255), .3, 0),
    "svit_zluta": ((255, 226, 80), .3, 0), "svit_cervena": ((255, 70, 50), .3, 0), "khaki": ((128, 116, 84), .75, 0), "platno": ((70, 78, 66), .8, 0),
}
GRID = 8


def palette_uv(name):
    i = list(PALETA).index(name)
    return ((i % GRID + .5) / GRID, 1 - (i // GRID + .5) / GRID)


def write_palette(d):
    n = 256; c = n // GRID
    bc = np.zeros((n, n, 3), np.float32); orm = np.zeros((n, n, 3), np.float32); em = np.zeros((n, n, 3), np.float32)
    orm[..., 0] = 1
    for i, (k, (col, r, m)) in enumerate(PALETA.items()):
        y, x = i // GRID * c, i % GRID * c
        bc[y:y + c, x:x + c] = rgb(col); orm[y:y + c, x:x + c] = (1, r, m)
        if k.startswith("svit_") or k == "displej":
            em[y:y + c, x:x + c] = rgb(col) * (1 if k != "displej" else .25)
    return (save(bc, os.path.join(d, "T_Doplnky_BC.png")), save(orm, os.path.join(d, "T_Doplnky_ORM.png")), save(em, os.path.join(d, "T_Doplnky_E.png")))


# ---------------------------------------------------------------- potisky (jeden atlas s průhledností)
def blesk(d, x, y, s, fill):
    d.polygon([(x + s * a, y + s * b) for a, b in ((.58, 0), (.18, .56), (.46, .56), (.36, 1), (.82, .40), (.53, .40), (.70, 0))], fill=fill)


POTISKY = {}


def write_prints(d):
    n = 1024; im = Image.new("RGBA", (n, n), (255, 255, 255, 0)); g = ImageDraw.Draw(im)
    def reg(k, x0, y0, x1, y1): POTISKY[k] = (x0 / n, 1 - y1 / n, x1 / n, 1 - y0 / n)
    def text(k, s, y, h, col):
        f = font(int(h * .92)); w = g.textlength(s, font=f); b = g.textbbox((0, 0), s, font=f); x0, x1 = 16, 496
        f = font(int(h * .92 * min(1, (x1 - x0 - 12) / w))); w = g.textlength(s, font=f); b = g.textbbox((0, 0), s, font=f)
        g.text(((x0 + x1 - w) / 2, y + (h - (b[3] - b[1])) / 2 - b[1]), s, font=f, fill=col); reg(k, x0, y, x1, y + h)
    text("TECHNIK", "TECHNIK", 10, 100, (245, 247, 250, 255)); text("ELEKTRO", "ELEKTRO", 120, 100, (24, 26, 32, 255)); text("REVIZE", "REVIZE", 230, 100, (24, 26, 32, 255))
    text("ENERGETIKA", "ENERGETIKA", 340, 90, (24, 26, 32, 255)); text("SOLAR", "SOLÁR", 440, 100, (24, 26, 32, 255)); text("SITE", "SÍTĚ", 550, 100, (245, 247, 250, 255))
    # odznak s bleskem
    g.ellipse((530, 10, 770, 250), fill=(250, 200, 30, 255)); g.ellipse((546, 26, 754, 234), fill=(24, 28, 40, 255)); blesk(g, 566, 46, 168, (250, 200, 30, 255)); reg("odznak", 526, 6, 774, 254)
    # velký blesk pro Kapitána Volta
    blesk(g, 780, 8, 240, (255, 214, 40, 255)); reg("blesk", 800, 6, 1000, 250)
    # plošný spoj na tričko
    c = (90, 240, 190, 255); r = np.random.default_rng(4); X, Y, S = 530, 270, 240
    g.rounded_rectangle((X + 78, Y + 78, X + 162, Y + 162), 8, outline=c, width=7); g.rounded_rectangle((X + 98, Y + 98, X + 142, Y + 142), 4, fill=c)
    for i in range(5):
        p = 88 + i * 16
        for (x0, y0, dx, dy) in ((X + p, Y + 78, 0, -1), (X + p, Y + 162, 0, 1), (X + 78, Y + p, -1, 0), (X + 162, Y + p, 1, 0)):
            l1 = 14 + 8 * abs(i - 2); k = (i - 2) * 14; l2 = 70 - l1 - abs(k) * .6; q = [(x0, y0), (x0 + dx * l1, y0 + dy * l1)]
            q.append((q[-1][0] + (dx * abs(k) if dx else k), q[-1][1] + (dy * abs(k) if dy else k))); q.append((q[-1][0] + dx * l2 * .5, q[-1][1] + dy * l2 * .5)); g.line(q, fill=c, width=4, joint="curve")
            e = q[-1]; g.ellipse((e[0] - 7, e[1] - 7, e[0] + 7, e[1] + 7), outline=c, width=4)
    reg("spoj", X - 8, Y - 8, X + S + 8, Y + S + 8)
    # wifi / síť
    X, Y = 800, 280; w = (245, 247, 250, 255); P = [(X + 100, Y + 30), (X + 30, Y + 100), (X + 170, Y + 100), (X + 60, Y + 180), (X + 140, Y + 180)]
    for a in range(5):
        for b in range(a): g.line((P[a], P[b]), fill=w, width=5)
    for p in P: g.ellipse((p[0] - 16, p[1] - 16, p[0] + 16, p[1] + 16), fill=(24, 170, 180, 255), outline=w, width=5)
    reg("mesh", X, Y, X + 200, Y + 210)
    # vločka
    X, Y, c = 640, 660, (250, 250, 252, 255); import math as M
    for i in range(6):
        a = i * M.pi / 3; e = (X + 110 * M.cos(a), Y + 110 * M.sin(a)); g.line((X, Y, *e), fill=c, width=10)
        for q in (.5, .75):
            for s in (-1, 1): o = (X + 110 * q * M.cos(a), Y + 110 * q * M.sin(a)); g.line((*o, o[0] + 34 * M.cos(a + s * .9), o[1] + 34 * M.sin(a + s * .9)), fill=c, width=8)
    reg("vlocka", X - 122, Y - 122, X + 122, Y + 122)
    a = np.asarray(im).astype(np.float32) / 255; solid = a[..., 3:] > .02; rgb_ = a[..., :3].copy(); im.close()
    # barva pod průhledností = barva okolí, ať na hraně není světlý lem
    base = Image.fromarray((np.dstack([rgb_ * solid, solid.astype(np.float32)]) * 255).astype(np.uint8)); bl = np.asarray(base.filter(ImageFilter.GaussianBlur(6))).astype(np.float32) / 255
    fill = bl[..., :3] / np.maximum(bl[..., 3:], 1e-3); a = np.dstack([np.where(solid, rgb_, np.clip(fill, 0, 1)), a[..., 3]])
    return save(a, os.path.join(d, "T_Potisky_BC.png"))
