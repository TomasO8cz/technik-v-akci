"""Kontrolní 3D pohled na zpracované místo: terén, silnice, koleje, mosty, opěry a domy.

Jednoduché vlastní vykreslení (bez herního enginu), aby šlo mosty a podjezdy zkontrolovat
hned po zpracování. --puvodni ukáže pro srovnání, jak to vypadá, když se koleje jen
položí na terén.
  .venv/Scripts/python.exe -I mapa/pohled.py --z -595975 -1161215 208 --na -595915 -1161160 207 --out pohled.png
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import shapely
from PIL import Image
from shapely.geometry import LineString, shape

sys.path.insert(0, str(Path(__file__).resolve().parent))
import do_hry  # noqa: E402
import mosty  # noqa: E402
import nacteni  # noqa: E402
from povrchy import VOZOVKY, highway, road_width  # noqa: E402
from spolecne import BLOCK, RAW, SRC, Raster, block_name, densify, polygons_of, read_tiff  # noqa: E402

SKY = np.array([170, 196, 224])
BARVY = do_hry.BARVY
SUN = np.array([0.4, -0.5, 0.77])


class Scene:
    def __init__(self):
        self.tris, self.colors = [], []

    def add(self, tris, color):
        t = np.asarray(tris, np.float64).reshape(-1, 3, 3)
        self.tris.append(t)
        self.colors.append(np.tile(color, (len(t), 1)))

    def strip(self, xy, z, width, color, offset=0.0):
        """Pás podél linie ve výškách z (silnice, kolejnice)."""
        d = np.gradient(xy, axis=0)
        d /= np.maximum(np.linalg.norm(d, axis=1), 1e-6)[:, None]
        n = np.column_stack([-d[:, 1], d[:, 0]])
        c = xy + n * offset
        left, right = np.column_stack([c + n * width / 2, z]), np.column_stack([c - n * width / 2, z])
        self.add(np.concatenate([np.stack([left[:-1], right[:-1], right[1:]], 1),
                                 np.stack([left[:-1], right[1:], left[1:]], 1)]), color)


def render(scene, eye, target, size=(1600, 900), fov=72.0):
    """Perspektivní obraz s hloubkovou pamětí a stínováním podle sklonu plochy."""
    w, h = size
    tris = np.concatenate(scene.tris)
    colors = np.concatenate(scene.colors).astype(np.float64)
    normal = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    normal /= np.maximum(np.linalg.norm(normal, axis=1), 1e-9)[:, None]
    light = 0.55 + 0.45 * np.abs(normal @ (SUN / np.linalg.norm(SUN)))
    colors = np.clip(colors * light[:, None], 0, 255)

    forward = np.asarray(target, float) - eye
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, (0, 0, 1))
    right /= np.linalg.norm(right)
    up = np.cross(right, forward)
    focal = w / 2 / np.tan(np.radians(fov) / 2)
    img = np.tile(SKY, (h, w, 1)).astype(np.float64)
    depth = np.full((h, w), np.inf)
    cam = np.stack([(tris - eye) @ right, (tris - eye) @ up, (tris - eye) @ forward], axis=2)

    near = 0.5
    for tri, color in zip(cam, colors):
        inside = tri[:, 2] > near
        if not inside.any():
            continue
        if not inside.all():                                   # ořez o blízkou rovinu
            poly = []
            for k in range(3):
                a, b = tri[k], tri[(k + 1) % 3]
                if a[2] > near:
                    poly.append(a)
                if (a[2] > near) != (b[2] > near):
                    poly.append(a + (b - a) * (near - a[2]) / (b[2] - a[2]))
            parts = [np.array([poly[0], poly[k], poly[k + 1]]) for k in range(1, len(poly) - 1)]
        else:
            parts = [tri]
        for t in parts:
            x = w / 2 + focal * t[:, 0] / t[:, 2]
            y = h / 2 - focal * t[:, 1] / t[:, 2]
            x0, x1 = max(int(np.floor(x.min())), 0), min(int(np.ceil(x.max())), w - 1)
            y0, y1 = max(int(np.floor(y.min())), 0), min(int(np.ceil(y.max())), h - 1)
            if x0 > x1 or y0 > y1:
                continue
            px, py = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            den = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
            if abs(den) < 1e-9:
                continue
            a = ((y[1] - y[2]) * (px - x[2]) + (x[2] - x[1]) * (py - y[2])) / den
            b = ((y[2] - y[0]) * (px - x[2]) + (x[0] - x[2]) * (py - y[2])) / den
            c = 1 - a - b
            hit = (a >= -1e-6) & (b >= -1e-6) & (c >= -1e-6)
            if not hit.any():
                continue
            zz = 1.0 / (a / t[0, 2] + b / t[1, 2] + c / t[2, 2])
            view = depth[y0:y1 + 1, x0:x1 + 1]
            hit &= zz < view
            view[hit] = zz[hit]
            fog = np.clip((zz[hit] - 150) / 600, 0, 0.7)[:, None]
            img[y0:y1 + 1, x0:x1 + 1][hit] = color * (1 - fog) + SKY * fog
    return Image.fromarray(img.astype(np.uint8))


def blocks_around(x0, y0, x1, y1):
    return [(bx, by) for bx in range(int(x0 // BLOCK), int(x1 // BLOCK) + 1)
            for by in range(int(y0 // BLOCK), int(y1 // BLOCK) + 1)]


def tunnels(scene, area):
    """Tubusy z tunely/; vrací trojúhelníky terénu k vynechání [(i, j, k)] v souřadnicích hry."""
    path = RAW / "tunely" / "tunely.npz"
    if not path.exists():
        return set()
    f = np.load(path)
    tris = (f["v"].astype(np.float64) + (*f["origin"], 0))[f["t"]]
    c = tris.mean(axis=1)
    keep = (c[:, 0] > area[0]) & (c[:, 0] < area[2]) & (c[:, 1] > area[1]) & (c[:, 1] < area[3])
    for i, name in enumerate(f["materialy"]):
        scene.add(tris[keep & (f["m"] == i)], do_hry.BARVY.get(str(name), (90, 90, 90)))
    info = json.loads((RAW / "tunely" / "tunely.json").read_text(encoding="utf-8"))
    return {tuple(d) for d in info["diry"]}


def terrain(scene, area, folder, holes=()):
    x0, y0, x1, y1 = area
    for block in blocks_around(*area):
        path = folder / f"{block_name(block)}.tif"
        if not path.exists():
            continue
        a = read_tiff(path)
        bx0, by1 = block[0] * BLOCK, (block[1] + 1) * BLOCK
        cols = np.arange(max(int((x0 - bx0) // 4), 0), min(int((x1 - bx0) // 4) + 1, 500))
        rows = np.arange(max(int((by1 - y1) // 4), 0), min(int((by1 - y0) // 4) + 1, 500))
        if not len(cols) or not len(rows):
            continue
        r, c = np.meshgrid(rows, cols, indexing="ij")

        def node(dr, dc):
            return np.stack([bx0 + (c + dc) * 4.0, by1 - (r + dr) * 4.0, a[r + dr, c + dc]], -1).reshape(-1, 3)

        p00, p01, p10, p11 = node(0, 0), node(0, 1), node(1, 0), node(1, 1)
        i = np.rint((bx0 + c.ravel() * 4.0 - do_hry.E0) / 4).astype(int)
        j = np.rint((do_hry.N0 - by1 + r.ravel() * 4.0) / 4).astype(int)
        for k, tri in enumerate((np.stack([p00, p10, p11], 1), np.stack([p00, p11, p01], 1))):
            solid = np.array([(a_, b_, k) not in holes for a_, b_ in zip(i, j)], bool) if holes else slice(None)
            scene.add(tri[solid], (122, 128, 100))


def surface(scene, area):
    """Souvislá plocha z vozovka/; vrací True, když pro okolí existuje."""
    x0, y0, x1, y1 = area
    found = False
    for block in blocks_around(*area):
        path = RAW / "vozovka" / f"{block_name(block)}.npz"
        if not path.exists():
            continue
        f = np.load(path)
        tris = (f["v"].astype(np.float64) + (*f["origin"], 0))[f["t"]]
        c = tris.mean(axis=1)
        keep = (c[:, 0] > x0) & (c[:, 0] < x1) & (c[:, 1] > y0) & (c[:, 1] < y1)
        for i, name in enumerate(f["materialy"]):
            scene.add(tris[keep & (f["m"] == i)], BARVY.get(str(name), (90, 90, 90)))
        found = True
    return found


def buildings(scene, area, ground):
    layer = nacteni.brno("pruzkum_budov")
    box = shapely.box(*area)
    for g, p in layer.items(box):
        height = 3.2 * float(p.get("npodl") or 2) + 1.0
        for poly in polygons_of(g):
            ring = np.asarray(poly.exterior.coords)[:, :2]
            base = np.nanmin(ground(ring[:, 0], ring[:, 1]))
            top = base + height
            walls = []
            for a, b in zip(ring[:-1], ring[1:]):
                walls += [[(*a, base), (*b, base), (*b, top)], [(*a, base), (*b, top), (*a, top)]]
            scene.add(walls, (214, 196, 160))
            tri, _rings = mosty.triangles(poly, lambda xy, top=top: np.full(len(xy), top))
            scene.add(tri, (150, 92, 72))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--z", nargs=3, type=float, required=True, help="odkud (E N výška)")
    ap.add_argument("--na", nargs=3, type=float, required=True, help="kam (E N výška)")
    ap.add_argument("--dosah", type=float, default=160.0)
    ap.add_argument("--puvodni", action="store_true", help="koleje a silnice jen na terénu, bez mostů")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    cx, cy = args.na[0], args.na[1]
    r = args.dosah
    area = (cx - r, cy - r, cx + r, cy + r)
    box = shapely.box(*area)

    rasters = {b: Raster.load(SRC / "dmt1m" / f"{block_name(b)}.tif", b) for b in blocks_around(*area)}

    def ground(x, y):
        x, y = np.asarray(x, float), np.asarray(y, float)
        out = np.full(x.shape, np.nan)
        for b, raster in rasters.items():
            m = (np.floor(x / BLOCK) == b[0]) & (np.floor(y / BLOCK) == b[1])
            if raster is not None and m.any():
                out[m] = raster.at(x[m], y[m])
        return out

    scene = Scene()
    if not args.puvodni:
        terrain(scene, area, RAW / "dmt_upraveny", tunnels(scene, area))
    else:                                                     # terén 4 m přímo z DMT, jako ve hře teď
        xs, ys = np.arange(area[0], area[2], 4.0), np.arange(area[1], area[3], 4.0)
        gx, gy = np.meshgrid(xs, ys)
        pts = np.stack([gx, gy, ground(gx, gy)], -1)
        p00, p01 = pts[:-1, :-1].reshape(-1, 3), pts[:-1, 1:].reshape(-1, 3)
        p10, p11 = pts[1:, :-1].reshape(-1, 3), pts[1:, 1:].reshape(-1, 3)
        scene.add(np.concatenate([np.stack([p00, p10, p11], 1), np.stack([p00, p11, p01], 1)]), (122, 128, 100))

    profiles = {}
    if not args.puvodni:
        for block in blocks_around(*area):
            path = RAW / "vysky" / f"{block_name(block)}.geojson"
            if path.exists():
                for f in json.loads(path.read_text(encoding="utf-8"))["features"]:
                    c = np.array(f["geometry"]["coordinates"])
                    profiles.setdefault((f["properties"]["osm_id"], f["properties"]["druh"]), c)

    def height_of(osm_id, kind, xy):
        c = profiles.get((osm_id, kind))
        if c is None:
            return ground(xy[:, 0], xy[:, 1])
        line = LineString(c[:, :2])
        s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(c[:, :2], axis=0).T))])
        return np.interp(shapely.line_locate_point(line, shapely.points(xy)), s, c[:, 2])

    paved = not args.puvodni and surface(scene, area)           # silnice na zemi pak kreslí souvislá plocha
    roads = nacteni.osm("brno.osm.pbf", "lines", area, lambda t: "highway" in t or "railway" in t)
    for g, t in roads.items(box):
        rail = t.get("railway") in ("rail", "tram", "light_rail")
        hw = highway(t)
        if not rail and not hw or t.get("tunnel") == "yes" or (paved and hw and t.get("bridge") in (None, "no")):
            continue
        clipped = g.intersection(box)
        for part in getattr(clipped, "geoms", [clipped]):
            if part.geom_type != "LineString" or part.length < 1:
                continue
            xy = densify(part.coords, 2.0)
            osm_id = int(t.get("osm_id") or 0)
            if rail:
                z = height_of(osm_id, "tram" if t["railway"] == "tram" else "zeleznice", xy)
                if t["railway"] != "tram":
                    scene.strip(xy, z + 0.12, 2.6, (110, 100, 92))
                for side in (-0.72, 0.72):
                    scene.strip(xy, z + (0.02 if paved else 0.2), 0.18, (225, 228, 232), side)
            else:
                car = hw in VOZOVKY
                z = height_of(osm_id, "silnice" if car else "chodnik", xy)
                scene.strip(xy, z + (0.09 if car else 0.11), (road_width(t) or 6) if car else 2.2,
                            (86, 88, 92) if car else (176, 170, 158))

    if not args.puvodni:
        for block in blocks_around(*area):
            path = RAW / "mosty" / f"{block_name(block)}.geojson"
            if not path.exists():
                continue
            for f in json.loads(path.read_text(encoding="utf-8"))["features"]:
                typ = f["properties"]["typ"]
                if typ == "zabradli":
                    c = np.array(f["geometry"]["coordinates"])
                    if shape(f["geometry"]).intersects(box):
                        top = c + (0, 0, f["properties"]["vyska"])
                        scene.add([[c[i], c[i + 1], top[i + 1]] for i in range(len(c) - 1)]
                                  + [[c[i], top[i + 1], top[i]] for i in range(len(c) - 1)], (70, 74, 80))
                    continue
                tris = np.array([p[0][:3] for p in f["geometry"]["coordinates"]])
                c = tris.mean(axis=1)
                keep = (np.abs(c[:, 0] - cx) < r) & (np.abs(c[:, 1] - cy) < r)
                if keep.any():
                    scene.add(tris[keep], (168, 166, 160) if typ == "mostovka" else (184, 160, 132))
    buildings(scene, area, ground)
    render(scene, np.array(args.z), np.array(args.na)).save(args.out)


if __name__ == "__main__":
    main()
