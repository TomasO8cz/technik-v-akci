"""Trolejbusy a autobusy DPMB. Míry: DPMB a výrobci (délka, šířka, rozvor), ostatní z bočních nákresů a fotek."""
from spolecne import *

VOZY = {}


def vuz(f):
    VOZY[f.__name__.lstrip("_").replace("_", "-")] = f
    return f


def kola(M, S, w, xs, z0, r=.52, R=.478, ring=.03, zc=None, twin=()):
    """Výřezy podběhů, kola a vnitřky; vrací obdélníky k vyříznutí z podlahy."""
    zc = zc or R
    o = []
    for x in xs:
        if ring:
            S.side(arch(x, r + ring, zc, z0), "podvozek", .002)
        S.side(arch(x, r, zc, z0), HOLE)
        for s in (1, -1):
            road_wheel(M, x, s, w, R, twin=x in twin)
            wheel_well(M, x, s, w, r, z0 + .02, zc)
        o.append(box(x - r, -w - .1, x + r, -w + .62)); o.append(box(x - r, w - .62, x + r, w + .1))
    return o


def lano(M, xb, zb, zt, L=6.1, gap=.30, x=-.03, z=1.35):
    """Lanko a navíječ sběrače na zádi."""
    dx = math.sqrt(L ** 2 - (zt - zb) ** 2)
    for s in (1, -1):
        t = .93
        M.tube([(xb - dx * t, s * gap, zb + (zt - zb - .06) * t), (x - .03, s * .32, z + .12)], .008, "podvozek", 4, cap=False)
        M.box(x - .09, x + .02, s * .32 - .07, s * .32 + .07, z - .14, z + .13, "podvozek", .02)


def svetlo(S, y, z, r, which="f", mat="svetla_predni", d=.012):
    """Kulatý světlomet: rámeček, parabola, jádro."""
    S.end(ell(y, z, r + .014, n=16), "podvozek", d, which)
    S.end(ell(y, z, r, n=16), "kov", d + .003, which)
    S.end(ell(y, z, r * .62, n=14), mat, d + .006, which)


def spz(S, which, z=.44):
    S.end(rect(-.275, .275, z - .07, z + .07, .015), "podvozek", .010, which, mirror=False)
    S.end(rect(-.255, .255, z - .053, z + .053, .012), "bila", .013, which, mirror=False)


# ---------------- SOR NS 12 / NS 18 / TNS 12, Škoda 32Tr ----------------
def sor_ns(vid, nazev, cislo, trolej=False, kloub=False, madla=True, **info):
    W = 1.275
    L = 18.75 if kloub else 12.0
    F = L - 12.0                                   # posun přední části proti 12m vozu
    top = 3.20 if trolej else 3.0
    bok = simp(sm([(.03, .30), (.004, .46), (0, .7), (0, 1.4), (.008, 2.2), (.022, 2.6), (.05, 2.70), (.11, 2.755), (.22, 2.782), (.36, 2.79)]), .002)
    ze = 2.5
    zt = lambda z: 2.5 + (z - 2.5) * (top - 2.5) / .7 if z > 2.5 else z
    nos = dict(plan=sm([(0, 0), (.004, .3), (.016, .6), (.042, .85), (.082, 1.03), (.135, 1.155), (.21, 1.225), (.33, 1.262), (.52, 1.275)], 4),
               prof=simp(sm([(.16, .30), (.07, .40), (.02, .7), (0, 1.05), (.012, 1.4), (.045, 1.9), (.10, 2.25), (.17, 2.5), (.28, zt(2.75)), (.44, zt(2.95)), (.68, zt(3.1)), (.98, zt(3.18)), (1.35, top)]), .003), D=3.25)
    zad = dict(plan=sm([(0, 0), (.004, .4), (.02, .8), (.05, 1.02), (.11, 1.17), (.2, 1.245), (.34, 1.275)], 4),
               prof=simp(sm([(.03, .30), (0, .55), (0, .85), (.012, 1.3), (.045, 1.9), (.10, 2.35), (.165, 2.72), (.20, 2.9), (.25, 2.975), (.36, 3.0)]), .003), D=3.0)
    zs = zt

    def predek(S, on="LR"):
        X = lambda x: x + F
        ven = [(10.35, zs(3.215)), (10.8, zs(3.17)), (11.15, zs(3.02)), (11.42, zs(2.80)), (11.6, zs(2.6)), (11.72, 2.33), (11.82, 1.95), (11.88, 1.5), (11.905, 1.07), (11.89, .74), (11.82, .54), (11.70, .43), (11.55, .41)]
        dov = [(11.53, .6), (11.68, .61), (11.79, .72), (11.835, .95), (11.83, 1.4), (11.775, 1.9), (11.67, 2.3), (11.5, zs(2.56)), (11.25, zs(2.78)), (10.95, zs(2.95)), (10.5, zs(3.1)), (10.05, zs(3.2)), (10.0, zs(3.6))]
        ven, dov = sm(ven[::-1], 3)[::-1], sm(dov, 3)
        S.side(poly((X(11.5), .6), (X(12.5), .6), (X(12.5), 2.62), (X(11.5), 2.62)), "cerna")
        S.side(poly((X(11.52), .28), (X(12.5), .28), (X(12.5), 4), *[(X(a), b) for a, b in ven[:1]], *[(X(a), b) for a, b in ven]), "cerna")
        S.side(poly((X(10.35), 4), *[(X(a), b) for a, b in ven], *[(X(a), b) for a, b in dov]), "cervena", .004)
        S.side(poly((X(11.64), .68), *[(X(a - .014), b) for a, b in dov if .70 < b < 2.3 and a > 11.64], (X(11.64), 2.30)), "sklo", -.003)
        # čelo
        S.end(poly((-.01, 1.08), (.5, 1.14), (.9, 1.25), (1.07, 1.36), (1.075, 1.8), (1.045, 2.3), (.97, 2.52), (.78, zs(2.70)), (.45, zs(2.78)), (-.01, zs(2.80))), "sklo", -.002)
        S.end(rect(-.78, .78, 2.27, 2.56, .03), "displej", .003, mirror=False)
        S.end(poly((-.01, .655), (.42, .76), (.80, .925), (1.0, 1.10), (1.07, 1.16), (.98, 1.155), (.72, 1.03), (.40, .87), (-.01, .755)), "seda", .008)
        S.end(Polygon(sm([(.66, .84), (.80, .97), (.96, 1.09), (1.09, 1.155), (1.17, 1.15), (1.205, 1.08), (1.205, .9), (1.17, .72), (1.09, .62), (.98, .585), (.88, .60), (.81, .68), (.77, .80), (.66, .84)], 3)).buffer(0), "seda", .010)
        svetlo(S, .925, .845, .062); svetlo(S, 1.06, .745, .055)
        S.end(line(sm([(.90, 1.0), (1.02, 1.055), (1.12, 1.05), (1.155, .96), (1.15, .82)], 3), .02), "svetla_predni", .014)
        S.end(poly((-.01, .645), (.42, .75), (.78, .905), (.79, .72), (.70, .5), (.60, .405), (.48, .405), (.40, .49), (-.01, .49)), "cervena", .004)
        spz(S, "f", .42)
        S.end(line([(.05, 1.12), (.62, 1.26)], .026), "podvozek", .012, mirror=False)
        S.end(line([(-.62, 1.19), (-.02, 1.13)], .026), "podvozek", .012, mirror=False)
        S.end(text(cislo, .10, .62, .955), "bila", .004, mirror=False)

    def zadek(S):
        S.side(poly((-.5, .28), (.34, .28), (.34, 1.655), (.34, 2.76), (.34, 4), (-.5, 4)), "cerna")
        S.side(poly((-.5, .85), (.335, .85), (.335, 1.65), (-.5, 1.65)), "seda")
        S.side(poly((-.5, 1.66), (.34, 1.66), (.34, 4), (-.5, 4)), "cerna")
        S.end(rect(-1.0, 1.0, .40, .84, .03), "tmavoseda", .006, "r", mirror=False)
        S.end(poly((-.01, .86), (1.0, .86), (1.0, 1.62), (.5, 1.55), (-.01, 1.50)), "bila", .004, "r")
        S.end(rect(-.95, .25, 1.72, 2.52, .05), "sklo", -.004, "r", mirror=False)
        for i in range(11):
            S.end(rect(.36, .92, 1.76 + i * .068, 1.79 + i * .068), "podvozek", -.012, "r", mirror=False)
        for z, m in ((1.0, "svetla_zadni"), (1.24, "oranzova"), (1.48, "svetla_zadni")):
            S.end(ell(1.12, z, .075, n=14), "podvozek", .008, "r")
            S.end(ell(1.12, z, .06, n=14), m, .016, "r")
        S.end(ell(1.06, 2.70, .045, n=12), "svetla_zadni", .012, "r")
        spz(S, "r", .97)
        S.side(poly((-.5, .1), (-.5, .44), (0, .435), (1.2, .302), (1.2, .1)), HOLE)

    def pas(S, a, b, on="LR"):
        S.side(rect(a, b, 0, .41), "cerna", 0, on)
        S.side(rect(a, b, .41, .87), "cervena", 0, on)
        S.side(rect(a, b, 1.14, 2.67), "cerna", 0, on)

    def dv(S, x, prah):
        dvere(S, x, x + 1.365, .325, 2.41, "R", 2, okraj=.12, sg0=.61, sg1=2.155, pruh="zluta", prah=prah, spodek=(.6, "cervena"))
        if madla:
            for a in (-.095, .03):
                S.side(rect(x + .6825 + a, x + .6825 + a + .062, .62, 2.29, .01), "bila", .012, "R")

    def okna(S, seznam, on):
        for a, b, v in seznam:
            if v:
                okno(S, a, b, 1.25, 2.32, on, vent=1.975, t=.03)
            else:
                okno(S, a, b, 1.25, 2.32, on)

    def cast(x0, x1, pr, zd, dvere_x, okna_r, okna_l, osy, spary):
        M = Mesh()
        S = Shell(x0, x1, W, bok, ze, front=nos if pr else None, rear=zad if zd else None)
        pas(S, .34 if zd else x0 - .1, x1 + .1 if not pr else 11.56 + F)
        if zd:
            S.side(poly((.33, 1.10), (.85, 1.10), *sm([(.84, 1.14), (.74, 1.18), (.64, 1.31), (.565, 1.55), (.52, 1.9), (.43, 2.68)], 3), (.33, 2.68)), "bila")
            S.side(poly((.33, .2), *sm([(.335, .87), (.36, .68), (.44, .52), (.57, .43), (.74, .405)], 3), (.95, .2)), "cerna")
        if pr:
            q = [(9.28, 1.145), (9.5, 1.13), (9.68, 1.05), (9.80, .9), (9.90, .74), (10.0, .64), (10.12, .605), (10.3, .6), (11.56, .6), (11.56, 1.2), (9.28, 1.2)]
            S.side(poly(*[(a + F, b) for a, b in q]), "cerna")
            S.side(poly(*[(a + F, b) for a, b in [(10.5, 2.67), (11.0, 2.66), (11.56, 2.62), (11.56, 2.7), (10.5, 2.7)]]), "bila")
        okna(S, okna_r, "R"); okna(S, okna_l, "L")
        for x, p in dvere_x:
            dv(S, x, p)
        for x in spary:
            spara(S, x, .41, 1.14)
        if pr:
            S.side(rect(10.22 + F, 11.5 + F, 1.17, 2.30, .06), "sklo", -.004, "L")
            S.side(rect(10.82 + F, 10.85 + F, 1.17, 2.30), "cerna", .003, "L")
            for on in "LR":
                S.side(rect(7.17 + F, 8.86 + F, 2.45, 2.745, .02), "cerna", .03, on)
                S.side(rect(7.22 + F, 8.81 + F, 2.49, 2.715, .02), "displej", .032, on)
            t = text(cislo, .115, 10.0 + F, 1.385)
            S.side(t, "bila", .003, "R"); S.side(affinity.scale(affinity.translate(t, .06), -1, 1), "bila", .003, "L")
            S.side(ell(10.0 + F, 1.32, .055, .025, 10), "oranzova", .012)
            predek(S)
        if zd:
            S.side(rnd(poly((.50, 2.32), (1.04, 2.32), (1.04, 1.56), (.61, 1.61)), .04), "sklo", -.004, "R")
            zadek(S)
        blinkry(S, [x for x in ([.96, 2.72, 5.06] if zd else []) + ([7.78 + F, 10.02 + F] if pr else []) if x0 < x < x1], .49, rx=.06, rz=.028)
        wells = kola(M, S, W, osy, .30, twin=[x for x in osy if x < 9.2 + F])
        S.build(M, "bila")
        S.roof(M, "bila", ([(box(-1, -2, .36, 2), "cerna")] if zd else []) + ([(box(x1 - 1.62, -2, x1, 2), "cerna"), (box(x1 - 1.95, -2, x1 - 1.62, 2), "cervena")] if pr else []))
        S.floor(M, wells, None if not zd else lambda x: .30 + max(0, (1.2 - x) * .112) + .012)
        if pr:
            for s in (1, -1):
                M.tube([(11.30 + F, s * 1.20, 2.55), (11.6 + F, s * 1.33, 2.575), (11.95 + F, s * 1.36, 2.565), (12.16 + F, s * 1.32, 2.50), (12.27 + F, s * 1.28, 2.38)], [.055, .06, .06, .055, .05], "cerna", 10)
                p = rnd(poly((s * 1.12, 2.02), (s * 1.38, 2.02), (s * 1.42, 2.3), (s * 1.38, 2.48), (s * 1.18, 2.48), (s * 1.10, 2.3)), .06, 3)
                q = _k(M, p, 12.14 + F, 12.36 + F)
        return M, S

    def _k(M, p, a, b):
        from spolecne import _krabice_x
        _krabice_x(M, p, a, b, "cerna", .06, zad="sklo")

    if not kloub:
        okna_r = [(2.68, 4.18, 1), (4.30, 5.67, 1), (7.31, 8.82, 0), (8.94, 9.81, 0)]
        okna_l = [(1.22, 2.55, 0), (2.68, 4.18, 1), (4.30, 5.67, 1), (5.80, 7.18, 0), (7.31, 8.82, 1), (8.94, 9.98, 0)]
        M, S = cast(0, 12.0, True, True, [(1.2, "zluta"), (5.815, "seda"), (10.18, "zluta")], okna_r, okna_l, [3.39, 9.28],
                    [4.27, 7.19, 8.36, 10.17])
        # zadní boční okénko
        cl = [Clanek(M, 0, 12.0, napravy=[3.39, 9.28])]
        MR = M
    else:
        MF, SF = cast(8.5, L, True, False, [(12.565, "seda"), (16.93, "zluta")],
                      [(8.60, 9.30, 0), (9.42, 10.86, 1), (10.98, 12.42, 1), (14.06, 15.57, 0), (15.69, 16.56, 0)],
                      [(8.60, 9.30, 0), (9.42, 10.86, 1), (10.98, 12.42, 1), (12.55, 13.93, 0), (14.06, 15.57, 1), (15.69, 16.73, 0)],
                      [10.13, 16.03], [9.36, 10.92, 14.0, 15.1, 12.5])
        MR, SR = cast(0, 6.84, False, True, [(1.2, "zluta"), (4.62, "seda")], [(2.68, 4.50, 1), (6.08, 6.74, 0)],
                      [(1.22, 2.55, 0), (2.68, 4.18, 1), (4.30, 5.67, 1), (5.80, 6.74, 0)], [3.38], [4.57, 6.03])
        SF.cap(MF, 8.5, -1); SR.cap(MR, 6.84, 1)
        zc = (6.84 + 8.5) / 2
        bellows(MF, 8.5, zc, 1.235, .33, 2.98, .16, 10, .05, "seda")
        bellows(MR, 6.84, zc, 1.235, .33, 2.98, .16, 10, .05, "seda", drum=False)
        cl = [Clanek(MF, 8.5, L, napravy=[10.13, 16.03]), Clanek(MR, 0, 6.84, napravy=[3.38])]
    # střecha
    Mp = cl[0].M
    if trolej:
        strecha_box(Mp, 5.35, 10.2, .93, 2.77, 3.175, "bila", .32, .10, sk2=.5)
        for x in (7.12, 8.64):
            Mp.box(x - .006, x + .006, -.8, .8, 3.17, 3.18, "podvozek")
        strecha_box(Mp, 2.75, 4.5, .85, 2.77, 3.02, "bila", .12, .06)
        mrizka(Mp, 3.0, 4.2, .5, 3.02, n=6)
        trolley_poles(Mp, 5.75, 3.31, 5.5)
        lano(Mp, 5.75, 3.31, 5.5)
        for s in (1, -1):
            Mp.tube([(.42, s * .30, 2.9), (.42, s * .30, 3.22), (.42, s * .42, 3.28)], .018, "podvozek", 6)
    else:
        for (M, a) in ([(MR, 3.35)] if not kloub else [(MR, 3.4), (Mp, 11.2)]):
            strecha_box(M, a, a + 2.0, .85, 2.77, 2.98, "bila", .12, .06)
            mrizka(M, a + .3, a + 1.7, .5, 2.98, n=7)
        if kloub:
            strecha_box(Mp, 13.6, 14.6, .5, 2.77, 2.84, "seda", .06, .02)
    for M in {id(c.M): c.M for c in cl}.values():
        pass
    # poslední okénko na zádi (jen vpravo skosené) je v kresbě pásu
    return Vuz(vid, "trolejbus" if trolej else "bus", nazev, cl, displej_celo=(L - .12, 0, 2.415, 1.56, .29), displej_bok=(8.015 + F, 1.31, 2.60, 1.59, .225), **info)


@vuz
def tns12():
    return sor_ns("tns12", "SOR TNS 12", "3068", trolej=True, pocet_2025=12)


@vuz
def _32tr():
    return sor_ns("32tr", "Škoda 32Tr", "3314", trolej=True, madla=False, pocet_2025=40)


@vuz
def ns12():
    return sor_ns("ns12", "SOR NS 12", "7689", pocet_2025=51)


@vuz
def ns18():
    return sor_ns("ns18", "SOR NS 18", "2690", kloub=True, pocet_2025=0)
