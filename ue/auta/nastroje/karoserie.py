"""Stavba auta z parametrů v modely.py.

Karoserie je jedna plocha S(x, t): x od zádi dopředu (m), t = 0 (spodek boku) až 8 (osa střechy,
kapoty nebo víka). Okna, výřezy kol, spáry a světla jsou mnohoúhelníky v rovině (x, t), takže mají
přesné hrany a sklo je samostatná plocha (dá se udělat průhledné).
Souřadnice hotové sítě: metry, předek +X, levá strana +Y, Z nahoru, počátek na zemi uprostřed délky.
"""
import math

import numpy as np
import shapely
from scipy.interpolate import PchipInterpolator
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

import interier as I
from sit import Mesh, casti, elipsa, poly, rect, trojuhelniky, unit, zaobli

KT = 0.33          # kolik metrů zhruba odpovídá jednomu dílku t (kvůli zaoblení a šířkám v rovině x, T)


def smooth01(a):
    a = np.clip(a, 0, 1)
    return a * a * (3 - 2 * a)


def bezier(a, b, vyklenuti, n=20):
    """Body mezi a, b (d, z) s mírným vyklenutím nahoru."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    c = (a + b) / 2 + (0, vyklenuti)
    t = np.linspace(0, 1, n)[:, None]
    return (1 - t) ** 2 * a + 2 * (1 - t) * t * c + t * t * b


class Auto:
    def __init__(s, p):
        s.p = p
        s.L, s.W, s.H = p["L"], p["W"], p["H"]
        s.xf = s.L - p["FO"]                  # přední náprava
        s.xr = s.xf - p["WB"]                 # zadní náprava
        s.R = p["R"]
        s.Ra = s.R + 0.055
        s._profil()
        s._tabulka()

    # ---------------------------------------------------------------- profil z boku
    def _profil(s):
        p, L = s.p, s.L
        nos, cowl, rf, vr, rr, rw = p["nose"], p["cowl"], p["rf"], p["vrchol"], p["rr"], p["rw"]
        cd, cz = cowl
        kap = [(0.0, nos - 0.07), (0.05, nos), (0.16, nos + 0.05), (cd * 0.55, cz - 0.085), (cd, cz)]
        hd = np.array(kap)
        d0 = np.linspace(0, cd, 60)
        seg = [np.c_[d0, PchipInterpolator(hd[:, 0], hd[:, 1])(d0)]]
        seg.append(bezier(cowl, rf, 0.035))
        rd = np.linspace(rf[0], rr[0], 50)
        seg.append(np.c_[rd, PchipInterpolator([rf[0], vr[0], rr[0]], [rf[1], vr[1], rr[1]])(rd)])
        seg.append(bezier(rr, rw, 0.03))
        konec = [rw] + ([p["deck"]] if p["deck"] else []) + [(L, p["tail"])]
        seg.append(np.array(konec, float))
        body = np.concatenate(seg)
        body = body[np.r_[True, np.diff(body[:, 0]) > 1e-4]]
        d = np.arange(0, L + 0.005, 0.01)
        d[-1] = L
        z = np.interp(d, body[:, 0], body[:, 1])
        k = 11
        zz = np.convolve(np.pad(z, k // 2, mode="edge"), np.ones(k) / k, "valid")
        w = smooth01(np.minimum(d, L - d) / 0.08)
        s.dz = (d, z * (1 - w) + zz * w)

    def top(s, x):
        return float(np.interp(s.L - x, *s.dz))

    def pas(s, x):
        zf, zr = s.p["belt"]
        d = s.L - x
        cd = s.p["cowl"][0]
        return float(np.interp(d, [0, cd, s.L], [zf - 0.10, zf, zr]))

    def rameno(s, x):
        return min(s.pas(x), s.top(x) - 0.035)

    def spodek(s, x):
        d, c = s.L - x, s.p["clear"]
        return c + 0.10 * max(0, 1 - d / 0.6) ** 2 + 0.17 * max(0, 1 - x / 0.75) ** 2

    def sirka(s, x):
        """Poloviční šířka karoserie."""
        d = s.L - x
        van = s.p["styl"] == "van"
        f = 1 - (0.13 if van else 0.17) * max(0, 1 - d / 0.75) ** 2.5 - (0.05 if van else 0.11) * max(0, 1 - x / 0.55) ** 2.5
        f -= 0.035 * max(0, 1 - d / 0.10) ** 2 + 0.03 * max(0, 1 - x / 0.10) ** 2
        return s.W / 2 * f

    # ---------------------------------------------------------------- řez
    def rez(s, x):
        """9 řídicích bodů (y, z) levé poloviny řezu."""
        w, zb, zt, zs = s.sirka(x), s.spodek(x), s.top(x), s.rameno(x)
        zm = min(zb + 0.62 * (zs - zb), zs - 0.07)
        base = [(w * 0.87, zb), (w * 0.975, zb + 0.09), (w, zm), (w * 0.953, zs)]
        h = zt - zs

        def ya(z):
            return w * (0.915 - s.p["sklon"] * np.clip((z - zs) / max(s.H - zs, 0.2), 0, 1))

        z5 = zt - 0.095
        y5 = ya(z5)
        sklo = [(ya(zs + 0.02), zs + 0.02), (y5, z5), (y5 - 0.065, zt - 0.028), (y5 * 0.55, zt - 0.007), (0.0, zt)]
        deska = [(w * 0.90, zs + 0.45 * h), (w * 0.80, zs + 0.78 * h), (w * 0.66, zs + 0.92 * h),
                 (w * 0.36, zt - 0.003), (0.0, zt)]
        a = float(np.clip((h - 0.05) / 0.12, 0, 1))
        horni = (1 - a) * np.array(deska) + a * np.array(sklo)
        return np.concatenate([np.array(base), horni])

    def _tabulka(s):
        # řezy hustěji tam, kde se profil rychle mění (rovnoměrně po délce obrysu)
        d, z = s.dz
        arc = np.r_[0, np.cumsum(np.hypot(np.diff(d), np.diff(z)))]
        n = int(arc[-1] / 0.035)
        dd = np.interp(np.linspace(0, arc[-1], n), arc, d)
        dd = np.unique(np.r_[dd, 0, s.L, np.linspace(0, 0.5, 14), s.L - np.linspace(0, 0.4, 10)].round(4))
        s.X = np.sort(s.L - dd)
        s.T = np.linspace(0, 8, 33)
        P = np.zeros((len(s.X), len(s.T), 3))
        for i, x in enumerate(s.X):
            k = s.rez(x)
            tang = np.zeros_like(k)
            tang[1:-1] = (k[2:] - k[:-2]) / 2
            tang[0], tang[-1] = k[1] - k[0], (k[-1][0] - k[-2][0], 0)
            for j, t in enumerate(s.T):
                m = min(int(t), 7)
                u = t - m
                m0, m1 = tang[m].copy(), tang[m + 1].copy()
                if m == 3:                      # ostrá hrana pod okny
                    m0 = (k[4] - k[3])
                if m + 1 == 3:
                    m1 = (k[3] - k[2])
                if m in (3, 4):                 # bok skel rovný
                    m0 = k[m + 1] - k[m]
                    m1 = k[m + 1] - k[m]
                u2, u3 = u * u, u ** 3
                yz = (2 * u3 - 3 * u2 + 1) * k[m] + (u3 - 2 * u2 + u) * m0 + (-2 * u3 + 3 * u2) * k[m + 1] + (u3 - u2) * m1
                P[i, j] = (x, max(yz[0], 0), yz[1])
        du = np.gradient(P, axis=0)
        dv = np.gradient(P, axis=1)
        N = np.cross(du, dv)
        N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-9)
        if N[len(s.X) // 2, 8, 1] < 0:
            N = -N
        N[:, -1, 1] = 0
        N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-9)
        s.P, s.N = P, N

    def bod(s, x, t):
        """Bod a normála plochy v (x, t)."""
        i = int(np.clip(np.searchsorted(s.X, x) - 1, 0, len(s.X) - 2))
        j = int(np.clip(t * 4, 0, 31.999))
        a = float(np.clip((x - s.X[i]) / max(s.X[i + 1] - s.X[i], 1e-9), 0, 1))
        b = float(np.clip(t * 4 - j, 0, 1))
        w = ((1 - a) * (1 - b), a * (1 - b), (1 - a) * b, a * b)
        q = [s.P[i, j], s.P[i + 1, j], s.P[i, j + 1], s.P[i + 1, j + 1]]
        m = [s.N[i, j], s.N[i + 1, j], s.N[i, j + 1], s.N[i + 1, j + 1]]
        return sum(k * v for k, v in zip(w, q)), unit(sum(k * v for k, v in zip(w, m)))

    def t_z(s, x, z):
        """Ke kresbě z boku: parametr t bodu ve výšce z."""
        i = int(np.clip(np.searchsorted(s.X, x) - 1, 0, len(s.X) - 2))
        a = float(np.clip((x - s.X[i]) / max(s.X[i + 1] - s.X[i], 1e-9), 0, 1))
        col = np.maximum.accumulate((1 - a) * s.P[i, :, 2] + a * s.P[i + 1, :, 2])
        return float(np.interp(z, col + np.arange(33) * 1e-7, s.T))

    def z_boku(s, g, krok=0.05):
        """Mnohoúhelník z boku (x, z) -> rovina (x, T)."""
        out = []
        for p in casti(g):
            c = np.array(p.segmentize(krok).exterior.coords)
            x = np.clip(c[:, 0], 0, s.L)
            out.append(Polygon([(a, s.t_z(a, b) * KT) for a, b in zip(x, c[:, 1])]).buffer(0))
        return unary_union(out)

    def xt(s, *body, r=0.0):
        """Mnohoúhelník z bodů (d od předku, t)."""
        return poly(*[(s.L - d, t * KT) for d, t in body], r=r)

    # ---------------------------------------------------------------- plochy
    def plocha(s, M, g, mat, xe, te, lift=0.0, strany=(1, -1)):
        if g.is_empty:
            return
        shapely.prepare(g)
        x0, T0, x1, T1 = g.bounds
        for a, b in zip(xe[:-1], xe[1:]):
            if b <= x0 or a >= x1:
                continue
            sloupec = g.intersection(box(a, -0.1, b, 9 * KT))
            if sloupec.is_empty:
                continue
            for c, d in zip(te[:-1], te[1:]):
                if d * KT <= T0 or c * KT >= T1:
                    continue
                for tri in trojuhelniky(sloupec.intersection(box(a, c * KT, b, d * KT))):
                    v = [s.bod(x, T / KT) for x, T in tri]
                    for side in strany:
                        f = np.array((1.0, side, 1.0))
                        P = [(q + n * lift) * f for q, n in v]
                        N = [n * f for _, n in v]
                        M.tri(P[0], P[1], P[2], mat, N[0], N[1], N[2])

    def mrizka_x(s, krok):
        """Hrany buněk v x: z jemné tabulky tak, aby po obrysu byly zhruba po `krok` metrech."""
        d, z = s.dz
        arc = np.r_[0, np.cumsum(np.hypot(np.diff(d), np.diff(z)))]
        n = max(int(arc[-1] / krok), 6)
        x = s.L - np.interp(np.linspace(0, arc[-1], n), arc, d)
        konce = [0, 0.05, 0.14, 0.3, s.L - 0.45, s.L - 0.22, s.L - 0.1, s.L - 0.04, s.L] if krok < 0.3 else [0, 0.2, s.L - 0.25, s.L]
        x = np.unique(np.r_[x, konce].round(4))
        return x[np.r_[True, np.diff(x) > 0.012]]

    # ---------------------------------------------------------------- čela
    def obrys_cela(s, x, ts):
        """Obrys (y, z) koncového řezu."""
        leva = [s.bod(x, t)[0] for t in ts]
        pts = [(q[1], q[2]) for q in leva] + [(-q[1], q[2]) for q in leva[::-1][1:]]
        return Polygon(pts).buffer(0)

    def celo(s, M, predek, prvky, mat_zaklad, lod=0):
        """prvky = [(mnohoúhelník (y,z), materiál, vysunutí)] v pořadí překrývání."""
        x = s.L if predek else 0.0
        sg = 1.0 if predek else -1.0
        ts = np.linspace(0, 8, 33 if lod == 0 else 9)
        ob = s.obrys_cela(x, ts)
        hrana = ob.exterior
        vyb = 0.035 if predek else 0.025

        def X(y, z):
            d = hrana.distance(shapely.Point(y, z))
            return x + sg * vyb * float(smooth01(d / 0.22))

        def nor(y, z):
            e = 0.01
            return unit(np.array((1.0, -(X(y + e, z) - X(y - e, z)) / (2 * e), -(X(y, z + e) - X(y, z - e)) / (2 * e)))) * \
                np.array((sg, 1, 1))

        def emit(g, mat, lift, krok):
            if g.is_empty:
                return
            x0, z0, x1, z1 = g.bounds
            for a in np.arange(math.floor(x0 / krok), math.ceil(x1 / krok)) * krok:
                for b in np.arange(math.floor(z0 / krok), math.ceil(z1 / krok)) * krok:
                    for tri in trojuhelniky(g.intersection(box(a, b, a + krok, b + krok))):
                        P = [np.array((X(y, z) + sg * lift, y, z)) for y, z in tri]
                        N = [nor(y, z) for y, z in tri]
                        M.tri(P[0], P[1], P[2], mat, N[0], N[1], N[2])

        krok = 0.14 if lod == 0 else 0.7
        prvky = [(g.intersection(ob), m, l) for g, m, l in prvky]
        zakryto = unary_union([g for g, _, _ in prvky]) if prvky else Polygon()
        emit(ob.difference(zakryto), mat_zaklad, 0.0, krok)
        for i, (g, m, l) in enumerate(prvky):
            dalsi = [h for h, _, l2 in prvky[i + 1:] if l2 <= l]
            if dalsi:
                g = g.difference(unary_union(dalsi))
            emit(g, m, l, krok)


# -------------------------------------------------------------------- přední a zadní partie
def predek_prvky(a: Auto):
    """Mřížka, světla, nasávání a značka na čele, v (y, z)."""
    p = a.p
    nz = p["nose"]
    yb = a.sirka(a.L)
    zb = a.spodek(a.L)
    out = []

    def obe(g, mat, l=0.004):
        out.append((g, mat, l))
        out.append((shapely.affinity.scale(g, -1, 1, origin=(0, 0)), mat, l))

    def sym(*body, mat, l=0.004):
        pts = list(body) + [(-y, z) for y, z in body[::-1]]
        out.append((poly(*pts), mat, l))

    st = p["predek"]
    top = nz - 0.035
    # dolní nasávání a mlhovky
    if st != "ford":
        sym((yb * 0.55, zb + 0.13), (yb * 0.66, zb + 0.02), mat="plast")
    obe(rect(yb * 0.72, yb * 0.90, zb + 0.09, zb + 0.16, 0.025), "plast")
    obe(rect(yb * 0.76, yb * 0.86, zb + 0.105, zb + 0.145, 0.015), "svetlo_predni", 0.007)
    # hlavní světlomety
    hl = poly((yb * 0.54, top - 0.015), (yb * 1.05, top - 0.005), (yb * 1.05, top - 0.115), (yb * 0.60, top - 0.135), r=0.02)
    if st == "toyota":
        hl = poly((yb * 0.46, top - 0.04), (yb * 1.05, top + 0.01), (yb * 1.05, top - 0.13), (yb * 0.66, top - 0.12), r=0.02)
    if st == "felicia":
        hl = rect(yb * 0.52, yb * 0.90, top - 0.15, top - 0.02, 0.035)
    if st == "hyundai":
        hl = poly((yb * 0.56, top - 0.01), (yb * 1.05, top + 0.0), (yb * 1.05, top - 0.13), (yb * 0.70, top - 0.145), r=0.03)
    obe(hl, "plast", 0.004)
    obe(hl.buffer(-0.010), "svetlo_kryt", 0.006)
    hx0, hz0, hx1, hz1 = hl.bounds
    for f in (0.34, 0.66):
        yy, zz_ = hx0 + (hx1 - hx0) * f, (hz0 + hz1) / 2
        obe(elipsa(yy, zz_, 0.032, 0.032, 12).intersection(hl.buffer(-0.012)), "chrom", 0.008)
        obe(elipsa(yy, zz_, 0.022, 0.022, 10).intersection(hl.buffer(-0.016)), "svetlo_predni", 0.010)
    obe(rect(yb * 0.90, yb * 1.05, top - 0.11, top - 0.04).intersection(hl.buffer(-0.012)), "blinkr", 0.009)
    # maska
    g = None
    if st == "skoda":
        g = poly((-yb * 0.46, top), (yb * 0.46, top), (yb * 0.38, top - 0.17), (-yb * 0.38, top - 0.17), r=0.025)
        out.append((g.buffer(0.018), "chrom", 0.004))
        out.append((g, "plast", 0.008))
        for y in np.linspace(-yb * 0.34, yb * 0.34, 9):
            out.append((rect(y - 0.006, y + 0.006, top - 0.155, top - 0.015), "chrom", 0.010))
    elif st == "vw":
        sym((yb * 0.54, top - 0.015), (yb * 0.56, top - 0.10), mat="plast")
        for z, m in ((top - 0.025, "chrom"), (top - 0.062, "plast"), (top - 0.085, "chrom")):
            out.append((rect(-yb * 0.55, yb * 0.55, z - 0.006, z + 0.005), m, 0.009))
    elif st == "bmw":
        for k in (-1, 1):
            o = rect(k * 0.035, k * 0.27, top - 0.12, top - 0.005, 0.045)
            out.append((o.buffer(0.014), "chrom", 0.004))
            out.append((o, "plast", 0.008))
            for i in range(1, 5):
                y = k * (0.035 + i * 0.047)
                out.append((rect(y - 0.006, y + 0.006, top - 0.11, top - 0.015), "tma", 0.010))
    elif st == "ford":
        sym((yb * 0.34, top - 0.005), (yb * 0.30, top - 0.07), mat="plast")
        g = poly((-yb * 0.55, zb + 0.30), (yb * 0.55, zb + 0.30), (yb * 0.62, zb + 0.22), (yb * 0.44, zb + 0.05),
                 (-yb * 0.44, zb + 0.05), (-yb * 0.62, zb + 0.22), r=0.02)
        out.append((g.buffer(0.012), "chrom", 0.004))
        out.append((g, "plast", 0.008))
        for z in (zb + 0.13, zb + 0.21):
            out.append((rect(-yb * 0.5, yb * 0.5, z - 0.005, z + 0.005), "chrom", 0.010))
    elif st == "hyundai":
        g = poly((-yb * 0.40, top - 0.04), (yb * 0.40, top - 0.04), (yb * 0.50, top - 0.13), (yb * 0.32, top - 0.23),
                 (-yb * 0.32, top - 0.23), (-yb * 0.50, top - 0.13), r=0.02)
        out.append((g.buffer(0.014), "chrom", 0.004))
        out.append((g, "plast", 0.008))
        for z in (top - 0.09, top - 0.135, top - 0.18):
            out.append((rect(-yb * 0.45, yb * 0.45, z - 0.005, z + 0.005).intersection(g), "chrom", 0.010))
    elif st == "kia":
        g = poly((-yb * 0.52, top - 0.01), (-yb * 0.10, top - 0.035), (0, top - 0.02), (yb * 0.10, top - 0.035),
                 (yb * 0.52, top - 0.01), (yb * 0.40, top - 0.12), (yb * 0.08, top - 0.10), (0, top - 0.115),
                 (-yb * 0.08, top - 0.10), (-yb * 0.40, top - 0.12), r=0.01)
        out.append((g.buffer(0.014), "chrom", 0.004))
        out.append((g, "plast", 0.008))
    elif st == "renault":
        sym((yb * 0.54, top - 0.02), (yb * 0.50, top - 0.085), (yb * 0.14, top - 0.10), mat="plast")
        for k in (-1, 1):
            out.append((poly((k * 0.07, top - 0.05), (k * yb * 0.5, top - 0.035), (k * yb * 0.5, top - 0.048),
                             (k * 0.07, top - 0.065)), "chrom", 0.009))
    elif st == "opel":
        sym((yb * 0.52, top - 0.015), (yb * 0.40, top - 0.13), mat="plast")
        out.append((poly((-yb * 0.52, top - 0.04), (-0.06, top - 0.06), (0.06, top - 0.06), (yb * 0.52, top - 0.04),
                         (yb * 0.50, top - 0.062), (0.06, top - 0.085), (-0.06, top - 0.085), (-yb * 0.50, top - 0.062)),
                    "chrom", 0.009))
    elif st == "toyota":
        sym((yb * 0.40, top - 0.02), (yb * 0.30, top - 0.065), mat="plast")
        g = poly((-yb * 0.40, top - 0.19), (yb * 0.40, top - 0.19), (yb * 0.58, zb + 0.08), (-yb * 0.58, zb + 0.08), r=0.02)
        out.append((g, "plast", 0.006))
    elif st == "felicia":
        for k in (-1, 1):
            o = rect(k * 0.012, k * yb * 0.46, top - 0.12, top - 0.035, 0.015)
            out.append((o.buffer(0.010), "chrom", 0.004))
            out.append((o, "plast", 0.008))
        sym((yb * 0.9, zb + 0.28), (yb * 0.92, zb + 0.22), mat="plast")
    # registrační značka
    zz = top - 0.315 if st not in ("ford", "toyota") else top - 0.19
    out.append((rect(-0.27, 0.27, zz, zz + 0.115, 0.012), "plast", 0.012))
    out.append((rect(-0.26, 0.26, zz + 0.01, zz + 0.105), "spz", 0.014))
    out.append((rect(-0.26, -0.22, zz + 0.01, zz + 0.105), "spz_modra", 0.016))
    return out


def zadek_prvky(a: Auto):
    p = a.p
    tz, st = p["tail"], p["styl"]
    yb = a.sirka(0)
    zb = a.spodek(0)
    out = []

    def obe(g, mat, l=0.004):
        out.append((g, mat, l))
        out.append((shapely.affinity.scale(g, -1, 1, origin=(0, 0)), mat, l))

    out.append((rect(-2, 2, 0, zb + 0.17), "plast", 0.003))
    obe(rect(yb * 0.58, yb * 0.80, zb + 0.07, zb + 0.11, 0.015), "svetlo_zadni", 0.008)
    if st in ("sedan", "liftback"):
        g = poly((yb * 0.50, tz - 0.07), (yb * 1.10, tz - 0.035), (yb * 1.10, tz - 0.20), (yb * 0.72, tz - 0.20),
                 (yb * 0.70, tz - 0.13), (yb * 0.50, tz - 0.12), r=0.015)
    elif st == "van":
        g = rect(yb * 0.86, yb * 1.10, tz - 0.34, tz + 0.02, 0.02)
    elif st in ("kombi", "suv"):
        g = poly((yb * 0.62, tz - 0.06), (yb * 1.10, tz - 0.01), (yb * 1.10, tz - 0.22), (yb * 0.78, tz - 0.22), r=0.02)
    else:
        g = rect(yb * 0.66, yb * 1.10, tz - 0.24, tz - 0.035, 0.035)
    obe(g, "svetlo_zadni", 0.008)
    obe(g.intersection(rect(yb * 0.5, yb * 1.2, 0, g.bounds[1] + 0.045)).buffer(-0.008), "blinkr", 0.011)
    zz = tz - 0.34 if st in ("hatch", "van", "suv", "kombi") else tz - 0.25
    out.append((rect(-0.27, 0.27, zz, zz + 0.115, 0.012), "plast", 0.006))
    out.append((rect(-0.26, 0.26, zz + 0.01, zz + 0.105), "spz", 0.008))
    out.append((rect(0.22, 0.26, zz + 0.01, zz + 0.105), "spz_modra", 0.010))
    return out


# -------------------------------------------------------------------- okna
def okna(a: Auto):
    """[(mnohoúhelník v (x,T), je_boční)] – boční okna, čelní a zadní sklo."""
    p, L = a.p, a.L
    cd, rf, rr, rw = p["cowl"][0], p["rf"][0], p["rr"][0], p["rw"][0]
    dB, dCt, dCb, dQ = p["okna"]
    lo, hi = 4.06, 4.93
    van = p["styl"] == "van"
    d0 = cd + (0.16 if van else 0.30)
    bok = a.xt((d0, lo), (d0 + 0.02, hi), (dCt, hi), (dCb, lo), r=0.045)
    sloupek = a.xt((dB - 0.045, 3), (dB - 0.045, 6), (dB + 0.045, 6), (dB + 0.045, 3))
    bocni = [g for g in casti(bok.difference(sloupek))]
    if dQ:
        q = a.xt((dCt + 0.085, lo), (dCt + 0.085, hi), (dQ - 0.12, hi), (dQ, lo), r=0.045) if dQ - dCt > 0.3 else \
            a.xt((dCt + 0.075, lo), (dCt + 0.075, 4.75), (dQ, lo + 0.05), r=0.02)
        bocni += list(casti(q))
    celni = a.xt((cd + 0.04, 5.9), (cd + 0.10, 8.1), (rf - 0.01, 8.1), (rf + 0.05, 5.9), r=0.03)
    zadni = a.xt((rr + 0.03, 5.95), (rr + 0.01, 8.1), (rw - 0.05, 8.1), (rw - 0.02, 5.95), r=0.03)
    return bocni, [celni, zadni], sloupek.intersection(a.xt((dB - 0.05, lo), (dB - 0.05, hi), (dB + 0.05, hi), (dB + 0.05, lo)))


def vyrezy_kol(a: Auto, extra=0.0):
    out = []
    for x in (a.xf, a.xr):
        r = a.Ra + extra
        g = elipsa(x, a.R, r, r, 40).union(box(x - r, -0.2, x + r, a.R))
        out.append(a.z_boku(g))
    return unary_union(out)


# -------------------------------------------------------------------- celé auto
def karoserie(a: Auto, lod=0):
    p, L = a.p, a.L
    M = Mesh()
    xe = a.mrizka_x({0: 0.085, 1: 0.24, 2: 0.75}[lod])
    te = {0: np.arange(0, 8.01, 0.5), 1: np.array([0, 1, 2, 3, 4, 5, 6, 7, 8.0]), 2: np.array([0, 2, 3, 5, 6, 8.0])}[lod]
    cela = box(0, 0, L, 8 * KT)
    arch = vyrezy_kol(a)
    bocni, predni_zadni, bsl = okna(a)
    vsechna_okna = unary_union(bocni + predni_zadni)
    sklo = "sklo" if lod == 0 else "sklo_dalka"
    zbytek = cela.difference(arch)
    cd = p["cowl"][0]

    def ber(g, mat, lift=0.0):
        """Vykreslí část plochy a odečte ji od zbytku laku."""
        nonlocal zbytek
        g = g.intersection(zbytek)
        a.plocha(M, g, mat, xe, te, lift)
        zbytek = zbytek.difference(g)

    ber(vsechna_okna, sklo)
    if lod < 2:
        ramecky = unary_union([g.buffer(0.022, quad_segs=2) for g in bocni]).union(
            unary_union([g.buffer(0.018, quad_segs=2) for g in predni_zadni]))
        dCt, dCb, dQ = p["okna"][1:]
        if dQ and p["styl"] != "van":       # začerněný sloupek mezi zadními dveřmi a zadním okénkem
            ramecky = ramecky.union(a.xt((dCt - 0.03, 4.08), (dCt - 0.03, 4.9), (dCt + 0.11, 4.9), (dCt + 0.11, 4.08))
                                    .difference(vsechna_okna))
        ber(ramecky.union(bsl), "plast")
    if lod == 0:
        # spáry dveří, kapoty a pátých dveří
        dB, dCt, dCb, dQ = p["okna"]
        zs = lambda d: a.rameno(L - d) + 0.005
        d1 = max(cd + 0.12, p["FO"] + a.Ra + 0.04)
        zd = a.p["clear"] + 0.16
        cary = [[(L - d1 - 0.06, zs(d1 + 0.06)), (L - d1, zs(d1) - 0.2), (L - d1, zd), (L - dB, zd)],
                [(L - dB, zs(dB)), (L - dB, zd)]]
        zadni_dvere = min(dCb, p["FO"] + p["WB"] - a.Ra - 0.05)
        cary.append([(L - dB, zd), (L - zadni_dvere, zd), (L - zadni_dvere - 0.02, a.R + a.Ra * 0.55),
                     (L - max(dCb - 0.02, zadni_dvere), zs(dCb))])
        if p["styl"] == "van":
            cary.append([(L - dCt, zs(dCt)), (L - dCt, zd)])
        g = a.z_boku(unary_union([LineString(c).buffer(0.0045, cap_style="flat") for c in cary]), 0.04)
        ber(g, "tma", 0.0005)
        kapota = unary_union([a.xt((0.14, 5.55), (cd * 0.5, 5.75), (cd - 0.03, 5.62), (cd - 0.03, 5.60),
                                   (cd * 0.5, 5.73), (0.14, 5.53))])
        ber(kapota, "tma", 0.0005)
        for x in (L - dB + 0.20, L - dCb + 0.30):
            zk = a.rameno(x) - 0.085
            ber(a.z_boku(rect(x - 0.08, x + 0.08, zk - 0.018, zk + 0.018, 0.015)), "chrom" if p["plast"] else "tma", 0.004)
    # světlomety a zadní svítilny přetažené na bok
    nz, tz = p["nose"], p["tail"]
    if lod < 2:
        hl = a.z_boku(poly((L + 0.1, nz - 0.04), (L - 0.21, nz - 0.01), (L - 0.11, nz - 0.10), (L + 0.1, nz - 0.14)))
        ber(hl, "svetlo_kryt", 0.004)
        vys = 0.22 if p["styl"] in ("kombi", "suv", "hatch") else 0.16
        dz = 0.02 if p["styl"] == "van" else 0.0
        tl = a.z_boku(poly((-0.1, tz - 0.04 + dz), (0.12 if p["styl"] != "van" else 0.07, tz - 0.05 + dz),
                           (0.22 if p["styl"] != "van" else 0.09, tz - 0.09), (0.07, tz - vys), (-0.1, tz - vys)))
        ber(tl, "svetlo_zadni", 0.004)
    # spodní plasty a lemy blatníků
    if p["plast"] and lod < 2:
        lem = vyrezy_kol(a, 0.07)
        prah = a.z_boku(box(0, 0, L, p["clear"] + 0.24), 0.2)
        ber(lem.union(prah), "plast", 0.002)
    elif lod < 2:
        ber(box(0, 0, L, 0.55 * KT), "plast")
        ber(vyrezy_kol(a, 0.012), "tma")
    a.plocha(M, zbytek, "lak", xe, te)
    predek, zadek = predek_prvky(a), zadek_prvky(a)
    if lod == 2:
        predek = [q for q in predek if q[1] in ("svetlo_kryt",)]
        zadek = [q for q in zadek if q[1] in ("svetlo_zadni",)]
    elif lod == 1:
        predek = [q for q in predek if q[1] in ("svetlo_kryt", "plast", "spz")]
        zadek = [q for q in zadek if q[1] in ("svetlo_zadni", "plast", "spz")]
    a.celo(M, True, predek, "lak", lod)
    a.celo(M, False, zadek, "lak", lod)
    return M


def podbehy(a: Auto):
    """Tmavé podběhy a podlaha zespodu, ať není vidět skrz."""
    M = Mesh()
    for x in (a.xf, a.xr):
        y0 = a.W / 2 - 0.36
        uhly = np.linspace(math.radians(-15), math.radians(195), 15)
        r = a.Ra + 0.012
        for side in (1, -1):
            for u0, u1 in zip(uhly[:-1], uhly[1:]):
                P, N = [], []
                for u, y in ((u0, y0), (u1, y0), (u1, None), (u0, None)):
                    xx = x + r * math.cos(u)
                    zz = max(a.R + r * math.sin(u), a.spodek(x))
                    yy = y if y is not None else a.sirka(x) * 0.965
                    P.append(np.array((xx, side * yy, zz)))
                    N.append(np.array((-math.cos(u), 0, -math.sin(u))))
                M.tri(P[0], P[1], P[2], "tma", N[0], N[1], N[2])
                M.tri(P[0], P[2], P[3], "tma", N[0], N[2], N[3])
            n = np.array((0, side, 0.0))
            c = np.array((x, side * y0, a.R))
            for u0, u1 in zip(uhly[:-1], uhly[1:]):
                M.tri(c, np.array((x + r * math.cos(u0), side * y0, a.R + r * math.sin(u0))),
                      np.array((x + r * math.cos(u1), side * y0, a.R + r * math.sin(u1))), "tma", n, n, n)
    # spodek
    g = box(0.22, -(a.W / 2 - 0.16), a.L - 0.22, a.W / 2 - 0.16)
    for x in (a.xf, a.xr):
        for side in (1, -1):
            g = g.difference(rect(x - a.Ra, x + a.Ra, side * (a.W / 2 - 0.36), side * 2))
    for tri in trojuhelniky(g):
        n = np.array((0, 0, -1.0))
        M.tri(*[np.array((x, y, a.spodek(x) + 0.012)) for x, y in tri], "tma", n, n, n)
    return M


def interier(a: Auto, telo: Mesh):
    """Kabina pro pohled zevnitř. Vrátí (síť, údaje o místě řidiče); souřadnice jako karoserie před posunem."""
    p, L = a.p, a.L
    M = Mesh()
    cd, rf = p["cowl"][0], p["rf"]
    dB, dCt, dCb, dQ = p["okna"]
    W = a.W / 2
    van = p["styl"] == "van"
    suv = p["styl"] == "suv"
    # vnitřek karoserie nad pasem (aby nebylo vidět skrz střechu a sloupky)
    for (i, j, k), mat in zip(telo.f, telo.m):
        if mat not in ("lak", "plast"):
            continue
        P = [telo.v[q] for q in (i, j, k)]
        c = sum(P) / 3
        if c[2] < a.rameno(c[0]) - 0.02 or not 0.03 < c[0] < L - cd - 0.02 \
                or (c[0] > L - cd - 0.35 and abs(c[1]) < a.sirka(c[0]) - 0.17):     # tady je palubka
            continue
        N = [telo.n[q] for q in (i, j, k)]
        Q = [v - n * 0.018 for v, n in zip(P, N)]
        M.tri(Q[0], Q[2], Q[1], "strop", -N[0], -N[2], -N[1])
    zf = a.spodek(L / 2) + 0.14
    vz = np.array((0, 0, 1.0))
    xc = L - cd                                                   # pata čelního skla
    x_fw = min(xc + 0.02, a.xf - a.Ra - 0.01)                     # přední stěna nad blatníkem
    x_dv = a.xr + a.Ra + 0.02                                     # odkud dozadu zasahuje zadní podběh
    x_zad = max(L - dCb - 0.15, a.xr + 0.25) if not van else max(L - p["tail"] + 0.12, 0.14)
    yb = lambda x: a.sirka(x) - 0.085                             # líc boku v kabině
    y_podb = W - 0.36                                             # vnitřní stěna podběhu
    # podlaha až k bokům
    for x0, x1 in zip(np.linspace(x_dv, x_fw, 6)[:-1], np.linspace(x_dv, x_fw, 6)[1:]):
        M.quad((x0, -yb(x0), zf), (x1, -yb(x1), zf), (x1, yb(x1), zf), (x0, yb(x0), zf), "interier", vz)
    M.quad((x_zad, -y_podb, zf), (x_dv, -y_podb, zf), (x_dv, y_podb, zf), (x_zad, y_podb, zf), "interier", vz)
    # přední stěna a zadní stěna
    zd = a.pas(L - cd - 0.2)
    I.plocha(M, [(x_fw, -yb(x_fw), zf), (x_fw, yb(x_fw), zf), (x_fw, yb(x_fw), zd - 0.26), (x_fw, -yb(x_fw), zd - 0.26)],
             "tma", (-1, 0, 0))
    z_zad = a.rameno(x_zad + 0.1) - 0.06
    I.plocha(M, [(x_zad, -y_podb, zf), (x_zad, y_podb, zf), (x_zad, y_podb, z_zad), (x_zad, -y_podb, z_zad)],
             "interier", (1, 0, 0))
    # boky: výplně dveří a kryty zadních podběhů
    z_podb = a.R + a.Ra + 0.03
    xs = np.linspace(x_dv, x_fw, 9)
    for side in (1, -1):
        I.vypln_dveri(M, xs, [side * yb(x) for x in xs], zf, a.rameno, side)
        y0, y1 = side * y_podb, side * yb(x_dv)
        I.plocha(M, [(x_zad, y0, zf), (x_dv, y0, zf), (x_dv, y0, z_podb), (x_zad, y0, z_podb)], "interier", (0, -side, 0))
        M.quad((x_zad, y0, z_podb), (x_dv, y0, z_podb), (x_dv, y1, z_podb), (x_zad, y1, z_podb), "interier", vz)
        I.plocha(M, [(x_dv, y0, zf), (x_dv, y1, zf), (x_dv, y1, z_podb), (x_dv, y0, z_podb)], "interier", (1, 0, 0))
        xz = np.linspace(x_zad, x_dv, 4)
        for x0, x1 in zip(xz[:-1], xz[1:]):
            n = (0, -side, 0)
            I.plocha(M, [(x0, side * yb(x0), z_podb), (x1, side * yb(x1), z_podb), (x1, side * yb(x1), a.rameno(x1)),
                         (x0, side * yb(x0), a.rameno(x0))], "interier", n)
    zs = zf + (0.40 if van else 0.22 if suv else 0.17)            # výška sedáku
    top = min(a.H - 0.33, zs + 0.64)
    x = L - dB
    for strana in (1, -1):
        for x0, x1 in ((x, min(x + 0.95, x_fw - 0.12)), (max(x - 0.80, x_dv), x - 0.06)):
            if x1 - x0 > 0.45:
                xm = (x0 + x1) / 2
                I.doplnky_dveri(M, x0, x1, strana * (yb(xm) - 0.002), a.rameno(xm), strana)
    # palubní deska, přístroje, pedály
    w = a.sirka(xc - 0.2) - 0.09
    tach, lic = I.palubka(M, xc, zd, w, zf, obrazovka=p["id"] != "felicia")
    # uzavření mezery mezi deskou a čelním sklem
    horni = a.top(xc - 0.03)
    ys = np.linspace(-w - 0.02, w + 0.02, 11)
    hrana = [horni - (horni - a.rameno(xc - 0.03)) * (abs(y) / (w + 0.02)) ** 2 - 0.012 for y in ys]
    for y0, y1, h0, h1 in zip(ys[:-1], ys[1:], hrana[:-1], hrana[1:]):
        M.quad((xc - 0.20, y0, zd - 0.01), (xc - 0.015, y0, max(h0, zd - 0.04)), (xc - 0.015, y1, max(h1, zd - 0.04)),
               (xc - 0.20, y1, zd - 0.01), "plast", vz)
    I.pedaly(M, x_fw - 0.02, 0.37, zf, spojka=True)
    # sedadla
    for y in (0.37, -0.37):
        I.sedadlo(M, x, y, zf, zs, top)
    I.konzola(M, x - 0.02, lic + 0.06, zf)
    if dCb - dB > 0.55:
        x2 = L - dCb
        yz = W - 0.38
        M.box(x2 + 0.10, x2 + 0.58, -yz, yz, zf, zs + 0.03, "sedadlo", 0.06)
        M.slab(poly((x2 + 0.18, zs), (x2 + 0.02, top - 0.06), (x2 - 0.10, top - 0.06), (x2 + 0.04, zs - 0.03), r=0.035),
               -(W - 0.22), W - 0.22, "sedadlo")
        for y in (0.40, -0.40):
            M.slab(rect(x2 - 0.09, x2 + 0.02, top - 0.04, top + 0.10, 0.035), y - 0.11, y + 0.11, "sedadlo")
    # plato za zadními sedadly
    if not van:
        x1 = L - dCb + 0.02
        x0 = max(L - p["rw"][0] - 0.02, 0.1)
        if x1 - x0 > 0.08:
            z = a.rameno(x0 + 0.1) - 0.06
            M.quad((x0, -(W - 0.2), z), (x1, -(W - 0.2), z), (x1, W - 0.2, z), (x0, W - 0.2, z), "interier", vz)
    # zrcátko a stínítka pod čelním okrajem střechy
    xr = L - rf[0]
    I.zrcatko(M, xr + 0.015, rf[1] - 0.105)
    for y in (0.36, -0.36):
        M.box(xr - 0.13, xr - 0.01, y - 0.19, y + 0.19, rf[1] - 0.062, rf[1] - 0.045, "strop", 0.006)
    # místo řidiče
    oko = np.array((x + 0.09, 0.37, min(a.H - 0.23, zs + 0.74)))
    # volant tak vysoko, aby bylo na přístroje vidět nad jeho středem
    vx = oko[0] + 0.44
    vz_v = oko[2] - (oko[2] - tach[2]) * (vx - oko[0]) / (tach[0] - oko[0]) - 0.095
    volant = np.array((vx, 0.37, min(max(vz_v, oko[2] - 0.42), oko[2] - 0.27)))
    I.ovladace_u_volantu(M, volant)
    kabina = dict(oko=oko, volant=volant, rucicka=tach)
    return M, kabina


def doplnky(a: Auto, lod=0):
    """Zrcátka, anténa, ližiny, stěrače."""
    p, L = a.p, a.L
    M = Mesh()
    cd = p["cowl"][0]
    x = L - cd - 0.20
    zp = a.pas(x)
    van = p["styl"] == "van"
    for side in (1, -1):
        y = side * (a.W / 2 + 0.085)
        vyska = 0.20 if van else 0.115
        mat = "plast" if van else "lak"
        g = poly((x - 0.07, zp + 0.06), (x + 0.03, zp + 0.055), (x + 0.085, zp + 0.09), (x + 0.06, zp + 0.06 + vyska),
                 (x - 0.04, zp + 0.075 + vyska), (x - 0.07, zp + 0.05 + vyska), r=0.02)
        M.slab(g, y - 0.095, y + 0.095, mat)
        M.tube([(x + 0.02, side * (a.sirka(x) * 0.93), zp + 0.02), (x, y - side * 0.08, zp + 0.07)], 0.022, "plast", 6)
        if lod == 0:
            n = np.array((-1.0, 0, 0))
            M.quad((x - 0.074, y - 0.082, zp + 0.068), (x - 0.074, y + 0.082, zp + 0.068),
                   (x - 0.074, y + 0.082, zp + 0.045 + vyska), (x - 0.074, y - 0.082, zp + 0.045 + vyska), "chrom", n)
    if lod:
        return M
    xa = L - p["rr"][0] + 0.12
    za = a.top(xa)
    M.slab(poly((xa - 0.09, za - 0.01), (xa + 0.11, a.top(xa + 0.11) - 0.008), (xa - 0.04, za + 0.065),
                (xa - 0.075, za + 0.065)), -0.016, 0.016, "plast")
    if p["liziny"]:
        x0, x1 = L - p["rr"][0] + 0.05, L - p["rf"][0] - 0.12
        for side in (1, -1):
            body = []
            for xx in np.linspace(x0, x1, 9):
                q, _ = a.bod(xx, 6.25)
                body.append((xx, side * q[1], q[2] + 0.04))
            a0, a1 = body[0], body[-1]
            body = [(a0[0] - 0.09, a0[1], a0[2] - 0.045)] + body + [(a1[0] + 0.09, a1[1], a1[2] - 0.045)]
            M.tube(body, 0.017, "chrom" if p["styl"] != "kombi" else "plast", 6)
    # stěrače
    for y0, y1 in ((0.58, 0.02), (-0.02, -0.55)):
        d = cd + 0.07
        q = []
        for y, dd in ((y0, 0.0), (y1, 0.05)):
            xx = L - d - dd
            q.append((xx, y, a.top(xx) + 0.012 - 0.02 * (abs(y) / (a.W / 2)) ** 2))
        M.tube(q, 0.008, "plast", 5)
    return M


def kolo(R, sirka, paprsky, lod=0):
    """Kolo se středem v počátku, osa Y, vnější strana +Y."""
    M = Mesh()
    w = sirka / 2
    seg = {0: 28, 1: 12, 2: 8}[lod]      # násobek 4, ať se kolo dotýká země
    if lod == 2:
        M.lathe([(0, -w), (R, -w), (R, w), (0, w)], "pryz", seg)
        return M
    M.lathe([(R * 0.66, -w + 0.012), (R * 0.90, -w), (R, -w + 0.035), (R, w - 0.035), (R * 0.90, w), (R * 0.66, w - 0.008)],
            "pryz", seg)
    y = w - 0.012
    if lod == 1:
        M.lathe([(R * 0.66, y - 0.004), (0, y)], "disk", seg)
        M.lathe([(0, -w + 0.02), (R * 0.66, -w + 0.02)], "tma", seg)
        return M
    M.lathe([(R * 0.66, y - 0.004), (R * 0.645, y + 0.004), (R * 0.60, y - 0.006), (R * 0.575, y - 0.06)], "disk", seg)
    M.lathe([(R * 0.575, y - 0.06), (0, y - 0.06)], "tma", seg)
    M.lathe([(R * 0.40, y - 0.05), (0.05, y - 0.048)], "brzda", seg)
    M.lathe([(0, -w + 0.02), (R * 0.66, -w + 0.02)], "tma", seg)
    for i in range(paprsky):
        u = 2 * math.pi * i / paprsky + math.pi / 2
        c, sn = math.cos(u), math.sin(u)
        sirs = min(0.062, 2.2 * R * 0.6 / paprsky * 0.62)
        body = [(0.04, -sirs * 0.42), (R * 0.60, -sirs * 0.5), (R * 0.60, sirs * 0.5), (0.04, sirs * 0.42)]
        M.slab(poly(*[(r * c - t * sn, r * sn + t * c) for r, t in body]), y - 0.028, y - 0.006, "disk")
    M.lathe([(0.075, y - 0.03), (0.065, y - 0.002), (0.028, y + 0.006), (0, y + 0.006)], "disk", 14)
    return M


def postav(p, lod=0):
    """Vrátí (karoserie, kolo, umístění kol, místo řidiče, kabina) – v metrech, počátek uprostřed délky na zemi.

    Kabina (jen lod 0, jinak None) je zvlášť: dict(sit, oko, volant, rucicka)."""
    a = Auto(p)
    telo = karoserie(a, lod)
    kabina = None
    if lod == 0:
        vnitrek, kabina = interier(a, telo)
        telo.add(podbehy(a))
    if lod < 2:
        telo.add(doplnky(a, lod))
    k = kolo(a.R, p["pneu"], p["paprsky"], lod)
    y = a.W / 2 - p["pneu"] / 2 - 0.035
    kola = [dict(nazev=n, x=x - a.L / 2, y=side * y, z=a.R, otoceno=side < 0)
            for n, x, side in (("LP", a.xf, 1), ("PP", a.xf, -1), ("LZ", a.xr, 1), ("PZ", a.xr, -1))]
    posun = np.array((-a.L / 2, 0, 0))
    telo.v = [v + posun for v in telo.v]
    if kabina:
        vnitrek.v = [v + posun for v in vnitrek.v]
        kabina = {n: v + posun for n, v in kabina.items()}
        kabina["sit"] = vnitrek
    ridic = (a.L - p["okna"][0] + 0.16 - a.L / 2, 0.37, a.spodek(a.L / 2) + 0.30)
    return telo, k, kola, ridic, kabina
