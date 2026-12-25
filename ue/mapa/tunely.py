"""Průjezdné tunely: vozovka nebo koleje, stěny, strop, portály, světla a otvory v terénu u vjezdů.

Terén hry je jedna výšková mřížka, takže tunelem by neprojel: trojúhelníky terénu, které zasahují do
tubusu, se vynechají (seznam `diry`) a nahradí záplatou, která drží svah kolem a zakryje strop.

Typ tubusu: "tunel" (stěny, strop, terén nad ním zůstává), "galerie" (krytá silnice, kde model terénu
leží v úrovni vozovky: stěny a střecha stojí nad terénem), "prujezd" (krátký průjezd pod domem nebo
mostem: jen vozovka, bez stěn a stropu).

tunely/tunely.npz   v (float32, E - origin, N - origin, Bpv), t, m, materialy, origin
tunely/tunely.json  diry [[i, j, k]]  trojúhelníky terénu hry k vynechání: buňka i = floor(x / 4),
                                      j = floor(y / 4) v souřadnicích hry, k = 0 když fy > fx, jinak 1
                    svetla [[x, y, z]] v souřadnicích hry
                    tunely            seznam s délkou a s tím, co je odhad

  python -I mapa/tunely.py     # po zpracovat.py (potřebuje dmt_upraveny)
Výšky uvnitř jsou z profilu silnice či koleje, rozměry tubusu jsou odhad (otevřená data je nemají).
"""
import json
import sys
from pathlib import Path

import mapbox_earcut as earcut
import numpy as np
import shapely
from shapely.geometry import LineString, MultiLineString, Point, Polygon

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vozovka  # noqa: E402
from povrchy import highway, road_width  # noqa: E402
from spolecne import BLOCK, RAW, SRC, Raster, block_name, lines_of, log, polygons_of, read_tiff  # noqa: E402

E0, N0 = -598000.0, -1160000.0
VYSKA = {"silnice": 5.0, "tram": 5.2, "zeleznice": 6.0}
MATERIALY = ("vozovka", "koleje", "kolejnice", "stena", "strop", "portal", "teren")
MIN_DELKA = 8.0
MELKY = 2.5      # medián krytí, pod kterým model terénu leží v úrovni podlahy (průjezd nebo galerie)
VELKE = ("motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link", "secondary")


def dot(a, b):
    return float(a[0] * b[0] + a[1] * b[1])


class Mesh:
    def __init__(self):
        self.tris, self.mats = [], []

    def add(self, tris, material):
        t = np.asarray(tris, float).reshape(-1, 3, 3)
        if len(t):
            self.tris.append(t)
            self.mats.append(np.full(len(t), MATERIALY.index(material), np.uint8))

    def quad(self, a, b, c, d, material, both=False):
        """Čtyřúhelník a-b-c-d proti směru hodin z pohledu strany, která je vidět."""
        self.add([[a, b, c], [a, c, d]], material)
        if both:
            self.add([[a, c, b], [a, d, c]], material)

    def save(self, path):
        t = np.concatenate(self.tris)
        v, faces = np.unique(np.round(t.reshape(-1, 3), 3), axis=0, return_inverse=True)
        origin = np.floor(v[:, :2].min(0))
        np.savez_compressed(path, v=(v - (*origin, 0)).astype(np.float32), t=faces.reshape(-1, 3).astype(np.int32),
                            m=np.concatenate(self.mats), origin=origin, materialy=np.array(MATERIALY))
        return len(t)


class Terrain:
    """Upravená mřížka 4 m, jak ji dostane hra, a DMT 1 m pro skutečný tvar svahu."""

    def __init__(self):
        self.grid, self.dmt = {}, {}

    def block(self, x, y):
        return int(x // BLOCK), int(y // BLOCK)

    def node(self, x, y):
        b = self.block(x, y)
        if b not in self.grid:
            path = RAW / "dmt_upraveny" / f"{block_name(b)}.tif"
            self.grid[b] = read_tiff(path) if path.exists() else None
        a = self.grid[b]
        if a is None:
            return np.nan
        v = float(a[int(round(((b[1] + 1) * BLOCK - y) / 4)), int(round((x - b[0] * BLOCK) / 4))])
        return v if v > 100 else np.nan

    def ground(self, xy):
        xy = np.asarray(xy, float).reshape(-1, 2)
        out = np.full(len(xy), np.nan)
        for i, (x, y) in enumerate(xy):
            b = self.block(x, y)
            if b not in self.dmt:
                self.dmt[b] = Raster.load(SRC / "dmt1m" / f"{block_name(b)}.tif", b)
            if self.dmt[b] is not None:
                out[i] = self.dmt[b].at(x, y)
        return out

    def raster(self, x, y):
        self.ground([(x, y)])
        return self.dmt[self.block(x, y)]


class Tube:
    """Jeden souvislý tubus: půdorys a výška podlahy z os, u portálů dorovnaná na povrch venku."""

    def __init__(self, kind, area, axes, half, portals):
        self.kind, self.area, self.half, self.portals = kind, area, half, portals
        self.height, self.mode = VYSKA[kind], "tunel"
        segs, hs = [], []
        for xy, z in axes:
            for i in range(len(xy) - 1):
                segs.append((xy[i], xy[i + 1]))
                hs.append((z[i], z[i + 1]))
        self.segs, self.hs = np.array(segs), np.array(hs)
        self.tree = shapely.STRtree(shapely.linestrings(self.segs))

    def _nearest(self, pts):
        i = self.tree.nearest(shapely.points(pts))
        a, b = self.segs[i, 0], self.segs[i, 1]
        d = b - a
        t = np.clip(((pts - a) * d).sum(1) / np.maximum((d ** 2).sum(1), 1e-9), 0, 1)
        return i, t, d / np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]

    def floor(self, pts):
        pts = np.asarray(pts, float).reshape(-1, 2)
        i, t, _d = self._nearest(pts)
        z = self.hs[i, 0] + t * (self.hs[i, 1] - self.hs[i, 0])
        for p in self.portals:
            w = np.clip(1 - np.hypot(*(pts - p["xy"]).T) / 8.0, 0, 1)
            z = z + w * p["step"]
        return z

    def direction(self, pts):
        return self._nearest(np.asarray(pts, float).reshape(-1, 2))[2]


def tunnel_ways(heights):
    net = heights.net
    degree = [len(a) for a in net.adj]
    out = {}
    for w in net.ways:
        if not w.tunnel or w.kind == "chodnik" or len(w.verts) < 2 or heights.outside[w.verts].any():
            continue
        if highway(w.tags) == "service" and min(degree[w.verts[0]], degree[w.verts[-1]]) < 2:
            continue                                          # vjezd do podzemních garáží
        out.setdefault(w.kind, []).append(w)
    return out


def portals_of(kind, ways, heights):
    """Konce, kde tunel přechází do cesty venku: {uzel: (bod, směr ven)}."""
    net = heights.net
    inside = {id(w) for w in ways}
    ends = {}
    for w in ways:
        for v, prev in ((w.verts[0], w.verts[1]), (w.verts[-1], w.verts[-2])):
            others = [net.ways[wi] for _u, _l, wi in net.adj[v] if id(net.ways[wi]) not in inside]
            if any(not o.tunnel for o in others):
                d = net.xy[v] - net.xy[prev]
                ends[v] = (net.xy[v].copy(), d / max(np.linalg.norm(d), 1e-9))
    return ends


def tubes(heights, terrain, plocha):
    for kind, ways in tunnel_ways(heights).items():
        net = heights.net
        half = {"tram": 2.4, "zeleznice": 2.8}.get(kind)
        areas = []
        for w in ways:
            line = LineString(net.xy[w.verts])
            h = half or (road_width(w.tags) or 6) / 2 + 0.6
            areas.append((line, h))
        merged = shapely.line_merge(MultiLineString([a[0] for a in areas]))
        parts = [shape.buffer(max(h for line, h in areas if line.distance(shape) < 0.1), cap_style="flat",
                              quad_segs=4) for shape in lines_of(merged)]
        ends = portals_of(kind, ways, heights)
        for area in polygons_of(shapely.union_all(np.array(parts, dtype=object), grid_size=0.05)):
            grown = area.buffer(0.3)
            mine = [w for w in ways if LineString(net.xy[w.verts]).intersection(grown).length > 1]
            length = sum(LineString(net.xy[w.verts]).length for w in mine)
            if not mine or length < MIN_DELKA:
                continue
            axes = [(net.xy[w.verts], heights.z[w.verts]) for w in mine]
            h = max(h for line, h in areas if line.intersects(grown))
            portals = []
            for v, (xy, d) in ends.items():
                if grown.distance(Point(xy)) < 0.5:
                    step = 0.0
                    raster = terrain.raster(*xy)
                    if raster is not None:                    # navázat na povrch před vjezdem
                        step = float(plocha(xy + d * 0.2, raster)[0] - heights.z[v])
                    portals.append({"xy": xy, "dir": d, "step": step if abs(step) < 1.0 else 0.0})
            yield Tube(kind, area, axes, h, portals), mine, length, axes


class Over:
    """Cesty po povrchu, které tunel kříží nebo po něm vedou: určují, jak vysoký strop se vejde."""

    def __init__(self, heights):
        self.ways = [w for w in heights.net.ways if not w.tunnel and w.kind != "chodnik" and len(w.verts) > 1]
        self.lines = [LineString(heights.net.xy[w.verts]) for w in self.ways]
        self.tree = shapely.STRtree(self.lines)
        self.heights = heights

    def clearance(self, tube):
        """Nejmenší výška cesty nad podlahou tunelu dál než 30 m od portálů, None když nad ním nic nevede."""
        core = tube.area.buffer(-0.5)
        best = None
        for i in self.tree.query(core, predicate="intersects"):
            w, line = self.ways[i], self.lines[i]
            inner = shapely.segmentize(line.intersection(core), 3.0)
            pts = shapely.get_coordinates(inner)
            for p in tube.portals:
                pts = pts[np.hypot(*(pts - p["xy"]).T) > 30]
            if not len(pts):
                continue
            s = shapely.line_locate_point(line, shapely.points(pts))
            along = np.r_[0, np.cumsum(np.hypot(*np.diff(self.heights.net.xy[w.verts], axis=0).T))]
            gap = np.interp(s, along, self.heights.z[w.verts]) - tube.floor(pts)
            gap = gap[gap > 2.5]                             # níž je to cesta v téže úrovni, ne nad tunelem
            if len(gap):
                best = gap.min() if best is None else min(best, gap.min())
        return best


def classify(tube, ways, length, axes, terrain, over):
    cover = []
    for xy, z in axes:
        along = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]
        g = np.linspace(0, along[-1], max(3, int(along[-1] / 5) + 1))
        pts = np.column_stack([np.interp(g, along, xy[:, 0]), np.interp(g, along, xy[:, 1])])
        cover.append(terrain.ground(pts) - np.interp(g, along, z))
    cover = np.concatenate(cover)
    if np.nanmedian(cover) < MELKY:
        big = tube.kind == "silnice" and any(highway(w.tags) in VELKE for w in ways)
        tube.mode = "galerie" if big and length >= 100 else "prujezd"
        return float(np.nanmax(cover))
    gap = over.clearance(tube)
    if gap is not None:
        tube.height = float(np.clip(gap - 0.3, min(3.6, tube.height), tube.height))
    return float(np.nanmax(cover))


def shell(tube, terrain, mesh, axes):
    """Podlaha, strop, stěny (na otevřené straně sloupy), koleje a světla."""
    h = tube.height
    tri = vozovka.triangles(tube.area, shapely.box(*tube.area.buffer(1).bounds))
    roofed = tube.mode != "prujezd"
    if len(tri):
        flat = tri.reshape(-1, 2)
        z = tube.floor(flat)
        floor = np.column_stack([flat, z]).reshape(-1, 3, 3)
        mesh.add(floor, "vozovka" if tube.kind == "silnice" else "koleje")
        if roofed:
            mesh.add(floor[:, [0, 2, 1]] + (0, 0, h), "strop")
        if tube.mode == "galerie":                           # střecha je vidět i shora
            mesh.add(floor + (0, 0, h + 0.3), "portal")
    open_side = 0
    for ring in (tube.area.exterior, *tube.area.interiors) if roofed else ():
        c = np.asarray(shapely.segmentize(ring, 4.0).coords)[:, :2]
        for k, (a, b) in enumerate(zip(c[:-1], c[1:])):
            t = b - a
            if np.linalg.norm(t) < 0.05:
                continue
            t = t / np.linalg.norm(t)
            mid = (a + b) / 2
            if abs(dot(t, tube.direction(mid)[0])) < 0.6:
                continue                                      # čelo tubusu: vjezd
            out = np.array([t[1], -t[0]])
            if tube.area.contains(Point(mid + out * 0.15)):
                out = -out
            za, zb = tube.floor([a, b])
            if np.array([t[1], -t[0]]) @ out > 0:            # strana vidět zevnitř
                a, b, za, zb = b, a, zb, za
            if tube.mode == "tunel" and terrain.ground(mid + out * 2.5)[0] < (za + zb) / 2 + 1.0:
                open_side += 1                               # sloupy a zídka, aby auto nevyjelo z tubusu
                mesh.quad((*a, za), (*b, zb), (*b, zb + 0.9), (*a, za + 0.9), "portal", both=True)
                if k % 2 == 0:
                    pillar(mesh, mid, t, za, h)
                continue
            mesh.quad((*a, za), (*b, zb), (*b, zb + h), (*a, za + h), "stena")
            if tube.mode == "galerie":
                mesh.quad((*a, za), (*a, za + h + 0.3), (*b, zb + h + 0.3), (*b, zb), "portal")
    lights = []
    for xy, _z in axes:
        line = LineString(xy)
        if tube.kind != "silnice":
            for side in (-0.72, 0.72):
                s = np.linspace(0, line.length, max(2, int(line.length / 3) + 1))
                p = shapely.get_coordinates(shapely.line_interpolate_point(line, s))
                d = tube.direction(p)
                n = np.column_stack([-d[:, 1], d[:, 0]])
                left, right = p + n * (side + 0.05), p + n * (side - 0.05)
                zl, zr = tube.floor(left) + 0.03, tube.floor(right) + 0.03
                for i in range(len(p) - 1):
                    mesh.quad((*right[i], zr[i]), (*right[i + 1], zr[i + 1]), (*left[i + 1], zl[i + 1]),
                              (*left[i], zl[i]), "kolejnice")
        for s in np.arange(6.0, line.length, 14.0) if roofed else ():
            p = line.interpolate(s)
            lights.append((p.x, p.y, float(tube.floor([(p.x, p.y)])[0]) + h - 0.25))
    return lights, open_side


def pillar(mesh, xy, t, z, h, size=0.3):
    n = np.array([-t[1], t[0]])
    c = [xy + (t * sx + n * sy) * size for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for a, b in zip(c, c[1:] + c[:1]):
        mesh.quad((*a, z), (*b, z), (*b, z + h), (*a, z + h), "portal")


def headwalls(tube, terrain, mesh):
    """Čelo portálu nad vjezdem a křídla po stranách."""
    for p in tube.portals:
        xy, d = p["xy"], p["dir"]
        side = np.array([-d[1], d[0]])
        z = float(tube.floor(xy)[0])
        behind = terrain.ground([xy - d * 2 + side * s for s in np.linspace(-tube.half, tube.half, 5)])
        top = float(np.clip(np.nanmax(np.r_[behind, z + tube.height + 0.6]), z + tube.height + 0.6,
                            z + tube.height + 5.0))
        front = xy + d * 0.05

        def band(s0, s1, z0):
            a, b = front + side * s0, front + side * s1
            mesh.quad((*a, z0), (*b, z0), (*b, top), (*a, top), "portal", both=True)

        band(-tube.half, tube.half, z + tube.height)
        band(tube.half, tube.half + 1.2, z - 0.2)
        band(-tube.half - 1.2, -tube.half, z - 0.2)


def holes(tube, terrain, plocha, mesh):
    """Vynechá trojúhelníky terénu v tubusu a před vjezdem a nahradí je záplatou."""
    cut = [LineString([p["xy"], p["xy"] + p["dir"] * 14]).buffer(tube.half, cap_style="flat") for p in tube.portals]
    cut = shapely.difference(shapely.union_all(cut), tube.area) if cut else Polygon()
    both = shapely.union(tube.area, cut)
    inner = tube.area                                        # část se záklopem nad tunelem
    if tube.mode != "tunel":                                 # nahoře nic nezbývá, terén se jen ořízne
        cut, inner = both, Polygon()
    shapely.prepare(both)
    x0, y0, x1, y1 = both.bounds
    dropped = []
    for cx in np.arange(np.floor(x0 / 4) * 4, x1, 4):
        for cy in np.arange(np.floor(y0 / 4) * 4, y1, 4):
            if not both.intersects(shapely.box(cx, cy, cx + 4, cy + 4)):
                continue
            sw, se, nw, ne = (cx, cy), (cx + 4, cy), (cx, cy + 4), (cx + 4, cy + 4)
            for k, corners in enumerate(((nw, sw, se), (nw, se, ne))):
                z = [terrain.node(*c) for c in corners]
                if not np.isfinite(z).all():
                    continue
                tri = Polygon(corners)
                part = shapely.intersection(tri, both)
                if part.area < 0.05:
                    continue
                m = np.column_stack([np.array(corners), np.ones(3)])
                coef = np.linalg.solve(m, np.array(z))

                def plane(q, coef=coef):
                    return q[:, 0] * coef[0] + q[:, 1] * coef[1] + coef[2]

                def road(q):
                    raster = terrain.raster(*q[0])
                    if tube.mode != "tunel" or raster is None:
                        return tube.floor(q) - 0.08
                    return plocha(q, raster) - vozovka.TEREN_POD

                probe = np.array(shapely.segmentize(part, 1.5).exterior.coords if part.geom_type == "Polygon"
                                 else max(polygons_of(part), key=lambda g: g.area).exterior.coords)[:, :2]
                probe = np.vstack([probe, np.asarray(part.representative_point().coords)])
                inside = shapely.contains_xy(inner.buffer(0.01), probe[:, 0], probe[:, 1])
                floor = tube.floor(probe)
                zz = plane(probe)
                blocks = ((inside & (zz > floor - 0.5) & (zz < floor + tube.height + 0.04))
                          | (~inside & (zz > floor + (0.1 if tube.mode == "tunel" else -0.05))))
                if not blocks.any():
                    continue
                dropped.append((int(round((cx - E0) / 4)), int(round((N0 - cy - 4) / 4)), k))

                def cap(q, coef=coef):
                    return np.maximum(plane(q, coef), tube.floor(q) + tube.height + 0.05)

                def low(q, coef=coef):
                    return np.minimum(plane(q, coef), road(q))

                for geom, height in ((shapely.difference(tri, both), plane), (shapely.intersection(tri, inner), cap),
                                     (shapely.intersection(tri, cut), low)):
                    for poly in polygons_of(geom):
                        if poly.area < 0.02:
                            continue
                        poly = shapely.segmentize(shapely.geometry.polygon.orient(poly), 2.0)
                        rings = [np.asarray(r.coords)[:-1, :2] for r in (poly.exterior, *poly.interiors)]
                        pts = np.vstack(rings)
                        idx = earcut.triangulate_float64(pts, np.cumsum([len(r) for r in rings]).astype(np.uint32))
                        t3 = np.column_stack([pts, height(pts)])[np.asarray(idx, np.int64)].reshape(-1, 3, 3)
                        nz = np.cross(t3[:, 1] - t3[:, 0], t3[:, 2] - t3[:, 0])[:, 2]
                        t3[nz < 0] = t3[nz < 0][:, [0, 2, 1]]
                        mesh.add(t3, "teren")
                        if height is plane:
                            continue
                        # svislé stěny mezi záplatou a svahem okolo (hrana trojúhelníku se nepočítá)
                        for ring in rings:
                            for a, b in zip(ring, np.roll(ring, -1, axis=0)):
                                mid = Point((a + b) / 2)
                                if tri.exterior.distance(mid) < 0.02:
                                    continue
                                q = np.array([a, b])
                                za, zb = height(q), plane(q)
                                if np.abs(za - zb).max() > 0.03:
                                    mesh.quad((*a, za[0]), (*b, za[1]), (*b, zb[1]), (*a, zb[0]), "portal", both=True)
    return dropped


def build(heights, plocha, outdir):
    plocha.workers = 1
    terrain, mesh = Terrain(), Mesh()
    drop, lights, report = set(), [], []
    over = Over(heights)
    for tube, ways, length, axes in tubes(heights, terrain, plocha):
        cover = classify(tube, ways, length, axes, terrain, over)
        found, open_side = shell(tube, terrain, mesh, axes)
        if tube.mode != "prujezd":
            headwalls(tube, terrain, mesh)
        drop.update(holes(tube, terrain, plocha, mesh))
        lights += found
        name = next((w.tags.get("tunnel:name") or w.tags.get("name") for w in ways if w.tags.get("name")), None)
        flat = np.vstack([xy for xy, _z in axes])
        report.append({"nazev": name, "druh": tube.kind, "typ": tube.mode, "delka_m": round(float(length)),
                       "vyska_m": round(tube.height, 1) if tube.mode != "prujezd" else None,
                       "portaly": len(tube.portals), "osm_id": [w.id for w in ways], "kryti_max_m": round(cover, 1),
                       "otevrena_strana": bool(open_side > 3),
                       "stred": [round(float(v)) for v in flat.mean(0)],
                       "odhad": "šířka, výška a vzhled tubusu"})
    outdir.mkdir(parents=True, exist_ok=True)
    count = mesh.save(outdir / "tunely.npz") if mesh.tris else 0
    (outdir / "tunely.json").write_text(json.dumps({
        "diry": sorted(drop), "svetla": [[round(x - E0, 2), round(N0 - y, 2), round(z, 2)] for x, y, z in lights],
        "tunely": sorted(report, key=lambda r: -r["delka_m"])}, ensure_ascii=False), encoding="utf-8")
    log(f"  tunelů {len(report)}, trojúhelníků {count}, vynecháno v terénu {len(drop)}, světel {len(lights)}")
    return report


def main():
    import mosty
    import zpracovat
    from spolecne import districts, selected_blocks
    blocks = selected_blocks(None, districts())
    data = zpracovat.load(blocks)
    heights = mosty.Result(data)
    plocha = vozovka.Plocha(heights)
    plocha.settle(heights)
    build(heights, plocha, RAW / "tunely")


if __name__ == "__main__":
    main()
