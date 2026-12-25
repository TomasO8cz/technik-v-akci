"""Souvislý jízdní a pochozí povrch: jedna plocha bez mezer místo samostatných pásů jednotlivých cest.

Výšku všech bodů dává jedno hladké pole (Plocha) spočítané z vyhlazených profilů cest a kolejí, takže
křižovatky, nájezdy i koleje ve vozovce na sebe navazují. Chodníky jsou o obrubník výš, u přechodů
snížené. Plocha je rozřezaná stejnou mřížkou 4 m jako terén a terén je pod ní o TEREN_POD níž.

vozovka/{blok}.npz
  v          float32 (n, 3)  E - origin[0], N - origin[1], výška Bpv v metrech
  t          int32 (m, 3)    trojúhelníky, proti směru hodin při pohledu shora (v S-JTSK)
  m          uint8 (m,)      index do `materialy`
  origin     float64 (2,)    levý dolní roh bloku v S-JTSK
  materialy  názvy materiálů
"""
import heapq

import mapbox_earcut as earcut
import numpy as np
import shapely
from scipy.spatial import cKDTree
from shapely.geometry import Polygon

import povrchy
from linie import crossing_lines
from spolecne import BLOCK, SRC, Raster, block_bounds, block_box, block_name, polygons_of

# kudy se jezdí, má přednost před chodníkem, ať v jízdní stopě nevznikne obrubník
# voda tu není: co vede přes vodu bez značky mostu (propustek), má zůstat celé
PORADI = ("schody", "koleje", "vozovka", "parkoviste", "sterk", "chodnik", "asfalt_plocha", "dlazba",
          "beton")
MATERIALY = PORADI + ("obrubnik",)
OBRUBNIK = 0.10          # chodník nad vozovkou
SNIZENY = 0.02           # obrubník u přechodu
SUKNE = 0.35             # svislý lem po okraji, ať není vidět pod plochu
TEREN_POD = 0.08         # o kolik je terén hry pod plochou
CELL, TILE = 4.0, 64.0

R, SIGMA = 13.0, 4.5     # dosah a šířka váhy vzorků cest
PESINA = 0.03            # váha chodníků a pěšin proti vozovkám a kolejím
TEREN = 0.002            # váha terénu: rozhoduje jen daleko od všech cest
UROVEN = 2.5             # cesta o víc výš nebo níž (most, schody) výšku neovlivňuje
ROZESTUP = 1.5
STRMA = 0.45             # sklon plošky, od kterého je to stěna mezi úrovněmi


class Plocha:
    """Hladké výškové pole zpevněných ploch: vážené proložení roviny vzorky okolních cest."""

    workers = -1                                             # při zpracování po blocích na více jádrech 1

    def __init__(self, heights):
        net, z = heights.net, heights.z
        above = np.nan_to_num(z - heights.dmt(net.xy))       # výška nad terénem
        def upper(way):                                      # parkování a rampy v patrech budovy
            return str(way.tags.get("layer", "0")) in ("2", "3", "4", "5") or (
                way.tags.get("highway") in ("service", "footway") and above[way.verts].max() > 8.0)

        sets = {"cesty": [[], [], [], [], []], "pesi": [[], [], [], [], []]}   # body, výšky, váhy, na zemi, půlšířka
        for way in net.ways:
            if way.tunnel or way.kind == "zeleznice":
                continue
            if way.tags.get("highway") in ("service", "footway"):
                if upper(way):
                    continue
                if not way.bridge and above[way.verts].max() > 3.0 and not any(
                        net.ways[wi].bridge and not upper(net.ways[wi])
                        for v in (way.verts[0], way.verts[-1]) for _u, _l, wi in net.adj[v]):
                    continue                                 # rampa v domě bez mostu, který by navazoval
            xy, h = net.xy[way.verts], z[way.verts]
            s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(xy, axis=0).T))])
            if s[-1] <= 0:
                continue
            count = max(1, int(np.ceil(s[-1] / ROZESTUP)))
            at = (np.arange(count) + 0.5) * s[-1] / count
            use = np.interp(at, s, (~heights.outside[way.verts]).astype(float)) > 0.99   # jen s výškopisem
            if not use.any():
                continue
            out = sets["pesi" if way.kind == "chodnik" else "cesty"]
            out[0].append(np.column_stack([np.interp(at, s, xy[:, 0]), np.interp(at, s, xy[:, 1])])[use])
            out[1].append(np.interp(at, s, h)[use])
            out[2].append(np.full(int(use.sum()), s[-1] / count / ROZESTUP))
            out[3].append(np.full(int(use.sum()), not way.bridge))
            width = 3.0 if way.kind == "tram" else povrchy.road_width(way.tags) or 2.0
            out[4].append(np.full(int(use.sum()), width / 2))
        self.sets = []
        for name, k, weight in (("cesty", 64, 1.0), ("pesi", 24, PESINA)):
            xy, h, w, ground, half = (np.concatenate(a) for a in sets[name])
            self.sets.append((cKDTree(xy), k, xy, h, w * weight, ground, half))

    def __call__(self, points, terrain):
        """Výšky v bodech [(E, N)]; terrain = rastr DMT s .at(x, y) pro místa daleko od cest."""
        points = np.asarray(points, float).reshape(-1, 2)
        out = np.empty(len(points))
        for start in range(0, len(points), 50000):
            out[start:start + 50000] = self._chunk(points[start:start + 50000], terrain)
        return out

    def _chunk(self, q, terrain):
        n = len(q)
        smooth = [terrain.at(q[:, 0] + dx, q[:, 1] + dy) for dx in (-3, 0, 3) for dy in (-3, 0, 3)]
        smooth = np.array(smooth, dtype=np.float64)
        valid = np.isfinite(smooth)
        base = np.where(valid, smooth, 0).sum(0) / np.maximum(valid.sum(0), 1)
        has_base = valid.any(0)
        near = []
        for tree, k, xy, h, w, ground, half in self.sets:
            d, i = tree.query(q, k=k, distance_upper_bound=R, workers=self.workers)
            ok = np.isfinite(d)
            near.append((d, np.where(ok, i, 0), ok, xy, h, w, ground, half))
        # úroveň, ke které bod patří: hlavně vozovka na zemi, v jejíž šířce leží. Spojitý průměr,
        # aby se váhy sousední ulice o kus níž neměnily skokem.
        d, i, ok, _xy, h, _w, ground, half = near[0]
        dist = np.where(ok, d, R)
        off = np.clip(dist - half[i], 0, None)                   # vzdálenost za okrajem vozovky
        on_ground = ok & ground[i]
        first = np.argmin(np.where(on_ground, dist - half[i], np.inf), axis=1)
        nearest = np.where(on_ground.any(1), h[i[np.arange(n), first]], base)
        pull = np.where(on_ground, np.exp(-(dist / 3.0) ** 2 - (off / 1.5) ** 2), 0)
        total = pull.sum(1)
        ref = np.where(total > 1e-4, (pull * h[i]).sum(1) / np.maximum(total, 1e-4), nearest)
        dx, dy, dz, wt = [], [], [], []
        for d, i, ok, xy, h, w, _ground, _half in near:
            rel = h[i] - ref[:, None]
            level = np.clip((UROVEN - np.abs(rel)) / 0.8, 0, 1)
            dx.append(np.where(ok, xy[i, 0] - q[:, None, 0], 0))
            dy.append(np.where(ok, xy[i, 1] - q[:, None, 1], 0))
            dz.append(rel)
            wt.append(np.where(ok, w[i] * np.exp(-(np.where(ok, d, 0) / SIGMA) ** 2) * level, 0))
        dx, dy, dz, wt = (np.concatenate(a, axis=1) for a in (dx, dy, dz, wt))
        sw = wt.sum(1)
        terr = np.where(has_base, TEREN, 0.0)
        mu = 0.5 * sw + 1e-6                                 # sklon napříč z jedné osy neurčíme: tlumit
        a = np.zeros((n, 3, 3))
        a[:, 0, 0] = sw + terr + 1e-12
        a[:, 0, 1] = a[:, 1, 0] = (wt * dx).sum(1)
        a[:, 0, 2] = a[:, 2, 0] = (wt * dy).sum(1)
        a[:, 1, 1] = (wt * dx * dx).sum(1) + mu
        a[:, 2, 2] = (wt * dy * dy).sum(1) + mu
        a[:, 1, 2] = a[:, 2, 1] = (wt * dx * dy).sum(1)
        b = np.stack([(wt * dz).sum(1) + terr * (base - ref), (wt * dz * dx).sum(1), (wt * dz * dy).sum(1)], axis=1)
        value = np.linalg.solve(a, b[:, :, None])[:, 0, 0]
        mean = b[:, 0] / a[:, 0, 0]
        value = np.clip(value, mean - 1.5, mean + 1.5)
        value = np.where((sw + terr) > 0, ref + value, base)
        return np.where(valid[4], value, np.nan)             # mimo výškopis (za hranicí města) nic

    def settle(self, heights):
        """Sladí s plochou to, co hra staví zvlášť: šalinové koleje v ulici a konce mostovek."""
        def terrain_of(block):
            return Raster.load(SRC / "dmt1m" / f"{block_name(block)}.tif", block)

        self.rails(heights, terrain_of)
        self.bridge_ends(heights, terrain_of)
        for b in heights.bridges:
            b.refresh(heights.z)

    def bridge_ends(self, heights, terrain_of, reach=25.0):
        """Mostovku na konci posadí na plochu a rozdíl rozloží po mostě, ať na nájezdu není schod."""
        net, z = heights.net, heights.z
        on = {i for i, w in enumerate(net.ways) if w.bridge and w.kind == "silnice" and len(w.verts) > 1}
        ends = {}
        for i in on:
            for v in (net.ways[i].verts[0], net.ways[i].verts[-1]):
                ground = [net.ways[wi] for _u, _l, wi in net.adj[v] if wi not in on]
                if heights.outside[v] or not any(not (o.bridge or o.tunnel) and o.kind == "silnice" for o in ground):
                    continue
                x, y = net.xy[v]
                dmt = terrain_of((int(x // BLOCK), int(y // BLOCK)))
                if dmt is None:
                    continue
                step = float(self(net.xy[[v]], dmt)[0] - z[v])
                if abs(step) <= 1.5:                             # větší rozdíl: dole vede něco jiného
                    ends[v] = (step, net.ways[i].net)
        shift = {}
        for v, (step, kind) in ends.items():
            found, todo = {v: 0.0}, [(0.0, v)]
            while todo:                                          # po mostě do vzdálenosti reach
                d, a = heapq.heappop(todo)
                for u, length, wi in net.adj[a]:
                    nd = d + length
                    if wi in on and net.ways[wi].net == kind and nd < reach and nd < found.get(u, np.inf):
                        found[u] = nd
                        heapq.heappush(todo, (nd, u))
            for u, d in found.items():
                shift.setdefault(u, []).append((d, step))
        for u, parts in shift.items():
            taper = np.array([1 - d / reach for d, _s in parts])
            near = taper / np.array([d + 0.1 for d, _s in parts])    # na konci platí jeho vlastní rozdíl
            z[u] += float((near * [s for _d, s in parts]).sum() / near.sum() * taper.max())

    def rails(self, heights, terrain_of):
        """Koleje ve vozovce leží v ploše: výšky šalinových kolejí na zemi se vezmou z pole."""
        net = heights.net
        by_block = {}
        for way in net.ways:
            if way.kind != "tram" or way.bridge or way.tunnel:
                continue
            x, y = net.xy[way.verts][len(way.verts) // 2]
            by_block.setdefault((int(x // BLOCK), int(y // BLOCK)), []).extend(way.verts)
        for block, verts in by_block.items():
            dmt = terrain_of(block)
            if dmt is None:
                continue
            verts = np.unique(verts)
            verts = verts[~heights.outside[verts]]
            if len(verts):
                z = self(net.xy[verts], dmt)
                heights.z[verts] = np.where(np.isfinite(z), z, heights.z[verts])


def merge(*parts):
    g = shapely.union_all(np.array([p for p in parts if not p.is_empty], dtype=object), grid_size=0.01)
    return povrchy.only_polygons(g)


def minus(a, b):
    return povrchy.only_polygons(shapely.difference(a, b, grid_size=0.01))


def cross(a, b):
    return povrchy.only_polygons(shapely.intersection(a, b, grid_size=0.01))


def plochy(block, data, margin=8, cut=()):
    """{materiál: plocha} tvrdých povrchů bloku; plochy se nepřekrývají a sousední sdílejí hranu."""
    raw = povrchy.collect(block, data, margin=30)
    area = block_box(block, margin)
    # nezpevněné silnice se také jezdí; štěrkové plochy z pasportu zeleně do povrchu nepatří
    raw["sterk"] = [line.buffer(povrchy.road_width(t) / 2, quad_segs=3)
                    for line, t in data["osm_roads"].items(block_box(block, 30))
                    if povrchy.highway(t) in povrchy.VOZOVKY and t.get("surface") in povrchy.NEZPEVNENE
                    and line.geom_type == "LineString" and not povrchy.underground(t) and not povrchy.on_bridge(t)]
    for line, t in data["osm_roads"].items(block_box(block, 30)):     # průjezdy a průchody domy
        width = povrchy.road_width(t)
        if t.get("tunnel") == "building_passage" and line.geom_type == "LineString" and width:
            kind = "vozovka" if povrchy.highway(t) in povrchy.VOZOVKY else "chodnik"
            raw[kind] = raw.get(kind, []) + [line.buffer(width / 2, quad_segs=3)]
    g = {}
    for kind in PORADI:
        parts = raw.get(kind)
        g[kind] = Polygon()
        if parts:
            g[kind] = cross(shapely.simplify(merge(*parts), 0.08), area)
    road = merge(g["vozovka"], g["parkoviste"], g["asfalt_plocha"], g["sterk"])
    # zářezy v křižovatkách a škvíry mezi pásy do 3 m patří k vozovce
    fill = minus(minus(road.buffer(1.5, quad_segs=3).buffer(-1.5, quad_segs=3), road), g["chodnik"])
    g["vozovka"] = merge(g["vozovka"], cross(fill, area))
    hard = merge(road, fill, g["chodnik"], g["dlazba"], g["beton"])
    gap = cross(minus(hard.buffer(0.7, quad_segs=2).buffer(-0.7, quad_segs=2), hard), area)
    # škvíra u chodníku se stane chodníkem; drobek na rohu ostrůvku vozovkou, ať z něj není zoubek
    pieces = np.array(polygons_of(gap), dtype=object)
    if len(pieces):
        walk = g["chodnik"].buffer(0.05, quad_segs=1)
        shapely.prepare(walk)
        side = shapely.intersects(walk, pieces) & (shapely.area(pieces) > 1.0)
        g["chodnik"] = merge(g["chodnik"], *pieces[side])
        g["vozovka"] = merge(g["vozovka"], *pieces[~side])
    g["koleje"] = cross(g["koleje"], hard.buffer(1.0, quad_segs=2))        # trať mimo ulice kreslí hra
    out, covered = {}, Polygon()
    mine = [zone for zone in cut if zone.intersects(area)]      # vjezdy do tunelů: tam je jen podlaha tunelu
    if mine:
        covered = merge(*mine)
    for kind in PORADI:
        if g[kind].is_empty:
            continue
        part = minus(g[kind], covered)
        covered = merge(covered, g[kind])
        if not part.is_empty:
            out[kind] = part
    return out


def triangles(geom, area):
    """(počet, 3, 2) trojúhelníky plochy rozřezané mřížkou 4 m, orientované proti směru hodin."""
    geom = cross(geom, area)
    if geom.is_empty:
        return np.empty((0, 3, 2))
    x0, y0, x1, y1 = geom.bounds
    tx, ty = np.meshgrid(np.arange(np.floor(x0 / TILE) * TILE, x1, TILE), np.arange(np.floor(y0 / TILE) * TILE, y1, TILE))
    boxes = shapely.box(tx.ravel(), ty.ravel(), tx.ravel() + TILE, ty.ravel() + TILE)
    shapely.prepare(geom)
    full_cells, odd = [], []
    for piece in shapely.intersection(boxes[shapely.intersects(geom, boxes)], geom):
        for poly in polygons_of(piece):
            px0, py0, px1, py1 = poly.bounds
            cx, cy = np.meshgrid(np.arange(np.floor(px0 / CELL) * CELL, px1, CELL),
                                 np.arange(np.floor(py0 / CELL) * CELL, py1, CELL))
            cx, cy = cx.ravel(), cy.ravel()
            cells = shapely.box(cx, cy, cx + CELL, cy + CELL)
            shapely.prepare(poly)
            full = shapely.contains_properly(poly, cells)
            full_cells.append(np.column_stack([cx[full], cy[full]]))
            partial = ~full & shapely.intersects(poly, cells)
            for clipped in shapely.intersection(cells[partial], poly):
                for p in polygons_of(clipped):
                    if p.area < 2e-3:
                        continue
                    rings = [np.asarray(r.coords)[:-1, :2] for r in (p.exterior, *p.interiors)]
                    pts = np.vstack(rings)
                    idx = earcut.triangulate_float64(pts, np.cumsum([len(r) for r in rings]).astype(np.uint32))
                    odd.append(pts[np.asarray(idx, np.int64)].reshape(-1, 3, 2))
    out = odd
    if full_cells:
        c = np.concatenate(full_cells)
        sw, se = c, c + (CELL, 0)
        nw, ne = c + (0, CELL), c + (CELL, CELL)
        out = out + [np.stack([nw, sw, se], axis=1), np.stack([nw, se, ne], axis=1)]    # úhlopříčka jako terén
    if not out:
        return np.empty((0, 3, 2))
    t = np.concatenate(out)
    u, v = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
    cw = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0] < 0
    t[cw] = t[cw][:, [0, 2, 1]]
    return t


def mesh(block, areas, crossings, plocha, dmt):
    """(vrcholy (n, 3) v S-JTSK a Bpv, trojúhelníky, materiál trojúhelníků) souvislé plochy bloku."""
    area = block_box(block)
    low = merge(*[c.buffer(2.0, quad_segs=2) for c in crossings]) if crossings else None
    tris, mats, lifts = [], [], []
    for kind, geom in areas.items():
        t = triangles(geom, area)
        if not len(t):
            continue
        lift = np.full((len(t), 3), OBRUBNIK if kind == "chodnik" else 0.0)
        if kind == "chodnik" and low is not None:
            shapely.prepare(low)
            lift[shapely.contains_xy(low, t[..., 0].ravel(), t[..., 1].ravel()).reshape(-1, 3)] = SNIZENY
        tris.append(t)
        lifts.append(lift)
        mats.append(np.full(len(t), MATERIALY.index(kind), np.uint8))
    if not tris:
        return None
    tris, lift, mat = np.concatenate(tris), np.concatenate(lifts), np.concatenate(mats)
    keys, inv = np.unique(np.rint(tris.reshape(-1, 2) * 1000).astype(np.int64), axis=0, return_inverse=True)
    xy = keys / 1000.0
    height = plocha(xy, dmt)
    ids = inv.reshape(-1, 3)
    good = (ids[:, 0] != ids[:, 1]) & (ids[:, 1] != ids[:, 2]) & (ids[:, 0] != ids[:, 2]) & \
        np.isfinite(height[ids]).all(1)
    ids, lift, mat = ids[good], lift[good], mat[good]
    # vrchol = bod půdorysu a zdvih (vozovka, obrubník, snížený obrubník)
    code = ids.ravel() * 100 + np.rint(lift.ravel() * 100).astype(np.int64)
    codes, corner = np.unique(code, return_inverse=True)
    point, up = codes // 100, (codes % 100) / 100.0
    v = np.column_stack([xy[point], height[point] + up])
    faces = corner.reshape(-1, 3)
    # po zaokrouhlení na milimetry se drobky mohou obrátit nebo splasknout
    p = v[faces]
    area = (p[:, 1, 0] - p[:, 0, 0]) * (p[:, 2, 1] - p[:, 0, 1]) - (p[:, 1, 1] - p[:, 0, 1]) * (p[:, 2, 0] - p[:, 0, 0])
    faces = np.where((area < 0)[:, None], faces[:, [0, 2, 1]], faces)
    faces, mat = faces[np.abs(area) > 1e-8], mat[np.abs(area) > 1e-8]
    # strmá ploška = dvě úrovně vedle sebe (opěrná zeď): vypadá jako stěna, ne jako silnice
    p = v[faces]
    normal = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    steep = (np.hypot(normal[:, 0], normal[:, 1]) > STRMA * np.abs(normal[:, 2])) & \
        (np.ptp(p[:, :, 2], axis=1) > 0.4)
    mat = np.where(steep, MATERIALY.index("obrubnik"), mat).astype(np.uint8)

    # svislé stěny: obrubník mezi různými zdvihy a lem po vnějším okraji
    a, b = faces.ravel(), faces[:, [1, 2, 0]].ravel()
    pa, pb = point[a], point[b]
    key = np.minimum(pa, pb) * (len(xy) + 1) + np.maximum(pa, pb)
    order = np.argsort(key, kind="stable")
    key = key[order]
    start = np.flatnonzero(np.r_[True, key[1:] != key[:-1]])
    size = np.diff(np.r_[start, len(key)])
    walls = []

    two = start[size == 2]
    i, j = order[two], order[two + 1]
    differ = (a[i] != b[j]) | (b[i] != a[j])
    i, j = i[differ], j[differ]
    lower = up[a[i]] + up[b[i]] < up[a[j]] + up[b[j]]
    hi, lo = np.where(lower, j, i), np.where(lower, i, j)
    top_a, top_b, bot_a, bot_b = a[hi], b[hi], b[lo], a[lo]
    walls.append(np.column_stack([top_a, bot_a, bot_b]))
    walls.append(np.column_stack([top_a, bot_b, top_b]))

    one = order[start[size == 1]]
    x0, y0, x1, y1 = block_bounds(block)
    ea, eb = v[a[one], :2], v[b[one], :2]
    border = np.zeros(len(one), bool)
    for axis, value in ((0, x0), (0, x1), (1, y0), (1, y1)):
        border |= (np.abs(ea[:, axis] - value) < 0.01) & (np.abs(eb[:, axis] - value) < 0.01)
    one = one[~border]
    used, where = np.unique(np.r_[a[one], b[one]], return_inverse=True)
    skirt = v[used] - (0, 0, SUKNE)
    down_a, down_b = (where[:len(one)] + len(v), where[len(one):] + len(v))
    walls.append(np.column_stack([a[one], down_a, down_b]))
    walls.append(np.column_stack([a[one], down_b, b[one]]))
    v = np.vstack([v, skirt])

    walls = np.concatenate(walls)
    faces = np.vstack([faces, walls])
    mat = np.r_[mat, np.full(len(walls), MATERIALY.index("obrubnik"), np.uint8)]
    return v, faces.astype(np.int32), mat


def build(block, data, areas, plocha, dmt, outdir):
    m = mesh(block, areas, crossing_lines(block, data), plocha, dmt)
    if m is None:
        return 0
    v, faces, mat = m
    x0, y0, _x1, _y1 = block_bounds(block)
    outdir.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(outdir / f"{block_name(block)}.npz", v=(v - (x0, y0, 0)).astype(np.float32), t=faces,
                        m=mat, origin=np.array([x0, y0], float), materialy=np.array(MATERIALY))
    return len(faces)


class Zem:
    """Výška povrchu pro ostatní vrstvy: na zpevněné ploše podle ní, jinde terén z DMT."""

    def __init__(self, block, dmt, plocha, areas, margin=30, res=2.0):
        self.dmt, self.a, self.res = dmt, dmt.a, res
        paved = merge(*areas.values()) if areas else Polygon()
        self.paved, self.walk = paved, areas.get("chodnik", Polygon())
        shapely.prepare(self.paved)
        shapely.prepare(self.walk)
        # výškové pole předem v mřížce: ostatní vrstvy se ptají po jednom bodu
        x0, y0, x1, y1 = block_bounds(block, margin)
        xs, ys = np.arange(x0, x1 + res, res), np.arange(y0, y1 + res, res)
        gx, gy = np.meshgrid(xs, ys)
        self.x0, self.y0 = x0, y0
        self.grid = np.full(gx.shape, np.nan)
        if not paved.is_empty:
            around = paved.buffer(2 * res, quad_segs=2)
            shapely.prepare(around)
            sel = shapely.contains_xy(around, gx, gy)
            if sel.any():
                self.grid[sel] = plocha(np.column_stack([gx[sel], gy[sel]]), dmt)

    def at(self, x, y):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        out = np.array(self.dmt.at(x, y), float)
        ny, nx = self.grid.shape
        fx = np.clip((x - self.x0) / self.res, 0, nx - 1.001)
        fy = np.clip((y - self.y0) / self.res, 0, ny - 1.001)
        c, r = fx.astype(np.int64), fy.astype(np.int64)
        dx, dy = fx - c, fy - r
        g = self.grid
        h = (g[r, c] * (1 - dx) + g[r, c + 1] * dx) * (1 - dy) + (g[r + 1, c] * (1 - dx) + g[r + 1, c + 1] * dx) * dy
        inside = np.isfinite(h) & shapely.contains_xy(self.paved, x, y)
        if np.any(inside):
            out = np.where(inside, h + np.where(shapely.contains_xy(self.walk, x, y), OBRUBNIK, 0.0), out)
        return out if out.ndim else float(out)
