"""Tramvajová kolej, která vypadá jako kolej: lože, dvě kolejnice s boky a žlábkem, mimo silnici pražce a štěrk."""
from collections import defaultdict

import numpy as np
import shapely

BED, TOP, SLEEPER = 0.262, 0.318, 0.274   # výšky nad osou koleje (povrch silnice bývá 0,23 m)
GAUGE = 0.7175
STEEL = (176, 176, 182, 255)
RUST = (96, 70, 54, 255)
GROOVE = (26, 26, 28, 255)
PAVED = (112, 108, 102, 1)     # kolej v ulici: dlážděný pás
GRAVEL = (124, 110, 96, 255)   # kolej mimo silnici: štěrk
WOOD = (78, 62, 50, 255)
UP = np.array((0.0, 0.0, 1.0))


class Mesh:
    def __init__(self):
        self.q, self.n, self.c = [], [], []

    def add(self, quads, normal, color):
        """quads (N, 4, 3), normal (N, 3) nebo (3,), color rgba nebo (N, 4)."""
        n = len(quads)
        self.q.append(quads)
        self.n.append(np.broadcast_to(normal, (n, 3)))
        self.c.append(np.broadcast_to(color, (n, 4)))


def band(a, b, na, nb, za, zb, lo, hi):
    """Vodorovný pruh mezi bočními odstupy lo a hi od osy."""
    return np.stack([np.column_stack([a + na * lo, za]), np.column_stack([b + nb * lo, zb]),
                     np.column_stack([b + nb * hi, zb]), np.column_stack([a + na * hi, za])], axis=1)


def wall(a, b, na, nb, za, zb, off, low, high):
    """Svislá stěna v bočním odstupu off."""
    p, q = a + na * off, b + nb * off
    return np.stack([np.column_stack([p, za + high]), np.column_stack([q, zb + high]),
                     np.column_stack([q, zb + low]), np.column_stack([p, za + low])], axis=1)


def build(tracks, roads, tile_size, vdt):
    """tracks = [(body Nx2, výšky N)], roads = [(body, polovina šířky)]. Vrací {(tx, ty): [(v, idx)]}."""
    lines, radius = [], []
    for pts, half in roads:
        lines.append(np.stack([pts[:-1], pts[1:]], axis=1))
        radius.append(np.full(len(pts) - 1, half))
    street = shapely.STRtree(shapely.buffer(shapely.linestrings(np.concatenate(lines)), np.concatenate(radius), quad_segs=2))

    tiles = defaultdict(Mesh)
    for pts, h in tracks:
        keep = np.r_[True, np.hypot(*np.diff(pts, axis=0).T) > 0.02]
        pts, h = pts[keep], h[keep]
        if len(pts) < 2:
            continue
        d = np.gradient(pts, axis=0)
        d /= np.maximum(np.linalg.norm(d, axis=1), 1e-6)[:, None]
        nr = np.column_stack([-d[:, 1], d[:, 0]])
        a, b, na, nb, za, zb = pts[:-1], pts[1:], nr[:-1], nr[1:], h[:-1], h[1:]
        mid = (a + b) / 2
        on = np.zeros(len(a), bool)
        on[street.query(shapely.points(mid), predicate="within")[0]] = True
        keys = np.floor(mid / tile_size).astype(int)

        # pražce: po 0,65 m délky, jen mimo silnici
        length = np.hypot(*(b - a).T)
        s = np.r_[0, np.cumsum(length)]
        at = np.arange(0.3, s[-1], 0.65)
        seg = np.clip(np.searchsorted(s, at, side="right") - 1, 0, len(a) - 1)
        at, seg = at[~on[seg]], seg[~on[seg]]

        for key in np.unique(keys, axis=0):
            m = (keys == key).all(axis=1)
            mesh = tiles[tuple(int(v) for v in key)]
            args = lambda sel: (a[sel], b[sel], na[sel], nb[sel], za[sel], zb[sel])
            for sel, color in ((m & on, PAVED), (m & ~on, GRAVEL)):
                if sel.any():
                    A, B, NA, NB, ZA, ZB = args(sel)
                    mesh.add(band(A, B, NA, NB, ZA + BED, ZB + BED, -1.2, 1.2), UP, color)
            A, B, NA, NB, ZA, ZB = args(m)
            side = np.column_stack([NA, np.zeros(len(NA))])
            for off, inward in ((-GAUGE, 1), (GAUGE, -1)):
                mesh.add(band(A, B, NA, NB, ZA + TOP, ZB + TOP, off - .05, off + .05), UP, STEEL)
                mesh.add(wall(A, B, NA, NB, ZA, ZB, off - .05, BED, TOP), -side, RUST)
                mesh.add(wall(A, B, NA, NB, ZA, ZB, off + .05, BED, TOP), side, RUST)
                g = off + inward * .085
                mesh.add(band(A, B, NA, NB, ZA + BED + .004, ZB + BED + .004, g - .03, g + .03), UP, GROOVE)
            mine = m[seg]
            if mine.any():
                i, t = seg[mine], (at[mine] - s[seg[mine]]) / length[seg[mine]]
                c = a[i] + (b[i] - a[i]) * t[:, None]
                z = za[i] + (zb[i] - za[i]) * t + SLEEPER
                along = (b[i] - a[i]) / length[i][:, None]
                across = np.column_stack([-along[:, 1], along[:, 0]])
                corners = [c + along * u + across * v for u, v in ((-.13, -1.15), (.13, -1.15), (.13, 1.15), (-.13, 1.15))]
                mesh.add(np.stack([np.column_stack([p, z]) for p in corners], axis=1), UP, WOOD)

    result = {}
    for key, mesh in tiles.items():
        quads, normal, color = np.concatenate(mesh.q), np.concatenate(mesh.n), np.concatenate(mesh.c)
        n = len(quads)
        flip = np.einsum("ij,ij->i", np.cross(quads[:, 2] - quads[:, 0], quads[:, 1] - quads[:, 0]), normal) < 0
        order = np.where(flip[:, None], np.array([0, 2, 1, 0, 3, 2]), np.array([0, 1, 2, 0, 2, 3]))
        v = np.zeros(n * 4, vdt)
        p = quads.reshape(-1, 3).copy()
        p[:, 0] -= key[0] * tile_size
        p[:, 1] -= key[1] * tile_size
        v["p"] = p
        v["n"][:, :3] = np.repeat(np.rint(normal * 127), 4, axis=0).astype(np.int8)
        v["uv"] = p[:, :2]
        v["c"] = np.repeat(color, 4, axis=0)
        result[key] = [(v, (order + 4 * np.arange(n)[:, None]).ravel().astype(np.uint32))]
    print(f"  tramvajová kolej v {len(result)} dlaždicích", flush=True)
    return result
