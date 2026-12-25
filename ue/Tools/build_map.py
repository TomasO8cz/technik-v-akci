"""Z dat v ue/_raw vyrobí dlaždice mapy do ue/Content/Data/map.

Souřadnice (metry, jako ve hře): x = E - E0 (východ), y = N0 - N (jih), z = výška Bpv.
Spouštět: .venv/Scripts/python.exe -I Tools/build_map.py [--only tx,ty;tx,ty]
"""
import argparse
import colorsys
import io
import json
import math
import struct
import sys
import time
import zlib
from collections import defaultdict
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None

UE = Path(__file__).resolve().parents[1]
RAW = UE / "_raw"
OUT = UE / "Content" / "Data" / "map"

E0, N0 = -598000.0, -1160000.0
TILE = 500.0
STEP = 4.0
NG = int(TILE / STEP) + 1
BLOCK = 2000.0
TEX_MARGIN = 48.0
TEX_PX = 1024

MAT_TERRAIN, MAT_WALL, MAT_ROOF, MAT_FLAT, MAT_WATER = range(5)

VDT = np.dtype([("p", "<f4", 3), ("n", "i1", 4), ("uv", "<f4", 2), ("c", "u1", 4)])
TRI = np.dtype([("bo", "u1"), ("type", "<u4"), ("nr", "<u4"), ("np", "<u4"), ("p", "<f8", (4, 3))])

FACADES = [(232, 226, 214), (226, 209, 172), (214, 186, 140), (222, 196, 182), (198, 206, 184),
           (192, 198, 204), (236, 233, 226), (201, 150, 118), (184, 172, 160), (233, 215, 190),
           (206, 214, 220), (216, 201, 150)]


def to_local(e, n):
    return e - E0, N0 - n


# ---------------------------------------------------------------- terén
def read_dmt(p):
    """Dlaždicový TIFF z ArcGIS vynechává prázdné dlaždice (offset 0). PIL z nich načte
    nesmysly, které dělaly v terénu stometrové špičky, proto se čte po dlaždicích ručně."""
    im = Image.open(p)
    t = im.tag_v2
    if 322 not in t:
        return np.array(im, dtype=np.float32)
    w, h, tw, th = t[256], t[257], t[322], t[323]
    b = p.read_bytes()
    dt = "<f4" if b[:2] == b"II" else ">f4"
    a = np.full((h, w), np.nan, np.float32)
    k = 0
    for y in range(0, h, th):
        for x in range(0, w, tw):
            if t[324][k] and t[325][k]:
                tile = np.frombuffer(b, dt, tw * th, t[324][k]).reshape(th, tw)
                a[y:y + th, x:x + tw] = tile[:h - y, :w - x]
            k += 1
    return a


class Terrain:
    """Výšková mřížka 4 m přes celé město; uzel (col,row) leží v x=col*4, y=row*4."""

    def __init__(self, blocks):
        xs, ys = [], []
        for bx, by in blocks:
            x, y = to_local(bx * BLOCK, (by + 1) * BLOCK)
            xs += [x, x + BLOCK]
            ys += [y, y + BLOCK]
        self.c0 = int(min(xs) // STEP)
        self.r0 = int(min(ys) // STEP)
        w = int(max(xs) // STEP) - self.c0 + 1
        h = int(max(ys) // STEP) - self.r0 + 1
        self.h = np.full((h, w), np.nan, dtype=np.float32)
        for bx, by in blocks:
            p = RAW / "dmt" / f"{bx}_{by}.tif"
            a = read_dmt(p)
            a[(a < 150) | (a > 600)] = np.nan  # Brno leží asi mezi 185 a 525 m
            x, y = to_local(bx * BLOCK, (by + 1) * BLOCK)
            c, r = int(x // STEP) - self.c0, int(y // STEP) - self.r0
            sub = self.h[r:r + a.shape[0], c:c + a.shape[1]]
            a = a[:sub.shape[0], :sub.shape[1]]
            np.copyto(sub, a, where=~np.isnan(a))
        self.known = ~np.isnan(self.h)
        self._fill()

    def _fill(self):
        """Díry (mimo data) doplní z okolí."""
        nan = np.isnan(self.h)
        if not nan.any():
            return
        med = float(np.nanmedian(self.h))
        for _ in range(200):
            nan = np.isnan(self.h)
            if not nan.any():
                break
            for axis, shift in ((0, 1), (0, -1), (1, 1), (1, -1)):
                nb = np.roll(self.h, shift, axis)
                m = np.isnan(self.h) & ~np.isnan(nb)
                self.h[m] = nb[m]
        self.h[np.isnan(self.h)] = med

    def has(self, x, y):
        """Je pod body opravdový výškopis (ne dopočtená díra)?"""
        c = np.clip(np.floor(np.asarray(x) / STEP).astype(np.int64) - self.c0, 0, self.h.shape[1] - 2)
        r = np.clip(np.floor(np.asarray(y) / STEP).astype(np.int64) - self.r0, 0, self.h.shape[0] - 2)
        return self.known[r, c] & self.known[r + 1, c] & self.known[r, c + 1] & self.known[r + 1, c + 1]

    def node(self, c, r):
        c = np.clip(c - self.c0, 0, self.h.shape[1] - 1)
        r = np.clip(r - self.r0, 0, self.h.shape[0] - 1)
        return self.h[r, c]

    def at(self, x, y):
        """Výška stejným dělením buněk na trojúhelníky, jaké má síť terénu."""
        x, y = np.asarray(x, np.float64) / STEP, np.asarray(y, np.float64) / STEP
        c, r = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
        fx, fy = x - c, y - r
        h00, h10 = self.node(c, r), self.node(c + 1, r)
        h01, h11 = self.node(c, r + 1), self.node(c + 1, r + 1)
        a = h00 + (h11 - h01) * fx + (h01 - h00) * fy
        b = h00 + (h10 - h00) * fx + (h11 - h10) * fy
        return np.where(fy > fx, a, b)

    def tile(self, tx, ty):
        c = tx * (NG - 1) + np.arange(NG)
        r = ty * (NG - 1) + np.arange(NG)
        return self.node(c[None, :].repeat(NG, 0), r[:, None].repeat(NG, 1)).astype(np.float32)


# ---------------------------------------------------------------- ortofoto
@lru_cache(maxsize=12)
def ortho_block(bx, by):
    p = RAW / "ortho" / f"{bx}_{by}.jpg"
    if not p.exists():
        return None
    return Image.open(p).convert("RGB")


def ortho_crop(x0, y0, size, px):
    """Výřez ortofota pro čtverec (x0,y0,size) v herních souřadnicích."""
    e0, n1 = x0 + E0, N0 - y0
    canvas = Image.new("RGB", (px, px), (96, 104, 80))
    scale = px / size
    for bx in range(math.floor(e0 / BLOCK), math.floor((e0 + size - 1e-6) / BLOCK) + 1):
        for by in range(math.floor((n1 - size) / BLOCK), math.floor((n1 - 1e-6) / BLOCK) + 1):
            img = ortho_block(bx, by)
            if img is None:
                continue
            ppm = img.width / BLOCK
            be0, bn1 = bx * BLOCK, (by + 1) * BLOCK
            ix0, ix1 = max(e0, be0), min(e0 + size, be0 + BLOCK)
            in1, in0 = min(n1, bn1), max(n1 - size, bn1 - BLOCK)
            src = ((ix0 - be0) * ppm, (bn1 - in1) * ppm, (ix1 - be0) * ppm, (bn1 - in0) * ppm)
            dx0, dy0 = round((ix0 - e0) * scale), round((n1 - in1) * scale)
            dx1, dy1 = round((ix1 - e0) * scale), round((n1 - in0) * scale)
            if dx1 > dx0 and dy1 > dy0:
                canvas.paste(img.resize((dx1 - dx0, dy1 - dy0), Image.BILINEAR, box=src), (dx0, dy0))
    return canvas


# ---------------------------------------------------------------- budovy
def parse_building(wkb):
    """WKB GeometryCollection Z z TIN Z -> pole trojúhelníků (n,3,3) v S-JTSK."""
    buf = memoryview(wkb)
    count = struct.unpack_from("<I", buf, 5)[0]
    off = 9
    out = []
    for _ in range(count):
        gtype, n = struct.unpack_from("<II", buf, off + 1)
        off += 9
        if gtype % 1000 not in (15, 16):
            raise ValueError(f"nečekaný typ geometrie {gtype}")
        arr = np.frombuffer(buf, TRI, n, off)
        off += n * TRI.itemsize
        out.append(arr["p"][:, :3, :])
    return np.concatenate(out) if out else np.zeros((0, 3, 3))


def split_parts(tris, cell=100.0):
    """Některé záznamy 3D modelu spojují domy vzdálené i kilometry; rozdělí je na souvislé části.
    Bez toho z nich v dálkovém pohledu vznikaly kilometrové kvádry přes celé čtvrti."""
    keys = [tuple(k) for k in np.floor(tris.mean(1)[:, :2] / cell).astype(int).tolist()]
    todo, label, count = set(keys), {}, 0
    while todo:
        stack = [todo.pop()]
        while stack:
            k = stack.pop()
            label[k] = count
            for q in [(k[0] + dx, k[1] + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)]:
                if q in todo:
                    todo.remove(q)
                    stack.append(q)
        count += 1
    lab = np.array([label[k] for k in keys])
    return [tris[lab == i] for i in range(count)]


def load_buildings():
    """Vrátí {(tx,ty): [(trojúhelníky_local, pata, id)]}."""
    cache = RAW / "buildings_by_tile.npz"
    if cache.exists():
        z = np.load(cache)
        tiles = defaultdict(list)
        tris, lens, base, ids, tx, ty = (z[k] for k in ("tris", "lens", "base", "ids", "tx", "ty"))
        off = 0
        for i, n in enumerate(lens):
            t, b, bid = tris[off:off + n], float(base[i]), int(ids[i])
            off += n
            if np.ptp(t[..., 0]) > 150 or np.ptp(t[..., 1]) > 150:
                parts = split_parts(t)
                if len(parts) > 1:
                    for part in parts:
                        c = part.reshape(-1, 3).mean(0)
                        low = float(part[..., 2].min())
                        tiles[(int(c[0] // TILE), int(c[1] // TILE))].append(
                            (part, b if abs(b - low) < 5 else low, bid))
                    continue
            tiles[(int(tx[i]), int(ty[i]))].append((t, b, bid))
        return tiles
    import pyogrio
    gdb = RAW / "brno3d" / "x" / "Multipatch_S_JTSK" / "Multipatch_S_JTSK.gdb"
    meta, _, geoms, fields = pyogrio.raw.read(str(gdb), columns=["RUIAN_IBO", "PATA_VYSKA"])
    names = list(meta["fields"])
    ibo, pata = fields[names.index("RUIAN_IBO")], fields[names.index("PATA_VYSKA")]
    all_tris, lens, base, ids, txs, tys = [], [], [], [], [], []
    bad = 0
    for i, g in enumerate(geoms):
        try:
            t = parse_building(g)
        except (ValueError, struct.error):
            bad += 1
            continue
        if not len(t):
            continue
        t = t.copy()
        t[..., 0] -= E0
        t[..., 1] = N0 - t[..., 1]
        cx, cy = t[..., 0].mean(), t[..., 1].mean()
        b = float(pata[i]) if pata[i] == pata[i] else float(t[..., 2].min())
        all_tris.append(t.astype(np.float32))
        lens.append(len(t))
        base.append(b)
        ids.append(int(ibo[i]) if ibo[i] == ibo[i] else i)
        txs.append(int(cx // TILE))
        tys.append(int(cy // TILE))
        if i % 20000 == 0:
            print(f"  budovy {i}/{len(geoms)}", flush=True)
    print(f"budov {len(lens)}, vadných {bad}, trojúhelníků {sum(lens)}", flush=True)
    np.savez(cache, tris=np.concatenate(all_tris), lens=np.array(lens), base=np.array(base),
             ids=np.array(ids), tx=np.array(txs), ty=np.array(tys))
    return load_buildings()


def verts(n):
    return np.zeros(n, VDT)


def pack_normals(v, n):
    v["n"][:, :3] = np.clip(np.rint(n * 127), -127, 127).astype(np.int8)


def building_mesh(blds, x0, y0):
    """Stěny a střechy dlaždice. Vrací (wall_v, wall_i, roof_v, roof_i)."""
    walls, roofs = [], []
    for tris, base, bid in blds:
        t = tris.astype(np.float64)
        # po zrcadlení osy y má přední strana v UE normálu (c-a)×(b-a)
        t = t[:, [0, 2, 1], :]
        nrm = np.cross(t[:, 2] - t[:, 0], t[:, 1] - t[:, 0])
        ln = np.linalg.norm(nrm, axis=1)
        keep = ln > 1e-4
        t, nrm = t[keep], nrm[keep] / ln[keep, None]
        is_roof = np.abs(nrm[:, 2]) > 0.3
        # výška domu v metrech jde do alfy stěn, materiál podle ní volí vzhled fasády
        height = int(np.clip(t[..., 2].max() - base, 1, 254)) if len(t) else 1
        h = (bid * 2654435761) & 0xFFFFFFFF
        color = FACADES[(h >> 8) % len(FACADES)]
        shade = 0.92 + ((h >> 20) % 16) / 100.0
        color = tuple(min(255, int(c * shade)) for c in color)

        rt, rn = t[is_roof].copy(), nrm[is_roof].copy()
        if len(rt):
            flip = rn[:, 2] < 0
            rt[flip] = rt[flip][:, [0, 2, 1], :]
            rn[flip] *= -1
            v = verts(len(rt) * 3)
            p = rt.reshape(-1, 3)
            v["p"] = p - (x0, y0, 0)
            pack_normals(v, np.repeat(rn, 3, axis=0))
            v["uv"][:, 0] = (p[:, 0] - x0 + TEX_MARGIN) / (TILE + 2 * TEX_MARGIN)
            v["uv"][:, 1] = (p[:, 1] - y0 + TEX_MARGIN) / (TILE + 2 * TEX_MARGIN)
            v["c"] = (255, 255, 255, 255)
            roofs.append(v)

        wt, wn = t[~is_roof].copy(), nrm[~is_roof]
        if len(wt):
            # spodní hranu protáhnout pod terén, aby budovy nelevitovaly
            z = wt[..., 2]
            z[z < base + 0.3] -= 1.5
            tang = np.stack([-wn[:, 1], wn[:, 0]], axis=1)
            tang /= np.maximum(np.linalg.norm(tang, axis=1), 1e-6)[:, None]
            v = verts(len(wt) * 3)
            p = wt.reshape(-1, 3)
            tg = np.repeat(tang, 3, axis=0)
            v["p"] = p - (x0, y0, 0)
            pack_normals(v, np.repeat(wn, 3, axis=0))
            v["uv"][:, 0] = (p[:, 0] - x0) * tg[:, 0] + (p[:, 1] - y0) * tg[:, 1]
            v["uv"][:, 1] = p[:, 2] - base
            v["c"] = (*color, height)
            walls.append(v)
    out = []
    for group in (walls, roofs):
        if group:
            v = np.concatenate(group)
            v, idx = np.unique(v, return_inverse=True)
            out += [v, idx.astype(np.uint32)]
        else:
            out += [verts(0), np.zeros(0, np.uint32)]
    return out


def far_boxes(blds):
    """Zjednodušené kvádry velkých budov pro vzdálený pohled."""
    from shapely.geometry import MultiPoint
    out = []
    for tris, base, bid in blds:
        pts = tris.reshape(-1, 3)
        top = float(np.percentile(pts[:, 2], 85))
        ext = pts[:, :2].max(0) - pts[:, :2].min(0)
        if top - base < 7 or (ext[0] * ext[1] < 500 and top - base < 16):
            continue
        rect = MultiPoint(np.unique(pts[:, :2].round(1), axis=0)).minimum_rotated_rectangle
        if rect.geom_type != "Polygon":
            continue
        c = np.array(rect.exterior.coords)[:4]
        a, b = c[1] - c[0], c[2] - c[1]
        if max(np.linalg.norm(a), np.linalg.norm(b)) > 600:  # tak dlouhý dům v Brně není
            continue
        h = (bid * 2654435761) & 0xFFFFFFFF
        col = FACADES[(h >> 8) % len(FACADES)]
        cx, cy = c.mean(0)
        out.append((cx, cy, base, top, np.linalg.norm(a) / 2, np.linalg.norm(b) / 2,
                    math.atan2(a[1], a[0]), col))
    return out


# ---------------------------------------------------------------- OSM
ROADS = {  # typ: (šířka, barva, zdvih)
    "motorway": (11, (74, 74, 78), .22), "trunk": (10, (74, 74, 78), .215),
    "primary": (9, (78, 78, 82), .21), "secondary": (8, (80, 80, 84), .20),
    "tertiary": (7, (82, 82, 86), .19), "unclassified": (6, (88, 88, 90), .175),
    "residential": (6, (88, 88, 90), .17), "living_street": (5.5, (112, 106, 100), .16),
    "service": (4, (104, 102, 100), .15), "pedestrian": (6, (156, 148, 138), .14),
    "footway": (2, (150, 144, 136), .11), "path": (1.6, (142, 122, 96), .10),
    "track": (2.8, (134, 114, 88), .10), "cycleway": (2.4, (140, 92, 80), .12),
    "steps": (2, (128, 126, 122), .12),
}


def load_json(p):
    return json.loads(p.read_text(encoding="utf-8"))


def way_xy(way, t):
    g = way["geometry"]
    e, n = t.transform([p["lon"] for p in g], [p["lat"] for p in g])
    return np.column_stack([np.asarray(e) - E0, N0 - np.asarray(n)])


def densify(pts, step):
    seg = np.diff(pts, axis=0)
    d = np.hypot(seg[:, 0], seg[:, 1])
    s = np.concatenate([[0], np.cumsum(d)])
    if s[-1] < 0.5:
        return pts[:0]
    n = max(2, int(math.ceil(s[-1] / step)) + 1)
    q = np.union1d(np.linspace(0, s[-1], n), s)
    return np.column_stack([np.interp(q, s, pts[:, 0]), np.interp(q, s, pts[:, 1])])


def split_by_tile(pts):
    """Rozdělí hustou lomenou čáru na úseky podle dlaždic (s přesahem jednoho bodu)."""
    mids = (pts[:-1] + pts[1:]) / 2
    keys = np.floor(mids / TILE).astype(int)
    start = 0
    for i in range(1, len(keys) + 1):
        if i == len(keys) or (keys[i] != keys[start]).any():
            yield (int(keys[start][0]), int(keys[start][1])), start, i + 1
            start = i


def ribbon(pts, z, width, color, side_offset=0.0, code=255):
    """code jde do alfy vrcholů: šířka v decimetrech = silnice s vodorovným značením, 1 = dlažba."""
    d = np.gradient(pts, axis=0)
    d /= np.maximum(np.linalg.norm(d, axis=1), 1e-6)[:, None]
    nr = np.column_stack([-d[:, 1], d[:, 0]])
    c = pts + nr * side_offset
    left, right = c - nr * width / 2, c + nr * width / 2
    n = len(pts)
    v = verts(n * 2)
    v["p"][0::2, :2], v["p"][1::2, :2] = left, right
    zl, zr = z(left, 0), z(right, 1)
    v["p"][0::2, 2], v["p"][1::2, 2] = zl, zr
    v["n"][:, 2] = 127
    v["c"] = (*color, code)
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(pts, axis=0).T))])
    v["uv"][0::2, 0] = v["uv"][1::2, 0] = s
    v["uv"][0::2, 1], v["uv"][1::2, 1] = -width / 2, width / 2
    a = np.arange(n - 1) * 2
    idx = np.stack([a, a + 2, a + 1, a + 1, a + 2, a + 3], axis=1).reshape(-1)
    return v, idx.astype(np.uint32)


def orient_up(v, idx):
    """Seřadí vrcholy trojúhelníků tak, aby přední strana mířila nahoru."""
    if not len(idx):
        return idx
    t = idx.reshape(-1, 3).copy()
    p = v["p"].astype(np.float64)
    nz = np.cross(p[t[:, 2]] - p[t[:, 0]], p[t[:, 1]] - p[t[:, 0]])[:, 2]
    flip = nz < 0
    t[flip] = t[flip][:, [0, 2, 1]]
    return t.reshape(-1)


def rail_bridges(rails, t, terrain, cars):
    """Železniční mosty: trať drží výšku náspu a silnice vede pod ní (jinak by koleje ležely přes vozovku)."""
    from shapely.geometry import LineString, MultiLineString, Point
    from shapely.ops import linemerge
    from shapely.strtree import STRtree
    lines = [way_xy(w, t) for w in rails if "geometry" in w and len(w["geometry"]) > 1
             and w.get("tags", {}).get("railway") == "rail" and w["tags"].get("bridge") not in (None, "no")]
    if not lines:
        return []
    merged = linemerge(MultiLineString(lines))
    tree = STRtree(cars)
    out = []
    for line in getattr(merged, "geoms", [merged]):
        pts = densify(np.array(line.coords), 3.0)
        if len(pts) < 2 or line.length < 6:
            continue
        ends, anchors, inner = [], [], []
        for end, before in ((pts[0], pts[min(3, len(pts) - 1)]), (pts[-1], pts[-min(4, len(pts))])):
            d = (end - before) / max(1e-6, float(np.linalg.norm(end - before)))
            here = float(terrain.at(*end))
            ends.append(end + d * 14.0)
            anchors.append(min(max(float(terrain.at(*(end + d * 12.0))), here), here + 8.0))
        path = np.vstack([ends[0], pts, ends[1]])
        s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(path, axis=0).T))])
        z = np.interp(s, [0, s[-1]], anchors)
        # podjezdná výška: když by most visel moc nízko nad silnicí, zůstane všechno po staru
        low = False
        for i in tree.query(line):
            hit = cars[int(i)].intersection(line)
            if hit.is_empty:
                continue
            p = hit.representative_point()
            deck = float(np.interp(line.project(p) + s[1], s, z))
            low |= deck - 0.7 - float(terrain.at(p.x, p.y)) < 3.0
        if not low:
            # opěra jen tam, kde u konce mostu nevede silnice
            abut = [not any(cars[int(i)].distance(Point(p)) < 7 for i in tree.query(Point(p).buffer(7))) for p in (pts[0], pts[-1])]
            out.append({"path": path, "s": s, "z": z, "line": LineString(path), "abut": abut})
    return out


def on_bridges(pts, spans):
    """Výška mostovky pod body kolejí (NaN mimo mosty)."""
    import shapely
    out = np.full(len(pts), np.nan)
    lo, hi = pts.min(axis=0) - 3, pts.max(axis=0) + 3
    for sp in spans:
        a, b = sp["path"].min(axis=0), sp["path"].max(axis=0)
        if (a > hi).any() or (b < lo).any():
            continue
        points = shapely.points(pts)
        near = shapely.distance(sp["line"], points) < 1.5
        if near.any():
            along = shapely.line_locate_point(sp["line"], points[near])
            out[near] = np.fmax(out[near], np.interp(along, sp["s"], sp["z"]))
    return out


def bridge_mesh(sp, terrain):
    """Mostovka (vršek, spodek, boky) a opěry na koncích."""
    pts = sp["path"][1:-1]
    z = sp["z"][1:-1]
    half, thick, color = 2.9, 0.8, (132, 128, 120)
    d = np.gradient(pts, axis=0)
    d /= np.maximum(np.linalg.norm(d, axis=1), 1e-6)[:, None]
    nr = np.column_stack([-d[:, 1], d[:, 0]])
    left, right = pts - nr * half, pts + nr * half

    def quad(corners, normal):
        v = verts(4)
        v["p"][:] = corners
        v["n"][:, :3] = normal
        v["c"] = (*color, 255)
        v["uv"][:] = [[0, 0], [1, 0], [0, 1], [1, 1]]
        key = (int(corners[:, 0].mean() // TILE), int(corners[:, 1].mean() // TILE))
        v["p"][:, 0] -= key[0] * TILE
        v["p"][:, 1] -= key[1] * TILE
        # obě strany, ať je stěna vidět zvenku i zpod mostu
        return key, v, np.array([0, 1, 2, 2, 1, 3, 0, 2, 1, 2, 3, 1], dtype=np.uint32)

    def p3(p, h):
        return [p[0], p[1], h]

    for i in range(len(pts) - 1):
        for edge in (left, right):
            yield quad(np.array([p3(edge[i], z[i] + 0.22), p3(edge[i + 1], z[i + 1] + 0.22),
                                 p3(edge[i], z[i] - thick), p3(edge[i + 1], z[i + 1] - thick)]), (0, 0, 127))
        for h in (0.2, -thick):
            yield quad(np.array([p3(left[i], z[i] + h), p3(left[i + 1], z[i + 1] + h),
                                 p3(right[i], z[i] + h), p3(right[i + 1], z[i + 1] + h)]), (0, 0, 127 if h > 0 else -127))
    base = float(min(terrain.at(pts[:, 0], pts[:, 1])))
    for end, i in enumerate((0, len(pts) - 1)):
        if not sp["abut"][end]:
            continue
        yield quad(np.array([p3(left[i], z[i] - thick), p3(right[i], z[i] - thick), p3(left[i], base), p3(right[i], base)]),
                   (int(127 * d[i][0]), int(127 * d[i][1]), 0))


def solve_profile(lines, bridges, under, terrain, slope, rounds):
    """Plynulá výška (m) pro síť čar (seznam Nx2 po pár metrech, společné body = křižovatky).

    Body mostů a tunelů (bridges[i] je True), body pod cizími mosty (under: čáry mostů) a díry
    ve výškopisu se proloží mezi okraji, co je strmější než slope, se podsype a niveleta se
    vyhladí. Vrací seznam polí výšek ve stejném pořadí jako lines."""
    import heapq
    import shapely
    index, xy, bad, ids, edges = {}, [], [], [], {}
    for pts, bridge in zip(lines, bridges):
        own = []
        for p in pts:
            key = (int(round(p[0] * 10)), int(round(p[1] * 10)))
            n = index.get(key)
            if n is None:
                n = index[key] = len(xy)
                xy.append(p)
                bad.append(bridge)
            else:
                bad[n] = bad[n] and bridge  # kde navazuje cesta po zemi, platí zem
            own.append(n)
        for a, b in zip(own, own[1:]):
            if a != b:
                edges[(min(a, b), max(a, b))] = max(0.1, float(np.hypot(*(xy[a] - xy[b]))))
        ids.append(np.array(own))
    xy = np.array(xy)
    n = len(xy)
    z = np.asarray(terrain.at(xy[:, 0], xy[:, 1]), np.float64)
    unknown = np.array(bad) | ~terrain.has(xy[:, 0], xy[:, 1])
    if under:
        tree = shapely.STRtree([line.buffer(9.0) for line in under])
        near_bridge = np.unique(tree.query(shapely.points(xy), predicate="intersects")[0])
        unknown[near_bridge] = True
    a = np.array([e[0] for e in edges] + [e[1] for e in edges])
    b = np.array([e[1] for e in edges] + [e[0] for e in edges])
    ln = np.array(list(edges.values()) * 2)
    near = [[] for _ in range(n)]
    for i, j, l in zip(a.tolist(), b.tolist(), ln.tolist()):
        near[i].append((j, l))

    # 1) neznámé výšky: nejdřív od nejbližšího známého bodu, pak vyrovnat mezi okraji
    heap = [(0.0, i, float(z[i])) for i in np.flatnonzero(~unknown).tolist()]
    heapq.heapify(heap)
    done = ~unknown
    while heap:
        dist, i, h = heapq.heappop(heap)
        for j, l in near[i]:
            if not done[j]:
                done[j] = True
                z[j] = h
                heapq.heappush(heap, (dist + l, j, h))
    use = unknown[a]
    if use.any():
        ub, uw = b[use], 1.0 / ln[use]
        free, ua = np.unique(a[use], return_inverse=True)
        total = np.bincount(ua, uw)
        for _ in range(6000):
            z[free] = np.bincount(ua, uw * z[ub]) / total

    # 2) co je strmější než slope, se podsype
    heap = [(-float(z[i]), i) for i in range(n)]
    heapq.heapify(heap)
    while heap:
        h, i = heapq.heappop(heap)
        if -h < z[i]:
            continue
        for j, l in near[i]:
            if z[j] < z[i] - slope * l:
                z[j] = z[i] - slope * l
                heapq.heappush(heap, (-float(z[j]), j))

    # 3) vyhlazení nivelety
    w = 1.0 / ln
    total = np.maximum(np.bincount(a, w, n), 1e-9)
    single = np.bincount(a, minlength=n) < 2
    for _ in range(rounds):
        mean = np.bincount(a, w * z[b], n) / total
        z = np.where(single, z, z + 0.5 * (mean - z))
    return [z[i] for i in ids]


def flatten_roads(terrain, roads):
    """Terén pod silnicemi srovná na jejich niveletu (i napříč), okraje plynule naváže.

    roads = [(body Nx2, výšky N, polovina šířky)]. Bez toho vozovkou prorážela hlína a mezi
    silnicí a chodníkem byly schody, o které se zasekávalo auto."""
    core, edge = 5.5, 11.0  # m za krajem vozovky: úplně rovně, pak přechod do terénu
    p0 = np.concatenate([p[:-1] for p, _, _ in roads])
    p1 = np.concatenate([p[1:] for p, _, _ in roads])
    z0 = np.concatenate([z[:-1] for _, z, _ in roads])
    z1 = np.concatenate([z[1:] for _, z, _ in roads])
    half = np.concatenate([np.full(len(p) - 1, w) for p, _, w in roads])
    rows, cols = terrain.h.shape
    best_d = np.full(rows * cols, np.inf, np.float32)
    best_z = np.zeros(rows * cols, np.float32)
    length = np.hypot(*(p1 - p0).T)
    reach = np.ceil((half + edge + length / 2) / STEP).astype(int)
    for k in np.unique(reach):
        dr, dc = np.mgrid[-k:k + 1, -k:k + 1]
        dr, dc = dr.ravel(), dc.ravel()
        same = np.flatnonzero(reach == k)
        step = max(1, 4_000_000 // len(dr))
        for start in range(0, len(same), step):
            s = same[start:start + step]
            mid = (p0[s] + p1[s]) / 2
            c = np.round(mid[:, 0] / STEP).astype(np.int64)[:, None] + dc
            r = np.round(mid[:, 1] / STEP).astype(np.int64)[:, None] + dr
            d = p1[s] - p0[s]
            px, py = c * STEP - p0[s, 0][:, None], r * STEP - p0[s, 1][:, None]
            t = np.clip((px * d[:, 0][:, None] + py * d[:, 1][:, None]) / np.maximum((d ** 2).sum(1), 1e-9)[:, None], 0, 1)
            dist = np.hypot(px - t * d[:, 0][:, None], py - t * d[:, 1][:, None]) - half[s][:, None]
            z = z0[s][:, None] + t * (z1[s] - z0[s])[:, None]
            ci, ri = c - terrain.c0, r - terrain.r0
            ok = (dist <= edge) & (ci >= 0) & (ci < cols) & (ri >= 0) & (ri < rows)
            idx, dist, z = (ri * cols + ci)[ok], np.maximum(dist[ok], 0).astype(np.float32), z[ok].astype(np.float32)
            better = dist < best_d[idx]
            idx, dist, z = idx[better], dist[better], z[better]
            order = np.argsort(-dist, kind="stable")  # nejbližší zapsat naposled
            best_d[idx[order]] = dist[order]
            best_z[idx[order]] = z[order]
    h = terrain.h.ravel()
    hit = np.flatnonzero(np.isfinite(best_d))
    d, target = best_d[hit], best_z[hit] - 0.05
    delta = target - h[hit]
    fade = np.clip((d - core) / (edge - core), 0, 1)
    h[hit] += np.where(d <= core, delta, np.clip(delta, -3.0, 3.0) * (1 - fade))
    print(f"  srovnaných bodů terénu {len(hit)}", flush=True)


def tram_tracks(terrain, under):
    """Osy tramvajových kolejí z doprava/koleje.json s plynulou výškou (m), pro mapu i pro hru."""
    data = json.loads((UE / "doprava" / "koleje.json").read_text(encoding="utf-8"))["koleje"]
    lines = []
    for k in data:
        pts = np.array(k["body"], np.float64).reshape(-1, 2) / 100.0
        dense = densify(pts, 2.0)
        lines.append(dense if len(dense) >= 2 else pts)
    heights = solve_profile(lines, [bool(k.get("most")) or bool(k.get("tunel")) for k in data], under,
                            terrain, 0.09, 80)
    out = list(zip(lines, heights, data))
    game = {"koleje": [np.round(np.column_stack([p * 100.0, h * 100.0])).astype(int).ravel().tolist() for p, h, _ in out]}
    target = UE / "Content" / "Data" / "map" / "koleje_vysky.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(game, separators=(",", ":")), encoding="utf-8")
    print(f"  tramvajových kolejí {len(out)}", flush=True)
    return out

def load_osm(terrain, buildings):
    from pyproj import Transformer
    from shapely.geometry import LineString, Polygon
    t = Transformer.from_crs("EPSG:4326", "EPSG:5514", always_xy=True)
    flat = defaultdict(list)      # dlaždice -> [(v, idx)]
    water = defaultdict(list)
    streets = defaultdict(list)   # dlaždice -> [(název, body)]
    trees = defaultdict(list)     # dlaždice -> [(x, y, h, r)]
    all_streets = defaultdict(list)

    rails = load_json(RAW / "osm" / "rails.json")["elements"]
    ways = []  # (cesta, druh, šířka, barva, zdvih, body po 3 m, most)
    for w in load_json(RAW / "osm" / "roads.json")["elements"]:
        tags = w.get("tags", {})
        if w["type"] != "way" or "geometry" not in w or tags.get("tunnel") in ("yes", "culvert") \
                or tags.get("area") == "yes":
            continue
        kind = tags.get("highway", "").replace("_link", "")
        if kind not in ROADS:
            continue
        width, color, lift = ROADS[kind]
        if "lanes" in tags and kind not in ("footway", "path"):
            try:
                width = max(width, min(int(tags["lanes"]), 6) * 3.0)
            except ValueError:
                pass
        pts = densify(way_xy(w, t), 3.0)
        if len(pts) >= 2:
            ways.append((w, kind, width, color, lift, pts, tags.get("bridge") not in (None, "no")))

    rail_over = [LineString(way_xy(w, t)) for w in rails if len(w.get("geometry", [])) > 1
                 and w.get("tags", {}).get("railway") == "rail" and w["tags"].get("bridge") not in (None, "no")]
    drive = [i for i, way in enumerate(ways) if way[1] not in ("footway", "path", "steps", "track", "cycleway")]
    road_over = [LineString(way[5]) for way in ways if way[6] and way[1] not in ("footway", "path", "steps")]
    heights = dict(zip(drive, solve_profile([ways[i][5] for i in drive], [ways[i][6] for i in drive],
                                            rail_over + road_over, terrain, 0.15, 40)))
    flatten_roads(terrain, [(ways[i][5], heights[i], ways[i][2] / 2) for i in drive if not ways[i][6]])

    for i, (w, kind, width, color, lift, pts, bridge) in enumerate(ways):
        tags = w.get("tags", {})
        if "name" in tags:
            all_streets[tags["name"]].append(way_xy(w, t).round(1).tolist())
        h = heights.get(i)
        for key, a, b in split_by_tile(pts):
            seg = pts[a:b]
            if len(seg) < 2:
                continue
            if h is None:
                z = lambda side, _i, lift=lift: terrain.at(side[:, 0], side[:, 1]) + lift
            elif bridge:
                z = lambda side, _i, d=h[a:b], lift=lift: np.maximum(d, terrain.at(side[:, 0], side[:, 1])) + lift
            else:
                z = lambda side, _i, d=h[a:b], lift=lift: d + lift
            code = 255
            if kind in ("motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential"):
                code = int(round(width * 10))  # alfa = šířka v dm → vodorovné značení
            elif kind in ("footway", "pedestrian"):
                code = 1
            v, idx = ribbon(seg, z, width, color, code=code)
            v["p"][:, 0] -= key[0] * TILE
            v["p"][:, 1] -= key[1] * TILE
            flat[key].append((v, orient_up(v, idx)))
        if "name" in tags and kind not in ("footway", "path", "steps"):
            simple = np.array(LineString(way_xy(w, t)).simplify(1.0).coords)
            d = densify(simple, 40)
            if len(d) >= 2:
                for key, a, b in split_by_tile(d):
                    streets[key].append((tags["name"], d[a:b]))

    cars = [LineString(way_xy(w, t)) for w in load_json(RAW / "osm" / "roads.json")["elements"]
            if w["type"] == "way" and "geometry" in w and len(w["geometry"]) > 1
            and w.get("tags", {}).get("highway", "") not in ("footway", "path", "steps", "cycleway", "track", "")
            and w.get("tags", {}).get("bridge") in (None, "no") and w.get("tags", {}).get("tunnel") in (None, "no")]
    spans = rail_bridges(rails, t, terrain, cars)
    for span in spans:
        for key, v, idx in bridge_mesh(span, terrain):
            flat[key].append((v, idx))
    print(f"  železničních mostů: {len(spans)}", flush=True)
    # tramvajová kolej leží na stejné ose a ve stejné výšce, po které hra vede šaliny
    import tramtrack
    tracks = [(pts, h) for pts, h, k in tram_tracks(terrain, rail_over) if not k.get("tunel")]
    streets_wide = [(ways[i][5], ways[i][2] / 2) for i in drive]
    for key, parts in tramtrack.build(tracks, streets_wide, TILE, VDT).items():
        flat[key].extend(parts)

    for w in rails:
        tags = w.get("tags", {})
        if "geometry" not in w or tags.get("tunnel") == "yes" or tags.get("railway") == "tram":
            continue
        pts = densify(way_xy(w, t), 3.0)
        if len(pts) < 2:
            continue
        deck = on_bridges(pts, spans) if tags.get("railway") == "rail" else np.full(len(pts), np.nan)
        for key, a, b in split_by_tile(pts):
            seg = pts[a:b]
            if len(seg) < 2:
                continue
            for off, width, color, lift in ((0, 2.6, (96, 90, 84), .235), (-0.72, .16, (176, 176, 182), .29),
                                            (0.72, .16, (176, 176, 182), .29)):
                z = lambda side, _i, lift=lift, d=deck[a:b]: np.fmax(d, terrain.at(side[:, 0], side[:, 1])) + lift
                v, idx = ribbon(seg, z, width, color, off)
                v["p"][:, 0] -= key[0] * TILE
                v["p"][:, 1] -= key[1] * TILE
                flat[key].append((v, orient_up(v, idx)))

    # vyvýšené chodníky s obrubníkem v zástavbě
    import sidewalks
    roads, clip = [], []
    for i in drive:
        w, kind, width, color, lift, pts, bridge = ways[i]
        if bridge:
            continue
        clip.append((pts, width / 2))
        which = sidewalks.sides(w.get("tags", {})) if kind in sidewalks.WIDTH else ()
        if which:
            roads.append((pts, heights[i], width / 2, lift, which, sidewalks.WIDTH[kind]))
    track = [(densify(way_xy(w, t), 3.0), 1.8 if w["tags"].get("railway") == "tram" else 2.4) for w in rails
             if len(w.get("geometry", [])) > 1 and w.get("tags", {}).get("tunnel") != "yes"
             and w["tags"].get("bridge") in (None, "no")]
    boxes = [(*tris.reshape(-1, 3)[:, :2].min(0), *tris.reshape(-1, 3)[:, :2].max(0))
             for blds in buildings.values() for tris, _, _ in blds]
    track = [(pts, half) for pts, half in track if len(pts) >= 2]
    for key, parts in sidewalks.build(roads, clip, track, boxes, TILE, VDT).items():
        flat[key].extend(parts)

    import mapbox_earcut as earcut
    import shapely
    rng = np.random.default_rng(7)

    def outlines(el):
        if el["type"] == "way" and "geometry" in el:
            yield way_xy(el, t)
        elif el["type"] == "relation":
            from shapely.ops import linemerge, polygonize, unary_union
            lines = [LineString(way_xy(m, t)) for m in el.get("members", [])
                     if m.get("role") == "outer" and len(m.get("geometry", [])) > 1]
            if lines:
                for poly in polygonize(unary_union(lines)):
                    yield np.array(poly.exterior.coords)

    for el in load_json(RAW / "osm" / "areas.json")["elements"]:
        tags = el.get("tags", {})
        if tags.get("waterway") in ("river", "stream"):
            if tags.get("tunnel") or el["type"] != "way":
                continue
            width = 14 if tags["waterway"] == "river" else 2.5
            pts = densify(way_xy(el, t), 6.0)
            if len(pts) < 2:
                continue
            for key, a, b in split_by_tile(pts):
                seg = pts[a:b]
                if len(seg) < 2:
                    continue
                z = lambda side, _i: terrain.at(side[:, 0], side[:, 1]) + .06
                v, idx = ribbon(seg, z, width, (62, 92, 108))
                v["p"][:, 0] -= key[0] * TILE
                v["p"][:, 1] -= key[1] * TILE
                water[key].append((v, orient_up(v, idx)))
            continue
        is_water = tags.get("natural") == "water" or tags.get("landuse") in ("reservoir", "basin")
        is_wood = tags.get("natural") == "wood" or tags.get("landuse") == "forest"
        is_park = tags.get("leisure") == "park"
        for ring in outlines(el):
            if len(ring) < 4:
                continue
            poly = Polygon(ring).buffer(0)
            if poly.is_empty or poly.area < 30:
                continue
            x0, y0, x1, y1 = poly.bounds
            if is_water:
                if tags.get("intermittent") == "yes" or poly.geom_type != "Polygon":
                    continue
                # hladina = nízký percentil výšek břehu
                level = float(np.percentile(terrain.at(ring[:, 0], ring[:, 1]), 15)) + .15
                for tx in range(int(x0 // TILE), int(x1 // TILE) + 1):
                    for ty in range(int(y0 // TILE), int(y1 // TILE) + 1):
                        part = poly.intersection(shapely.box(tx * TILE, ty * TILE, (tx + 1) * TILE, (ty + 1) * TILE))
                        for g in getattr(part, "geoms", [part]):
                            if g.geom_type != "Polygon" or g.area < 5:
                                continue
                            c = np.array(g.exterior.coords)[:-1]
                            idx = earcut.triangulate_float64(c, np.array([len(c)], np.uint32))
                            v = verts(len(c))
                            v["p"][:, 0] = c[:, 0] - tx * TILE
                            v["p"][:, 1] = c[:, 1] - ty * TILE
                            v["p"][:, 2] = level
                            v["n"][:, 2] = 127
                            v["c"] = (62, 92, 108, 255)
                            water[(tx, ty)].append((v, orient_up(v, idx.astype(np.uint32))))
            elif is_wood or is_park:
                spacing = 11.0 if is_wood else 22.0
                gx, gy = np.meshgrid(np.arange(x0, x1, spacing), np.arange(y0, y1, spacing))
                gx = gx.ravel() + rng.uniform(-spacing * .4, spacing * .4, gx.size)
                gy = gy.ravel() + rng.uniform(-spacing * .4, spacing * .4, gy.size)
                inside = shapely.contains_xy(poly, gx, gy)
                for x, y in zip(gx[inside], gy[inside]):
                    trees[(int(x // TILE), int(y // TILE))].append((x, y, rng.uniform(7, 14), rng.uniform(2.0, 3.6)))

    for el in load_json(RAW / "osm" / "trees.json")["elements"]:
        if el["type"] == "node":
            e, n = t.transform(el["lon"], el["lat"])
            x, y = e - E0, N0 - n
            trees[(int(x // TILE), int(y // TILE))].append((x, y, rng.uniform(6, 11), rng.uniform(1.8, 3.0)))
        elif el["type"] == "way" and "geometry" in el:
            for x, y in densify(way_xy(el, t), 9.0):
                trees[(int(x // TILE), int(y // TILE))].append((x, y, rng.uniform(6, 11), rng.uniform(1.8, 3.0)))

    return flat, water, streets, trees, all_streets


# ---------------------------------------------------------------- dlaždice
def terrain_mesh_info():
    return NG


def write_section(buf, mat, v, idx):
    buf.write(struct.pack("<III", mat, len(v), len(idx)))
    buf.write(v.tobytes())
    buf.write(idx.astype("<u4").tobytes())


def merge(parts):
    vs, ids, off = [], [], 0
    for v, i in parts:
        vs.append(v)
        ids.append(i + off)
        off += len(v)
    return np.concatenate(vs), np.concatenate(ids)


def clear_trees(trees, blds, roads):
    """Odstraní stromy, které by stály v budově nebo na silnici."""
    if not trees:
        return []
    import shapely
    arr = np.array(trees)
    blocked = []
    for tris, _, _ in blds:
        pts = tris.reshape(-1, 3)[:, :2]
        blocked.append(shapely.MultiPoint(np.unique(pts.round(1), axis=0)).convex_hull.buffer(1.0))
    keep = np.ones(len(arr), bool)
    if blocked:
        tree = shapely.STRtree(blocked)
        hit = tree.query(shapely.points(arr[:, :2]), predicate="within")
        keep[hit[0]] = False
    return arr[keep]


def save_tile(path, raw):
    comp = zlib.compress(raw, 6)
    path.write_bytes(b"TVAT" + struct.pack("<III", 1, len(raw), len(comp)) + comp)


def build_tile(key, terrain, blds, flat, water, streets, trees):
    tx, ty = key
    x0, y0 = tx * TILE, ty * TILE
    heights = terrain.tile(tx, ty)
    buf = io.BytesIO()
    buf.write(struct.pack("<ffIf", x0, y0, NG, STEP))
    buf.write(heights.astype("<f4").tobytes())
    secs = []
    wv, wi, rv, ri = building_mesh(blds, x0, y0)
    if len(wv):
        secs.append((MAT_WALL, wv, wi))
    if len(rv):
        secs.append((MAT_ROOF, rv, ri))
    if flat:
        secs.append((MAT_FLAT, *merge(flat)))
    if water:
        secs.append((MAT_WATER, *merge(water)))
    buf.write(struct.pack("<I", len(secs)))
    for mat, v, i in secs:
        write_section(buf, mat, v, i)
    kept = clear_trees(trees, blds, flat)
    buf.write(struct.pack("<I", len(kept)))
    if len(kept):
        a = np.array(kept, np.float64)
        z = terrain.at(a[:, 0], a[:, 1])
        out = np.column_stack([a[:, 0] - x0, a[:, 1] - y0, z, a[:, 2], a[:, 3]]).astype("<f4")
        buf.write(out.tobytes())
    buf.write(struct.pack("<I", len(streets)))
    for name, pts in streets:
        nb = name.encode("utf-8")
        buf.write(struct.pack("<H", len(nb)) + nb)
        buf.write(struct.pack("<I", len(pts)))
        buf.write((pts - (x0, y0)).astype("<f4").tobytes())
    save_tile(OUT / "tiles" / f"t_{tx}_{ty}.bin", buf.getvalue())


# ---------------------------------------------------------------- město
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="jen tyto dlaždice tx,ty;tx,ty")
    args = ap.parse_args()
    t0 = time.time()
    sys.path.insert(0, str(Path(__file__).parent))
    from download_data import city_blocks, districts
    from shapely.geometry import box, shape
    from shapely.ops import unary_union
    from pyproj import Transformer

    gj = districts()
    blocks = city_blocks(gj)
    (OUT / "tiles").mkdir(parents=True, exist_ok=True)
    (OUT / "tex").mkdir(parents=True, exist_ok=True)

    def local_rings(geom):
        polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
        out = []
        for poly in polys:
            r = np.array(poly[0])
            out.append(np.column_stack([r[:, 0] - E0, N0 - r[:, 1]]))
        return out

    mcs = []
    for f in gj["features"]:
        rings = local_rings(f["geometry"])
        from shapely.geometry import MultiPolygon, Polygon
        mp = MultiPolygon([Polygon(r) for r in rings])
        pt = max(mp.geoms, key=lambda g: g.area).representative_point()
        p = f["properties"]
        mcs.append({"nazev": p["nazev"], "kratky": p["nazev_kratky"], "kod": p["kod"],
                    "stred": [round(pt.x, 1), round(pt.y, 1)],
                    "hranice": [np.array(Polygon(r).simplify(8).exterior.coords).round(1).ravel().tolist()
                                for r in rings]})
    city = unary_union([Polygon(r) for m in gj["features"] for r in local_rings(m["geometry"])]).buffer(250)
    cx0, cy0, cx1, cy1 = city.bounds
    keys = [(tx, ty)
            for tx in range(int(cx0 // TILE), int(cx1 // TILE) + 1)
            for ty in range(int(cy0 // TILE), int(cy1 // TILE) + 1)
            if city.intersects(box(tx * TILE, ty * TILE, (tx + 1) * TILE, (ty + 1) * TILE))]
    print(f"dlaždic {len(keys)}", flush=True)

    print("terén...", flush=True)
    terrain = Terrain(blocks)
    print("budovy...", flush=True)
    buildings = load_buildings()
    print("OSM...", flush=True)
    flat, water, streets, trees, all_streets = load_osm(terrain, buildings)

    only = None
    if args.only:
        only = {tuple(int(v) for v in s.split(",")) for s in args.only.split(";")}

    print("dlaždice...", flush=True)
    far = io.BytesIO()
    far.write(struct.pack("<I", len(keys)))
    for i, key in enumerate(keys):
        tx, ty = key
        blds = buildings.get(key, [])
        if only is None or key in only:
            build_tile(key, terrain, blds, flat.get(key, []), water.get(key, []),
                       streets.get(key, []), trees.get(key, []))
            tex = OUT / "tex" / f"t_{tx}_{ty}.jpg"
            if not tex.exists():
                ortho_crop(tx * TILE - TEX_MARGIN, ty * TILE - TEX_MARGIN, TILE + 2 * TEX_MARGIN,
                           TEX_PX).save(tex, quality=86)
        far.write(struct.pack("<ii", tx, ty))
        gx = tx * TILE + np.arange(11) * 50.0
        gy = ty * TILE + np.arange(11) * 50.0
        far.write(terrain.at(*np.meshgrid(gx, gy)).astype("<f4").tobytes())
        boxes = far_boxes(blds)
        far.write(struct.pack("<I", len(boxes)))
        for (bx, by, zb, zt, hw, hl, yaw, col) in boxes:
            far.write(struct.pack("<7f4B", bx, by, zb, zt, hw, hl, yaw, *col, 255))
        if i % 50 == 0:
            print(f"  {i}/{len(keys)} ({time.time() - t0:.0f} s)", flush=True)
    save_tile(OUT / "far.bin", far.getvalue())

    print("přehledová mapa...", flush=True)
    minx = min(k[0] for k in keys) * TILE
    miny = min(k[1] for k in keys) * TILE
    size = max((max(k[0] for k in keys) + 1) * TILE - minx, (max(k[1] for k in keys) + 1) * TILE - miny)
    far_px = 4096
    canvas = Image.new("RGB", (far_px, far_px), (70, 82, 60))
    for tx, ty in keys:
        x, y = tx * TILE, ty * TILE
        a, b = round((x - minx) / size * far_px), round((y - miny) / size * far_px)
        c, d = round((x + TILE - minx) / size * far_px), round((y + TILE - miny) / size * far_px)
        tex = OUT / "tex" / f"t_{tx}_{ty}.jpg"
        src = Image.open(tex) if tex.exists() else ortho_crop(x - TEX_MARGIN, y - TEX_MARGIN, TILE + 2 * TEX_MARGIN, 256)
        m = TEX_MARGIN / (TILE + 2 * TEX_MARGIN) * src.width
        canvas.paste(src.resize((c - a, d - b), Image.LANCZOS, box=(m, m, src.width - m, src.height - m)), (a, b))
    canvas.save(OUT / "far.jpg", quality=88)

    meta = {"e0": E0, "n0": N0, "dlazdice": TILE, "tex_okraj": TEX_MARGIN,
            "far": {"x0": minx, "y0": miny, "velikost": size},
            "klice": [list(k) for k in keys], "mc": mcs}
    (OUT / "city.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    (RAW / "streets.json").write_text(json.dumps(all_streets, ensure_ascii=False), encoding="utf-8")
    print(f"hotovo za {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()
