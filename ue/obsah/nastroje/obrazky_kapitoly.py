"""Obrázky ke kapitolám 01 až 09 a společná registrace dalších částí."""
import math


def registruj(g):
    globals().update(g)
    c01()
    c02_05()
    c06_09()
    from obrazky_kapitoly2 import registruj2
    registruj2(g)


def topo(a, uzly, hrany, c="#1F4E79", stred=None):
    for i, j in hrany:
        cara(a, uzly[i], uzly[j], c=c, w=2)
    for i, p in enumerate(uzly):
        if i != stred:
            box(a, p[0], p[1], .9, .65, "PC", s=8)


def kruhem(n, x, y, r, p=90):
    return [(x + r * math.cos(math.radians(p + 360 * i / n)), y + r * math.sin(math.radians(p + 360 * i / n))) for i in range(n)]


def mezi(p, q, z=.27):
    return [(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t) for t in (z, 1 - z)]


def c01():
    @obrazek(("01", 0), "Fyzická topologie říká, kudy vedou kabely. Logická říká, kudy jdou data (Token Ring).")
    def f(a):
        for x, nad in ((4, "Fyzicky hvězda"), (12, "Logicky kruh")):
            p = kruhem(5, x, 2.2, 1.7)
            T(a, x, 4.6, nad, 11, M, True)
            if x < 8:
                topo(a, p + [(x, 2.2)], [(i, 5) for i in range(5)], stred=5)
                box(a, x, 2.2, 1.2, .7, "MAU", O, "#FDF0E3", 10, b=True)
            else:
                for i in range(5):
                    sipka(a, *mezi(p[i], p[(i + 1) % 5]), c=O, w=2)
                topo(a, p, [])

    @obrazek(("01", 1), "Hvězda: všechno jde přes prostřední prvek. Porucha jednoho kabelu odpojí jen jeden počítač.")
    def f(a):
        p = kruhem(6, 8, 2.5, 2.1, 0)
        p = [(8 + (x - 8) * 2.2, y) for x, y in p]
        topo(a, p + [(8, 2.5)], [(i, 6) for i in range(6)], stred=6)
        box(a, 8, 2.5, 1.8, .8, "switch", O, "#FDF0E3", 10, b=True)

    @obrazek(("01", 2), "Sběrnice: jeden společný kabel, na koncích zakončovací odpory (terminátory).", 4.0)
    def f(a):
        cara(a, (1, 2), (15, 2), c=M, w=4)
        for i, x in enumerate((2.5, 5.5, 8.5, 11.5, 14)):
            y = 3.2 if i % 2 == 0 else .8
            cara(a, (x, 2), (x, y), c=M)
            box(a, x, y, 1.1, .7, "PC", s=9)
        for x in (1, 15):
            box(a, x, 2, .6, .9, "R", C, "white", 9)
        T(a, 1.2, 1, "terminátor", 9, C)
        T(a, 14.8, 3.2 - .0, "", 9)

    @obrazek(("01", 3), "Kruh: zprávu si počítače předávají dokola. Druhý kruh slouží jako záloha.")
    def f(a):
        for x, dvojity in ((4, False), (12, True)):
            p = kruhem(5, x, 2.3, 1.8)
            for i in range(5):
                sipka(a, *mezi(p[i], p[(i + 1) % 5]), c=M, w=2)
            if dvojity:
                q = kruhem(5, x, 2.3, 1.25)
                for i in range(5):
                    sipka(a, q[(i + 1) % 5], q[i], c=O, w=1.6)
            topo(a, p, [])
            T(a, x, 4.65, "dvojitý kruh" if dvojity else "jednoduchý kruh", 10, M, True)

    @obrazek(("01", 4), "Strom: kořenový switch, pod ním switche na patrech a pod nimi počítače.")
    def f(a):
        cara(a, (8, 4.3), (4, 2.6), c=M, w=2.5)
        cara(a, (8, 4.3), (12, 2.6), c=M, w=2.5)
        box(a, 8, 4.3, 4.2, .7, "kořenový switch", O, "#FDF0E3", 10, b=True)
        for x, n in ((4, "switch 1. patro"), (12, "switch 2. patro")):
            for d in (-2.2, 0, 2.2):
                cara(a, (x, 2.6), (x + d, .7), c=M)
                box(a, x + d, .7, 1, .65, "PC", s=9)
            box(a, x, 2.6, 3, .7, n, s=10)

    @obrazek(("01", 5), "Full mesh spojuje každého s každým, partial mesh jen tam, kde se to vyplatí.")
    def f(a):
        p = kruhem(5, 4, 2.2, 1.8)
        topo(a, p, [(i, j) for i in range(5) for j in range(i + 1, 5)])
        T(a, 4, 4.65, "full mesh: 5 · 4 / 2 = 10 spojů", 10, M, True)
        p = kruhem(5, 12, 2.2, 1.8)
        topo(a, p, [(0, 1), (1, 2), (2, 3), (3, 4), (4, 0), (0, 2)])
        T(a, 12, 4.65, "partial mesh: 6 spojů", 10, M, True)

    @obrazek(("01", 6), "Zigbee: zpráva doskáče krátkými skoky. Zařízení na baterii spí a nepřeposílá.", 4.0)
    def f(a):
        krok(a, ["čidlo na\nbaterii", "žárovka\n(přeposílá)", "zásuvka\n(přeposílá)", "centrální\njednotka"], 2.4, barvy=[Z, M, M, O])
        T(a, 8, .8, "krátký dosah + více skoků = pokrytý celý dům", 10, M)

    @obrazek(("01", 7), "Srovnání topologií na první pohled.", 4.4)
    def f(a):
        tabulka(a, [["topologie", "kabeláž", "při poruše kabelu", "kde se používá"],
                    ["hvězda", "hodně", "vypadne 1 zařízení", "dnešní sítě LAN"], ["sběrnice", "málo", "rozpadne se síť", "starší sítě, CAN"],
                    ["kruh", "středně", "bez zálohy stojí", "průmysl, páteře"], ["strom", "hodně", "vypadne celá větev", "budovy, školy"],
                    ["mesh", "nejvíc", "jede jinou cestou", "páteřní sítě (částečný)"]], .5, 4.2, (3, 2.6, 4.7, 4.7))


def c02_05():
    @obrazek(("02", 0), "Zapojení konektoru RJ-45 podle T568B (pin 1 až 8).", 4.6)
    def f(a):
        barvy = [("#F39C12", True), ("#F39C12", False), ("#27AE60", True), ("#2E5FD0", False), ("#2E5FD0", True), ("#27AE60", False), ("#8E5B3A", True), ("#8E5B3A", False)]
        jm = ["bílo-\noranžová", "oranžová", "bílo-\nzelená", "modrá", "bílo-\nmodrá", "zelená", "bílo-\nhnědá", "hnědá"]
        for i, ((b, bily), j) in enumerate(zip(barvy, jm)):
            x = 1.3 + i * 1.9
            a.add_patch(Rectangle((x - .45, 1.5), .9, 2.4, fc=b, ec=K, lw=1))
            if bily:
                for k in range(4):
                    a.add_patch(Rectangle((x - .45, 1.75 + k * .6), .9, .28, fc="white", ec="none"))
            T(a, x, 4.25, str(i + 1), 11, b=True)
            T(a, x, .8, j, 9)

    @obrazek(("02", 1), "Optické vlákno drží světlo uvnitř úplným odrazem od rozhraní jádra a pláště.", 4.8)
    def f(a):
        for y, h, n in ((3.3, .25, "jednovidové (jádro asi 9 µm): jedna cesta"), (1.3, .9, "mnohovidové (jádro 50 µm): více cest")):
            a.add_patch(Rectangle((1, y - .75), 14, 1.5, fc="#D6E9F8", ec=M))
            a.add_patch(Rectangle((1, y - h / 2), 14, h, fc="#FFF3B0", ec=O))
            if h < .5:
                sipka(a, (1, y), (15, y), c=C)
            else:
                cara(a, *[(1 + i * 1.4, y + (.4 if i % 2 else -.4)) for i in range(11)], c=C)
                cara(a, *[(1 + i * 2.8, y + (.4 if i % 2 else -.4)) for i in range(6)], c=Z)
            T(a, 8, y + 1.0, n, 9.5, M, True)

    @obrazek(("02", 2), "Switch spojuje zařízení v jedné síti, router spojuje sítě mezi sebou.")
    def f(a):
        box(a, 8, 2.5, 2, .9, "router", O, "#FDF0E3", 11, b=True)
        for x, n in ((3.8, "síť učebny"), (12.2, "síť kanceláře")):
            sipka(a, (x + (1 if x < 8 else -1), 2.5), (8 + (-1 if x < 8 else 1), 2.5), oba=True)
            box(a, x, 2.5, 2, .8, "switch", s=10)
            T(a, x, 4.5, n, 10, M, True)
            for d in (-1.8, 0, 1.8):
                cara(a, (x, 2.5), (x + d, .8), c=M)
                box(a, x + d, .8, 1.1, .65, "PC", s=9)
        sipka(a, (8, 2.95), (8, 4.2), t="", oba=True)
        T(a, 8, 4.55, "internet", 10)

    @obrazek(("03", 0), "Adresa IPv4 má 32 bitů ve čtyřech číslech. Maska říká, která část patří síti.", 4.2)
    def f(a):
        for i, (d, m) in enumerate((("192", "255"), ("168", "255"), ("1", "255"), ("10", "0"))):
            x = 4.4 + i * 3
            f_ = S if m == "255" else "#FDF0E3"
            box(a, x, 3.2, 2.6, .8, d, f=f_, s=13, b=True)
            box(a, x, 2.2, 2.6, .8, m, f=f_, s=11)
            T(a, x, 1.35, format(int(d), "08b"), 9)
        T(a, 1.4, 3.2, "adresa", 10)
        T(a, 1.4, 2.2, "maska /24", 10)
        T(a, 1.4, 1.35, "bity adresy", 10)
        T(a, 7.4, .5, "síťová část", 10, M, True)
        T(a, 13.4, .5, "zařízení", 10, O, True)

    @obrazek(("03", 1), "Síť /24 rozdělená na čtyři podsítě /26 po 64 adresách (62 pro zařízení).", 3.6)
    def f(a):
        for i in range(4):
            x = .4 + i * 3.8
            a.add_patch(Rectangle((x, 1.2), 3.8, 1.3, fc=(S, "#FDF0E3")[i % 2], ec=M, lw=1.4))
            T(a, x + 1.9, 2.1, f".{i * 64} až .{i * 64 + 63}", 11, b=True)
            T(a, x + 1.9, 1.55, f"zařízení .{i * 64 + 1} až .{i * 64 + 62}", 8.5)
        T(a, 8, 3.1, "192.168.1.0/24  →  4 × /26", 11, M, True)
        T(a, 8, .6, "první adresa = adresa sítě, poslední = broadcast", 9.5)

    @obrazek(("03", 2), "Cesta do internetu: DNS přeloží jméno, brána pošle provoz ven a NAT přepíše adresu.", 4.4)
    def f(a):
        krok(a, ["počítač\n192.168.1.10", "router (brána, NAT)\n192.168.1.1", "internet", "webový\nserver"], 1.6, barvy=[M, O, M, Z])
        box(a, 8, 3.7, 4.6, .8, "DNS: jméno → IP adresa", Z, "#E8F5EE")
        sipka(a, (2.2, 2.3), (5.6, 3.6), c=Z, t="")

    @obrazek(("04", 0), "V pásmu 2,4 GHz se nepřekrývají jen kanály 1, 6 a 11.", 4.6)
    def f(a):
        for k in range(1, 14):
            x = 2.4 + (k - 1) * .95
            T(a, x, .5, str(k), 10, b=k in (1, 6, 11))
        cara(a, (.4, 1), (15.6, 1))
        for k, c in ((1, M), (6, O), (11, Z)):
            x = 2.4 + (k - 1) * .95
            p = [(x - 2.3 + i * .1, 1 + 2.8 * math.cos((i * .1 - 2.3) / 2.3 * math.pi / 2) ** .6) for i in range(1, 46)]
            a.add_patch(Polygon([(x - 2.3, 1)] + p + [(x + 2.3, 1)], fc=c, alpha=.25, ec=c, lw=1.5))
            T(a, x, 4.2, f"kanál {k}", 10, c, True)

    @obrazek(("04", 1), "Čím delší heslo, tím víc možností musí útočník vyzkoušet (jen malá písmena).", 5.0, True)
    def f(fig):
        a = fig.subplots()
        d = [4, 6, 8, 10, 12, 14]
        a.bar([str(x) for x in d], [26.0 ** x for x in d], color=M)
        a.set_yscale("log")
        graf(a, None, None, "počet znaků", "počet možností")

    @obrazek(("04", 2), "Falešný přístupový bod se tváří jako pravý. Šifrovaný web (https) chrání obsah po cestě.")
    def f(a):
        box(a, 2, 2.5, 2.4, 1, "tvůj\ntelefon")
        box(a, 8, 4, 4, .9, "pravá Wi-Fi", Z, "#E8F5EE")
        box(a, 8, 1.05, 4, .9, "falešná Wi-Fi\nse stejným názvem", C, "#FBEAE8")
        box(a, 14, 2.5, 2.4, 1, "web")
        sipka(a, (3.2, 2.8), (6, 4), c=Z)
        sipka(a, (10, 4), (12.8, 2.8), c=Z)
        sipka(a, (3.2, 2.2), (6, 1), c=C)
        sipka(a, (10, 1), (12.8, 2.2), c=C)
        T(a, 8, .2, "útočník vidí, kam se připojuješ", 9, C)

    @obrazek(("05", 0), "Pět bezpečnostních pravidel. Po práci se postupuje v opačném pořadí.", 3.6)
    def f(a):
        krok(a, ["1\nvypnout", "2\nzajistit proti\nzapnutí", "3\nověřit, že není\nnapětí", "4\nuzemnit a\nzkratovat", "5\nzakrýt živé\nčásti v okolí"], 2, h=1.9, s=9, barvy=[C, O, O, Z, Z])

    @obrazek(("05", 1), "O následcích rozhoduje velikost proudu, doba a cesta tělem. Nejhorší je cesta přes srdce.", 5.6)
    def f(a):
        for x, n, p, c in ((4, "ruka – ruka přes hrudník", [(-1.7, 3.2), (0, 3.6), (1.7, 3.2)], C),):
            a.add_patch(Circle((x, 4.6), .5, ec=K, fc="white", lw=1.6))
            cara(a, (x, 4.1), (x, 2), w=3)
            cara(a, (x - 1.8, 3.1), (x, 3.75), (x + 1.8, 3.1), w=3)
            cara(a, (x - .9, .8), (x, 2), (x + .9, .8), w=3)
            T(a, x + .3, 2.7, "♥", 17, C)
            cara(a, *[(x + d, y) for d, y in p], c=c, w=4, ls=":")
            T(a, x, .35, n, 10, c, True)
        box(a, 12, 2, 1.8, 1.6, "", K, "white")  # dlaň
        for x in (11.35, 11.8, 12.25, 12.7):
            box(a, x, 3.5, .36, 1.5, "", K, "white")
        a.plot([11.35, 11.35, 11.8, 11.8], [4.0, 2.4, 2.4, 4.0], color=O, lw=4, ls=":", zorder=6)
        T(a, 12, .35, "dva prsty jedné ruky", 10, O, True)

    @obrazek(("05", 2), "Postup u člověka zasaženého proudem.", 5.0)
    def f(a):
        krok(a, ["vypni proud,\nsebe neohrozit", "oslov, zatřes:\nreaguje?", "volej 155\nnebo 112", "nedýchá\nnormálně:\nstlačuj", "AED: zapni\na poslouchej"], 3.3, h=1.7, s=8.5, barvy=[C, M, M, C, Z])
        box(a, 8, 1, 14, 1, "stlačování: střed hrudníku, 5 až 6 cm, 100 až 120 za minutu, 30 : 2", C, "#FBEAE8", 10)


def c06_09():
    @obrazek(("06", 0), "Obvod s ampérmetrem (v sérii) a voltmetrem (paralelně) a graf I = U / R.", 5.2, True)
    def f(fig):
        a, b = fig.subplots(1, 2)
        a.set_xlim(0, 8)
        a.set_ylim(0, 5)
        a.set_aspect("equal")
        a.axis("off")
        smycka(a, 1.2, 1.2, 6, 4)
        zdroj(a, 1.2, 2.6, "U")
        mer(a, 3.4, 4, "A")
        rez(a, 6, 2.6, "R", svisle=True)
        cara(a, (6, 3.6), (4.6, 3.6), (4.6, 1.6), (6, 1.6), c=M)
        mer(a, 4.6, 2.6, "V")
        u = [0, 6, 12, 18, 24]
        for r, c in ((12, C), (24, M), (48, Z)):
            b.plot(u, [x / r for x in u], color=c, label=f"R = {r} Ω")
        b.legend(fontsize=8)
        graf(b, None, None, "U [V]", "I [A]")

    @obrazek(("06", 1), "Odpor vodiče roste s délkou a klesá s průřezem. Proud teče tam i zpátky.", 5.0)
    def f(a):
        for y, d, h, t in ((4.2, 5, .35, "délka l, průřez S:  odpor R"), (3, 10, .35, "dvojnásobná délka:  2 · R"), (1.6, 5, .7, "dvojnásobný průřez:  R / 2")):
            a.add_patch(Rectangle((.6, y - h / 2), d, h, fc="#C97B3C", ec=K))
            T(a, d + 1, y, t, 10, ha="left")
        T(a, 8, .5, "R = ρ · l / S        u kabelu délky d počítej l = 2 · d", 11, M, True)

    @obrazek(("06", 2), "Výkon na stejném odporu roste s druhou mocninou napětí: P = U² / R.", 5.0, True)
    def f(fig):
        a = fig.subplots()
        u = L(46, 230)
        a.plot(u, [x * x / 23 for x in u], color=M, lw=2)
        for x in (115, 230):
            a.plot(x, x * x / 23, "o", color=C)
            a.annotate(f"{x} V → {x * x / 23:.0f} W", (x, x * x / 23), textcoords="offset points", xytext=(-90, 4), fontsize=9)
        graf(a, None, None, "napětí U [V]", "výkon P [W] při R = 23 Ω")

    @obrazek(("07", 0), "Sériové zapojení: stejný proud, napětí se sčítá.", 4.4)
    def f(a):
        smycka(a, 2, 1, 14, 3.4)
        zdroj(a, 2, 2.2, "12 V")
        rez(a, 6, 3.4, "R₁ = 2 Ω")
        rez(a, 11, 3.4, "R₂ = 4 Ω")
        sipka(a, (3, 3.4), (4.2, 3.4), c=C, t="I = 2 A")
        T(a, 6, 2.6, "U₁ = 4 V", 10, M)
        T(a, 11, 2.6, "U₂ = 8 V", 10, M)
        T(a, 8, .4, "R = R₁ + R₂ = 6 Ω        U = U₁ + U₂", 11, M, True)

    @obrazek(("07", 1), "Paralelní zapojení: stejné napětí, proudy se sčítají.", 4.8)
    def f(a):
        cara(a, (10.5, 4), (2, 4), (2, 1.1), (10.5, 1.1))
        zdroj(a, 2, 2.55, "12 V")
        for x, r, i in ((7, "R₁ = 6 Ω", "I₁ = 2 A"), (10.5, "R₂ = 4 Ω", "I₂ = 3 A"), ):
            cara(a, (x, 1.1), (x, 4))
            rez(a, x, 2.55, r, svisle=True)
            T(a, x - .4, 1.6, i, 10, C, ha="right")
            bod(a, x, 4, c=K, r=.1)
            bod(a, x, 1.1, c=K, r=.1)
        sipka(a, (3, 4), (5, 4), c=C, t="I = 5 A")
        T(a, 8, .4, "I = I₁ + I₂        1 / R = 1 / R₁ + 1 / R₂   →   R = 2,4 Ω", 11, M, True)

    @obrazek(("07", 2), "Dělič napětí a zdroj s vnitřním odporem.", 5.2)
    def f(a):
        cara(a, (2.5, 4.4), (2.5, .8))
        rez(a, 2.5, 3.4, "R₁", svisle=True)
        rez(a, 2.5, 1.7, "R₂", svisle=True)
        cara(a, (2.5, 2.55), (4.6, 2.55))
        for y, t in ((4.4, "+U"), (.8, "0 V"), ):
            T(a, 1.6, y, t, 10)
        T(a, 5.4, 2.55, "U₂", 11, M, True)
        T(a, 3.6, .3, "U₂ = U · R₂ / (R₁ + R₂)", 10, M)
        smycka(a, 9.5, 1.3, 14.5, 4.2)
        a.add_patch(Rectangle((8.6, 1.7), 1.9, 2.4, fc="none", ec=O, ls="--", lw=1.4))
        zdroj(a, 9.5, 2.3, "")
        rez(a, 9.5, 3.55, "", w=.8, h=.45, svisle=True)
        T(a, 9.9, 3.55, "Rᵢ", 10, ha="left")
        T(a, 8.95, 2.3, "Uₑ", 10, ha="right")
        rez(a, 14.5, 2.75, "", svisle=True)
        T(a, 14.0, 2.75, "R", 10, ha="right")
        T(a, 11.8, .5, "I = Uₑ / (R + Rᵢ)", 10, M)
        T(a, 9.5, 4.6, "skutečný zdroj", 9, O)

    @obrazek(("08", 0), "Stejné náboje se odpuzují, opačné přitahují.", 4.0)
    def f(a):
        for x, z1, z2, n in ((1.5, "+", "+", "odpuzují se"), (9.5, "+", "−", "přitahují se")):
            for d, z in ((0, z1), (5, z2)):
                a.add_patch(Circle((x + d, 2.2), .55, fc="#FBEAE8" if z == "+" else "#E3EEFB", ec=C if z == "+" else M, lw=1.8))
                T(a, x + d, 2.2, z, 18, C if z == "+" else M, True)
            if z1 == z2:
                sipka(a, (x - .6, 2.2), (x - 1.4, 2.2))
                sipka(a, (x + 5.6, 2.2), (x + 6.2, 2.2))
            else:
                sipka(a, (x + .65, 2.2), (x + 1.8, 2.2))
                sipka(a, (x + 4.35, 2.2), (x + 3.2, 2.2))
            T(a, x + 2.5, .7, n, 11, M, True)

    @obrazek(("08", 1), "Deskový kondenzátor: větší desky a menší mezera znamenají větší kapacitu.", 4.6)
    def f(a):
        for y in (3.2, 1.6):
            a.add_patch(Rectangle((2, y), 6, .3, fc="#9AA8B8", ec=K))
        for i in range(7):
            sipka(a, (2.5 + i * .83, 3.15), (2.5 + i * .83, 1.95), c=O, w=1.1)
        T(a, 5, 3.95, "+Q  (plocha desky S)", 10, C)
        T(a, 5, 1.05, "−Q", 10, M)
        sipka(a, (8.5, 1.9), (8.5, 3.2), oba=True)
        T(a, 8.9, 2.55, "d", 11)
        for y, t in ((3.6, "C = ε · S / d"), (2.6, "Q = C · U"), (1.6, "W = ½ · C · U²")):
            box(a, 12.6, y, 4.4, .8, t, s=12, b=True)

    @obrazek(("08", 2), "Nabíjení kondenzátoru přes odpor: za τ = R · C má asi 63 %, za 5 τ je prakticky nabitý.", 5.2, True)
    def f(fig):
        a = fig.subplots()
        t = L(100, 5)
        a.plot(t, [100 * (1 - math.exp(-x)) for x in t], color=M, lw=2, label="napětí na kondenzátoru")
        a.plot(t, [100 * math.exp(-x) for x in t], color=C, lw=2, label="nabíjecí proud")
        a.plot([1, 1], [0, 63.2], "--", color=K, lw=1)
        a.annotate("63 %", (1, 63.2), textcoords="offset points", xytext=(6, -4), fontsize=9)
        a.legend(fontsize=8, loc="center right")
        graf(a, None, None, "čas v násobcích τ", "%")

    @obrazek(("09", 0), "Články za sebou sčítají napětí, vedle sebe sčítají kapacitu.", 4.4)
    def f(a):
        def clanek(x, y):
            box(a, x, y, 1.9, .8, "3,7 V · 2 Ah", s=8.5)
            a.add_patch(Rectangle((x + .95, y - .15), .15, .3, fc=K))
        for i in range(3):
            clanek(1.6 + i * 2.3, 2.6)
            if i < 2:
                cara(a, (2.65 + i * 2.3, 2.6), (2.95 + i * 2.3, 2.6))
        T(a, 3.9, 1.3, "za sebou: 11,1 V · 2 Ah", 10.5, M, True)
        for i in range(3):
            clanek(12, 3.6 - i)
        for x in (10.6, 13.5):
            cara(a, (x, 3.6), (x, 1.6))
        for i in range(3):
            cara(a, (10.6, 3.6 - i), (11.05, 3.6 - i))
            cara(a, (13.1, 3.6 - i), (13.5, 3.6 - i))
        T(a, 12, .7, "vedle sebe: 3,7 V · 6 Ah", 10.5, M, True)

    @obrazek(("09", 1), "Energie baterie W = U · Q a doba chodu t = W / P (bez ztrát).", 5.0, True)
    def f(fig):
        a = fig.subplots()
        p = [5, 10, 20, 40, 60]
        a.bar([f"{x} W" for x in p], [120 / x for x in p], color=M)
        for i, x in enumerate(p):
            a.text(i, 120 / x + .4, f"{120 / x:g} h", ha="center", fontsize=9)
        a.set_ylim(0, 27)
        graf(a, None, None, "příkon spotřebiče", "hodiny", "Baterie 12 V, 10 Ah = 120 Wh")

    @obrazek(("09", 2), "Nabíjení lithiového článku: nejdřív stálým proudem, potom stálým napětím.", 5.2, True)
    def f(fig):
        a = fig.subplots()
        t = L(100, 3)
        a.plot(t, [min(4.2, 3.4 + .8 * x ** .7) for x in t], color=M, lw=2)
        b = a.twinx()
        b.plot(t, [1 if x <= 1 else math.exp(-(x - 1) * 1.8) for x in t], color=C, lw=2)
        a.set_ylim(3, 4.4)
        b.set_ylim(0, 1.3)
        a.axvline(1, color=K, ls="--", lw=1)
        a.set_title("napětí [V] a proud", fontsize=9, color=M)
        b.set_ylabel("proud (poměrně)", color=C, fontsize=9)
        a.text(.5, 3.1, "stálý proud", ha="center", fontsize=9)
        a.text(2.1, 3.65, "stálé napětí 4,2 V", ha="center", fontsize=9)
        a.set_xlabel("čas", fontsize=9)
        a.set_xticks([])
        a.tick_params(labelsize=8)
        b.tick_params(labelsize=8)
