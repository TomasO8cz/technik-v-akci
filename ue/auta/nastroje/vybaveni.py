"""Vybavení elektrikáře do kabiny dodávky (jen pro podrobnou verzi). Metry, x dopředu, y doleva, z nahoru.

Žádné nápisy, loga ani žlutozelené kabely (ta barva patří jen ochrannému vodiči)."""
import math

import numpy as np

from sit import Mesh, elipsa, poly, rect
import interier as I

# nové materiály: barva, drsnost, kov, vlastní svit, krytí
MATERIALY = {
    "zluta": ("#e3ab10", .45, 0, 0, 1), "cervena": ("#b4231b", .4, 0, 0, 1), "modra": ("#1f5ca8", .45, 0, 0, 1),
    "hneda": ("#6b4226", .5, 0, 0, 1), "oranzova": ("#d8611a", .45, 0, 0, 1), "bila": ("#d9d9d4", .35, 0, 0, 1),
    "papir": ("#e6e2d6", .9, 0, 0, 1), "zelena": ("#2f8a45", .4, 0, 0, 1), "lcd": ("#9fb59a", .2, 0, .6, 1),
}


def kopule(M, x, y, z, rx, ry, h, mat, n=20, k=6):
    """Poloviční elipsoid (přilba)."""
    def bod(i, j):
        u, v = 2 * math.pi * i / n, .5 * math.pi * j / k
        p = np.array((rx * math.cos(u) * math.cos(v), ry * math.sin(u) * math.cos(v), h * math.sin(v)))
        nn = p / np.array((rx, ry, h)) ** 2
        return p + (x, y, z), nn / np.linalg.norm(nn)
    for i in range(n):
        for j in range(k):
            a, b, c, d = bod(i, j), bod(i + 1, j), bod(i + 1, j + 1), bod(i, j + 1)
            M.tri(a[0], b[0], c[0], mat, a[1], b[1], c[1])
            M.tri(a[0], c[0], d[0], mat, a[1], c[1], d[1])


def prstenec(M, x, y, z, r, tl, mat, otoc=0.0):
    M.tube([(x + r * math.cos(u) + .004 * math.sin(3 * u + otoc), y + r * math.sin(u), z + .003 * math.sin(2 * u + otoc))
            for u in np.linspace(0, 2 * math.pi, 40, endpoint=False)], tl, mat, 7, closed=True)


def sroubovak(M, x, y, z, smer, barva):
    d = np.array((math.cos(smer), math.sin(smer), 0.0))
    p = np.array((x, y, z))
    M.tube([p, p + d * .09], .013, barva, 9)
    M.tube([p + d * .012, p + d * .03], .0142, "pryz", 9)
    M.tube([p + d * .09, p + d * .19], .0042, "chrom", 6)


def vodic(M, body, mat, r=.0035, n=28):
    """Hladký kabel Bézierovou křivkou ze čtyř bodů."""
    a, b, c, d = (np.array(p) for p in body)
    t = np.linspace(0, 1, n)[:, None]
    M.tube((1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t ** 2 * c + t ** 3 * d, r, mat, 6)


def vybaveni(M, xc, zd, xs, ys, zs):
    """xc = pata čelního skla, zd = vrch desky; xs, ys, zs = zadní hrana, střed a vrch sedáku spolujezdce."""
    d, s = Mesh(), Mesh()
    _sedadlo(s, zs)
    M.add(s, (xs - .46, ys + .45, 0))
    _deska(d, zd)
    M.add(d, (xc - 1.60, 0, .012))
    _stred(M, xc - .34, zd)


def _sedadlo(M, zs):
    """Nářadí na sedadle; souřadnice pro sedadlo se zadní hranou x = .46 a středem y = -.45."""
    # kufr s nářadím na sedadle spolujezdce, na něm multimetr
    M.box(.60, .93, -.43, -.19, zs, zs + .10, "oranzova", .022)
    M.box(.60, .93, -.432, -.188, zs + .064, zs + .072, "pryz")
    for x in (.66, .83):
        M.box(x, x + .045, -.195, -.175, zs + .045, zs + .09, "chrom", .006)
    mz = zs + .10
    M.box(.66, .87, -.37, -.26, mz, mz + .048, "zluta", .016)
    M.box(.674, .856, -.359, -.271, mz + .048, mz + .054, "pryz", .003)
    M.box(.787, .845, -.350, -.280, mz + .054, mz + .056, "lcd")
    for yy in (-.335, -.295):
        M.box(.758, .772, yy - .009, yy + .009, mz + .054, mz + .059, "tma", .002)
    M.tube([(.727, -.315, mz + .054), (.727, -.315, mz + .070)], .024, "tma", 14)
    M.box(.725, .729, -.313, -.295, mz + .070, mz + .073, "bila")
    for yy, m in ((-.335, "cervena"), (-.295, "pryz")):
        M.tube([(.690, yy, mz + .054), (.690, yy, mz + .064)], .009, m, 8)
    vodic(M, [(.690, -.335, mz + .064), (.55, -.33, mz + .10), (.52, -.22, mz - .09), (.66, -.21, zs + .108)], "cervena")
    vodic(M, [(.690, -.295, mz + .064), (.57, -.27, mz + .11), (.55, -.19, mz - .07), (.71, -.20, zs + .108)], "pryz")
    for x0, x1, m in ((.66, .71, "cervena"), (.71, .76, "pryz")):
        M.tube([(x0, -.21 + (x0 - .66) * .2, zs + .112), (x0 + .09, -.205 + (x0 - .66) * .2, zs + .112)], .008, m, 8)
        M.tube([(x0 + .09, -.205 + (x0 - .66) * .2, zs + .112), (x0 + .125, -.203 + (x0 - .66) * .2, zs + .112)],
               .002, "chrom", 5)
    # přilba bez loga
    kopule(M, .74, -.60, zs + .025, .145, .12, .13, "bila")
    kopule(M, .755, -.60, zs + .022, .175, .14, .014, "bila", 24, 2)
    M.tube([(.61, -.60, zs + .06), (.66, -.60, zs + .135), (.74, -.60, zs + .162), (.82, -.60, zs + .135),
            (.87, -.60, zs + .06)], .012, "bila", 8)
    # svinuté kabely na sedadle
    for i, (m, r) in enumerate((("pryz", .105), ("modra", .098), ("pryz", .09), ("hneda", .083))):
        prstenec(M, .55 + .004 * i, -.57, zs + .012 + .014 * i, r, .0085, m, i * 1.7)


def _deska(M, zd):
    """Věci na desce; souřadnice pro patu čelního skla x = 1.55."""
    # deska: zakázkový list na podložce, šroubováky, držák s navigací
    z = zd - .004
    M.box(1.345, 1.50, -.56, -.34, z - .004, z + .006, "hneda", .002)
    M.box(1.355, 1.49, -.55, -.35, z + .006, z + .008, "papir")
    for i in range(7):
        M.box(1.465 - .015 * i, 1.468 - .015 * i, -.53, -.37 - .02 * (i % 3), z + .008, z + .0086, "tma")
    M.box(1.485, 1.50, -.49, -.41, z + .008, z + .016, "chrom", .003)
    sroubovak(M, 1.33, -.27, z + .012, -1.9, "cervena")
    sroubovak(M, 1.385, -.25, z + .012, -2.15, "zluta")


def _stred(M, lic, zd):
    # mapa na středové obrazovce (bez textu): ulice a trasa
    x = lic - .0265
    for yy in (-.075, -.01, .065):
        I.deska_x(M, rect(yy, yy + .004, zd - .105, zd + .025), x, x - .001, "spz")
    for z0 in (-.075, -.02):
        I.deska_x(M, rect(-.115, .115, zd + z0, zd + z0 + .004), x, x - .001, "spz")
    I.deska_x(M, rect(-.01, .034, zd - .075, zd - .069), x - .001, x - .002, "svetlo_zadni")
    I.deska_x(M, rect(.028, .034, zd - .075, zd - .016), x - .001, x - .002, "svetlo_zadni")
    # řada barevných tlačítek pod obrazovkou, výstražný trojúhelník
    for i, m in enumerate(("cervena", "zluta", "zelena", "modra", "bila", "bila")):
        yy = .105 - i * .042
        M.tube([(lic - .006, yy, zd - .143), (lic - .030, yy, zd - .143)], .0125, "tma", 12)
        M.tube([(lic - .030, yy, zd - .143), (lic - .040, yy, zd - .143)], .0105, m, 12)
