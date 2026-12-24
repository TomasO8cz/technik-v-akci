"""Autobusy a trolejbusy DPMB druhé řady: Iveco Urbanway, SOR NBG 12 a ICN 9,5, Solaris Urbino 18, Škoda 26Tr, 27Tr, 31Tr, Crossway.
Míry: DPMB a výrobci (délka, šířka, rozvor), ostatní z bočních nákresů a fotek."""
from spolecne import *
from spolecne import _krabice_x
from silnicni import kola, lano, spz

VOZY = {}


def vuz(f):
    VOZY[f.__name__.lstrip("_")] = f
    return f


class Typ:
    """Tvar karoserie a kresba společná všem vozům jedné řady."""
    W, ze, z0 = 1.275, 2.6, .33
    kol = dict(r=.52, R=.48, ring=.03)
    podlaha = None                                  # výška podlahy podle x (zvednutá záď)
    zadni_strecha, predni_strecha = [], []

    def __init__(s, **k):
        s.__dict__.update(k)


def dil(T, x0, x1, F=0, predek=False, zadek=False, okna=(), okna_l=None, dv=(), osy=(), dvoj=(), navic=None, cislo=""):
    """Jeden článek: pásy, okna, dveře, čela, kola, střecha a podlaha."""
    M = Mesh()
    S = Shell(x0, x1, T.W, T.bok, T.ze, front=T.nos if predek else None, rear=T.zad if zadek else None)
    T.pas(S, x0 - .1, x1 + .1, F, predek, zadek)
    for on, sez in (("R", okna), ("L", okna if okna_l is None else okna_l)):
        for o in sez:
            T.okno(S, on, *o)
    for d in dv:
        T.dvere(S, *d)
    if navic:
        navic(S)
    if zadek:
        T.zadek(S, cislo)
    if predek:
        T.predek(S, F, cislo)
    w = kola(M, S, T.W, osy, T.z0, twin=dvoj, **T.kol)
    S.build(M, "bila")
    z = ([(g, m) for g, m in T.zadni_strecha] if zadek else []) + ([(affinity.translate(g, F), m) for g, m in T.predni_strecha] if predek else [])
    S.roof(M, "bila", z)
    S.floor(M, w, T.podlaha if zadek else None)
    return M, S


def spojka(MF, SF, MR, SR, xf, xr, w, z0, z1, mat="svetleseda", folds=10):
    """Uzavření čel a měch mezi předním (od xf) a zadním (do xr) článkem."""
    SF.cap(MF, xf, -1); SR.cap(MR, xr, 1)
    c = (xf + xr) / 2
    bellows(MF, xf, c, w, z0, z1, .16, folds, .05, mat)
    bellows(MR, xr, c, w, z0, z1, .16, folds, .05, mat, drum=False)


def oblouky(S, x0, x1, okr, zt, zb, mat, t=.032, on="R"):
    """Zaoblená madla na skle dvoukřídlých dveří."""
    m = (x0 + x1) / 2
    for a, b in ((x0 + okr, m - okr), (x1 - okr, m + okr)):
        S.side(line(sm([(a, zt), (a + (b - a) * .35, zt - .02), (a + (b - a) * .72, zt - (zt - zb) * .34), (a + (b - a) * .93, zt - (zt - zb) * .72), (b, zb)], 4), t), mat, -.006, on)


def zrcatka(M, x, y, z, xk, yk, zk, w=.20, h=.42, r=.03, d=.12, strany=(1, -1)):
    """Zrcátka na ohnutých ramenech: uchycení (x, y, z), střed horní hrany krabičky (xk, yk, zk)."""
    for s in strany:
        M.tube([(x, s * y, z), ((x + xk) / 2, s * (y + yk) / 2, max(z, zk) + .03), (xk - .01, s * yk, zk + .04), (xk, s * yk, zk - .05)], r, "cerna", 7)
        _krabice_x(M, rnd(rect(s * yk - w / 2, s * yk + w / 2, zk - h, zk), .05, 3), xk - d / 2, xk + d / 2, "cerna", .03, zad="sklo")


def cisla(S, t, h, x, z, mat, on="LR"):
    cislo_vozu(S, t, h, x, z, mat, on)


def kopule(M, x0, x1, w, z0, z1, mat="bila", s0=.2, s1=.2, c=.08, y=0.0):
    strecha_box(M, x0, x1, w, z0, z1, mat, s0, c, y, sk2=s1)


# ---------------- Iveco Urbanway 12 / 18 (CNG i nafta) ----------------
def _uw():
    T = Typ(W=1.25, ze=2.66, z0=.33, kol=dict(r=.53, R=.48, ring=.045))
    T.bok = simp(sm([(.025, .33), (.004, .47), (0, .8), (0, 1.3), (.012, 2.0), (.03, 2.45), (.05, 2.66), (.10, 2.765), (.20, 2.83), (.36, 2.85)]), .002)
    T.nos = dict(plan=sm([(0, 0), (.008, .35), (.028, .65), (.062, .87), (.115, 1.03), (.20, 1.15), (.32, 1.22), (.50, 1.25)], 4),
                 prof=simp(sm([(.10, .33), (.035, .45), (0, .60), (.01, .8), (.03, 1.1), (.058, 1.3), (.075, 1.6), (.105, 2.0), (.15, 2.4), (.19, 2.66), (.23, 2.765), (.33, 2.83), (.55, 2.85)]), .002), D=2.4)
    T.zad = dict(plan=sm([(0, 0), (.004, .5), (.018, .85), (.05, 1.05), (.10, 1.16), (.18, 1.225), (.30, 1.25)], 4),
                 prof=simp(sm([(.03, .33), (0, .5), (0, .9), (.01, 1.5), (.035, 2.1), (.07, 2.66), (.11, 2.775), (.2, 2.835), (.36, 2.85)]), .002), D=2.2)
    T.podlaha = lambda x: .33 + max(0, (.88 - x) * .15) + .012
    T.zadni_strecha = []

    def pas(S, a, b, F, pr, zd):
        S.side(rect(a, b, 0, .785), "cervena")
        S.side(rect(.09 if zd else a, 11.57 + F if pr else b, 1.30, 2.66), "cerna")
        S.side(rect(a, b, .782, .797), "podvozek", -.003)
    T.pas = pas

    def okn(S, on, a, b, typ=0):
        if typ == 2:                                # okno s bočním displejem nahoře
            okno(S, a, b, 1.35, 2.07, on)
            S.side(rect(a, b, 2.13, 2.47, .03), "podvozek", .004, on)
            S.side(rect(a + .05, b - .05, 2.18, 2.43, .02), "displej", .006, on)
        else:
            okno(S, a, b, 1.35, 2.44, on, vent=2.13 if typ == 1 else None, t=.02)
    T.okno = okn

    def dv(S, a, b):
        dvere(S, a, b, .36, 2.40, "R", 2, okraj=.125, sg0=.53, sg1=2.19, r=.05, prah="seda")
        oblouky(S, a, b, .125, 1.50, .98, "oranzova")
        S.side(rect(a, b, 2.40, 2.66), "cerna", .002, "R")
        S.side(rect((a + b) / 2 - .10, (a + b) / 2, 2.52, 2.555), "svetla_zadni", .01, "R")
        S.side(rect((a + b) / 2, (a + b) / 2 + .10, 2.52, 2.555), "svetla_predni", .01, "R")
    T.dvere = dv

    def predek(S, F, cislo):
        X = lambda x: x + F
        S.side(rect(X(10.02), X(11.60), 1.21, 1.31), "cerna", 0, "L")
        S.side(rect(X(10.12), X(11.50), 1.26, 2.44, .07), "sklo", -.004, "L")
        S.side(rect(X(10.80), X(10.83), 1.26, 2.44), "cerna", .003, "L")
        S.side(poly((X(11.62), 1.215), (X(12.6), 1.215), (X(12.6), 2.77), (X(11.62), 2.77)), "cerna")
        S.side(rnd(poly((X(11.70), 1.29), (X(11.865), 1.29), (X(11.80), 2.33), (X(11.70), 2.33)), .03), "sklo", -.004)
        S.side(poly((X(11.50), .787), (X(12.6), .787), (X(12.6), .803), (X(11.5), .803)), "bila")
        S.side(poly((X(11.70), .20), (X(12.6), .20), (X(12.6), 1.2), (X(11.70), 1.2)), "bila")
        S.side(poly((X(11.56), 0), (X(12.6), 0), (X(12.6), .785), (X(11.56), .785)), "cervena")
        # čelní sklo přes celou šířku, displej a stěrače
        S.end(poly((-.01, 1.255), (.55, 1.27), (.92, 1.31), (1.05, 1.36), (1.085, 1.46), (1.08, 2.1), (1.045, 2.62), (.98, 2.70), (.80, 2.735), (-.01, 2.745)), "sklo", -.002)
        S.end(rect(-.86, .86, 2.40, 2.67, .03), "displej", .003, mirror=False)
        S.end(line([(.04, 1.30), (.40, 1.34), (.80, 1.50)], .024), "podvozek", .014, mirror=False)
        S.end(line([(-.76, 1.34), (-.35, 1.33), (.0, 1.43)], .024), "podvozek", .014, mirror=False)
        # maska, světla, nárazník
        S.end(poly((-.01, .605), (.50, .60), (.60, .555), (.665, .44), (.72, .30), (.75, .30), (.705, .48), (.695, .60), (.735, .70), (.95, .735), (1.12, .768), (1.12, .82), (-.01, .82)), "bila", .001)
        S.end(poly(*sm([(-.01, .935), (.25, .945), (.48, .99), (.66, 1.07), (.76, 1.14)], 4), (.60, 1.165), (-.01, 1.17)), "seda", .010)
        S.end(rect(-.32, .32, 1.02, 1.12, .02), "tmavoseda", .013, mirror=False)
        S.end(rnd(poly((.70, .735), (1.115, .755), (1.12, .925), (.725, .905)), .025), "podvozek", .010)
        S.end(rnd(poly((.72, .75), (1.10, .77), (1.105, .91), (.74, .89)), .02), "svetla_predni", .013)
        svetlo(S, .82, .82, .05, d=.015); svetlo(S, .975, .83, .05, d=.015)
        S.end(rnd(poly((.735, .925), (1.12, .945), (1.135, 1.13)), .02), "tmavoseda", .010)
        S.end(ell(1.055, .995, .042, n=12), "oranzova", .015)
        svetlo(S, .985, .545, .045, d=.010)
        spz(S, "f", .46)
        S.end(text(cislo, .11, -.45, .70), "cervena", .004, mirror=False)
    T.predek = predek

    def zadek(S, cislo):
        S.side(poly((-.5, .80), (.075, .80), (.075, 2.67), (-.5, 2.67)), "bila")
        spara(S, .085, .45, 2.55)
        for on in "LR":
            for i in range(6):
                S.side(rect(.20, .76, 1.46 + i * .13, 1.53 + i * .13), "podvozek", -.012, on)
        S.end(rnd(poly((-.86, 1.92), (.86, 1.92), (1.0, 2.08), (1.08, 2.62), (1.06, 2.70), (-1.06, 2.70), (-1.08, 2.62), (-1.0, 2.08)), .06), "cerna", .004, "r", mirror=False)
        S.end(rnd(poly((-.83, 1.97), (.83, 1.97), (.95, 2.11), (1.03, 2.56), (-1.03, 2.56), (-.95, 2.11)), .05), "sklo", -.003, "r", mirror=False)
        S.end(rnd(poly((-1.02, 1.68), (1.02, 1.68), (.98, 1.1), (.74, .60), (-.74, .60), (-.98, 1.1)), .03), "podvozek", -.004, "r", mirror=False)
        S.end(rnd(poly((-1.005, 1.665), (1.005, 1.665), (.965, 1.105), (.73, .615), (-.73, .615), (-.965, 1.105)), .03), "bila", 0, "r", mirror=False)
        S.end(rect(-.5, .5, .635, .80, .03), "seda", -.008, "r", mirror=False)
        lampa = poly(*sm([(1.215, 1.12), (1.20, 1.24), (1.10, 1.33), (1.075, 1.12), (.99, .90), (.79, .615)], 3), *sm([(1.02, .615), (1.13, .82), (1.19, .98)], 3))
        S.end(lampa.buffer(.012), "podvozek", .008, "r")
        S.end(lampa.intersection(box(0, 0, 2, .82)), "svetla_zadni", .015, "r")
        S.end(lampa.intersection(box(0, .835, 2, .93)), "bila", .015, "r")
        S.end(lampa.intersection(box(0, .945, 2, 1.05)), "oranzova", .015, "r")
        S.end(lampa.intersection(box(0, 1.065, 2, 2)), "svetla_zadni", .015, "r")
        S.end(ell(.90, 2.635, .09, .03, 12), "svetla_zadni", .012, "r")
        spz(S, "r", .715)
        S.end(affinity.scale(text(cislo, .11, .62, 1.48), -1, 1, origin=(0, 0)), "cervena", .004, "r", mirror=False)
        S.side(poly((-.5, .1), (-.5, .53), (0, .455), (.88, .332), (.88, .1)), HOLE)
    T.zadek = zadek
    return T


def urbanway(vid, nazev, cislo, kloub=False, cng=True, **info):
    T = _uw()
    F = 5.93 if kloub else 0.0
    L = 11.98 + F

    def sp(S):
        cisla(S, cislo, .115, 8.95 + F, 1.14, "cervena")
        blinkry(S, [x for x in (.55, 2.62, 4.42, 6.42, 8.3 + F, 10.0 + F) if S.x0 < x < S.x1], .62)
        for x in (6.95 + F, 8.51 + F):
            spara(S, x, .35, 1.30)
        if S.x0 < 1:
            spara(S, .88, .40, 1.3, "L"); spara(S, 2.55, .35, 1.3)
    if not kloub:
        ok = [(2.56, 3.85, 1), (3.95, 4.50, 0), (6.33, 6.92, 0), (7.05, 8.46, 1), (8.57, 9.87, 2)]
        ol = [(1.02, 2.42, 0), (2.56, 3.85, 1), (3.95, 5.20, 0), (5.32, 6.92, 1), (7.05, 8.46, 1), (8.57, 9.87, 0)]
        M, S = dil(T, 0, L, 0, True, True, ok, ol, [(.88, 2.39), (4.65, 6.17), (10.05, 11.56)], [3.17, 9.27], [3.17], sp, cislo)
        MF = MR = M
        cl = [Clanek(M, 0, L, napravy=[3.17, 9.27])]
    else:
        ok = [(9.13, 10.55, 1), (10.65, 11.20, 0), (13.08, 14.38, 1), (14.48, 15.80, 2)]
        ol = [(9.13, 10.55, 1), (10.65, 11.75, 0), (11.87, 12.95, 1), (13.08, 14.38, 1), (14.48, 15.80, 0)]
        MF, SF = dil(T, 8.63, L, F, True, False, ok, ol, [(11.38, 12.90), (15.98, 17.49)], [9.85, 15.20], [9.85], sp, cislo)
        MR, SR = dil(T, 0, 7.05, 0, False, True, [(2.56, 3.87, 2), (3.98, 4.52, 0), (6.38, 6.94, 0)],
                     [(1.02, 2.42, 0), (2.56, 3.87, 1), (3.98, 5.45, 0), (5.57, 6.94, 1)], [(.88, 2.40), (4.70, 6.22)], [3.20], [3.20], sp, cislo)
        spojka(MF, SF, MR, SR, 8.63, 7.05, 1.21, .28, 3.0 if cng else 2.85)
        cl = [Clanek(MF, 8.63, L, napravy=[9.85, 15.20]), Clanek(MR, 0, 7.05, napravy=[3.20])]
    # střecha: nádrže CNG pod krytem, klimatizace, zadní nástavba motoru
    if cng and not kloub:
        kopule(M, 1.63, 6.17, 1.02, 2.80, 3.30, "bila", .18, .62, .16)
        for x in (3.1, 4.6):
            M.box(x - .006, x + .006, -.85, .85, 3.296, 3.304, "podvozek")
        kopule(M, 10.45, 11.35, .72, 2.80, 3.10, "bila", .18, .22, .08)
        mrizka(M, 10.7, 11.1, .4, 3.10, n=5)
    elif cng:
        kopule(MF, 8.63, 12.2, 1.02, 2.80, 3.30, "bila", .02, .62, .16)
        kopule(MR, 4.58, 7.05, 1.02, 2.80, 3.30, "bila", .45, .02, .16)
        MF.box(10.394, 10.406, -.85, .85, 3.296, 3.304, "podvozek")
        kopule(MF, 12.45, 14.75, .75, 2.80, 3.05, "bila", .2, .25, .08); mrizka(MF, 13.0, 14.3, .45, 3.05, n=8)
        kopule(MR, 2.05, 4.45, .75, 2.80, 3.05, "bila", .2, .2, .08); mrizka(MR, 2.5, 4.0, .45, 3.05, n=8)
        MF.box(16.2, 16.9, -.35, .35, 2.84, 2.885, "seda", .02)
    else:
        kopule(M, 6.5, 8.9, .75, 2.80, 3.08, "bila", .2, .25, .08); mrizka(M, 7.0, 8.4, .45, 3.08, n=8)
        for x in (2.9, 10.3):
            M.box(x, x + .72, -.36, .36, 2.84, 2.885, "seda", .02)
    if cng:
        kopule(MR, .26, 1.12, .95, 2.82, 3.06, "cerna", .05, .42, .06)
        mrizka(MR, .36, .70, .7, 3.06, n=4)
    else:
        kopule(MR, .28, 1.6, .8, 2.80, 2.96, "bila", .08, .35, .06)
        mrizka(MR, .35, 1.1, .5, 2.96, n=5)
    zrcatka(MF, L - .42, 1.02, 2.64, L + .075, 1.31, 2.50, .21, .46, .035, .15)
    return Vuz(vid, "bus", nazev, cl, displej_celo=(L - .13, 0, 2.535, 1.72, .27), displej_bok=(9.22 + F, 1.24, 2.305, 1.2, .25), **info)


@vuz
def uw12():
    return urbanway("uw12", "Iveco Urbanway 12 CNG", "7055", pocet_2025=56)


@vuz
def uw12d():
    return urbanway("uw12d", "Iveco Urbanway 12 (nafta)", "7470", cng=False, pocet_2025=15)


@vuz
def uw18():
    return urbanway("uw18", "Iveco Urbanway 18 CNG", "2039", kloub=True, pocet_2025=44)
