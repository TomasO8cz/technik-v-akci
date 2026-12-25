"""Obrázky ke kapitolám 10 až 19."""
import math


def registruj2(g):
    globals().update(g)
    c10_13()
    c14_17()
    c18_19()
    from obrazky_kapitoly3 import registruj3
    registruj3(g)


def c10_13():
    @obrazek(("10", 0), "Magnetické pole kolem vodiče s proudem a pole cívky.", 5.0)
    def f(a):
        for r in (.6, 1.15, 1.7):
            a.add_patch(Circle((3.5, 2.6), r, fc="none", ec=M, lw=1.3))
            sipka(a, (3.55, 2.6 + r), (3.25, 2.6 + r), c=M)
        a.add_patch(Circle((3.5, 2.6), .28, fc="white", ec=C, lw=2))
        a.add_patch(Circle((3.5, 2.6), .08, fc=C))
        T(a, 3.5, .35, "proud teče k nám (pravidlo pravé ruky)", 9)
        a.add_patch(Rectangle((8.5, 2), 5.5, 1.2, fc="#D8D8D8", ec=K))
        for i in range(9):
            a.add_patch(Arc((8.9 + i * .58, 2.6), .45, 1.9, theta1=-90, theta2=270, color=O, lw=1.8))
        for y in (3.9, 2.6, 1.3):
            sipka(a, (14.2, y), (15.6, y), c=M)
        T(a, 7.8, 2.6, "J", 14, M, True)
        T(a, 14.6, 4.5, "S", 14, C, True)
        T(a, 11.2, .35, "cívka s jádrem = elektromagnet", 9)

    @obrazek(("10", 1), "Indukce: napětí vzniká jen tehdy, když se magnetický tok cívkou mění.", 4.4)
    def f(a):
        a.add_patch(Rectangle((1.2, 2), 1.5, .9, fc="#FBEAE8", ec=C))
        a.add_patch(Rectangle((2.7, 2), 1.5, .9, fc="#E3EEFB", ec=M))
        T(a, 1.95, 2.45, "S", 12, C, True)
        T(a, 3.45, 2.45, "J", 12, M, True)
        sipka(a, (2, 3.5), (4.2, 3.5), t="pohyb")
        for i in range(6):
            a.add_patch(Arc((6.2 + i * .5, 2.45), .5, 2, theta1=-90, theta2=270, color=O, lw=1.8))
        cara(a, (6, 1.45), (6, .6), (11.5, .6), (11.5, 2.4))
        cara(a, (8.7, 1.45), (8.7, 1.1), (10.6, 1.1), (10.6, 2.8), (11.5, 2.8))
        mer(a, 11.5, 2.8, "V")
        box(a, 14, 2.45, 3.2, 1.6, "U = N · ΔΦ / Δt\nrychlejší změna,\nvětší napětí", s=10)

    @obrazek(("10", 2), "Elektřina z elektrárny: turbína roztočí rotor a ve statoru se indukuje napětí.", 3.6)
    def f(a):
        krok(a, ["pára, voda\nnebo vítr", "turbína", "rotor s budicím\nvinutím", "stator\n(3 vinutí)", "síť 50 Hz"], 2.4, s=9, barvy=[Z, M, O, O, M])
        T(a, 8, .7, "f = p · n / 60   (p = počet pólových dvojic, n = otáčky za minutu)", 10.5, M, True)

    @obrazek(("11", 0), "Sinusový průběh v zásuvce: efektivní hodnota 230 V, vrchol asi 325 V, perioda 20 ms.", 5.2, True)
    def f(fig):
        a = fig.subplots()
        t = L(200, 40)
        a.plot(t, [325 * math.sin(2 * math.pi * x / 20) for x in t], color=M, lw=2)
        for y, c, n in ((325, C, "vrchol 325 V"), (230, O, "efektivní 230 V")):
            a.axhline(y, color=c, ls="--", lw=1)
            a.text(40.5, y + 8, n, fontsize=8, color=c, va="bottom", ha="right")
        a.annotate("", xy=(20, -370), xytext=(0, -370), arrowprops=dict(arrowstyle="<->"))
        a.text(10, -355, "T = 20 ms", fontsize=9, ha="center")
        a.set_ylim(-400, 380)
        graf(a, None, None, "t [ms]", "u [V]")

    @obrazek(("11", 1), "Cívka, kondenzátor a jejich reaktance. U cívky se zpožďuje proud, u kondenzátoru napětí.", 5.0, True)
    def f(fig):
        a, b = fig.subplots(1, 2)
        x = L(100, 360)
        for o, fi, n in ((a, -90, "cívka: proud se zpožďuje"), (b, 90, "kondenzátor: proud předbíhá")):
            o.plot(x, [math.sin(math.radians(v)) for v in x], color=M, label="u")
            o.plot(x, [.7 * math.sin(math.radians(v + fi)) for v in x], color=C, label="i")
            o.legend(fontsize=8, loc="upper center", ncol=2)
            o.set_ylim(-1.15, 1.65)
            o.set_xticks([0, 90, 180, 270, 360])
            o.set_yticks([])
            graf(o, None, None, "úhel [°]", "", n)

    @obrazek(("11", 2), "Rezonance: při f₀ se reaktance cívky a kondenzátoru vyruší a sériovým obvodem teče největší proud.", 5.2, True)
    def f(fig):
        a = fig.subplots()
        x = [.4 + i * .008 for i in range(201)]
        for q, c in ((3, M), (10, C)):
            a.plot(x, [1 / math.sqrt(1 + q * q * (v - 1 / v) ** 2) for v in x], color=c, lw=2, label=f"jakost Q = {q}")
        a.axvline(1, color=K, ls="--", lw=1)
        a.legend(fontsize=8)
        graf(a, None, None, "f / f₀", "proud (poměrně)")

    @obrazek(("12", 0), "Tři fázová napětí posunutá o 120°. Jejich součet je v každém okamžiku nula.", 5.0, True)
    def f(fig):
        a = fig.subplots()
        x = L(180, 360)
        for i, c in enumerate((M, C, Z)):
            a.plot(x, [325 * math.sin(math.radians(v - 120 * i)) for v in x], color=c, lw=2, label=f"L{i + 1}")
        a.legend(fontsize=8, ncol=3, loc="upper right")
        a.set_xticks(range(0, 361, 60))
        a.set_ylim(-360, 540)
        graf(a, None, None, "úhel [°]", "u [V]")

    @obrazek(("12", 1), "Zapojení do hvězdy a do trojúhelníku v síti 400/230 V.", 5.4)
    def f(a):
        c = (4, 2.6)
        for u, n in ((90, "L1"), (210, "L3"), (330, "L2")):
            p = (c[0] + 2.2 * math.cos(math.radians(u)), c[1] + 2.2 * math.sin(math.radians(u)))
            cara(a, c, p)
            box(a, (c[0] + p[0]) / 2, (c[1] + p[1]) / 2, .6, .6, "Z", f="white", s=9)
            T(a, p[0], p[1] + (.3 if u == 90 else -.3), n, 10, M, True)
        bod(a, *c, c=K, r=.1)
        T(a, 6.3, 3.6, "hvězda Y\nna zátěži 230 V", 10, M, True)
        p = [(11.5, 4.7), (9.3, .9), (13.7, .9)]
        for i, n in enumerate(("L1", "L3", "L2")):
            q, r = p[i], p[(i + 1) % 3]
            cara(a, q, r)
            box(a, (q[0] + r[0]) / 2, (q[1] + r[1]) / 2, .6, .6, "Z", f="white", s=9)
            T(a, q[0] + (0 if i == 0 else (-.45 if i == 1 else .45)), q[1] + (.35 if i == 0 else -.2), n, 10, M, True)
        T(a, 14, 3.6, "trojúhelník D\nna zátěži 400 V", 10, M, True)

    @obrazek(("12", 2), "Trojúhelník výkonů: S² = P² + Q², účiník cos φ = P / S.", 4.6)
    def f(a):
        a.add_patch(Polygon([(3, 1), (10, 1), (10, 4.2)], fc=S, ec=K, lw=1.8))
        T(a, 6.5, .55, "P  činný výkon [W]", 11, Z, True)
        T(a, 10.3, 2.6, "Q  jalový\nvýkon [var]", 11, C, True, ha="left")
        T(a, 5.6, 3.1, "S  zdánlivý výkon [VA]", 11, M, True, rotation=24)
        a.add_patch(Arc((3, 1), 2.6, 2.6, theta1=0, theta2=24.6, color=K))
        T(a, 4.65, 1.35, "φ", 12)

    @obrazek(("13", 0), "Voltmetr se připojuje paralelně, ampérmetr se zapojuje do obvodu (do série).", 4.6)
    def f(a):
        smycka(a, 2, 1, 12, 3.6)
        zdroj(a, 2, 2.3, "zdroj")
        mer(a, 6, 3.6, "A")
        rez(a, 12, 2.3, "", svisle=True)
        cara(a, (12, 3.2), (9.8, 3.2), (9.8, 1.4), (12, 1.4), c=M)
        mer(a, 9.8, 2.3, "V")
        T(a, 12.5, 2.3, "spotřebič", 10, ha="left")
        T(a, 6, 4.3, "malý vnitřní odpor", 9.5, M)
        T(a, 8.2, 2.3, "velký\nvnitřní odpor", 9.5, M)

    @obrazek(("13", 1), "Přesné měření: výsledky leží u správné hodnoty a blízko sebe.", 4.8)
    def f(a):
        import random
        r = random.Random(3)
        for x, dx, s, n in ((2.8, 0, .12, "přesné"), (8, .7, .12, "soustavná chyba"), (13.2, 0, .55, "náhodná chyba")):
            for rr in (1.5, 1, .5):
                a.add_patch(Circle((x, 2.8), rr, fc="white" if rr != .5 else S, ec="#8FA3B8"))
            for _ in range(8):
                bod(a, x + dx + r.uniform(-s, s) * 1.6, 2.8 + dx * .6 + r.uniform(-s, s) * 1.6, c=C, r=.09)
            T(a, x, .6, n, 10.5, M, True)

    @obrazek(("13", 2), "Obrazovka osciloskopu: napětí = dílky na výšku × V/dílek, čas = dílky na šířku × čas/dílek.", 5.6)
    def f(a):
        a.add_patch(Rectangle((1, .4), 10, 4.8, fc="#10261A", ec=K))
        for i in range(11):
            cara(a, (1 + i, .4), (1 + i, 5.2), c="#2F5C45", w=.8)
        for i in range(7):
            cara(a, (1, .4 + i * .8), (11, .4 + i * .8), c="#2F5C45", w=.8)
        a.plot([1 + i * .05 for i in range(201)], [2.8 + 1.6 * math.sin(2 * math.pi * i * .05 / 4) for i in range(201)], color="#7CFC9A", lw=2)
        box(a, 13.6, 3.9, 3.8, 1.2, "5 V/dílek\n2 ms/dílek", s=10)
        box(a, 13.6, 1.8, 3.8, 2.0, "vrchol: 2 dílky\n= 10 V\nperioda: 4 dílky\n= 8 ms (125 Hz)", s=10)


def c14_17():
    @obrazek(("14", 0), "Dioda propouští proud jedním směrem. LED potřebuje předřadný rezistor.", 5.0, True)
    def f(fig):
        a, b = fig.subplots(1, 2)
        a.set_xlim(0, 8)
        a.set_ylim(0, 5)
        a.set_aspect("equal")
        a.axis("off")
        smycka(a, 1.6, 1, 6.4, 4)
        zdroj(a, 1.6, 2.5, "5 V")
        rez(a, 4, 4, "R = 150 Ω")
        dioda(a, 6.4, 2.5, -90)
        for d in (0, .35):
            sipka(a, (6.0, 2.35 - d), (5.35, 2.05 - d), c=O, w=1.1)
        T(a, 6.9, 2.5, "LED\n2 V", 9, ha="left")
        T(a, 4, .4, "R = (5 − 2) V / 20 mA", 9, M)
        x = [-2 + i * .01 for i in range(276)]
        b.plot(x, [0 if v < .4 else min(10, math.exp((v - .65) * 14)) for v in x], color=M, lw=2)
        b.set_ylim(-1, 10)
        b.axhline(0, color=K, lw=.8)
        b.axvline(0, color=K, lw=.8)
        graf(b, None, None, "U [V]", "", "křemíková dioda: proud I")

    @obrazek(("14", 1), "Můstkový usměrňovač a vyhlazovací kondenzátor.", 5.0, True)
    def f(fig):
        a, b, c = fig.subplots(1, 3)
        x = L(300, 40)
        u = [math.sin(2 * math.pi * v / 20) for v in x]
        v = 0
        vy = []
        for s in u:
            v = max(abs(s), v * .985)
            vy.append(v)
        for o, y, n in ((a, u, "střídavé"), (b, [abs(s) for s in u], "po můstku"), (c, vy, "s kondenzátorem")):
            o.plot(x, y, color=M, lw=1.8)
            o.set_ylim(-1.2, 1.2)
            o.set_yticks([0])
            graf(o, None, None, "t [ms]", "", n)

    @obrazek(("14", 2), "Spínaný zdroj: díky vysokému kmitočtu stačí malý transformátor.", 3.8)
    def f(a):
        krok(a, ["síť 230 V\n50 Hz", "usměrnění a\nvyhlazení", "spínač\ndesítky kHz", "malé\ntrafo", "usměrnění,\nfiltr", "např. 5 V"], 2.3, s=8.5, barvy=[C, C, C, O, Z, Z])
        T(a, 4, .8, "nebezpečná strana", 10, C, True)
        T(a, 12.6, .8, "bezpečně oddělená strana", 10, Z, True)

    def tranzistor(a, x, y):
        a.add_patch(Circle((x, y), .65, fc="white", ec=K, lw=1.5))
        cara(a, (x - .2, y - .4), (x - .2, y + .4), w=2.6)
        cara(a, (x - .9, y), (x - .2, y))
        cara(a, (x - .2, y + .18), (x + .35, y + .55), (x + .35, y + 1))
        sipka(a, (x - .2, y - .18), (x + .35, y - .55))
        cara(a, (x + .35, y - .55), (x + .35, y - 1))

    @obrazek(("15", 0), "Tranzistor NPN jako spínač relé. Dioda u cívky pohltí napěťovou špičku při vypnutí.", 6.0)
    def f(a):
        tranzistor(a, 7, 2.2)
        rez(a, 4.6, 2.2, "$R_B$")
        cara(a, (2.8, 2.2), (6.1, 2.2))
        T(a, 1.7, 2.2, "výstup\nřídicí desky", 9.5)
        cara(a, (7.35, 3.2), (7.35, 5.4))
        rez(a, 7.35, 4.2, "", svisle=True)
        T(a, 6.9, 4.2, "cívka relé", 10, ha="right")
        cara(a, (7.35, 3.4), (9.3, 3.4), (9.3, 5), (7.35, 5))
        dioda(a, 9.3, 4.2, 90)
        T(a, 9.9, 4.2, "ochranná dioda", 10, ha="left")
        T(a, 7.35, 5.7, "+12 V", 10, C, True)
        cara(a, (7.35, 1.2), (7.35, .8))
        zem(a, 7.35, .8)
        T(a, 6.05, 2.55, "B", 10)
        T(a, 7.7, 3.05, "C", 10)
        T(a, 7.7, 1.35, "E", 10)
        box(a, 13.4, 1.8, 4.6, 1.3, "$I_C$ ≈ β · $I_B$\nmalý proud řídí velký", s=10)

    @obrazek(("15", 1), "Zesilovač má pracovní bod uprostřed. Příliš velký signál se o kraje ořízne.", 4.8, True)
    def f(fig):
        a, b = fig.subplots(1, 2)
        x = L(200, 720)
        for o, k, n in ((a, .7, "v pořádku"), (b, 1.5, "přebuzený: ořezaný")):
            o.plot(x, [max(-1, min(1, k * math.sin(math.radians(v)))) for v in x], color=M, lw=2)
            for y in (-1, 1):
                o.axhline(y, color=C, ls="--", lw=1)
            o.set_ylim(-1.4, 1.4)
            o.set_xticks([])
            o.set_yticks([-1, 0, 1], ["0 V", "střed", "U napáj."])
            graf(o, None, None, "čas", "", n)

    @obrazek(("15", 2), "Invertující a neinvertující zapojení operačního zesilovače.", 5.6)
    def f(a):
        for x, inv in ((1, True), (9, False)):
            a.add_patch(Polygon([(x + 2.6, 3.6), (x + 2.6, 1.2), (x + 5, 2.4)], fc=S, ec=K, lw=1.6))
            T(a, x + 2.9, 3.0, "−", 13)
            T(a, x + 2.9, 1.8, "+", 12)
            cara(a, (x + 5, 2.4), (x + 6.3, 2.4))
            cara(a, (x + 5.6, 2.4), (x + 5.6, 4.5), (x + 1.8, 4.5), (x + 1.8, 3), (x + 2.6, 3))
            rez(a, x + 3.7, 4.5, "R₂")
            bod(a, x + 1.8, 3, c=K, r=.09)
            if inv:
                cara(a, (x, 3), (x + 1.8, 3))
                rez(a, x + .9, 3, "R₁", w=.9)
                cara(a, (x + 2.6, 1.8), (x + 2, 1.8), (x + 2, 1.3))
                zem(a, x + 2, 1.3)
                T(a, x, 2.6, "vstup", 9)
                T(a, x + 3.2, .35, "A = − R₂ / R₁", 11, M, True)
            else:
                cara(a, (x + 1.8, 3), (x + 1, 3), (x + 1, 2.6))
                rez(a, x + 1, 2.1, "", w=1, svisle=True)
                T(a, x + .4, 2.1, "R₁", 10)
                cara(a, (x + 1, 1.6), (x + 1, 1.4))
                zem(a, x + 1, 1.4)
                cara(a, (x + 2.6, 1.8), (x + 1.9, 1.8))
                T(a, x + 2.1, 1.45, "vstup", 9)
                T(a, x + 3.6, .35, "A = 1 + R₂ / R₁", 11, M, True)
            T(a, x + 6.2, 2.75, "výstup", 9)

    @obrazek(("16", 0), "Váhy bitů: číslo 13 je v dvojkové soustavě 1101, šestnáctkově D.", 3.8)
    def f(a):
        for i, (v, b) in enumerate(zip((128, 64, 32, 16, 8, 4, 2, 1), (0, 0, 0, 0, 1, 1, 0, 1))):
            x = 2.2 + i * 1.65
            T(a, x, 3.2, str(v), 10, M)
            box(a, x, 2.3, 1.4, 1, str(b), f="#FDF0E3" if b else "white", s=16, b=True)
        T(a, .8, 3.2, "váha", 10)
        T(a, .8, 2.3, "bit", 10)
        T(a, 8, .8, "8 + 4 + 1 = 13 = 1101₂ = D₁₆        8 bitů: 0 až 255", 11, M, True)

    @obrazek(("16", 1), "Základní hradla (značky IEC) a jejich pravdivostní tabulka.", 5.6)
    def f(a):
        for i, (n, z, neg) in enumerate((("AND", "&", False), ("OR", "≥1", False), ("NOT", "1", True), ("XOR", "=1", False))):
            x = 2 + i * 4
            box(a, x, 4.5, 1.3, 1.5, z, K, "white", 13)
            for d in ((0,) if neg else (.4, -.4)):
                cara(a, (x - 1.4, 4.5 + d), (x - .65, 4.5 + d))
            if neg:
                a.add_patch(Circle((x + .8, 4.5), .15, fc="white", ec=K))
            cara(a, (x + (.95 if neg else .65), 4.5), (x + 1.4, 4.5))
            T(a, x, 3.45, n, 10.5, M, True)
        tabulka(a, [["A", "B", "AND", "OR", "XOR", "NAND", "NOR"], ["0", "0", "0", "0", "0", "1", "1"], ["0", "1", "0", "1", "1", "1", "0"], ["1", "0", "0", "1", "1", "1", "0"], ["1", "1", "1", "1", "0", "0", "0"]], 2.35, 3.05, (1.1, 1.1, 1.8, 1.8, 1.8, 1.8, 1.9), h=.56)

    @obrazek(("16", 2), "Klopný obvod D si zapamatuje vstup D při náběžné hraně hodin.", 4.8, True)
    def f(fig):
        a = fig.subplots(3, 1, sharex=True)
        t = [i / 20 for i in range(161)]
        clk = [1 if v % 2 >= 1 else 0 for v in t]
        d = [1 if (.5 <= v < 3.5 or 6.3 <= v) else 0 for v in t]
        q, s = [], 0
        for i in range(len(t)):
            if i and clk[i] > clk[i - 1]:
                s = d[i]
            q.append(s)
        for o, y, n, c in zip(a, (clk, d, q), ("CLK", "D", "Q"), (K, M, C)):
            o.step(t, y, where="post", color=c, lw=1.8)
            o.set_ylim(-.2, 1.3)
            o.set_yticks([])
            o.set_xticks([])
            o.set_ylabel(n, rotation=0, fontsize=10, labelpad=16)
            for x in (1, 3, 5, 7):
                o.axvline(x, color="#BBB", ls="--", lw=.8)

    @obrazek(("17", 0), "PWM: stejný kmitočet, mění se střída a tím střední napětí.", 5.0, True)
    def f(fig):
        a = fig.subplots(3, 1, sharex=True)
        for o, s in zip(a, (.25, .5, .75)):
            t = [i / 100 for i in range(401)]
            o.step(t, [5 if v % 1 < s else 0 for v in t], where="post", color=M, lw=1.6)
            o.axhline(5 * s, color=C, ls="--", lw=1)
            o.set_ylim(-.5, 6)
            o.set_yticks([0, 5], ["0", "5 V"])
            o.set_xticks([])
            o.tick_params(labelsize=8)
            o.set_ylabel(f"{int(s * 100)} %", rotation=0, fontsize=9, labelpad=18)

    @obrazek(("17", 1), "Proudová smyčka 4 až 20 mA na příkladu čidla 0 až 100 °C.", 5.0, True)
    def f(fig):
        a = fig.subplots()
        a.plot([0, 100], [4, 20], color=M, lw=2)
        for x, y in ((0, 4), (50, 12), (100, 20)):
            a.plot(x, y, "o", color=C)
            a.annotate(f"{x} °C = {y} mA", (x, y), textcoords="offset points", xytext=(6 if x < 100 else -95, -10 if x < 100 else 2), fontsize=9)
        a.set_ylim(0, 22)
        a.axhspan(0, 3.6, color=C, alpha=.12)
        a.text(50, 1.5, "přerušená smyčka = závada", fontsize=9, color=C, ha="center")
        graf(a, None, None, "teplota [°C]", "proud [mA]")

    @obrazek(("17", 2), "Sběrnice I²C: dva vodiče s rezistory k napájení, každý obvod má svou adresu.", 5.0)
    def f(a):
        cara(a, (1, 3), (15, 3), c=M, w=2.4)
        cara(a, (1, 2.2), (15, 2.2), c=O, w=2.4)
        T(a, .55, 3, "SDA", 9, M)
        T(a, .55, 2.2, "SCL", 9, O)
        for x, c, y in ((2, M, 3), (2.9, O, 2.2)):
            cara(a, (x, y), (x, 4.6), c=c)
            rez(a, x, 3.9, "", w=.8, h=.3, svisle=True)
        cara(a, (2, 4.6), (2.9, 4.6))
        T(a, 4, 4.6, "+3,3 V", 10, C)
        for x, n in ((4.6, "řídicí čip\n(master)"), (8.2, "teploměr\n0x48"), (11.2, "displej\n0x3C"), (14, "hodiny\n0x68")):
            box(a, x, .8, 2.4, 1, n, s=9)
            cara(a, (x - .3, 1.3), (x - .3, 3), c=M)
            cara(a, (x + .3, 1.3), (x + .3, 2.2), c=O)
            bod(a, x - .3, 3, c=M, r=.1)
            bod(a, x + .3, 2.2, c=O, r=.1)
        bod(a, 2, 3, c=M, r=.1)
        bod(a, 2.9, 2.2, c=O, r=.1)


def c18_19():
    @obrazek(("18", 0), "Síť TN-C-S: vodič PEN se v domě rozdělí na PE a N a dál se už nespojuje.", 5.4)
    def f(a):
        box(a, 1.6, 3, 2, 3, "trafo", s=11)
        for y, n, c, x0, x1 in ((4.3, "L1, L2, L3", "#6B3E26", 2.6, 15), (2.6, "PEN", Z, 2.6, 8), (3.1, "N", "#4AA3E0", 8, 15), (1.7, "PE", Z, 8, 15)):
            cara(a, (x0, y), (x1, y), c=c, w=2.4)
            T(a, (x0 + x1) / 2, y + .28, n, 10, c, True)
        cara(a, (8, 3.1), (8, 2.6), c="#4AA3E0", w=2.4)
        cara(a, (8, 2.6), (8, 1.7), c=Z, w=2.4)
        for p, q in (((2.6, 2.6), (8, 2.6)), ((8, 2.6), (8, 1.7)), ((8, 1.7), (15, 1.7))):
            cara(a, p, q, c="#F4D03F", w=2.4, ls=(0, (3, 3)))
        bod(a, 8, 2.6, c=Z, r=.14)
        T(a, 8, 1.2, "bod rozdělení", 9)
        cara(a, (1.6, 1.5), (1.6, 1))
        zem(a, 1.6, 1)
        T(a, 5.3, 4.95, "TN-C", 11, M, True)
        T(a, 11.5, 4.95, "TN-S", 11, M, True)

    @obrazek(("18", 1), "Proudový chránič porovnává proud tam a zpět. Rozdíl odtéká jinudy, třeba tělem, a chránič vypne.", 5.0)
    def f(a):
        box(a, 2, 2.8, 2, 2.6, "zdroj", s=11)
        sipka(a, (3, 3.6), (7, 3.6), c=K, t="I = 2,00 A")
        sipka(a, (7, 2), (3, 2), c=M, t="zpět 1,97 A", dy=-.35)
        a.add_patch(Circle((7.6, 2.8), 1.2, fc="none", ec=O, lw=3))
        T(a, 7.6, 2.8, "RCD\n30 mA", 10, O, True)
        cara(a, (7, 3.6), (12, 3.6))
        cara(a, (7, 2), (12, 2), c=M)
        box(a, 13, 2.8, 2, 2.4, "spotřebič", s=10)
        sipka(a, (11, 3.6), (11, .9), c=C, w=2.2)
        T(a, 11.3, .9, "30 mA přes člověka do země", 10, C, ha="left" if False else "center", va="top")

    @obrazek(("18", 2), "Značky tříd ochrany a význam krytí IP.", 4.6)
    def f(a):
        a.add_patch(Circle((2, 3), .8, fc="white", ec=K, lw=1.8))
        zem(a, 2, 3.45)
        T(a, 2, 1.5, "třída I\nochranný vodič", 9.5)
        a.add_patch(Rectangle((5, 2.2), 1.6, 1.6, fc="white", ec=K, lw=1.8))
        a.add_patch(Rectangle((5.3, 2.5), 1, 1, fc="none", ec=K, lw=1.8))
        T(a, 5.8, 1.5, "třída II\ndvojitá izolace", 9.5)
        a.add_patch(Polygon([(9.5, 2), (10.6, 3.1), (9.5, 4.2), (8.4, 3.1)], fc="white", ec=K, lw=1.8))
        T(a, 9.5, 3.1, "III", 13, b=True)
        T(a, 9.5, 1.3, "třída III\nbezpečné malé napětí", 9.5)
        box(a, 13.4, 3, 4.8, 2.2, "IP 4 4\n1. číslice: tělesa, prach\n2. číslice: voda", s=10)

    @obrazek(("19", 0), "Vypínací charakteristiky: B vypne okamžitě od 3 až 5 násobku, C od 5 až 10 násobku jmenovitého proudu.", 4.6)
    def f(a):
        for i in range(0, 16):
            x = 2 + i * .9
            T(a, x, .5, f"{i}×", 9)
        for y, lo, hi, n, c in ((3.2, 3, 5, "B", M), (1.7, 5, 10, "C", O)):
            a.add_patch(Rectangle((2, y - .45), lo * .9, .9, fc="#E8F5EE", ec=Z))
            a.add_patch(Rectangle((2 + lo * .9, y - .45), (hi - lo) * .9, .9, fc="#FFF3B0", ec=O))
            a.add_patch(Rectangle((2 + hi * .9, y - .45), (15 - hi) * .9, .9, fc="#FBEAE8", ec=C))
            T(a, 1, y, n, 16, c, True)
        T(a, 8, 4.2, "zelená: čeká (tepelná spoušť)   žlutá: může   červená: vypne hned", 9.5)

    @obrazek(("19", 1), "Barvy vodičů a zásuvka při pohledu zepředu (kolík nahoře, fáze vlevo).", 5.0)
    def f(a):
        for y, n, c in ((4, "L: hnědá (dále černá, šedá)", "#6B3E26"), (2.8, "N: světle modrá", "#4AA3E0"), (1.6, "PE: zelenožlutá", "#3AA655")):
            cara(a, (.6, y), (4, y), c=c, w=9)
            if "PE" in n:
                cara(a, (.6, y), (4, y), c="#F4D03F", w=9, ls=(0, (1, 1)))
            T(a, 4.5, y, n, 11, ha="left")
        a.add_patch(Circle((12.6, 2.6), 2, fc="white", ec=K, lw=2))
        for d in (-.75, .75):
            a.add_patch(Circle((12.6 + d, 2.3), .24, fc=K))
        a.add_patch(Circle((12.6, 3.6), .28, fc="#3AA655", ec=K))
        T(a, 11.85, 1.6, "L", 11, b=True)
        T(a, 13.35, 1.6, "N", 11, b=True)
        T(a, 13.45, 3.6, "PE", 10, b=True)

    @obrazek(("19", 2), "Zóny v koupelně kolem vany (pohled z boku).", 5.6)
    def f(a):
        a.add_patch(Rectangle((2, .6), 6, 1.4, fc="#BFE0F5", ec=K))
        a.add_patch(Rectangle((2, 2), 6, 3.2, fc="#FDF0E3", ec=O, ls="--"))
        a.add_patch(Rectangle((8, .6), 2, 4.6, fc="#FFF9D6", ec=O, ls="--"))
        cara(a, (.5, .6), (15.5, .6), w=2)
        T(a, 5, 1.3, "zóna 0 (uvnitř vany)", 10)
        T(a, 5, 3.6, "zóna 1\nnad vanou do 2,25 m", 10)
        T(a, 9, 3.6, "zóna 2\ndalších\n60 cm", 10)
        T(a, 13, 3, "mimo zóny:\nzásuvky jen\ns chráničem 30 mA", 10, M)
