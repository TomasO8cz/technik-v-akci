"""Mosty, podjezdy, tunely a náspy: výšky silnic a kolejí a model mostů.

Terén (DMT) je holá země bez mostů. Když se na něj kolej jen položí, spadne na mostě
dolů do ulice. Tady se výška každé cesty a koleje spočítá tak, že na mostě a v tunelu
vede rovně mezi předpolími, a ke každému mostu vznikne mostovka, opěry a zábradlí.

Výstupy v ue/_raw:
  vysky/{blok}.geojson  osy kolejí a cest u mostů a tunelů s výškou v každém bodě (podle osm_id)
  mosty/{blok}.geojson  trojúhelníky mostovek a opěr, linie zábradlí, volná výška
  mosty/kontrola.csv    místa, kde se silnice a železnice kříží ve stejné výšce a není to přejezd

  .venv/Scripts/python.exe -I mapa/mosty.py                          # celé Brno
  .venv/Scripts/python.exe -I mapa/mosty.py --casti Brno-Židenice    # jen část
"""
import argparse
import csv
import heapq
import sys
from pathlib import Path

import numpy as np
import shapely
from scipy import sparse
from scipy.sparse.linalg import spsolve
from shapely.geometry import LineString, Point, shape

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nacteni  # noqa: E402
from povrchy import VOZOVKY, highway, road_width  # noqa: E402
from spolecne import (BLOCK, RAW, SRC, Raster, block_box, block_name, districts, feature, log,  # noqa: E402
                      polygons_of, lines_of, selected_blocks, write_geojson)

RAILS = ("rail", "tram", "light_rail")
SKIP = ("proposed", "construction", "platform", "corridor", "elevator", "raceway")
STEP = 3.0
REACH = {"koleje": 35.0, "cesty": 20.0}                       # jak daleko od mostu se upravuje předpolí
THICK = {"zeleznice": 1.4, "tram": 1.0, "silnice": 1.0, "chodnik": 0.5}
NEED = {"silnice": 3.2, "tram": 3.5, "chodnik": 2.0}          # méně volné výšky = spodní cestu zahloubit
VOLNA = {"silnice": 5.6, "tram": 5.8}                         # od podlahy tunelu po vozovku nad ním (odhad)


class Ground:
    """Výšky DMT a DMP kdekoli ve městě (rastry po blocích se načítají podle potřeby)."""

    def __init__(self, kind):
        self.kind, self.cache = kind, {}

    def __call__(self, xy):
        xy = np.atleast_2d(np.asarray(xy, np.float64))
        out = np.full(len(xy), np.nan)
        keys = np.floor(xy / BLOCK).astype(int)
        for key in {tuple(k) for k in keys}:
            if key not in self.cache:
                self.cache[key] = Raster.load(SRC / self.kind / f"{block_name(key)}.tif", key)
            r = self.cache[key]
            if r is not None:
                m = (keys[:, 0] == key[0]) & (keys[:, 1] == key[1])
                out[m] = r.at(xy[m, 0], xy[m, 1])
        return out


class Way:
    def __init__(self, kind, line, tags):
        self.kind, self.tags = kind, tags
        self.id = int(tags.get("osm_id") or tags.get("osm_way_id") or 0)
        self.line = line
        self.bridge = tags.get("bridge") not in (None, "no")
        self.tunnel = not self.bridge and tags.get("tunnel") in ("yes", "culvert")
        self.verts = []                                        # indexy v síti

    @property
    def net(self):
        return "koleje" if self.kind in ("zeleznice", "tram") else "cesty"

    def width(self):
        if self.net == "koleje":
            return 5.2
        return (road_width(self.tags) or 3.0) + 1.0


def load_ways(data):
    ways = []
    for g, t in data["osm_rails"].items():
        if t.get("railway") in RAILS and g.geom_type == "LineString":
            ways.append(Way("tram" if t["railway"] == "tram" else "zeleznice", g, t))
    for g, t in data["osm_roads"].items():
        hw = highway(t)
        if hw and hw not in SKIP and g.geom_type == "LineString" and t.get("area") != "yes":
            ways.append(Way("silnice" if hw in VOZOVKY else "chodnik", g, t))
    return ways


class Net:
    """Graf bodů všech cest; společné uzly OSM mají stejné souřadnice, takže na sebe navazují."""

    def __init__(self, ways):
        self.ways = ways
        xy, nodes = [], {}

        def node(net, p):
            key = (net, round(p[0], 2), round(p[1], 2))
            if key not in nodes:
                nodes[key] = len(xy)
                xy.append((p[0], p[1]))
            return nodes[key]

        edges = []
        for wi, w in enumerate(ways):
            pts = np.asarray(w.line.coords)[:, :2]
            # vnitřek tunelu se nespojuje s cestami na povrchu, i když s ním v datech sdílejí uzel
            inner = w.net + "/tunel" if w.tunnel else w.net
            w.verts = [node(w.net, pts[0])]
            for a, b in zip(pts[:-1], pts[1:]):
                n = max(1, int(np.ceil(np.hypot(*(b - a)) / STEP)))
                for k in range(1, n):
                    xy.append(tuple(a + (b - a) * k / n))
                    w.verts.append(len(xy) - 1)
                w.verts.append(node(w.net if np.array_equal(b, pts[-1]) else inner, b))
            for i, j in zip(w.verts[:-1], w.verts[1:]):
                if i != j:
                    edges.append((i, j, max(float(np.hypot(xy[i][0] - xy[j][0], xy[i][1] - xy[j][1])), 0.3), wi))
        self.xy = np.array(xy)
        self.edges = edges
        self.adj = [[] for _ in xy]
        for i, j, length, wi in edges:
            self.adj[i].append((j, length, wi))
            self.adj[j].append((i, length, wi))


def solve_region(net, verts, fixed, data=None, weight=0.0):
    """Výšky mezi pevnými body: nejmenší součet čtverců sklonů (na přímce tedy rovná spojnice).
    data[i] navíc bod jemně přitahuje k terénu."""
    free = [v for v in verts if v not in fixed]
    if not free:
        return dict(fixed)
    index = {v: k for k, v in enumerate(free)}
    rows, cols, vals = [], [], []
    rhs = np.zeros(len(free))
    diag = np.zeros(len(free))
    inside = set(verts)
    for v in free:
        k = index[v]
        for u, length, _wi in net.adj[v]:
            if u not in inside:
                continue
            w = 1.0 / length
            diag[k] += w
            if u in fixed:
                rhs[k] += w * fixed[u]
            else:
                rows.append(k)
                cols.append(index[u])
                vals.append(-w)
        if data is not None and v in data:
            diag[k] += weight
            rhs[k] += weight * data[v]
        if diag[k] == 0:
            diag[k], rhs[k] = 1.0, 0.0
    a = sparse.csr_matrix((vals + list(diag), (rows + list(range(len(free))), cols + list(range(len(free))))),
                          shape=(len(free), len(free)))
    z = np.atleast_1d(spsolve(a.tocsc(), rhs))
    out = dict(fixed)
    out.update({v: float(z[k]) for k, v in enumerate(free)})
    return out


def spread(net, seeds, reach, banned=()):
    """Vzdálenost po grafu od výchozích bodů (nejvýš `reach`), bez průchodu zakázanými cestami."""
    dist = {v: 0.0 for v in seeds}
    heap = [(0.0, v) for v in seeds]
    heapq.heapify(heap)
    while heap:
        d, v = heapq.heappop(heap)
        if d > dist[v]:
            continue
        for u, length, wi in net.adj[v]:
            nd = d + length
            if wi not in banned and nd <= reach(net.ways[wi]) and nd < dist.get(u, np.inf):
                dist[u] = nd
                heapq.heappush(heap, (nd, u))
    return dist


def components(net, verts):
    verts = set(verts)
    seen = set()
    for start in verts:
        if start in seen:
            continue
        stack, comp = [start], []
        seen.add(start)
        while stack:
            v = stack.pop()
            comp.append(v)
            for u, _l, _w in net.adj[v]:
                if u in verts and u not in seen:
                    seen.add(u)
                    stack.append(u)
        yield comp


def median_filter(values, k):
    pad = np.pad(values, k // 2, mode="edge")
    return np.median(np.lib.stride_tricks.sliding_window_view(pad, k), axis=1)[:len(values)]


def deck_from_surface(net, terrain, surface):
    """Kde model povrchu (DMP) ukazuje hladkou mostovku: {bod na mostě: výška}."""
    deck = {}
    for w in net.ways:
        if not w.bridge or len(w.verts) < 2:
            continue
        v = np.array(w.verts)
        s = surface[v]
        if not np.isfinite(s).all():
            continue
        smooth_s = median_filter(s, 9)
        trusted = (np.abs(s - smooth_s) < 0.6) & (s > terrain[v] - 0.5)
        if trusted.mean() > 0.6:                      # koruny stromů a vlaky hladkou plochu netvoří
            deck.update({int(i): float(h) for i, h, ok in zip(v, smooth_s, trusted) if ok})
    return deck


def extend_decks(net, terrain, surface, deck):
    """Most v datech často začíná dřív, než je označený v OSM: dokud je pod cestou díra
    (terén hluboko pod mostovkou) a povrch pokračuje ve stejné výšce, je to pořád most."""
    queue = [(v, h, 0.0) for v, h in deck.items()]
    while queue:
        v, h, run = queue.pop()
        for u, length, wi in net.adj[v]:
            if u in deck or run + length > 250 or net.ways[wi].tunnel:
                continue
            if np.isfinite(surface[u]) and terrain[u] < h - 2.5 and abs(surface[u] - h) < 0.5 + 0.06 * length:
                deck[u] = float(surface[u])
                queue.append((u, float(surface[u]), run + length))


def heights(net, dmt, dmp):
    """Výška každého bodu sítě. Vrací (z, upravené body, body na mostě)."""
    terrain = dmt(net.xy)
    good = np.isfinite(terrain)
    if not good.all():                                         # za hranicí dat: nejbližší známá výška
        from scipy.spatial import cKDTree
        terrain[~good] = terrain[good][cKDTree(net.xy[good]).query(net.xy[~good])[1]]
    z = terrain.copy()
    for w in net.ways:                                         # běžný úsek: mírně vyhlazený terén
        if len(w.verts) >= 5:
            v = np.array(w.verts)
            k = 7 if w.net == "koleje" else 3
            pad = np.pad(terrain[v], k // 2, mode="edge")
            z[v[1:-1]] = np.convolve(pad, np.ones(k) / k, mode="valid")[1:len(v) - 1]
    structures = [(i, j, wi) for i, j, _l, wi in net.edges if net.ways[wi].bridge or net.ways[wi].tunnel]
    seeds = {v for i, j, _w in structures for v in (i, j)}
    under = {v for i, j, wi in structures if net.ways[wi].tunnel for v in (i, j)}

    near = np.array(sorted(seeds | {u for v in seeds for u, _l, _w in net.adj[v]}), dtype=int)
    surface = np.full(len(terrain), np.nan)
    if len(near):
        around = spread(net, seeds, lambda w: 250.0)
        ids = np.array(sorted(around), dtype=int)
        surface[ids] = dmp(net.xy[ids])
    deck = deck_from_surface(net, terrain, surface)
    extend_decks(net, terrain, surface, deck)
    on_structure = seeds | set(deck)

    edited = set()
    dist = spread(net, on_structure, lambda w: REACH[w.net] * (0.3 if w.tunnel else 1.0))
    for comp in components(net, dist):
        inside = set(comp)
        fixed = {}
        for v in comp:
            outside = [u for u, _l, _w in net.adj[v] if u not in inside]
            end = len(net.adj[v]) == 1
            if not (outside or end):
                continue
            if v not in on_structure:
                fixed[v] = float(np.median(terrain[[v] + outside]))
            elif end:
                fixed[v] = float(deck.get(v, terrain[v]))
        if not fixed:
            v = comp[0]
            fixed[v] = float(deck.get(v, terrain[v]))
        solved = solve_region(net, comp, fixed)
        # mostovku z modelu povrchu brát jen tam, kde v něm opravdu je (tenké lávky chybí)
        seen = [v for v in comp if v in deck]
        if seen and np.median([deck[v] - solved[v] for v in seen]) < -1.5:
            seen = []
        data = {v: deck[v] for v in seen}
        # předpolí si nechá tvar terénu všude, kde neklesá pod spojnici (náspy, rampy)
        for v in comp:
            if v not in on_structure and v not in under and terrain[v] > solved[v] - 0.8:
                data[v] = float(terrain[v])
        solved = solve_region(net, comp, fixed, data, 0.15)
        for v, h in solved.items():
            z[v] = h
        edited |= inside
    return z, edited


HLADKOST = {"zeleznice": 60.0, "tram": 60.0, "silnice": 40.0, "chodnik": 2.0}


def smooth_profiles(net, z, keep):
    """Podélné vyhlazení všech cest najednou: kola nesmí cítit zrno výškového modelu ani lomy.

    Minimalizuje odchylku od původní výšky a druhou diferenci podél grafu cest; `keep` dává
    bodům (mostovky, zahloubené podjezdy) větší váhu, ať se jejich výška neposune.
    """
    from scipy.sparse import coo_matrix, diags
    from scipy.sparse.linalg import spsolve
    n = len(z)
    e = np.array([(i, j) for i, j, _l, _w in net.edges])
    near = np.array([1.0 / length for _i, _j, length, _w in net.edges])
    pairs = (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])
    adj = coo_matrix((np.r_[near, near], pairs), (n, n)).tocsr()
    degree = np.asarray((adj > 0).sum(axis=1)).ravel()
    total = np.asarray(adj.sum(axis=1)).ravel()
    lam = np.zeros(n)
    for i, j, _l, wi in net.edges:
        lam[[i, j]] = np.maximum(lam[[i, j]], HLADKOST[net.ways[wi].kind])
    lam[degree < 2] = 0.0                                        # konce cest zůstanou na své výšce
    lap = diags(np.sqrt(lam)) @ (diags((degree > 0).astype(float)) - diags(1.0 / np.where(total > 0, total, 1)) @ adj)
    return spsolve((diags(keep) + lap.T @ lap).tocsc(), keep * z)


def way_kind_crossings(net, group_a, group_b):
    """Průsečíky os dvou skupin cest: (cesta a, cesta b, bod)."""
    if not group_a or not group_b:
        return
    tree = shapely.STRtree(np.array([net.ways[i].line for i in group_b], dtype=object))
    for i in group_a:
        line = net.ways[i].line
        for k in tree.query(line, predicate="intersects"):
            j = group_b[int(k)]
            if i == j:
                continue
            hit = shapely.intersection(line, net.ways[j].line)
            for p in getattr(hit, "geoms", [hit]):
                if p.geom_type == "Point":
                    yield i, j, p


def z_at(net, z, wi, p):
    """Výška cesty v bodě, lineárně mezi body sítě."""
    v = net.ways[wi].verts
    xy = net.xy[v]
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(xy, axis=0).T))])
    return float(np.interp(LineString(xy).project(p), s, z[v]))


class Bridge:
    """Jeden most: půdorys, výška mostovky a to, co vede pod ním."""

    def __init__(self, net, z, ways, footprint):
        self.net, self.z, self.ways, self.footprint = net, z, ways, footprint
        kinds = [net.ways[i].kind for i in ways]
        self.kind = next(k for k in ("zeleznice", "silnice", "tram", "chodnik") if k in kinds)
        self.thick = THICK[self.kind]
        lines, hs = [], []
        for i in ways:
            v = net.ways[i].verts
            for a, b in zip(v[:-1], v[1:]):
                lines.append(LineString([net.xy[a], net.xy[b]]))
                hs.append((z[a], z[b]))
        self.segments = np.array(lines, dtype=object)
        self.hs = np.array(hs)
        self.ends = np.array([(a, b) for i in ways for a, b in zip(net.ways[i].verts[:-1], net.ways[i].verts[1:])])
        self.tree = shapely.STRtree(self.segments)
        self.under = []                                        # (index cesty, bod křížení, výška)

    def refresh(self, z):
        self.z, self.hs = z, z[self.ends]
        self.under = [(wi, p, z_at(self.net, z, wi, p)) for wi, p, _h in self.under]

    def deck(self, xy):
        """Horní plocha mostovky v bodech (podle nejbližší osy na mostě)."""
        pts = shapely.points(np.atleast_2d(xy))
        i = self.tree.nearest(pts)
        t = shapely.line_locate_point(self.segments[i], pts, normalized=True)
        return self.hs[i, 0] * (1 - t) + self.hs[i, 1] * t

    def corridors(self):
        """Půdorys spodních ulic i s chodníky (mezi nimi stojí opěry)."""
        shapes = []
        for wi, _p, _h in self.under:
            w = self.net.ways[wi]
            half = {"silnice": (road_width(w.tags) or 6) / 2 + 2.5, "chodnik": 2.0}.get(w.kind, 3.0)
            shapes.append(w.line.intersection(self.footprint.buffer(30)).buffer(half, cap_style="flat"))
        return shapely.union_all(np.array(shapes, dtype=object)) if shapes else None

    def floor(self, xy):
        """Výška spodní cesty nejblíž bodům."""
        xy = np.atleast_2d(xy)
        out, best = np.full(len(xy), np.inf), np.full(len(xy), np.inf)
        for wi, _p, _h in self.under:
            v = self.net.ways[wi].verts
            line = LineString(self.net.xy[v])
            s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(self.net.xy[v], axis=0).T))])
            pts = shapely.points(xy)
            d = shapely.distance(line, pts)
            h = np.interp(shapely.line_locate_point(line, pts), s, self.z[v])
            out, best = np.where(d < best, h, out), np.minimum(d, best)
        return out


def ribbon_footprint(net, way_ids):
    """Půdorys mostu: pásy kolem os, na koncích prodloužené na předpolí (zakryjí opěry)."""
    shapes = []
    for i in way_ids:
        w = net.ways[i]
        half = w.width() / 2
        shapes.append(LineString(net.xy[w.verts]).buffer(half, cap_style="flat", join_style="mitre"))
        ext = 6.0 if w.kind == "zeleznice" else 1.5
        for end, inner in ((w.verts[0], w.verts[1]), (w.verts[-1], w.verts[-2])):
            if any(net.ways[wi].bridge for _u, _l, wi in net.adj[end] if wi != i):
                continue
            d = net.xy[end] - net.xy[inner]
            d = d / (np.hypot(*d) or 1.0)
            shapes.append(LineString([net.xy[end] - d * 0.2, net.xy[end] + d * ext]).buffer(half, cap_style="flat"))
    return shapes


def find_bridges(net, z):
    """Sousední mosty stejného druhu (např. čtyři koleje vedle sebe) se spojí do jednoho."""
    out = []
    for kinds in (("zeleznice",), ("silnice", "tram"), ("chodnik",)):
        ids = [i for i, w in enumerate(net.ways) if w.bridge and w.kind in kinds and len(w.verts) > 1]
        if not ids:
            continue
        shapes = [s for i in ids for s in ribbon_footprint(net, [i])]
        merged = shapely.union_all(np.array(shapes, dtype=object), grid_size=0.02).buffer(1.2).buffer(-1.2)
        polys = [p.simplify(0.15) for p in polygons_of(merged) if p.area > 6]
        tree = shapely.STRtree(np.array(polys, dtype=object))
        members = [[] for _ in polys]
        for i in ids:
            middle = LineString(net.xy[net.ways[i].verts]).interpolate(0.5, normalized=True)
            hit = tree.query(middle, predicate="dwithin", distance=1.0)
            if len(hit):
                members[int(hit[0])].append(i)
        out += [Bridge(net, z, m, p) for p, m in zip(polys, members) if m]
    return out


def under_bridges(net, z, bridges, ground):
    """Najde, co vede pod kterým mostem, a příliš nízké podjezdy zahloubí."""
    lines = np.array([LineString(net.xy[w.verts]) if len(w.verts) > 1 else Point(net.xy[w.verts[0]])
                      for w in net.ways], dtype=object)
    tree = shapely.STRtree(lines)
    lowered = {}
    for b in bridges:
        own = {v for i in b.ways for v in net.ways[i].verts}
        for wi in tree.query(b.footprint, predicate="intersects"):
            wi = int(wi)
            w = net.ways[wi]
            if wi in b.ways or w.bridge:
                continue
            inside = lines[wi].intersection(b.footprint)
            if inside.is_empty or inside.length < 1.0:
                continue
            p = inside.interpolate(0.5, normalized=True) if inside.geom_type == "LineString" \
                else inside.representative_point()
            h = z_at(net, z, wi, p)
            if w.tunnel and ground([(p.x, p.y)])[0] - h > 2.0:  # skutečný tunel v zemi, ne podjezd
                continue
            top = float(b.deck([(p.x, p.y)])[0])
            clearance = top - b.thick - h
            # prochází napříč pod mostem (nenavazuje na něj uzlem): místo pod mostem tam být musí
            across = not own & set(w.verts) and any(lines[wi].crosses(lines[i]) for i in b.ways)
            if top - h < 1.5 and not across:                  # ve stejné úrovni: na most jen navazuje
                continue
            if w.kind in NEED and clearance < NEED[w.kind]:
                target = top - b.thick - NEED[w.kind]
                # DMT někde násep pod mostem nechává: úroveň ulice vzít z obou stran mostu
                s0, s1 = sorted((lines[wi].project(Point(inside.bounds[:2])),
                                 lines[wi].project(Point(inside.bounds[2:]))))
                ends = [max(s0 - 8, 0.0), min(s1 + 8, lines[wi].length)]
                level = ground([lines[wi].interpolate(t).coords[0] for t in ends])
                if np.isfinite(level).all():
                    target = min(target, float(np.interp(lines[wi].project(p), ends, level)))
                lowered[wi] = (p, min(lowered.get(wi, (p, np.inf))[1], target))
                h = lowered[wi][1]
            b.under.append((wi, p, h))
    for wi, (p, target) in lowered.items():
        verts = net.ways[wi].verts
        near = [v for v in verts if np.hypot(net.xy[v][0] - p.x, net.xy[v][1] - p.y) < 6.0]
        near = near or [min(verts, key=lambda v: np.hypot(*(net.xy[v] - (p.x, p.y))))]
        dist = spread(net, near, lambda w: 45.0 if w.net == net.ways[wi].net and not w.bridge else 0.0)
        inside = set(dist)
        fixed = {v: target for v in near}
        for v in inside - set(near):
            if len(net.adj[v]) == 1 or any(u not in inside for u, _l, _w in net.adj[v]):
                fixed[v] = float(z[v])
        for v, h in solve_region(net, list(inside), fixed).items():
            z[v] = min(z[v], h)
    return lowered


def under_tunnels(net, z):
    """Tunel pod cestou po povrchu: podlahu zahloubit, aby vozovka nad ním nevedla tubusem.

    Hloubku tunelů otevřená data nemají a model terénu je u portálů místy z doby před stavbou,
    takže volná výška VOLNA je odhad. Krátké průjezdy (dohromady pod 150 m) se nemění.
    """
    inside = [i for i, w in enumerate(net.ways) if w.tunnel and w.kind in VOLNA and len(w.verts) > 1]
    group = {i: i for i in inside}                           # navazující tunelové cesty k sobě

    def root(i):
        while group[i] != i:
            group[i] = group[group[i]]
            i = group[i]
        return i

    at = {}
    for i in inside:
        for v in net.ways[i].verts:
            j = at.setdefault(v, i)
            group[root(i)] = root(j)
    length = {}
    for i in inside:
        length[root(i)] = length.get(root(i), 0.0) + net.ways[i].line.length
    long = [i for i in inside if length[root(i)] >= 150 and net.ways[i].tags.get("highway") != "service"]
    surface = [i for i, w in enumerate(net.ways)
               if not (w.tunnel or w.bridge) and w.kind in ("silnice", "tram", "zeleznice") and len(w.verts) > 1]
    targets = {}
    for i, j, p in way_kind_crossings(net, long, surface):
        shared = set(net.ways[i].verts) & set(net.ways[j].verts)
        if any(np.hypot(*(net.xy[v] - (p.x, p.y))) < 0.5 for v in shared):
            continue                                          # navazuje, nevede nad tunelem
        need = z_at(net, z, j, p) - VOLNA[net.ways[i].kind]
        if z_at(net, z, i, p) > need + 0.05:
            targets.setdefault(i, []).append((p, need))
    for i, found in targets.items():
        way, seeds = net.ways[i], {}
        for p, need in found:
            near = [v for v in way.verts if np.hypot(*(net.xy[v] - (p.x, p.y))) < 8.0]
            for v in near or [min(way.verts, key=lambda v: np.hypot(*(net.xy[v] - (p.x, p.y))))]:
                seeds[v] = min(seeds.get(v, np.inf), need)
        deepest = max(float(z[v]) - need for v, need in seeds.items())
        reach = max(45.0, deepest / 0.03)                     # dlouhé nájezdy: sklon se sčítá s trasou
        region = set(spread(net, seeds, lambda w, net_of=way.net, r=reach: r if w.net == net_of and not w.bridge else 0.0))
        fixed = {v: min(need, float(z[v])) for v, need in seeds.items()}
        for v in region - set(seeds):
            if len(net.adj[v]) == 1 or any(u not in region for u, _l, _w in net.adj[v]):
                fixed[v] = float(z[v])
        for v, h in solve_region(net, list(region), fixed).items():
            z[v] = min(z[v], h)
    return targets


def triangles(poly, z_of):
    """Triangulace půdorysu na výšce z_of(xy)."""
    import mapbox_earcut as earcut
    poly = shapely.segmentize(shapely.geometry.polygon.orient(poly, 1.0), 4.0)
    rings = [np.asarray(r.coords)[:-1, :2] for r in [poly.exterior, *poly.interiors]]
    pts = np.concatenate(rings)
    idx = earcut.triangulate_float64(pts, np.cumsum([len(r) for r in rings]).astype(np.uint32)).reshape(-1, 3)
    p3 = np.column_stack([pts, z_of(pts)])
    return p3[idx], rings


def wall(line, bottom_of, top_of):
    """Svislá stěna podél linie mezi dvěma výškami (po dvou trojúhelnících na úsek)."""
    out = []
    xy = np.asarray(shapely.segmentize(line, 4.0).coords)[:, :2]
    if len(xy) < 2:
        return out
    low, high = bottom_of(xy), top_of(xy)
    for k in range(len(xy) - 1):
        if high[k] - low[k] < 0.3 or high[k + 1] - low[k + 1] < 0.3:   # žádné šikmé cípy
            continue
        a0, a1 = (*xy[k], low[k]), (*xy[k], high[k])
        b0, b1 = (*xy[k + 1], low[k + 1]), (*xy[k + 1], high[k + 1])
        out += [(a0, b0, b1), (a0, b1, a1)]
    return out


def pillars(b, ground, corridors):
    """Pilíře dlouhých mostů: po 22 a více metrech, mimo spodní ulice a jen kde je most vysoko."""
    ends, spots = [], []
    for i in b.ways:
        v = b.net.ways[i].verts
        for end in (v[0], v[-1]):
            if not any(b.net.ways[wi].bridge for _u, _l, wi in b.net.adj[end] if wi != i):
                ends.append(Point(b.net.xy[end]))
    keep_out = None if corridors is None else corridors.buffer(1.0)
    for i in b.ways:
        line = LineString(b.net.xy[b.net.ways[i].verts])
        for s in np.arange(2.0, line.length, 4.0):
            p = line.interpolate(s)
            if any(p.distance(q) < 12 for q in ends) or any(p.distance(q) < 22 for q, _l, _t in spots):
                continue
            if keep_out is not None and keep_out.contains(p):
                continue
            top, low = float(b.deck([(p.x, p.y)])[0]) - b.thick, float(ground([(p.x, p.y)])[0])
            if top - low > 3.0:
                spots.append((p, low, top))
    half = 0.25 if b.kind == "chodnik" else 0.7
    out = []
    for p, low, top in spots:
        square = shapely.box(p.x - half, p.y - half, p.x + half, p.y + half)
        out += wall(square.exterior, lambda xy, low=low: np.full(len(xy), low - 0.3),
                    lambda xy, top=top: np.full(len(xy), top))
    return out


def banked(b, ground, corridors, xy):
    """Je v ose mostu za tímto místem násep? Jen tam má smysl opěra, jinde je most volný."""
    seg = shapely.get_coordinates(b.segments[b.tree.nearest(shapely.points(xy))]).reshape(-1, 2, 2)
    u = seg[:, 1] - seg[:, 0]
    u /= np.maximum(np.linalg.norm(u, axis=1), 1e-6)[:, None]
    reach = np.array([3.0, 6.0, 9.0, 12.0, 16.0, -3.0, -6.0, -9.0, -12.0, -16.0])
    probes = (xy[:, None, :] + u[:, None, :] * reach[None, :, None]).reshape(-1, 2)
    h = ground(probes).reshape(len(xy), -1)
    h[shapely.contains_xy(corridors, probes[:, 0], probes[:, 1]).reshape(h.shape)] = -np.inf
    return np.max(np.where(np.isfinite(h), h, -np.inf), axis=1) > b.floor(xy) + 3.0


def model(b, ground):
    """Geometrie mostu: {'mostovka': trojúhelníky, 'opera': trojúhelníky, 'zabradli': linie 3D}."""
    top, rings = triangles(b.footprint, lambda p: b.deck(p) - 0.08)     # pásy vozovky leží na ní
    deck = list(top)
    deck += [tri[::-1] - np.array([0, 0, b.thick]) for tri in top]
    for ring in rings:
        line = LineString(np.vstack([ring, ring[:1]]))
        deck += wall(line, lambda p: b.deck(p) - b.thick, b.deck)
    walls = []
    corridors = b.corridors()
    if corridors is not None and not corridors.is_empty:
        def up_to(height):
            return lambda p: np.where(banked(b, ground, corridors, p), height(p), b.floor(p) - 0.6)

        inner = corridors.boundary.intersection(b.footprint.buffer(0.3))
        for part in lines_of(inner):
            if part.length > 0.8:
                walls += wall(part, lambda p: b.floor(p) - 0.6, up_to(lambda p: b.deck(p) - b.thick))
        if b.kind in ("zeleznice", "silnice"):                  # křídla: zakryjí mezeru za opěrou
            sides = b.footprint.boundary.intersection(corridors.buffer(7.0)).difference(corridors)
            for part in lines_of(sides):
                if part.length > 0.8:
                    walls += wall(part, lambda p: b.floor(p) - 0.6, up_to(lambda p: b.deck(p) - 0.1))
    walls += pillars(b, ground, corridors)
    rails = []
    axis = b.segments
    ring = np.asarray(shapely.segmentize(b.footprint.exterior, 3.0).coords)[:, :2]
    run = []
    for a, c in zip(ring[:-1], ring[1:]):
        d = c - a
        seg = np.asarray(axis[b.tree.nearest(Point(*((a + c) / 2)))].coords)
        u = seg[1] - seg[0]
        along = abs(d @ u) / ((np.hypot(*d) * np.hypot(*u)) or 1.0) > 0.85
        if along:
            run = run or [a]
            run.append(c)
        elif run:
            rails.append(run)
            run = []
    if run:
        rails.append(run)
    rails = [np.column_stack([np.array(r), b.deck(np.array(r))]) for r in rails if len(r) >= 2]
    return {"mostovka": deck, "opera": walls, "zabradli": rails}


def multipolygon(tris):
    return {"type": "MultiPolygon",
            "coordinates": [[[[round(float(v), 2) for v in p] for p in (t[0], t[1], t[2], t[0])]] for t in tris]}


class Result:
    def __init__(self, data):
        self.data = data
        self.dmt, self.dmp = Ground("dmt1m"), Ground("dmp1m")
        self.net = Net(load_ways(data))
        self.outside = ~np.isfinite(self.dmt(self.net.xy))     # body sítě bez výškových dat
        self.z, self.edited = heights(self.net, self.dmt, self.dmp)
        self.bridges = find_bridges(self.net, self.z)
        before = self.z.copy()
        under_bridges(self.net, self.z, self.bridges, self.dmt)
        under_tunnels(self.net, self.z)
        keep = np.ones(len(self.z))
        keep[np.abs(self.z - before) > 0.02] = 8.0              # zahloubené podjezdy a tunely
        for b in self.bridges:
            for i in b.ways:
                keep[self.net.ways[i].verts] = 25.0
        self.z = smooth_profiles(self.net, self.z, keep)
        for b in self.bridges:                                   # mostovka podle vyhlazených výšek
            b.refresh(self.z)
        self.edited |= set(np.flatnonzero(np.abs(self.z - before) > 0.02).tolist())  # zahloubené podjezdy
        self.by_id = {}
        for w in self.net.ways:
            self.by_id[(w.id, w.net)] = w

    def ways_in(self, area):
        """Indexy cest, které zasahují do oblasti."""
        if not hasattr(self, "_way_tree"):
            self._way_ids = [i for i, w in enumerate(self.net.ways) if len(w.verts) > 1]
            self._way_tree = shapely.STRtree(np.array(
                [LineString(self.net.xy[self.net.ways[i].verts]) for i in self._way_ids], dtype=object))
        return sorted(self._way_ids[int(k)] for k in self._way_tree.query(area, predicate="intersects"))

    def bridges_in(self, area):
        return [b for b in self.bridges if b.footprint.intersects(area)]

    def on_deck(self, x, y):
        """Výška silniční mostovky v bodě, nebo None (bod leží na zemi nebo pod mostem)."""
        p = Point(x, y)
        if not hasattr(self, "_deck_tree"):
            self._decks = [b for b in self.bridges if b.kind != "zeleznice"]
            self._deck_tree = shapely.STRtree(np.array([b.footprint for b in self._decks], dtype=object))
        for i in self._deck_tree.query(p, predicate="intersects"):
            b = self._decks[int(i)]
            own = min(self.net.ways[i].line.distance(p) for i in b.ways)
            if all(self.net.ways[i].line.distance(p) > own for i, _p, _h in b.under):
                return float(b.deck([(x, y)])[0])
        return None

    def profile(self, way_id, net="cesty"):
        """(body [E, N], výšky) cesty s daným OSM id, nebo None."""
        w = self.by_id.get((int(way_id), net))
        return None if w is None else (self.net.xy[w.verts], self.z[w.verts])

    def check(self):
        """Křížení silnic a železnice ve stejné výšce mimo přejezdy a mosty bez dost místa pod sebou."""
        net, z = self.net, self.z
        rails = [i for i, w in enumerate(net.ways) if w.kind == "zeleznice"]
        roads = [i for i, w in enumerate(net.ways) if w.net == "cesty"]
        level = [g for g, t in self.data["osm_points"].items()
                 if t.get("railway") in ("level_crossing", "crossing", "tram_level_crossing", "tram_crossing")]
        level_tree = shapely.STRtree(np.array(level, dtype=object)) if level else None
        problems = []
        for i, j, p in way_kind_crossings(net, rails, roads):
            rail, road = net.ways[i], net.ways[j]
            if rail.tunnel or road.tunnel:
                continue
            dz = z_at(net, z, i, p) - z_at(net, z, j, p)
            if abs(dz) >= 2.5:
                continue
            if level_tree is not None and len(level_tree.query(p, predicate="dwithin", distance=12.0)) \
                    and not (rail.bridge or road.bridge):
                continue
            why = ("most bez místa pod sebou" if rail.bridge or road.bridge
                   else "v OSM chybí most i přejezd")
            problems.append((p.x, p.y, rail.id, road.id, road.tags.get("name") or road.tags.get("highway"),
                             round(dz, 2), why))
        return problems


def write(result, blocks, outdir_heights, outdir_bridges):
    net, z = result.net, result.z
    known = set(blocks)

    def key_of(x, y):
        return (int(x // BLOCK), int(y // BLOCK))

    lines = {}
    for w in net.ways:
        if w.net == "cesty" and not (w.bridge or w.tunnel or any(v in result.edited for v in w.verts)):
            continue
        if result.outside[w.verts].mean() > 0.5:                # za hranicí výškových dat: nechat terén hry
            continue
        xy, h = net.xy[w.verts], z[w.verts]
        block = key_of(*xy[len(xy) // 2])
        if block in known and len(xy) > 1:
            coords = [[round(float(x), 2), round(float(y), 2), round(float(v), 2)] for (x, y), v in zip(xy, h)]
            lines.setdefault(block, []).append(feature(
                {"type": "LineString", "coordinates": coords}, osm_id=w.id, druh=w.kind,
                most=True if w.bridge else None, tunel=True if w.tunnel else None))
    for block, feats in lines.items():
        write_geojson(outdir_heights / f"{block_name(block)}.geojson", feats)

    models, rows = {}, []
    for b in result.bridges:
        c = b.footprint.representative_point()
        block = key_of(c.x, c.y)
        if block not in known or not np.isfinite(result.dmt([(c.x, c.y)])[0]):
            continue
        parts = model(b, result.dmt)
        ids = [net.ways[i].id for i in b.ways]
        below = []
        for wi, p, h in b.under:
            w = net.ways[wi]
            below.append({"osm_id": w.id, "druh": w.kind, "nazev": w.tags.get("name"),
                          "volna_vyska": round(float(b.deck([(p.x, p.y)])[0]) - b.thick - h, 2)})
        deck = b.deck(np.asarray(b.footprint.exterior.coords)[:, :2])
        name = next((net.ways[i].tags.get("name") for i in b.ways if net.ways[i].tags.get("name")), None)
        common = {"druh": b.kind, "nazev": name, "osm_id": ids, "horni_vyska": round(float(np.median(deck)), 2),
                  "tloustka": b.thick}
        clear = min((u["volna_vyska"] for u in below), default=None)
        feats = models.setdefault(block, [])
        feats.append(feature(multipolygon(parts["mostovka"]), typ="mostovka", volna_vyska=clear,
                             pod=below or None, **common))
        if parts["opera"]:
            feats.append(feature(multipolygon(parts["opera"]), typ="opera", **common))
        for rail in parts["zabradli"]:
            feats.append(feature({"type": "LineString",
                                  "coordinates": [[round(float(v), 2) for v in p] for p in rail]},
                                 typ="zabradli", vyska=1.1, druh=b.kind))
        rows.append([round(c.x, 1), round(c.y, 1), b.kind, name or "", common["horni_vyska"],
                     "" if clear is None else clear,
                     "; ".join(sorted({u["nazev"] or u["druh"] for u in below}))])
    for block, feats in models.items():
        write_geojson(outdir_bridges / f"{block_name(block)}.geojson", feats)

    outdir_bridges.mkdir(parents=True, exist_ok=True)
    with (outdir_bridges / "prehled.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["E", "N", "druh", "nazev", "horni_vyska", "volna_vyska", "pod_mostem"])
        w.writerows(rows)
    problems = [p for p in result.check()
                if key_of(p[0], p[1]) in known and np.isfinite(result.dmt([p[:2]])[0])]
    with (outdir_bridges / "kontrola.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["E", "N", "osm_id_koleje", "osm_id_cesty", "cesta", "rozdil_vysek", "duvod"])
        w.writerows([[round(p[0], 1), round(p[1], 1), *p[2:]] for p in problems])
    log(f"  mosty: {len(rows)}, křížení k prověření: {len(problems)}")
    return rows, problems


def load(blocks):
    from shapely.ops import unary_union
    bounds = unary_union([block_box(b, 300) for b in blocks]).bounds
    return {"osm_roads": nacteni.osm("brno.osm.pbf", "lines", bounds, lambda t: "highway" in t),
            "osm_rails": nacteni.osm("brno.osm.pbf", "lines", bounds, lambda t: "railway" in t),
            "osm_points": nacteni.osm("brno.osm.pbf", "points", bounds, lambda t: "railway" in t)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--casti", nargs="*", help="jen tyto městské části")
    args = ap.parse_args()
    gj = districts()
    blocks = selected_blocks(args.casti, gj)
    result = Result(load(blocks))
    rows, problems = write(result, blocks, RAW / "vysky", RAW / "mosty")
    for p in problems[:40]:
        log("  ", [round(p[0]), round(p[1]), *p[2:]])


if __name__ == "__main__":
    main()
