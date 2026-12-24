"""Terén upravený pro koleje a silnice (zářezy, náspy) a 3D model mostů.

Hra má výškovou mřížku 4 m. V zářezu pak uzly na svahu zvednou terén nad kolej a šalina
zajede do kopce. Tady se uzly v pruhu koleje nebo silnice srovnají na její niveletu z DMT 1 m.
"""
import json
import struct

import numpy as np
from PIL import Image

from linie import smooth
from povrchy import VOZOVKY, highway, on_bridge, road_width, underground
from spolecne import BLOCK, SRC, block_bounds, block_box, block_name, densify, feature, write_geojson

STEP = 4.0
N = int(BLOCK / STEP) + 1        # 501 uzlů, řádek 0 je sever (jako _raw/dmt)


def corrected(block, data, dmt):
    x0, y0, _x1, y1 = block_bounds(block)
    xs, ys = x0 + np.arange(N) * STEP, y1 - np.arange(N) * STEP
    gx, gy = np.meshgrid(xs, ys)
    z = dmt.at(gx, gy).astype(np.float32)
    best = np.full(z.shape, np.inf, np.float64)      # vzdálenost k nejbližší ose
    target = np.zeros(z.shape, np.float32)
    half = np.zeros(z.shape, np.float32)

    corridors = []
    area = block_box(block, 12)
    for g, t in data["osm_rails"].items(area):
        if t.get("railway") in ("tram", "rail", "light_rail") and not underground(t) and not on_bridge(t):
            corridors.append((g, 1.5))
    for g, t in data["osm_roads"].items(area):
        if highway(t) in VOZOVKY and not underground(t) and not on_bridge(t):
            corridors.append((g, (road_width(t) or 6) / 2))
    span = 3
    offs = np.arange(-span, span + 1)
    di, dj = np.meshgrid(offs, offs, indexing="ij")
    di, dj = di.ravel(), dj.ravel()
    for g, w in corridors:
        if g.geom_type != "LineString":
            continue
        xy = densify(g.coords, 2.0)
        if len(xy) < 2:
            continue
        h = smooth(dmt.at(xy[:, 0], xy[:, 1]), 7)
        reach = min(w + 2.9, span * STEP)                 # 2,9 m = úhlopříčka buňky / 2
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
        ok = d <= reach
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
    return out, float(np.nanmax(np.abs(out - z))) if np.isfinite(z).any() else 0.0


def build(block, data, dmt, outdir):
    z, moved = corrected(block, data, dmt)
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
