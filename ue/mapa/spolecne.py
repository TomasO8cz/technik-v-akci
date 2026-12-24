"""Společné věci pro stahování a zpracování podkladů mapy.

Souřadnice všude S-JTSK (EPSG:5514) v metrech, výšky Bpv. Blok = 2 x 2 km,
jméno {E//2000}_{N//2000}, stejně jako v Tools/download_data.py.
"""
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None

UE = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get("TVA_RAW") or UE / "_raw")
SRC = RAW / "mapa_zdroje"          # stažené zdroje (dají se smazat a stáhnout znovu)

BLOCK = 2000
HRES = 1.0          # rozlišení DMT/DMP pro zpracování (m)
HMARGIN = 8         # přesah rastru přes okraj bloku (m)


def log(*a):
    print(*a, flush=True)


_session = None


def session():
    global _session
    if _session is None:
        import requests
        _session = requests.Session()
        _session.headers["User-Agent"] = "technik-v-akci-mapbuilder/1.0 (skolni hra)"
    return _session


def get(url, tries=5, method="get", **kw):
    for i in range(tries):
        try:
            r = session().request(method, url, timeout=300, **kw)
            r.raise_for_status()
            return r
        except Exception as e:  # síť občas spadne, stačí to zkusit znovu
            log(f"  chyba ({str(e)[:160]}), pokus {i + 1}/{tries}")
            time.sleep(4 * (i + 1))
    raise RuntimeError(f"nepodařilo se stáhnout {url}")


def save_bytes(path, data):
    """Zapíše soubor celý, nebo vůbec (přerušené stahování po sobě nenechá půlku)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".part")
    tmp.write_bytes(data)
    tmp.replace(path)


def districts():
    sys.path.insert(0, str(UE / "Tools"))
    import download_data
    download_data.RAW = RAW
    RAW.mkdir(parents=True, exist_ok=True)
    return download_data.districts()


def all_blocks(gj=None, margin=300):
    sys.path.insert(0, str(UE / "Tools"))
    import download_data
    return download_data.city_blocks(gj or districts(), margin)


def selected_blocks(names=None, gj=None):
    """Bloky celého města, nebo jen ty, které zasahují do vyjmenovaných městských částí."""
    from shapely.geometry import box, shape
    from shapely.ops import unary_union
    gj = gj or districts()
    blocks = all_blocks(gj)
    if not names:
        return blocks
    wanted = {n.lower() for n in names}
    geoms = [shape(f["geometry"]) for f in gj["features"]
             if f["properties"]["nazev"].lower() in wanted
             or f["properties"].get("nazev_kratky", "").lower() in wanted]
    if not geoms:
        raise SystemExit("neznámá městská část; známé: "
                         + ", ".join(sorted(f["properties"]["nazev"] for f in gj["features"])))
    area = unary_union(geoms)
    return [b for b in blocks if area.intersection(block_box(b)).area > 2000]


def block_name(b):
    return f"{b[0]}_{b[1]}"


def block_bounds(b, margin=0):
    bx, by = b
    return (bx * BLOCK - margin, by * BLOCK - margin, (bx + 1) * BLOCK + margin, (by + 1) * BLOCK + margin)


def block_box(b, margin=0):
    from shapely.geometry import box
    return box(*block_bounds(b, margin))


def read_tiff(path):
    """Float TIFF z ArcGIS. Dlaždicový TIFF vynechává prázdné dlaždice (offset 0),
    PIL z nich načte nesmysly, proto se nekomprimovaný čte po dlaždicích ručně."""
    im = Image.open(path)
    t = im.tag_v2
    if 322 not in t or t.get(259, 1) != 1:
        return np.array(im, dtype=np.float32)
    w, h, tw, th = t[256], t[257], t[322], t[323]
    b = Path(path).read_bytes()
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


class Raster:
    """Výškový rastr bloku s přesahem; řádek 0 je sever."""

    def __init__(self, a, block, margin=HMARGIN, res=HRES):
        x0, y0, x1, y1 = block_bounds(block, margin)
        self.a, self.x0, self.y1, self.res = a, x0, y1, res

    @classmethod
    def load(cls, path, block):
        if not path.exists():
            return None
        a = read_tiff(path)
        a[(a < 140) | (a > 700)] = np.nan
        return cls(a, block)

    def at(self, x, y):
        """Bilineární výška v bodech (x=E, y=N). Mimo data NaN."""
        h, w = self.a.shape
        fx = (np.asarray(x, np.float64) - self.x0) / self.res - 0.5
        fy = (self.y1 - np.asarray(y, np.float64)) / self.res - 0.5
        fx, fy = np.clip(fx, 0, w - 1.001), np.clip(fy, 0, h - 1.001)
        c, r = fx.astype(np.int64), fy.astype(np.int64)
        dx, dy = fx - c, fy - r
        v00, v01 = self.a[r, c], self.a[r, c + 1]
        v10, v11 = self.a[r + 1, c], self.a[r + 1, c + 1]
        return (v00 * (1 - dx) + v01 * dx) * (1 - dy) + (v10 * (1 - dx) + v11 * dx) * dy


def ring_coords(ring, ndigits=2):
    return [[round(float(x), ndigits), round(float(y), ndigits)] for x, y in np.asarray(ring.coords)[:, :2]]


def geo_polygon(p):
    return {"type": "Polygon", "coordinates": [ring_coords(p.exterior)] + [ring_coords(i) for i in p.interiors]}


def feature(geometry, **props):
    return {"type": "Feature", "properties": {k: v for k, v in props.items() if v is not None}, "geometry": geometry}


def point(x, y, z=None, **props):
    c = [round(float(x), 2), round(float(y), 2)]
    if z is not None and z == z:
        c.append(round(float(z), 2))
    return feature({"type": "Point", "coordinates": c}, **props)


def write_geojson(path, features):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"type": "FeatureCollection",
                                "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:EPSG::5514"}},
                                "features": features}, ensure_ascii=False, separators=(",", ":")),
                    encoding="utf-8")


def polygons_of(g):
    """Všechny neprázdné polygony z libovolné geometrie."""
    if g is None or g.is_empty:
        return []
    if g.geom_type == "Polygon":
        return [g]
    return [p for part in getattr(g, "geoms", []) for p in polygons_of(part)]


def lines_of(g):
    if g is None or g.is_empty:
        return []
    if g.geom_type in ("LineString", "LinearRing"):
        return [g]
    return [p for part in getattr(g, "geoms", []) for p in lines_of(part)]


def densify(xy, step):
    """Zahustí lomenou čáru tak, aby sousední body byly nejvýš `step` metrů od sebe."""
    xy = np.asarray(xy, np.float64)[:, :2]
    if len(xy) < 2:
        return xy
    d = np.hypot(*np.diff(xy, axis=0).T)
    s = np.concatenate([[0], np.cumsum(d)])
    if s[-1] <= 0:
        return xy[:1]
    q = np.union1d(np.linspace(0, s[-1], int(math.ceil(s[-1] / step)) + 1), s)
    return np.column_stack([np.interp(q, s, xy[:, 0]), np.interp(q, s, xy[:, 1])])


def hash_int(*values):
    h = 2166136261
    for v in values:
        for ch in str(v).encode():
            h = ((h ^ ch) * 16777619) & 0xFFFFFFFF
    return h
