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
    w = []
    for o in osy:                                   # náprava: x, nebo (x, poloměr kola)
        k = dict(T.kol)
        if isinstance(o, tuple):
            k.update(r=k["r"] - k["R"] + o[1], R=o[1])
            o = o[0]
        w += kola(M, S, T.W, [o], T.z0, twin=dvoj, **k)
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


# ---------------- SOR NBG 12 a Škoda 31Tr (skříň SOR NB) ----------------
def _nb(trolej):
    T = Typ(W=1.25, ze=2.44, z0=.33, kol=dict(r=.525, R=.48, ring=.02))
    T.bok = simp(sm([(.02, .33), (.003, .46), (0, .7), (0, 1.3), (.010, 1.9), (.028, 2.44), (.048, 2.56), (.10, 2.68), (.20, 2.765), (.36, 2.80)]), .002)
    T.nos = dict(plan=sm([(0, 0), (.008, .35), (.03, .68), (.07, .92), (.13, 1.07), (.215, 1.17), (.33, 1.225), (.50, 1.25)], 4),
                 prof=simp(sm([(.09, .33), (.02, .43), (0, .60), (.012, .85), (.045, 1.05), (.075, 1.25), (.11, 1.8), (.155, 2.3), (.172, 2.44), (.20, 2.58), (.25, 2.675), (.42, 2.75), (.75, 2.80)]), .002), D=2.4)
    T.zad = dict(plan=sm([(0, 0), (.004, .5), (.02, .85), (.055, 1.05), (.11, 1.165), (.19, 1.225), (.32, 1.25)], 4),
                 prof=simp(sm([(.06, .33), (.015, .43), (0, .60), (.012, .80), (.035, .84), (.055, 1.5), (.09, 2.1), (.12, 2.44), (.155, 2.62), (.22, 2.74), (.36, 2.80)]), .002), D=2.2)
    T.podlaha = lambda x: float(np.interp(x, [0, .10, .28, .5, 1.2], [.55, .46, .405, .375, .335])) + .015
    T.zadni_strecha = []

    def pas(S, a, b, F, pr, zd):
        S.side(rect(a, b, 0, .80), "cervena")
        S.side(rect(.50 if zd else a, 11.77 + F if pr else b, 1.0, 2.44), "cerna")
        S.side(rect(.50 if zd else a, 11.77 + F if pr else b, 1.06, 1.075), "tmavoseda", .008)
    T.pas = pas

    def okn(S, on, a, b, typ=0, z0=1.385):
        if typ == 0:
            okno(S, a, b, z0, 2.38, on, r=.02)
            return
        okno(S, a, b, z0, 2.06 if typ == 1 else 2.11, on, r=.02)
        if typ == 1:
            m = (a + b) / 2
            S.side(rect(a, m - .012, 2.13, 2.38, .015), "sklo", -.004, on)
            S.side(rect(m + .012, b, 2.13, 2.38, .015), "sklo", .002, on)
        else:
            S.side(rect(a, b, 2.13, 2.38, .015), "displej", .006, on)
    T.okno = okn

    def dv(S, a, b, prah="svetleseda"):
        dvere(S, a, b, .36, 2.23, "R", 2, okraj=.118, sg0=.59, sg1=2.15, r=.02, pruh="oranzova", prah=prah)
        m = (a + b) / 2
        S.side(rect(m - .14, m, 2.315, 2.35), "svetla_zadni", .012, "R")
        S.side(rect(m, m + .14, 2.315, 2.35), "svetla_predni", .012, "R")
        S.side(ell(m + .20, 1.33, .062, n=12), "podvozek", .004, "R")
        S.side(ell(m + .20, 1.33, .047, n=12), "zluta", .007, "R")
    T.dvere = dv

    def predek(S, F, cislo):
        X = lambda x: x + F
        S.side(rect(X(10.22), X(11.62), 1.24, 2.38, .04), "sklo", -.004, "L")
        S.side(rect(X(10.86), X(10.89), 1.24, 2.38), "cerna", .003, "L")
        S.side(poly((X(11.76), 1.0), (X(12.9), 1.0), (X(12.9), 2.645), (X(12.0), 2.64), (X(11.90), 2.62), (X(11.82), 2.56), (X(11.76), 2.44)), "cerna")
        S.side(rnd(poly((X(11.80), 1.36), (X(11.90), 1.26), (X(12.06), 1.25), (X(11.97), 2.52), (X(11.88), 2.52), (X(11.80), 2.42)), .03), "sklo", -.004)
        S.end(poly((-.01, 1.29), (.60, 1.30), (.98, 1.33), (1.09, 1.42), (1.085, 2.1), (1.06, 2.52), (.99, 2.60), (-.01, 2.625)), "sklo", -.002)
        S.end(rect(-.88, .88, 2.28, 2.56, .03), "displej", .003, mirror=False)
        S.end(line([(.06, 1.22), (.50, 1.28), (.86, 1.46)], .024), "podvozek", .014, mirror=False)
        S.end(line([(-.86, 1.20), (-.45, 1.26), (-.08, 1.40)], .024), "podvozek", .014, mirror=False)
        # černá maska uprostřed, bílé rohy, světla
        S.end(rnd(poly((-.01, 1.03), (.62, 1.03), (.57, .92), (.47, .79), (.36, .745), (-.01, .725)), .0), "cerna", .004)
        S.end(poly((-.01, .915), (.20, .915), (.24, .955), (.52, .955), (.45, .84), (.34, .785), (-.01, .77)), "podvozek", .001)
        S.end(rnd(poly((.62, .60), (1.13, .635), (1.145, .775), (1.05, .795), (.64, .785)), .02), "podvozek", .007)
        S.end(rnd(poly((.635, .615), (1.115, .648), (1.13, .765), (1.05, .78), (.655, .77)), .02), "svetla_predni", .011)
        svetlo(S, .735, .695, .058, d=.013); svetlo(S, .895, .70, .055, d=.013)
        S.end(poly((.99, .655), (1.105, .663), (1.118, .755), (1.0, .765)), "oranzova", .014)
        S.end(rect(.62, .98, .435, .52, .03), "podvozek", -.004)
        svetlo(S, .69, .478, .032, d=.0); S.end(rect(.76, .95, .455, .50, .01), "svetla_predni", .002)
        spz(S, "f", .47)
        S.end(text(cislo, .115, .42, 1.02), "bila", .006, mirror=False)
    T.predek = predek

    def zadek(S, cislo):
        spara(S, .50, .45, 2.75)
        for on in "LR":
            S.side(poly((.565, 1.63), (1.11, 1.56), (1.11, 2.38), (.565, 2.38)), "sklo", -.004, on)
            for i in range(3):
                S.side(rect(.62, .92, 1.085 + i * .04, 1.105 + i * .04), "svetleseda", .004, on)
            for i in range(3):
                S.side(rect(.10, .46, 1.555 + i * .06, 1.59 + i * .06), "podvozek", -.012, on)
        # lampy v rozích přecházejí na bok
        for z, m in ((.845, "svetla_zadni"), (.975, "bila"), (1.105, "svetla_zadni"), (1.235, "bila")):
            S.end(rect(.985, 1.26, z, z + .118, .012), "podvozek", .006, "r")
            S.end(rect(.997, 1.25, z + .008, z + .110, .012), m, .012, "r")
        S.end(rect(-1.03, 1.03, 1.76, 2.50, .06), "cerna", .003, "r", mirror=False)
        if trolej:
            S.end(rect(-.98, .98, 1.81, 2.45, .05), "sklo", -.003, "r", mirror=False)
        else:
            S.end(rect(-.98, .72, 1.81, 2.45, .05), "sklo", -.003, "r", mirror=False)
            for i in range(9):
                S.end(rect(.77, .97, 1.83 + i * .068, 1.865 + i * .068), "podvozek", -.012, "r", mirror=False)
        for i in range(3):
            S.end(rect(.36 if trolej else .04, 1.0, 1.555 + i * .06, 1.59 + i * .06), "podvozek", -.012, "r")
        S.end(rect(-.965, .965, .845, 1.50, .03), "podvozek", -.004, "r", mirror=False)
        S.end(rect(-.955, .955, .855, 1.49, .03), "bila", 0, "r", mirror=False)
        S.end(rect(-.33, .33, 1.13, 1.31, .02), "svetleseda", -.006, "r", mirror=False)
        S.end(rect(.12, .32, .95, 1.0, .01), "podvozek", -.01, "r")
        S.end(rect(-.04, .04, .91, 1.01, .01), "podvozek", .004, "r", mirror=False)
        S.end(rect(.72, .96, .60, .65, .01), "svetla_zadni", .006, "r")
        S.end(ell(1.03, 2.63, .05, n=12), "svetla_zadni", .012, "r")
        spz(S, "r", 1.22)
        S.end(affinity.scale(text(cislo, .115, .66, 1.20), -1, 1, origin=(0, 0)), "cervena", .004, "r", mirror=False)
        S.side(poly((-.5, .1), (-.5, .57), (0, .55), (.10, .46), (.28, .405), (.5, .375), (1.2, .332), (1.2, .1)), HOLE)
    T.zadek = zadek
    return T


def vetrak(M, x0, x1, z=2.80, h=.17, y=0.0):
    """Střešní větrák s pozvolnou náběžnou hranou."""
    M.slab(poly(*sm([(x0, z), (x0 + .07, z + h * .55), (x0 + .20, z + h * .92), (x0 + .36, z + h), (x1 - .14, z + h * .7), (x1, z)], 3)), y - .30, y + .30, "bila", .05)


def sor_nb(vid, nazev, cislo, trolej=False, **info):
    T = _nb(trolej)
    F = 6.57 if trolej else 0.0
    L = 12.18 + F
    M_, S_ = None, None

    def sp(S):
        cisla(S, cislo, .125, 9.76 + F, 1.10, "bila", "R")
        cisla(S, cislo, .125, 9.76 + F, 1.13, "bila", "L")
        blinkry(S, [x for x in (.97, 4.28, 6.4 if trolej else 7.12, 8.9 if trolej else 0, 10.45 + F, 12.9 if trolej else 0) if S.x0 < x < S.x1 and x], .70, rx=.055, rz=.02)
        S.side(ell(10.41 + F, 1.18, .06, .026, 10), "oranzova", .012)
        for x in (.80, 6.72 if not trolej else 6.5, 13.3 if trolej else 0):
            if S.x0 < x < S.x1 and x:
                S.side(rect(x - .05, x + .05, .44, .60, .02), "podvozek", .006, "R")
    dz, ds = "zluta", "svetleseda"
    if not trolej:
        ok = [(2.81, 3.64, 1, 1.53), (3.71, 4.55, 1, 1.53), (6.24, 7.19, 1), (8.88, 10.03, 2), (10.11, 10.57, 0)]
        ol = [(1.24, 2.70, 1), (2.81, 3.64, 1, 1.53), (3.71, 4.55, 1, 1.53), (4.68, 6.12, 1), (6.24, 7.19, 1), (7.31, 8.76, 1), (8.88, 10.03, 0)]
        M, S = dil(T, 0, L, 0, True, True, ok, ol, [(1.21, 2.69), (4.66, 6.15), (7.28, 8.76), (10.64, 11.76)], [3.54, (9.73, .42)], [3.54], sp, cislo)
        MF = MR = M
        cl = [Clanek(M, 0, L, napravy=[3.54, 9.73])]
    else:
        ok = [(8.59, 9.77, 1, 1.53), (9.84, 11.14, 1, 1.53), (12.82, 13.77, 1), (15.45, 16.61, 2), (16.69, 17.15, 0)]
        ol = [(8.59, 9.77, 1, 1.53), (9.84, 11.14, 1, 1.53), (11.26, 12.70, 1), (12.82, 13.77, 1), (13.89, 15.33, 1), (15.45, 16.61, 0)]
        MF, SF = dil(T, 8.50, L, F, True, False, ok, ol, [(11.25, 12.73, ds), (13.85, 15.33, dz), (17.22, 18.33, dz)], [10.125, (16.31, .42)], [10.125], sp, cislo)
        MR, SR = dil(T, 0, 6.84, 0, False, True, [(2.82, 3.28, 0, 1.53), (3.39, 4.55, 2, 1.53), (6.24, 6.73, 0)],
                     [(1.24, 2.70, 1), (2.82, 3.28, 0, 1.53), (3.39, 4.55, 1, 1.53), (4.68, 6.12, 1), (6.24, 6.73, 0)], [(1.21, 2.69, dz), (4.66, 6.15, dz)], [3.53], [3.53], sp, cislo)
        spojka(MF, SF, MR, SR, 8.50, 6.84, 1.21, .30, 3.17, folds=11)
        cl = [Clanek(MF, 8.50, L, napravy=[10.125, 16.31]), Clanek(MR, 0, 6.84, napravy=[3.53])]
    # střecha
    vetrak(MR, .82, 1.38)
    MR.box(1.95, 3.0, -.42, .42, 2.79, 2.85, "seda", .02)
    M = MF
    kopule(M, 10.80 + F, 11.42 + F, .42, 2.76, 2.98, "bila", .05, .13, .05)
    for y in (-.27, -.09, .09, .27):
        M.box(11.16 + F, 11.36 + F, y - .06, y + .06, 2.93, 2.965, "podvozek")
    if not trolej:
        M.slab(poly(*sm([(4.18, 2.70), (4.42, 3.05), (4.70, 3.28), (5.05, 3.40)], 4), *sm([(8.33, 3.40), (8.68, 3.28), (8.95, 3.05), (9.18, 2.70)], 4)), -.98, .98, "bila", .16)
        for x in (5.05, 6.7, 8.33):
            M.box(x - .006, x + .006, -.8, .8, 3.395, 3.405, "podvozek")
        vetrak(M, 3.72, 4.26, h=.2)
        M.box(9.53, 10.58, -.42, .42, 2.79, 2.86, "seda", .02)
    else:
        MR.slab(poly(*sm([(4.99, 2.72), (5.05, 2.98), (5.15, 3.12), (5.35, 3.20)], 4), (6.84, 3.20), (6.84, 2.72)), -.95, .95, "bila", .12)
        vetrak(MR, 4.32, 4.88, h=.2)
        MR.box(3.22, 4.10, -.45, .45, 2.86, 3.09, "seda", .03)
        for x in (3.32, 3.98):
            for y in (-.35, .35):
                MR.box(x - .03, x + .03, y - .03, y + .03, 2.78, 2.88, "podvozek")
        mrizka(MR, 3.27, 4.05, .38, 3.09, n=8)
        M.slab(poly((8.50, 2.72), (8.50, 3.20), (11.54, 3.20), *sm([(11.55, 3.20), (11.72, 3.12), (11.82, 2.98), (11.89, 2.72)], 4)), -.95, .95, "bila", .12)
        M.box(9.0, 11.28, -.70, .70, 3.18, 3.26, "bila", .02)
        M.box(10.015, 10.027, -.83, .83, 3.195, 3.205, "podvozek")
        for x in (12.72, 14.80):
            vetrak(M, x, x + .56, h=.2)
        M.box(16.1, 17.18, -.42, .42, 2.79, 2.84, "podvozek", .015)
        trolley_poles(MR, 5.30, 3.30, 5.5)
        lano(MR, 5.30, 3.30, 5.5, x=.02, z=1.62)
        for s in (1, -1):
            MR.tube([(.44, s * .55, 2.78), (.44, s * .55, 3.42), (.44, s * .30, 3.46), (.44, s * .06, 3.46)], .018, "svetleseda", 6)
        MR.tube([(.48, -.9, 2.86), (-.06, -.85, 2.86), (-.06, .85, 2.86), (.48, .9, 2.86)], .018, "svetleseda", 6)
    zrcatka(MF, L - .36, .98, 2.60, L + .11, 1.30, 2.44, .20, .40, .022, .13)
    return Vuz(vid, "trolejbus" if trolej else "bus", nazev, cl, displej_celo=(L - .165, 0, 2.42, 1.76, .28), displej_bok=(9.455 + F, 1.25, 2.255, 1.15, .25), **info)


@vuz
def nbg12():
    return sor_nb("nbg12", "SOR NBG 12", "7022", pocet_2025=50)


@vuz
def _31tr():
    return sor_nb("31tr", "Škoda 31Tr SOR", "3618", trolej=True, pocet_2025=30)


# ---------------- Solaris Urbino 18 třetí generace a Škoda 26Tr ----------------
def _ur3(oblouk):
    T = Typ(W=1.275, ze=2.55, z0=.30, kol=dict(r=.525, R=.48, ring=.05))
    T.bok = simp(sm([(.02, .30), (.003, .43), (0, .7), (0, 1.3), (.012, 2.0), (.030, 2.40), (.043, 2.55), (.075, 2.69), (.13, 2.78), (.21, 2.83), (.34, 2.845)]), .002)
    T.nos = dict(plan=sm([(0, 0), (.010, .38), (.038, .72), (.08, .95), (.14, 1.11), (.225, 1.205), (.33, 1.25), (.48, 1.275)], 4),
                 prof=simp(sm([(.12, .30), (.03, .38), (0, .50), (.015, .62), (.038, .80), (.045, 1.0), (.06, 1.2), (.10, 1.7), (.145, 2.2), (.155, 2.36), (.165, 2.55), (.185, 2.70), (.235, 2.79), (.34, 2.835), (.55, 2.845)]), .002), D=2.2)
    T.zad = dict(plan=sm([(0, 0), (.003, .5), (.014, .90), (.045, 1.09), (.09, 1.19), (.16, 1.25), (.26, 1.275)], 4),
                 prof=simp(sm([(.02, .30), (0, .45), (0, 1.0), (.008, 1.8), (.02, 2.55), (.045, 2.70), (.10, 2.79), (.20, 2.835), (.34, 2.845)]), .002), D=2.0)
    T.podlaha = lambda x: float(np.interp(x, [0, .97], [.45, .305])) + .015

    def pas(S, a, b, F, pr, zd):
        S.side(rect(a, b, 0, .80), "cervena")
        S.side(rect(.165 if zd else a, 11.55 + F if pr else b, 1.26, 2.775), "cerna")
        S.side(rect(a, b, .797, .812), "podvozek", -.003)
    T.pas = pas

    def okn(S, on, a, b, typ=0):
        S.side(rect(a - .045, b + .045, 1.265, 2.37, .02), "tmavoseda", .003, on)
        okno(S, a, b, 1.305, 1.95 if typ else 2.33, on, r=.02)
        if typ == 1:
            m = (a + b) / 2
            S.side(rect(a, m - .01, 2.01, 2.325, .015), "sklo", -.004, on)
            S.side(rect(m + .01, b, 2.01, 2.325, .015), "sklo", 0, on)
        elif typ == 2:
            S.side(rect(a, b, 2.01, 2.32, .015), "displej", .008, on)
    T.okno = okn

    def dv(S, a, b, prah="svetleseda"):
        dvere(S, a, b, .335, 2.37, "R", 2, okraj=.09, sg0=.56, sg1=2.22, r=.02, prah=prah)
        m = (a + b) / 2
        S.side(rect(m - .052, m + .052, .36, 2.34), "tmavoseda", .004, "R")
        S.side(rect(m - .008, m + .008, .36, 2.34), "podvozek", -.004, "R")
        if oblouk:
            oblouky(S, a, b, .09, 1.42, 1.02, "zluta")
        else:
            for p, q in ((a + .09, m - .10), (b - .09, m + .10)):
                S.side(line([(p, 1.62), (q, .98)], .034), "zluta", -.006, "R")
        S.side(poly(*sm([(m - .30, 2.45), (m - .16, 2.51), (m, 2.535), (m + .16, 2.51), (m + .30, 2.45)], 3)), "tmavoseda", .05, "R")
        S.side(rect(m - .09, m - .03, 2.41, 2.44), "svetla_zadni", .012, "R")
        S.side(rect(m - .01, m + .13, 2.415, 2.438), "svetla_predni", .012, "R")
    T.dvere = dv

    def predek(S, F, cislo):
        X = lambda x: x + F
        S.side(rect(X(10.12), X(11.55), 1.14, 1.27), "cerna", 0, "L")
        S.side(rect(X(10.20), X(11.46), 1.20, 2.33, .05), "sklo", -.004, "L")
        S.side(rect(X(10.82), X(10.86), 1.20, 2.33), "cerna", .003, "L")
        S.side(poly((X(11.45), 1.6), (X(12.9), 1.6), (X(12.9), 4), (X(11.70), 4), (X(11.45), 2.79)), "cerna")
        S.side(rect(X(11.54), X(12.9), 1.03, 2.2), "cerna", 0, "R")
        S.side(rect(X(11.54), X(12.9), 1.27, 2.2), "cerna", 0, "L")
        # bílý panel stoupá od dveří ke straně řidiče
        h = sm([(-1.24, 1.03), (-1.0, 1.03), (-.72, 1.065), (-.45, 1.17), (-.18, 1.265), (.10, 1.31), (.6, 1.32), (1.0, 1.30), (1.24, 1.275)], 4)
        dol = [(1.24, .80), (1.10, .78), (.75, .73), (.40, .69), (0, .67)]
        S.end(Polygon([*h, *dol, *[(-p, q) for p, q in dol[-2::-1]]]), "bila", 0, mirror=False)
        S.end(Polygon([*h, (1.24, 1.8), (-1.24, 1.8)]), "cerna", 0, mirror=False)
        S.side(rnd(poly((X(11.63), 1.11), (X(11.945), 1.11), (X(11.85), 2.32), (X(11.63), 2.32)), .02), "sklo", -.004, "R")
        S.side(rnd(poly((X(11.63), 1.34), (X(11.94), 1.34), (X(11.85), 2.32), (X(11.63), 2.32)), .02), "sklo", -.004, "L")
        S.end(rnd(Polygon([(p, q + .06) for p, q in h if -1.08 <= p <= 1.08] + [(1.09, 2.30), (-1.09, 2.30)]), .04), "sklo", -.003, mirror=False)
        S.end(rect(-.80, .80, 2.40, 2.70, .03), "displej", .003, mirror=False)
        S.end(line([(-.62, 1.16), (-.25, 1.38), (.20, 1.50)], .026), "podvozek", .016, mirror=False)
        S.end(line([(-.05, 1.33), (.42, 1.40), (.86, 1.50)], .024), "podvozek", .016, mirror=False)
        # šedý pás se světlomety
        sv = poly(*sm([(1.31, .82), (1.10, .80), (.75, .745), (.40, .70), (-.01, .685)], 4), (-.01, .60), *sm([(.45, .585), (.70, .575), (.95, .60), (1.12, .67), (1.23, .76), (1.31, .82)], 4))
        S.end(sv.buffer(.006), "podvozek", -.002)
        S.end(sv, "seda", .005)
        for y, z, r in ((1.125, .748, .030), (1.01, .715, .042), (.875, .680, .050), (.725, .655, .046)):
            svetlo(S, y, z, r, d=.008)
        S.end(line([(.60, .72), (.60, .32)], .008), "podvozek", -.003)
        svetlo(S, .80, .425, .045, d=.006)
        spz(S, "f", .43)
        S.end(text(cislo, .115, .48, 1.13), "cervena", .004, mirror=False)
    T.predek = predek

    def zadek(S, cislo):
        spara(S, .165, .42, 2.8, t=.02)
        okno(S, .235, .87, 1.305, 2.33, "R", r=.02)
        S.end(rect(-1.04, 1.04, 1.70, 2.58, .07), "cerna", .003, "r", mirror=False)
        S.end(rect(-.97, .97, 1.77, 2.50, .06), "sklo", -.003, "r", mirror=False)
        S.end(rect(-.99, .99, .63, 1.63, .04), "podvozek", -.004, "r", mirror=False)
        S.end(rect(-.98, .98, .64, 1.62, .04), "bila", 0, "r", mirror=False)
        S.end(rect(-.98, .98, .64, .797), "cervena", .001, "r", mirror=False)
        for i in range(7):
            S.end(rect(-.75, .75, 1.32 + i * .038, 1.338 + i * .038), "podvozek", -.012, "r", mirror=False)
        for z, m in ((.93, "svetla_zadni"), (1.075, "oranzova"), (1.22, "svetla_zadni"), (1.355, "bila")):
            S.end(ell(1.115, z, .064, n=14), "podvozek", .008, "r")
            S.end(ell(1.115, z, .052, n=14), m, .016, "r")
        for y, m in ((1.02, "svetla_zadni"),):
            S.end(ell(y, 2.68, .045, n=12), m, .012, "r")
        S.end(rect(.72, .94, .50, .55, .01), "svetla_zadni", .006, "r")
        spz(S, "r", .95)
        S.end(affinity.scale(text(cislo, .115, .62, 1.12), -1, 1, origin=(0, 0)), "cervena", .004, "r", mirror=False)
        S.side(poly((-.5, .1), (-.5, .53), (0, .455), (.97, .302), (.97, .1)), HOLE)
    T.zadek = zadek
    return T


def solaris3(vid, nazev, cislo, trolej=False, **info):
    T = _ur3(trolej)
    F = 0.0 if trolej else 6.0
    L = 12.0 + F

    def sp(S):
        cisla(S, cislo, .115, 9.26 + F, 1.11, "cervena")
        blinkry(S, [x for x in ([.68, 2.56, 7.9, 10.05] if trolej else [.53, 2.57, 4.15, 7.18, 9.33, 13.9, 16.02]) if S.x0 < x < S.x1], .47, rx=.05, rz=.022)
        S.side(ell(9.98 + F, 1.18, .07, .035, 12), "oranzova", .012)
        for x in ((7.62,) if trolej else (6.98, 14.28)):
            if S.x0 < x < S.x1:
                spara(S, x, .32, .79)
        for x in ((3.37, 9.30) if trolej else (3.36, 10.16, 15.30)):
            if S.x0 < x < S.x1:
                S.side(line(sm([(x - .72, .81), (x - .45, .985), (x, 1.05), (x + .45, .985), (x + .72, .81)], 4), .008), "podvozek", -.003)
    if trolej:
        ok = [(2.43, 3.44, 1), (3.56, 4.88, 1), (6.52, 7.55, 1), (7.69, 8.71, 1), (8.80, 10.10, 2)]
        ol = [(.98, 2.30, 0), (2.43, 3.44, 1), (3.56, 4.88, 1), (5.0, 6.38, 1), (6.52, 7.55, 1), (7.69, 8.71, 1), (8.80, 10.0, 0)]
        M, S = dil(T, 0, L, 0, True, True, ok, ol, [(.96, 2.29, "zluta"), (5.01, 6.36), (10.24, 11.54, "zluta")], [3.37, 9.30], [3.37], sp, cislo)
        MF = MR = M
        cl = [Clanek(M, 0, L, napravy=[3.37, 9.30])]
    else:
        ok = [(9.57, 10.58, 1), (10.68, 11.68, 1), (13.28, 14.62, 2), (14.75, 16.08, 1)]
        ol = [(9.57, 10.58, 1), (10.68, 11.68, 1), (11.84, 13.14, 1), (13.28, 14.62, 0), (14.75, 16.0, 0)]
        MF, SF = dil(T, 9.09, L, F, True, False, ok, ol, [(11.82, 13.14), (16.22, 17.54)], [10.16, 15.30], [10.16], sp, cislo)
        MR, SR = dil(T, 0, 7.49, 0, False, True, [(2.46, 3.46, 1), (3.58, 4.31, 0), (5.90, 6.91, 2)],
                     [(.98, 2.32, 0), (2.46, 3.46, 1), (3.58, 4.31, 0), (4.42, 5.76, 1), (5.90, 6.91, 1)], [(.98, 2.33), (4.40, 5.75)], [3.36], [3.36], sp, cislo)
        spojka(MF, SF, MR, SR, 9.09, 7.49, 1.235, .28, 2.82)
        cl = [Clanek(MF, 9.09, L, napravy=[10.16, 15.30]), Clanek(MR, 0, 7.49, napravy=[3.36])]
    if trolej:
        M.slab(poly(*sm([(5.62, 2.80), (5.80, 3.03), (5.92, 3.13), (6.12, 3.18), (6.70, 3.205)], 4), (10.0, 3.205), *sm([(10.03, 3.205), (10.62, 3.17), (10.85, 3.08), (11.10, 2.80)], 4)), -1.0, 1.0, "bila", .13)
        for x in (6.70, 7.80, 8.91, 10.02):
            M.box(x - .006, x + .006, -.85, .85, 3.20, 3.21, "podvozek")
        for y in (-.45, .15):
            for i in range(2):
                M.box(10.12 + i * .16, 10.22 + i * .16, y, y + .34, 3.185, 3.20, "podvozek")
        M.slab(rnd(rect(3.06, 5.20, 2.60, 3.085), .2, 4), -.80, .80, "bila", .08); mrizka(M, 3.5, 4.8, .45, 3.085, n=7)
        M.box(2.10, 2.88, -.45, .45, 2.95, 3.09, "seda", .03)
        for x in (2.17, 2.81):
            for y in (-.35, .35):
                M.box(x - .03, x + .03, y - .03, y + .03, 2.82, 2.97, "podvozek")
        trolley_poles(M, 5.85, 3.22, 5.5)
        lano(M, 5.85, 3.22, 5.5, x=-.02, z=1.28)
        for s in (1, -1):
            M.tube([(.30, s * .55, 2.82), (.30, s * .55, 3.36), (.30, s * .10, 3.36)], .02, "tmavoseda", 6)
        M.tube([(.30, -.55, 3.0), (.26, -.8, 2.92), (-.10, -.8, 2.92), (-.10, .8, 2.92), (.26, .8, 2.92), (.30, .55, 3.0)], .018, "tmavoseda", 6)
    else:
        M = MF
        MR.slab(poly(*sm([(.06, 2.74), (.04, 2.90), (.10, 3.02)], 3), (1.25, 3.03), *sm([(1.28, 3.03), (1.45, 2.97), (1.62, 2.80)], 3)), -.92, .92, "bila", .10)
        for x in (.36, .73, 1.12):
            for s in (1, -1):
                MR.box(x - .13, x + .13, s * .90 - .03, s * .90 + .03, 2.85, 2.89, "podvozek")
        MR.tube([(.55, -.55, 3.0), (.42, -.55, 3.14), (.25, -.55, 3.22)], .055, "kov", 9)
        for m, x in ((MR, 2.51), (M, 9.61), (M, 14.81)):
            m.box(x, x + 1.08, -.42, .42, 2.835, 2.89, "bila", .015)
        kopule(M, 16.44, 17.54, .52, 2.79, 3.0, "bila", .08, .08, .06)
        for i in range(5):
            M.box(17.17 + i * .06, 17.195 + i * .06, -.40, .40, 2.99, 3.008, "podvozek")
    for s in (1, -1):
        yk, xk = 1.27, L + .30
        MF.tube([(L - .24, s * 1.12, 2.56), (L + .05, s * 1.24, 2.66), (xk - .02, s * yk, 2.62), (xk + .02, s * yk, 2.50)], .024, "cerna", 7)
        MF.tube([(L - .24, s * 1.12, 2.46), (L + .02, s * 1.22, 2.53), (xk - .02, s * yk, 2.60)], .016, "cerna", 6)
        _krabice_x(MF, rnd(rect(s * yk - .11, s * yk + .11, 2.06, 2.56), .07, 3), xk - .07, xk + .08, "cerna", .035, zad="sklo")
    return Vuz(vid, "trolejbus" if trolej else "bus", nazev, cl, displej_celo=(L - .16, 0, 2.55, 1.6, .30), displej_bok=((9.45 if trolej else 13.95), 1.27, 2.165, 1.3, .30), **info)


@vuz
def ur18():
    return solaris3("ur18", "Solaris Urbino 18 (3. generace)", "2658", pocet_2025=35)


@vuz
def _26tr():
    return solaris3("26tr", "Škoda 26Tr Solaris", "3301", trolej=True, pocet_2025=10)


# ---------------- Solaris Urbino 18 čtvrté generace a Škoda 27Tr ----------------
def _ur4(trolej):
    T = Typ(W=1.275, ze=2.62, z0=.30, kol=dict(r=.525, R=.485, ring=0))
    T.bok = simp(sm([(.02, .30), (.003, .42), (0, .7), (0, 1.25), (.012, 1.9), (.030, 2.42), (.042, 2.62), (.070, 2.73), (.13, 2.795), (.23, 2.82), (.36, 2.825)]), .002)
    T.nos = dict(plan=sm([(0, 0), (.008, .40), (.030, .75), (.065, .98), (.115, 1.12), (.19, 1.215), (.28, 1.255), (.42, 1.275)], 4),
                 prof=simp(sm([(.13, .30), (.055, .39), (.03, .55), (.018, .75), (.008, 1.0), (0, 1.15), (.012, 1.6), (.03, 2.1), (.05, 2.45), (.062, 2.62), (.075, 2.80), (.095, 2.905), (.14, 2.955), (.34, 2.965)]), .002), D=1.5)
    T.zad = dict(plan=sm([(0, 0), (.003, .5), (.012, .92), (.04, 1.10), (.085, 1.20), (.15, 1.255), (.24, 1.275)], 4),
                 prof=simp(sm([(.03, .30), (0, .46), (0, .90), (.018, .95), (.02, 1.5), (.03, 2.1), (.04, 2.62), (.06, 2.74), (.11, 2.80), (.20, 2.822), (.36, 2.825)]), .002), D=1.6)
    T.podlaha = lambda x: float(np.interp(x, [0, 1.07], [.47, .31])) + .015
    zp = 1.21                                       # spodek černého pásu

    def pas(S, a, b, F, pr, zd):
        S.side(rect(a, b, 0, .75), "cervena")
        S.side(rect(.10 if zd else a, 17.80 if pr else b, zp, 2.815), "cerna")
        if trolej:                                  # bílý pás nad okny se šikmými konci
            if zd:
                S.side(poly((4.66, 2.83), (5.04, 2.50), (7.0, 2.50), (7.0, 2.83)), "bila", .001)
            else:
                S.side(poly((8.3, 2.50), (13.0, 2.50), (13.38, 2.83), (8.3, 2.83)), "bila", .001)
                S.side(poly((14.85, 2.50), (15.27, 2.50), (15.66, 2.83), (15.23, 2.83)), "bila", .001)
    T.pas = pas

    def okn(S, on, a, b, typ=0):
        S.side(rect(a, b, 1.385, 2.445, .025), "sklo", -.004, on)
        if typ in (1, 3):                           # posuvné ventilačky
            S.side(rect(a - .01, b + .01, 1.965, 1.995), "tmavoseda", .008, on)
            for m in ([(a + b) / 2] if typ == 1 else [a + (b - a) / 4, (a + b) / 2, a + (b - a) * .75]):
                S.side(rect(m - .016, m + .016, 1.98 if typ == 1 or abs(m - (a + b) / 2) > .01 else 1.385, 2.45), "tmavoseda" if typ == 1 else "cerna", .006, on)
        elif typ == 2:
            q = .07 if b - a < 1.6 else .14
            S.side(rect(a + q - .07, b - q + .07, 1.995, 2.465), "tmavoseda", .008, on)
            S.side(rect(a + q, b - q, 2.05, 2.40), "displej", .011, on)
        elif typ == 4:                              # snížené okno nad podběhem
            S.side(poly((a - .05, 1.20), (b + .05, 1.20), (b + .05, 1.385), (b - .82, 1.40), (b - .92, 1.675), (a - .05, 1.68)), "cerna", .002, on)
    T.okno = okn

    def dv(S, a, b, prah="svetleseda"):
        S.side(rect(a, b, .33, 2.46), "cerna", -.006, "R")
        m = (a + b) / 2
        kridla_dveri(S, a, b, .33, 2.46)
        for p, q in ((a + .06, m - .05), (m + .05, b - .06)):
            S.side(rect(p, q, .45, 2.37, .012), "sklo", -.010, "R")
        for x in (a, m, b):
            S.side(rect(x - .007, x + .007, .33, 2.46), "podvozek", -.014, "R")
        for p, q in ((a + .06, m - .05), (b - .06, m + .05)):
            S.side(line(sm([(p, 1.275), (p + (q - p) * .35, 1.25), (p + (q - p) * .72, 1.12), (p + (q - p) * .93, .95), (q - (q - p) * .02, .80)], 4), .042), "zluta", -.004, "R")
            d = .20 if q > p else -.20
            S.side(rect(p - d * .2, p + d, 1.08, 1.235, .07), "cerna", .002, "R")
        S.side(rect(a, b, .27, .335), prah, .012, "R")
        S.side(poly((m - .18, 2.60), (m + .20, 2.60), (m + .24, 2.57), (m + .24, 2.50), (m - .13, 2.50)), "bila" if trolej and 5 < a < 13 else "tmavoseda", .035, "R")
    T.dvere = dv

    def podbeh(S, x):
        """Hranatý červený lem kola s černou vložkou."""
        S.side(poly((x - .72, 0), (x - .73, .75), (x - .585, 1.225), (x - .30, 1.34), (x + .44, 1.225), (x + .58, 1.10), (x + .67, .92), (x + .71, .75), (x + .715, 0)), "cervena", .010)
        S.side(poly((x - .59, 0), (x - .575, .55), (x - .51, .88), (x - .39, 1.185), (x + .30, 1.085), (x + .53, .82), (x + .60, .58), (x + .605, 0)), "cerna", .003)
        S.side(line([(x - .585, 1.225), (x - .39, 1.185), (x + .30, 1.085), (x + .44, 1.225)][:2], .008), "podvozek", .008)
    T.podbeh = podbeh

    def predek(S, F, cislo):
        S.side(rect(16.28, 17.62, 1.16, 2.44, .04), "sklo", -.004, "L")
        S.side(rect(16.92, 16.96, 1.16, 2.44), "cerna", .003, "L")
        S.side(poly((17.55, 2.3), (18.6, 2.3), (18.6, 4), (17.79, 4), (17.68, 2.83), (17.55, 2.80)), "cerna")
        S.side(rect(17.56, 18.6, 1.0, 2.5), "cerna")
        S.side(rect(17.60, 17.795, .28, 1.3), "cerna", 0, "R")
        # bílý panel: na straně dveří níž, u řidiče výš
        h = sm([(-1.245, .90), (-1.10, .98), (-.80, 1.02), (-.45, 1.09), (-.10, 1.16), (.35, 1.19), (.8, 1.195), (1.10, 1.17), (1.245, 1.10)], 4)
        S.end(Polygon([*h, (1.245, .60), (-1.245, .60)]), "bila", 0, mirror=False)
        S.end(Polygon([*h, (1.245, 1.8), (-1.245, 1.8)]), "cerna", 0, mirror=False)
        S.side(rnd(poly((17.84, 1.24), (17.975, 1.24), (17.935, 2.40), (17.84, 2.40)), .02), "sklo", -.004)
        S.end(rnd(Polygon([(p, q + .075) for p, q in h if -1.09 <= p <= 1.09] + [(1.10, 2.44), (-1.10, 2.44)]), .04), "sklo", -.003, mirror=False)
        S.end(rect(-1.08, 1.08, 2.50, 2.86, .04), "sklo", -.002, mirror=False)
        S.end(rect(-.86, .86, 2.54, 2.82, .02), "displej", .001, mirror=False)
        S.end(line([(-.70, 1.11), (-.25, 1.24), (.25, 1.30)], .026), "podvozek", .016, mirror=False)
        S.end(line([(.05, 1.22), (.50, 1.27), (.95, 1.33)], .024), "podvozek", .016, mirror=False)
        # nárazník: červený střed, šikmé černé světlomety
        S.end(poly((-.01, .2), (.60, .2), (.75, .60), (.70, .615), (-.01, .60)), "cervena", .002)
        S.end(rnd(poly((1.27, .54), (1.27, .82), (1.10, .80), (.82, .735), (.70, .685), (.60, .52), (.47, .30), (.47, .2), (.63, .2), (.70, .40), (.80, .575), (1.0, .60)), .01), "podvozek", .008)
        S.end(poly((.645, .2), (.72, .40), (.82, .56), (1.0, .585), (1.27, .525), (1.27, .2)), "cervena", .008)
        S.end(rnd(poly((.80, .38), (1.02, .40), (1.10, .49), (.88, .50)), .015), "podvozek", -.006)
        svetlo(S, .955, .445, .036, d=-.002)
        svetlo(S, .83, .655, .050, d=.012); svetlo(S, .975, .69, .052, d=.012)
        S.end(line([(.74, .67), (.90, .735), (1.09, .775)], .016), "svetla_predni", .014)
        S.end(poly((1.07, .64), (1.17, .63), (1.18, .75), (1.09, .74)), "oranzova", .013)
        spz(S, "f", .46)
        S.end(text(cislo, .115, .50, 1.0), "cervena", .004, mirror=False)
    T.predek = predek

    def zadek(S, cislo):
        # černý roh se spojlerem a lampami
        S.side(rect(.18, .235, .44, 2.80), "tmavoseda", .012)
        S.side(poly((-.5, 1.62), (.03, 1.60), (.18, 1.27), (.18, 2.85), (-.5, 2.85)), "cerna", .004)
        S.side(poly((-.5, .80), (.17, .80), (.17, 1.265), (.03, 1.59), (-.5, 1.61)), "bila")
        okno(S, .58, 1.05, 1.385, 2.445, "R", r=.02)
        S.end(poly((-1.10, 1.62), (1.10, 1.62), (1.16, 1.5), (1.24, 1.4), (1.24, 2.9), (-1.24, 2.9), (-1.24, 1.4), (-1.16, 1.5)), "cerna", .004, "r", mirror=False)
        S.end(rect(-1.05, 1.05, 1.82, 2.56, .04), "sklo", -.004, "r", mirror=False)
        S.end(rnd(poly((-1.02, 1.56), (1.02, 1.56), (.94, .63), (-.94, .63)), .03), "podvozek", -.004, "r", mirror=False)
        S.end(rnd(poly((-1.008, 1.55), (1.008, 1.55), (.928, .64), (-.928, .64)), .03), "bila", 0, "r", mirror=False)
        S.end(poly((-.933, .64), (.933, .64), (.945, .75), (-.945, .75)), "cervena", .001, "r", mirror=False)
        for i in range(5):
            S.end(rect(-.70, .70, 1.33 + i * .04, 1.35 + i * .04), "podvozek", -.012, "r", mirror=False)
        lampa = poly((1.03, .76), (1.27, .70), (1.27, .87), (1.19, .90), (1.15, 1.28), (1.09, 1.30))
        S.end(lampa, "podvozek", .010, "r")
        q = lampa.buffer(-.014)
        for a, b, m in ((0, .86, "svetla_zadni"), (.872, .985, "oranzova"), (.997, 1.07, "bila"), (1.082, 2, "svetla_zadni")):
            S.end(q.intersection(box(0, a, 2, b)), m, .017, "r")
        S.end(rect(-.22, .22, 2.66, 2.70, .01), "svetla_zadni", .010, "r", mirror=False)
        S.end(rect(.74, .98, .50, .55, .01), "svetla_zadni", .006, "r")
        spz(S, "r", 1.0)
        S.end(affinity.scale(text(cislo, .115, .66, 1.16), -1, 1, origin=(0, 0)), "cervena", .004, "r", mirror=False)
        S.side(poly((-.5, .1), (-.5, .55), (0, .475), (1.07, .305), (1.07, .1)), HOLE)
    T.zadek = zadek
    return T


def solaris4(vid, nazev, cislo, trolej=False, **info):
    T = _ur4(trolej)
    L = 18.0
    osy = (3.42, 9.44, 15.34)
    xf, xr = 8.43, 6.86

    def sp(S):
        for x in osy:
            if S.x0 < x < S.x1:
                T.podbeh(S, x)
        cisla(S, cislo, .115, 14.42, 1.06, "cervena")
        blinkry(S, [x for x in (.72, 2.61, 4.30, 6.40, 8.58, 10.28, 13.41, 16.14) if S.x0 < x < S.x1], .40, rx=.05, rz=.022)
        S.side(ell(15.97, 1.285, .065, .034, 12), "oranzova", .012)
        spara(S, 13.30, .32, 1.21)
    dz, ds = "zluta" if trolej else "svetleseda", "svetleseda"
    ok = [(8.60, 10.38, 4), (11.88, 13.26, 1), (13.33, 14.71, 1), (14.81, 16.18, 2)]
    ol = [(8.60, 10.38, 4), (10.50, 11.80, 0), (11.88, 13.26, 1), (13.33, 14.71, 1), (14.81, 16.18, 0)]
    MF, SF = dil(T, xf, L, 6.0, True, False, ok, ol, [(10.43, 11.86, ds), (16.24, 17.68, dz)], osy[1:], [osy[1]], sp, cislo)
    MR, SR = dil(T, 0, xr, 0, False, True, [(2.56, 4.37, 2), (5.88, 6.74, 0)], [(.60, 2.42, 0), (2.56, 4.37, 1), (4.47, 5.80, 0), (5.88, 6.74, 0)],
                 [(1.08, 2.52, dz), (4.40, 5.84, dz)], [osy[0]], [osy[0]], sp, cislo)
    spojka(MF, SF, MR, SR, xf, xr, 1.235, .29, 3.08 if trolej else 2.97, folds=11)
    cl = [Clanek(MF, xf, L, napravy=list(osy[1:])), Clanek(MR, 0, xr, napravy=[osy[0]])]
    celo = [(17.05, 3.07), (17.40, 3.045), (17.70, 2.99), (17.86, 2.94)]
    if not trolej:
        MR.slab(poly((.06, 2.72), (.17, 3.06), (4.75, 3.06), (5.16, 2.72)), -.98, .98, "bila", .09)
        MR.slab(poly((5.18, 2.72), (5.18, 3.05), (xr, 3.05), (xr, 2.72)), -.90, .90, "bila", .07)
        MF.slab(poly((xf, 2.72), (xf, 3.05), (15.18, 3.05), (15.18, 2.72)), -.90, .90, "bila", .07)
        MF.slab(poly((15.20, 2.75), (15.64, 3.07), *celo, (17.86, 2.75)), -.98, .98, "bila", .09)
        for m, a, b in ((MR, .5, 1.6), (MR, 2.4, 4.2), (MF, 9.2, 11.2), (MF, 15.9, 16.9)):
            mrizka(m, a, b, .5, 3.055, n=round((b - a) / .2))
        MR.box(5.6, 6.5, -.4, .4, 3.04, 3.08, "seda", .015); MF.box(12.6, 13.6, -.4, .4, 3.04, 3.08, "seda", .015)
    else:
        MR.slab(poly((4.82, 2.75), (5.24, 3.19), (6.80, 3.19), (xr, 3.12), (xr, 2.72), (4.82, 2.72)), -.98, .98, "bila", .10)
        MR.slab(rnd(rect(2.72, 4.60, 2.5, 3.065), .2, 4), -.80, .80, "bila", .07); mrizka(MR, 3.1, 4.3, .45, 3.065, n=7)
        MF.slab(poly((xf, 2.72), (xf, 3.12), (8.49, 3.22), (8.77, 3.37), (13.9, 3.37), *sm([(13.95, 3.37), (14.30, 3.31), (14.55, 3.20), (14.70, 3.08)], 4), (14.30, 2.80), (14.30, 2.72)), -1.0, 1.0, "bila", .12)
        MF.slab(poly((14.34, 2.75), (14.74, 3.075), *celo, (17.86, 2.75)), -.98, .98, "bila", .09)
        for x in (10.2, 11.9):
            MF.box(x - .006, x + .006, -.85, .85, 3.365, 3.375, "podvozek")
        for s in (1, -1):
            for a, b in ((.24, 2.27), (2.45, 4.50)):
                MR.tube([(a, s * 1.0, 2.80), (a + .04, s * 1.0, 2.94), (b - .04, s * 1.0, 2.94), (b, s * 1.0, 2.80)], .018, "svetleseda", 6)
            MR.tube([(.29, s * .55, 2.80), (.29, s * .55, 3.32), (.29, s * .10, 3.32)], .02, "tmavoseda", 6)
        MR.tube([(.26, -.8, 2.99), (.10, -.8, 2.93), (-.26, -.8, 2.92), (-.26, .8, 2.92), (.10, .8, 2.93), (.26, .8, 2.99)], .018, "tmavoseda", 6)
        trolley_poles(MR, 5.20, 3.24, 5.5)
        lano(MR, 5.20, 3.24, 5.5, x=0, z=1.38)
    for s in (1, -1):
        MF.tube([(17.72, s * 1.12, 2.68), (17.90, s * 1.30, 2.70), (18.0, s * 1.40, 2.62), (18.02, s * 1.42, 2.50)], .030, "cerna", 8)
        _krabice_x(MF, rnd(rect(s * 1.42 - .115, s * 1.42 + .115, 2.05, 2.58), .05, 3), 17.95, 18.12, "cerna", .035, zad="sklo")
    return Vuz(vid, "trolejbus" if trolej else "bus", nazev, cl, displej_celo=(L - .055, 0, 2.68, 1.72, .28), displej_bok=(15.495, 1.27, 2.225, 1.22, .34), **info)


@vuz
def ur18e6():
    return solaris4("ur18e6", "Solaris Urbino 18 (4. generace)", "2674", pocet_2025=33)


@vuz
def _27tr():
    return solaris4("27tr", "Škoda 27Tr Solaris", "3649", trolej=True, pocet_2025=40)


# ---------------- SOR ICN 9,5 ----------------
def _icn():
    T = Typ(W=1.2625, ze=2.58, z0=.28, kol=dict(r=.475, R=.418, ring=.035))
    T.bok = simp(sm([(.02, .28), (.003, .40), (0, .7), (0, 1.3), (.015, 2.0), (.037, 2.58), (.058, 2.69), (.12, 2.805), (.22, 2.855), (.38, 2.87)]), .002)
    T.nos = dict(plan=sm([(0, 0), (.018, .40), (.065, .75), (.14, .98), (.25, 1.13), (.38, 1.215), (.58, 1.2625)], 4),
                 prof=simp(sm([(.12, .28), (.04, .36), (0, .55), (0, .85), (.03, 1.05), (.085, 1.27), (.20, 1.75), (.33, 2.2), (.455, 2.58), (.49, 2.69), (.56, 2.79), (.72, 2.845), (1.0, 2.87)]), .002), D=3.0)
    T.zad = dict(plan=sm([(0, 0), (.006, .45), (.025, .82), (.065, 1.03), (.12, 1.16), (.21, 1.235), (.35, 1.2625)], 4),
                 prof=simp(sm([(.05, .28), (.03, .42), (0, .70), (.02, .84), (.07, .95), (.10, 1.05), (.12, 1.6), (.155, 2.2), (.185, 2.58), (.18, 2.70), (.14, 2.80), (.15, 2.85), (.38, 2.87)]), .002), D=2.4)
    T.podlaha = lambda x: float(np.interp(x, [0, 1.2], [.42, .29])) + .015
    cel = sm([(9.17, 1.16), (9.11, 1.65), (9.02, 2.15), (8.90, 2.60)], 4)     # boční hrana čelního skla

    def pas(S, a, b, F, pr, zd):
        S.side(rect(a, b, 0, 1.0), "cervena")
        S.side(rect(1.36, 8.03, 1.0, 1.035), "podvozek", -.006)
        S.side(poly((8.05, 1.33), *sm([(.98, 1.33), (.80, 1.40), (.66, 1.62), (.54, 2.0), (.45, 2.35), (.41, 2.58)], 4), (8.05, 2.58)), "cerna")
    T.pas = pas

    def okn(S, on, a, b, z0=1.41, sk=0):
        if a < .5:
            S.side(poly((1.30, 1.72), *sm([(1.05, 1.73), (.84, 1.76), (.72, 1.85), (.60, 2.12), (.50, 2.53)], 4), (1.30, 2.53)), "sklo", -.004, on)
        else:
            okno(S, a, b, z0, 2.53, on, r=.02)
            if sk:
                S.side(rect(a, b, 2.22, 2.25), "cerna", .003, on)
                S.side(rect((a + b) / 2 - .012, (a + b) / 2 + .012, 2.24, 2.54), "cerna", .003, on)
    T.okno = okn

    def dv(S, a, b):
        S.side(rect(a, b, .31, 2.42), "cerna", -.006, "R")
        m = (a + b) / 2
        kridla_dveri(S, a, b, .31, 2.42)
        S.side(rect(a + .04, b - .04, 1.045, 1.325), "bila", -.004, "R")
        for p, q, u, v in ((a + .07, m - .08, a + .07, a + .33), (m + .08, b - .07, b - .33, b - .07)):
            S.side(rect(p, q, 1.40, 2.33, .015), "sklo", -.010, "R")
            S.side(rect(u, v, .43, .99, .015), "sklo", -.010, "R")
        S.side(rect(m - .03, m + .03, .31, 2.42), "podvozek", -.010, "R")
        for x in (a, b):
            S.side(rect(x - .008, x + .008, .31, 2.58), "podvozek", -.014, "R")
        S.side(rect(a, b, 2.42, 2.435), "podvozek", -.012, "R")
        S.side(rect(a + .01, b - .01, .25, .315), "zluta", .012, "R")
    T.dvere = dv

    def predek(S, F, cislo):
        X = [(8.05, .28), (8.93, .28), (9.02, .75), (9.06, 1.15), (9.16, 1.25), (9.13, 1.7), (9.03, 2.15), (8.93, 2.38), (8.70, 2.47), (8.35, 2.54), (8.05, 2.56)]
        S.side(rnd(poly(*X), .02), "cerna", -.004, "R")
        S.side(rnd(poly((8.15, 2.33), (8.80, 2.26), (8.87, 2.12), (8.96, 1.34), (8.40, 1.40), (8.28, 1.55)), .03), "sklo", -.012, "R")
        S.side(poly((8.10, 1.33), (8.45, 1.32), (8.90, 1.21), (8.55, 1.06), (8.10, 1.0)), "bila", -.002, "R")
        S.side(rnd(poly((8.15, 1.0), (8.50, 1.0), (8.95, 1.11), (8.90, .60), (8.15, .42)), .03), "sklo", -.012, "R")
        S.side(line([(8.05, .28), (8.05, 2.56)], .016), "podvozek", -.014, "R")
        S.side(rect(8.06, 8.92, .22, .285), "zluta", .012, "R")
        kridla_dveri(S, 8.06, 8.86, .29, 2.38, n=1)
        # levý bok: okno řidiče klesá k čelu
        S.side(poly((8.0, 1.33), *sm([(8.35, 1.33), (8.62, 1.28), (8.85, 1.14), (9.03, 1.02)], 3), *sm([(9.09, 1.30), (9.02, 1.80), (8.90, 2.30), (8.80, 2.45)], 3), (8.3, 2.56), (8.0, 2.58)), "cerna", 0, "L")
        S.side(rnd(poly((8.06, 1.38), (8.40, 1.38), (8.68, 1.31), (8.98, 1.12), (8.93, 1.8), (8.80, 2.32), (8.68, 2.44), (8.06, 2.52)), .03), "sklo", -.004, "L")
        S.side(rect(8.40, 8.43, 1.37, 2.50), "cerna", .003, "L")
        # čelní sklo s černým pruhem dole
        S.side(poly(*cel, (8.93, 2.66), (12, 2.66), (12, 1.075), (9.17, 1.075)), "cerna")
        S.end(rnd(poly((-1.10, 1.30), (1.10, 1.30), (1.09, 1.9), (1.03, 2.60), (-1.03, 2.60), (-1.09, 1.9)), .06), "sklo", -.003, mirror=False)
        S.end(rect(-.80, .80, 2.28, 2.56, .02), "displej", .001, mirror=False)
        S.end(line([(-.86, 1.20), (-.40, 1.28), (.05, 1.42)], .026), "podvozek", .016, mirror=False)
        S.end(line([(.86, 1.20), (.45, 1.28), (.12, 1.32)], .026), "podvozek", .016, mirror=False)
        # bílá maska, šedá šipka, oválné světlomety, červený nárazník
        S.end(poly((-.01, .20), (1.24, .20), (1.24, 1.075), (-.01, 1.075)), "bila", .001)
        S.end(poly((-.01, .20), (1.24, .20), (1.24, 1.0), (1.17, .90), (1.06, .74), (.88, .63), (.60, .585), (-.01, .57)), "cervena", .003)
        S.end(poly((-.01, .955), (.45, .985), (1.16, 1.075), (.45, 1.075), (-.01, 1.06)), "seda", .006)
        S.end(poly((-.01, .945), (.45, .975), (1.18, 1.07), (1.16, 1.078), (.45, .99), (-.01, .96)), "podvozek", .003)
        ov = affinity.rotate(ell(.955, .815, .255, .125, 22), 34)
        S.end(ov.buffer(.012), "podvozek", .004)
        S.end(ov, "svetleseda", .009)
        svetlo(S, .875, .755, .052, d=.012); svetlo(S, 1.025, .865, .056, d=.012)
        svetlo(S, .98, .41, .042, d=.004)
        S.end(line([(.62, .58), (.80, .30)], .008), "podvozek", -.001)
        spz(S, "f", .46)
        S.end(text(cislo, .115, .52, 1.125), "bila", .004, mirror=False)
    T.predek = predek

    def zadek(S, cislo):
        spara(S, .40, .38, 2.86)
        for on in "LR":
            S.side(rect(.60, 1.0, .585, 1.225), "podvozek", -.006, on)
            for i in range(11):
                S.side(rect(.61, .99, .60 + i * .057, .625 + i * .057), "tmavoseda", .006, on)
        S.side(line(sm([(-.2, .97), (.12, 1.03), (.40, 1.035)], 3), .012), "podvozek", -.003)
        S.side(poly((-.5, 1.01), (.39, 1.03), (.39, 2.9), (-.5, 2.9)), "bila")
        S.end(rnd(poly((-.92, 1.80), (.92, 1.80), (.98, 2.2), (.93, 2.64), (-.93, 2.64), (-.98, 2.2)), .08), "cerna", .003, "r", mirror=False)
        S.end(rnd(poly((-.86, 1.86), (.86, 1.86), (.92, 2.2), (.87, 2.58), (-.87, 2.58), (-.92, 2.2)), .07), "sklo", -.003, "r", mirror=False)
        for i in range(4):
            S.end(poly((-.01, 1.38 + i * .085), (.86, 1.47 + i * .085), (.86, 1.505 + i * .085), (-.01, 1.415 + i * .085)), "podvozek", -.012, "r")
        S.end(line([(-.90, 1.32), (.90, 1.32)], .009), "podvozek", -.004, "r", mirror=False)
        lampa = Polygon(sm([(1.06, .80), (1.15, .82), (1.19, 1.0), (1.20, 1.45), (1.15, 1.50), (1.10, 1.35), (1.05, 1.0), (1.06, .80)], 3)).buffer(0)
        S.end(lampa.buffer(.010), "podvozek", .006, "r")
        S.end(lampa, "svetla_zadni", .012, "r")
        S.end(lampa.intersection(box(0, 1.02, 2, 1.15)), "oranzova", .015, "r")
        S.end(lampa.intersection(box(0, .87, 2, .98)), "bila", .015, "r")
        S.end(rect(.70, .95, .50, .56, .02), "svetla_zadni", .006, "r")
        S.end(ell(0, 2.74, .10, .025, 12), "svetla_zadni", .008, "r", mirror=False)
        spz(S, "r", .90)
        S.end(affinity.scale(text(cislo, .115, .60, 1.12), -1, 1, origin=(0, 0)), "cervena", .004, "r", mirror=False)
        S.side(poly((-.5, .1), (-.5, .47), (.05, .415), (1.2, .283), (1.2, .1)), HOLE)
    T.zadek = zadek
    return T


@vuz
def icn95():
    T = _icn()
    L = 9.5

    def sp(S):
        cisla(S, "2744", .115, 6.95, 1.105, "cervena")
        S.side(ell(7.72, 1.18, .07, .034, 12), "oranzova", .010)
        blinkry(S, [3.53, 5.87, 7.84], .74); blinkry(S, [.95], .50)
        for x in (1.36, 2.70, 6.51):
            spara(S, x, .28, 1.33)
        for x in (3.38, 7.67):
            spara(S, x, .28, 1.0)
        spara(S, 8.02, .28, 2.86, "L"); spara(S, 8.02, 2.56, 2.86, "R")
        S.side(rect(1.76, 2.06, .75, .97), "podvozek", -.003); S.side(rect(1.768, 2.052, .758, .962), "cervena", 0)
    M, S = dil(T, 0, L, 0, True, True, [(.4, 1.3), (1.41, 2.65, 1.72, 1), (2.76, 4.33, 1.72, 1), (5.77, 6.45), (6.56, 7.92)],
               [(.4, 1.3), (1.41, 2.65, 1.72, 1), (2.76, 4.33, 1.72, 1), (4.44, 5.66, 1.41, 1), (5.77, 6.45), (6.56, 7.92)],
               [(4.42, 5.66)], [2.79, 7.07], [2.79], sp, "2744")
    M.slab(rnd(rect(3.86, 6.20, 2.4, 3.07), .2, 4), -.85, .85, "bila", .08); mrizka(M, 4.3, 5.8, .5, 3.07, n=8)
    M.box(1.7, 2.5, -.38, .38, 2.86, 2.91, "bila", .02)
    M.box(7.6, 8.1, -.25, .25, 2.86, 2.96, "svetleseda", .04)
    # zrcátka: vpravo dlouhé rameno shora dopředu, vlevo krátké
    for s, xk, yk in ((-1, 9.42, 1.36), (1, 9.18, 1.42)):
        M.tube([(8.86, s * 1.06, 2.66), (9.05, s * 1.24, 2.70), (xk - .06, s * yk, 2.66), (xk, s * yk, 2.56), (xk + .02, s * yk, 2.44)], [.035, .038, .038, .035, .03], "cerna", 9)
        _krabice_x(M, rnd(rect(s * yk - .10, s * yk + .10, 2.03, 2.50), .05, 3), xk - .05, xk + .10, "cerna", .035, zad="sklo")
    return Vuz("icn95", "bus", "SOR ICN 9,5", [Clanek(M, 0, L, napravy=[2.79, 7.07])], displej_celo=(L - .45, 0, 2.42, 1.6, .28), displej_bok=(7.24, 1.255, 2.40, 1.1, .20), pocet_2025=20)


# ---------------- Irisbus Crossway LE ----------------
def _cw():
    T = Typ(W=1.275, ze=2.6, z0=.29, kol=dict(r=.525, R=.48, ring=.03))
    T.bok = simp(sm([(.02, .29), (.003, .42), (0, .8), (0, 1.5), (.012, 2.05), (.032, 2.60), (.05, 2.80), (.085, 2.92), (.17, 2.99), (.36, 3.02)]), .002)
    T.nos = dict(plan=sm([(0, 0), (.010, .38), (.035, .72), (.075, .95), (.135, 1.10), (.22, 1.205), (.33, 1.25), (.48, 1.275)], 4),
                 prof=simp(sm([(.11, .29), (.03, .40), (.01, .60), (0, .90), (.018, 1.22), (.055, 1.7), (.115, 2.25), (.17, 2.60), (.205, 2.78), (.25, 2.90), (.36, 2.98), (.62, 3.02)]), .002), D=2.4)
    T.zad = dict(plan=sm([(0, 0), (.004, .5), (.018, .88), (.05, 1.07), (.10, 1.18), (.18, 1.25), (.30, 1.275)], 4),
                 prof=simp(sm([(.03, .29), (0, .44), (0, .70), (.022, .74), (.03, 1.5), (.05, 2.1), (.075, 2.60), (.10, 2.80), (.16, 2.95), (.25, 3.0), (.40, 3.02)]), .002), D=2.2)
    T.podlaha = lambda x: float(np.interp(x, [0, .25, .88], [.45, .39, .30])) + .015

    def pas(S, a, b, F, pr, zd):
        S.side(rect(a, b, 0, .69), "cervena")
        S.side(rect(.25, 11.55, 1.34, 1.58), "cervena")
        S.side(rect(.22, 11.62, 1.58, 2.94), "cerna")
        S.side(rect(.24, 11.60, 2.765, 2.775), "tmavoseda", .003)
    T.pas = pas

    def okn(S, on, a, b, typ=0, z0=1.62):
        if typ == 3:
            S.side(poly((b, 1.82), *sm([(.80, 1.82), (.55, 1.88), (.38, 2.05), (.31, 2.28)], 4), (.30, 2.67), (b, 2.67)), "sklo", -.004, on)
            return
        okno(S, a, b, z0, 2.40 if typ else 2.64, on, r=.02)
        if typ == 1:
            S.side(rect(a - .03, b + .03, 2.42, 2.755), "tmavoseda", .006, on)
            m = (a + b) / 2
            S.side(rect(a + .05, m - .005, 2.475, 2.665, .01), "sklo", 0, on)
            S.side(rect(m + .005, b - .05, 2.475, 2.665, .01), "sklo", .003, on)
        elif typ == 2:
            S.side(rect(a + .02, b - .02, 2.38, 2.66), "tmavoseda", .006, on)
            S.side(rect(a + .06, b - .06, 2.41, 2.63), "displej", .009, on)
    T.okno = okn

    def dv(S, a, b):
        S.side(rect(a, b, .30, 1.60), "cerna", 0, "R")
        S.side(rnd(rect(a, b, .30, 2.55), .10), "tmavoseda", .004, "R")
        S.side(rnd(rect(a + .035, b - .035, .33, 2.52), .08), "cerna", -.006, "R")
        m = (a + b) / 2
        ok = .075 if b - a > 1 else .10
        kridla_dveri(S, a + .035, b - .035, .33, 2.52)
        for p, q in ((a + ok, m - .095), (m + .095, b - ok)):
            for u, v in ((1.43, 2.40), (.86, 1.235), (.465, .765)):
                S.side(rect(p, q, u, v, .03), "sklo", -.012, "R")
        S.side(rect(m - .02, m + .02, .33, 2.5), "podvozek", -.012, "R")
        for y in ((a + ok + .10), (b - ok - .10)):
            S.side(rect(y - .075, y + .075, 1.29, 1.375, .025), "tmavoseda", .004, "R")
        S.side(rect(a + .01, b - .01, .245, .30), "zluta", .012, "R")
    T.dvere = dv

    def predek(S, F, cislo):
        S.side(rnd(poly((10.22, 1.60), (11.50, 1.42), (11.50, 2.64), (10.22, 2.64)), .04), "sklo", -.004, "L")
        S.side(poly((10.15, 1.58), (11.62, 1.36), (11.62, 1.60), (10.15, 1.62)), "cerna", 0, "L")
        S.side(rect(10.84, 10.87, 1.5, 2.64), "cerna", .003, "L")
        S.side(poly((11.61, .69), (13, .69), (13, 4), (11.61, 4)), "bila", .001)
        S.side(poly((11.70, 1.225), (13, 1.225), (13, 2.885), (11.72, 2.885), (11.70, 2.80)), "cerna", .002)
        S.side(rnd(poly((11.755, 1.30), (11.94, 1.30), (11.86, 2.35), (11.79, 2.60), (11.755, 2.60)), .02), "sklo", -.002)
        S.end(rnd(poly((-1.09, 1.30), (1.09, 1.30), (1.09, 2.2), (1.05, 2.82), (-1.05, 2.82), (-1.09, 2.2)), .08), "sklo", -.002, mirror=False)
        S.end(rnd(rect(-.95, .95, 2.44, 2.80), .06), "displej", .002, mirror=False)
        for s in (-1, 1):
            S.end(line([(s * .55, 1.16), (s * .60, 1.30), (s * .62, 1.95)], .028), "podvozek", .018, mirror=False)
        # červený lem pod sklem, bílá kapota do V, nárazník se světlomety
        S.end(poly((-.01, 1.15), (.80, 1.16), (1.24, 1.225), (-.01, 1.225)), "cervena", .003)
        S.end(poly((-.01, .20), (1.24, .20), (1.24, .86), (1.12, .80), (.72, .665), (-.01, .655)), "cervena", .004)
        S.end(line([(-.01, .66), (.72, .67), (1.12, .805), (1.24, .865)], .012), "podvozek", .002)
        S.end(rnd(poly((.62, .46), (1.13, .47), (1.14, .665), (.62, .635)), .02), "podvozek", .006)
        S.end(rnd(poly((.64, .48), (1.11, .49), (1.12, .645), (.64, .615)), .02), "svetleseda", .009)
        svetlo(S, .735, .548, .052, d=.012); svetlo(S, .885, .555, .056, d=.012)
        S.end(rect(.985, 1.10, .50, .625, .015), "oranzova", .012)
        svetlo(S, .90, .385, .038, d=.006)
        spz(S, "f", .44)
        S.end(text(cislo, .12, .55, .95), "cervena", .004, mirror=False)
    T.predek = predek

    def zadek(S, cislo):
        spara(S, .245, .40, 2.9, t=.012)
        for on in "LR":
            S.side(rnd(poly((.41, 1.15), (.69, 1.15), (.66, 1.42), (.62, 1.46), (.41, 1.46)), .02), "podvozek", -.006, on)
            for i in range(7):
                S.side(rect(.425, .645, 1.17 + i * .04, 1.187 + i * .04), "tmavoseda", .004, on)
            S.side(rect(1.15, 1.35, 1.17, 1.37, .02), "podvozek", -.003, on); S.side(rect(1.157, 1.343, 1.177, 1.363, .02), "bila", 0, on)
        S.side(rect(-.5, .235, .70, 1.34), "bila"); S.side(rect(-.5, .235, 1.34, 2.94), "bila")
        S.end(rnd(poly((-.86, 1.72), (.86, 1.72), (1.02, 1.90), (1.08, 2.4), (1.04, 2.90), (-1.04, 2.90), (-1.08, 2.4), (-1.02, 1.90)), .07), "cerna", .003, "r", mirror=False)
        S.end(rnd(poly((-.84, 1.86), (.84, 1.86), (.96, 2.0), (1.01, 2.4), (.97, 2.70), (-.97, 2.70), (-1.01, 2.4), (-.96, 2.0)), .06), "sklo", -.003, "r", mirror=False)
        for y in (.72, .88):
            S.end(ell(y, 2.80, .05, n=12), "svetla_zadni", .008, "r")
        S.end(line(sm([(-1.05, 1.58), (0, 1.53), (1.05, 1.58)], 4), .012), "podvozek", -.004, "r", mirror=False)
        S.end(rect(-.95, .95, .745, .757), "podvozek", -.004, "r", mirror=False)
        lampa = rnd(poly((1.10, .78), (1.19, .78), (1.195, 1.30), (1.14, 1.34), (1.11, 1.15)), .015)
        S.end(lampa.buffer(.01), "podvozek", .005, "r")
        for a, b, m in ((0, .93, "svetla_zadni"), (.945, 1.03, "bila"), (1.045, 1.14, "oranzova"), (1.155, 2, "svetla_zadni")):
            S.end(lampa.intersection(box(0, a, 2, b)), m, .012, "r")
        S.end(rect(-.34, .34, .82, .98, .02), "svetleseda", -.008, "r", mirror=False)
        S.end(rect(.74, .98, .50, .55, .01), "svetla_zadni", .006, "r")
        spz(S, "r", .90)
        S.end(affinity.scale(text(cislo, .12, .62, 1.20), -1, 1, origin=(0, 0)), "cervena", .004, "r", mirror=False)
        S.side(poly((-.5, .1), (-.5, .50), (0, .455), (.25, .39), (.88, .292), (.88, .1)), HOLE)
    T.zadek = zadek
    return T


@vuz
def crossway():
    T = _cw()
    L = 11.99

    def sp(S):
        cisla(S, "7819", .125, 9.92, 1.085, "cervena")
        blinkry(S, [2.55, 4.63, 6.58, 8.42], .36); blinkry(S, [10.03], .69)
        S.side(ell(10.08, 1.46, .035, .055, 10), "oranzova", .010)
        for x in (3.99, 7.02, 8.56):
            spara(S, x, .30, 2.76)
    M, S = dil(T, 0, L, 0, True, True, [(.30, 1.36, 3), (2.48, 3.94, 1, 1.82), (4.03, 4.74, 0, 1.82), (6.24, 6.97), (7.07, 8.51, 2), (8.60, 10.08, 1)],
               [(.30, 1.36, 3), (1.46, 2.38, 0, 1.82), (2.48, 3.94, 1, 1.82), (4.03, 4.74, 0, 1.82), (4.84, 6.14, 1), (6.24, 6.97), (7.07, 8.51, 1), (8.60, 10.08, 0)],
               [(1.45, 2.39), (4.80, 6.17), (10.20, 11.56)], [3.26, 9.33], [3.26], sp, "7819")
    for x in (2.70, 8.95):
        M.slab(poly((x, 3.0), (x + .05, 3.055), (x + .12, 3.07), (x + .95, 3.07), (x + 1.02, 3.055), (x + 1.07, 3.0)), -.42, .42, "bila", .02)
    M.slab(poly((10.28, 3.0), (10.30, 3.20), (10.45, 3.20), (11.0, 3.08), (11.10, 3.0)), -.55, .55, "bila", .05)
    kopule(M, 5.4, 7.4, .72, 2.98, 3.17, "bila", .15, .2, .06); mrizka(M, 5.8, 7.0, .45, 3.17, n=7)
    zrcatka(M, L - .36, 1.10, 2.68, L + .12, 1.40, 2.56, .20, .46, .026, .14)
    return Vuz("crossway", "bus", "Irisbus Crossway LE", [Clanek(M, 0, L, napravy=[3.26, 9.33])], displej_celo=(L - .165, 0, 2.62, 1.84, .32), displej_bok=(7.79, 1.255, 2.52, 1.32, .22), pocet_2025=8)


# ---------------- Irisbus Citelis 12 CNG ----------------
def _cit():
    T = Typ(W=1.25, ze=2.50, z0=.28, kol=dict(r=.55, R=.47, ring=.05))
    T.bok = simp(sm([(.025, .28), (.004, .45), (0, .8), (0, 1.3), (.01, 2.0), (.025, 2.50), (.045, 2.60), (.10, 2.69), (.21, 2.745), (.38, 2.765)]), .002)
    T.nos = dict(plan=sm([(0, 0), (.006, .35), (.022, .65), (.05, .87), (.10, 1.03), (.18, 1.15), (.29, 1.22), (.45, 1.25)], 4),
                 prof=simp(sm([(.09, .28), (.03, .38), (0, .53), (.006, .7), (.02, .95), (.03, 1.2), (.055, 1.6), (.095, 2.1), (.135, 2.50), (.165, 2.62), (.26, 2.715), (.45, 2.765)]), .002), D=2.4)
    T.zad = dict(plan=sm([(0, 0), (.004, .5), (.016, .85), (.045, 1.05), (.09, 1.16), (.17, 1.225), (.28, 1.25)], 4),
                 prof=simp(sm([(.03, .28), (0, .45), (.005, .72), (.02, .9), (.03, 1.6), (.05, 2.2), (.10, 2.50), (.18, 2.63), (.32, 2.72), (.52, 2.765)]), .002), D=2.2)
    T.podlaha = lambda x: .28 + max(0, (.88 - x) * .18) + .012

    def pas(S, a, b, F, pr, zd):
        S.side(rect(a, b, 0, .74), "cervena")
        S.side(rect(a, b, .74, .765), "podvozek", .002)
        S.side(rect(.91, 11.59, 1.26, 2.50), "cerna")
        S.side(rect(.95, 11.45, 2.525, 2.555), "seda", .008)
    T.pas = pas

    def okn(S, on, a, b, typ=0):
        if typ == 2:
            okno(S, a, b, 1.305, 2.05, on)
            S.side(rect(a, b, 2.14, 2.41, .02), "podvozek", .004, on)
            S.side(rect(a + .04, b - .04, 2.17, 2.38, .02), "displej", .006, on)
        else:
            okno(S, a, b, 1.305, 2.275, on, vent=1.91 if typ == 1 else None, t=.02)
    T.okno = okn

    def dv(S, a, b):
        S.side(rect(a, b, .28, 2.28), "cerna", .002, "R")
        dvere(S, a + .05, b - .05, .30, 2.20, "R", 2, ram="podvozek", okraj=.09, sg0=.41, sg1=2.02, r=.03, prah="seda", spara=.02)
        m = (a + b) / 2
        S.side(rect(m - .07, m + .07, .30, 2.19), "cerna", .002, "R")
        oblouky(S, a + .05, b - .05, .09, 1.44, .94, "zluta")
        S.side(rect(m - .20, m + .20, 2.41, 2.435), "seda", .02, "R")
        S.side(rect(m - .17, m - .01, 2.385, 2.41, .01), "svetla_predni", .014, "R")
        S.side(rect(m + .01, m + .17, 2.385, 2.41, .01), "svetla_zadni", .014, "R")
    T.dvere = dv

    def predek(S, F, cislo):
        # okno řidiče
        okno(S, 10.12, 11.50, 1.305, 2.275, "L", r=.05, t=.02)
        S.side(rect(10.80, 10.83, 1.31, 2.27), "cerna", .003, "L")
        S.side(rect(11.59, 12.6, 0, 3), "bila")
        S.side(poly((11.50, 0), (12.6, 0), (12.6, .57), (11.93, .60), (11.80, .69), (11.59, .755), (11.50, .755)), "cervena")
        S.side(rnd(poly((11.67, 1.16), (12.6, 1.16), (12.6, 2.61), (11.70, 2.61)), .07), "cerna", .002)
        # čelní sklo přes celou šířku v černém rámu, displej a stěrače
        S.end(rnd(poly((-1.10, 1.16), (1.10, 1.16), (1.10, 2.44), (1.03, 2.60), (.80, 2.635), (-.80, 2.635), (-1.03, 2.60), (-1.10, 2.44)), .06), "cerna", .002, mirror=False)
        S.end(rnd(poly((-1.065, 1.22), (1.065, 1.22), (1.065, 2.42), (.99, 2.56), (.78, 2.595), (-.78, 2.595), (-.99, 2.56), (-1.065, 2.42)), .05), "sklo", -.004, mirror=False)
        S.side(rnd(poly((11.755, 1.22), (11.92, 1.22), (11.86, 2.40), (11.755, 2.40)), .03), "sklo", -.004)
        S.end(rect(-.86, .76, 2.27, 2.55, .03), "displej", 0, mirror=False)
        S.end(line([(.06, 1.19), (.45, 1.27), (.88, 1.50)], .024), "podvozek", .014, mirror=False)
        S.end(line([(-.78, 1.19), (-.38, 1.24), (.0, 1.40)], .024), "podvozek", .014, mirror=False)
        # maska, světlomety, nárazník
        S.end(rect(-.01, .60, .725, .745), "podvozek", .003)
        S.end(rect(-.01, 1.24, .2, .725), "cervena")
        S.end(rect(-.62, .62, 1.075, 1.095), "seda", .008, mirror=False)
        sv = poly(*sm([(.60, .62), (.70, .80), (.82, .98), (.99, 1.085), (1.13, 1.075), (1.20, .95), (1.215, .60)], 4), (.75, .565))
        S.end(sv.buffer(.014), "cervena", .004); S.end(sv, "seda", .010)
        for y, z, r in ((1.04, .955, .058), (.90, .775, .055), (1.07, .775, .055)):
            svetlo(S, y, z, r, d=.016)
        S.end(ell(1.135, .87, .025, .05, 10), "oranzova", .015)
        S.end(ell(1.0, .40, .05), "seda", .004); svetlo(S, 1.0, .40, .036, d=.010)
        spz(S, "f", .44)
        S.end(text(cislo, .11, .42, .90), "cervena", .004, mirror=False)
        S.side(poly((11.705, .64), (11.705, .95), (11.76, 1.05), (11.82, 1.075), (11.82, .59), (11.76, .60)), "seda", .010)
    T.predek = predek

    def zadek(S, cislo):
        S.side(rect(-.5, .88, .765, 3), "bila")
        S.side(line([(-.2, 2.13), (.12, 2.13), (.83, 1.86), (.83, .92), (-.2, .92)], .014), "podvozek", -.006)
        for i, a in enumerate((.35, .40, .47)):
            S.side(rect(a, .77, 2.545 + i * .042, 2.563 + i * .042), "podvozek", -.006)
        S.side(rect(.12, .40, 1.20, 1.55, .02).buffer(.005), "podvozek", -.003, "R"); S.side(rect(.12, .40, 1.20, 1.55, .02), "bila", 0, "R")
        S.end(rnd(poly((-1.0, 1.90), (1.0, 1.90), (1.0, 2.50), (.95, 2.56), (-.95, 2.56), (-1.0, 2.50)), .05), "cerna", .003, "r", mirror=False)
        S.end(rnd(poly((-.95, 1.95), (.95, 1.95), (.95, 2.47), (.91, 2.51), (-.91, 2.51), (-.95, 2.47)), .04), "sklo", -.004, "r", mirror=False)
        S.end(rect(-.22, .30, 2.12, 2.34, .02), "displej", -.002, "r", mirror=False)
        vik = poly((-1.10, .885), (1.10, .885), (1.13, 1.68), (1.06, 1.77), (.95, 1.78), (.92, 1.855), (-.92, 1.855), (-.95, 1.78), (-1.06, 1.77), (-1.13, 1.68))
        S.end(vik.buffer(.009), "podvozek", -.006, "r", mirror=False); S.end(vik.buffer(-.009), "bila", 0, "r", mirror=False)
        for z in (1.56, 1.64):
            S.end(ell(-.66, z, .24, .026, 14), "podvozek", -.008, "r", mirror=False)
        S.end(ell(-.05, 1.845, .16, .02, 12), "seda", .010, "r", mirror=False)
        for y, m in ((1.03, "oranzova"), (.86, "svetla_zadni"), (.69, "seda")):
            S.end(ell(y, .80, .062), "podvozek", .003, "r"); S.end(ell(y, .80, .05), m, .012, "r")
        S.end(ell(1.12, 1.99, .062), "podvozek", .003, "r")
        S.end(ell(1.12, 1.99, .05), "svetla_zadni", .012, "r")
        S.end(rect(-.42, .42, .745, .855, .02), "seda", -.004, "r", mirror=False)
        spz(S, "r", .80)
        S.end(rect(-1.24, 1.24, .1, .72), "cervena", 0, "r", mirror=False)
        S.end(rect(-1.24, 1.24, .50, .512), "podvozek", -.004, "r", mirror=False)
        S.end(affinity.scale(text(cislo, .11, .68, 1.36), -1, 1, origin=(0, 0)), "cervena", .004, "r", mirror=False)
        S.side(poly((-.5, .1), (-.5, .52), (0, .45), (.88, .282), (.88, .1)), HOLE)
    T.zadek = zadek
    return T


@vuz
def citelis():
    T, L, cislo = _cit(), 11.99, "7005"

    def sp(S):
        cisla(S, cislo, .115, 8.80, 1.07, "cervena")
        blinkry(S, (.79, 2.55, 5.43, 7.12, 9.94), .60)
        for x in (3.98, 8.56):
            spara(S, x, .30, 1.26)
        for z in (.58, .64):
            S.side(rect(4.10, 4.53, z, z + .02), "podvozek", -.004)
        for x in (2.51, 5.42, 7.11, 9.95):
            S.side(ell(x, 1.10, .045, n=10), "zluta", .012, "R")
        for x in (2.50, 5.45, 10.01):
            S.side(ell(x, 1.38, .04, n=10), "svetla_zadni", .010, "R")
        for x in (5.44, 7.08):
            S.side(rect(x - .025, x + .025, 1.73, 1.83), "oranzova", .012, "R")
    M, S = dil(T, 0, L, 0, True, True, [(2.63, 3.93, 1), (4.02, 5.32, 1), (7.21, 8.52, 2), (8.61, 9.91, 1)],
               [(1.02, 2.50, 0), (2.63, 3.93, 1), (4.02, 5.32, 1), (5.44, 7.05, 0), (7.21, 8.52, 1), (8.61, 9.98, 0)],
               [(.90, 2.41), (5.52, 7.04), (10.07, 11.58)], [3.20, 9.34], [3.20], sp, cislo)
    # nádrže CNG: nízký kryt po celé šířce a vyšší užší hřbet, vpředu klimatizace kabiny
    kopule(M, .92, 6.10, 1.03, 2.72, 2.99, "bila", .34, .42, .10)
    kopule(M, 1.75, 6.55, .76, 2.72, 3.24, "bila", .75, 1.05, .14)
    M.box(.93, 6.09, -1.045, 1.045, 2.735, 2.775, "seda", .01)
    M.box(8.67, 9.82, -.42, .42, 2.75, 2.795, "seda", .02)
    kopule(M, 10.80, 11.44, .55, 2.72, 2.96, "bila", .06, .12, .06)
    mrizka(M, 11.05, 11.32, .4, 2.96, n=4)
    zrcatka(M, L - .37, 1.10, 2.42, L + .17, 1.34, 2.32, .20, .44, .03, .14, strany=(-1,))
    zrcatka(M, L - .37, 1.12, 2.46, L - .22, 1.44, 2.32, .20, .44, .026, .14, strany=(1,))
    return Vuz("citelis", "bus", "Irisbus Citelis 12 CNG", [Clanek(M, 0, L, napravy=[3.20, 9.34])], displej_celo=(L - .11, -.05, 2.41, 1.6, .27), displej_bok=(7.865, 1.255, 2.275, 1.2, .21), pocet_2025=5)
