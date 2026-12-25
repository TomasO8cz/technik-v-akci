"""Vyvýšené chodníky s obrubníkem podél ulic v zástavbě (z OSM a budov, bez dalších dat).

Chodník je pruh po obou stranách ulice o 13 cm nad vozovkou. Kde by zasáhl do jiné silnice nebo do kolejí,
vyřízne se a hrana řezu dostane obrubník, takže se křižovatky nezalijí dlažbou."""
from collections import defaultdict

import mapbox_earcut as earcut
import numpy as np
import shapely
from shapely.geometry.polygon import orient

CURB = 0.13      # výška obrubníku nad vozovkou
STONE_W = 0.2    # šířka obrubního kamene
RAMP = 0.45      # zkosení vnější hrany do terénu
NEAR = 28.0      # chodník jen tam, kde je do tolika metrů dům
WIDTH = {"residential": 1.9, "unclassified": 1.6, "tertiary": 2.2, "secondary": 2.5, "primary": 2.5}
PAVE = (166, 160, 148, 1)      # alfa 1 = dlažba se spárami
STONE = (204, 202, 195, 255)
EDGE = (132, 126, 114, 255)


def sides(tags):
    """Na kterých stranách chodník je (+1 a -1 podle normály pruhu; OSM left = ve směru cesty vlevo)."""
    if tags.get("motorroad") == "yes":
        return ()
    value = tags.get("sidewalk", tags.get("sidewalk:both", ""))
    if value in ("no", "none"):
        return ()
    # y míří na jih, takže normála (-dy, dx) ukazuje doprava od směru cesty
    return {"left": (-1,), "right": (1,)}.get(value, (1, -1))


def normals(pts):
    d = np.gradient(pts, axis=0)
    d /= np.maximum(np.linalg.norm(d, axis=1), 1e-6)[:, None]
    return np.column_stack([-d[:, 1], d[:, 0]])


def seg_dist(p, a, b):
    d = b - a
    t = np.clip(np.dot(p - a, d) / max(np.dot(d, d), 1e-9), 0, 1)
    return float(np.hypot(*(p - a - t * d)))


class Tile:
    def __init__(self):
        self.p, self.n, self.uv, self.c, self.i = [], [], [], [], []
        self.count = 0

    def add(self, p, n, uv, color, idx):
        self.p.append(p)
        self.n.append(n)
        self.uv.append(uv)
        self.c.append(np.tile(color, (len(p), 1)) if np.ndim(color) == 1 else color)
        self.i.append(np.asarray(idx) + self.count)
        self.count += len(p)


def face(tile, pts, color, facing):
    """Čtyřúhelník (4×3) otočený lícem ve směru facing."""
    idx = np.array([0, 1, 2, 0, 2, 3])
    nr = np.cross(pts[2] - pts[0], pts[1] - pts[0])
    if np.dot(nr, facing) < 0:
        idx = np.array([0, 2, 1, 0, 3, 2])
    n = np.tile(np.asarray(facing, float) / max(np.linalg.norm(facing), 1e-6), (4, 1))
    tile.add(pts, n, pts[:, :2].copy(), color, idx)


def edges(tile, p, q, zp, zq, out, kind, lift):
    """Hrana chodníku od p do q; out = vodorovný směr ven z chodníku."""
    o = np.array([out[0], out[1], 0.0])
    top_p, top_q = zp + CURB, zq + CURB
    if kind == "curb":
        face(tile, np.array([[*p, top_p], [*q, top_q], [*q, zq - 0.03], [*p, zp - 0.03]]), STONE, o)
        pi, qi = p - out * STONE_W, q - out * STONE_W
        face(tile, np.array([[*p, top_p + .006], [*q, top_q + .006], [*qi, top_q + .006], [*pi, top_p + .006]]),
             STONE, (0, 0, 1))
    else:
        po, qo = p + out * RAMP, q + out * RAMP
        face(tile, np.array([[*p, top_p], [*q, top_q], [*qo, zq - lift - .06], [*po, zp - lift - .06]]),
             EDGE, (out[0] * .5, out[1] * .5, 1.0))


def strip(tiles, pts, z, inner, outer, away, seg, lift, tile_size):
    """Celé dílky chodníku naráz: dlažba, svislý obrubník, obrubní kámen a zkosená vnější hrana."""
    if not len(seg):
        return
    j = seg + 1
    zi, zj = z[seg], z[j]

    def p3(a, b, za, zb, zc, zd, c, d):
        return np.stack([np.column_stack([a, za]), np.column_stack([b, zb]),
                         np.column_stack([c, zc]), np.column_stack([d, zd])], axis=1)

    ti, tj = zi + CURB, zj + CURB
    top = p3(inner[seg], inner[j], ti, tj, tj, ti, outer[j], outer[seg])
    face_ = p3(inner[seg], inner[j], ti, tj, zj - .03, zi - .03, inner[j], inner[seg])
    stone = p3(inner[seg], inner[j], ti + .006, tj + .006, tj + .006, ti + .006,
               inner[j] + away[j] * STONE_W, inner[seg] + away[seg] * STONE_W)
    ramp = p3(outer[seg], outer[j], ti, tj, zj - lift - .06, zi - lift - .06,
              outer[j] + away[j] * RAMP, outer[seg] + away[seg] * RAMP)
    quads = np.concatenate([top, face_, stone, ramp])                     # (4n, 4, 3)
    n = len(seg)
    up = np.tile((0.0, 0.0, 1.0), (n, 1))
    toward = np.column_stack([-away[seg], np.zeros(n)])
    slope = np.column_stack([away[seg] * .45, np.full(n, .9)])
    normal = np.concatenate([up, toward, up, slope])                      # (4n, 3)
    color = np.concatenate([np.tile(c, (n * 4, 1)) for c in (PAVE, STONE, STONE, EDGE)])
    # líc každého čtyřúhelníku otočit ve směru jeho normály
    flip = np.einsum("ij,ij->i", np.cross(quads[:, 2] - quads[:, 0], quads[:, 1] - quads[:, 0]), normal) < 0
    order = np.where(flip[:, None], np.array([0, 2, 1, 0, 3, 2]), np.array([0, 1, 2, 0, 2, 3]))
    mid = (pts[seg] + pts[j]) / 2
    keys = np.floor(mid / tile_size).astype(int)
    keys4 = np.tile(keys, (4, 1))
    for key in np.unique(keys, axis=0):
        mine = np.flatnonzero((keys4 == key).all(axis=1))
        pos = quads[mine].reshape(-1, 3)
        idx = (order[mine] + 4 * np.arange(len(mine))[:, None]).ravel()
        tiles[tuple(int(v) for v in key)].add(pos, np.repeat(normal[mine], 4, axis=0), pos[:, :2].copy(),
                                             color[(mine[:, None] * 4 + np.arange(4)).ravel()], idx)


def build(roads, clip, rails, boxes, tile_size, vdt):
    """roads = [(body, výšky, polovina šířky, zdvih, strany, šířka chodníku)], clip = [(body, polovina šířky)],
    rails = [(body, polovina šířky)], boxes = [(x0, y0, x1, y1)] domů. Vrací {(tx, ty): [(v, idx)]}."""
    lines, radius = [], []
    for pts, half in list(clip) + list(rails):
        lines.append(np.stack([pts[:-1], pts[1:]], axis=1))
        radius.append(np.full(len(pts) - 1, half - 0.08))
    lines = shapely.linestrings(np.concatenate(lines))
    buffers = shapely.buffer(lines, np.concatenate(radius), quad_segs=3)
    block = shapely.STRtree(buffers)
    houses = shapely.STRtree(shapely.box(*np.array(boxes).T))

    tiles = defaultdict(Tile)
    total = cut = 0
    for pts, h, half, lift, which, width in roads:
        if len(pts) < 2:
            continue
        mids = shapely.points((pts[:-1] + pts[1:]) / 2)
        built = np.zeros(len(pts) - 1, bool)
        built[houses.query(mids, predicate="dwithin", distance=NEAR)[0]] = True
        if not built.any():
            continue
        nr = normals(pts)
        z = h + lift
        for side in which:
            inner, outer = pts + nr * side * half, pts + nr * side * (half + width)
            seg = np.flatnonzero(built)
            quads = np.stack([inner[seg], inner[seg + 1], outer[seg + 1], outer[seg]], axis=1)
            polys = shapely.polygons(quads)
            bad = ~shapely.is_valid(polys)
            if bad.any():
                polys[bad] = shapely.make_valid(polys[bad])
            qi, bi = block.query(polys, predicate="intersects")
            order = np.argsort(qi, kind="stable")
            qi, bi = qi[order], bi[order]
            first = np.searchsorted(qi, np.arange(len(seg) + 1))
            total += len(seg)
            # volné dílky (nic do nich nezasahuje) se postaví hromadně
            whole = np.ones(len(seg), bool)
            whole[qi] = False
            whole &= ~bad
            strip(tiles, pts, z, inner, outer, nr * side, seg[whole], lift, tile_size)
            for k in np.flatnonzero(~whole):
                i = seg[k]
                hits = bi[first[k]:first[k + 1]]
                a, b = pts[i], pts[i + 1]
                d = b - a
                dd = max(np.dot(d, d), 1e-9)
                tile = tiles[(int(((a[0] + b[0]) / 2) // tile_size), int(((a[1] + b[1]) / 2) // tile_size))]

                def height(p, i=i, a=a, d=d, dd=dd):
                    t = np.clip((p - a) @ d / dd, 0, 1)
                    return z[i] + t * (z[i + 1] - z[i])

                geom = polys[k]
                if len(hits):
                    geom = shapely.difference(geom, shapely.union_all(buffers[hits]))
                    cut += 1
                for part in shapely.get_parts(geom):
                    if part.geom_type != "Polygon" or part.area < 0.08:
                        continue
                    part = orient(part)
                    rings = [np.array(r.coords)[:-1] for r in (part.exterior, *part.interiors)]
                    xy = np.concatenate(rings)
                    ends = np.cumsum([len(r) for r in rings]).astype(np.uint32)
                    idx = earcut.triangulate_float64(xy, ends).astype(np.int64).reshape(-1, 3)
                    if not len(idx):
                        continue
                    p3 = np.column_stack([xy, height(xy) + CURB])
                    nz = np.cross(p3[idx[:, 2]] - p3[idx[:, 0]], p3[idx[:, 1]] - p3[idx[:, 0]])[:, 2]
                    idx[nz < 0] = idx[nz < 0][:, [0, 2, 1]]
                    tile.add(p3, np.tile((0.0, 0.0, 1.0), (len(xy), 1)), xy.copy(), PAVE, idx.ravel())
                    for ring in rings:
                        for p, q in zip(ring, np.roll(ring, -1, axis=0)):
                            e = q - p
                            length = float(np.hypot(*e))
                            if length < 0.05:
                                continue
                            # hrany sdílené se sousedním dílkem pruhu se nekreslí
                            if any(seg_dist(p, s0, s1) < .02 and seg_dist(q, s0, s1) < .02
                                   for s0, s1 in ((inner[i], outer[i]), (inner[i + 1], outer[i + 1]))):
                                continue
                            kind = "ramp" if (seg_dist(p, outer[i], outer[i + 1]) < .02 and
                                              seg_dist(q, outer[i], outer[i + 1]) < .02) else "curb"
                            out = np.array([e[1], -e[0]]) / length
                            edges(tile, p, q, height(p), height(q), out, kind, lift)
    result = {}
    for key, t in tiles.items():
        if not t.count:
            continue
        v = np.zeros(t.count, vdt)
        p = np.concatenate(t.p)
        p[:, 0] -= key[0] * tile_size
        p[:, 1] -= key[1] * tile_size
        v["p"] = p
        v["n"][:, :3] = np.clip(np.rint(np.concatenate(t.n) * 127), -127, 127).astype(np.int8)
        uv = np.concatenate(t.uv)
        uv[:, 0] -= key[0] * tile_size
        uv[:, 1] -= key[1] * tile_size
        v["uv"] = uv
        v["c"] = np.concatenate(t.c)
        result[key] = [(v, np.concatenate(t.i).astype(np.uint32))]
    print(f"  chodníky: {total} dílků, z toho {cut} oříznutých, v {len(result)} dlaždicích", flush=True)
    return result
