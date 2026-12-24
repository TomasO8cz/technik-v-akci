"""Tramvaje DPMB. Míry: DPMB (délka, šířka), ostatní odečteno z bočních nákresů."""
from spolecne import *


# ---------------- Škoda 45T ----------------
def t45():
    L, W = 31.0, 1.25
    bok = simp(sm([(.05, .22), (.012, .42), (0, .7), (0, 2.6), (.015, 2.9), (.05, 3.05), (.13, 3.2), (.26, 3.31), (.44, 3.37), (.62, 3.38)]))
    nos = dict(plan=sm([(0, 0), (.008, .2), (.05, .52), (.15, .8), (.33, 1.0), (.62, 1.12), (1.05, 1.2), (1.7, 1.25)], 4),
               prof=simp(sm([(.07, .22), (.0, .34), (.03, .62), (.075, .95), (.14, 1.2), (.215, 1.38), (.44, 2.1), (.70, 2.93), (.78, 3.09), (.90, 3.23), (1.06, 3.33), (1.28, 3.38)]), .002),
               D=2.7)
    ze = 2.9

    def okna(S, X, xs, on="LR"):
        for a, b in xs:
            okno(S, X(a), X(b), 1.18, 2.42, on, vent=1.97)

    def podv(S, M, x, base=1.85):
        S.side(rnd(poly((x - 1.12, .1), (x + 1.12, .1), (x + 1.12, .5), (x + .98, .66), (x - .98, .66), (x - 1.12, .5)), .06), HOLE)
        for s in (1, -1):
            M.slab(rnd(poly((x - 1.08, .22), (x - 1.0, .12), (x + 1.0, .12), (x + 1.08, .22), (x + .93, .55), (x - .93, .55)), .05), *sorted((s * 1.10, s * 1.225)), "cervena", .02)
            M.slab(poly((x - .86, .2), (x + .86, .2), (x + .74, .47), (x - .74, .47)), *sorted((s * 1.215, s * 1.235)), "cervena", .008)
            y0, y1 = sorted((s * .95, s * 1.08))
            M.box(x - 1.12, x + 1.12, y0, y1, .1, .7, "podvozek")
        M.box(x - 1.15, x + 1.15, -.95, .95, .5, .72, "podvozek")
        tram_bogie(M, x, base, .30, cover=True)

    def kabina(zdvih):
        M = Mesh()
        X = lambda t: L - t
        S = Shell(21.1, 31.0, W, bok, ze, front=nos)
        S.band(0, .745, "cervena")
        S.side(poly((X(-1), 0), (X(-1), .335), (X(0), .335), (X(1.94), .27), (X(1.94), 0)), "cerna")
        S.side(poly((X(-1), .935), (X(.4), .935), (X(.5), 1.04), (X(-1), 1.04)), "cervena")
        # červená střecha a obloučky u kloubu
        S.side(poly((X(-1), 2.93), (X(.7), 2.93), (X(1.02), 2.84), (X(1.12), 2.955), (X(8.38), 2.955), (X(8.5), 3.0), (X(8.57), 3.12), (X(8.63), 3.28), (X(8.72), 3.36), (X(8.8), 3.6), (X(-1), 3.6)), "cervena")
        S.side(poly((X(9.55), 0), (X(9.55), 2.955), *[(X(9.9 - .35 * math.cos(a)), 2.955 + .43 * math.sin(a)) for a in np.linspace(.1, 1.57, 7)], (X(9.95), 3.6), (X(9.95), 0)), "cervena")
        S.side(rnd(poly((X(8.2), .745), (X(9.55), .745), (X(9.55), 1.2), (X(8.2), 1.2)), .001), "bila")
        S.side(poly((X(9.56), .745), *[(X(9.55 - .35 + .35 * math.cos(a)), 1.09 + .345 * math.sin(a)) for a in np.linspace(-1.57, 0, 7)], (X(9.56), 1.09)), "cervena")
        # černá maska a pás oken
        S.side(rnd(poly((X(-1), 1.03), (X(1.55), 1.03), (X(1.70), 1.14), (X(1.70), 2.63), (X(1.6), 2.72), (X(.70), 2.945), (X(-1), 2.945)), .06), "cerna")
        S.side(poly((X(-1), 1.36), (X(.535), 1.36), (X(.905), 2.80), (X(.7), 2.87), (X(-1), 2.9)), "sklo")
        S.side(rnd(poly((X(.645), 1.28), (X(1.26), 1.28), (X(1.40), 1.42), (X(1.60), 2.42), (X(1.53), 2.49), (X(.965), 2.60)), .05), "sklo", -.004)
        S.side(rect(X(1.96), X(9.53), 1.09, 2.525), "cerna")
        okna(S, X, [(3.15, 4.58), (4.92, 6.36)])
        okno(S, X(8.42), X(9.46), 1.18, 2.44, r=.08)
        dvere(S, X(2.88), X(1.96), .32, 2.52, "LR", 1, okraj=.2, sg0=.78, sg1=2.34, pricka=1.29, prah="seda")
        dvere(S, X(8.15), X(6.64), .32, 2.52, "LR", 2, okraj=.14, sg0=.78, sg1=2.34, pricka=1.29, prah="seda")
        S.side(rect(X(6.22), X(4.88), 2.6, 2.85, .02), "displej", .003)
        for a in (1.8, 2.92, 3.06, 6.45, 6.62, 8.33):
            spara(S, X(a), .22, 1.09)
        spara(S, X(4.74), .66, 1.09); spara(S, X(1.8), 1.09, 3.36); spara(S, X(2.98), 2.525, 3.36)
        sparah(S, X(9.9), X(2.98), 2.955); sparah(S, X(6.45), X(3.06), .66)
        blinkry(S, [X(1.17), X(3.68), X(5.84), X(8.96)], .88)
        # čelo
        S.end(rect(-.64, .64, 2.50, 2.78, .03), "displej", .004, mirror=False)
        for y in (.70, .885):
            S.end(ell(y, 1.17, .075, .075, 14), "svetla_predni", .012)
        S.end(rect(.985, 1.06, 1.12, 1.22, .02), "oranzova", .012)
        S.end(rect(.58, .64, 1.12, 1.22, .02), "svetla_zadni", .01)
        S.end(line([(.12, 1.33), (.62, 1.88)], .022), "podvozek", .012, mirror=False)
        S.end(line([(.36, 1.62), (.66, 2.26)], .03), "podvozek", .014, mirror=False)
        S.end(text("1760", .15, 0, .765), "cervena", .003, mirror=False)
        S.end(rect(-.30, .30, .36, .56, .04), "podvozek", -.004, mirror=False)
        S.side(text("1760", .13, X(5.28), .80), "cervena", .003, "R")
        S.side(affinity.scale(text("1760", .13, X(5.28), .80), -1, 1), "cervena", .003, "L")
        podv(S, M, X(4.75))
        S.build(M, "bila")
        S.roof(M, "cervena", [(box(X(9.95), -.62, X(2.2), .62), "seda")])
        S.floor(M, [box(X(5.9), -2, X(3.6), 2)])
        S.cap(M, 21.1, -1)
        zr = 3.38
        strecha_box(M, X(9.3), X(7.0), .55, zr - .01, zr + .13)
        strecha_box(M, X(6.6), X(5.5), .5, zr - .01, zr + .10, "podvozek")
        for a in (7.6, 8.6):
            mrizka(M, X(a + .3), X(a - .3), .35, zr + .13)
        pantograph(M, X(4.62), 1, zr, 5.5 if zdvih else 3.98)
        for s in (1, -1):
            zrcatko(M, X(.78), s * 1.13, 2.52, s, .15, .30, .12, .16)
        bellows(M, 21.1, 20.66, 1.17, .30, 3.36, .22, 6, drum=zdvih is False)
        return M

    def stred():
        M = Mesh()
        a, b = 10.78, 20.22
        S = Shell(a, b, W, bok, ze)
        S.band(0, .745, "cervena"); S.band(2.955, 3.6, "cervena")
        for sg in (1, -1):
            X = (lambda t: a + t) if sg == 1 else (lambda t: b - t)
            S.side(rect(X(-.05), X(.33), 0, 3.6), "cervena")
            S.side(poly((X(.33), 0), (X(.76), 0), (X(.88), .66), (X(.95), .745), (X(1.2), .745), (X(1.2), 1.1), (X(.33), 1.1)), "bila")
            S.side(poly((X(.33), 0), *[(X(.03 + .30 * math.cos(t)), .60 + .38 * math.sin(t)) for t in np.linspace(-1.57, 0, 7)], (X(.33), .9), (X(-.01), .9), (X(-.01), 0)), "cervena")
            S.side(poly((X(.33), 2.5), (X(.33), 2.96), (X(.78), 2.96), *[(X(.76 - .43 * math.sin(t)), 2.52 + .43 * math.cos(t)) for t in np.linspace(0, 1.57, 8)]), "cervena")
        S.side(rect(a + .34, b - .34, 1.09, 2.525), "cerna")
        I = lambda t: t
        okna(S, I, [(11.2, 12.54), (12.88, 14.32), (16.68, 18.12), (18.46, 19.8)])
        dvere(S, 14.74, 16.25, .32, 2.52, "LR", 2, okraj=.14, sg0=.78, sg1=2.34, pricka=1.29, prah="seda")
        for x in (14.4, 14.72, 16.27, 16.6):
            spara(S, x, .22, 1.09)
        for x in (12.71, 18.29):
            spara(S, x, .66, 1.09)
        sparah(S, a, b, 2.955); sparah(S, 11.12, 14.4, .66); sparah(S, 16.6, 19.88, .66)
        blinkry(S, [11.66, 13.73, 17.07, 19.38], .88)
        podv(S, M, 12.7); podv(S, M, 18.3)
        S.build(M, "bila")
        S.roof(M, "cervena", [(box(a - 1, -.62, b + 1, .62), "seda")])
        S.floor(M, [box(11.55, -2, 13.85, 2), box(17.15, -2, 19.45, 2)])
        S.cap(M, a, -1); S.cap(M, b, 1)
        zr = 3.38
        for x in (11.4, 15.0, 17.4):
            strecha_box(M, x, x + 2.1, .55, zr - .01, zr + .13)
            mrizka(M, x + .4, x + 1.0, .35, zr + .13); mrizka(M, x + 1.2, x + 1.75, .35, zr + .13)
        bellows(M, a, 10.34, 1.17, .30, 3.36, .22, 6, drum=True)
        bellows(M, b, 20.66, 1.17, .30, 3.36, .22, 6, drum=False)
        return M

    k = kabina(False)
    z = otoc(kabina(True), L / 2)
    return Vuz("45t", "tram", "Škoda 45T", [
        Clanek(k, 21.1, 31.0, podvozky=[26.25]), Clanek(stred(), 10.78, 20.22, podvozky=[12.7, 18.3]), Clanek(z, 0, 9.9, podvozky=[4.75])],
        displej_celo=(30.35, 0, 2.64, 1.28, .28), displej_bok=(25.45, 1.25, 2.725, 1.34, .25), obousmerna=True, pocet_2025=20)



def podvozek(M, x, base=1.9, R=.35, h=1.3):
    """Podvozek schovaný za kapotou; vrací výřez z podlahy."""
    tram_bogie(M, x, base, R, cover=True)
    return box(x - h, -3, x + h, 3)


def oblouk(pts, n=5):
    return [tuple(p) for p in sm(pts, n)]


# ---------------- Škoda 13T ----------------
def t13():
    L, W, ze = 31.05, 1.23, 2.9
    bok = simp(sm([(.03, .33), (0, .5), (0, 1.0), (.01, 2.0), (.045, 2.9), (.075, 3.1), (.13, 3.22), (.24, 3.32), (.40, 3.37), (.58, 3.39)]))
    nos = dict(plan=simp(sm([(0, 0), (.02, .4), (.07, .70), (.16, .90), (.32, 1.03), (.68, 1.13), (1.25, 1.205), (1.8, 1.23)], 4), .001),
               prof=simp(sm([(.12, .33), (.06, .45), (.01, .72), (0, .95), (.06, 1.2), (.125, 1.45), (.19, 1.72), (.36, 2.25), (.62, 2.80), (.68, 2.9), (.80, 3.10), (.92, 3.28), (1.04, 3.39), (1.22, 3.45), (1.6, 3.49)]), .002), D=2.6)

    def ram_okno(S, a, b, z0, z1, on, vent=None):
        okno(S, a, b, z0, z1, on, vent=vent, ram=.03, r=.03, t=.016)

    def dv(S, a, b, n):
        S.side(rect(a - .012, b + .012, .355, 2.715), "podvozek", -.002, "R")
        dvere(S, a, b, .37, 2.70, "R", n, ram="bila", okraj=.10 if n == 2 else .15, sg0=.73, sg1=2.53, r=.02, prah="seda")

    def kraj(pred):
        M = Mesh()
        X = (lambda t: L - t) if pred else (lambda t: t)
        w = "f" if pred else "r"
        a, b = sorted((X(-0.0), X(6.43)))
        S = Shell(a, b, W, bok, ze, **{"front" if pred else "rear": nos})
        P = lambda *p: poly(*[(X(t), z) for t, z in p])
        # červený rám
        S.side(P((1.0, .30), (1.0, .37), (1.08, .60), (1.18, .665), (7, .665), (7, .30)), "cervena")
        S.side(P(*oblouk([(5.80, .665), (5.95, .80), (6.05, 1.05), (6.09, 1.4)]), (6.09, 2.9), *oblouk([(6.10, 3.05), (6.17, 3.22), (6.30, 3.34), (6.44, 3.40)]), (7, 3.6), (7, .5), (5.8, .5)), "cervena")
        S.side(P((1.5, 3.14), (4.9, 3.14), *oblouk([(5.0, 3.15), (5.1, 3.22), (5.18, 3.33), (5.3, 3.42)], 3), (5.3, 3.9), (1.5, 3.9)), "cervena")
        ven = oblouk([(.24, .70), (.26, .95), (.29, 1.2), (.41, 1.5), (.61, 2.0), (.86, 2.6), (1.01, 3.0), (1.13, 3.2), (1.28, 3.36), (1.55, 3.48)])
        dov = oblouk([(1.55, 3.14), (1.36, 3.12), (1.20, 3.04), (1.09, 2.88), (.97, 2.6), (.72, 2.0), (.52, 1.5), (.40, 1.2), (.345, .95), (.335, .70)])
        S.side(P(*ven, *dov), "cervena", .003)
        S.side(P((-1, 0), (.34, 0), (.33, .45), (.26, .70), (.26, .95), (-1, .95)), "cervena")
        S.side(P((-1, .70), (.27, .70), (.27, .712), (-1, .712)), "podvozek", -.004)
        # čelo
        s = rnd(poly((-1.0, 1.74), (1.0, 1.74), (1.0, 2.7), (.965, 3.0), (.82, 3.17), (.4, 3.235), (-.4, 3.235), (-.82, 3.17), (-.965, 3.0), (-1.0, 2.7)), .06)
        S.end(s, "cerna", .004, w, mirror=False)
        S.end(rnd(poly((-.95, 1.80), (.95, 1.80), (.955, 2.7), (.92, 2.98), (.80, 3.11), (.4, 3.17), (-.4, 3.17), (-.80, 3.11), (-.92, 2.98), (-.955, 2.7)), .05), "sklo", -.004, w, mirror=False)
        S.end(rnd(poly((.72, 1.42), (.93, 1.42), (.95, 1.02), (.76, .98)), .05), "seda", .004, w)
        for z, m in ((1.33, "oranzova"), (1.20, "svetla_predni" if pred else "bila"), (1.07, "svetla_predni" if pred else "svetla_zadni")):
            svetlo(S, .845, z, .048, w, m)
        S.end(rect(-1.2, 1.2, 1.70, 1.71), "podvozek", 0, w, mirror=False)
        t = text("1901", .13, 0, .985)
        S.end(t if pred else affinity.scale(t, -1, 1, origin=(0, 0)), "cervena", .003, w, mirror=False)
        S.end(rect(-.68, .68, 2.80, 3.06, .03) if pred else rect(-.3, .3, 2.84, 3.04, .03), "displej", 0, w, mirror=False)
        if pred:
            S.end(line([(.05, 1.78), (.62, 2.35)], .026), "podvozek", .012, mirror=False)
        # kabina a okna
        k = rnd(P((1.88, 2.65), (1.12, 2.98), (.73, 1.95), (1.47, 1.65)), .04)
        S.side(k.buffer(.03), "cerna", .004); S.side(k, "sklo", -.004)
        S.side(rnd(P((1.33, 1.26), (1.52, 1.56), (1.90, 1.40), (1.72, 1.0)), .07), "podvozek", -.003)
        S.side(rnd(P((1.35, 1.26), (1.53, 1.54), (1.88, 1.39), (1.71, 1.025)), .06), "bila", .001)
        dv(S, *sorted((X(2.03), X(2.93))), 1)
        ram_okno(S, *sorted((X(2.08), X(2.98))), 1.59, 2.72, "L")
        for u, v in ((3.20, 4.55), (4.71, 6.02)):
            ram_okno(S, *sorted((X(u), X(v))), 1.59, 2.72, "LR", 2.46)
        S.side(rect(X(4.76), X(5.97), 2.47, 2.70), "displej", -.001)
        S.side(rect(X(1.95), X(7), 2.885, 2.92), "seda", .004)
        for u in (1.95, 3.19, 4.64):
            spara(S, X(u), .33, 1.55)
        spara(S, X(1.95), 1.55, 3.4)
        blinkry(S, [X(u) for u in (3.8, 5.88)], .86); blinkry(S, [X(1.77), X(4.5)], 1.34)
        cislo_vozu(S, "1901", .12, X(3.75), 1.18, "cervena")
        wells = [podvozek(M, X(4.65))]
        S.build(M, "bila")
        S.roof(M, "seda", [(box(*((X(1.75), -2, X(-1), 2) if pred else (X(-1), -2, X(1.75), 2))), "bila")])
        S.floor(M, wells)
        S.cap(M, X(6.43), -1 if pred else 1)
        u, v = sorted((X(1.25), X(2.62)))
        strecha_box(M, u, v, .72, 3.37, 3.60, "bila", .35, .06)
        u, v = sorted((X(3.0) if not pred else X(5.3), X(5.3) if not pred else X(5.35)))
        if not pred:
            strecha_box(M, 3.0, 5.4, .75, 3.38, 3.62, "tmavoseda", .06, .03); mrizka(M, 3.2, 5.2, .5, 3.62, n=9)
        else:
            pantograph(M, X(4.30), 1, 3.39, 5.5)
            strecha_box(M, X(6.2), X(5.2), .7, 3.38, 3.56, "tmavoseda", .04, .03)
        if pred:
            for q in (1, -1):
                rameno(M, 30.0, 3.40, q, .92, 1.27, .60)
        return M

    def ram(S, a, b, u, v, z0, z1, r=.22):
        """Bílé pole u..v, z0..z1 v červeném modulu."""
        S.side(rnd(rect(u, v, z0, z1), r, 5), "bila")

    def dverni(a, b, spodek):
        M = Mesh(); m = (a + b) / 2
        S = Shell(a, b, W, bok, ze)
        ram(S, a, b, a + .28, b - .28, .335, 3.17)
        S.side(rect(a + .55, b - .55, .2, .37), "bila")
        if spodek:
            S.side(rect(m - .87, m + .87, .33, .69), "cervena")
        dv(S, m - 2.50, m - .87, 2); dv(S, m + .87, m + 2.50, 2)
        ram_okno(S, m - .68, m + .68, 1.40, 2.52, "LR", 2.23)
        for u, v in ((m - 2.38, m - .88), (m + .88, m + 2.38)):
            ram_okno(S, u, v, 1.40, 2.52, "L", 2.23)
        S.side(rect(a, b, 2.885, 2.92), "seda", .004)
        for u in (m - .80, m + .80):
            spara(S, u, .33, 1.35, "L")
        blinkry(S, [m + .1], .80)
        S.build(M, "cervena"); S.roof(M, "seda"); S.floor(M); S.cap(M, a, -1); S.cap(M, b, 1)
        strecha_box(M, m - 1.9, m - .2, .75, 3.38, 3.60, "tmavoseda", .05, .03); strecha_box(M, m + .1, m + 1.8, .75, 3.38, 3.60, "tmavoseda", .05, .03)
        mrizka(M, m - 1.7, m - .5, .5, 3.60, n=6); mrizka(M, m + .4, m + 1.5, .5, 3.60, n=6)
        return M

    def stred():
        M = Mesh(); a, b = 13.80, 17.28
        S = Shell(a, b, W, bok, ze)
        S.side(rnd(poly((a + .27, .665), (b - .27, .665), (b - .27, 3.1), (b - .15, 3.5), (a + .15, 3.5), (a + .27, 3.1)), .2, 5), "bila")
        for u, v in ((14.09, 15.43), (15.60, 16.95)):
            ram_okno(S, u, v, 1.59, 2.72, "LR", 2.46)
        S.side(rect(14.12, 15.40, 2.47, 2.70), "displej", -.001)
        S.side(rect(a, b, 2.885, 2.92), "seda", .004)
        spara(S, 15.52, .33, 1.55)
        blinkry(S, [14.3, 16.35], .86); blinkry(S, [15.7], 1.34)
        wells = [podvozek(M, 15.5)]
        S.build(M, "cervena"); S.roof(M, "seda"); S.floor(M, wells); S.cap(M, a, -1); S.cap(M, b, 1)
        strecha_box(M, 14.2, 16.9, .75, 3.38, 3.62, "tmavoseda", .05, .03); mrizka(M, 14.4, 16.7, .5, 3.62, n=10)
        return M

    kl = [(6.43, 7.34), (12.90, 13.80), (17.28, 18.17), (23.74, 24.62)]
    A, B, C, D, E_ = kraj(True), dverni(18.17, 23.74, False), stred(), dverni(7.34, 12.90, True), kraj(False)
    pary = [(E_, D), (D, C), (C, B), (B, A)]
    for (u, v), (z, p) in zip(kl, pary):
        m = (u + v) / 2
        bellows(z, u, m, W - .06, .36, 3.40, .22, 6, .05, "mech", drum=False)
        bellows(p, v, m, W - .06, .36, 3.40, .22, 6, .05, "mech", drum=True)
    return Vuz("13t", "tram", "Škoda 13T", [Clanek(A, 24.62, L, podvozky=[26.40]), Clanek(B, 18.17, 23.74), Clanek(C, 13.80, 17.28, podvozky=[15.50]),
                                            Clanek(D, 7.34, 12.90), Clanek(E_, 0, 6.43, podvozky=[4.65])],
               displej_celo=(L - .72, 0, 2.93, 1.36, .26), displej_bok=(L - 5.365, 1.21, 2.585, 1.21, .23), pocet_2025=49)


# ---------------- EVO2 „Drak" ----------------
def evo2():
    L, W, ze = 23.40, 1.275, 2.93
    bok = simp(sm([(.02, .28), (0, .45), (0, 1.4), (.02, 2.3), (.045, 2.93), (.07, 3.22), (.10, 3.34), (.17, 3.44), (.30, 3.51), (.5, 3.55)]))
    nos = dict(plan=simp(sm([(0, 0), (.012, .35), (.05, .68), (.12, .92), (.24, 1.08), (.44, 1.17), (.8, 1.235), (1.2, 1.265), (1.5, 1.275)], 4), .001),
               prof=simp(sm([(.24, .28), (.11, .40), (.02, .62), (0, .85), (.01, 1.1), (.03, 1.5), (.10, 2.0), (.185, 2.5), (.27, 2.93), (.31, 3.1), (.37, 3.27), (.46, 3.40), (.58, 3.49), (.74, 3.535), (.95, 3.55)]), .002), D=2.2)

    def dv(S, a, b, n):
        S.side(rect(a - .08, b + .08, .28, 2.93), "cerna", 0, "R")
        S.side(rect(a - .08, b + .08, .28, .375), "cervena", .002, "R")
        dvere(S, a, b, .38, 2.85, "R", n, ram="bila", okraj=.11 if n == 2 else .16, sg0=.97, sg1=2.64, r=.03, pricka=1.28, prah=None)
        w = (b - a) / n
        for i in range(n):
            c = a + w * (i + .5)
            g = rect(c - .27 if n == 2 else c - .40, c + .27 if n == 2 else c + .40, .65, 2.68, .02)
            S.side(g.difference(g.buffer(-.02)), "cerna", -.003, "R")

    def okna(S, l, on, vent=None):
        for a, b in l:
            okno(S, a, b, 1.45, 2.86, on, vent=vent, r=.03, t=.02)

    def kapota(M, S, x):
        S.side(rnd(rect(x - 1.17, x + 1.17, .29, .665), .05), "podvozek", .004)
        S.side(rnd(rect(x - 1.155, x + 1.155, .30, .652), .05), "cervena", .02)
        for d in (-.95, .95):
            S.side(rect(x + d - .06, x + d + .06, .635, .66), "bila", .022)
        return podvozek(M, x)

    def cast(pred):
        M = Mesh()
        X = (lambda t: L - t) if pred else (lambda t: t)
        w = "f" if pred else "r"
        k = 1.62 if pred else 1.20                      # konec kabiny
        U = 12.18 if pred else 10.36                    # délka článku
        a, b = sorted((X(0.0), X(U)))
        S = Shell(a, b, W, bok, ze, **{"front" if pred else "rear": nos})
        P = lambda *p: poly(*[(X(t), z) for t, z in p])
        S.side(P((-1, 1.50), (.10, 1.50), (k, 1.40), (U + 1, 1.40), (U + 1, 2.93), (-1, 2.93)), "cerna")
        # červený pás střechy a oblouk za čelem
        kon = 10.62 if pred else U + 1
        ven = oblouk([(.33, 2.93), (.385, 3.12), (.47, 3.30), (.60, 3.45), (.80, 3.56)])
        dov = oblouk([(.98, 3.22), (.84, 3.205), (.73, 3.15), (.67, 3.05), (.65, 2.93)])
        S.side(P(*ven, (.9, 4), (kon + .25, 4), *( oblouk([(kon + .22, 3.6), (kon + .12, 3.42), (kon + .02, 3.27), (kon - .12, 3.22)], 3) if pred else [(kon, 3.22)]), *dov), "cervena")
        # sukně
        if pred:
            S.side(P((.68, .2), (.72, .30), *oblouk([(.80, .47), (.90, .61), (1.05, .655)], 3), (U + 1, .655), (U + 1, .2)), "cervena")
            S.side(P(*oblouk([(U - .95, .655), (U - .55, .80), (U - .35, 1.08), (U - .29, 1.42)]), (U - .29, 3.15), *oblouk([(U - .30, 3.25), (U - .42 + .22, 3.40), (U - .02, 3.49)], 3), (U + 1, 3.6), (U + 1, .5), (U - .95, .5)), "cervena")
        else:
            S.side(P((.55, .2), (.58, .30), *oblouk([(.65, .47), (.74, .61), (.88, .655)], 3), *oblouk([(8.62, .655), (8.76, .60), (8.88, .44), (9.05, .30)], 3), (9.1, .2)), "cervena")
            S.side(P(*oblouk([(U + .01, .42), (U - .14, .74), (U - .24, 1.1), (U - .27, 1.45)]), (U - .27, 3.05), *oblouk([(U - .28, 3.12), (U - .34, 3.20), (U - .45, 3.23)], 3), (U + 1, 3.24), (U + 1, .42)), "cervena")
        # čelo
        S.end(rnd(poly((-1.13, 1.55), (1.13, 1.55), (1.09, .98), (.97, .80), (.8, .765), (-.8, .765), (-.97, .80), (-1.09, .98)), .05), "cervena", 0, w, mirror=False)
        S.end(rnd(poly((-.84, 1.65), (.84, 1.65), (.80, 1.15), (.70, .95), (.5, .90), (-.5, .90), (-.70, .95), (-.80, 1.15)), .06), "bila", .004, w, mirror=False)
        S.end(rnd(poly((-.97, .752), (.97, .752), (.95, .58), (.82, .44), (.55, .395), (-.55, .395), (-.82, .44), (-.95, .58)), .05), "cervena", .006, w, mirror=False)
        S.end(rect(-.98, .98, .752, .766), "podvozek", 0, w, mirror=False)
        S.end(poly((-1.18, 1.52), (1.18, 1.52), (1.16, 2.93), (1.12, 2.96), (.95, 3.06), (.5, 3.10), (-.5, 3.10), (-.95, 3.06), (-1.12, 2.96), (-1.16, 2.93)), "cerna", .003, w, mirror=False)
        S.end(rnd(poly((-1.02, 1.56), (1.02, 1.56), (1.0, 2.93), (.90, 3.02), (.5, 3.06), (-.5, 3.06), (-.90, 3.02), (-1.0, 2.93)), .05), "sklo", -.004, w, mirror=False)
        S.end(rect(-.72, .72, 2.66, 2.94, .03) if pred else rect(-.3, .3, 2.70, 2.92, .03), "displej", 0, w, mirror=False)
        for z, m in (((1.16, "svetla_predni"), (1.01, "svetla_predni")) if pred else ((1.27, "oranzova"), (1.14, "svetla_zadni"), (1.0, "svetla_zadni"))):
            svetlo(S, .965, z, .056, w, m)
        for i in range(6):
            S.end(rect(.52 + i * .07, .555 + i * .07, .81, .835), "svetla_predni" if pred else "svetla_zadni", .006, w)
        S.end(ell(1.03, .42, .075, .04), "kov", .006, w)
        t = text("1827", .13, 0, .97)
        S.end(t if pred else affinity.scale(t, -1, 1, origin=(0, 0)), "cervena", .007, w, mirror=False)
        if pred:
            S.end(line([(-.02, 1.55), (.45, 2.15)], .03), "podvozek", .012, mirror=False)
        # kabina
        S.side(rnd(P((.27, 1.56), (k - .24, 1.47 if pred else 1.475), (k - .24, 2.86), (.46, 2.86)), .03), "sklo", -.004)
        S.side(P((k - .02, .28), (k + .0, .28), (k + .0, 1.4), (k - .02, 1.4)), "podvozek", -.004)
        if pred:
            dv(S, 20.45, 21.53, 1); dv(S, 15.13, 16.75, 2)
            okna(S, [(11.55, 13.19), (13.35, 14.99)], "LR", 2.41)
            okna(S, [(16.92, 18.53), (18.68, 20.33)], "R"); okna(S, [(15.14, 16.77), (16.92, 18.53), (18.68, 20.33), (20.48, 21.62)], "L", 2.41)
            for u, v in ((18.05, 18.51), (18.72, 19.95)):
                S.side(rect(u, v, 2.49, 2.84, .01), "displej", -.001, "R")
            wells = [kapota(M, S, 12.83), kapota(M, S, 19.06)]
            sv = (13.27, 15.05, 16.84, 18.60, 20.38)
            cislo_vozu(S, "1827", .115, 17.4, 1.10, "cervena")
            blinkry(S, [12.0, 14.8, 17.15, 20.15, 22.0], .99); blinkry(S, [12.63, 18.95, 21.95], 1.19)
        else:
            dv(S, 1.29, 2.90, 2); dv(S, 6.62, 8.22, 2)
            okna(S, [(3.05, 4.71), (4.83, 6.47)], "R"); okna(S, [(8.42, 10.02)], "LR", 2.41)
            okna(S, [(1.25, 2.92), (3.05, 4.71), (4.83, 6.47), (6.60, 8.28)], "L", 2.41)
            for u, v in ((4.2, 4.68), (4.86, 6.09)):
                S.side(rect(u, v, 2.49, 2.84, .01), "displej", -.001, "R")
            wells = [kapota(M, S, 4.22)]
            sv = (2.98, 4.77, 6.54, 8.35)
            cislo_vozu(S, "1827", .115, 4.0, 1.10, "cervena")
            blinkry(S, [3.4, 6.05, 8.77, .98], .99); blinkry(S, [5.05, .92], 1.19)
        for u in sv:
            spara(S, u, .28, 1.4); spara(S, u, 2.93, 3.55)
        sparah(S, *sorted((X(k), X(U))), 3.222)
        S.build(M, "bila")
        S.roof(M, "seda", [(box(*((X(1.5), -2, X(-1), 2) if pred else (X(-1), -2, X(1.5), 2))), "bila")])
        S.floor(M, wells)
        S.cap(M, X(U), -1 if pred else 1)
        for u, v, m in ([(11.75, 12.8, 1), (13.40, 13.93, 0), (14.40, 15.45, 0), (15.5, 16.55, 1), (17.10, 18.13, 1)] if pred else [(5.45, 6.5, 0), (6.54, 7.6, 1), (7.86, 8.4, 0), (8.68, 9.75, 1)]):
            strecha_box(M, u, v, .85, 3.54, 3.80, "seda", .02, .03)
            if m:
                mrizka(M, u + .15, v - .15, .6, 3.80, n=6)
        if pred:
            pantograph(M, 19.15, 1, 3.55, 5.5)
            for q in (1, -1):
                M.box(22.45, 22.75, *sorted((q * 1.20, q * 1.36)), 2.95, 3.07, "bila", .03)
                zrcatko(M, 22.60, q * 1.18, 2.93, q, .15, .30, .10, .10)
        return M

    A, B = cast(True), cast(False)
    zc = (10.36 + 11.22) / 2
    bellows(A, 11.22, zc, W - .05, .26, 3.52, .22, 6, .05, "mech", drum=False)
    bellows(B, 10.36, zc, W - .05, .26, 3.52, .22, 6, .05, "mech", drum=True)
    return Vuz("evo2", "tram", "EVO2 Drak", [Clanek(A, 11.22, L, podvozky=[12.83, 19.06]), Clanek(B, 0, 10.36, podvozky=[4.22])],
               displej_celo=(L - .28, 0, 2.80, 1.44, .28), displej_bok=(19.33, 1.27, 2.665, 1.23, .35), pocet_2025=41)


# ---------------- Škoda 03T Anitra ----------------
def anitra():
    L, W, ze = 20.09, 1.23, 2.74
    bok = simp(sm([(.03, .32), (0, .48), (0, 1.2), (.010, 2.0), (.035, 2.74), (.055, 2.89), (.10, 2.98), (.20, 3.035), (.40, 3.05)]), .002)
    nos = dict(plan=simp(sm([(0, 0), (.025, .30), (.09, .60), (.19, .84), (.31, .98), (.42, 1.035), (.75, 1.085), (1.2, 1.155), (1.66, 1.215), (1.95, 1.23)], 4), .001),
               prof=simp(sm([(.13, .32), (.075, .60), (.07, .85), (.085, 1.10), (.15, 1.5), (.29, 1.98), (.43, 2.45), (.505, 2.74), (.535, 2.88), (.60, 2.955), (.80, 2.985), (1.66, 3.05)]), .002), D=2.3)
    kl = [(5.83, 6.68), (13.45, 14.32)]

    def okn(S, a, b, z0, z1, zv, on, displej=False):
        okno(S, a, b, z0, z1, on, vent=zv, split=not displej, ram=.03, r=.02, t=.014)
        if displej:
            S.side(rect(a + .04, b - .04, zv + .02, z1), "displej", .002, on)

    def dv(S, a, b, n, z1=2.60):
        dvere(S, a, b, .36, z1, "R", n, ram="svetleseda", okraj=.115, sg0=.70, sg1=2.42, r=.015)
        S.side(rect(a, b, .30, .355), "podvozek", .010, "R")

    def spodek(M, x):
        tram_bogie(M, x, 1.9, .31, cover=True)
        for s in (1, -1):
            M.slab(poly((x - .70, .06), (x + .70, .06), (x + .76, .12), (x + .67, .30), (x - .67, .30), (x - .76, .12)), *sorted((s * 1.02, s * 1.12)), "seda", .015)
        return box(x - 1.32, -3, x + 1.32, 3)

    def kraj(pred):
        M = Mesh()
        X = (lambda t: L - t) if pred else (lambda t: t)
        w = "f" if pred else "r"
        U = L - kl[1][1] if pred else kl[0][0]
        k = 1.66 if pred else 1.74
        a, b = sorted((X(0.0), X(U)))
        S = Shell(a, b, W, bok, ze, **{"front" if pred else "rear": nos})
        P = lambda *p: poly(*[(X(t), z) for t, z in p])
        # pásy: červená střecha, okna, červený a bílý pruh, bílá sukně
        S.side(P((.76, 2.89), (k, 3.06), (k, 4), (U + 1, 4), (U + 1, 2.89)), "cervena")
        S.side(P((k, 1.45), (U + 1, 1.45), (U + 1, 2.745), (k, 2.745)), "cerna")
        S.side(P((k, .64), (U + 1, .64), (U + 1, 1.25), (k, 1.25)), "cervena")
        S.side(P((.45, .85), (k, 1.08), (k, .64), (.45, .64)), "cervena")
        if pred:
            S.side(P((.51, .99), (k, 1.24), (k, 2.745), (.89, 2.69)), "cerna")
            S.side(rnd(P((.665, 1.27), (k - .12, 1.27), (k - .12, 2.57), (.965, 2.57)), .03), "sklo", -.004)
            S.side(P((.82, 2.04), (k - .12, 2.04), (k - .12, 2.07), (.81, 2.07)), "cerna", .003); S.side(P((1.23, 2.05), (1.26, 2.05), (1.26, 2.58), (1.23, 2.58)), "cerna", .003)
            S.side(P((1.22, .90), (1.34, .90), (1.34, 1.11), (1.22, 1.11)), "podvozek", .015)
        else:
            S.side(P((.68, 1.45), (k, 1.45), (k, 2.745), (.93, 2.69)), "cerna")
            S.side(rnd(P((.76, 1.54), (1.60, 1.54), (1.60, 2.62), (.965, 2.62)), .03), "sklo", -.004)
        # obvodový nárazník
        for q in (1, -1):
            S.layers.append((q, box(-.01, S._v_side(.645), 1.72, S._v_side(.855)) if pred else box(S.U - 1.72, S._v_side(.645), S.U + .01, S._v_side(.855)), "cervena", .035))
        # čelo: velké sklo, černé panely světel, bílý střed
        dol = 1.20 if pred else 1.55
        S.end(rnd(poly((-1.0, dol - .06), (1.0, dol - .06), (.985, 2.0), (.945, 2.885), (-.945, 2.885), (-.985, 2.0)), .05), "cerna", .003, w, mirror=False)
        S.end(rnd(poly((-.95, dol), (.95, dol), (.94, 2.0), (.90, 2.83), (-.90, 2.83), (-.94, 2.0)), .04), "sklo", -.004, w, mirror=False)
        S.end(rect(-.70, .70, 2.50, 2.76, .02) if pred else rect(-.30, .30, 2.50, 2.74, .02), "displej", 0, w, mirror=False)
        S.end(rnd(poly((.50, .92), (.985, .92), (.985, 1.12), (.50, 1.12)), .015), "podvozek", .005, w)
        for y, m in (((.62, "svetla_predni"), (.80, "oranzova")) if pred else ((.60, "svetla_zadni"), (.74, "oranzova"), (.88, "svetla_zadni"))):
            S.end(rect(y - .062, y + .062, .955, 1.085, .012), "kov", .008, w); S.end(rect(y - .05, y + .05, .967, 1.073, .01), m, .012, w)
        S.end(ell(.74, .50, .085, .055), "kov", .010, w); S.end(ell(.74, .50, .06, .038), "svetla_predni" if pred else "svetla_zadni", .014, w)
        t = text("1809", .13, .26, .955)
        S.end(t if pred else affinity.scale(t, -1, 1, origin=(0, 0)), "cervena", .003, w, mirror=False)
        S.end(rect(-1.0, 1.0, .885, .893), "podvozek", -.003, w, mirror=False)
        if pred:
            S.end(line([(.10, 1.10), (.62, 1.72)], .03), "podvozek", .012, mirror=False); S.end(line([(.45, 1.42), (.75, 1.95)], .018), "podvozek", .010, mirror=False)
        # dveře a okna
        if pred:
            dv(S, 17.53, 18.38, 1, 2.62)
            okn(S, 14.65, 15.93, 1.55, 2.61, 2.35, "R", True); okn(S, 16.09, 17.38, 1.55, 2.61, 2.35, "R")
            for u, v in ((14.65, 15.93), (16.09, 17.38)):
                okn(S, u, v, 1.55, 2.61, 2.35, "L")
            okn(S, 17.55, 18.30, 1.55, 2.61, None, "L")
            blinkry(S, [14.82, 16.82], .82); blinkry(S, [18.52], 1.16)
            for u in (14.65, 16.01):
                spara(S, u, .32, 1.45)
            S.side(rect(17.16, 17.38, 1.03, 1.23), "podvozek", -.003, "R"); S.side(rect(17.168, 17.372, 1.038, 1.222), "cervena", 0, "R")
            cislo_vozu(S, "1809", .11, 15.4, 1.30, "cervena")
        else:
            dv(S, 1.76, 2.62, 1, 2.62)
            okn(S, 2.79, 4.09, 1.55, 2.61, 2.35, "R"); okn(S, 4.23, 5.53, 1.55, 2.61, 2.35, "R", True)
            okn(S, 1.86, 2.62, 1.55, 2.61, None, "L")
            for u, v in ((2.79, 4.09), (4.23, 5.53)):
                okn(S, u, v, 1.55, 2.61, 2.35, "L")
            blinkry(S, [2.83, 5.36], .82); blinkry(S, [5.42], 1.21)
            for u in (4.16, 5.55):
                spara(S, u, .32, 1.45)
            cislo_vozu(S, "1809", .11, 4.8, 1.30, "cervena")
        spara(S, X(k), .32, 3.05, t=.018)
        wells = [spodek(M, 16.02 if pred else 4.12)]
        S.build(M, "bila")
        S.roof(M, "cervena", [(box(*((X(k), -2, X(-1), 2) if pred else (X(-1), -2, X(k), 2))), "bila")])
        S.floor(M, wells)
        S.cap(M, X(U), -1 if pred else 1)
        # střecha
        if pred:
            M.slab(poly((18.43, 2.96), (18.45, 3.10), (18.53, 3.33), (19.25, 3.28), (19.42, 3.06), (19.40, 2.94)), -.88, .88, "seda", .07)
            for i in range(9):
                M.box(18.98 + i * .035, 18.995 + i * .035, -.62, .62, 3.27, 3.312, "podvozek")
            for q in (1, -1):
                for i in range(6):
                    M.box(18.70 + i * .07, 18.735 + i * .07, *sorted((q * .86, q * .885)), 3.08, 3.22, "podvozek")
            strecha_box(M, 14.73, 15.54, .55, 3.03, 3.19, "tmavoseda", .03, .02)
            pantograph(M, 16.22, 1, 3.05, 5.5)
            for q in (1, -1):
                M.tube([(19.10, q * 1.02, 2.72), (19.14, q * 1.22, 2.80), (19.05, q * 1.33, 2.76), (19.02, q * 1.34, 2.60)], .02, "cerna", 7)
                _krabice(M, 19.02, q * 1.34)
        else:
            strecha_box(M, 3.18, 4.10, .7, 3.03, 3.38, "tmavoseda", .03, .03); strecha_box(M, 4.46, 5.43, .7, 3.03, 3.30, "tmavoseda", .03, .03)
            mrizka(M, 3.3, 4.0, .5, 3.38, n=5); mrizka(M, 4.6, 5.3, .5, 3.30, n=5)
        return M

    def _krabice(M, x, y):
        M.box(x - .05, x + .07, y - .09, y + .09, 2.20, 2.62, "cerna", .03)

    def stred():
        M = Mesh(); a, b = kl[0][1], kl[1][0]
        S = Shell(a, b, W, bok, ze)
        p, q = a + .33, b - .33                       # za zešikmením u kloubů
        S.side(poly((a, 2.96), (p, 2.735), (q, 2.735), (b, 2.96), (b, 4), (a, 4)), "cervena")
        S.side(poly((a, 1.45), (p, 1.19), (q, 1.19), (b, 1.45), (b, 2.79), (q, 2.585), (p, 2.585), (a, 2.79)), "cerna")
        S.side(poly((a, .64), (b, .64), (b, 1.25), (q, 1.01), (p, 1.01), (a, 1.25)), "cervena")
        dv(S, 7.03, 8.59, 2, 2.58); dv(S, 11.58, 13.12, 2, 2.58)
        for u, v in ((8.69, 10.01), (10.13, 11.45)):
            okn(S, u, v, 1.33, 2.42, 2.14, "LR")
        for u, v in ((7.10, 8.52), (11.64, 13.05)):
            okn(S, u, v, 1.33, 2.42, 2.14, "L")
        blinkry(S, [9.33, 10.83], .82)
        spara(S, 10.07, .32, 1.19); spara(S, 8.62, .32, 1.19, "L"); spara(S, 11.55, .32, 1.19, "L")
        S.build(M, "bila"); S.roof(M, "cervena"); S.floor(M); S.cap(M, a, -1); S.cap(M, b, 1)
        for u, v, z in ((7.28, 8.47, 3.23), (8.93, 10.0, 3.14), (12.08, 13.05, 3.20)):
            strecha_box(M, u, v, .7, 3.03, z, "tmavoseda", .03, .02)
        mrizka(M, 7.4, 8.35, .5, 3.23, n=6); mrizka(M, 12.2, 12.95, .5, 3.20, n=5)
        return M

    A, B, C = kraj(True), stred(), kraj(False)
    for (u, v), z, p in ((kl[0], C, B), (kl[1], B, A)):
        m = (u + v) / 2
        bellows(z, u, m, W - .05, .34, 3.0, .20, 6, .05, "mech", drum=False)
        bellows(p, v, m, W - .05, .34, 3.0, .20, 6, .05, "mech", drum=True)
        for y in (-.42, .42):                        # nosníky kloubů na střeše
            z.slab(poly((u - .29, 3.04), (u - .13, 3.32), (u, 3.33), (u, 3.04)), y - .05, y + .05, "seda", .01)
            p.slab(poly((v + .29, 3.04), (v + .13, 3.32), (v, 3.33), (v, 3.04)), y - .05, y + .05, "seda", .01)
        z.tube([(u - .02, 0, 3.24), (m, 0, 3.24)], .045, "seda", 8); p.tube([(v + .02, 0, 3.24), (m, 0, 3.24)], .045, "seda", 8)
        z.box(u - .06, u, -.45, .45, 3.19, 3.29, "seda", .01); p.box(v, v + .06, -.45, .45, 3.19, 3.29, "seda", .01)
    return Vuz("anitra", "tram", "Škoda 03T Anitra", [Clanek(A, kl[1][1], L, podvozky=[16.02]), Clanek(B, kl[0][1], kl[1][0]), Clanek(C, 0, kl[0][0], podvozky=[4.12])],
               displej_celo=(L - .47, 0, 2.63, 1.40, .26), displej_bok=(15.29, 1.21, 2.49, 1.20, .22), pocet_2025=13)


VOZY = {"45t": t45, "evo2": evo2, "13t": t13, "anitra": anitra}
