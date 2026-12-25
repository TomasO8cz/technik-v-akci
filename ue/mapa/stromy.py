"""Stromy: městský pasport zeleně (druh stromu) + koruny z digitálního modelu povrchu.

Pasport má jen stromy na městské zeleni. Zahrady, dvory a lesy se doplní z rozdílu
DMP - DMT: kde je nad zemí něco zeleného vyššího než 2,5 m a není to budova, je to koruna.
"""
import numpy as np
from PIL import Image, ImageDraw

from spolecne import (BLOCK, HMARGIN, RAW, SRC, block_bounds, block_box, block_name, point, polygons_of,
                      write_geojson)

GREEN_CLASSES = ("les", "zahrada", "travnik", "kere", "louka", "zivy_plot", "zahon")


def mask_from(polys, x0, y1, size, grow=0.0):
    img = Image.new("1", (size, size), 0)
    d = ImageDraw.Draw(img)
    for g in polys:
        if grow:
            g = g.buffer(grow, quad_segs=1)
        for p in polygons_of(g):
            c = np.asarray(p.exterior.coords)
            d.polygon(list(zip(c[:, 0] - x0, y1 - c[:, 1])), fill=1)
    return np.array(img, dtype=bool)


def ortho_path(block):
    for p in (RAW / "ortho" / f"{block_name(block)}.jpg", SRC / "ortho" / f"{block_name(block)}.jpg"):
        if p.exists():
            return p
    return None


def ortho_1m(block):
    """Ortofoto bloku v rastru 1 m se stejným přesahem jako výšky (RGB int16)."""
    p = ortho_path(block)
    if p is None:
        return None
    a = np.asarray(Image.open(p).convert("RGB").resize((BLOCK, BLOCK), Image.BOX), dtype=np.int16)
    return np.pad(a, ((HMARGIN, HMARGIN), (HMARGIN, HMARGIN), (0, 0)), mode="edge")


def shifted_max(a, r):
    out = a
    for axis in (0, 1):
        acc = out
        for s in range(1, r + 1):
            acc = np.maximum(acc, np.maximum(np.roll(out, s, axis), np.roll(out, -s, axis)))
        out = acc
    return out


def median3(a):
    stack = np.stack([np.roll(np.roll(a, i, 0), j, 1) for i in (-1, 0, 1) for j in (-1, 0, 1)])
    return np.median(stack, axis=0)


class Grid:
    """Jednoduchý prostorový hash pro hledání sousedů."""

    def __init__(self, cell):
        self.cell, self.d = cell, {}

    def add(self, x, y, item):
        self.d.setdefault((int(x // self.cell), int(y // self.cell)), []).append((x, y, item))

    def near(self, x, y, radius):
        c, r = int(x // self.cell), int(y // self.cell)
        k = int(radius // self.cell) + 1
        for i in range(c - k, c + k + 1):
            for j in range(r - k, r + k + 1):
                for px, py, item in self.d.get((i, j), ()):
                    dist = (px - x) ** 2 + (py - y) ** 2
                    if dist <= radius * radius:
                        yield dist, item, px, py


def detect(ndsm, veg, forest):
    """Vrcholy korun: (sloupec, řádek, výška, poloměr koruny) v pixelech 1 m."""
    h = np.where(veg, ndsm, 0).astype(np.float32)
    s = (h + np.roll(h, 1, 0) + np.roll(h, -1, 0) + np.roll(h, 1, 1) + np.roll(h, -1, 1)) / 5
    peak = (s >= shifted_max(s, 2) - 1e-4) & (s >= 2.8) & (h >= 3)
    rows, cols = np.nonzero(peak)
    heights = shifted_max(h, 1)[rows, cols]
    order = np.argsort(-heights, kind="stable")
    grid, tops = Grid(8), []
    n = ndsm.shape[0]
    dirs = [(np.cos(a), np.sin(a)) for a in np.arange(8) * np.pi / 4]
    for i in order:
        r, c, height = int(rows[i]), int(cols[i]), float(min(heights[i], 40.0))
        gap = min(max(0.22 * height + 1.2, 2.5), 6.0)
        if forest[r, c]:
            gap = max(gap, 7.0)          # v lese stačí řidší výsadba, ať hra stíhá
        if next(grid.near(c, r, gap), None) is not None:
            continue
        limit = max(2.0, 0.45 * height)
        reach = []
        for dx, dy in dirs:
            step = 1
            while step < 8:
                x, y = int(round(c + dx * step)), int(round(r + dy * step))
                if not (0 <= x < n and 0 <= y < n) or h[y, x] < limit:
                    break
                step += 1
            reach.append(step - 0.5)
        radius = float(np.clip(np.mean(reach), 1.0, 0.35 * height + 1.5))
        grid.add(c, r, len(tops))
        tops.append((c, r, height, radius))
    return tops


def build(block, data, parts, dmt, dmp, outdir):
    """parts = plochy z povrchy.build; dmt, dmp = výškové rastry bloku."""
    x0, y0, x1, y1 = block_bounds(block, HMARGIN)
    size = int(x1 - x0)
    area = block_box(block, HMARGIN)
    ndsm = np.nan_to_num(dmp.a - dmt.a)
    ndsm[(ndsm < 0) | (ndsm > 60)] = 0
    ndsm = median3(ndsm).astype(np.float32)      # odstraní dráty, sloupy a jiné tenké věci

    buildings = [g for g, _ in data["pruzkum_budov"].items(area)] + [g for g, _ in data["osm_buildings"].items(area)]
    houses = mask_from(buildings, x0, y1, size, grow=1.2)
    green = mask_from([p for t in GREEN_CLASSES for p in parts.get(t, [])], x0, y1, size)
    forest = mask_from(parts.get("les", []), x0, y1, size)
    ortho = ortho_1m(block)
    if ortho is not None:
        r, g, b = ortho[..., 0], ortho[..., 1], ortho[..., 2]
        leaf = (2 * g - r - b) > 12
    else:
        leaf = np.zeros_like(green)
    veg = (ndsm >= 2.5) & ~houses & (leaf | green)
    tops = detect(ndsm, veg, forest)

    grid = Grid(8)
    for i, (c, r, _h, _rad) in enumerate(tops):
        grid.add(x0 + c + 0.5, y1 - r - 0.5, i)
    used, feats = set(), []
    bx0, by0, bx1, by1 = block_bounds(block)

    def inside(x, y):
        return bx0 <= x < bx1 and by0 <= y < by1

    for g, p in data["stromy_kere"].items(block_box(block)):
        kind = p.get("druh_bio_kod") or ""
        typ = "ker" if "keř" in kind else "parez" if "Pařez" in kind else "strom"
        leaves = "jehlicnaty" if "jehličn" in kind else "listnaty" if "listn" in kind else None
        for pt in getattr(g, "geoms", [g]):
            x, y = pt.x, pt.y
            if not inside(x, y):
                continue
            height = crown = None
            if typ == "strom":
                near = sorted((d, i) for d, i, _x, _y in grid.near(x, y, 4.0) if i not in used)
                if near:
                    i = near[0][1]
                    used.add(i)
                    height, crown = tops[i][2], 2 * tops[i][3]
            if height is None:
                c, r = int(x - x0), int(y1 - y)
                local = ndsm[max(r - 1, 0):r + 2, max(c - 1, 0):c + 2]
                measured = float(local.max()) if local.size else 0.0
                height = {"strom": measured if measured >= 2 else 4.0, "ker": min(max(measured, 0.8), 3.0),
                          "parez": 0.4}[typ]
                crown = {"strom": 0.55 * height + 1.0, "ker": 1.5, "parez": 0.6}[typ]
            feats.append(point(x, y, dmt.at(x, y), typ=typ, vyska=round(float(height), 1),
                               koruna=round(float(crown), 1), list=leaves, druh=p.get("nazev_cz"),
                               latin=p.get("nazev"), zdroj="pasport"))
    for i, (c, r, height, radius) in enumerate(tops):
        x, y = x0 + c + 0.5, y1 - r - 0.5
        if i in used or not inside(x, y):
            continue
        feats.append(point(x, y, dmt.at(x, y), typ="strom", vyska=round(height, 1),
                           koruna=round(2 * radius, 1), les=True if forest[r, c] else None, zdroj="dmp"))
    write_geojson(outdir / f"{block_name(block)}.geojson", feats)
    return len(feats)
