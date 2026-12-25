"""Trojúhelníková síť a drobná geometrie pro auta. Souřadnice v metrech: x dopředu, y doleva, z nahoru."""
import math

import numpy as np
import shapely
from shapely.geometry import Polygon, box


def rect(x0, x1, y0, y1, r=0.0):
    b = box(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
    return zaobli(b, r) if r else b


def poly(*pts, r=0.0):
    p = Polygon(pts)
    if not p.is_valid:
        p = p.buffer(0)
    return zaobli(p, r) if r else p


def zaobli(p, r, q=3):
    """Zaoblí rohy o poloměru r (díl musí být aspoň 2r široký)."""
    a = p.buffer(-r, join_style="mitre").buffer(r, quad_segs=q)
    return a if not a.is_empty else p


def elipsa(cx, cy, rx, ry=None, n=16):
    ry = rx if ry is None else ry
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return Polygon(np.c_[cx + rx * np.cos(a), cy + ry * np.sin(a)])


def casti(g):
    """Všechny plošné díly geometrie."""
    if g.is_empty:
        return
    if g.geom_type == "Polygon":
        if g.area > 1e-7:
            yield g
    elif hasattr(g, "geoms"):
        for h in g.geoms:
            yield from casti(h)


def trojuhelniky(g):
    for p in casti(g):
        for t in shapely.constrained_delaunay_triangles(p).geoms:
            yield np.array(t.exterior.coords)[:3]


def unit(v):
    return v / max(np.linalg.norm(v), 1e-12)


class Mesh:
    def __init__(s):
        s.v, s.n, s.f, s.m = [], [], [], []

    def tri(s, a, b, c, mat, na=None, nb=None, nc=None):
        q = np.cross(np.subtract(b, a), np.subtract(c, a))
        if np.linalg.norm(q) < 1e-10:
            return
        if na is None:
            na = nb = nc = unit(q)
        elif np.dot(q, np.add(np.add(na, nb), nc)) < 0:      # pořadí vrcholů podle normál
            b, c, nb, nc = c, b, nc, nb
        i = len(s.v)
        s.v += [np.asarray(a, float), np.asarray(b, float), np.asarray(c, float)]
        s.n += [np.asarray(na, float), np.asarray(nb, float), np.asarray(nc, float)]
        s.f.append((i, i + 1, i + 2))
        s.m.append(mat)

    def quad(s, a, b, c, d, mat, n=None):
        """Čtyřúhelník; n = vnější směr (jinak z pořadí vrcholů)."""
        if n is None:
            s.tri(a, b, c, mat)
            s.tri(a, c, d, mat)
        else:
            n = unit(np.asarray(n, float))
            s.tri(a, b, c, mat, n, n, n)
            s.tri(a, c, d, mat, n, n, n)

    def box(s, x0, x1, y0, y1, z0, z1, mat, c=0.0):
        """Kvádr se sraženými hranami c (v obrysu z boku)."""
        s.slab(rect(x0, x1, z0, z1, c), y0, y1, mat)

    def slab(s, p, y0, y1, mat):
        """Obrys (x,z) vytažený v ose y."""
        y0, y1 = min(y0, y1), max(y0, y1)
        for q in casti(p):
            r = np.array(shapely.geometry.polygon.orient(q, 1).exterior.coords)[:-1]
            for a, b in zip(r, np.roll(r, -1, 0)):
                e = b - a
                n = (e[1], 0, -e[0])
                s.quad((a[0], y0, a[1]), (b[0], y0, b[1]), (b[0], y1, b[1]), (a[0], y1, a[1]), mat, n)
            for t in trojuhelniky(q):
                for y, sg in ((y0, -1), (y1, 1)):
                    n = np.array((0.0, sg, 0.0))
                    s.tri(*[(x, y, z) for x, z in t], mat, n, n, n)

    def tube(s, pts, r, mat, seg=8, closed=False):
        pts = np.asarray(pts, float)
        n = len(pts)
        if closed:
            T = np.roll(pts, -1, 0) - np.roll(pts, 1, 0)
        else:
            T = np.gradient(pts, axis=0)
        T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
        up = np.array([0, 0, 1.0]) if abs(T[0][2]) < 0.9 else np.array([1.0, 0, 0])
        a = np.linspace(0, 2 * math.pi, seg, endpoint=False)
        rows, nrm = [], []
        for p, t in zip(pts, T):
            u = unit(np.cross(up, t))
            w = np.cross(t, u)
            up = w
            d = np.outer(np.cos(a), u) + np.outer(np.sin(a), w)
            rows.append(p + r * d)
            nrm.append(d)
        for i in range(n if closed else n - 1):
            k = (i + 1) % n
            for j in range(seg):
                m = (j + 1) % seg
                s.tri(rows[i][j], rows[k][j], rows[k][m], mat, nrm[i][j], nrm[k][j], nrm[k][m])
                s.tri(rows[i][j], rows[k][m], rows[i][m], mat, nrm[i][j], nrm[k][m], nrm[i][m])
        if not closed:
            for k, sg in ((0, -1), (n - 1, 1)):
                nn = T[k] * sg
                for j in range(seg):
                    s.tri(pts[k], rows[k][j], rows[k][(j + 1) % seg], mat, nn, nn, nn)

    def lathe(s, profil, mat, seg=24, stred=(0, 0, 0)):
        """Rotace profilu [(r, y)] kolem osy y procházející bodem stred."""
        cx, cy, cz = stred
        a = np.linspace(0, 2 * math.pi, seg + 1)
        for (r0, y0), (r1, y1) in zip(profil[:-1], profil[1:]):
            L = math.hypot(r1 - r0, y1 - y0) or 1
            nr, ny = (y1 - y0) / L, -(r1 - r0) / L
            for i in range(seg):
                t0, t1 = a[i], a[i + 1]
                P = [np.array((cx + r * math.cos(t), cy + y, cz + r * math.sin(t))) for r, y, t in
                     ((r0, y0, t0), (r1, y1, t0), (r1, y1, t1), (r0, y0, t1))]
                N = [np.array((nr * math.cos(t), ny, nr * math.sin(t))) for t in (t0, t0, t1, t1)]
                if r0 > 1e-6:
                    s.tri(P[0], P[1], P[3], mat, N[0], N[1], N[3])
                if r1 > 1e-6:
                    s.tri(P[1], P[2], P[3], mat, N[1], N[2], N[3])

    def add(s, o, posun=(0, 0, 0), otoc_z=False):
        """Přidá jinou síť (volitelně otočenou o 180° kolem svislé osy)."""
        k = np.array((-1.0, -1.0, 1.0)) if otoc_z else np.ones(3)
        i0 = len(s.v)
        s.v += [v * k + posun for v in o.v]
        s.n += [n * k for n in o.n]
        s.f += [(a + i0, b + i0, c + i0) for a, b, c in o.f]
        s.m += o.m
