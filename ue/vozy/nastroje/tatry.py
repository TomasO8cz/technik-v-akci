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


VOZY = {"kt8": kt8, "t6a5": t6a5, "t3": t3}
