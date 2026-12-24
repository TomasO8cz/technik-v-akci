"""Tramvaje Tatra a jejich brněnské přestavby. Míry: DPMB, ostatní z bočních nákresů a fotek."""
from spolecne import *


def okna_ram(S, xs, z0, z1, on, vent=None, r=.10, ram=.025):
    for a, b in xs:
        okno(S, a, b, z0, z1, on, vent=vent, r=r, ram=ram, t=.016)


def poutace(S, xs, z, on="R"):
    """Tlačítka dveří."""
    for x in xs:
        S.side(ell(x, z, .045, n=10), "zluta", .012, on)


# ---------------- Tatra T3 (T3G / T3P / T3R) ----------------
def t3():
    W = 1.25
    L = 13.97
    M = Mesh()
    bok = simp([(.075, .28), (.03, .5), (.006, .85), (0, 1.2), (.004, 1.55), (.035, 2.05), (.085, 2.5), (.092, 2.55), (.10, 2.6), (.145, 2.74), (.235, 2.86), (.37, 2.93), (.55, 2.975), (.8, 3.0)], .001)
    ze = 2.55
    puds = sm([(0, 0), (.02, .35), (.075, .68), (.17, .93), (.31, 1.09), (.52, 1.19), (.80, 1.24), (1.05, 1.25)], 4)
    nos = dict(plan=puds, D=1.5,
               prof=simp([(.30, .28), (.20, .45), (.115, .72), (.055, 1.0), (.02, 1.3), (0, 1.58), (.022, 1.64), (.41, 2.47), (.36, 2.49), (.355, 2.55), (.365, 2.75), (.41, 2.85), (.52, 2.92), (.72, 2.965), (1.05, 2.99), (1.4, 3.0)], .001))
    zad = dict(plan=puds, D=1.5,
               prof=simp([(.32, .28), (.18, .45), (.09, .72), (.045, 1.0), (.015, 1.3), (0, 1.58), (.02, 1.64), (.19, 2.47), (.17, 2.49), (.175, 2.55), (.20, 2.75), (.25, 2.85), (.36, 2.92), (.6, 2.965), (.95, 2.99), (1.4, 3.0)], .001))
    S = Shell(.06, 13.88, W, bok, ze, front=nos, rear=zad)
    S.band(0, .70, "bila"); S.band(.70, 1.38, "cervena"); S.band(1.38, 1.555, "bila"); S.band(1.555, 2.55, "tmavoseda")
    lem(S, 2.535, 2.565, .015, "seda")
    # čelo a záď
    for which, zh in (("f", 2.40), ("r", 2.38)):
        S.end(rnd(poly((-.985, 1.66), (.985, 1.66), (.935, zh), (.55, zh + .025), (-.55, zh + .025), (-.935, zh)), .12), "cerna", .006, which, mirror=False)
        S.end(rnd(poly((-.955, 1.69), (.955, 1.69), (.905, zh - .03), (.55, zh - .005), (-.55, zh - .005), (-.905, zh - .03)), .10), "sklo", -.006, which, mirror=False)
        S.end(ell(.985, 1.22, .033, .06), "oranzova", .012, which)
    S.end(rect(-.60, .60, 2.575, 2.80, .04), "podvozek", .006, mirror=False)
    S.end(rect(-.57, .57, 2.60, 2.775, .03), "displej", .009, mirror=False)
    svetlo(S, .76, 1.02, .105)
    S.end(text("1593", .15, 0, 1.0), "bila", .004, mirror=False)
    S.end(line([(.05, 1.67), (.42, 2.25)], .024), "podvozek", .014, mirror=False)
    S.end(line([(-.75, 1.67), (-.38, 2.25)], .024), "podvozek", .014, mirror=False)
    for z, m in ((1.12, "oranzova"), (.98, "svetla_zadni"), (.86, "svetla_zadni")):
        S.end(rect(.80, .92, z - .055, z + .055, .02), "podvozek", .008, "r")
        S.end(rect(.815, .905, z - .04, z + .04, .015), m, .014, "r")
    S.end(rect(.52, .60, 2.62, 2.70, .02), "svetla_zadni", .012, "r")
    S.end(affinity.scale(text("1593", .13, 0, 1.0), -1, 1, origin=(0, 0)), "bila", .004, "r", mirror=False)
    # boky
    kab = poly((13.10, 1.73), (13.13, 2.40), (13.19, 2.47), (13.42, 2.47), (13.74, 1.70), (13.70, 1.67), (13.16, 1.67))
    S.side(kab.buffer(.022), "cerna", .004); S.side(rnd(kab, .05), "sklo", -.004)
    zk = poly((.15, 1.70), (.32, 2.47), (.80, 2.47), (.86, 2.41), (.86, 1.73), (.80, 1.67), (.18, 1.67))
    S.side(zk.buffer(.022), "cerna", .004); S.side(rnd(zk, .05), "sklo", -.004)
    okna_ram(S, [(2.62, 3.92), (4.07, 5.38), (7.13, 8.44), (8.59, 9.89), (10.04, 11.36)], 1.675, 2.47, "R", 2.13)
    okna_ram(S, [(1.06, 2.42), (2.62, 3.92), (4.07, 5.38), (5.57, 6.93), (7.13, 8.44), (8.59, 9.89), (10.04, 11.36), (11.55, 12.92)], 1.675, 2.47, "L", 2.13)
    for a in (1.05, 5.60, 11.60):
        dvere_skladaci(S, a, a + 1.33, .335, 2.515, "R", 4, zm=1.57, sg0=.66, sg1=2.47)
        S.side(rect(a - .17, a + 1.5, .20, .30), "podvozek", .004, "R")
    poutace(S, [.85, 2.56, 5.44, 7.16, 11.42, 13.08], 1.38)
    S.side(rect(8.62, 9.86, 2.18, 2.44, .02), "displej", -.001, "R")
    cislo_vozu(S, "1593", .125, 11.05, 1.405, "cervena")
    for x in (13.44,):
        S.side(rect(x - .035, x + .035, 1.06, 1.18, .01), "oranzova", .008); S.side(rect(x - .035, x + .035, .90, 1.03, .01), "bila", .008)
    lem(S, .69, .80, .07, "cerna", 0, S.hf - .20)
    a, b = S._v_side(.69), S._v_side(.80)
    for k in (1, -1):
        S.layers.append((k, box(S.hr + .20, a, S.U + .01, b), "cerna", .07))
    wells = [jama(M, S, 3.83, 1.30, W, .28, .585), jama(M, S, 10.10, 1.30, W, .28, .585)]
    for x in (3.83, 10.10):
        tram_bogie(M, x, 1.9, .35)
    S.build(M, "seda")
    S.roof(M, "seda")
    S.floor(M, wells)
    for x0, x1 in ((1.25, 2.38), (5.7, 6.85), (11.3, 12.42)):
        strecha_box(M, x0, x1, .35, 2.99, 3.045, "seda", .03, .015)
    strecha_box(M, 7.4, 9.3, .55, 2.99, 3.10, "podvozek", .05, .02)
    M.box(9.75, 11.45, -.62, .62, 2.99, 3.04, "podvozek", .015)
    pantograph(M, 10.35, 1, 3.03, 5.5)
    sprahlo(M, 13.72, 1, .46); sprahlo(M, .25, -1, .46)
    zrcatko(M, 13.30, -1.16, 2.33, -1, .16, .30, .12, .14)
    zrcatko(M, 13.30, 1.16, 2.33, 1, .16, .30, .12, .14)
    M.box(12.05, 13.25, -.85, .85, .10, .285, "podvozek", .02)
    return Vuz("t3", "tram", "Tatra T3", [Clanek(M, 0, L, podvozky=[3.83, 10.10])], displej_celo=(13.56, 0, 2.69, 1.14, .175), displej_bok=(9.24, -1.2, 2.31, 1.24, .26),
               delka_se_sprahly_cm=1510, pocet_2025=41)


# ---------------- hranaté čelo T6A5 / KT8D5 ----------------
def hran_celo(z_strechy=2.93, sikme=.40):
    plan = simp(sm([(0, 0), (.012, .45), (.04, .78), (.085, .92), (.18, 1.0), (.40, 1.06), (.8, 1.15), (1.15, 1.215), (1.45, 1.25)], 4), .001)
    prof = simp([(.36, .38), (.24, .55), (.16, .78), (.08, 1.1), (.0, 1.46), (.012, 1.55), (.10, 1.95), (sikme - .055, 2.80), (sikme - .025, 2.88), (sikme + .04, 2.935), (sikme + .22, 2.955), (sikme + .7, 2.985), (sikme + 1.3, 3.02)], .001)
    return dict(plan=plan, prof=prof, D=2.6)


def hran_bok(z0):
    return simp([(.04, z0), (.012, .55), (0, .8), (0, 1.5), (.02, 2.1), (.055, 2.82), (.07, 2.88), (.105, 2.935), (.19, 2.99), (.33, 3.04), (.52, 3.08), (.75, 3.105), (.95, 3.11)], .001)


def hran_kresba(S, X, cislo, on="LR", zadni=False, zsvetla="f"):
    """Kresba kabiny; X(t) = vzdálenost t od čela."""
    w = "r" if zadni else "f"
    # pruhy klesající k čelu
    S.side(poly((X(-1), 1.29), (X(.05), 1.29), (X(1.05), 1.47), (X(1.05), 1.66), (X(.05), 1.48), (X(-1), 1.48)), "bila", 0, on)
    S.side(poly((X(-1), .74), (X(1.05), .74), (X(1.05), 1.47), (X(.05), 1.29), (X(-1), 1.29)), "cervena", 0, on)
    S.side(poly((X(-1), 1.48), (X(.05), 1.48), (X(1.05), 1.66), (X(1.05), 2.86), (X(-1), 2.86)), "tmavoseda", 0, on)
    k = rnd(poly((X(.20), 1.74), (X(.55), 2.79), (X(.93), 2.79), (X(.98), 2.74), (X(.98), 1.72), (X(.93), 1.69), (X(.24), 1.69)), .05)
    S.side(k.buffer(.025), "cerna", .004, on); S.side(k, "sklo", -.004, on)
    S.side(rect(X(.22), X(.96), 2.02, 2.045), "cerna", .003, on)
    S.side(rect(X(.12) - .001, X(1.0), .74, .762), "podvozek", .004, on)
    # čelo
    s = rnd(poly((-.93, 1.62), (.93, 1.62), (.90, 2.86), (-.90, 2.86)), .09)
    S.end(s.buffer(.03), "cerna", .006, w, mirror=False); S.end(s, "sklo", -.006, w, mirror=False)
    S.end(rect(-.95, .95, .66, .76, .02), "podvozek", .05, w, mirror=False)
    if not zadni or zsvetla == "f":
        svetlo(S, .70, 1.03, .095, w)
        S.end(rect(-.80, .80, 2.55, 2.80, .03), "displej", -.002, w, mirror=False)
        S.end(line([(.02, 1.62), (.62, 2.30)], .026), "podvozek", .012, w, mirror=False)
        S.end(rect(.86, .92, .97, 1.09, .01), "oranzova", .012, w)
    else:
        S.end(rect(-.30, .30, 2.58, 2.80, .03), "displej", -.002, w, mirror=False)
        for z, m in ((1.14, "oranzova"), (1.0, "svetla_zadni"), (.87, "svetla_zadni")):
            S.end(ell(.74, z, .058), "podvozek", .008, w); S.end(ell(.74, z, .046), m, .016, w)
    S.end(affinity.scale(text(cislo, .15, 0, 1.0), -1 if zadni else 1, 1, origin=(0, 0)), "bila", .004, w, mirror=False)
    x = X(.24)
    S.side(rect(x - .03, x + .03, 1.18, 1.34, .008), "oranzova", .01, on); S.side(rect(x - .03, x + .03, 1.06, 1.17, .008), "bila", .01, on)
    S.side(rect(x - .03, x + .03, .93, 1.05, .008), "svetla_zadni", .01, on)


# ---------------- Tatra T6A5 ----------------
def t6a5():
    W, L = 1.25, 14.65
    M = Mesh()
    c = hran_celo()
    S = Shell(.08, L, W, hran_bok(.38), 2.88, front=c, rear=c)
    S.band(0, .72, "bila"); S.band(.72, 1.47, "cervena"); S.band(1.47, 1.655, "bila"); S.band(1.655, 2.86, "tmavoseda")
    hran_kresba(S, lambda t: L - t, "1203")
    hran_kresba(S, lambda t: .08 + t, "1203", zadni=True, zsvetla="r")
    okna_ram(S, [(2.84, 4.50), (4.66, 6.32), (8.44, 10.11), (10.27, 11.94)], 1.73, 2.77, "R")
    okna_ram(S, [(1.24, 2.66), (2.84, 4.50), (4.66, 6.32), (6.49, 8.27), (8.44, 10.11), (10.27, 11.94), (12.11, 13.52)], 1.73, 2.77, "L")
    for on, xs in (("R", [(2.84, 4.50), (4.66, 6.32), (10.27, 11.94)]), ("L", [(1.24, 2.66), (2.84, 4.50), (4.66, 6.32), (6.49, 8.27), (8.44, 10.11), (10.27, 11.94), (12.11, 13.52)])):
        for a, b in xs:
            S.side(rect(a, b, 2.45, 2.482), "cerna", .003, on); S.side(rect((a + b) / 2 - .015, (a + b) / 2 + .015, 2.46, 2.77), "cerna", .003, on)
    S.side(rect(8.56, 9.98, 2.49, 2.75, .02), "displej", -.001, "R")
    for a in (1.04, 6.65, 12.25):
        S.side(rect(a, a + 1.45, .30, 2.86), "seda", .001, "R")
        dvere(S, a + .03, a + 1.42, .38, 2.51, "R", 2, ram="seda", okraj=.12, sg0=.75, sg1=2.38, r=.06, spara=.03, prah="podvozek")
        S.side(rect(a, a + 1.45, 2.505, 2.53), "cerna", .003, "R")
        poutace(S, [a + .64, a + .81], 1.45)
    cislo_vozu(S, "1203", .125, 11.4, 1.50, "cervena")
    for x in (4.44, 11.05):
        S.side(rect(x - .12, x + .12, 1.02, 1.16, .01), "podvozek", -.003)
    for x in (2.6, ):
        for zz in (.5, .95, 1.4, 1.85, 2.3, 2.72):
            S.side(rect(x - .03, x + .03, zz - .11, zz + .11, .01), "kov", .012, "R")
    wells = [jama(M, S, 4.06, 1.32, W, .38, .70), jama(M, S, 10.68, 1.32, W, .38, .70)]
    for x in (4.06, 10.68):
        tram_bogie(M, x, 1.9, .35)
    # spodek dveří je níž než sukně
    for a, b in ((.95, 2.7), (6.36, 8.3), (12.0, 13.6)):
        M.box(a, b, -W + .04, -W + .25, .30, .385, "podvozek", .01)
    S.build(M, "bila")
    S.roof(M, "bila")
    S.floor(M, wells)
    zr = 3.10
    for a in (3.85, 4.77, 5.75):
        strecha_box(M, a, a + .88, .62, zr, zr + .30, "tmavoseda", .02, .02)
    for a in (2.0, 7.15, 12.0):
        strecha_box(M, a, a + .5, .4, zr - .09, zr + .05, "seda", .02, .012)
    M.box(8.6, 11.75, -.60, .60, zr - .01, zr + .05, "podvozek", .015)
    pantograph(M, 10.50, -1, zr + .04, 5.5)
    strecha_box(M, 12.75, 13.65, .70, 2.98, 3.42, "bila", .02, .04, sk2=.33)
    mrizka(M, 12.80, 13.25, .5, 3.42)
    for s in (1, -1):
        for i in range(6):
            M.slab(poly((12.86 + i * .075, 3.17), (12.90 + i * .075, 3.17), (12.97 + i * .075, 3.35), (12.93 + i * .075, 3.35)), *sorted((s * .69, s * .706)), "podvozek")
    sprahlo(M, L - .25, 1, .55, .62); sprahlo(M, .32, -1, .55, .62)
    M.box(L - 1.55, L - .45, -.85, .85, .12, .385, "podvozek", .02)
    for s in (1, -1):
        zrcatko(M, L - .22, s * 1.0, 2.0, s, .16, .30, .14, .16)
    return Vuz("t6a5", "tram", "Tatra T6A5", [Clanek(M, .08, L, podvozky=[4.06, 10.68])], displej_celo=(L - .36, 0, 2.675, 1.6, .25), displej_bok=(9.27, -1.22, 2.62, 1.42, .26),
               delka_se_sprahly_cm=1564, pocet_2025=34)


# ---------------- Tatra KT8D5R.N2 ----------------
def kt8():
    W, L = 1.24, 30.30
    zi = [11.40, 18.90]                       # osy kloubů

    def okna(S, xs):
        okna_ram(S, xs, 1.71, 2.785, "LR", 2.32)

    def dv(S, a, b, n, prah=True):
        S.side(rect(a, b, .30, 2.86), "seda", .001)
        dvere_skladaci(S, a + .015, b - .015, .355, 2.59, "LR", n, zm=1.60, sg0=.71, sg1=2.53)
        S.side(rect(a, b, 2.585, 2.61), "cerna", .003)
        if prah:
            S.side(rect(a, b, .30, .365), "zluta", .006)

    def pruhy(S, zc=1.47):
        S.band(0, .71, "bila"); S.band(.71, 1.47, "cervena"); S.band(1.47, 1.655, "bila"); S.band(1.655, 2.86, "tmavoseda")

    def krajni(zdvih):
        M = Mesh()
        x0 = 19.40
        X = lambda t: L - t
        S = Shell(x0, L, W, hran_bok(.30), 2.88, front=hran_celo(sikme=.36))
        pruhy(S); S.band(2.945, 4, "seda")
        hran_kresba(S, X, "1737")
        dv(S, X(2.32), X(1.20), 3); dv(S, X(8.38), X(6.90), 4)
        okna(S, [(X(4.74), X(3.05)), (X(6.58), X(4.88))])
        okna_ram(S, [(X(10.42), X(8.70))], 1.71, 2.785, "LR")
        S.side(rect(X(10.28), X(8.82), 2.43, 2.69, .02), "displej", -.001)
        S.side(rect(X(4.84), X(4.78), 2.07, 2.24, .01), "oranzova", .012)
        poutace(S, [X(1.11), X(2.40), X(6.75), X(8.49)], 1.455, "LR")
        for a in (5.95, 9.35):
            S.side(ell(X(a), .555, .045, n=10), "oranzova", .012)
        S.side(rect(X(4.18), X(3.92), 1.01, 1.17, .01), "podvozek", -.003)
        cislo_vozu(S, "1737", .115, X(2.63), 2.24, "bila")
        # sukně je u podvozků a mezi dveřmi vyšší
        for a, b in ((-1, 1.16), (5.24, 6.66), (8.62, 10.10)):
            S.side(rect(X(b), X(a), 0, .40), HOLE)
        wells = [jama(M, S, X(3.90), 1.36, W, .40, .60, skos=.05)]
        S.side(rect(x0 - 1, X(10.05), 0, .70), HOLE)
        M.box(x0 + .02, X(10.05), -W + .06, W - .06, .69, .74, "podvozek")
        wells.append(box(x0 - 1, -3, X(10.05), 3))
        tram_bogie(M, X(3.90), 1.9, .35)
        S.build(M, "bila")
        S.roof(M, "seda")
        S.floor(M, wells, .405)
        for a, b in ((1.0, 2.55), (6.66, 8.62)):
            M.box(X(b), X(a), -W + .16, W - .16, .30, .41, "podvozek", .01)
        S.cap(M, x0, -1)
        zr = 3.10
        strecha_box(M, X(10.80), X(6.15), .80, zr - .06, zr + .27, "tmavoseda", .01, .02)
        M.box(X(10.80), X(6.25), -.86, .86, zr + .26, zr + .33, "podvozek", .015)
        M.box(X(4.6), X(3.25), -.62, .62, zr, zr + .07, "podvozek", .015)
        pantograf_plny(M, X(3.90), zr + .06, 5.5 if zdvih else 3.86, 1.75 if zdvih else 2.0)
        M.lathe([(0, .12), (.15, .12), (.15, -.12), (0, -.12)], X(1.74), 3.08, "kov", 10, 1, .5)
        sprahlo(M, X(.32), 1, .56, .62)
        M.box(X(1.25), X(.55), -.85, .85, .10, .405, "podvozek", .02)
        for s in (1, -1):
            zrcatko(M, X(.62), s * 1.06, 2.75, s, .15, .30, .12, .10)
        bellows(M, x0, zi[1], W - .05, .71, 3.06, .2, 7, .05, "mech", drum=False)
        return M

    def stred():
        M = Mesh()
        a, b = 11.90, 18.40
        S = Shell(a, b, W, hran_bok(.22), 2.88)
        pruhy(S); S.band(2.945, 4, "seda")
        m = (a + b) / 2
        S.side(poly((12.45, 1.66), (13.20, 1.17), (17.10, 1.17), (17.85, 1.66)), "tmavoseda")
        S.side(poly((11, 1.48), (12.47, 1.48), (13.22, .995), (17.08, .995), (17.83, 1.48), (19, 1.48), (19, 1.656), (17.86, 1.656), (17.10, 1.165), (13.20, 1.165), (12.44, 1.656), (11, 1.656)), "bila")
        for p in (poly((12.39, 2.785), (14.07, 2.785), (14.07, 1.21), (13.27, 1.21), (12.39, 1.74)), poly((17.91, 2.785), (16.23, 2.785), (16.23, 1.21), (17.03, 1.21), (17.91, 1.74))):
            S.side(rnd(p, .09).buffer(.025), "cerna", .004); S.side(rnd(p, .09), "sklo", -.004)
        for u, v in ((12.39, 14.07), (16.23, 17.91)):
            S.side(rect(u, v, 2.30, 2.335), "cerna", .003); S.side(rect((u + v) / 2 - .015, (u + v) / 2 + .015, 2.32, 2.785), "cerna", .003)
        dv(S, 14.40, 15.90, 4, False)
        S.side(rect(14.5, 15.8, .225, .35), "seda", .012)
        poutace(S, [14.30, 16.0], 1.455, "LR")
        S.side(ell(16.0, 1.32, .045, n=10), "podvozek", .012)
        for u in (12.5, 17.8):
            S.side(rect(u - .13, u + .13, 1.01, 1.17, .01), "podvozek", -.003)
        for q in (1, -1):
            f = (lambda t: a + t) if q == 1 else (lambda t: b - t)
            S.side(poly((f(-1), 0), (f(.65), 0), (f(.65), .22), (f(.40), .70), (f(-1), .70)), HOLE)
        for u, v in ((a + .02, a + .55), (b - .55, b - .02)):
            M.box(u, v, -W + .06, W - .06, .69, .74, "podvozek")
        S.build(M, "bila")
        S.roof(M, "seda")
        S.floor(M, [box(a - 1, -3, a + .62, 3), box(b - .62, -3, b + 1, 3)])
        for u in (a + .60, b - .63):
            M.box(u, u + .03, -W + .06, W - .06, .23, .72, "podvozek")
        S.cap(M, a, -1); S.cap(M, b, 1)
        strecha_box(M, 13.20, 16.72, .82, 3.03, 3.46, "tmavoseda", .02, .02)
        for u in (13.4, 14.6, 15.6):
            mrizka(M, u, u + .9, .55, 3.46)
        for i in (0, 1):
            tram_bogie(M, zi[i], 1.9, .35)
            bellows(M, (a, b)[i], zi[i], W - .05, .71, 3.06, .2, 7, .05, "mech", drum=True)
        return M

    k = krajni(True)
    z = otoc(krajni(False), L / 2)
    return Vuz("kt8", "tram", "Tatra KT8D5R.N2", [Clanek(k, 19.40, L, podvozky=[26.40]), Clanek(stred(), 11.90, 18.40, podvozky=zi), Clanek(z, 0, 10.90, podvozky=[3.90])],
               displej_celo=(L - .31, 0, 2.675, 1.6, .25), displej_bok=(20.75, -1.21, 2.56, 1.46, .26), obousmerna=True, delka_se_sprahly_cm=3124, pocet_2025=22)


# ---------------- Vario LFR.E a LF2R.E ----------------
def vario(dlouhe):
    L = 22.52 if dlouhe else 14.97
    W, ze = 1.24, 2.55
    F = L - 14.97
    cis = "1072" if dlouhe else "1523"
    bok = simp(sm([(.02, .26), (0, .5), (0, 1.3), (.015, 2.0), (.05, 2.55), (.085, 2.66), (.15, 2.78), (.28, 2.90), (.46, 2.98), (.70, 3.03), (.95, 3.055)]))
    nos = dict(plan=simp(sm([(0, 0), (.015, .4), (.06, .72), (.14, .92), (.27, 1.05), (.55, 1.145), (.95, 1.21), (1.35, 1.24)], 4), .001),
               prof=simp(sm([(.11, .26), (.055, .38), (.03, .6), (.015, .8), (0, 1.05), (0, 1.40), (.04, 1.72), (.11, 2.05), (.205, 2.38), (.27, 2.55), (.35, 2.72), (.43, 2.83), (.56, 2.90), (.85, 2.955), (1.5, 2.99)]), .002), D=2.5)
    niz = (5.35, 17.17 if dlouhe else 9.65)              # nízkopodlažní část (rohy pásu oken)

    def pruhy(S):
        a, b = niz
        S.band(0, .77, "bila"); S.band(.77, 1.24, "cervena"); S.band(1.24, 1.42, "bila"); S.band(1.42, 2.575, "cerna"); S.band(2.575, 4, "svetleseda")
        S.side(poly((a - .12, 1.42), (a - .12, 1.24), (a + .15, .93), (b - .15, .93), (b + .12, 1.24), (b + .12, 1.42)), "bila")
        S.side(poly((a, 1.43), (a + .30, 1.12), (b - .30, 1.12), (b, 1.43)), "cerna")
        S.side(poly((a - .47, .78), (a - .30, .50), (b + .30, .50), (b + .47, .78), (b + .12, .94), (b - .12, .932), (a + .12, .932), (a - .12, .94)), "cervena")
        lem(S, 2.575, 2.595, .006, "seda")

    def velka(S, l, on):
        for a, b in l:
            okno(S, a, b, 1.455, 2.52, on, vent=2.21, r=.05, t=.022)

    def nizka(S, a, b, on, sk=0, vent=True):
        """Okno nízkopodlažní části; sk = -1/+1 zkosený levý/pravý dolní roh."""
        c = .24
        p = [(a, 2.52), (b, 2.52)]
        p += [(b, 1.45), (b - c, 1.155)] if sk == 1 else [(b, 1.155)]
        p += [(a + c, 1.155), (a, 1.45)] if sk == -1 else [(a, 1.155)]
        S.side(rnd(poly(*p), .05), "sklo", -.004, on)
        if vent:
            S.side(rect(a, b, 2.19, 2.235), "cerna", .003, on); S.side(rect((a + b) / 2 - .02, (a + b) / 2 + .02, 2.21, 2.53), "cerna", .003, on)

    def dv(S, a):
        S.side(rect(a, a + 1.34, .35, 2.545), "seda", 0, "R")
        dvere_skladaci(S, a, a + 1.34, .365, 2.54, "R", 4, zm=1.62, sg0=.74, sg1=2.50)
        poutace(S, [a - .10, a + 1.44], 1.35)

    def kab(S, pred):
        X = (lambda t: L - t) if pred else (lambda t: t)
        w = "f" if pred else "r"
        k = rnd(poly((X(.75), 1.46), (X(.14), 1.46), (X(.36), 2.44), (X(.72), 2.48)), .06)
        S.side(k.buffer(.012), "podvozek", .002); S.side(k, "sklo", -.005)
        s = rnd(poly((-1.0, 1.425), (1.0, 1.425), (.985, 2.5), (.93, 2.74), (.78, 2.835), (-.78, 2.835), (-.93, 2.74), (-.985, 2.5)), .08)
        S.end(s, "cerna", .004, w, mirror=False)
        S.end(rnd(poly((-.945, 1.48), (.945, 1.48), (.93, 2.48), (.88, 2.69), (.74, 2.78), (-.74, 2.78), (-.88, 2.69), (-.93, 2.48)), .07), "sklo", -.004, w, mirror=False)
        S.end(rnd(poly((-.82, 1.30), (.82, 1.30), (.80, 1.13), (.68, 1.03), (-.68, 1.03), (-.80, 1.13)), .05), "bila", .003, w, mirror=False)
        S.end(rect(-.82, .82, 1.25, 1.41), "bila", .003, w, mirror=False)
        if pred:
            svetlo(S, .68, 1.155, .058, w); svetlo(S, .52, 1.14, .05, w)
            S.end(ell(.70, 1.32, .032, n=10), "podvozek", .006, w); S.end(ell(.56, 1.33, .026, n=10), "oranzova", .008, w)
            S.end(rect(-.72, .72, 2.44, 2.70, .03), "displej", 0, w, mirror=False)
            S.end(line([(-.03, 1.38), (.55, 2.02)], .03), "podvozek", .014, w, mirror=False)
        else:
            for y, z, m in ((.70, 1.30, "svetla_zadni"), (.70, 1.15, "svetla_zadni"), (.55, 1.15, "oranzova"), (.55, 1.30, "bila")):
                svetlo(S, y, z, .048, w, m)
            S.end(rect(-.28, .28, 2.46, 2.70, .03), "displej", 0, w, mirror=False)
        t = text(cis, .13, 0, 1.115)
        S.end(t if pred else affinity.scale(t, -1, 1, origin=(0, 0)), "cervena", .007, w, mirror=False)
        if dlouhe:
            S.end(rnd(rect(-.62, .62, .42, .66), .06), "podvozek", -.002, w, mirror=False); S.end(rnd(rect(-.608, .608, .432, .648), .055), "bila", .002, w, mirror=False)
            S.end(rect(.36, .56, .545, .585, .015), "podvozek", -.01, w)
        else:
            S.end(rnd(rect(-.76, .76, .40, .62), .05), "podvozek", -.02, w, mirror=False)
        S.end(ell(.80, .68, .03, n=10), "podvozek", .003, w)
        S.side(rect(X(.72), X(.58), 1.24, 1.29), "oranzova", .01)
        for zz in (.26,):
            spara(S, X(.81), zz, 1.42)
        S.side(poly((X(-1), .77), (X(.81), .77), (X(.81), .782), (X(-1), .782)), "podvozek", -.003)

    def kapota(S, a, b, sl, sp):
        """Kapota podvozku; sl/sp = šikmý levý/pravý konec."""
        S.side(rect(a, b, .785, .81), "podvozek", .006)
        for x, d in ((a, sl), (b, sp)):
            if d:
                S.side(line([(x, .79), (x + d, .27)], .012), "podvozek", -.003)
            else:
                spara(S, x, .26, .79)
        for x in (a + .1, b - .12):
            S.side(ell(x, .48, .02, n=8), "podvozek", .003)

    def stresni(M, a, b, boxy):
        M.box(a, b, -.95, .95, 2.99, 3.075, "seda", .02)
        for u, v, h in boxy:
            strecha_box(M, u, v, .72, 3.06, 3.06 + h, "tmavoseda" if h > .14 else "seda", .02, .02)
            if h > .14:
                mrizka(M, u + .1, v - .1, .55, 3.06 + h, n=6)

    def predek_dily(M):
        if dlouhe:
            strecha_box(M, 20.72, 21.70, .75, 2.95, 3.28, "bila", .02, .03, sk2=.02); strecha_box(M, 20.74, 21.68, .74, 3.27, 3.48, "seda", .01, .03, sk2=.10)
            mrizka(M, 20.85, 21.45, .55, 3.48)
        else:
            strecha_box(M, 13.72, 14.45, .62, 2.93, 3.19, "bila", .06, .05); mrizka(M, 13.85, 14.3, .4, 3.19)
        strecha_box(M, 12.60 + F, 13.05 + F, .4, 3.0, 3.09, "svetleseda", .02, .012)
        for q in (1, -1):
            rameno(M, L - .50, 2.90, q, .88, 1.37, .34, (.15, .38))
        M.box(L - 1.15, L - .55, -.85, .85, .10, .27, "podvozek", .02)
        if not dlouhe:
            sprahlo(M, L - .20, 1, .52, .62)

    def zad_dily(M):
        strecha_box(M, 1.22, 1.67, .4, 3.0, 3.09, "svetleseda", .02, .012)
        if not dlouhe:
            sprahlo(M, .20, -1, .52, .62)

    if not dlouhe:
        M = Mesh()
        S = Shell(0, L, W, bok, ze, front=nos, rear=nos)
        pruhy(S); kab(S, True); kab(S, False)
        velka(S, [(2.53, 3.83), (3.97, 5.27), (9.72, 11.03), (11.17, 12.48)], "LR"); velka(S, [(1.03, 2.38), (12.63, 13.99)], "L")
        nizka(S, 5.42, 6.62, "LR", -1); nizka(S, 8.38, 9.58, "LR", 1); nizka(S, 6.78, 8.22, "L")
        S.side(rect(8.42, 9.55, 2.27, 2.50), "displej", .004, "R")
        for a in (.98, 6.83, 12.68):
            dv(S, a)
        S.side(rect(6.85, 8.15, .24, .35), "seda", .012, "R")
        kapota(S, 2.50, 4.88, 0, .32); kapota(S, 10.09, 12.48, -.30, 0)
        cislo_vozu(S, cis, .11, 11.85, 1.275, "cervena")
        wells = [box(x - 1.3, -3, x + 1.3, 3) for x in (3.79, 11.21)]
        for x in (3.79, 11.21):
            tram_bogie(M, x, 1.88, .35, cover=True)
        S.build(M, "bila"); S.roof(M, "svetleseda"); S.floor(M, wells)
        stresni(M, 5.55, 9.40, [(5.95, 6.88, .15), (7.25, 7.72, .10), (8.10, 9.05, .15)])
        predek_dily(M); zad_dily(M)
        pantograph(M, 11.40, 1, 3.05, 5.5)
        cl = [Clanek(M, 0, L, podvozky=[3.79, 11.21])]
    else:
        k0, k1 = 10.82, 11.75; kc = 11.285
        A = Mesh(); S = Shell(k1, L, W, bok, ze, front=nos)
        pruhy(S); kab(S, True)
        okno(S, 11.95, 12.78, 1.48, 2.52, "LR", vent=2.21, split=False)
        nizka(S, 12.95, 14.12, "LR", -1); nizka(S, 15.92, 17.10, "LR", 1); nizka(S, 14.30, 15.74, "L")
        velka(S, [(17.25, 18.54), (18.70, 20.00)], "LR"); velka(S, [(20.17, 21.53)], "L")
        S.side(rect(15.96, 17.06, 2.27, 2.50), "displej", .004, "R")
        dv(S, 14.35); dv(S, 20.21)
        S.side(rect(14.37, 15.67, .24, .35), "seda", .012, "R")
        kapota(S, k1 - .1, 12.38, 0, .32); kapota(S, 17.63, 20.02, -.30, 0)
        cislo_vozu(S, cis, .11, 19.3, 1.275, "cervena")
        x = 18.74
        tram_bogie(A, x, 1.88, .35, cover=True)
        S.build(A, "bila"); S.roof(A, "svetleseda"); S.floor(A, [box(x - 1.3, -3, x + 1.3, 3), box(0, -3, 12.62, 3)]); S.cap(A, k1, -1)
        stresni(A, 13.10, 16.95, [(13.43, 14.42, .15), (14.78, 15.26, .15), (15.62, 16.60, .15)])
        predek_dily(A); pantograph(A, 18.90, -1, 3.05, 5.5)
        bellows(A, k1, kc, W - .05, .27, 3.04, .2, 6, .05, "mech", drum=False)
        B = Mesh(); S = Shell(0, k0, W, bok, ze, rear=nos)
        pruhy(S); kab(S, False)
        velka(S, [(2.53, 3.83), (3.98, 5.28)], "LR"); velka(S, [(1.03, 2.38)], "L")
        nizka(S, 5.43, 6.63, "LR", -1); nizka(S, 6.80, 8.24, "L"); nizka(S, 8.43, 9.62, "LR", 1)
        okno(S, 9.78, 10.60, 1.48, 2.52, "LR", vent=2.21, split=False)
        S.side(rect(5.47, 6.59, 2.27, 2.50), "displej", .004, "R")
        dv(S, .98); dv(S, 6.84)
        kapota(S, 2.52, 4.88, 0, .32); kapota(S, 10.17, k0 + .1, -.30, 0)
        cislo_vozu(S, cis, .11, 3.2, 1.275, "cervena")
        for x in (3.79, kc):
            tram_bogie(B, x, 1.88, .35, cover=True)
        S.build(B, "bila"); S.roof(B, "svetleseda"); S.floor(B, [box(2.49, -3, 5.09, 3), box(9.95, -3, 12, 3)]); S.cap(B, k0, 1)
        stresni(B, 5.57, 9.45, [(5.92, 6.90, .15), (7.27, 7.75, .15), (8.12, 9.10, .15)])
        zad_dily(B)
        bellows(B, k0, kc, W - .05, .27, 3.04, .2, 6, .05, "mech", drum=True)
        cl = [Clanek(A, k1, L, podvozky=[18.74]), Clanek(B, 0, k0, podvozky=[3.79, kc])]
    return Vuz("variolf2" if dlouhe else "variolf", "tram", "Vario LF2R.E" if dlouhe else "Vario LFR.E", cl,
               displej_celo=(L - .30, 0, 2.57, 1.44, .26), displej_bok=((16.51 if dlouhe else 8.985), 1.22, 2.385, 1.12, .23),
               **({} if dlouhe else dict(delka_se_sprahly_cm=1620)), pocet_2025=32)


# ---------------- Tatra KT8D5N ----------------
def kt8n():
    W, L = 1.24, 30.30
    zi = [11.40, 18.90]

    def dv(S, a, b, prah=.29):
        S.side(rect(a, b, .30, 2.86), "seda", .001)
        S.side(rect(a, b, .37, 2.665), "cerna", .004)
        dvere(S, a + .06, b - .06, .41, 2.63, "LR", 2, ram="seda", okraj=.105, sg0=1.30, sg1=2.455, r=.09, spara=.05)
        m = (a + b) / 2
        poutace(S, [m - .10, m + .10], 1.595, "LR")

    def pruhy(S):
        S.band(0, .71, "bila"); S.band(.71, 1.47, "cervena"); S.band(1.47, 1.655, "bila"); S.band(1.655, 2.86, "tmavoseda"); S.band(2.945, 4, "seda")

    def krajni(zdvih):
        M = Mesh()
        x0 = 19.40
        X = lambda t: L - t
        S = Shell(x0, L, W, hran_bok(.30), 2.88, front=hran_celo(sikme=.36))
        pruhy(S)
        hran_kresba(S, X, "1729")
        # hranatý černý nárazník
        S.side(poly((X(1.00), 0), (X(-1), 0), (X(-1), .84), (X(.12), .84), (X(.25), .80), (X(1.00), .80)), "podvozek", .03)
        S.side(rect(X(.92), X(.30), .45, .68, .02), "cerna", .036)
        S.end(rect(-1.12, 1.12, .2, .84), "podvozek", .05, mirror=False)
        S.end(rect(-.85, .85, .50, .56), "cerna", .056, mirror=False)
        S.end(ell(.52, .70, .05), "svetla_predni", .058); S.end(rect(-.40, .40, .64, .76, .02), "cerna", .056, mirror=False)
        dv(S, X(2.43), X(1.28)); dv(S, X(8.44), X(6.96))
        for a, b in ((4.79, 3.11), (6.63, 4.95), (10.45, 8.76)):
            okna_ram(S, [(X(a), X(b))], 1.71, 2.785, "LR", 2.47)
        S.side(rect(X(6.50), X(5.08), 2.50, 2.76, .02), "displej", -.001)
        S.side(rect(X(4.90), X(4.84), 2.07, 2.24, .01), "oranzova", .012)
        for a in (2.72, 6.25, 9.84):
            S.side(ell(X(a), .555, .045, n=10), "oranzova", .012)
        for a in (3.69, 9.48):
            S.side(rect(X(a) - .13, X(a) + .13, 1.01, 1.17, .01), "podvozek", -.003)
        cislo_vozu(S, "1729", .115, X(2.78), 2.44, "bila")
        for a, b in ((-1, 1.04), (5.0, 6.70), (8.68, 10.10)):
            S.side(rect(X(b), X(a), 0, .40), HOLE)
        wells = [jama(M, S, X(3.90), 1.32, W, .40, .60, skos=.05)]
        S.side(rect(x0 - 1, X(10.05), 0, .70), HOLE)
        M.box(x0 + .02, X(10.05), -W + .06, W - .06, .69, .74, "podvozek")
        wells.append(box(x0 - 1, -3, X(10.05), 3))
        tram_bogie(M, X(3.90), 1.9, .35)
        S.build(M, "bila"); S.roof(M, "seda"); S.floor(M, wells, .405)
        for a, b in ((1.06, 2.60), (6.70, 8.68)):
            M.box(X(b), X(a), -W + .16, W - .16, .30, .41, "podvozek", .01)
        S.cap(M, x0, -1)
        zr = 3.10
        for i in range(3):
            strecha_box(M, 20.38 + i * .87, 21.22 + i * .87, .70, zr - .04, zr + .30, "tmavoseda", .01, .02)
        strecha_box(M, 24.85, 25.35, .36, zr - .06, zr + .05, "seda", .02, .012)
        for r, u, v in ((.16, -.03, .06), (.12, .06, .12), (.09, .12, .19), (.035, .19, .27)):
            M.tube([(25.75, .35, zr + u), (25.75, .35, zr + v)], r, "podvozek", 10)
        if zdvih:
            pantograph(M, 26.45, 1, zr - .02, 5.5)
        else:
            pantograph(M, 26.45, 1, zr - .02, zr + .50, L1=1.30)
        strecha_box(M, X(1.62), X(.52), .62, 3.03, 3.32, "bila", .03, .06, sk2=.12)
        mrizka(M, X(1.45), X(.80), .42, 3.32, n=7)
        M.box(X(1.0), X(.40), -.9, .9, .10, .30, "podvozek", .02)
        for s in (1, -1):
            zrcatko(M, X(.24), s * 1.0, 2.0, s, .16, .30, .16, .16)
        bellows(M, x0, zi[1], W - .05, .71, 3.06, .2, 7, .05, "mech", drum=False)
        return M

    def stred():
        M = Mesh()
        a, b = 11.90, 18.40
        S = Shell(a, b, W, hran_bok(.22), 2.88)
        pruhy(S)
        S.side(poly((12.40, 1.657), (14.10, 1.365), (16.20, 1.365), (17.90, 1.657)), "tmavoseda")
        S.side(poly((12.40, 1.47), (14.10, 1.18), (16.20, 1.18), (17.90, 1.47), (17.90, 1.656), (16.20, 1.364), (14.10, 1.364), (12.40, 1.656)), "bila")
        for p in (poly((12.40, 2.785), (14.09, 2.785), (14.09, 1.44), (12.40, 1.72)), poly((17.90, 2.785), (16.21, 2.785), (16.21, 1.44), (17.90, 1.72))):
            S.side(rnd(p, .09).buffer(.025), "cerna", .004); S.side(rnd(p, .09), "sklo", -.004)
        for u, v in ((12.40, 14.09), (16.21, 17.90)):
            S.side(rect(u, v, 2.455, 2.49), "cerna", .003); S.side(rect((u + v) / 2 - .015, (u + v) / 2 + .015, 2.47, 2.785), "cerna", .003)
        dv(S, 14.42, 15.88)
        for u in (12.71, 17.59):
            S.side(ell(u, .46, .045, n=10), "oranzova", .012)
        for u in (13.42, 16.88):
            S.side(rect(u - .13, u + .13, 1.01, 1.17, .01), "podvozek", -.003)
        for q in (1, -1):
            f = (lambda t: a + t) if q == 1 else (lambda t: b - t)
            S.side(poly((f(-1), 0), (f(.65), 0), (f(.65), .22), (f(.40), .70), (f(-1), .70)), HOLE)
        for u, v in ((a + .02, a + .55), (b - .55, b - .02)):
            M.box(u, v, -W + .06, W - .06, .69, .74, "podvozek")
        S.build(M, "bila"); S.roof(M, "seda")
        S.floor(M, [box(a - 1, -3, a + .62, 3), box(b - .62, -3, b + 1, 3)])
        for u in (a + .60, b - .63):
            M.box(u, u + .03, -W + .06, W - .06, .23, .72, "podvozek")
        S.cap(M, a, -1); S.cap(M, b, 1)
        for u in (14.0, 15.40):
            strecha_box(M, u, u + .90, .62, 3.06, 3.32, "tmavoseda", .02, .02); mrizka(M, u + .1, u + .8, .45, 3.32)
        for u in (12.62, 17.18):
            strecha_box(M, u, u + .5, .36, 3.04, 3.15, "seda", .02, .012)
        for i in (0, 1):
            tram_bogie(M, zi[i], 1.9, .35)
            bellows(M, (a, b)[i], zi[i], W - .05, .71, 3.06, .2, 7, .05, "mech", drum=True)
        return M

    k = krajni(True)
    z = otoc(krajni(False), L / 2)
    return Vuz("kt8n", "tram", "Tatra KT8D5N", [Clanek(k, 19.40, L, podvozky=[26.40]), Clanek(stred(), 11.90, 18.40, podvozky=zi), Clanek(z, 0, 10.90, podvozky=[3.90])],
               displej_celo=(L - .31, 0, 2.675, 1.6, .25), displej_bok=(24.51, -1.21, 2.63, 1.42, .26), obousmerna=True, pocet_2025=7)


# ---------------- Tatra K3R-N ----------------
def k3rn():
    W, L, ze = 1.24, 28.25, 2.54
    kc = [10.21, 18.02]                                  # osy kloubů a podvozků pod nimi
    cis = "1751"
    bok = simp(sm([(.03, .21), (0, .5), (0, 1.3), (.01, 2.0), (.03, 2.54), (.055, 2.63), (.13, 2.76), (.28, 2.88), (.50, 2.945), (.80, 2.975), (1.0, 2.98)]), .002)
    nos = dict(plan=simp(sm([(0, 0), (.02, .45), (.065, .75), (.13, .92), (.24, 1.03), (.55, 1.125), (.95, 1.20), (1.35, 1.24)], 4), .001),
               prof=simp([(.38, .21), (.32, .28), (.24, .42), (.19, .55), (.165, .67), (.05, .69), (.05, .99), (.06, 1.0), (.065, 1.2), (.07, 1.42), (.195, 2.0), (.335, 2.54), (.41, 2.80), (.45, 2.88), (.54, 2.93), (.68, 2.955), (.90, 2.975), (1.0, 2.98)], .001), D=1.5)

    def pruhy(S, stred=False):
        a, b = (1.42, 1.23) if stred else (1.47, 1.28)
        S.band(0, .69, "bila"); S.band(.69, b, "cervena"); S.band(b, a, "bila"); S.band(a, ze, "tmavoseda"); S.band(ze, 4, "svetleseda")
        lem(S, ze - .012, ze + .012, .008, "seda")

    def okna(S, xs, on="LR", nizko=False):
        for a, b in xs:
            if nizko:
                okno(S, a, b, 1.23, 2.495, on, vent=None, r=.10, ram=.022, t=.016)
            else:
                okno(S, a, b, 1.685, 2.495, on, vent=2.27, split=False, r=.10, ram=.022, t=.018)

    def dv(S, a, b):
        S.side(rect(a, b, .10, 2.475), "seda", 0, "R")
        dvere_skladaci(S, a + .01, b - .01, .245, 2.465, "R", 4, zm=1.50, sg0=.61, sg1=2.42)
        m, w = (a + b) / 2, (b - a) / 4
        for d in (1, -1):
            S.side(line([(m + d * w * .72, 1.46), (m + d * w * .36, .62)], .022), "oranzova", .012, "R")
        S.side(rect(a, b, .10, .235), "podvozek", .003, "R")

    def kab(S, pred):
        X = (lambda t: L - t) if pred else (lambda t: t)
        w = "f" if pred else "r"
        P = lambda *q: poly(*[(X(t), z) for t, z in q])
        # pruhy klesající k čelu, čelní sklo v červeném rámu
        S.side(P((1.03, 1.46), (1.03, 1.28), (.42, 1.0), (-1, 1.0), (-1, 1.20), (.42, 1.20)), "bila")
        S.side(P((1.03, 1.285), (1.03, .69), (-1, .69), (-1, 1.0), (.42, 1.0)), "cervena")
        S.side(P((1.03, ze), (1.03, 1.47), (.42, 1.20), (-1, 1.20), (-1, ze)), "tmavoseda")
        S.side(P((1.03, ze), (-1, ze), (-1, 4), (1.03, 4)), "svetleseda")
        S.side(P((.40, 1.42), (-1, 1.42), (-1, 2.80), (.56, 2.80)), "sklo", -.004)
        k = P((.70, 1.44), (.45, 1.44), (.56, 2.44), (.66, 2.48), (.70, 2.44))
        S.side(k.buffer(.016), "cerna", .003); S.side(rnd(k, .03), "sklo", -.004)
        S.side(P((-1, 2.80), (.62, 2.80), (.68, 2.90), (1.03, 2.945), (1.03, 4), (-1, 4)), "cervena", .002)
        S.side(line([(X(.38), .99), (X(.385), 1.20), (X(.45), 1.85), (X(.545), 2.55), (X(.62), 2.84)], .075), "cervena", .016)
        S.side(P((.42, .69), (-1, .69), (-1, .985), (.42, .985)), "cervena", .035)
        # čelo
        S.end(rect(-.76, .76, 2.50, 2.74, .03) if pred else rect(-.28, .28, 2.50, 2.74, .03), "displej", 0, w, mirror=False)
        if pred:
            S.end(line([(.02, 1.30), (-.52, 2.05)], .026), "podvozek", .014, w, mirror=False); S.end(line([(.06, 1.30), (-.42, 1.98)], .018), "podvozek", .014, w, mirror=False)
            sv = rnd(poly((.42, 1.035), (.90, 1.025), (.92, 1.185), (.52, 1.185), (.44, 1.13)), .03)
            S.end(sv.buffer(.012), "podvozek", .003, w); S.end(sv, "seda", .008, w)
            svetlo(S, .60, 1.105, .055, w); svetlo(S, .745, 1.105, .055, w)
            S.end(rect(.83, .90, 1.05, 1.165, .015), "oranzova", .014, w)
        else:
            S.end(rect(.50, .92, 1.02, 1.19, .03), "podvozek", .003, w)
            S.end(rect(.52, .905, 1.115, 1.18, .015), "oranzova", .012, w); S.end(rect(.52, .905, 1.03, 1.105, .015), "svetla_zadni", .012, w)
        t = text(cis, .125, -.02, 1.04)
        S.end(t if pred else affinity.scale(t, -1, 1, origin=(0, 0)), "cervena", .004, w, mirror=False)
        S.end(rect(-.42, -.16, .42, .54, .015), "podvozek", -.02, w, mirror=False)
        S.end(rect(.70, .712, .20, .67), "podvozek", -.004, w)

    def vetrani(S, x):
        for i in range(4):
            S.side(rect(x - .16, x + .16, .92 + i * .066, .965 + i * .066), "podvozek", -.006)

    def sukne(S, M, a, b, dvere_x):
        """Mezi dveřmi je sukně o 7 cm výš."""
        q = a
        for u, v in [*dvere_x, (b, None)]:
            S.side(rect(q, u, 0, .28), HOLE)
            if v:
                M.box(u, v, -W + .16, W - .16, .215, .29, "podvozek", .01)
            q = v

    def krajni(pred):
        M = Mesh()
        a, b = (18.41, L) if pred else (0, 9.86)
        S = Shell(a, b, W, bok, ze, front=nos if pred else None, rear=None if pred else nos)
        pruhy(S); kab(S, pred)
        if pred:
            okna(S, [(18.80, 19.98), (21.76, 22.94), (23.10, 24.28), (24.46, 25.66)]); okna(S, [(20.18, 21.52), (25.90, 27.10)], "L")
            dv(S, 20.11, 21.61); dv(S, 25.87, 27.22)
            S.side(rect(24.34, 24.40, 1.70, 1.87, .01), "oranzova", .012)
            sukne(S, M, 17, 29, [(19.93, 21.80), (25.68, 27.44)])
            vetrani(S, 18.98); S.side(ell(21.90, .59, .04, n=10), "oranzova", .012)
            cislo_vozu(S, cis, .125, 25.30, 1.315, "cervena")
            for x in (21.80, 22.98):
                spara(S, x, .28, .69)
            wells = [box(23.1, -3, 25.7, 3), box(17, -3, 19.36, 3)]
            tram_bogie(M, 24.39, 1.9, .35, cover=True)
        else:
            okna(S, [(2.62, 3.83), (3.99, 5.18), (5.33, 6.51), (8.29, 9.49)]); okna(S, [(1.10, 2.44), (6.70, 8.12)], "L")
            dv(S, 1.03, 2.38); dv(S, 6.67, 8.18)
            S.side(rect(3.88, 3.94, 1.70, 1.87, .01), "oranzova", .012)
            sukne(S, M, -1, 11, [(.82, 2.60), (6.48, 8.35)])
            vetrani(S, 9.28)
            cislo_vozu(S, cis, .125, 3.05, 1.315, "cervena")
            for x in (2.60, 5.28):
                spara(S, x, .28, .69)
            wells = [box(2.55, -3, 5.15, 3), box(8.86, -3, 11, 3)]
            tram_bogie(M, 3.885, 1.9, .35, cover=True)
        S.build(M, "bila")
        S.roof(M, "svetleseda", [(box(L - 1.05, -2, L + 1, 2) if pred else box(-1, -2, 1.05, 2), "cervena")])
        S.floor(M, wells, .285)
        k = kc[1] + .13 if pred else kc[0] - .13
        S.cap(M, a if pred else b, -1 if pred else 1)
        bellows(M, a if pred else b, k, W - .05, .55, 2.92, .2, 4, .05, "mech", drum=False)
        if pred:
            strecha_box(M, 18.47, 19.03, .98, 2.86, 3.07, "seda", .01, .02)
            for r, u, v in ((.16, -.02, .05), (.12, .05, .11), (.09, .11, .18), (.035, .18, .26)):
                M.tube([(23.33, .3, 2.98 + u), (23.33, .3, 2.98 + v)], r, "podvozek", 10)
            pantograph(M, 24.68, 1, 2.96, 5.5)
            M.box(26.62, 27.45, -.50, .50, 2.95, 3.06, "podvozek", .02)
            strecha_box(M, 26.55, 27.68, .66, 3.05, 3.38, "bila", .05, .09, sk2=.22)
            mrizka(M, 26.75, 27.35, .45, 3.38, n=6)
            for i in range(9):
                y = -.44 + i * .11
                M.slab(poly((27.40, 3.27), (27.62, 3.12), (27.635, 3.13), (27.415, 3.285)), y - .025, y + .025, "podvozek")
            for q in (1, -1):
                rameno(M, L - .58, 2.90, q, .88, 1.36, .40, (.12, .40))
        M.box(*((L - 1.3, L - .50) if pred else (.50, 1.3)), -.85, .85, .10, .30, "podvozek", .02)
        return M

    def stred():
        M = Mesh()
        a, b = 10.83, 17.45
        S = Shell(a, b, W, bok, ze)
        pruhy(S, True)
        S.side(poly((12.15, 1.43), (12.26, 1.43), (12.76, 1.02), (15.50, 1.02), (16.02, 1.43)), "tmavoseda")
        S.side(poly((12.15, 1.23), (12.66, .83), (15.60, .83), (16.12, 1.23), (16.12, 1.42), (16.02, 1.42), (15.52, 1.02), (12.74, 1.02), (12.24, 1.42), (12.15, 1.42)), "bila")
        okna(S, [(11.18, 12.36), (15.91, 17.08)]); okna(S, [(12.49, 13.18), (15.10, 15.79)], nizko=True); okna(S, [(13.42, 14.86)], "L", True)
        dv(S, 13.39, 14.90)
        for x in (11.38, 16.88):
            vetrani(S, x)
        for p in (((11.66, .69), (11.85, .21)), ((16.62, .69), (16.43, .21))):
            S.side(line(p, .012), "podvozek", -.003)
        S.build(M, "bila"); S.roof(M, "svetleseda")
        S.floor(M, [box(9, -3, 11.55, 3), box(16.70, -3, 19, 3)])
        S.cap(M, a, -1); S.cap(M, b, 1)
        for q, x in ((0, a), (1, b)):
            tram_bogie(M, kc[q], 1.9, .35, cover=True)
            d = 1 if q == 0 else -1
            bellows(M, x, kc[q] + d * .13, W - .05, .55, 2.92, .2, 4, .05, "mech", drum=True)
            bellows(M, kc[q] - .13, kc[q] + .13, W - .01, .52, 2.98, .22, 1, .004, "bila", drum=False)
        return M

    return Vuz("k3rn", "tram", "Tatra K3R-N", [Clanek(krajni(True), 18.41, L, podvozky=[24.39]), Clanek(stred(), 10.83, 17.45, podvozky=kc), Clanek(krajni(False), 0, 9.86, podvozky=[3.885])],
               displej_celo=(L - .39, 0, 2.62, 1.52, .24), pocet_2025=4)


VOZY = {"variolf2": lambda: vario(True), "variolf": lambda: vario(False), "kt8": kt8, "kt8n": kt8n, "k3rn": k3rn, "t6a5": t6a5, "t3": t3}
