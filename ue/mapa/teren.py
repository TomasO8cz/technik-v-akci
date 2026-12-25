"""Terén upravený pro koleje a silnice (zářezy, náspy) a 3D model mostů.

Hra má výškovou mřížku 4 m. V zářezu pak uzly na svahu zvednou terén nad kolej a šalina
zajede do kopce. Tady se uzly v pruhu koleje nebo silnice srovnají na její niveletu z DMT 1 m.
"""
import json
import struct

import numpy as np
import shapely
from PIL import Image

import vozovka
from povrchy import VOZOVKY, highway, road_width
from spolecne import BLOCK, SRC, block_bounds, block_box, block_name, densify, feature, write_geojson

STEP = 4.0
N = int(BLOCK / STEP) + 1        # 501 uzlů, řádek 0 je sever (jako _raw/dmt)


def corrected(block, dmt, heights, areas=None, plocha=None):
    x0, y0, _x1, y1 = block_bounds(block)
    xs, ys = x0 + np.arange(N) * STEP, y1 - np.arange(N) * STEP
    gx, gy = np.meshgrid(xs, ys)
    z = dmt.at(gx, gy).astype(np.float32)
    best = np.full(z.shape, np.inf, np.float64)      # vzdálenost k nejbližší ose
    target = np.zeros(z.shape, np.float32)
    half = np.zeros(z.shape, np.float32)

    corridors = []
    net = heights.net
    for i in heights.ways_in(block_box(block, 12)):
        w = net.ways[i]
        if w.bridge or w.tunnel or w.kind == "chodnik" or (w.kind == "silnice" and highway(w.tags) not in VOZOVKY):
            continue
        xy = densify(net.xy[w.verts], 2.0)
        if len(xy) < 2:
            continue
        line = shapely.linestrings(net.xy[w.verts])
        s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(net.xy[w.verts], axis=0).T))])
        h = np.interp(shapely.line_locate_point(line, shapely.points(xy)), s, heights.z[w.verts])
        ground = h - dmt.at(xy[:, 0], xy[:, 1]) < 2.5     # výš nad terénem je most, ten se nedosypává
        if ground.sum() < 2:
            continue
        width = 3.0 if w.net == "koleje" else road_width(w.tags) or 6
        corridors.append((xy[ground], h[ground], width / 2))
    span = 3
    offs = np.arange(-span, span + 1)
    di, dj = np.meshgrid(offs, offs, indexing="ij")
    di, dj = di.ravel(), dj.ravel()
    for xy, h, w in corridors:
        reach = min(w + 5.7, span * STEP)                 # 5,7 m = úhlopříčka buňky
        c = np.rint((xy[:, 0] - x0) / STEP).astype(int)
        r = np.rint((y1 - xy[:, 1]) / STEP).astype(int)
        rr = (r[:, None] + di[None, :]).ravel()
        cc = (c[:, None] + dj[None, :]).ravel()
        px = np.repeat(xy[:, 0], len(di))
        py = np.repeat(xy[:, 1], len(di))
        ph = np.repeat(h, len(di))
        ok = (rr >= 0) & (rr < N) & (cc >= 0) & (cc < N)
        rr, cc, px, py, ph = rr[ok], cc[ok], px[ok], py[ok], ph[ok]
        d = np.hypot(xs[cc] - px, ys[rr] - py)
        # dál od osy než půl buňky jen v hlubokém zářezu, jinak by svah zasahoval do vozovky
        ok = (d <= w + 2.9) | ((d <= reach) & (z[rr, cc] - ph > 2.0))
        rr, cc, d, ph = rr[ok], cc[ok], d[ok], ph[ok]
        if not len(d):
            continue
        flat = rr * N + cc
        order = np.lexsort((d, flat))
        flat, d, ph = flat[order], d[order], ph[order]
        first = np.concatenate([[True], flat[1:] != flat[:-1]])
        flat, d, ph = flat[first], d[first], ph[first]
        better = d < best.ravel()[flat]
        best.ravel()[flat[better]] = d[better]
        target.ravel()[flat[better]] = ph[better]
        half.ravel()[flat[better]] = w

    cut = np.isfinite(best) & (z > target)                        # svah nad vozovkou odkopat
    fill = np.isfinite(best) & (z < target) & (best <= half + 1)  # pod vozovkou dosypat
    out = z.copy()
    out[cut | fill] = target[cut | fill]
    under_bridges(out, gx, gy, heights, block_box(block, 30))
    if areas:
        under_surface(out, gx, gy, dmt, heights, areas, plocha, block_box(block, 12))
    return out, float(np.nanmax(np.abs(out - z))) if np.isfinite(z).any() else 0.0


def under_surface(out, gx, gy, dmt, heights, areas, plocha, box):
    """Terén pod souvislou plochou (vozovka.py) těsně pod ní, v jejím okolí nikde nad ní."""
    paved = vozovka.merge(*areas.values())
    if paved.is_empty:
        return
    shapely.prepare(paved)
    inside = shapely.contains_xy(paved, gx, gy)
    around = paved.buffer(STEP * 1.45, quad_segs=2)
    shapely.prepare(around)
    near = shapely.contains_xy(around, gx, gy) & ~inside
    rails = [shapely.linestrings(heights.net.xy[heights.net.ways[i].verts]) for i in heights.ways_in(box)
             if heights.net.ways[i].kind == "zeleznice" and not heights.net.ways[i].bridge
             and len(heights.net.ways[i].verts) > 1]
    if rails:                                                    # násep trati vedle ulice neodkopávat
        tracks = shapely.union_all(shapely.buffer(np.array(rails, dtype=object), 4.0, quad_segs=2))
        shapely.prepare(tracks)
        near &= ~shapely.contains_xy(tracks, gx, gy)
    sel = inside | near
    if not sel.any():
        return
    want = (plocha(np.column_stack([gx[sel], gy[sel]]), dmt) - vozovka.TEREN_POD).astype(np.float32)
    old = out[sel]
    rim = paved.buffer(1.5, quad_segs=2)
    shapely.prepare(rim)
    fill = shapely.contains_xy(rim, gx[sel], gy[sel]) & (want - old < 2.5)
    new = np.where(inside[sel] | fill, want, np.minimum(old, want))
    out[sel] = np.where(np.isfinite(want), new, old)


def under_bridges(out, gx, gy, heights, area):
    """Pod mostem nesmí zůstat hliněná hráz: uzly v ulici pod ním klesnou na úroveň vozovky."""
    for b in heights.bridges_in(area):
        corridors = b.corridors()
        if corridors is None:
            continue
        zone = b.footprint.buffer(0.5).intersection(corridors.buffer(6.0))
        if zone.is_empty:
            continue
        x0, y0, x1, y1 = zone.bounds
        rows, cols = np.nonzero((gx >= x0) & (gx <= x1) & (gy >= y0) & (gy <= y1))
        if not len(rows):
            continue
        xy = np.column_stack([gx[rows, cols], gy[rows, cols]])
        inside = shapely.contains_xy(zone, xy[:, 0], xy[:, 1])
        if inside.any():
            rows, cols = rows[inside], cols[inside]
            out[rows, cols] = np.minimum(out[rows, cols], b.floor(xy[inside]) - 0.05)


def build(block, dmt, heights, outdir, areas=None, plocha=None):
    z, moved = corrected(block, dmt, heights, areas, plocha)
    outdir.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.nan_to_num(z, nan=0.0).astype(np.float32), mode="F").save(
        outdir / f"{block_name(block)}.tif")
    return moved


def parse_i3s(node_file):
    """Geometrie uzlu I3S 1.6: trojúhelníky ve WGS84 (posun od středu uzlu) a výšky v metrech."""
    meta = json.loads(node_file.with_suffix(".json").read_bytes())
    buf = node_file.read_bytes()
    count, _features = struct.unpack_from("<II", buf, 0)
    pos = np.frombuffer(buf, "<f4", count * 3, 8).reshape(-1, 3).astype(np.float64)
    return pos + np.array(meta["mbs"][:3])


def bridges3d(blocks, outdir):
    from nacteni import transformer
    d = SRC / "mosty3d"
    if not d.exists():
        return 0
    t = transformer()
    by_block = {b: [] for b in blocks}
    for node in sorted(d.glob("*.bin")):
        p = parse_i3s(node)
        x, y = t.transform(p[:, 0], p[:, 1])
        tris = np.column_stack([x, y, p[:, 2]]).reshape(-1, 3, 3)
        for tri in tris:
            c = tri.mean(0)
            key = (int(c[0] // BLOCK), int(c[1] // BLOCK))
            if key in by_block:
                by_block[key].append(tri)
    total = 0
    for b, tris in by_block.items():
        if not tris:
            continue
        coords = [[[[round(float(v), 2) for v in pt] for pt in list(tri) + [tri[0]]]] for tri in tris]
        write_geojson(outdir / f"{block_name(b)}.geojson",
                      [feature({"type": "MultiPolygon", "coordinates": coords}, typ="most_3d")])
        total += len(tris)
    return total
