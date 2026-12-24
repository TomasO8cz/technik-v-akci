#!/usr/bin/env python3
"""Z dat v web3d/_raw vyrobí herní dlaždice mapy do web3d/_build.

Souřadnice ve hře (metry): x = E - E0 (východ), z = N0 - N (jih), y = výška Bpv.
Stejný počátek jako v UE verzi (ue/KONTRAKT.md): E0 = -598000, N0 = -1160000.

Výstup: _build/city.bin (společná data: čtvrti, graf ulic, přehledová mapa)
        _build/tiles.bin + _build/tiles.json (dlaždice 500×500 m, každá zvlášť gzip)
"""
import collections
import gzip
import io
import json
import math
import os
import struct
import subprocess
import sys
import time
import zlib

import numpy as np
import osmium
import shapely
from PIL import Image
from pyproj import Transformer
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box, shape
from shapely.ops import unary_union
from shapely.strtree import STRtree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from spolecne import BUILD, E0, N0, RAW, REPO, Zapis, git_text  # noqa: E402

Image.MAX_IMAGE_PIXELS = None
TILE = 500.0
TS = 10.0            # krok mřížky terénu
NT = int(TILE / TS) + 1
BLOK = 2000.0

T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


TR = Transformer.from_crs("EPSG:4326", "EPSG:5514", always_xy=True)


def lonlat_local(lon, lat):
    E, N = TR.transform(np.asarray(lon), np.asarray(lat))
    return E - E0, N0 - N


def sj_local(pts):
    a = np.asarray(pts, np.float64)
    return np.column_stack([a[:, 0] - E0, N0 - a[:, 1]])


# ------------------------------------------------------------------ čtvrti
def nacti_ctvrti():
    gj = json.load(open(os.path.join(RAW, "mc.geojson"), encoding="utf-8"))
    out = []
    for f in gj["features"]:
        g = shape(f["geometry"])
        g = shapely.transform(g, lambda c: np.column_stack([c[:, 0] - E0, N0 - c[:, 1]]))
        out.append((f["properties"].get("nazev") or f["properties"].get("nazev_kratky"), g))
    return out


# ------------------------------------------------------------------ terén
def read_tif(p):
    """Dlaždicový TIFF z ArcGIS vynechává prázdné dlaždice (offset 0), proto ručně."""
    b = open(p, "rb").read()
    im = Image.open(io.BytesIO(b))
    t = im.tag_v2
    if 322 not in t:
        return np.array(im, dtype=np.float32)
    w, h, tw, th = t[256], t[257], t[322], t[323]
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


class Teren:
    def __init__(self):
        d = os.path.join(RAW, "dmt")
        bloky = [tuple(map(int, f[:-4].split("_"))) for f in os.listdir(d) if f.endswith(".tif")]
        xs = [bx * BLOK - E0 for bx, _ in bloky]
        zs = [N0 - (by + 1) * BLOK for _, by in bloky]
        self.x0 = min(xs)
        self.z0 = min(zs)
        w = int((max(xs) + BLOK - self.x0) / TS) + 1
        h = int((max(zs) + BLOK - self.z0) / TS) + 1
        self.g = np.full((h, w), np.nan, np.float32)
        for bx, by in bloky:
            a = read_tif(os.path.join(d, f"{bx}_{by}.tif"))
            a[(a < 150) | (a > 600)] = np.nan
            c = int(round((bx * BLOK - E0 - self.x0) / TS))
            r = int(round((N0 - (by + 1) * BLOK - self.z0) / TS))
            sub = self.g[r:r + a.shape[0], c:c + a.shape[1]]
            a = a[:sub.shape[0], :sub.shape[1]]
            np.copyto(sub, a, where=~np.isnan(a))
        # díry doplnit z okolí
        for _ in range(400):
            nan = np.isnan(self.g)
            if not nan.any():
                break
            for axis, s in ((0, 1), (0, -1), (1, 1), (1, -1)):
                nb = np.roll(self.g, s, axis)
                m = np.isnan(self.g) & ~np.isnan(nb)
                self.g[m] = nb[m]
        self.g[np.isnan(self.g)] = 230.0

    def at(self, x, z):
        x = (np.asarray(x, np.float64) - self.x0) / TS
        z = (np.asarray(z, np.float64) - self.z0) / TS
        c = np.clip(np.floor(x).astype(np.int64), 0, self.g.shape[1] - 2)
        r = np.clip(np.floor(z).astype(np.int64), 0, self.g.shape[0] - 2)
        fx, fz = np.clip(x - c, 0, 1), np.clip(z - r, 0, 1)
        g = self.g
        return ((g[r, c] * (1 - fx) + g[r, c + 1] * fx) * (1 - fz)
                + (g[r + 1, c] * (1 - fx) + g[r + 1, c + 1] * fx) * fz)

    def tile(self, tx, tz):
        xs = tx * TILE + np.arange(NT) * TS
        zs = tz * TILE + np.arange(NT) * TS
        X, Z = np.meshgrid(xs, zs)
        return self.at(X, Z).astype(np.float32)


# ------------------------------------------------------------------ budovy
STRECHA_BARVA = (195, 145, 120)

ZDI = {
    "panel": [(226, 218, 200), (238, 228, 204), (216, 184, 142), (196, 210, 218), (228, 196, 168),
              (241, 237, 230), (206, 214, 188), (233, 206, 150)],
    "hala": [(196, 198, 202), (214, 214, 208), (172, 180, 188), (222, 215, 198), (158, 170, 182)],
    "dum": [(234, 227, 212), (228, 209, 168), (214, 180, 132), (224, 194, 180), (199, 208, 180),
            (196, 200, 206), (240, 236, 228), (205, 148, 118), (188, 174, 160), (235, 217, 190),
            (208, 216, 224), (219, 202, 148)],
    "centrum": [(232, 220, 190), (222, 196, 150), (236, 232, 222), (210, 170, 140), (200, 206, 196),
                (226, 208, 182), (190, 180, 170)],
}
STYLY = {"dum": 0, "panel": 1, "hala": 2, "mala": 3, "centrum": 4}
PALETA_ZDI = sorted({c for p in ZDI.values() for c in p})


def zed_index(c):
    return PALETA_ZDI.index(tuple(c))


class Orto:
    def __init__(self):
        self.d = os.path.join(RAW, "orto")
        self.cache = collections.OrderedDict()

    def blok(self, bx, by):
        k = (bx, by)
        if k not in self.cache:
            p = os.path.join(self.d, f"{bx}_{by}.jpg")
            self.cache[k] = np.asarray(Image.open(p).convert("RGB")) if os.path.exists(p) else None
            if len(self.cache) > 16:
                self.cache.popitem(last=False)
        self.cache.move_to_end(k)
        return self.cache[k]

    def barva(self, pts):
        """Mediánová barva v bodech (x,z ve hře)."""
        out = []
        for x, z in pts:
            E, N = x + E0, N0 - z
            bx, by = math.floor(E / BLOK), math.floor(N / BLOK)
            a = self.blok(bx, by)
            if a is None:
                continue
            h, w = a.shape[:2]
            px = min(w - 1, int((E - bx * BLOK) / BLOK * w))
            py = min(h - 1, int(((by + 1) * BLOK - N) / BLOK * h))
            out.append(a[py, px])
        if not out:
            return None
        return np.median(np.array(out), axis=0)


def budovy(teren, ctvrti):
    import DracoPy
    listy = json.load(open(os.path.join(RAW, "domy", "uzly.json")))
    orto = Orto()
    stred = next(g for n, g in ctvrti if n.endswith("střed"))
    shapely.prepare(stred)
    dlazdice = collections.defaultdict(list)
    celkem = 0
    stat_v = stat_t = 0
    # uzly seřazené po blocích, ať se ortofoto nenačítá pořád dokola
    listy.sort(key=lambda n: (int(n["obb"]["center"][0] // BLOK), int(n["obb"]["center"][1] // BLOK)))
    for ni, n in enumerate(listy):
        r = n["mesh"]["geometry"]["resource"]
        m = DracoPy.decode(open(os.path.join(RAW, "domy", f"{r}.drc"), "rb").read())
        P = np.array(m.points, np.float64) + np.array(n["obb"]["center"])
        F = np.array(m.faces).reshape(-1, 3)
        att = {a["unique_id"]: a["data"] for a in m.attributes}
        col = att[2][:, :3].astype(np.int16)
        fid = att[3].ravel()
        # do herních souřadnic (x, y nahoru, z na jih)
        V = np.column_stack([P[:, 0] - E0, P[:, 2], N0 - P[:, 1]])
        ff = fid[F[:, 0]]
        order = np.argsort(ff, kind="stable")
        F, ff = F[order], ff[order]
        starts = np.flatnonzero(np.r_[True, ff[1:] != ff[:-1], True])
        for k in range(len(starts) - 1):
            tri = F[starts[k]:starts[k + 1]]
            pts = V[tri]                      # (t,3,3)
            base = float(pts[:, :, 1].min())
            strecha = (np.abs(col[tri[:, 0]] - STRECHA_BARVA).sum(axis=1) < 24)
            a, b, c = pts[:, 0], pts[:, 1], pts[:, 2]
            nn = np.cross(b - a, c - a)
            ln = np.linalg.norm(nn, axis=1)
            ny = np.abs(nn[:, 1]) / np.maximum(ln, 1e-9)
            sel = strecha & (ln > 0.02) & (ny > 0.12)
            if not sel.any():
                sel = (ln > 0.02) & (ny > 0.12) & (pts[:, :, 1].mean(axis=1) > base + 1.0)
            if not sel.any():
                continue
            rt = pts[sel]
            plocha = float((ln[sel] * ny[sel]).sum() / 2)
            if plocha < 9:
                continue
            q = np.round(rt.reshape(-1, 3) / 0.04).astype(np.int64)
            uq, inv = np.unique(q, axis=0, return_inverse=True)
            T = inv.reshape(-1, 3)
            dobry = (T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2])
            T = T[dobry]
            if not len(T):
                continue
            U = uq * 0.04
            cx, cz = float(U[:, 0].mean()), float(U[:, 2].mean())
            top = float(U[:, 1].max())
            vyska = top - base
            zem = teren.at(U[:, 0], U[:, 2])
            spodek = min(base, float(np.min(zem))) - 0.3
            ext = max(np.ptp(U[:, 0]), np.ptp(U[:, 2]))
            if plocha < 38 or vyska < 3.2:
                druh = "mala"
            elif plocha > 1300 and vyska < 13:
                druh = "hala"
            elif vyska > 17 and ext > 22:
                druh = "panel"
            elif vyska > 9 and stred.contains(Point(cx, cz)):
                druh = "centrum"
            else:
                druh = "dum"
            h = zlib.crc32(struct.pack("<ii", int(cx), int(cz)))
            paleta = ZDI["panel" if druh == "panel" else "hala" if druh == "hala" else "centrum" if druh == "centrum" else "dum"]
            zed = paleta[h % len(paleta)]
            # barva střechy z leteckého snímku
            stredy = rt.mean(axis=1)
            if len(stredy) > 14:
                stredy = stredy[:: len(stredy) // 14]
            bar = orto.barva(stredy[:, [0, 2]])
            if bar is None:
                bar = np.array(STRECHA_BARVA)
            lum = bar @ [0.3, 0.59, 0.11]
            bar = np.clip((bar - lum) * 1.18 + lum * 1.0 + 4, 25, 232)
            tx, tz = math.floor(cx / TILE), math.floor(cz / TILE)
            plochy = rovinne_plochy(U, T)
            if not plochy:
                continue
            dlazdice[(tx, tz)].append((STYLY[druh], zed, tuple(int(v) for v in bar), spodek, base, plochy))
            celkem += 1
            stat_v += sum(len(r) for f in plochy for r in f)
            stat_t += len(plochy)
        if ni % 100 == 0:
            log(f"budovy {ni}/{len(listy)} uzlů, {celkem} domů")
    log(f"budovy: {celkem} domů, {stat_v} vrcholů v {stat_t} plochách střech")
    return dlazdice


def zjednodus(ring, tol=0.18):
    """Vypustí body ležící na přímce mezi sousedy."""
    pts = list(ring)
    i = 0
    while len(pts) > 3 and i < len(pts):
        a, b, c = pts[i - 1], pts[i], pts[(i + 1) % len(pts)]
        ac = c - a
        L = np.linalg.norm(ac)
        d = np.linalg.norm(np.cross(b - a, ac)) / L if L > 1e-6 else np.linalg.norm(b - a)
        if d < tol:
            pts.pop(i)
            i = max(0, i - 1)
        else:
            i += 1
    return np.array(pts)


def rovinne_plochy(U, T):
    """Sloučí trojúhelníky střech do rovinných ploch: [[obrys, díra, …], …] (body x,y,z)."""
    a, b, c = U[T[:, 0]], U[T[:, 1]], U[T[:, 2]]
    n = np.cross(b - a, c - a)
    ln = np.linalg.norm(n, axis=1)
    ok = ln > 0.02
    T, n, a, ln = T[ok], n[ok], a[ok], ln[ok]
    if not len(T):
        return []
    n = n / ln[:, None]
    n[n[:, 1] < 0] *= -1
    d = (n * a).sum(axis=1)
    skupiny = []
    for i in range(len(T)):
        for s in skupiny:
            if np.dot(n[i], s[0]) > 0.996 and np.abs(U[T[i]] @ s[0] - s[1]).max() < 0.22:
                s[2].append(i)
                break
        else:
            skupiny.append((n[i], d[i], [i]))
    out = []
    for _, _, idx in skupiny:
        hrany = collections.Counter()
        for i in idx:
            t = T[i]
            for k in range(3):
                e = (int(t[k]), int(t[(k + 1) % 3]))
                hrany[(min(e), max(e))] += 1
        sousede = collections.defaultdict(list)
        for (u, v), pocet in hrany.items():
            if pocet == 1:
                sousede[u].append(v)
                sousede[v].append(u)
        hotove = set()
        rings = []
        for start in list(sousede):
            while True:
                volne = [v for v in sousede[start] if (min(start, v), max(start, v)) not in hotove]
                if not volne:
                    break
                ring = [start]
                prev, cur = start, volne[0]
                hotove.add((min(prev, cur), max(prev, cur)))
                while cur != start and len(ring) < 2000:
                    ring.append(cur)
                    dalsi = [v for v in sousede[cur] if (min(cur, v), max(cur, v)) not in hotove]
                    if not dalsi:
                        break
                    prev, cur = cur, dalsi[0]
                    hotove.add((min(prev, cur), max(prev, cur)))
                if len(ring) >= 3:
                    r = zjednodus(U[ring])
                    x, z = r[:, 0], r[:, 2]
                    plocha = 0.5 * abs(np.dot(x, np.roll(z, -1)) - np.dot(z, np.roll(x, -1)))
                    if plocha > 0.8:
                        rings.append((plocha, r))
        if not rings:
            continue
        rings.sort(key=lambda r: -r[0])
        # první obrys je vnější; další uvnitř jsou díry, ostatní samostatné plochy
        zbyvaji = [r for _, r in rings]
        while zbyvaji:
            vnejsi = zbyvaji.pop(0)
            P = Polygon(vnejsi[:, [0, 2]])
            face, jine = [vnejsi], []
            for r in zbyvaji:
                q = r[:, [0, 2]].mean(axis=0)
                (face if P.contains(Point(q)) else jine).append(r)
            out.append(face[:12])
            zbyvaji = jine
    return out[:200]


# ------------------------------------------------------------------ OSM
TRIDY = {  # class id, šířka v m
    "motorway": (0, 11.5), "trunk": (0, 11), "primary": (1, 10), "secondary": (2, 8.5), "tertiary": (3, 7.5),
    "unclassified": (4, 6), "residential": (4, 6), "living_street": (5, 5), "service": (6, 3.8),
    "pedestrian": (7, 6), "footway": (8, 2.0), "path": (9, 1.4), "track": (10, 2.8), "cycleway": (11, 2.2),
    "steps": (12, 2.0), "motorway_link": (0, 6), "trunk_link": (0, 6), "primary_link": (1, 6),
    "secondary_link": (2, 5.5), "tertiary_link": (3, 5.5), "busway": (6, 4), "road": (4, 5), "platform": (13, 2.4),
}
AUTA = {0, 1, 2, 3, 4, 5, 6}
# typy ploch (pořadí = pořadí malování)
P_RES, P_IND, P_COMM, P_FARM, P_GRASS, P_ALOT, P_CEM, P_SCHOOL, P_PARK, P_FOREST, P_SCRUB, P_PLAZA, P_PARKING, \
    P_PITCH, P_PLAY, P_WATER, P_SIDEWALK_AREA, P_FLOWER, P_GRAVEL, P_PLATFORM, P_POOL = range(21)


def typ_plochy(t):
    lu, na, le, am, hw = t.get("landuse"), t.get("natural"), t.get("leisure"), t.get("amenity"), t.get("highway")
    ww = t.get("waterway")
    if na == "water" or lu in ("reservoir", "basin") or ww == "riverbank":
        return P_WATER
    if le == "swimming_pool":
        return P_POOL
    if lu == "forest" or na == "wood":
        return P_FOREST
    if na == "scrub":
        return P_SCRUB
    if le in ("park", "garden"):
        return P_PARK
    if le in ("pitch", "track"):
        return P_PITCH
    if le == "playground":
        return P_PLAY
    if am == "parking" and t.get("parking") != "underground":
        return P_PARKING
    if am in ("school", "university", "hospital") or le in ("stadium", "sports_centre"):
        return P_SCHOOL
    if lu == "cemetery" or am == "grave_yard":
        return P_CEM
    if lu == "allotments":
        return P_ALOT
    if lu in ("grass", "meadow", "village_green", "recreation_ground", "orchard", "vineyard") or na == "grassland":
        return P_GRASS
    if lu == "residential":
        return P_RES
    if lu in ("industrial", "railway", "construction", "brownfield", "quarry", "landfill", "garages"):
        return P_IND
    if lu in ("commercial", "retail"):
        return P_COMM
    if lu in ("farmland", "farmyard"):
        return P_FARM
    if t.get("place") == "square" or (hw == "pedestrian" and t.get("area") == "yes") or am == "marketplace":
        return P_PLAZA
    return None


# bodové prvky
B_LAMP, B_SIGNAL, B_CROSSNODE, B_BENCH, B_BIN, B_POSTBOX, B_FOUNTAIN, B_CLOCK, B_VENDING, B_MEMORIAL, B_CHIMNEY, \
    B_MAST, B_PYLON, B_WATERTOWER, B_BIKE = range(15)

# druhy obchodů a služeb (pořadí = číslo ve hře)
OBCHODY = ["potraviny", "elektro", "drogerie", "lékárna", "restaurace", "kavárna", "rychlé občerstvení",
           "banka", "pošta", "móda", "pekárna", "květiny", "knihy", "sport", "nábytek a dům", "auto",
           "služby", "obchod", "kultura", "benzínka", "hospoda", "obchodní centrum"]
SHOP_DRUH = {"supermarket": 0, "convenience": 0, "greengrocer": 0, "butcher": 0, "deli": 0, "alcohol": 0,
             "electronics": 1, "computer": 1, "mobile_phone": 1, "electrical": 1, "hifi": 1,
             "chemist": 2, "cosmetics": 2, "clothes": 9, "shoes": 9, "fashion_accessories": 9, "boutique": 9,
             "bakery": 10, "pastry": 10, "florist": 11, "books": 12, "stationery": 12, "sports": 13, "bicycle": 13,
             "outdoor": 13, "furniture": 14, "doityourself": 14, "hardware": 14, "garden_centre": 14, "interior_decoration": 14,
             "car": 15, "car_repair": 15, "car_parts": 15, "tyres": 15, "hairdresser": 16, "beauty": 16,
             "optician": 16, "travel_agency": 16, "laundry": 16, "mall": 21, "department_store": 21}
AMENITY_DRUH = {"pharmacy": 3, "restaurant": 4, "cafe": 5, "fast_food": 6, "bank": 7, "post_office": 8,
                "cinema": 18, "theatre": 18, "library": 18, "fuel": 19, "pub": 20, "bar": 20, "ice_cream": 5}


def obchod_z_tagu(t):
    nazev = t.get("name") or t.get("brand")
    if not nazev:
        return None
    s, a = t.get("shop"), t.get("amenity")
    if a in AMENITY_DRUH:
        return AMENITY_DRUH[a], nazev
    if s and s not in ("vacant", "no"):
        return SHOP_DRUH.get(s, 17), nazev
    return None


# parkoviště jako v UE verzi (ue/mapa/parkoviste.py): bez stání podél ulic a soukromých, od 15 míst
PODEL_ULICE = ("street_side", "lane", "on_kerb", "layby", "half_on_kerb")
NEVEREJNE = ("private", "no", "permit", "employees", "residents")


def velka_parkoviste(parkoviste):
    """Plochy v místních metrech -> [[x, z, míst, druh, název]]; dílky do 6 m od sebe se spojí."""
    if not parkoviste:
        return []
    g = [geom_local(p[0]) for p in parkoviste]
    spoj = shapely.union_all(shapely.buffer(np.array(g, dtype=object), 3.0))
    casti = list(getattr(spoj, "geoms", [spoj]))
    strom = STRtree(casti)
    cleny = collections.defaultdict(list)
    for gg, p in zip(g, parkoviste):
        hit = strom.query(gg.representative_point(), predicate="within")
        if len(hit):
            cleny[int(hit[0])].append((gg, p))
    out = []
    for i, vlastni in cleny.items():
        mist = sum(p[1] or int(gg.area * (3 if p[3] & 2 else 1) / 27) for gg, p in vlastni)
        if mist < 15:
            continue
        druh = 0
        for _, p in vlastni:
            druh |= p[3]
        nazev = next((p[2] for _, p in vlastni if p[2]), "")
        bod = casti[i].representative_point()
        out.append([round(bod.x), round(bod.y), int(mist), druh, nazev[:60]])
    return out


def nacti_osm():
    log("čtu OSM…")
    silnice, koleje, plochy, cary, body, vodni_toky = [], [], [], [], [], []
    obchody = []
    parkoviste = []
    p = os.path.join(RAW, "brno.osm.pbf")
    wkb = osmium.geom.WKBFactory()
    fp = osmium.FileProcessor(p).with_locations().with_areas()
    for o in fp:
        if o.is_node():
            if not o.tags:
                continue
            t = o.tags
            typ = None
            hw, am = t.get("highway"), t.get("amenity")
            if hw == "traffic_signals":
                typ = B_SIGNAL
            elif am == "bench":
                typ = B_BENCH
            elif am == "waste_basket":
                typ = B_BIN
            elif am == "post_box":
                typ = B_POSTBOX
            elif am == "fountain" or am == "drinking_water":
                typ = B_FOUNTAIN
            elif am == "clock":
                typ = B_CLOCK
            elif am == "vending_machine":
                typ = B_VENDING
            elif am == "bicycle_parking":
                typ = B_BIKE
            elif t.get("historic") in ("memorial", "monument"):
                typ = B_MEMORIAL
            elif t.get("man_made") == "chimney":
                typ = B_CHIMNEY
            elif t.get("man_made") in ("mast", "tower"):
                typ = B_MAST
            elif t.get("man_made") == "water_tower":
                typ = B_WATERTOWER
            elif t.get("power") == "tower":
                typ = B_PYLON
            if typ is not None:
                body.append((typ, o.location.lon, o.location.lat))
            ob = obchod_z_tagu(t)
            if ob:
                obchody.append((ob[0], ob[1], o.location.lon, o.location.lat))
        elif o.is_way():
            t = o.tags
            hw, rw, ww = t.get("highway"), t.get("railway"), t.get("waterway")
            try:
                ll = [(n.ref, n.location.lon, n.location.lat) for n in o.nodes]
            except osmium.InvalidLocationError:
                continue
            if len(ll) < 2:
                continue
            if hw in TRIDY and not (hw == "pedestrian" and t.get("area") == "yes"):
                silnice.append((hw, dict(t), ll))
            elif rw == "platform" or t.get("public_transport") == "platform":
                silnice.append(("platform", dict(t), ll))
            if rw in ("tram", "rail", "light_rail"):
                koleje.append((rw, dict(t), ll))
            if o.is_closed() and ("shop" in t or "amenity" in t):
                ob = obchod_z_tagu(t)
                if ob:
                    obchody.append((ob[0], ob[1], sum(p[1] for p in ll[:-1]) / (len(ll) - 1), sum(p[2] for p in ll[:-1]) / (len(ll) - 1)))
            if ww in ("river", "stream") and t.get("tunnel") != "culvert":
                vodni_toky.append((ww, ll, t.get("tunnel")))
            b = t.get("barrier")
            if b in ("wall", "fence", "hedge", "retaining_wall", "city_wall", "guard_rail"):
                typ = {"wall": 0, "retaining_wall": 0, "city_wall": 3, "fence": 1, "hedge": 2, "guard_rail": 4}[b]
                cary.append((typ, ll))
        elif o.is_area():
            t = o.tags
            if t.get("amenity") == "parking" and t.get("parking") not in PODEL_ULICE and t.get("access") not in NEVEREJNE:
                try:
                    g = shapely.from_wkb(bytes.fromhex(wkb.create_multipolygon(o)))
                    mist = t.get("capacity", "")
                    nazev = t.get("name") or ""
                    pr = t.get("park_ride") not in (None, "no") or "P+R" in nazev
                    dum = t.get("parking") in ("multi-storey", "rooftop") or t.get("building") in ("parking", "yes")
                    parkoviste.append((g, int(mist) if mist.isdigit() else 0, nazev,
                                       (1 if pr else 0) | (2 if dum else 0) | (4 if t.get("parking") == "underground" else 0)))
                except Exception:
                    pass
            typ = typ_plochy(t)
            if typ is None:
                continue
            try:
                g = shapely.from_wkb(bytes.fromhex(wkb.create_multipolygon(o)))
            except Exception:
                continue
            plochy.append((typ, g))
    log(f"OSM: {len(silnice)} cest, {len(koleje)} kolejí, {len(plochy)} ploch, {len(cary)} bariér, {len(body)} bodů, {len(obchody)} obchodů")
    return silnice, koleje, plochy, cary, body, vodni_toky, obchody, parkoviste


def na_local(ll):
    a = np.array([(lo, la) for _, lo, la in ll])
    x, z = lonlat_local(a[:, 0], a[:, 1])
    return np.column_stack([x, z])


def geom_local(g):
    def f(c):
        x, z = lonlat_local(c[:, 0], c[:, 1])
        return np.column_stack([x, z])
    return shapely.transform(g, f)


# ------------------------------------------------------------------ mosty
def _delky(P):
    return np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])


def _zahustit(P, krok=6.0):
    Q = [P[0]]
    for a, b in zip(P[:-1], P[1:]):
        k = max(1, int(math.ceil(np.linalg.norm(b - a) / krok)))
        for j in range(1, k + 1):
            Q.append(a + (b - a) * j / k)
    return np.array(Q)


def mosty_a_podjezdy(silnice, koleje, teren):
    """Mostovky, nájezdy na ně a podjezdy pod nimi.

    DMT má mosty odstraněné: pod mostem je silnice, vedle násep. Mostovka se proto
    dává do výšky náspu (z terénu na navazující trati), nejméně 4,8 m nad silnicí,
    a pod navazující trať se terén dosype. Vrací {("s"|"k", index cesty): P s výškou}.
    """
    linie = [("s", i, hw, t, ll, na_local(ll)) for i, (hw, t, ll) in enumerate(silnice) if hw not in ("platform", "steps")]
    linie += [("k", i, rw, t, ll, na_local(ll)) for i, (rw, t, ll) in enumerate(koleje)]
    most = [m for m in linie if m[3].get("bridge") not in (None, "no") and not m[3].get("tunnel")]
    pod = [m for m in linie if m[3].get("bridge") in (None, "no") and not m[3].get("tunnel")]
    rodic = {}

    def koren(a):
        while rodic.setdefault(a, a) != a:
            rodic[a] = rodic[rodic[a]]
            a = rodic[a]
        return a

    for m in most:
        ll = m[4]
        for n in ll[1:]:
            rodic[koren((m[0], n[0]))] = koren((m[0], ll[0][0]))
    stupen = collections.Counter()
    bod = {}
    for m in most:
        ll, P = m[4], m[5]
        for i, n in enumerate(ll):
            stupen[(m[0], n[0])] += 2 if 0 < i < len(ll) - 1 else 1
            bod[(m[0], n[0])] = P[i]
    sousede = collections.defaultdict(list)
    for m in pod:
        ll, P = m[4], m[5]
        for i in range(len(ll) - 1):
            L = float(np.linalg.norm(P[i + 1] - P[i]))
            sousede[(m[0], ll[i][0])].append(((m[0], ll[i + 1][0]), P[i], P[i + 1], L))
            sousede[(m[0], ll[i + 1][0])].append(((m[0], ll[i][0]), P[i + 1], P[i], L))

    def pochuzka(ref, dosah=48.0):
        """Body na navazujících cestách za koncem mostu: [(x, z, vzdálenost od konce)]."""
        fronta, videno, body = [(ref, 0.0)], {ref: 0.0}, []
        while fronta:
            r, d = fronta.pop()
            for r2, a, b, L in sousede.get(r, []):
                for f in np.arange(0, 1.001, min(1.0, 4.0 / max(L, 0.1))):
                    dd = d + L * f
                    if dd <= dosah:
                        q = a + (b - a) * f
                        body.append((q[0], q[1], dd))
                if d + L < dosah and videno.get(r2, 1e9) > d + L:
                    videno[r2] = d + L
                    fronta.append((r2, d + L))
        return np.array(body) if body else np.zeros((0, 3))

    skupiny = collections.defaultdict(list)
    for m in most:
        skupiny[koren((m[0], m[4][0][0]))].append(m)
    pod_strom = STRtree([LineString(m[5]) for m in pod])
    konce = collections.defaultdict(list)
    for ref, st in stupen.items():
        if st == 1:
            konce[koren(ref)].append(ref)

    vysledek, dosypat, vykopat = {}, [], []
    for k, cesty in skupiny.items():
        e = konce.get(k) or [(cesty[0][0], cesty[0][4][0][0]), (cesty[0][0], cesty[0][4][-1][0])]
        E = np.array([bod[r] for r in e])
        nasypy, eh = [], []
        for r in e:
            h0 = float(teren.at(*bod[r]))
            okoli = pochuzka(r)
            h = h0
            if len(okoli):
                h = max(h0, min(h0 + 7.0, float(np.percentile(teren.at(okoli[:, 0], okoli[:, 1]), 85))))
            eh.append(h)
            nasypy.append(okoli)
        eh = np.array(eh)
        husté = []
        for m in cesty:
            Q = _zahustit(m[5])
            d = np.sqrt(((Q[:, None, :] - E[None, :, :]) ** 2).sum(axis=2))
            w = 1.0 / np.maximum(d, 0.05) ** 2
            h = (w * eh[None, :]).sum(axis=1) / w.sum(axis=1)
            husté.append((m, Q, h))
        # výška nad tím, co vede pod mostem
        zdvih = 0.0
        pod_mostem = []
        for m, Q, h in husté:
            g = LineString(Q)
            for j in pod_strom.query(g, predicate="intersects"):
                u = pod[j]
                x = g.intersection(LineString(u[5]))
                if x.is_empty:
                    continue
                x = x.representative_point()
                d_kraj = min(math.dist((x.x, x.y), c) for c in (Q[0], Q[-1]))
                if d_kraj < 1.0:
                    continue
                auto = u[0] == "k" or TRIDY[u[2]][0] <= 6
                i = int(np.argmin(((Q - (x.x, x.y)) ** 2).sum(axis=1)))
                potreba = float(teren.at(x.x, x.y)) + (4.8 if auto else 3.2)
                zdvih = max(zdvih, potreba - h[i])
                pod_mostem.append((u, x.x, x.y))
        zdvih = min(zdvih, 6.0)
        for m, Q, h in husté:
            h = np.maximum(h + zdvih, teren.at(Q[:, 0], Q[:, 1])) + 0.08
            vysledek[(m[0], m[1])] = np.column_stack([Q, h])
        for r, h, okoli in zip(e, eh, nasypy):
            sklon = 0.045 if r[0] == "k" else 0.07
            for x, z, d in okoli:
                dosypat.append((x, z, h + zdvih - max(0.0, d - 6) * sklon - 0.15))
        vykopat.extend(pod_mostem)

    # terén: dosypat pod nájezdy, ale nikdy ne do podjezdu
    g = teren.g
    zakaz = np.zeros(g.shape, bool)
    for u, x, z in vykopat:
        ll, P = u[4], u[5]
        polo = (10.0 if u[0] == "s" and TRIDY[u[2]][0] <= 3 else 7.0) if u[0] == "s" else 6.0
        s = _delky(P)
        if s[-1] < 1:
            continue
        t = np.arange(0, s[-1] + 2, 2.0)
        px, pz = np.interp(t, s, P[:, 0]), np.interp(t, s, P[:, 1])
        sx = int(np.argmin((px - x) ** 2 + (pz - z) ** 2))
        okno = np.abs(t - t[sx]) <= 34
        a, b = np.flatnonzero(okno)[[0, -1]]
        ha, hb = float(teren.at(px[a], pz[a])), float(teren.at(px[b], pz[b]))
        for i in range(a, b + 1):
            cil = ha + (hb - ha) * ((t[i] - t[a]) / max(1.0, t[b] - t[a]))
            c, r = (px[i] - teren.x0) / TS, (pz[i] - teren.z0) / TS
            for rr in range(int(r - 1), int(r + 3)):
                for cc in range(int(c - 1), int(c + 3)):
                    if 0 <= rr < g.shape[0] and 0 <= cc < g.shape[1] and math.hypot((cc - c) * TS, (rr - r) * TS) <= polo:
                        zakaz[rr, cc] = True
                        if t[i] - t[a] > 4 and t[b] - t[i] > 4:
                            g[rr, cc] = min(g[rr, cc], cil + 0.1)
    for x, z, h in dosypat:
        c, r = (x - teren.x0) / TS, (z - teren.z0) / TS
        for rr in (int(math.floor(r)), int(math.floor(r)) + 1):
            for cc in (int(math.floor(c)), int(math.floor(c)) + 1):
                if 0 <= rr < g.shape[0] and 0 <= cc < g.shape[1] and not zakaz[rr, cc] and \
                        math.hypot((cc - c) * TS, (rr - r) * TS) <= 9.0:
                    g[rr, cc] = max(g[rr, cc], h)
    log(f"mostů {len(skupiny)}, podjezdů {len(vykopat)}")
    return vysledek


def dlazdice_pro(geom_bounds):
    x0, z0, x1, z1 = geom_bounds
    for tx in range(math.floor(x0 / TILE), math.floor(x1 / TILE) + 1):
        for tz in range(math.floor(z0 / TILE), math.floor(z1 / TILE) + 1):
            yield tx, tz


def rozsekej_cary(cary, platne, okraj=12.0):
    """cary: [(meta, np.array(n,2))] -> {(tx,tz): [(meta, pts)]}; čáry oříznuté na dlaždici s okrajem."""
    out = collections.defaultdict(list)
    for meta, pts in cary:
        if len(pts) < 2:
            continue
        mn, mx = pts.min(0), pts.max(0)
        g = None
        for k in dlazdice_pro((mn[0] - okraj, mn[1] - okraj, mx[0] + okraj, mx[1] + okraj)):
            if k not in platne:
                continue
            bx0, bz0 = k[0] * TILE - okraj, k[1] * TILE - okraj
            bx1, bz1 = bx0 + TILE + 2 * okraj, bz0 + TILE + 2 * okraj
            if mn[0] >= bx0 and mx[0] <= bx1 and mn[1] >= bz0 and mx[1] <= bz1:
                out[k].append((meta, pts))
                continue
            if g is None:
                g = LineString(pts)
            c = g.intersection(box(bx0, bz0, bx1, bz1)) if pts.shape[1] == 3 else shapely.clip_by_rect(g, bx0, bz0, bx1, bz1)
            for part in getattr(c, "geoms", [c]):
                if part.geom_type == "LineString" and len(part.coords) >= 2:
                    out[k].append((meta, np.array(part.coords)))
    return out


def rozsekej_plochy(plochy, platne, okraj=4.0, tol=0.6, minplocha=6.0):
    out = collections.defaultdict(list)
    for typ, g in plochy:
        if g.is_empty:
            continue
        g = g.simplify(tol)
        if not g.is_valid:
            g = shapely.make_valid(g)
        if g.area < minplocha:
            continue
        mn = g.bounds
        for k in dlazdice_pro(mn):
            if k not in platne:
                continue
            bx0, bz0 = k[0] * TILE - okraj, k[1] * TILE - okraj
            c = g
            if not (mn[0] >= bx0 and mn[2] <= bx0 + TILE + 2 * okraj and mn[1] >= bz0 and mn[3] <= bz0 + TILE + 2 * okraj):
                c = shapely.clip_by_rect(g, bx0, bz0, bx0 + TILE + 2 * okraj, bz0 + TILE + 2 * okraj)
                if not c.is_valid:
                    c = shapely.make_valid(c)
            for part in getattr(c, "geoms", [c]):
                for pp in getattr(part, "geoms", [part]):
                    if pp.geom_type != "Polygon" or pp.area < minplocha:
                        continue
                    rings = [np.array(pp.exterior.coords)[:-1]]
                    rings += [np.array(i.coords)[:-1] for i in pp.interiors if Polygon(i).area > minplocha * 3]
                    out[k].append((typ, rings[:200]))
    return out


# ------------------------------------------------------------------ graf ulic pro navigaci
def graf(silnice, jmeno_id):
    """Uzly = křižovatky a konce, hrany = úseky mezi nimi."""
    pouzite = [(hw, t, ll) for hw, t, ll in silnice
               if hw != "platform" and t.get("area") != "yes" and t.get("access") not in ("no",)]
    stupen = collections.Counter()
    for _, _, ll in pouzite:
        for i, n in enumerate(ll):
            stupen[n[0]] += 2 if 0 < i < len(ll) - 1 else 1
            if i in (0, len(ll) - 1):
                stupen[n[0]] += 1
    uzly = {}
    poradi = []
    hrany = []

    def uzel(ref, p):
        if ref not in uzly:
            uzly[ref] = len(poradi)
            poradi.append(p)
        return uzly[ref]

    for hw, t, ll in pouzite:
        cls = TRIDY[hw][0]
        P = na_local(ll)
        ow = t.get("oneway")
        smer = 1 if ow in ("yes", "1", "true") or (hw == "motorway" and ow != "no") or t.get("junction") == "roundabout" else (-1 if ow == "-1" else 0)
        auta = cls in AUTA and t.get("motor_vehicle") != "no" and t.get("access") not in ("private",)
        nm = jmeno_id(t.get("name") or t.get("ref") or "")
        flags = (1 if auta else 0) | ((2 if smer == 1 else 4 if smer == -1 else 0)) | (8 if t.get("bridge") else 0) | (16 if t.get("tunnel") else 0)
        i0 = 0
        for i in range(1, len(ll)):
            if stupen[ll[i][0]] > 2 or i == len(ll) - 1:
                seg = P[i0:i + 1]
                g = LineString(seg).simplify(1.5)
                pts = np.array(g.coords)
                a = uzel(ll[i0][0], seg[0])
                b = uzel(ll[i][0], seg[-1])
                L = float(np.hypot(*np.diff(pts, axis=0).T).sum())
                if a != b or L > 5:
                    hrany.append((a, b, cls, flags, nm, pts))
                i0 = i
    log(f"graf: {len(poradi)} uzlů, {len(hrany)} hran")
    return np.array(poradi), hrany


# ------------------------------------------------------------------ hlavní
def main():
    os.makedirs(BUILD, exist_ok=True)
    ctvrti = nacti_ctvrti()
    mesto = unary_union([g for _, g in ctvrti])
    okoli = mesto.buffer(250)
    shapely.prepare(okoli)
    x0, z0, x1, z1 = okoli.bounds
    platne = set()
    for k in dlazdice_pro(okoli.bounds):
        if okoli.intersects(box(k[0] * TILE, k[1] * TILE, (k[0] + 1) * TILE, (k[1] + 1) * TILE)):
            platne.add(k)
    log(f"{len(platne)} dlaždic")
    teren = Teren()
    log("terén načten", teren.g.shape, float(teren.g.min()), float(teren.g.max()))

    domy_cache = os.path.join(BUILD, "budovy.pkl")
    import pickle
    if os.path.exists(domy_cache):
        domy = pickle.load(open(domy_cache, "rb"))
    else:
        domy = budovy(teren, ctvrti)
        pickle.dump(dict(domy), open(domy_cache, "wb"), protocol=4)

    silnice, koleje, plochy, cary, body, toky, obchody, parkoviste = nacti_osm()
    vysky = mosty_a_podjezdy(silnice, koleje, teren)
    tram = [vysky[k] for k in vysky if k[0] == "k" and koleje[k[1]][0] == "tram"]
    np.savez_compressed(os.path.join(BUILD, "teren.npz"), g=teren.g, x0=teren.x0, z0=teren.z0,
                        mosty=np.vstack(tram) if tram else np.zeros((0, 3)))

    jmena = [""]
    jmena_idx = {"": 0}

    def jmeno_id(s):
        if s not in jmena_idx:
            jmena_idx[s] = len(jmena)
            jmena.append(s)
        return jmena_idx[s]

    # --- cesty (vozovky do dlaždic)
    sil = []
    for isil, (hw, t, ll) in enumerate(silnice):
        cls, w = TRIDY[hw]
        lanes = 0
        try:
            lanes = int(float(t.get("lanes", "0").split(";")[0]))
        except ValueError:
            pass
        if t.get("width"):
            try:
                w = max(1.0, min(25.0, float(t["width"].replace(",", ".").split()[0])))
            except ValueError:
                pass
        elif lanes and cls in AUTA:
            w = max(w, lanes * 3.1)
        ow = t.get("oneway") == "yes"
        flags = (1 if t.get("bridge") else 0) | (2 if t.get("tunnel") else 0) | (4 if ow else 0) | \
                (8 if t.get("surface") in ("sett", "cobblestone", "paving_stones", "unhewn_cobblestone") else 0) | \
                (16 if t.get("surface") in ("gravel", "dirt", "ground", "compacted", "fine_gravel", "earth", "grass") else 0)
        layer = 0
        try:
            layer = max(-3, min(3, int(t.get("layer", "0"))))
        except ValueError:
            pass
        P = vysky.get(("s", isil))
        sil.append(((cls, int(round(w * 10)), flags, max(0, min(9, lanes)), layer, jmeno_id(t.get("name") or "")), P if P is not None else na_local(ll)))

    log(f"mostů (úseků silnic) {sum(1 for k in vysky if k[0] == 's')}")

    # chodníky a přechody z pasportu města
    ch = json.load(open(os.path.join(RAW, "vrstvy", "chodniky.json")))
    pr = json.load(open(os.path.join(RAW, "vrstvy", "prechody.json")))
    chodniky = []
    for f in ch:
        for path in f.get("geometry", {}).get("paths", []):
            if len(path) >= 2:
                chodniky.append((0, sj_local(path)))
    prechody = []
    for f in pr:
        for path in f.get("geometry", {}).get("paths", []):
            if len(path) >= 2:
                prechody.append((0, sj_local(path)))
    log(f"chodníky {len(chodniky)}, přechody {len(prechody)}")

    # koleje
    kol = [((0 if rw == "tram" else 1, 1 if t.get("bridge") and not t.get("tunnel") else 0, 1 if t.get("tunnel") else 0), na_local(ll)) for rw, t, ll in koleje]
    for i in range(len(kol)):
        if ("k", i) in vysky:
            kol[i] = (kol[i][0], vysky[("k", i)])

    # plochy
    area = [(typ, geom_local(g)) for typ, g in plochy]
    zelen = json.load(open(os.path.join(RAW, "vrstvy", "zelen.json")))
    kere = []
    for f in zelen:
        nazev = (f["attributes"].get("druh_bio_kod") or "")
        if not isinstance(nazev, str):
            continue
        n = nazev.lower()
        if "trávník" in n or "předzahrádk" in n:
            typ = P_GRASS
        elif "záhon" in n or "růž" in n or "letnič" in n or "trvalk" in n:
            typ = P_FLOWER
        elif "keř" in n or "živé ploty" in n or "živý plot" in n:
            typ = P_SCRUB
        elif "bez vegeta" in n:
            typ = P_GRAVEL
        else:
            continue
        rings = f.get("geometry", {}).get("rings", [])
        if not rings or len(rings[0]) < 4:
            continue
        g = Polygon(sj_local(rings[0]), [sj_local(r) for r in rings[1:] if len(r) >= 4])
        area.append((typ, g))
        if typ == P_SCRUB:
            kere.append(g)
    # řeky a potoky bez plochy
    for ww, ll, tunnel in toky:
        if tunnel:
            continue
        g = LineString(na_local(ll)).buffer(5.5 if ww == "river" else 1.2, cap_style="round", quad_segs=3)
        area.append((P_WATER, g))
    log(f"plochy {len(area)}")

    # --- body
    bod = []
    for typ, lon, lat in body:
        x, z = lonlat_local(lon, lat)
        bod.append((typ, float(x), float(z), 0))
    lampy = json.load(open(os.path.join(RAW, "vrstvy", "lampy.json")))
    for f in lampy:
        g = f.get("geometry") or {}
        if "x" not in g:
            continue
        typ = (f["attributes"].get("typ_stožáru") or "")
        druh = 1 if typ.startswith("JB") or "DPMB" in typ or "-10" in typ or "-12" in typ else 0
        bod.append((B_LAMP, g["x"] - E0, N0 - g["y"], druh))

    # --- stromy
    st = json.load(open(os.path.join(RAW, "stromy.json")))
    stromy = []
    for f in st:
        a, g = f["attributes"], f.get("geometry")
        if not g:
            continue
        jm = a.get("cd_nazev") or ""
        if jm.startswith("Pařez") or jm.startswith("Popín"):
            continue
        ker = "keře" in jm
        konif = "jehli" in jm
        v = a.get("vyska_taxonu") or (1.4 if ker else {1: 4, 2: 8, 3: 13}.get(a.get("vek_tid"), 8))
        r = a.get("polomer_koruny") or (0.8 if ker else max(1.0, v * (0.18 if konif else 0.27)))
        stromy.append((g["x"] - E0, N0 - g["y"], float(v), float(r), (2 if ker else 0) + (1 if konif else 0)))
    log(f"stromy a keře {len(stromy)}")

    # --- rozdělení do dlaždic
    log("dlaždicuji…")
    T_sil = rozsekej_cary(sil, platne)
    T_chod = rozsekej_cary(chodniky, platne, 3)
    T_prech = rozsekej_cary(prechody, platne, 3)
    T_kol = rozsekej_cary(kol, platne, 4)
    T_bar = rozsekej_cary([(t, na_local(ll)) for t, ll in cary], platne, 0)
    T_area = rozsekej_plochy(area, platne)
    log("plochy rozděleny")
    T_obch = collections.defaultdict(list)
    for druh, nazev, lon, lat in obchody:
        x, z = lonlat_local(lon, lat)
        T_obch[(math.floor(x / TILE), math.floor(z / TILE))].append((druh, nazev, float(x), float(z)))
    T_body = collections.defaultdict(list)
    for t, x, z, e in bod:
        T_body[(math.floor(x / TILE), math.floor(z / TILE))].append((t, x, z, e))
    T_str = collections.defaultdict(list)
    for s in stromy:
        T_str[(math.floor(s[0] / TILE), math.floor(s[1] / TILE))].append(s)

    # --- zápis dlaždic
    index = {}
    blob = io.BytesIO()
    stat = collections.Counter()
    for n, k in enumerate(sorted(platne)):
        tx, tz = k
        ox, oz = tx * TILE, tz * TILE
        w = Zapis()
        h = teren.tile(tx, tz)
        base = float(h.min())
        w.f32(base)
        hc = np.round((h - base) * 20).astype(np.int64)        # po 5 cm
        pred = np.zeros_like(hc)
        pred[0, 1:] = hc[0, :-1]
        pred[1:, 0] = hc[:-1, 0]
        pred[1:, 1:] = hc[1:, :-1] + hc[:-1, 1:] - hc[:-1, :-1]
        for v in (hc - pred).ravel():
            w.svar(v)
        stat["teren"] += w.tell()

        start = w.tell()
        dl = domy.get(k, [])
        w.u16(len(dl))
        for styl, zed, strecha, spodek, pata, plochy_s in dl:
            w.u8(styl)
            w.u8(zed_index(zed))
            w.u8((strecha[0] * 6 // 256) * 42 + (strecha[1] * 7 // 256) * 6 + strecha[2] * 6 // 256)
            v0 = plochy_s[0][0][0]
            q0 = [int(round((v0[0] - ox) * 25)), int(round((spodek - base) * 10)), int(round((v0[2] - oz) * 25))]
            for v in q0:
                w.svar(v)
            w.var(max(0, int(round((pata - spodek) * 10))))
            w.var(len(plochy_s))
            prev = [q0[0], max(0, int(round((pata - spodek) * 10))) * 5, q0[2]]
            for face in plochy_s:
                w.var(len(face))
                for ring in face:
                    w.var(len(ring))
                    for p in ring:
                        cur = [int(round((p[0] - ox) * 25)), int(round((p[1] - spodek) * 50)), int(round((p[2] - oz) * 25))]
                        for a, b in zip(cur, prev):
                            w.svar(a - b)
                        prev = cur
        stat["budovy"] += w.tell() - start

        def body_q(pts):
            q = [np.round((pts[:, 0] - ox) * 10), np.round((pts[:, 1] - oz) * 10)]
            if pts.shape[1] == 3:
                q.append(np.round((pts[:, 2] - base) * 20))
            return np.column_stack(q).astype(np.int64)

        start = w.tell()
        L = T_sil.get(k, [])
        w.var(len(L))
        for (cls, wd, flags, lanes, layer, nm), pts in L:
            if (flags & 1) and pts.shape[1] != 3:
                flags &= ~1
            w.u8(cls)
            w.u8(min(255, wd))
            w.u8(flags)
            w.u8(lanes)
            w.u8(layer + 8)
            w.var(nm)
            w.cara(body_q(pts))
        stat["silnice"] += w.tell() - start

        start = w.tell()
        L = T_area.get(k, [])
        L.sort(key=lambda a: a[0])
        w.var(len(L))
        for typ, rings in L:
            w.u8(typ)
            w.var(len(rings))
            for r in rings:
                w.cara(body_q(r))
        stat["plochy"] += w.tell() - start

        start = w.tell()
        for src in (T_chod, T_prech):
            L = src.get(k, [])
            w.var(len(L))
            for _, pts in L:
                w.cara(body_q(pts))
        L = T_kol.get(k, [])
        w.var(len(L))
        for (typ, br, tu), pts in L:
            w.u8(typ | ((1 if pts.shape[1] == 3 else 0) << 1) | (tu << 2))
            w.cara(body_q(pts))
        L = T_bar.get(k, [])
        w.var(len(L))
        for typ, pts in L:
            w.u8(typ)
            w.cara(body_q(pts))
        stat["cary"] += w.tell() - start

        start = w.tell()
        L = T_body.get(k, [])
        w.var(len(L))
        for t, x, z, e in L:
            w.u8(t)
            w.u8(e)
            w.svar(round((x - ox) * 10))
            w.svar(round((z - oz) * 10))
        L = T_str.get(k, [])
        L.sort(key=lambda s: (int(s[1] / 25), s[0]))
        w.var(len(L))
        if L:
            a = np.array(L)
            w.cara(body_q(a[:, :2]))
            w.raw(np.clip(np.round(a[:, 2] * 5), 1, 255).astype(np.uint8).tobytes())    # výška po 20 cm
            w.raw(np.clip(np.round(a[:, 3] * 20), 4, 255).astype(np.uint8).tobytes())   # koruna po 5 cm
            w.raw(a[:, 4].astype(np.uint8).tobytes())
        L = T_obch.get(k, [])
        w.var(len(L))
        for druh, nazev, x, z in L:
            w.u8(druh)
            w.svar(round((x - ox) * 10))
            w.svar(round((z - oz) * 10))
            w.text(nazev[:40])
        stat["body"] += w.tell() - start

        z = gzip.compress(w.bytes(), 9, mtime=0)
        index[f"{tx},{tz}"] = [blob.tell(), len(z)]
        blob.write(z)
    open(os.path.join(BUILD, "tiles.bin"), "wb").write(blob.getvalue())
    log("dlaždice:", f"{blob.tell() / 1e6:.1f} MB gzip", {k: f"{v / 1e6:.1f} MB" for k, v in stat.items()})

    # --- společná data města
    uzly, hrany = graf(silnice, jmeno_id)
    w = Zapis()
    qu = np.round(uzly * 10).astype(np.int64)
    w.cara(qu)
    w.var(len(hrany))
    pa = 0
    for a, b, cls, flags, nm, pts in hrany:
        w.svar(a - pa)
        w.svar(b - a)
        pa = a
        w.u8(cls)
        w.u8(flags)
        w.var(nm)
        mid = np.round(pts[1:-1] * 10).astype(np.int64)
        w.var(len(mid))
        prev = qu[a]
        for p in mid:
            w.svar(p[0] - prev[0])
            w.svar(p[1] - prev[1])
            prev = p
    graf_b = w.bytes()

    # přehledová mapa: voda, les, park, zástavba, koleje
    prehled = []
    for typ, tol, mina in ((P_WATER, 4, 600), (P_FOREST, 8, 6000), (P_PARK, 5, 2500), (P_RES, 10, 9000), (P_IND, 10, 9000)):
        gs = [g for t, g in area if t == typ and g.area > mina / 4]
        if not gs:
            continue
        u = unary_union([g.buffer(2) for g in gs]).simplify(tol)
        for part in getattr(u, "geoms", [u]):
            if part.geom_type == "Polygon" and part.area > mina:
                rings = [np.array(part.exterior.coords)[:-1]] + [np.array(i.coords)[:-1] for i in part.interiors if Polygon(i).area > mina]
                prehled.append((typ, rings))
    w = Zapis()
    w.u32(len(prehled))
    for typ, rings in prehled:
        w.u8(typ)
        w.u16(len(rings))
        for r in rings:
            w.u16(len(r))
            w.raw(np.round(r).astype(np.int32).tobytes())
    rails = [pts[:, :2] for (typ, br, tu), pts in kol]
    w.u32(len(rails))
    for i, ((typ, br, tu), pts) in enumerate(kol):
        g = np.array(LineString(pts[:, :2]).simplify(2.5).coords)[:60000]
        w.u8(typ)
        w.u16(len(g))
        w.raw(np.round(g).astype(np.int32).tobytes())
    prehled_b = w.bytes()

    mc = []
    for nazev, g in ctvrti:
        s = g.simplify(4)
        polys = getattr(s, "geoms", [s])
        rings = [[[round(x), round(z)] for x, z in p.exterior.coords[:-1]] for p in polys]
        c = g.representative_point()
        mc.append({"nazev": nazev, "stred": [round(c.x), round(c.y)], "obrys": rings})
    meta = {"E0": E0, "N0": N0, "dlazdice": TILE, "teren": TS, "ctvrti": mc, "jmena": jmena,
            "zdi": PALETA_ZDI, "obchody": OBCHODY,
            "parkoviste": velka_parkoviste(parkoviste)}
    w = Zapis()
    mj = json.dumps(meta, ensure_ascii=False, separators=(",", ":")).encode()
    for part in (mj, graf_b, prehled_b):
        w.u32(len(part))
        w.raw(part)
    z = gzip.compress(w.bytes(), 9, mtime=0)
    open(os.path.join(BUILD, "city.bin"), "wb").write(z)
    json.dump(index, open(os.path.join(BUILD, "tiles.json"), "w"), separators=(",", ":"))
    log(f"city.bin {len(z) / 1e6:.1f} MB; hotovo")


if __name__ == "__main__":
    main()
