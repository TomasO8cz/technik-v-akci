"""Stavba vozů DPMB: 2D vektorová kresba (bok, čelo) promítnutá na 3D plášť.

Souřadnice ve zdrojových popisech: metry, x od zádi vozu dopředu, y doleva, z od země
(u tramvají od temene kolejnice). Export: cm, Z nahoru, předek +X, počátek pod středem článku.
"""
import contextlib
import math
import numpy as np
import shapely
from shapely import affinity
from shapely.geometry import Polygon, LineString, Point, box
from shapely.ops import unary_union, polygonize
from scipy.interpolate import PchipInterpolator

HOLE = "-"
# sRGB barva, drsnost, kov, svítivost
MATERIALY = {
    "cervena": ("#d3221a", 0.32, 0.0, 0.0),
    "bila": ("#f1f1ee", 0.32, 0.0, 0.0),
    "cerna": ("#1d1c1b", 0.30, 0.0, 0.0),
    "tmavoseda": ("#4a4746", 0.38, 0.0, 0.0),
    "svetleseda": ("#cdcecd", 0.40, 0.0, 0.0),
    "seda": ("#a9a9a8", 0.45, 0.0, 0.0),
    "sklo": ("#2c3a40", 0.05, 0.0, 0.0),
    "podvozek": ("#262524", 0.85, 0.0, 0.0),
    "kov": ("#b9bbbd", 0.35, 0.7, 0.0),
    "mech": ("#6f7072", 0.75, 0.0, 0.0),
    "zluta": ("#f0b400", 0.40, 0.0, 0.0),
    "oranzova": ("#f07a12", 0.30, 0.0, 0.0),
    "svetla_predni": ("#f4f8ff", 0.12, 0.0, 1.5),
    "svetla_zadni": ("#c4100c", 0.15, 0.0, 0.8),
    "displej": ("#0c0f0d", 0.15, 0.0, 0.0),
    # interiér
    "int_stena": ("#d3d6d6", 0.55, 0.0, 0.0),
    "int_strop": ("#e9eaea", 0.60, 0.0, 0.0),
    "int_podlaha": ("#4c5055", 0.80, 0.0, 0.0),
    "int_tmava": ("#2b2d30", 0.60, 0.0, 0.0),
    "int_svetlo": ("#fbfaf2", 0.30, 0.0, 1.2),
    "sedak": ("#b3202a", 0.90, 0.0, 0.0),
    "sedak2": ("#2f4a6e", 0.90, 0.0, 0.0),
    "sedak3": ("#6d5a5c", 0.90, 0.0, 0.0),
    "sed_skorepina": ("#596168", 0.45, 0.0, 0.0),
    "tyc": ("#c3c6c8", 0.30, 0.8, 0.0),
    "obrazovka": ("#2f6fb0", 0.20, 0.0, 1.0),
}


# ---------- 2D pomůcky ----------
def rect(x0, x1, z0, z1, r=0.0):
    b = box(min(x0, x1), min(z0, z1), max(x0, x1), max(z0, z1))
    return rnd(b, r) if r else b


def poly(*pts, r=0.0):
    p = Polygon(pts)
    if not p.is_valid:
        p = p.buffer(0)
    return rnd(p, r) if r else p


def rnd(p, r, q=4):
    """Zaoblí vypuklé i vyduté rohy."""
    a = p.buffer(-r, join_style="mitre").buffer(r, quad_segs=q)
    return a.buffer(r, join_style="mitre").buffer(-r, quad_segs=q) if len(p.exterior.coords) > 5 else a


def ell(cx, cz, rx, rz=None, n=16):
    rz = rx if rz is None else rz
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return Polygon(np.c_[cx + rx * np.cos(a), cz + rz * np.sin(a)])


def line(pts, w):
    return LineString(pts).buffer(w / 2, cap_style="flat", join_style="mitre")


def sm(pts, n=8):
    """Hladká křivka body (monotónní, bez překmitů)."""
    p = np.asarray(pts, float)
    t = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    tt = np.unique(np.r_[np.concatenate([np.linspace(a, b, n, endpoint=False) for a, b in zip(t[:-1], t[1:])]), t[-1]])
    return np.c_[PchipInterpolator(t, p[:, 0])(tt), PchipInterpolator(t, p[:, 1])(tt)]


def simp(p, tol=0.0015):
    """Zahodí body na přímkách, aby plášť neměl zbytečné trojúhelníky."""
    return np.array(LineString(p).simplify(tol).coords)


def text(s, h, x=0.0, z=0.0, anchor="c"):
    from matplotlib.textpath import TextPath
    from matplotlib.font_manager import FontProperties
    tp = TextPath((0, 0), s, size=100, prop=FontProperties(family="DejaVu Sans", weight="bold"))
    rings = [Polygon(r) for r in tp.to_polygons(closed_only=True) if len(r) > 3]
    out = None
    for r in rings:
        r = r.buffer(0)
        out = r if out is None else out.symmetric_difference(r)
    b = out.bounds
    k = h / 72.9
    out = affinity.translate(out, -b[0] if anchor == "l" else -(b[0] + b[2]) / 2, 0)
    out = affinity.scale(out, k, k, origin=(0, 0)).simplify(h * 0.02)
    return affinity.translate(out, x, z)


# ---------- síť ----------
class Mesh:
    """Síť. Každý trojúhelník patří do skupiny (kar, sklo, dv0…, kolo, podvozek, mech, valec, celo, dal, int).
    Skupiny s "+" jsou jen v rozloženém modelu zblízka, ostatní tvoří dosavadní model z jednoho kusu."""
    def __init__(s):
        s.v, s.f, s.m, s.n, s.t = [], [], [], [], []
        s.sk = "kar"
        s.plaste, s.kola, s.podvozky, s.podbehy, s.klouby, s.capy, s.kridla = [], [], [], [], [], [], []
        s.zdroj = None

    @contextlib.contextmanager
    def skup(s, t):
        old, s.sk = s.sk, t
        try:
            yield s
        finally:
            s.sk = old

    def cast(s, f):
        """Nová síť jen ze skupin, pro které platí f(skupina)."""
        K = Mesh()
        for (a, b, c), m, t in zip(s.f, s.m, s.t):
            if f(t):
                i = len(K.v)
                K.v += [s.v[a], s.v[b], s.v[c]]; K.n += [s.n[a], s.n[b], s.n[c]]
                K.f.append((i, i + 1, i + 2)); K.m.append(m); K.t.append(t)
        return K

    def tri(s, a, b, c, mat, na=None, nb=None, nc=None):
        i = len(s.v)
        s.t.append(s.sk)
        s.v += [a, b, c]
        s.f.append((i, i + 1, i + 2))
        s.m.append(mat)
        if na is None:
            q = np.cross(np.subtract(b, a), np.subtract(c, a))
            L = np.linalg.norm(q)
            q = q / L if L > 1e-12 else np.array([0, 0, 1.0])
            na = nb = nc = q
        else:
            q = np.cross(np.subtract(b, a), np.subtract(c, a))
            if np.dot(q, np.add(np.add(na, nb), nc)) < 0:      # natočení podle normál
                s.v[i + 1], s.v[i + 2] = c, b
                nb, nc = nc, nb
        s.n += [na, nb, nc]

    def quad(s, a, b, c, d, mat, n=None):
        n = n or (None,) * 4
        s.tri(a, b, c, mat, n[0], n[1], n[2])
        s.tri(a, c, d, mat, n[0], n[2], n[3])

    def grid(s, P, mat, N=None, flip=False, closed_u=False, closed_v=False, skip=None):
        """P[i][j] body mřížky; N normály (None = hladké podle mřížky)."""
        P = np.asarray(P, float)
        nu, nv = P.shape[:2]
        if N is None:
            du = np.roll(P, -1, 0) - np.roll(P, 1, 0)
            dv = np.roll(P, -1, 1) - np.roll(P, 1, 1)
            if not closed_u:
                du[0], du[-1] = P[1] - P[0], P[-1] - P[-2]
            if not closed_v:
                dv[:, 0], dv[:, -1] = P[:, 1] - P[:, 0], P[:, -1] - P[:, -2]
            N = np.cross(du, dv)
            N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-9)
        if flip:
            N = -N
        for i in range(nu if closed_u else nu - 1):
            for j in range(nv if closed_v else nv - 1):
                i2, j2 = (i + 1) % nu, (j + 1) % nv
                ids = [(i, j), (i2, j), (i2, j2), (i, j2)]
                if flip:
                    ids = ids[::-1]
                s.quad(*[P[a] for a in ids], mat, [N[a] for a in ids])

    # --- tělesa ---
    def box(s, x0, x1, y0, y1, z0, z1, mat, c=0.0):
        """Kvádr se sraženými hranami c."""
        s.slab(rect(x0, x1, z0, z1), y0, y1, mat, c)

    def slab(s, p, y0, y1, mat, c=0.0, matside=None):
        """Obrys (x,z) vytažený v ose y; hrany po obvodu sražené o c."""
        ring = np.array(shapely.geometry.polygon.orient(p, 1).exterior.coords)[:-1]
        n = len(ring)
        e = np.roll(ring, -1, 0) - ring
        e /= np.maximum(np.linalg.norm(e, axis=1, keepdims=True), 1e-9)
        nn = np.c_[e[:, 1], -e[:, 0]]
        pn = np.roll(nn, 1, 0)
        mit = nn + pn
        mit /= np.maximum((mit * nn).sum(1, keepdims=True), 0.35)
        inn = ring - mit * c
        lay = [(inn, y0), (ring, y0 + c), (ring, y1 - c), (inn, y1)] if c else [(ring, y0), (ring, y1)]
        for (a, ya), (b, yb) in zip(lay[:-1], lay[1:]):
            for i in range(n):
                j = (i + 1) % n
                s.quad((a[i][0], ya, a[i][1]), (b[i][0], yb, b[i][1]), (b[j][0], yb, b[j][1]), (a[j][0], ya, a[j][1]),
                       matside or mat)
        q = Polygon(lay[0][0])
        for t in shapely.constrained_delaunay_triangles(q.buffer(0)).geoms:
            t = np.array(shapely.geometry.polygon.orient(t, 1).exterior.coords)[:3]
            s.tri(*[(x, y0, z) for x, z in t], mat)
            s.tri(*[(x, y1, z) for x, z in t[::-1]], mat)

    def tube(s, pts, r, mat, seg=8, cap=True):
        pts = np.asarray(pts, float)
        r = np.broadcast_to(np.asarray(r, float), (len(pts),))
        T = np.gradient(pts, axis=0)
        T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
        up = np.array([0, 0, 1.0]) if abs(T[0][2]) < 0.9 else np.array([1.0, 0, 0])
        rows, nr = [], []
        a = np.linspace(0, 2 * math.pi, seg, endpoint=False)
        for p, t, rr in zip(pts, T, r):
            u = np.cross(up, t); u /= np.linalg.norm(u)
            w = np.cross(t, u)
            up = w
            d = np.outer(np.cos(a), u) + np.outer(np.sin(a), w)
            rows.append(p + rr * d); nr.append(d)
        s.grid(np.array(rows), mat, np.array(nr), closed_v=True, flip=False)
        if cap:
            for k, sg in ((0, -1), (-1, 1)):
                c = pts[k]
                for i in range(seg):
                    p, q = rows[k][i], rows[k][(i + 1) % seg]
                    n = T[k] * sg
                    s.tri(c, p, q, mat, n, n, n)

    def lathe(s, prof, cx, cz, mat, seg=28, sgn=1, y=0.0, sharp=True):
        """Rotace profilu [(r, y)] kolem osy y."""
        a = np.linspace(0, 2 * math.pi, seg, endpoint=False)
        for (r0, y0), (r1, y1) in zip(prof[:-1], prof[1:]):
            L = math.hypot(r1 - r0, y1 - y0) or 1
            nr, ny = (y1 - y0) / L, -(r1 - r0) / L
            for i in range(seg):
                j = (i + 1) % seg
                P = [(cx + r * math.cos(t), y + sgn * yy, cz + r * math.sin(t)) for r, yy, t in
                     ((r0, y0, a[i]), (r1, y1, a[i]), (r1, y1, a[j]), (r0, y0, a[j]))]
                N = [np.array((nr * math.cos(t), sgn * ny, nr * math.sin(t))) for t in (a[i], a[i], a[j], a[j])]
                if r0 < 1e-6:
                    s.tri(P[0], P[1], P[2], mat, N[0], N[1], N[2])
                elif r1 < 1e-6:
                    s.tri(P[0], P[1], P[3], mat, N[0], N[1], N[3])
                else:
                    s.quad(*P, mat, N)

    def disc_poly(s, p, y, sgn, mat):
        """Plochý obrazec (x,z) v rovině y, viditelný ze směru sgn."""
        for g in (p.geoms if hasattr(p, "geoms") else [p]):
            for t in shapely.constrained_delaunay_triangles(g).geoms:
                t = np.array(shapely.geometry.polygon.orient(t, 1).exterior.coords)[:3]
                n = np.array((0, float(sgn), 0))
                s.tri(*[(x, y, z) for x, z in (t if sgn < 0 else t[::-1])], mat, n, n, n)

    def flat(s, p, z, up, mat):
        """Vodorovná plocha (x,y)."""
        zf = z if callable(z) else (lambda x: z)
        for g in (p.geoms if hasattr(p, "geoms") else [p]):
            if g.is_empty or g.geom_type != "Polygon":
                continue
            for t in shapely.constrained_delaunay_triangles(g).geoms:
                t = np.array(shapely.geometry.polygon.orient(t, 1).exterior.coords)[:3]
                n = np.array((0, 0, 1.0 if up else -1.0))
                s.tri(*[(x, y, zf(x)) for x, y in (t if up else t[::-1])], mat, n, n, n)


def polygony(g):
    """Všechny neprázdné polygony v geometrii."""
    if g is None or g.is_empty:
        return []
    return [p for q in (g.geoms if hasattr(g, "geoms") else [g]) for p in ([q] if q.geom_type == "Polygon" else polygony(q) if hasattr(q, "geoms") else [])]


# ---------- plášť ----------
class Shell:
    """Plášť článku: půdorys (zaoblená čela) x svislý profil boku a čel."""

    def __init__(s, x0, x1, w, side, ze, front=None, rear=None, nseg=9):
        s.x0, s.x1, s.w, s.ze = x0, x1, w, ze
        side = np.asarray(side, float)               # (vtažení, z) zdola nahoru
        v = side[:, 1].copy()
        up = side[:, 1] > ze - 1e-9
        k0 = int(np.argmax(up))
        seg = np.hypot(*np.diff(side, axis=0).T)
        for i in range(k0 + 1, len(side)):
            v[i] = v[i - 1] + seg[i - 1]
        s.sv, s.si, s.sz = v, side[:, 0], side[:, 1]
        s.v0, s.V = v[0], v[-1]
        s.cab = {}
        hs, px, py = [0.0], [x1], [0.0]
        if front:
            s.cab["f"] = s._cab(front)
            pl = s.cab["f"]["plan"]
            hs = np.r_[0, np.cumsum(np.hypot(*np.diff(pl, axis=0).T))]
            px, py = x1 - pl[:, 0], pl[:, 1]
        else:
            py = [w]
        hs, px, py = list(hs), list(px), list(py)
        s.hf = hs[-1]
        if rear:
            s.cab["r"] = s._cab(rear)
            pl = s.cab["r"]["plan"][::-1]
            xs, ys = x0 + pl[:, 0], pl[:, 1]
            hs.append(hs[-1] + px[-1] - xs[0]); px.append(xs[0]); py.append(ys[0])
            s.hr = hs[-1]
            for a, b in zip(xs[1:], ys[1:]):
                hs.append(hs[-1] + math.hypot(a - px[-1], b - py[-1])); px.append(a); py.append(b)
        else:
            hs.append(hs[-1] + px[-1] - x0); px.append(x0); py.append(w)
            s.hr = hs[-1]
        s.h, s.px, s.py = map(np.array, (hs, px, py))
        s.U = s.h[-1]
        s.layers = []
        s.kridla = []                                # (strana, obrys (h, v), údaje) křídel dveří
        # jemná tabulka pro inverzi
        s.hh = np.unique(np.r_[s.h, np.linspace(0, s.U, 1500)])
        s.pxx = np.interp(s.hh, s.h, s.px)
        s.pyy = np.interp(s.hh, s.h, s.py)

    def _cab(s, c):
        pr = np.asarray(c["prof"], float)
        v = pr[:, 1].copy()
        k0 = int(np.argmax(pr[:, 1] > s.ze - 1e-9))
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(pr[k0:], axis=0).T))]
        v[k0:] = s.ze + L / L[-1] * (s.V - s.ze)
        return dict(plan=np.asarray(c["plan"], float), v=v, i=pr[:, 0], z=pr[:, 1], D=c["D"])

    def _w(s, key, px):
        if key not in s.cab:
            return np.zeros_like(px)
        d = (s.x1 - px) if key == "f" else (px - s.x0)
        t = np.clip(d / s.cab[key]["D"], 0, 1)
        return 1 - t * t * (3 - 2 * t)

    def pos(s, h, v, side=1):
        h, v = np.asarray(h, float), np.asarray(v, float)
        px, py = np.interp(h, s.h, s.px), np.interp(h, s.h, s.py)
        z = np.interp(v, s.sv, s.sz)
        x = px.copy()
        for k, sg in (("f", -1), ("r", 1)):
            if k in s.cab:
                c = s.cab[k]
                W = s._w(k, px)
                x = x + sg * W * np.interp(v, c["v"], c["i"])
                z = z * (1 - W) + W * np.interp(v, c["v"], c["z"])
        y = py * (1 - np.interp(v, s.sv, s.si) / s.w)
        return np.stack([x, y * side, z], -1)

    def nor(s, h, v, side=1):
        e = 0.004
        h, v = np.asarray(h, float), np.asarray(v, float)
        # v ose souměrnosti je dh přes nos hladké: zrcadlení
        def P(a, b):
            q = s.pos(np.abs(a), b)
            q[..., 1] *= np.where(a < 0, -1, 1)
            over = a > s.U
            if np.any(over) and "r" in s.cab:
                q2 = s.pos(2 * s.U - a, b); q2[..., 1] *= -1
                q = np.where(over[..., None], q2, q)
            return q
        lo = h - e if "f" in s.cab else np.maximum(h - e, 0)
        hi = h + e if "r" in s.cab else np.minimum(h + e, s.U)
        du = P(hi, v) - P(lo, v)
        dv = P(h, np.minimum(v + e, s.V)) - P(h, np.maximum(v - e, s.v0))
        n = np.cross(du, dv)
        n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)
        # ven: směr y kladný / od středu
        n = -n if s._flip() else n
        n[..., 1] *= side
        return n

    def _flip(s):
        if not hasattr(s, "_fl"):
            hm = (s.hf + s.hr) / 2
            vm = (s.v0 + s.ze) / 2
            du = s.pos(hm + .01, vm) - s.pos(hm - .01, vm)
            dv = s.pos(hm, vm + .01) - s.pos(hm, vm - .01)
            s._fl = np.cross(du, dv)[1] < 0
        return s._fl

    # --- převod kresby na (h, v) ---
    def _v_side(s, z):
        return np.interp(z, s.sz, s.sv)

    def _h_side(s, x, v):
        out = np.empty(len(x))
        wf, wr = s._w("f", s.pxx), s._w("r", s.pxx)
        for i, (a, b) in enumerate(zip(x, v)):
            X = s.pxx.copy()
            if "f" in s.cab:
                X = X - wf * np.interp(b, s.cab["f"]["v"], s.cab["f"]["i"])
            if "r" in s.cab:
                X = X + wr * np.interp(b, s.cab["r"]["v"], s.cab["r"]["i"])
            out[i] = np.interp(-a, -X, s.hh)
        return out

    def _inv_side(s, x, z):
        v = s._v_side(z)
        vg = np.unique(np.r_[s.sv, *[c["v"] for c in s.cab.values()]])
        zs = np.interp(vg, s.sv, s.sz)
        for _ in range(1 if not s.cab or z.max() <= s.ze + 1e-9 else 12):
            h = s._h_side(x, v)
            if z.max() <= s.ze + 1e-9:
                break
            px = np.interp(h, s.h, s.px)
            for i in range(len(x)):
                zz = zs
                for k in s.cab:
                    W = s._w(k, px[i:i + 1])[0]
                    if W > 0:
                        zz = zz * (1 - W) + W * np.interp(vg, s.cab[k]["v"], s.cab[k]["z"])
                zz = np.maximum.accumulate(zz)
                n = .5 * v[i] + .5 * np.interp(z[i], zz + np.arange(len(zz)) * 1e-7, vg)
                v[i] = n if _ < 10 else np.interp(z[i], zz + np.arange(len(zz)) * 1e-7, vg)
        return s._h_side(x, v), v

    def _map(s, g, fn, dens):
        parts = []
        for p in (g.geoms if hasattr(g, "geoms") else [g]):
            if p.geom_type != "Polygon" or p.is_empty:
                continue
            if dens:
                p = p.segmentize(dens)
            f = lambda r: fn(np.array(r.coords))
            q = Polygon(f(p.exterior), [f(i) for i in p.interiors])
            parts.append(q if q.is_valid else q.buffer(0))
        return unary_union(parts)

    def side(s, g, mat, depth=0.0, on="LR"):
        """Kresba boku v (x, z). on: L/R/LR."""
        q = s.mapuj(g)
        for k in on:
            s.layers.append((1 if k == "L" else -1, q, mat, depth))
        return s

    def kridlo(s, x0, x1, z0, z1, on, **k):
        """Křídlo dveří: část boku, která bude v rozloženém modelu samostatný díl."""
        q = s.mapuj(rect(x0, x1, z0, z1))
        for a in on:
            s.kridla.append((1 if a == "L" else -1, q, dict(x0=x0, x1=x1, z0=z0, z1=z1, strana=a, **k)))

    def mapuj(s, g):
        """Kresba boku (x, z) -> souřadnice pláště (h, v)."""
        b = g.bounds
        curved = b[3] > s.ze or ("f" in s.cab and b[2] > s.x1 - s.cab["f"]["D"] - .05) or \
            ("r" in s.cab and b[0] < s.x0 + s.cab["r"]["D"] + .05)

        def fn(c):
            return np.c_[s._inv_side(c[:, 0], c[:, 1])]
        return s._map(g, fn, 0.09 if curved else None)

    def band(s, z0, z1, mat, depth=0.0):
        """Pruh přes celý obvod (výšky z boku)."""
        a, b = s._v_side(z0), s._v_side(z1)
        for k in (1, -1):
            s.layers.append((k, box(-.01, a, s.U + .01, b), mat, depth))

    def bandv(s, v0, v1, mat, h0=0, h1=None):
        for k in (1, -1):
            s.layers.append((k, box(h0, v0, s.U + .01 if h1 is None else h1, v1), mat, 0.0))

    def end(s, g, mat, depth=0.0, which="f", mirror=True):
        """Kresba čela v (y, z); y doleva z pohledu řidiče. mirror: přidá i zrcadlově."""
        c = s.cab[which]
        n = s.hh <= s.hf + 1e-9 if which == "f" else s.hh >= s.hr - 1e-9
        ys, hs = s.pyy[n], s.hh[n]
        if which == "r":
            ys, hs = ys[::-1], s.U - hs[::-1]
        k = ys <= 0.985 * s.w
        ys, hs = ys[k], hs[k]

        def fn(co):
            v = np.interp(co[:, 1], c["z"], c["v"])
            y = co[:, 0] / (1 - np.interp(v, s.sv, s.si) / s.w)
            h = np.where(y <= ys[-1], np.interp(y, ys, hs), hs[-1] + (y - ys[-1]))
            return np.c_[h if which == "f" else s.U - h, v]
        half = box(0, -1, 9, 9)
        for sg in (1, -1):
            gs = [affinity.scale(g, sg, 1, origin=(0, 0))]
            if mirror:
                gs.append(affinity.scale(g, -sg, 1, origin=(0, 0)))
            q = unary_union(gs).intersection(half)
            if q.is_empty:
                continue
            m = s._map(q, fn, 0.06)
            s.layers.append((sg, m, mat, depth))
        return s

    # --- vytvoření sítě ---
    def build(s, M, base, vis_eps=0.0):
        dom = box(0, s.v0, s.U, s.V)
        us = [u for u in s.h if 1e-6 < u < s.U - 1e-6]
        for key in ("f", "r"):          # oblast, kde se bok láme skosením čela
            if key in s.cab:
                a, b = (s.hf, s.hf + s.cab[key]["D"]) if key == "f" else (s.hr - s.cab[key]["D"], s.hr)
                us += list(np.linspace(max(a, 0), min(b, s.U), max(7, int((b - a) / .3)))[1:-1])
        vs = [x for x in np.unique(np.round(np.r_[s.sv, *[c["v"] for c in s.cab.values()]], 4)) if s.v0 < x < s.V]
        out = []
        for i, x in enumerate(vs):
            if not out or x - out[-1] > 0.02:
                out.append(x)
        vs = out
        grid = [LineString([(u, s.v0), (u, s.V)]) for u in us] + [LineString([(0, v), (s.U, v)]) for v in vs]
        s.mriz = grid
        ringtop = {}
        s.M = M
        M.plaste.append(s)
        nk = len(M.kridla)
        M.kridla += [(k, q, dict(i, S=s)) for k, q, i in s.kridla]
        s.sklo, s.diry = {}, {}                      # sklo a díry v karoserii podle strany
        for sd in (1, -1):
            kr = [(nk + i, q) for i, (k, q, _) in enumerate(s.kridla) if k == sd]
            for _, q in kr:
                shapely.prepare(q)
            sk, di, ks = [], [], {i: [] for i, _ in kr}
            lay = [(dom, base, 0.0)]
            for k, q, m, d in s.layers:
                if k != sd:
                    continue
                q = shapely.set_precision(q.intersection(dom), 2e-4)
                if not q.is_empty:
                    lay.append((q, m, d))
            lines = [dom.exterior] + grid
            for q, _, _ in lay[1:]:
                for g in (q.geoms if hasattr(q, "geoms") else [q]):
                    if g.geom_type == "Polygon":
                        lines += [g.exterior, *g.interiors]
            lines += [q.exterior for _, q in kr]
            net = shapely.unary_union(lines, grid_size=2e-4)
            faces = [f for f in polygonize(net) if f.area > 2e-7]
            geoms = [l[0] for l in lay]
            for g in geoms:
                shapely.prepare(g)
            tree = shapely.STRtree(geoms)
            pts = np.array([f.representative_point() for f in faces])
            top = np.zeros(len(faces), int)
            pi, gi = tree.query(pts, predicate="intersects")
            np.maximum.at(top, pi, gi)
            edges = {}
            for f, t in zip(faces, top):
                m, d = lay[t][1], lay[t][2]
                rp = f.representative_point(); ce = (rp.x, rp.y)
                dv = next((i for i, q in kr if q.intersects(rp)), None)
                sku = f"dv{dv}" if dv is not None else "sklo" if m == "sklo" else "kar"
                for r in (f.exterior, *f.interiors):
                    c = [tuple(np.round(p, 4)) for p in r.coords]
                    for a, b in zip(c[:-1], c[1:]):
                        edges.setdefault((min(a, b), max(a, b)), []).append((m, d, ce, dv))
                if m == HOLE:
                    di.append(f)
                    continue
                if m == "sklo":
                    (sk if dv is None else ks[dv]).append(f)
                M.sk = sku
                tri = shapely.constrained_delaunay_triangles(f)
                T = np.array([np.array(g.exterior.coords)[:3] for g in tri.geoms])
                if not len(T):
                    continue
                P = s.pos(T[..., 0], T[..., 1], sd)
                N = s.nor(T[..., 0], T[..., 1], sd)
                if d:
                    P = P + N * d
                for p, n in zip(P, N):
                    g = np.cross(p[1] - p[0], p[2] - p[0])
                    if np.linalg.norm(g) < 1e-9:
                        continue
                    if np.dot(g, n.sum(0)) < 0:
                        p, n = p[::-1], n[::-1]
                    M.tri(*p, m, *n)
            M.sk = "kar"
            for (a, b), l in edges.items():
                if len(l) == 2:
                    (m1, d1, c1, k1), (m2, d2, c2, k2) = l
                    M.sk = "dal" if k1 != k2 else "kar" if k1 is None else f"dv{k1}"
                    if k1 != k2:                     # obvod křídla a ostění dveří
                        s._hrana_dveri(M, sd, a, b, l)
                    if m1 == HOLE and m2 == HOLE:
                        continue
                    if m1 == HOLE or m2 == HOLE:
                        d1, d2 = (d2, d2 - 0.05) if m1 == HOLE else (d1, d1 - 0.05)
                    if abs(d1 - d2) < 1e-6:
                        continue
                    h = np.array([a[0], b[0]]); v = np.array([a[1], b[1]])
                    P, N = s.pos(h, v, sd), s.nor(h, v, sd)
                    A, B = P + N * d1, P + N * d2
                    c = c1 if d1 < d2 else c2
                    if HOLE in (m1, m2):
                        c = c1 if m1 == HOLE else c2
                    to = s.pos(c[0], c[1], sd) - A.mean(0)
                    if np.dot(np.cross(A[1] - A[0], B[1] - A[0]), to) > 0:
                        M.quad(A[0], A[1], B[1], B[0], "cerna")
                    else:
                        M.quad(B[0], B[1], A[1], A[0], "cerna")
            M.sk = "kar"
            s.sklo[sd], s.diry[sd] = shapely.unary_union(sk), shapely.unary_union(di)
            for i, q in kr:
                with M.skup(f"+dv{i}"):
                    s.vnitrek(M, sd, q, shapely.unary_union(ks[i]), .04, M.kridla[i][2].get("vnitrni", "svetleseda"))
            hs = sorted({c[0] for e in edges for c in e if abs(c[1] - s.V) < 1e-3})
            ringtop[sd] = hs
            lo = sorted({c[0] for e in edges for c in e if abs(c[1] - s.v0) < 1e-3})
            ringtop[(sd, "lo")] = lo
        s.ring = ringtop
        return s

    def _hrana_dveri(s, M, sd, a, b, l):
        """Bok křídla (tloušťka 4 cm) a ostění otvoru (6 cm)."""
        h, v = np.array([a[0], b[0]]), np.array([a[1], b[1]])
        P, N = s.pos(h, v, sd), s.nor(h, v, sd)
        for (m, d, c, k), (_, _, c2, _) in ((l[0], l[1]), (l[1], l[0])):
            if m == HOLE:
                continue
            A, B = P + N * d, P - N * (.06 if k is None else .04)
            to = s.pos(*c2, sd) - s.pos(*c, sd)      # ven z plochy, ke které hrana patří
            with M.skup("+kar" if k is None else f"+dv{k}"):
                if np.dot(np.cross(A[1] - A[0], B[1] - A[0]), to) > 0:
                    M.quad(A[0], A[1], B[1], B[0], "cerna")
                else:
                    M.quad(B[0], B[1], A[1], A[0], "cerna")

    def vnitrek(s, M, sd, g, sklo, t, mat, ram="cerna", od=.004):
        """Vnitřní strana pláště v oblasti g (h, v): plocha o t hlouběji, otvory v místě skel a ostění oken."""
        sklo = sklo.buffer(.0165, join_style=2).buffer(-.0165, join_style=2).intersection(g) if not sklo.is_empty else sklo
        plne = g.difference(sklo)
        lines = [o for q in polygony(plne) for o in (q.exterior, *q.interiors)]
        b = g.bounds
        net = shapely.unary_union(lines + [m for m in s.mriz if m.intersects(box(*b))], grid_size=2e-4)
        shapely.prepare(plne)
        for f in polygonize(net):
            rp = f.representative_point()
            if f.area < 1e-6 or not plne.intersects(rp):
                continue
            T = np.array([np.array(q.exterior.coords)[:3] for q in shapely.constrained_delaunay_triangles(f).geoms])
            if not len(T):
                continue
            N = s.nor(T[..., 0], T[..., 1], sd)
            P = s.pos(T[..., 0], T[..., 1], sd) - N * t
            mm = mat(*s.pos(rp.x, rp.y, sd)) if callable(mat) else mat
            for p, n in zip(P, -N):
                c = np.cross(p[1] - p[0], p[2] - p[0])
                if np.linalg.norm(c) < 1e-9:
                    continue
                if np.dot(c, n.sum(0)) < 0:
                    p, n = p[::-1], n[::-1]
                M.tri(*p, mm, *n)
        for q in polygony(sklo):
            q = shapely.geometry.polygon.orient(q.simplify(.002).segmentize(.30), 1)
            for r in (q.exterior, *q.interiors):
                c = np.array(r.coords)
                P, N = s.pos(c[:, 0], c[:, 1], sd), s.nor(c[:, 0], c[:, 1], sd)
                A, B = P - N * od, P - N * t
                stred = np.array(q.representative_point().coords[0])
                for i in range(len(c) - 1):
                    if np.linalg.norm(c[i + 1] - c[i]) < 1e-5 or abs(c[i][1] - b[1]) + abs(c[i + 1][1] - b[1]) < 1e-3:
                        continue
                    e = c[i + 1] - c[i]
                    m = (c[i] + c[i + 1]) / 2 + np.array([-e[1], e[0]]) / np.linalg.norm(e) * .01     # dovnitř skla
                    to = s.pos(m[0], m[1], sd) - (P[i] + P[i + 1]) / 2
                    if np.dot(np.cross(A[i + 1] - A[i], B[i + 1] - A[i]), to) > 0:
                        M.quad(A[i], A[i + 1], B[i + 1], B[i], ram)
                    else:
                        M.quad(B[i], B[i + 1], A[i + 1], A[i], ram)

    def pudorys(s, z, ins=0.0):
        """Vnitřní půdorys ve výšce z (m), odsazený o ins dovnitř."""
        hh = np.unique(np.r_[s.h, np.linspace(0, s.U, 240)])
        v = float(s._v_side(z))
        a = s.pos(hh, np.full(len(hh), v), 1)[:, :2]
        b = s.pos(hh, np.full(len(hh), v), -1)[:, :2]
        p = Polygon(np.r_[a, b[::-1]]).buffer(0)
        return p.buffer(-ins, join_style=2).simplify(.004) if ins else p

    def outline(s, v, key=None):
        """Půdorysný obrys ve výšce v jako polygon (x, y)."""
        L = s.ring[(1, "lo") if key == "lo" else 1]
        R = s.ring[(-1, "lo") if key == "lo" else -1]
        a = s.pos(np.array(L), np.full(len(L), v), 1)[:, :2]
        b = s.pos(np.array(R), np.full(len(R), v), -1)[:, :2]
        return Polygon(np.r_[a, b[::-1]]).buffer(0)

    def roof(s, M, mat, zones=()):
        """Střecha: rovná plocha uprostřed; zones = [(polygon (x,y), materiál)]."""
        o = s.outline(s.V)
        z = float(s.sz[-1])
        zt = [c["z"][-1] for c in s.cab.values()]
        if any(abs(a - z) > .005 for a in zt):       # střecha stoupá k čelu: pásy podle x
            hh = np.linspace(0, s.U, 400)
            P = s.pos(hh, np.full(400, s.V))
            q = np.argsort(P[:, 0])
            X, Z = P[q, 0], P[q, 2]
            zf = lambda x: float(np.interp(x, X, Z))
            b = o.bounds
            xs = [b[0] - .01]
            while xs[-1] < b[2]:
                xs.append(xs[-1] + .22)
            def pasy(g):
                return [q for q in (g.intersection(box(a, -9, c, 9)) for a, c in zip(xs[:-1], xs[1:])) if not q.is_empty]
            rest = o
            for g, m in zones:
                for q in pasy(g.intersection(rest)):
                    M.flat(q, zf, True, m)
                rest = rest.difference(g)
            for q in pasy(rest):
                M.flat(q, zf, True, mat)
            return
        rest = o
        for g, m in zones:
            M.flat(g.intersection(rest), z, True, m)
            rest = rest.difference(g)
        M.flat(rest, z, True, mat)

    def floor(s, M, wells=(), z=None, mat="podvozek"):
        o = s.outline(s.v0, "lo").buffer(-0.02)
        for w in wells:
            o = o.difference(w)
        M.flat(o, z if z is not None else s.v0 + 0.01, False, mat)

    def cap(s, M, x, d, mat="podvozek"):
        """Rovné čelo v místě kloubu, d = +1 dopředu / -1 dozadu."""
        M.capy.append((s, x, d, mat))
        with M.skup("celo"):
            s._cap(M, x, d, mat)

    def _cap(s, M, x, d, mat):
        r = np.c_[s.w - s.si, s.sz]
        p = Polygon(np.r_[r, np.c_[-r[::-1, 0], r[::-1, 1]]]).buffer(0)
        for t in shapely.constrained_delaunay_triangles(p).geoms:
            t = np.array(shapely.geometry.polygon.orient(t, 1).exterior.coords)[:3]
            n = np.array((float(d), 0, 0))
            M.tri(*[(x, y, z) for y, z in (t if d > 0 else t[::-1])], mat, n, n, n)


# ---------- společné díly ----------
def bellows(M, xa, xb, w, z0, z1, r=0.22, folds=9, d=0.045, mat="mech", drum=True, top=None):
    """Polovina měchu od čela článku xa ke středu kloubu xb; drum = válec v ose kloubu."""
    M.klouby.append(dict(xa=xa, xb=xb, w=w, z0=z0, z1=z1, r=r, mat=mat, valec=drum))
    def sect(ins):
        p = rnd(box(-w + ins, z0 + ins, w - ins, z1 - ins), r, 3)
        return np.array(p.exterior.coords)[:-1]
    base = sect(0)
    c = base.mean(0)
    rows = []
    n = folds * 2
    for i in range(n + 1):
        ins = 0.0 if i % 2 else d
        q = c + (base - c) * np.array([(w - ins) / w, (z1 - z0 - 2 * ins) / (z1 - z0)])
        x = xa + (xb - xa) * i / n
        rows.append(np.c_[np.full(len(q), x), q])
    for a, b in zip(rows[:-1], rows[1:]):
        if xb > xa:
            a, b = b, a
        with M.skup("mech"):                          # zblízka je měch samostatný ohebný díl (mech.py)
            for i in range(len(a)):
                j = (i + 1) % len(a)
                M.quad(a[i], b[i], b[j], a[j], mat)
    if drum:
        old, M.sk = M.sk, "valec"
        R = w - 0.16
        seg = 40
        for i in range(seg):
            t0, t1 = 2 * math.pi * i / seg, 2 * math.pi * (i + 1) / seg
            r0, r1 = (R, R - .03) if i % 2 else (R - .03, R)
            A = (xb + r0 * math.cos(t0), r0 * math.sin(t0)); B = (xb + r1 * math.cos(t1), r1 * math.sin(t1))
            zt = z1 - .1
            M.quad((*A, z0 + .05), (*B, z0 + .05), (*B, zt), (*A, zt), mat)
            M.tri((xb, 0, zt), (*A, zt), (*B, zt), mat)
        M.sk = old


def road_wheel(M, x, side, w, R=0.478, tw=0.285, twin=False, rim="kov"):
    """Kolo autobusu/trolejbusu; w = polovina šířky vozu."""
    M.kola.append(dict(druh="kolo", x=x, y=side * (w - 0.045), r=R, strana=side, klic=(R, tw, twin, rim)))
    with M.skup("kolo"):
        _road_wheel(M, x, side, w, R, tw, twin, rim)


def _road_wheel(M, x, side, w, R, tw, twin, rim):
    yo = w - 0.045
    s = side
    rr = R * 0.60
    prof = [(R - .06, -tw), (R - .015, -tw + .02), (R, -tw + .05), (R, -.05), (R - .015, -.018), (R - .06, 0), (rr + .02, -.012), (rr, -.03)]
    M.lathe(prof, x, R, "podvozek", 26, s, s * yo)
    dep = 0.135 if twin else 0.03
    if twin:
        M.lathe([(rr, -.03), (rr - .02, -.05), (rr - .035, -dep), (.13, -dep), (.125, -.03), (.09, -.012), (0, -.012)], x, R, rim, 20, s, s * yo)
    else:
        M.lathe([(rr, -.03), (rr - .02, -.02), (rr - .05, -.045), (.175, -.005), (.15, .012), (.10, .02), (.085, .045), (0, .045)], x, R, rim, 20, s, s * yo)
    for k in range(10):
        a = 2 * math.pi * k / 10
        ro = (rr - .05 + .17) / 2 + .01
        yy = s * (yo + (-dep + .003 if twin else -.021))
        c = affinity.rotate(ell(x + ro, R, .017, .026, 8), math.degrees(a), origin=(x, R))
        M.disc_poly(c, yy + s * .004, s, "podvozek")
        b = ell(x + .125 * math.cos(a + .3), R + .125 * math.sin(a + .3), .013, n=6)
        M.disc_poly(b, s * (yo + (.0 if not twin else -.028)) + s * .024, s, "podvozek")
    M.lathe([(.0, -tw), (R - .06, -tw)], x, R, "podvozek", 20, s, s * yo)


def wheel_well(M, x, side, w, r, z0, zc, depth=0.62):
    """Podběh: vnitřní plášť a zadní stěna."""
    M.podbehy.append(dict(x=x, strana=side, w=w, r=r, zc=zc, hloubka=depth))
    a = np.linspace(math.radians(-8), math.radians(188), 15)
    P = [(x + r * math.cos(t), max(z0, zc + r * math.sin(t))) for t in a]
    s = side
    y1, y2 = s * (w - .03), s * (w - depth)
    for (xa, za), (xb, zb) in zip(P[:-1], P[1:]):
        q = [(xa, y1, za), (xb, y1, zb), (xb, y2, zb), (xa, y2, za)]
        M.quad(*q, "podvozek"); M.quad(*q[::-1], "podvozek")
    M.disc_poly(Polygon(P).buffer(0), y2, s, "podvozek")


def arch(x, r, zc, z0):
    """Výřez podběhu v boku."""
    a = np.linspace(0, math.pi, 15)
    return Polygon([(x + r, z0 - .2), *[(x + r * math.cos(t), zc + r * math.sin(t)) for t in a], (x - r, z0 - .2)])


def tram_bogie(M, x, base, R=0.33, cover=None, w=1.2, frame="podvozek", gauge=0.7175):
    """Podvozek tramvaje, u zakrytých vozů s boční kapotou (cover = funkce kreslící kapotu)."""
    M.podvozky.append(dict(x=x, klic=(base, R, frame, gauge)))
    for sx in (-1, 1):
        M.kola.append(dict(druh="dvojkoli", x=x + sx * base / 2, y=0.0, r=R, strana=0, klic=(R, "kov" if cover is None else "podvozek", gauge), podvozek=len(M.podvozky) - 1))
    with M.skup("kolo"):
        _dvojkoli(M, [x - base / 2, x + base / 2], R, "kov" if cover is None else "podvozek", gauge)
    with M.skup("podvozek"):
        _ram_podvozku(M, x, base, R, frame, gauge)


def _dvojkoli(M, xs, R, mat, gauge):
    for cx in xs:
        for s in (1, -1):
            y = s * (gauge + .10)
            M.lathe([(R + .03, -.13), (R + .025, -.105), (R, -.10), (R - .003, -.005), (R - .06, 0), (R - .07, -.03), (.11, -.02), (.10, .05), (0, .05)], cx, R, mat, 24, s, y)
        M.tube([(cx, -gauge, R), (cx, gauge, R)], .07, "podvozek", 8)


def _ram_podvozku(M, x, base, R, frame, gauge):
    L = base / 2
    for s in (1, -1):
        y0, y1 = sorted((s * (gauge + .16), s * (gauge + .27)))
        M.slab(poly((x - L - .28, R - .02), (x - L - .2, R + .12), (x - .45, R + .05), (x - .35, R - .1), (x + .35, R - .1), (x + .45, R + .05), (x + L + .2, R + .12), (x + L + .28, R - .02),
                    (x + L + .1, R - .12), (x + .5, R - .16), (x + .35, .13), (x - .35, .13), (x - .5, R - .16), (x - L - .1, R - .12)), y0, y1, frame, .02)
        M.box(x - .42, x + .42, y0 - .03, y1 + .03, .06, .14, "podvozek", .01)
    M.box(x - L + .2, x + L - .2, -.6, .6, .2, .55, "podvozek", .03)


def pantograph(M, x, d, zr, top, mat="zluta", half=0.8, base=True, L1=None):
    """Polopantograf; x = pata ramene, d = směr kolena (+1 dopředu), zr = střecha, top = výška lišty."""
    zb = zr + .22
    H = top - zb - .08
    if base:
        for y in (-.42, .42):
            M.box(x - .55, x + .75, y - .035, y + .035, zr + .12, zr + .19, mat, .008)
        for xx in (x - .5, x + .1, x + .7):
            M.box(xx - .035, xx + .035, -.45, .45, zr + .12, zr + .19, mat, .008)
            for y in (-.4, .4):
                M.box(xx - .05, xx + .05, y - .05, y + .05, zr, zr + .12, "podvozek", .01)
        M.tube([(x, -.3, zb), (x, .3, zb)], .055, mat, 10)
        M.tube([(x + .1, .22, zb), (x + .6, .22, zb + .04)], .05, "podvozek", 8)
    LA = L1 or 1.55
    LB = LA * 1.18
    H1 = max(.12, min(H * 0.46, LA * .93))
    H2 = H - H1
    H2 = min(H2, LB * .97)
    H1 = H - H2
    k = (x + d * math.sqrt(max(LA ** 2 - H1 ** 2, .01)), zb + H1)
    t = (k[0] - d * math.sqrt(max(LB ** 2 - H2 ** 2, .01)), zb + H)
    M.tube([(x, 0, zb), (k[0], 0, k[1])], [.055, .045], mat, 8)
    M.tube([(x + d * .30, .0, zb - .02), (k[0] + d * .10, 0, k[1] - .07)], .016, mat, 6)
    for y in (-.28, .28):
        M.tube([(k[0], y * .35, k[1]), (t[0], y, t[1])], [.032, .02], mat, 8)
    M.tube([(k[0], -.14, k[1]), (k[0], .14, k[1])], .04, mat, 8)
    M.tube([(t[0], -.36, t[1]), (t[0], .36, t[1])], .02, mat, 6)
    lista(M, t, mat, half)
    return t


def lista(M, t, mat, half=.8):
    """Smykadla pantografu; t = (x, z) kloubu lišty."""
    for dx in (-.17, .17):
        X = t[0] + dx
        M.box(X - .025, X + .025, -half + .18, half - .18, t[1] + .03, t[1] + .075, "podvozek", .006)
        for s in (1, -1):
            M.tube([(X, s * (half - .2), t[1] + .055), (X, s * (half - .08), t[1] + .03), (X, s * half, t[1] - .07)], .014, mat, 6)
        for y in (-.28, .28):
            M.tube([(t[0], y, t[1]), (X, y, t[1] + .04)], .013, mat, 5)


def pantograf_plny(M, x, zr, top, a=1.75, mat="zluta"):
    """Dvouramenný (kosočtvercový) pantograf; a = vyložení kolen."""
    zb = zr + .24
    t = (x, top - .08)
    zk = zb + (t[1] - zb) * .5
    for y in (-.45, .45):
        M.box(x - .65, x + .65, y - .04, y + .04, zr + .13, zr + .22, mat, .01)
        for xx in (x - .55, x + .55):
            M.box(xx - .05, xx + .05, y - .05, y + .05, zr, zr + .13, "podvozek", .01)
    for d in (1, -1):
        M.box(x + d * .5 - .05, x + d * .5 + .05, -.48, .48, zr + .15, zr + .24, mat, .01)
        K = (x + d * a, zk)
        M.tube([(K[0], -.5, K[1]), (K[0], .5, K[1])], .028, mat, 7)
        for y in (-.42, .42):
            M.tube([(x + d * .55, y, zb), (K[0], y * 1.1, K[1])], [.04, .03], mat, 7)
            M.tube([(K[0], y * 1.1, K[1]), (t[0] + d * .05, y * .85, t[1])], [.024, .018], mat, 6)
        M.tube([(x + d * (.55 + (a - .55) * .45), -.44, zb + (zk - zb) * .45), (K[0] - d * .1, .45, K[1] - (zk - zb) * .1)], .012, mat, 5)
    M.tube([(x - .4, .15, zb), (x + .4, .15, zb)], .05, "podvozek", 8)
    lista(M, t, mat)


def trolley_poles(M, xb, zb, zt, L=6.1, gap=0.30, mat1="seda", tipx=None):
    """Tyčové sběrače: pata xb, výška paty zb, výška troleje zt."""
    M.box(xb - .35, xb + .45, -.48, .48, zb - .16, zb - .05, "podvozek", .02)
    dx = math.sqrt(L ** 2 - (zt - zb) ** 2)
    for s in (1, -1):
        y = s * gap
        M.lathe([(.0, .06), (.09, .06), (.09, -.06), (0, -.06)], xb, zb, "podvozek", 14, 1, y)
        n = 9
        P = [(xb - dx * t, y, zb + (zt - zb - .06) * t + .10 * math.sin(math.pi * t)) for t in np.linspace(0, 1, n)]
        r = np.linspace(.036, .02, n)
        k = 6
        M.tube(P[:k], r[:k], mat1, 7)
        M.tube(P[k - 1:], r[k - 1:], "zluta", 7)
        e = P[-1]
        M.box(e[0] - .16, e[0] + .04, y - .03, y + .03, e[2] - .01, e[2] + .09, "podvozek", .01)
        for q in (.05, -.05):
            M.tube([(xb + .4, y + q, zb - .02), (xb - .55, y + q, zb + (zt - zb) * .55 / dx + .03)], .018, "podvozek", 6)


def stitek(pts):
    return [round(float(v) * 100, 1) for v in pts]
