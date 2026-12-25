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
    """Jeden souvislý tubus: půdorys a výška podlahy z os, u portálů dorovnaná na povrch venku.

    Dorovnává se po celé šířce (povrch před vjezdem mívá příčný sklon) a vytrácí se 8 m dovnitř.
    """

    def __init__(self, kind, area, axes, half, portals):
        self.kind, self.area, self.half, self.portals = kind, area, half, portals
        self.height, self.mode, self.wall = VYSKA[kind], "tunel", None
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

    def _level(self, pts, level=None):
        """Výška z os: mezi větvemi ve stejném patře plynulý přechod, jiné patro (přes 2 m) se nemíchá."""
        if level is None:
            i, t, _d = self._nearest(pts)
            near = self.hs[i, 0] + t * (self.hs[i, 1] - self.hs[i, 0])
        else:
            near = np.broadcast_to(level, len(pts))
        q, s = self.tree.query(shapely.points(pts), predicate="dwithin", distance=8.0)
        a, d = self.segs[s, 0], self.segs[s, 1] - self.segs[s, 0]
        u = np.clip(((pts[q] - a) * d).sum(1) / np.maximum((d ** 2).sum(1), 1e-9), 0, 1)
        dist = np.hypot(*(pts[q] - a - d * u[:, None]).T)
        z = self.hs[s, 0] + u * (self.hs[s, 1] - self.hs[s, 0])
        w = np.where(np.abs(z - near[q]) < 2.0, (1 - dist / 8.0).clip(0) ** 2 / (dist ** 2 + 0.05), 0.0)
        if self.wall is not None:                            # za dělicí stěnou je jiná vozovka
            sight = shapely.linestrings(np.stack([pts[q], a + d * u[:, None]], axis=1))
            w = np.where(shapely.intersects(sight, self.wall), 0.0, w)
        weight = np.bincount(q, w, len(pts))
        return np.where(weight > 0, np.bincount(q, w * z, len(pts)) / np.where(weight > 0, weight, 1), near)

    def floor(self, pts, level=None):
        pts = np.asarray(pts, float).reshape(-1, 2)
        z = self._level(pts, level)
        total, weight = np.zeros(len(pts)), np.zeros(len(pts))
        for p in self.portals:
            rel = pts - p["xy"]
            along, across = rel @ p["dir"], rel @ np.array([-p["dir"][1], p["dir"][0]])
            w = np.clip(1 - np.abs(along) / 8.0, 0, 1) * np.clip((self.half + 1.5 - np.abs(across)) / 1.5, 0, 1)
            total += w * np.interp(across, *p["profile"])
            weight += w
        return z + total / np.maximum(weight, 1.0)

    def direction(self, pts):
        return self._nearest(np.asarray(pts, float).reshape(-1, 2))[2]


def tunnel_ways(heights):
    net = heights.net
    degree = [sum(1 for _u, _l, wi in a if net.ways[wi].kind != "chodnik") for a in net.adj]   # bez chodníků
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


def dividers(ways, net, z):
    """Dělicí stěny: tam, kde vedle sebe vedou dvě větve v různé výšce (5–11 m od sebe), se půdorys rozřízne."""
    lines = [LineString(net.xy[w.verts]) for w in ways]
    alongs = [np.r_[0, np.cumsum(np.hypot(*np.diff(net.xy[w.verts], axis=0).T))] for w in ways]
    cuts = []
    for i, a in enumerate(lines):
        s = np.arange(0.0, a.length + 1.5, 1.5).clip(max=a.length)
        pa = shapely.get_coordinates(shapely.line_interpolate_point(a, s))
        za = np.interp(s, alongs[i], z[ways[i].verts])
        for j in range(i + 1, len(lines)):
            b = lines[j]
            if a.distance(b) > 11.0:
                continue
            sb = shapely.line_locate_point(b, shapely.points(pa))
            pb = shapely.get_coordinates(shapely.line_interpolate_point(b, sb))
            dist = np.hypot(*(pa - pb).T)
            split = ((np.abs(za - np.interp(sb, alongs[j], z[ways[j].verts])) > 0.6) & (dist > 5.0) & (dist < 11.0)
                     & (sb > 0.5) & (sb < b.length - 0.5))
            mid, run = (pa + pb) / 2, []
            for k in range(len(s) + 1):
                if k < len(s) and split[k]:
                    run.append(mid[k])
                    continue
                if len(run) > 1:
                    cuts.append(LineString(run).buffer(0.25))
                run = []
    if not cuts:
        return None
    lanes = shapely.union_all([line.buffer(max((road_width(w.tags) or 6) / 2 - 0.3, 2.0))   # jízdní pruhy zůstanou
                               for w, line in zip(ways, lines)])
    wall = shapely.union_all(cuts).difference(lanes)
    return None if wall.is_empty else wall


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
        union = shapely.union_all(np.array(parts, dtype=object), grid_size=0.05)
        wall = dividers(ways, net, heights.z)
        if wall is not None:
            union = union.difference(wall, grid_size=0.05)
        for area in polygons_of(union):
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
                    across, diff = np.zeros(1), np.zeros(1)
                    raster = terrain.raster(*xy)
                    if raster is not None:                    # navázat na povrch před vjezdem
                        if kind == "silnice":
                            across = np.linspace(-(h - 0.6), h - 0.6, max(3, int(2 * h) + 1))
                        side = np.array([-d[1], d[0]])
                        diff = plocha(xy + d * 0.2 + side * across[:, None], raster) - heights.z[v]
                        middle = float(np.interp(0.0, across, diff))
                        diff = (np.clip(diff, middle - 0.8, middle + 0.8) if abs(middle) < 1.0
                                else np.zeros_like(diff))
                    portals.append({"xy": xy, "dir": d, "profile": (across, diff)})
            tube = Tube(kind, area, axes, h, portals)
            if wall is not None and wall.distance(area) < 0.1:
                tube.wall = wall.buffer(-0.05)
                shapely.prepare(tube.wall)
            yield tube, mine, length, axes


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


def portal_zones(heights, plocha, reach=9.0):
    """Půdorysy hned za portály: tam leží jen podlaha tunelu, souvislá plocha se z nich vyřízne.

    Konec silnice před vjezdem by jinak zakulaceným koncem pásu zasahoval dovnitř jako druhá
    vrstva v trochu jiné výšce. Zóna nikdy nepřesahuje podlahu tubusu, s plochou venku se o 15 cm
    překrývá a vynechá se, když v ní vede cesta v jiné výšce.
    """
    terrain, over, zones = Terrain(), Over(heights), []
    for tube, _ways, _length, _axes in tubes(heights, terrain, plocha):
        for p in tube.portals:
            zone = LineString([p["xy"] - p["dir"] * 0.15, p["xy"] - p["dir"] * reach]).buffer(tube.half + 1.5,
                                                                                               cap_style="flat")
            zone = zone.intersection(tube.area)
            floor = float(tube.floor([p["xy"]])[0])
            other = False
            for i in over.tree.query(zone, predicate="intersects"):
                w, line = over.ways[i], over.lines[i]
                pts = shapely.get_coordinates(shapely.segmentize(line.intersection(zone), 2.0))
                if len(pts):
                    along = np.r_[0, np.cumsum(np.hypot(*np.diff(heights.net.xy[w.verts], axis=0).T))]
                    z = np.interp(shapely.line_locate_point(line, shapely.points(pts)), along, heights.z[w.verts])
                    other = other or bool((np.abs(z - floor) > 1.5).any())
            if not other and zone.area > 0.5:
                zones.append(zone)
    return zones


def approaches(all_tubes):
    """Kde nesmí stát cizí stěna: předpolí všech vjezdů a vnitřek všech tubusů.

    [(půdorys, výška podlahy v bodě, bod portálu nebo None)]
    """
    out = []
    for tube in all_tubes:
        for p in tube.portals:
            line = LineString([p["xy"] - p["dir"] * 0.3, p["xy"] + p["dir"] * 14])
            floor = float(tube.floor([p["xy"]])[0])
            out.append((line.buffer(max(tube.half - 0.3, 0.8), cap_style="flat"), lambda _q, floor=floor: floor,
                        p["xy"]))
        core = tube.area.buffer(-0.7)
        if not core.is_empty:
            out.append((core, lambda q, tube=tube: float(tube.floor([q])[0]), None))
    return out


def clear_of(a, b, z, blocked, own=None):
    """Kusy úsečky a–b mimo zakázaná místa ve stejné výškové úrovni: [(od, do)] v poměru délky."""
    line = LineString([a, b])
    mid = (np.asarray(a) + np.asarray(b)) / 2
    hit = [area for area, floor, xy in blocked
           if (own is None or xy is None or np.hypot(*(xy - own)) > 0.1) and area.intersects(line)
           and abs(floor(mid) - z) < 3.0]
    if not hit:
        return [(0.0, 1.0)]
    rest = line.difference(shapely.union_all(hit))
    out = []
    for piece in getattr(rest, "geoms", [rest]):
        if piece.length > 0.05:
            s, t = sorted(line.project(Point(c)) / line.length for c in (piece.coords[0], piece.coords[-1]))
            out.append((s, t))
    return out


def shell(tube, terrain, mesh, axes, blocked=()):
    """Podlaha, strop, stěny (na otevřené straně sloupy), koleje a světla."""
    h = tube.height
    tri = vozovka.triangles(tube.area, shapely.box(*tube.area.buffer(1).bounds))
    roofed = tube.mode != "prujezd"
    if len(tri):
        flat = tri.reshape(-1, 2)
        z = tube.floor(flat)
        torn = np.ptp(z.reshape(-1, 3), axis=1) > 1.0       # dvě patra nad sebou: trojúhelník patří jen jednomu,
        if torn.any():                                      # jinak by mezi nimi stála šikmá stěna
            middle = tube.floor(tri[torn].mean(1))
            z = z.reshape(-1, 3)
            z[torn] = tube.floor(tri[torn].reshape(-1, 2), np.repeat(middle, 3)).reshape(-1, 3)
            z = z.ravel()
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
                pieces = clear_of(a, b, za, blocked)
                for s0, s1 in pieces:
                    q, r, zq, zr = a + (b - a) * s0, a + (b - a) * s1, za + (zb - za) * s0, za + (zb - za) * s1
                    mesh.quad((*q, zq), (*r, zr), (*r, zr + 0.9), (*q, zq + 0.9), "portal", both=True)
                if k % 2 == 0 and pieces == [(0.0, 1.0)]:
                    pillar(mesh, mid, t, za, h)
                continue
            for s0, s1 in clear_of(a, b, za, blocked):
                q, r, zq, zr = a + (b - a) * s0, a + (b - a) * s1, za + (zb - za) * s0, za + (zb - za) * s1
                mesh.quad((*q, zq), (*r, zr), (*r, zr + h), (*q, zq + h), "stena")
                if tube.mode == "galerie":
                    mesh.quad((*q, zq), (*q, zq + h + 0.3), (*r, zr + h + 0.3), (*r, zr), "portal")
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


def headwalls(tube, terrain, mesh, blocked=()):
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
            for u, v in clear_of(a, b, z, blocked if z0 < z + tube.height else (), own=xy):
                q, r = a + (b - a) * u, a + (b - a) * v
                mesh.quad((*q, z0), (*r, z0), (*r, top), (*q, top), "portal", both=True)

        band(-tube.half, tube.half, z + tube.height)
        band(tube.half, tube.half + 1.2, z - 1.0)
        band(-tube.half - 1.2, -tube.half, z - 1.0)


class Tracks:
    """Výška kolejí všech drah jednoho druhu (i mimo tunel)."""

    def __init__(self, heights, kind):
        segs, hs = [], []
        for w in heights.net.ways:
            if w.kind == kind and len(w.verts) > 1:
                xy, z = heights.net.xy[w.verts], heights.z[w.verts]
                segs += list(zip(xy[:-1], xy[1:]))
                hs += list(zip(z[:-1], z[1:]))
        self.segs, self.hs = np.array(segs), np.array(hs)
        self.tree = shapely.STRtree(shapely.linestrings(self.segs))

    def z(self, pts):
        i = self.tree.nearest(shapely.points(pts))
        a, b = self.segs[i, 0], self.segs[i, 1]
        d = b - a
        t = np.clip(((pts - a) * d).sum(1) / np.maximum((d ** 2).sum(1), 1e-9), 0, 1)
        return self.hs[i, 0] + t * (self.hs[i, 1] - self.hs[i, 0])


def holes(all_tubes, terrain, plocha, mesh, heights):
    """Vynechá trojúhelníky terénu v tubusech a před vjezdy a nahradí je záplatou.

    Všechny tubusy najednou: záplata jednoho nesmí zakrýt podlahu ani vjezd souseda.
    """
    parts, cells = [], {}
    tracks = {kind: Tracks(heights, kind) for kind in {t.kind for t in all_tubes} - {"silnice"}}
    for tube in all_tubes:
        cut = [LineString([p["xy"], p["xy"] + p["dir"] * 14]).buffer(tube.half, cap_style="flat") for p in tube.portals]
        cut = shapely.difference(shapely.union_all(cut), tube.area) if cut else Polygon()
        both = shapely.union(tube.area, cut)
        inner = tube.area                                    # část se záklopem nad tunelem
        if tube.mode != "tunel":                             # nahoře nic nezbývá, terén se jen ořízne
            cut, inner = both, Polygon()
        shapely.prepare(both)
        x0, y0, x1, y1 = both.bounds
        for cx in np.arange(np.floor(x0 / 4) * 4, x1, 4):
            for cy in np.arange(np.floor(y0 / 4) * 4, y1, 4):
                if both.intersects(shapely.box(cx, cy, cx + 4, cy + 4)):
                    cells.setdefault((float(cx), float(cy)), []).append(len(parts))
        parts.append((tube, inner, cut, both))
    outlines = {}

    def outline(ids):
        if ids not in outlines:                              # bez vlásečnic mezi částmi
            area = shapely.union_all([parts[i][3] for i in ids])
            outlines[ids] = area.buffer(0.2, join_style="mitre").buffer(-0.2, join_style="mitre").boundary
        return outlines[ids]

    dropped = []
    for (cx, cy), found in sorted(cells.items()):
        sw, se, nw, ne = (cx, cy), (cx + 4, cy), (cx, cy + 4), (cx + 4, cy + 4)
        for k, corners in enumerate(((nw, sw, se), (nw, se, ne))):
            z = [terrain.node(*c) for c in corners]
            if not np.isfinite(z).all():
                continue
            tri = Polygon(corners)
            ids = tuple(i for i in found if shapely.intersection(tri, parts[i][3]).area >= 0.05)
            if not ids:
                continue
            m = np.column_stack([np.array(corners), np.ones(3)])
            coef = np.linalg.solve(m, np.array(z))

            def plane(q, coef=coef):
                return q[:, 0] * coef[0] + q[:, 1] * coef[1] + coef[2]

            blocks = False
            for i in ids:
                tube, inner, _cut, both = parts[i]
                probe = np.vstack([np.asarray(c, float)[:, :2]
                                   for g in polygons_of(shapely.intersection(tri, both))    # i ten menší kus
                                   for c in (shapely.segmentize(g, 1.5).exterior.coords,
                                             g.representative_point().coords)])
                inside = shapely.contains_xy(inner.buffer(0.01), probe[:, 0], probe[:, 1])
                floor = tube.floor(probe)
                zz = plane(probe)
                limit = floor + (0.1 if tube.mode == "tunel" else -0.05)
                raster = terrain.raster(*probe[0])
                if tube.kind == "silnice" and tube.mode == "tunel" and raster is not None:
                    limit = np.minimum(limit, plocha(probe, raster) - 0.03)
                blocks = blocks or bool(((inside & (zz > floor - 0.5) & (zz < floor + tube.height + 0.04))
                                         | (~inside & (zz > limit))).any())
            if not blocks:
                continue
            dropped.append((int(round((cx - E0) / 4)), int(round((N0 - cy - 4) / 4)), k))

            pieces = [(shapely.difference(tri, shapely.union_all([parts[i][3] for i in ids])), plane)]
            taken = Polygon()
            for i in ids:                                    # nejdřív záklopy nad tubusy, pak předpolí
                tube, inner = parts[i][0], parts[i][1]

                def cap(q, tube=tube):
                    return np.maximum(plane(q), tube.floor(q) + tube.height + 0.05)

                piece = shapely.difference(shapely.intersection(tri, inner), taken)
                taken = shapely.union(taken, piece)
                pieces.append((piece, cap))
            for i in ids:
                tube, cut = parts[i][0], parts[i][2]

                def low(q, tube=tube):
                    raster = terrain.raster(*q[0])
                    if tube.kind != "silnice":
                        road = tracks[tube.kind].z(q) - 0.08
                    elif tube.mode != "tunel" or raster is None:
                        road = tube.floor(q) - 0.08
                    else:
                        road = plocha(q, raster) - vozovka.TEREN_POD
                    return np.minimum(plane(q), road)

                piece = shapely.difference(shapely.intersection(tri, cut), taken)
                taken = shapely.union(taken, piece)
                pieces.append((piece, low))

            for geom, height in pieces:
                # zahuštění umí z dotýkajícího se polygonu udělat dva, proto se rozpadá až po něm
                for poly in polygons_of(shapely.segmentize(geom, 2.0)):
                    if poly.area < 0.02:
                        continue
                    poly = shapely.geometry.polygon.orient(poly)
                    rings = [np.asarray(r.coords)[:-1, :2] for r in (poly.exterior, *poly.interiors)]
                    pts = np.vstack(rings)
                    idx = earcut.triangulate_float64(pts, np.cumsum([len(r) for r in rings]).astype(np.uint32))
                    t3 = np.column_stack([pts, height(pts)])[np.asarray(idx, np.int64)].reshape(-1, 3, 3)
                    nz = np.cross(t3[:, 1] - t3[:, 0], t3[:, 2] - t3[:, 0])[:, 2]
                    t3[nz < 0] = t3[nz < 0][:, [0, 2, 1]]
                    mesh.add(t3, "teren")
                    if height is plane:
                        continue
                    # svislé stěny mezi záplatou a svahem okolo: jen na vnějším obrysu výřezu, jinak by
                    # stěna mezi záklopem a předpolím zavřela vjezd (hrana trojúhelníku se nepočítá)
                    for ring in rings:
                        for a, b in zip(ring, np.roll(ring, -1, axis=0)):
                            mid = Point((a + b) / 2)
                            if tri.exterior.distance(mid) < 0.02 or outline(ids).distance(mid) > 0.05:
                                continue
                            q = np.array([a, b])
                            za, zb = height(q), plane(q)
                            if np.abs(za - zb).max() > 0.03:
                                mesh.quad((*a, za[0]), (*b, za[1]), (*b, zb[1]), (*a, zb[0]), "portal", both=True)
    return dropped


def build(heights, plocha, outdir):
    plocha.workers = 1
    terrain, mesh = Terrain(), Mesh()
    lights, report = [], []
    over = Over(heights)
    found_tubes = list(tubes(heights, terrain, plocha))
    covers = [classify(tube, ways, length, axes, terrain, over) for tube, ways, length, axes in found_tubes]
    blocked = approaches([tube for tube, *_ in found_tubes])
    for (tube, ways, length, axes), cover in zip(found_tubes, covers):
        found, open_side = shell(tube, terrain, mesh, axes, blocked)
        if tube.mode != "prujezd":
            headwalls(tube, terrain, mesh, blocked)
        lights += found
        name = next((w.tags.get("tunnel:name") or w.tags.get("name") for w in ways if w.tags.get("name")), None)
        flat = np.vstack([xy for xy, _z in axes])
        report.append({"nazev": name, "druh": tube.kind, "typ": tube.mode, "delka_m": round(float(length)),
                       "vyska_m": round(tube.height, 1) if tube.mode != "prujezd" else None,
                       "portaly": len(tube.portals), "osm_id": [w.id for w in ways], "kryti_max_m": round(cover, 1),
                       "otevrena_strana": bool(open_side > 3),
                       "stred": [round(float(v)) for v in flat.mean(0)],
                       "odhad": "šířka, výška a vzhled tubusu"})
    drop = set(holes([tube for tube, *_ in found_tubes], terrain, plocha, mesh, heights))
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
