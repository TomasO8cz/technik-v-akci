"""Díly společné více vozům: okna, dveře, zrcátka, světla."""
import math
from vozy_lib import *


class Clanek:
    def __init__(s, M, x0, x1, **k):
        s.M, s.x0, s.x1, s.info = M, x0, x1, k


class Vuz:
    def __init__(s, id, typ, nazev, clanky, **k):
        s.id, s.typ, s.nazev, s.clanky, s.info = id, typ, nazev, clanky, k


def okno(S, x0, x1, z0, z1, on="LR", vent=None, split=True, r=.05, t=.022, ram=None):
    """Okno; vent = výška spodní hrany posuvné ventilačky."""
    if ram:
        S.side(rect(x0 - ram, x1 + ram, z0 - ram, z1 + ram, r + ram * .6), "cerna", 0.004, on)
    S.side(rect(x0, x1, z0, z1, r), "sklo", -.004, on)
    if vent:
        S.side(rect(x0 - .002, x1 + .002, vent - t, vent + t), "cerna", .003, on)
        if split:
            m = (x0 + x1) / 2
            S.side(rect(m - t * .7, m + t * .7, vent, z1 + .002), "cerna", .003, on)


def dvere(S, x0, x1, z0, z1, on="R", n=2, ram="cerna", okraj=.075, sg0=None, sg1=None, pricka=None, pruh=None, prah=None,
          spara=.018, r=.03, madlo=False, spodek=None):
    """Dveře s n křídly. pruh = materiál šikmých pásků, prah = materiál prahu, spodek = (výška, materiál)."""
    S.side(rect(x0, x1, z0, z1), ram, -.006, on)
    if spodek:
        S.side(rect(x0 + .03, x1 - .03, z0 + .02, spodek[0]), spodek[1], -.004, on)
    w = (x1 - x0) / n
    g0 = z0 + .22 if sg0 is None else sg0
    g1 = z1 - .17 if sg1 is None else sg1
    for i in range(n):
        a, b = x0 + i * w, x0 + (i + 1) * w
        kus = [(g0, g1)] if pricka is None else [(g0, pricka - .03), (pricka + .03, g1)]
        for p, q in kus:
            S.side(rect(a + okraj, b - okraj, p, q, r), "sklo", -.012, on)
        if pruh and n == 2:
            zz = g0 + (g1 - g0) * .52
            c = [(a + okraj, zz), (b - okraj, zz - .33)] if i == 0 else [(a + okraj, zz - .33), (b - okraj, zz)]
            S.side(line(c, .028), pruh, -.008, on)
    for i in range(1, n):
        S.side(rect(x0 + i * w - spara / 2, x0 + i * w + spara / 2, z0, z1), "podvozek", -.014, on)
    for x in (x0, x1):
        S.side(rect(x - .007, x + .007, z0, z1), "podvozek", -.012, on)
    S.side(rect(x0, x1, z1 - .007, z1 + .007), "podvozek", -.012, on)
    if prah:
        S.side(rect(x0 + .01, x1 - .01, z0 - .06, z0 + .005), prah, .012, on)


def dvere_skladaci(S, x0, x1, z0, z1, on="R", n=4, barva="seda", zm=None, sg0=None, sg1=None, tl=True):
    """Starší skládací dveře se čtyřmi úzkými křídly a dvojicí skel nad sebou."""
    S.side(rect(x0, x1, z0, z1), barva, -.02, on)
    w = (x1 - x0) / n
    zm = zm or (z0 + z1) / 2 + .02
    g0, g1 = sg0 or z0 + .16, sg1 or z1 - .1
    for i in range(n):
        a, b = x0 + i * w, x0 + (i + 1) * w
        for p, q in ((g0, zm - .05), (zm + .05, g1)):
            S.side(rect(a + .055, b - .055, p, q, .05), "cerna", -.018, on)
            S.side(rect(a + .072, b - .072, p + .017, q - .017, .04), "sklo", -.024, on)
        if i:
            S.side(rect(a - .009, a + .009, z0, z1), "podvozek", -.026, on)
    for x in (x0, x1):
        S.side(rect(x - .01, x + .01, z0, z1), "podvozek", -.024, on)
    S.side(rect(x0, x1, z0 - .035, z0 + .01), "zluta", .012, on)


def spara(S, x, z0, z1, on="LR", t=.009):
    S.side(rect(x - t / 2, x + t / 2, z0, z1), "podvozek", -.004, on)


def sparah(S, x0, x1, z, on="LR", t=.009):
    S.side(rect(x0, x1, z - t / 2, z + t / 2), "podvozek", -.004, on)


def blinkry(S, xs, z, on="LR", rx=.05, rz=.022):
    for x in xs:
        S.side(ell(x, z, rx, rz, 10), "oranzova", .008, on)


def zrcatko(M, x, y, z, s, w=.17, h=.30, out=.17, dx=.12, mat="cerna"):
    """Zrcátko na krátkém rameni; (x, y, z) = uchycení na skříni, s = strana."""
    yy = y + s * (out + w / 2)
    M.tube([(x - .02, y - s * .16, z - .01), (x + dx * .5, y + s * out * .45, z + .03), (x + dx, yy, z - .02)], .02, mat, 7)
    p = rnd(rect(yy - w / 2, yy + w / 2, z - h, z + .02), .05, 3)
    _krabice_x(M, p, x + dx - .05, x + dx + .05, mat, .02)


def _krabice_x(M, p, xa, xb, mat, c=.02, zad=None):
    """Obrys (y,z) vytažený v ose x (se sraženou přední hranou); zadní stěna z materiálu zad."""
    ring = np.array(shapely.geometry.polygon.orient(p, 1).exterior.coords)[:-1]
    cc = ring.mean(0)
    d = np.linalg.norm(ring - cc, axis=1, keepdims=True)
    inn = ring - (ring - cc) / d * c
    lay = [(inn, xa), (ring, xa + c), (ring, xb - c), (inn, xb)]
    n = len(ring)
    for (a, x0), (b, x1) in zip(lay[:-1], lay[1:]):
        for i in range(n):
            j = (i + 1) % n
            M.quad((x0, *a[i]), (x0, *a[j]), (x1, *b[j]), (x1, *b[i]), mat)
    for t in shapely.constrained_delaunay_triangles(Polygon(inn)).geoms:
        t = np.array(shapely.geometry.polygon.orient(t, 1).exterior.coords)[:3]
        M.tri(*[(xb, *q) for q in t], mat)
        M.tri(*[(xa, *q) for q in t[::-1]], zad or mat)


def strecha_box(M, x0, x1, w, z0, z1, mat="seda", sk=.12, c=.05, y=0.0, sk2=None):
    """Střešní kontejner se zkosenými čely."""
    M.slab(poly((x0, z0), (x1, z0), (x1 - (sk if sk2 is None else sk2), z1), (x0 + sk, z1)), y - w, y + w, mat, c)


def mrizka(M, x0, x1, w, z, mat="podvozek", n=5, y=0.0):
    """Větrací lamely na vršku kontejneru."""
    d = (x1 - x0) / n
    for i in range(n):
        M.box(x0 + i * d + d * .2, x0 + i * d + d * .75, y - w, y + w, z - .01, z + .012, mat, .004)


def otoc(M, xs):
    """Kopie sítě otočená o 180° kolem svislé osy v x = xs."""
    K = Mesh()
    for i in range(0, len(M.v), 1):
        x, y, z = M.v[i]
        K.v.append((2 * xs - x, -y, z))
        n = M.n[i]
        K.n.append(np.array((-n[0], -n[1], n[2])))
    K.f, K.m = list(M.f), list(M.m)
    return K


def spoj(*Ms):
    K = Mesh()
    for M in Ms:
        o = len(K.v)
        K.v += M.v; K.n += M.n; K.m += M.m
        K.f += [(a + o, b + o, c + o) for a, b, c in M.f]
    return K
