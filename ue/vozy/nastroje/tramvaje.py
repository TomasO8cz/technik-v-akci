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


VOZY = {"45t": t45}
