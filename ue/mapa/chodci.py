"""Souvislá síť pro chodce: chodníky, přechody, schody, pěšiny a tam, kde chodník není, krajnice.

Zdroje: chodníky a přechody města, pěší cesty z OSM. Konce vzdálené pár metrů se propojí.

chodci.bin (little endian, stejná stavba jako roads.bin, navíc výška):
  "TVAP", int32 verze = 1,
  int32 počet uzlů, pro každý float32 x, y, z (m; místní souřadnice mapy x = E - E0, y = N0 - N, z = Bpv),
  int32 počet cest, pro každou uint8 druh, int32 n, n × int32 index uzlu.
Druh: 0 chodník, 1 přechod, 2 schody, 3 pěšina a pěší zóna, 4 krajnice (chodník tu není), 5 spojka.
chodci_prehled.json: délky podle druhu a souvislost sítě.

  python -I mapa/chodci.py          # po zpracovat.py (potřebuje jen zdrojová data a DMT)
"""
import json
import struct
import sys
from pathlib import Path

import numpy as np
import shapely
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from shapely.geometry import LineString

sys.path.insert(0, str(Path(__file__).resolve().parent))
from linie import crossing_lines  # noqa: E402
from povrchy import VOZOVKY, highway, on_bridge, road_width, underground  # noqa: E402
from spolecne import BLOCK, RAW, SRC, Raster, block_name, lines_of, log  # noqa: E402

E0, N0 = -598000.0, -1160000.0
CHODNIK, PRECHOD, SCHODY, PESINA, KRAJNICE, SPOJKA = range(6)
KRAJNICE_NAHRADNI = 6    # krajnice ulice s chodníkem na druhé straně: zůstane, jen když spojuje oddělené části
JMENA = ("chodnik", "prechod", "schody", "pesina", "krajnice", "spojka")
STEP = 2.0               # rozestup bodů při stavbě grafu
MERGE, ENDS, GAPS, FAR = 0.8, 5.0, 9.0, 16.0
OUT_STEP = 10.0


def walk_kind(tags):
    hw = tags.get("highway", "")
    if hw == "steps":
        return SCHODY
    if tags.get("footway") == "crossing" or tags.get("path") == "crossing":
        return PRECHOD
    if hw == "footway" or tags.get("footway") == "sidewalk":
        return CHODNIK
    if hw in ("path", "pedestrian", "cycleway", "bridleway"):
        if hw == "cycleway" and tags.get("foot") not in ("yes", "designated"):
            return None
        return PESINA
    return None


def along_bridge(a, b, tree, segs, reach):
    """Vede úsek po mostě (souběžně s cestou na mostě)? Vrací index úseku mostu, nebo -1."""
    mid = shapely.points((a + b) / 2)
    out = np.full(len(a), -1)
    if tree is None:
        return out
    d = b - a
    d /= np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
    i, j = tree.query(mid, predicate="dwithin", distance=12.0)
    if len(i):
        e = segs[j, 1] - segs[j, 0]
        e /= np.maximum(np.linalg.norm(e, axis=1), 1e-9)[:, None]
        near = shapely.distance(mid[i], tree.geometries[j]) < reach[j]
        ok = near & (np.abs((d[i] * e).sum(1)) > 0.8)
        out[i[ok]] = j[ok]
    return out


class Graph:
    def __init__(self):
        self.xy, self.z, self.edges, self.kinds = [], [], [], []
        self.n = 0

    def add(self, coords, kind, z=None):
        """Lomená čára zahuštěná po STEP; z = pevné výšky (mosty), jinak se dopočítají."""
        c = np.asarray(coords, float)[:, :2]
        s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(c, axis=0).T))])
        if len(c) < 2 or s[-1] < 0.3:
            return
        at = np.linspace(0, s[-1], max(2, int(np.ceil(s[-1] / STEP)) + 1))
        self.xy.append(np.column_stack([np.interp(at, s, c[:, 0]), np.interp(at, s, c[:, 1])]))
        self.z.append(np.full(len(at), np.nan) if z is None else np.interp(at, s, z))
        ids = self.n + np.arange(len(at))
        self.edges.append(np.column_stack([ids[:-1], ids[1:]]))
        self.kinds.append(np.full(len(at) - 1, kind))
        self.n += len(at)

    def merge(self):
        """Sloučí body blíž než MERGE; vrátí (body, výšky, hrany, druhy)."""
        xy, z = np.concatenate(self.xy), np.concatenate(self.z)
        edges, kinds = np.concatenate(self.edges), np.concatenate(self.kinds)
        pairs = cKDTree(xy).query_pairs(MERGE, output_type="ndarray")
        level = ~(np.abs(z[pairs[:, 0]] - z[pairs[:, 1]]) > 2.0)         # lávka a chodník pod ní zůstanou zvlášť
        pairs = pairs[level]
        graph = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), (len(xy), len(xy)))
        _count, label = connected_components(graph, directed=False)
        count = label.max() + 1
        weight = np.bincount(label, minlength=count)
        nxy = np.column_stack([np.bincount(label, xy[:, k], count) / weight for k in (0, 1)])
        fixed = np.isfinite(z)
        total = np.bincount(label[fixed], z[fixed], count)
        number = np.bincount(label[fixed], minlength=count)
        nz = np.where(number > 0, total / np.maximum(number, 1), np.nan)
        e = label[edges]
        keep = e[:, 0] != e[:, 1]
        e, kinds = np.sort(e[keep], axis=1), kinds[keep]
        order = np.lexsort((kinds, e[:, 1], e[:, 0]))
        e, kinds = e[order], kinds[order]
        first = np.r_[True, (e[1:] != e[:-1]).any(axis=1)]
        return nxy, nz, e[first], kinds[first]


def components(count, edges):
    graph = coo_matrix((np.ones(len(edges)), (edges[:, 0], edges[:, 1])), (count, count))
    return connected_components(graph, directed=False)[1]


def link(xy, z, edges, kinds):
    """Spojky: volné konce k nejbližšímu cizímu bodu, pak zbylé ostrovy k sobě."""
    tree = cKDTree(xy)
    degree = np.bincount(edges.ravel(), minlength=len(xy))
    adj = [[] for _ in range(len(xy))]
    for a, b in edges:
        adj[a].append(b)
        adj[b].append(a)
    new = []
    ends = np.flatnonzero(degree == 1)
    dist, near = tree.query(xy[ends], k=24, distance_upper_bound=ENDS)
    for end, ds, ids in zip(ends, dist, near):
        close, front = {end}, [end]
        for _ in range(5):                                       # vlastní cestu zpátky nepropojovat
            front = [m for v in front for m in adj[v] if m not in close]
            close.update(front)
        for d, i in zip(ds, ids):
            if np.isfinite(d) and i not in close and not abs(z[end] - z[i]) > 1.5:
                new.append((min(end, i), max(end, i)))
                adj[end].append(i)
                adj[i].append(end)
                break
    if new:
        edges = np.vstack([edges, np.array(new)])
        kinds = np.r_[kinds, np.full(len(new), SPOJKA)]
    for _ in range(3):
        label = components(len(xy), edges)
        size = np.bincount(label)
        dist, near = tree.query(xy, k=32, distance_upper_bound=GAPS)
        near = np.where(np.isfinite(dist), near, 0)
        other = np.isfinite(dist) & (label[near] != label[:, None]) & (size[label[near]] >= size[label[:, None]])
        other &= ~(np.abs(z[near] - z[:, None]) > 1.5)
        rows = np.flatnonzero(other.any(1))
        if not len(rows):
            break
        col = np.argmax(other[rows], axis=1)
        d, j = dist[rows, col], near[rows, col]
        order = np.argsort(d)
        rows, j = rows[order], j[order]
        _u, first = np.unique(label[rows], return_index=True)        # z každého ostrova jedna nejkratší spojka
        edges = np.vstack([edges, np.column_stack([rows[first], j[first]])])
        kinds = np.r_[kinds, np.full(len(first), SPOJKA)]
    for _ in range(4):                                          # velké oddělené čtvrti i delší spojkou
        label = components(len(xy), edges)
        length = np.hypot(*(xy[edges[:, 0]] - xy[edges[:, 1]]).T)
        total = np.bincount(label[edges[:, 0]], length, label.max() + 1)
        new = []
        for c in np.flatnonzero(total > 1000):
            if total[c] == total.max():
                continue
            mine = np.flatnonzero(label == c)
            dist, near = tree.query(xy[mine], k=64, distance_upper_bound=FAR)
            near = np.where(np.isfinite(dist), near, 0)
            ok = np.isfinite(dist) & (label[near] != c) & (total[label[near]] > total[c]) \
                & ~(np.abs(z[near] - z[mine][:, None]) > 1.5)
            if ok.any():
                k = np.unravel_index(np.argmin(np.where(ok, dist, np.inf)), dist.shape)
                new.append((mine[k[0]], near[k]))
        if not new:
            break
        edges = np.vstack([edges, np.array(new)])
        kinds = np.r_[kinds, np.full(len(new), SPOJKA)]
    return edges, kinds


def chains(count, edges, kinds):
    """Hrany poskládané do cest: řetězec pokračuje přes body se dvěma sousedy stejného druhu."""
    adj = [[] for _ in range(count)]
    for k, (a, b) in enumerate(edges):
        adj[a].append((b, k))
        adj[b].append((a, k))
    used = np.zeros(len(edges), bool)

    def through(v, kind):
        return len(adj[v]) == 2 and kinds[adj[v][0][1]] == kind and kinds[adj[v][1][1]] == kind

    def walk(start, first):
        kind = kinds[first[1]]
        path, (v, k) = [start], first
        while True:
            used[k] = True
            path.append(v)
            if not through(v, kind):
                break
            step = next(((m, j) for m, j in adj[v] if not used[j]), None)
            if step is None:
                break
            v, k = step
        return kind, path

    for v in range(count):
        for m, k in adj[v]:
            if not used[k] and not through(v, kinds[k]):
                yield walk(v, (m, k))
    for k, (a, b) in enumerate(edges):                           # zbylé samostatné okruhy
        if not used[k]:
            yield walk(a, (b, k))


def sidewalks(data, heights):
    g = Graph()
    bridge_lines, segs, reach = [], [], []
    for way in heights.net.ways:
        if way.bridge and way.kind != "zeleznice":
            c, z = heights.net.xy[way.verts], heights.z[way.verts]
            half = (road_width(way.tags) or 3.0) / 2 + 3.5
            for a, b, za, zb in zip(c[:-1], c[1:], z[:-1], z[1:]):
                bridge_lines.append((za, zb))
                segs.append((a, b))
                reach.append(half)
    segs, reach, bz = np.array(segs), np.array(reach), np.array(bridge_lines)
    tree = shapely.STRtree(shapely.linestrings(segs)) if len(segs) else None

    for geom, _p in data["chodniky"].items():
        for line in lines_of(geom):
            c = np.asarray(line.coords)[:, :2]
            s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(c, axis=0).T))])
            if s[-1] < 0.3:
                continue
            at = np.linspace(0, s[-1], max(2, int(np.ceil(s[-1] / STEP)) + 1))
            p = np.column_stack([np.interp(at, s, c[:, 0]), np.interp(at, s, c[:, 1])])
            on = along_bridge(p[:-1], p[1:], tree, segs, reach) if tree is not None else np.full(len(p) - 1, -1)
            z = np.full(len(p), np.nan)
            for i in np.flatnonzero(on >= 0):                    # chodník na mostě leží na mostovce
                j = on[i]
                a, b = segs[j]
                d = b - a
                t = np.clip(((p[i:i + 2] - a) @ d) / max(d @ d, 1e-9), 0, 1)
                z[i:i + 2] = bz[j, 0] + t * (bz[j, 1] - bz[j, 0]) + 0.1
            g.add_points(p, z, CHODNIK)
    for geom, t in data["osm_roads"].items():
        kind = walk_kind(t)
        if kind is None or geom.geom_type != "LineString" or underground(t) or t.get("access") in ("private", "no"):
            continue
        z = None
        if on_bridge(t):
            profile = heights.profile(t.get("osm_id", 0))
            if profile:
                pts = np.asarray(geom.coords)[:, :2]
                way = LineString(profile[0])
                z = np.interp(shapely.line_locate_point(way, shapely.points(pts)),
                              np.concatenate([[0], np.cumsum(np.hypot(*np.diff(profile[0], axis=0).T))]), profile[1])
        g.add(geom.coords, kind, z)
    return g


def add_points(self, p, z, kind):
    """Už zahuštěná čára s výškami (NaN = dopočítat)."""
    ids = self.n + np.arange(len(p))
    self.xy.append(p)
    self.z.append(z)
    self.edges.append(np.column_stack([ids[:-1], ids[1:]]))
    self.kinds.append(np.full(len(p) - 1, kind))
    self.n += len(p)


Graph.add_points = add_points


def shoulders(data, graph):
    """Krajnice tam, kde ulice nemá chodník (do 7 m od okraje); když ho má jen protější strana,
    je to náhradní krajnice."""
    have = cKDTree(np.concatenate(graph.xy))
    count = 0
    for geom, t in data["osm_roads"].items():
        hw = highway(t)
        if (hw not in ("residential", "living_street", "unclassified", "tertiary") or geom.geom_type != "LineString"
                or underground(t) or on_bridge(t) or geom.length < 8):
            continue
        half = road_width(t) / 2
        s = np.arange(0, geom.length + 0.01, STEP)
        axis = shapely.get_coordinates(shapely.line_interpolate_point(geom, s))
        if len(axis) < 5:
            continue
        d = np.gradient(axis, axis=0)
        d /= np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
        n = np.column_stack([-d[:, 1], d[:, 0]])
        free = {side: have.query(axis + n * side * (half + 3.0), distance_upper_bound=4.5)[0] == np.inf
                for side in (-1, 1)}
        for side in (-1, 1):
            line = axis + n * side * max(half - 0.45, 0.5)
            for mask, kind in ((free[side] & free[-side], KRAJNICE),
                               (free[side] & ~free[-side], KRAJNICE_NAHRADNI)):
                start = None
                for i, f in enumerate(np.r_[mask, False]):
                    if f and start is None:
                        start = i
                    elif not f and start is not None:
                        if i - start >= 5:
                            graph.add(line[start:i], kind)
                            count += 1
                        start = None
    return count


def useful_shoulders(count, edges, kinds):
    """Z náhradních krajnic nechá jen úseky, které propojí části sítě, jež by jinak zůstaly oddělené."""
    spare = kinds == KRAJNICE_NAHRADNI
    base = components(count, edges[~spare])
    real = np.zeros(base.max() + 1, bool)
    real[base[edges[~spare]].ravel()] = True
    run = components(count, edges[spare])
    touches = {}
    for v in np.unique(edges[spare]):
        if real[base[v]]:
            touches.setdefault(run[v], set()).add(int(base[v]))
    parent = list(range(base.max() + 1))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    wanted = set()
    for r, parts in touches.items():
        roots = {root(i) for i in parts}
        if len(roots) > 1:
            wanted.add(r)
            first = roots.pop()
            for other in roots:
                parent[other] = first
    keep = ~spare | np.isin(run[edges[:, 0]], list(wanted))
    return edges[keep], np.where(kinds[keep] == KRAJNICE_NAHRADNI, KRAJNICE, kinds[keep])


def build(data, heights, plocha, blocks, outdir):
    log("síť pro chodce…")
    graph = sidewalks(data, heights)
    seen = set()
    for block in blocks:
        for c in crossing_lines(block, data):
            key = tuple(np.round(np.asarray(c.centroid.coords[0]), 0))
            if key not in seen:
                seen.add(key)
                graph.add(c.coords, PRECHOD)
    shoulders(data, graph)
    xy, z, edges, kinds = graph.merge()

    # výšky bodů na zemi z hladkého pole povrchu
    missing = np.flatnonzero(~np.isfinite(z))
    cells = np.floor(xy[missing] / BLOCK).astype(int)
    on_walk = np.zeros(len(xy), bool)
    on_walk[edges[np.isin(kinds, (CHODNIK, SCHODY))].ravel()] = True
    known = set(blocks)
    for cell in np.unique(cells, axis=0):
        ids = missing[(cells == cell).all(1)]
        block = (int(cell[0]), int(cell[1]))
        dmt = Raster.load(SRC / "dmt1m" / f"{block_name(block)}.tif", block) if block in known else None
        if dmt is not None:
            z[ids] = plocha(xy[ids], dmt) + np.where(on_walk[ids], 0.1, 0.0)
    good = np.isfinite(z)
    keep = good[edges].all(axis=1)                               # za hranicí výškových dat nic
    edges, kinds = edges[keep], kinds[keep]
    edges, kinds = useful_shoulders(len(xy), edges, kinds)
    used = np.unique(edges)
    index = np.full(len(xy), -1)
    index[used] = np.arange(len(used))
    xy, z, edges = xy[used], z[used], index[edges]
    edges, kinds = link(xy, z, edges, kinds)

    length = np.hypot(*(xy[edges[:, 0]] - xy[edges[:, 1]]).T)    # ostrůvky pod 60 m chodcům k ničemu nejsou
    label = components(len(xy), edges)
    total = np.bincount(label[edges[:, 0]], length, label.max() + 1)
    keep = total[label[edges[:, 0]]] >= 60
    edges, kinds = edges[keep], kinds[keep]
    used = np.unique(edges)
    index = np.full(len(xy), -1)
    index[used] = np.arange(len(used))
    xy, z, edges = xy[used], z[used], index[edges]

    length = np.hypot(*(xy[edges[:, 0]] - xy[edges[:, 1]]).T)
    label = components(len(xy), edges)
    per_component = np.bincount(label[edges[:, 0]], length)
    summary = {
        "delka_km": {name: round(float(length[kinds == i].sum()) / 1000, 1) for i, name in enumerate(JMENA)},
        "nejvetsi_souvisla_sit_procent": round(float(per_component.max() / length.sum()) * 100, 1),
        "site_nad_90_procent": int(np.searchsorted(np.cumsum(np.sort(per_component)[::-1]), 0.9 * length.sum()) + 1),
        "prechodu": len(seen),
    }

    nodes, index, ways = [], {}, []
    for kind, path in chains(len(xy), edges, kinds):
        p = np.column_stack([xy[path], z[path]])
        line = LineString(p)
        p = np.asarray(line.simplify(0.35).coords) if len(path) > 2 else p
        if len(p) > 1:
            s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))])
            at = np.unique(np.r_[s, np.arange(0, s[-1], OUT_STEP)])
            p = np.column_stack([np.interp(at, s, p[:, k]) for k in range(3)])
        # výšky jsou jen ve vrcholech: simplify v půdorysu je nesmí ztratit
        orig = xy[path]
        os_ = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(orig, axis=0).T))])
        p[:, 2] = np.interp(shapely.line_locate_point(LineString(orig), shapely.points(p[:, :2])), os_, z[path]) \
            if len(path) > 1 else p[:, 2]
        ids = []
        for x, y, h in p:
            key = (round(float(x), 2), round(float(y), 2), round(float(h), 1))
            i = index.get(key)
            if i is None:
                i = index[key] = len(nodes)
                nodes.append((x - E0, N0 - y, h))
            if not ids or ids[-1] != i:
                ids.append(i)
        if len(ids) > 1:
            ways.append((kind, ids))
    outdir.mkdir(parents=True, exist_ok=True)
    with (outdir / "chodci.bin").open("wb") as f:
        f.write(b"TVAP" + struct.pack("<ii", 1, len(nodes)))
        f.write(np.array(nodes, dtype="<f4").tobytes())
        f.write(struct.pack("<i", len(ways)))
        for kind, ids in ways:
            f.write(struct.pack("<Bi", int(kind), len(ids)))
            f.write(np.array(ids, dtype="<i4").tobytes())
    (outdir / "chodci_prehled.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"  {summary}")
    return summary


def main():
    import mosty
    import vozovka
    import zpracovat
    from spolecne import districts, selected_blocks
    blocks = selected_blocks(None, districts())
    data = zpracovat.load(blocks)
    heights = mosty.Result(data)
    plocha = vozovka.Plocha(heights)
    plocha.settle(heights)
    build(data, heights, plocha, blocks, RAW / "chodci")


if __name__ == "__main__":
    main()
