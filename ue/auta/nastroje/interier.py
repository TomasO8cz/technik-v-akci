"""Díly kabiny pro pohled zevnitř, společné pro osobní auta, kamiony i servisní dodávku.

Souřadnice jako u aut: metry, x dopředu, y doleva (řidič sedí v +y), z nahoru.
Volant a ručička tachometru jsou samostatné sítě s počátkem v ose otáčení (osa = vlastní X), ať je hra může točit.
"""
import math

import numpy as np
import shapely
from shapely.geometry import Polygon

from sit import Mesh, casti, elipsa, poly, rect, trojuhelniky

SKLON_VOLANTU = 22          # vrch věnce je dál od řidiče
SKLON_PRISTROJU = 12        # přístrojový štít se dívá mírně nahoru k očím
UHLY = (-120, 120)          # ručička: nula vlevo dole, maximum vpravo dole (stupně od svislice)
MAX_KMH = 220


def deska_x(M, g, x0, x1, mat):
    """Obrys v rovině (y, z) vytažený v ose x (čelem k řidiči nebo dopředu)."""
    x0, x1 = min(x0, x1), max(x0, x1)
    for q in casti(g):
        r = np.array(shapely.geometry.polygon.orient(q, 1).exterior.coords)[:-1]
        for a, b in zip(r, np.roll(r, -1, 0)):
            e = b - a
            M.quad((x0, a[0], a[1]), (x0, b[0], b[1]), (x1, b[0], b[1]), (x1, a[0], a[1]), mat, (0, e[1], -e[0]))
        for t in trojuhelniky(q):
            for x, sg in ((x0, -1), (x1, 1)):
                n = np.array((sg, 0.0, 0.0))
                M.tri(*[(x, y, z) for y, z in t], mat, n, n, n)


def plocha(M, body, mat, smer):
    """Vypuklý mnohoúhelník v prostoru natočený lícem po směru `smer`."""
    for i in range(1, len(body) - 1):
        M.quad(body[0], body[i], body[i + 1], body[i + 1], mat, smer)


def natoceny(dil, stred, sklon_deg):
    """Díl postavený kolem počátku přenese na `stred` a skloní kolem příčné osy (kladně = vrch dopředu)."""
    c, s = math.cos(math.radians(sklon_deg)), math.sin(math.radians(sklon_deg))
    R = np.array(((c, 0, s), (0, 1, 0), (-s, 0, c)))
    M = Mesh()
    M.add(dil)
    M.v = [R @ v + stred for v in M.v]
    M.n = [R @ n for n in M.n]
    return M


def volant(r=0.185):
    M = Mesh()
    M.tube([(0, r * math.sin(u), r * math.cos(u)) for u in np.linspace(0, 2 * math.pi, 28, endpoint=False)], 0.017,
           "pryz", 8, closed=True)
    for y, z in ((r, 0.012), (-r, 0.012), (0, -r)):                       # ramena vlevo, vpravo a dolů
        M.tube([(0.012, y * 0.3, z * 0.3), (0.004, y * 0.97, z * 0.97)], 0.016, "plast", 6)
    deska_x(M, rect(-0.065, 0.065, -0.048, 0.045, 0.025), -0.018, 0.025, "plast")
    deska_x(M, elipsa(0, 0, 0.022, n=14), -0.022, -0.017, "chrom")
    M.tube([(0.02, 0, 0), (0.15, 0, 0)], 0.032, "plast", 8)              # sloupek
    return M


def rucicka(delka=0.047, uhel=0.0):
    """uhel = natočení kolem vlastní osy X (0 = nahoru, kladně po směru hodin z pohledu řidiče)."""
    c, s = math.cos(math.radians(uhel)), math.sin(math.radians(uhel))
    M = Mesh()
    deska_x(M, poly(*[(y * c - z * s, y * s + z * c) for y, z in
                      ((-0.004, -0.010), (0.004, -0.010), (0.0012, delka), (-0.0012, delka))]), -0.004, -0.002,
            "svetlo_zadni")
    deska_x(M, elipsa(0, 0, 0.008, n=10), -0.007, -0.002, "chrom")
    return M


def _cifernik(M, x, y, z, r, dilku):
    """Ciferník v rovině kolmé na x, čelem dozadu; y, z = střed."""
    deska_x(M, elipsa(y, z, r, n=28), x, x + 0.012, "tma")
    M.tube([(x - 0.001, y + r * math.sin(u), z + r * math.cos(u)) for u in np.linspace(0, 2 * math.pi, 32, endpoint=False)],
           0.0035, "chrom", 6, closed=True)
    for i in range(dilku + 1):
        u = math.radians(UHLY[0] + (UHLY[1] - UHLY[0]) * i / dilku)     # po směru hodin z pohledu řidiče
        smer = np.array((-math.sin(u), math.cos(u)))                    # řidič má vpravo -y
        kolmo = np.array((smer[1], -smer[0])) * (0.0022 if i % 2 == 0 else 0.0012)
        a, b = np.array((y, z)) + smer * r * (0.68 if i % 2 == 0 else 0.76), np.array((y, z)) + smer * r * 0.89
        plocha(M, [(x - 0.0015, *(a - kolmo)), (x - 0.0015, *(b - kolmo)), (x - 0.0015, *(b + kolmo)),
                   (x - 0.0015, *(a + kolmo))], "spz", (-1, 0, 0))


def pristrojovy_stit(M, stred, y_ridic):
    """Tachometr a otáčkoměr se stříškou. Vrací střed tachometru (tam patří ručička)."""
    st = Mesh()
    deska_x(st, rect(-0.15, 0.15, -0.07, 0.065, 0.04), 0.008, 0.05, "plast")
    _cifernik(st, 0.0, -0.068, 0.0, 0.056, 22)          # rychlost vpravo, po 10 km/h
    _cifernik(st, 0.0, 0.068, 0.0, 0.056, 8)            # otáčky vlevo
    st.add(rucicka(uhel=-85), (-0.001, 0.068, 0.0))      # otáčky na volnoběhu
    deska_x(st, rect(-0.016, 0.016, -0.012, 0.022, 0.004), -0.001, 0.009, "obrazovka")
    # stříška nad přístroji
    for u0, u1 in zip(np.linspace(-1, 1, 9)[:-1], np.linspace(-1, 1, 9)[1:]):
        y0, y1 = 0.165 * u0, 0.165 * u1
        z0, z1 = 0.058 + 0.028 * math.sqrt(max(1 - u0 * u0, 0)), 0.058 + 0.028 * math.sqrt(max(1 - u1 * u1, 0))
        st.quad((-0.018, y0, z0), (0.06, y0, z0), (0.06, y1, z1), (-0.018, y1, z1), "plast", (0, 0, 1))
        st.quad((-0.018, y0, z0 - 0.006), (-0.018, y1, z1 - 0.006), (0.06, y1, z1 - 0.006), (0.06, y0, z0 - 0.006),
                "plast", (0, 0, -1))
        st.quad((-0.018, y0, z0 - 0.006), (-0.018, y0, z0), (-0.018, y1, z1), (-0.018, y1, z1 - 0.006), "plast",
                (-1, 0, 0))
    posun = np.array((stred[0], y_ridic, stred[2]))
    M.add(natoceny(st, posun, SKLON_PRISTROJU))
    c, s = math.cos(math.radians(SKLON_PRISTROJU)), math.sin(math.radians(SKLON_PRISTROJU))
    r = np.array((0.0, -0.068, 0.0))
    return posun + (c * r[0] + s * r[2], r[1], -s * r[0] + c * r[2])


def _vyust(M, x, y, z, sirka=0.11):
    deska_x(M, rect(y - sirka / 2, y + sirka / 2, z - 0.027, z + 0.027, 0.012), x - 0.004, x + 0.01, "tma")
    for dz in (-0.012, 0.004, 0.018):
        deska_x(M, rect(y - sirka / 2 + 0.008, y + sirka / 2 - 0.008, z + dz - 0.0025, z + dz + 0.0025), x - 0.007,
                x, "chrom")


def palubka(M, xc, zd, w, zf, y_ridic=0.37, obrazovka=True):
    """Palubní deska: xc = pata čelního skla, zd = výška vrchu desky, w = poloviční šířka uvnitř.

    Vrací střed tachometru a líc desky (x), kam se věší volant.
    """
    lic = xc - 0.34
    M.slab(poly((xc + 0.03, zd - 0.03), (xc - 0.21, zd - 0.005), (lic + 0.02, zd - 0.05), (lic, zd - 0.10),
                (lic + 0.04, zd - 0.30), (xc, zd - 0.34)), -w, w, "interier")
    for y0, y1 in ((-w + 0.01, y_ridic - 0.17), (y_ridic + 0.17, w - 0.01)):
        if y1 - y0 > 0.03:
            deska_x(M, rect(y0, y1, zd - 0.150, zd - 0.137), lic - 0.006, lic + 0.02, "chrom")
    tach = pristrojovy_stit(M, (lic - 0.012, 0, zd - 0.062), y_ridic)
    # střed: obrazovka, výdechy, ovladače topení
    if obrazovka:
        deska_x(M, rect(-0.14, 0.14, zd - 0.125, zd + 0.045, 0.012), lic - 0.022, lic + 0.03, "plast")
        deska_x(M, rect(-0.128, 0.128, zd - 0.115, zd + 0.035, 0.006), lic - 0.025, lic - 0.02, "obrazovka")
    else:                                                       # starší auto: jen rádio
        deska_x(M, rect(-0.095, 0.095, zd - 0.125, zd - 0.070, 0.006), lic - 0.012, lic + 0.03, "plast")
        deska_x(M, rect(-0.055, 0.035, zd - 0.108, zd - 0.090), lic - 0.015, lic - 0.011, "tma")
        deska_x(M, elipsa(0.065, zd - 0.099, 0.014, n=12), lic - 0.022, lic - 0.011, "chrom")
    for y in (-0.21, -w + 0.11, w - 0.09):
        _vyust(M, lic - 0.004, y, zd - 0.085)
    _vyust(M, lic - 0.002, 0.0, zd - 0.17, 0.20)
    deska_x(M, rect(-0.13, 0.13, zd - 0.27, zd - 0.205, 0.008), lic - 0.008, lic + 0.03, "plast")
    for y in (-0.08, 0.0, 0.08):
        deska_x(M, elipsa(y, zd - 0.237, 0.021, n=14), lic - 0.026, lic - 0.006, "chrom")
    M.slab(poly((lic + 0.02, zd - 0.28), (xc - 0.08, zd - 0.28), (xc - 0.10, zf), (lic - 0.02, zf), (lic - 0.02, zd - 0.42)),
           -0.13, 0.13, "plast")
    # schránka spolujezdce
    for z in (zd - 0.175, zd - 0.285):
        deska_x(M, rect(-w + 0.14, -0.26, z, z + 0.004), lic + 0.001 + (zd - 0.1 - z) * 0.2 - 0.004, lic + 0.06, "tma")
    return tach, lic


def pedaly(M, x, y, zf, spojka=True):
    for dy, s, h in ((0.10, 0.075, 0.10),) * spojka + ((-0.01, 0.10, 0.09), (-0.13, 0.055, 0.17)):
        deska_x(M, rect(y + dy - s / 2, y + dy + s / 2, zf + 0.05, zf + 0.05 + h, 0.012), x - 0.015, x, "plast")
        M.tube([(x - 0.008, y + dy, zf + 0.06 + h), (x + 0.07, y + dy, zf + 0.12 + h)], 0.009, "tma", 5)


def sedadlo(M, x, y, zf, zs, top, sirka=0.48):
    """x = zadní hrana sedáku, zs = výška sedáku, top = vrch opěradla."""
    s = sirka / 2
    M.box(x + 0.06, x + 0.46, y - 0.15, y + 0.15, zf, zs - 0.07, "plast", 0.02)
    M.slab(rect(x + 0.02, x + 0.52, zs - 0.09, zs + 0.005, 0.04), y - s + 0.07, y + s - 0.07, "sedadlo")
    for b in (-1, 1):
        M.slab(rect(x + 0.02, x + 0.53, zs - 0.09, zs + 0.045, 0.045), y + b * s, y + b * (s - 0.075), "sedadlo")
        M.slab(poly((x + 0.10, zs), (x - 0.05, top - 0.03), (x - 0.18, top - 0.03), (x - 0.02, zs - 0.03), r=0.04),
               y + b * s, y + b * (s - 0.065), "sedadlo")
    M.slab(poly((x + 0.06, zs - 0.02), (x - 0.10, top), (x - 0.19, top), (x - 0.02, zs - 0.04), r=0.03),
           y - s + 0.06, y + s - 0.06, "sedadlo")
    for b in (-1, 1):
        M.tube([(x - 0.14, y + b * 0.055, top - 0.01), (x - 0.15, y + b * 0.055, top + 0.07)], 0.009, "chrom", 5)
    M.slab(rect(x - 0.22, x - 0.10, top + 0.05, top + 0.21, 0.05), y - 0.13, y + 0.13, "sedadlo")


def konzola(M, x0, x1, zf, auto=False):
    """Středový tunel od zad předních sedadel k palubce: řadicí páka, ruční brzda, loketní opěrka."""
    M.box(x0, x1, -0.11, 0.11, zf, zf + 0.13, "interier", 0.03)
    xr = x1 - 0.20
    M.tube([(xr, 0, zf + 0.12), (xr - 0.05, 0, zf + 0.29)], 0.012, "chrom", 6)
    M.box(xr - 0.085, xr - 0.025, -0.028, 0.028, zf + 0.27, zf + 0.34, "pryz", 0.022)
    M.tube([(x0 + 0.20, -0.05, zf + 0.13), (x0 + 0.40, -0.05, zf + 0.21)], 0.017, "plast", 6)
    M.box(x0, x0 + 0.24, -0.095, 0.095, zf + 0.13, zf + 0.27, "sedadlo", 0.035)
    for x in (xr - 0.20, xr - 0.30):
        M.tube([(x + 0.04 * math.cos(u), 0.04 * math.sin(u), zf + 0.132)
                for u in np.linspace(0, 2 * math.pi, 16, endpoint=False)], 0.006, "chrom", 5, closed=True)


def zrcatko(M, x, z):
    deska_x(M, rect(-0.10, 0.10, z - 0.030, z + 0.030, 0.024), x, x + 0.03, "plast")
    deska_x(M, rect(-0.089, 0.089, z - 0.022, z + 0.022, 0.018), x - 0.003, x, "chrom")
    M.tube([(x + 0.02, 0, z + 0.03), (x + 0.04, 0, z + 0.075)], 0.008, "plast", 5)


def ovladace_u_volantu(M, stred):
    """Páčky blinkrů a stěračů (nehýbou se s volantem)."""
    for b in (-1, 1):
        M.tube([stred + (0.09, b * 0.03, -0.035), stred + (0.06, b * 0.17, -0.02)], 0.011, "plast", 6)


def vypln_dveri(M, xs, ys, zf, pas, strana):
    """Vnitřní výplň boku podél bodů (x, y); strana +1 vlevo, -1 vpravo; pas(x) = spodek oken."""
    n = np.array((0.0, -strana, 0.0))
    for x0, x1, y0, y1 in zip(xs[:-1], xs[1:], ys[:-1], ys[1:]):
        h0, h1 = pas(x0) - 0.005, pas(x1) - 0.005
        M.quad((x0, y0, zf), (x1, y1, zf), (x1, y1, h1), (x0, y0, h0), "interier", n)
        M.tube([(x0, y0 - strana * 0.006, h0), (x1, y1 - strana * 0.006, h1)], 0.012, "plast", 6)


def doplnky_dveri(M, x0, x1, y, zp, strana):
    """Loketní opěrka, klika a reproduktor na jedněch dveřích (x0 < x1, y = líc výplně, zp = spodek okna)."""
    ya, yb = y, y - strana * 0.06
    M.box(x0 + 0.08, x1 - 0.14, min(ya, yb), max(ya, yb), zp - 0.25, zp - 0.20, "sedadlo", 0.018)
    M.box(x1 - 0.30, x1 - 0.18, min(y, y - strana * 0.014), max(y, y - strana * 0.014), zp - 0.125, zp - 0.095,
          "chrom", 0.012)
    for r, mat, d in ((0.085, "plast", 0.006), (0.055, "tma", 0.009)):
        M.slab(elipsa(x1 - 0.20, zp - 0.40, r, n=20), y, y - strana * d, mat)
