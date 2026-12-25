"""Obrázky ke kapitolám 20 až 29."""
import math


def registruj3(g):
    globals().update(g)
    c20_23()
    c24_26()
    c27_29()


def c20_23():
    @obrazek(("20", 0), "Úbytek napětí: část napětí zůstane na vodičích a spotřebič dostane méně.", 4.6)
    def f(a):
        zdroj(a, 2, 2.3, "230 V", st=True)
        cara(a, (2, 2.75), (2, 3.6), (13, 3.6), (13, 1), (2, 1), (2, 1.85))
        rez(a, 7, 3.6, "odpor žíly tam")
        rez(a, 7, 1, "odpor žíly zpět", pod=True)
        a.add_patch(Rectangle((12.2, 1.6), 1.6, 1.4, fc=S, ec=K, lw=1.6, zorder=2))
        T(a, 13, 2.3, "zátěž", 10, zorder=4)
        T(a, 7, 2.3, "ΔU = 2 · ρ · l · I / S", 12, M, True)

    @obrazek(("20", 1), "Stejná délka a proud: čím větší průřez, tím menší úbytek (měď, 30 m, 16 A).", 5.0, True)
    def f(fig):
        a = fig.subplots()
        s = [1.5, 2.5, 4, 6, 10]
        du = [2 * .0178 * 30 * 16 / v for v in s]
        a.bar([f"{v:g} mm²".replace(".", ",") for v in s], du, color=M)
        for i, v in enumerate(du):
            a.text(i, v + .2, f"{v:.1f} V".replace(".", ","), ha="center", fontsize=9)
        a.set_ylim(0, 13)
        graf(a, None, None, "průřez žíly", "úbytek [V]")

    @obrazek(("20", 2), "Ochranná pásma se měří vodorovně od krajního vodiče na obě strany.", 5.2)
    def f(a):
        cara(a, (.3, 1.6), (15.7, 1.6), w=2)
        cara(a, (4, 1.6), (4, 4.2), w=3)
        cara(a, (3, 4), (5, 4), w=2)
        for x in (3, 5):
            bod(a, x, 4, c=C, r=.13)
        for x0, x1 in ((3, .5), (5, 7.5)):
            sipka(a, (x0, 3.4), (x1, 3.4), c=O, oba=True, t="7 m")
        T(a, 4, 4.7, "holé vodiče 1 až 35 kV", 10, M, True)
        bod(a, 12, .8, c=C, r=.2)
        for x1 in (10.5, 13.5):
            sipka(a, (12, 1.2), (x1, 1.2), c=O)
        T(a, 12, 2, "1 m  |  1 m", 10, O)
        T(a, 12, .2, "kabel v zemi do 110 kV", 10, M, True)

    @obrazek(("21", 0), "Hromosvod: jímač, svod a uzemnění. Metoda valící se koule ukáže chráněný prostor.", 5.8)
    def f(a):
        cara(a, (.3, .9), (15.7, .9), w=2)
        a.add_patch(Rectangle((2, .9), 4, 2.4, fc=S, ec=K))
        a.add_patch(Polygon([(2, 3.3), (4, 4.3), (6, 3.3)], fc="#E9D3C4", ec=K))
        cara(a, (4, 4.3), (4, 5.3), c=C, w=2.5)
        cara(a, (4, 4.3), (6, 3.3), (6.15, 3.2), (6.15, .4), (2, .4), c=C, w=2.2)
        T(a, 4.3, 5.3, "jímač", 10, C, ha="left")
        T(a, 6.4, 2.2, "svod", 10, C, ha="left")
        T(a, 6.4, .35, "uzemnění", 10, C, ha="left")
        a.add_patch(Rectangle((11.3, .9), .3, 1.8, fc="#999", ec=K))
        a.add_patch(Circle((13.68, 3.0), 2.1, fc="none", ec=O, lw=2))  # dotýká se země a vrcholu tyče
        bod(a, 11.6, 2.7, c=O, r=.09)
        T(a, 10.4, 1.5, "chráněný\nprostor", 8.5, Z)
        T(a, 13.68, 3.0, "valící se\nkoule", 10, O)
        T(a, 11.0, 2.8, "tyč", 10)

    @obrazek(("21", 1), "Stupně přepěťové ochrany od hrubé po jemnou.", 4.0)
    def f(a):
        krok(a, ["přívod\ndo domu", "typ 1\nhlavní rozvaděč\n(asi 4 kV)", "typ 2\nrozvaděč\n(asi 2,5 kV)", "typ 3\nu přístroje\n(asi 1,5 kV)", "elektronika"], 2.2, h=1.8, s=9, barvy=[C, O, O, Z, M])

    @obrazek(("21", 2), "Blesk a hrom: tři vteřiny mezi nimi znamenají asi kilometr.", 3.8)
    def f(a):
        cara(a, (2.4, 3.5), (1.6, 2.2), (2.3, 2.3), (1.5, .8), c=O, w=3)
        sipka(a, (3.2, 2), (11.5, 2), c=M, t="zvuk urazí asi 340 m za sekundu")
        box(a, 13.6, 2, 3.4, 1.6, "9 s po blesku\n= asi 3 km\nschovej se", s=11)

    @obrazek(("22", 0), "Chytrá instalace: snímače hlásí, centrála rozhodne, akční členy vykonají.", 4.6)
    def f(a):
        for x, t, n, c in ((2.6, "snímače", "pohyb PIR\nteploměr\nkontakt okna", Z), (8, "řízení", "podmínky,\nscény,\npriority", O), (13.4, "akční členy", "relé, stykač\nstmívač\nventil topení", M)):
            box(a, x, 2.1, 4, 2.6, n, c, s=10)
            T(a, x, 3.9, t, 11, c, True)
        sipka(a, (4.65, 2.1), (5.95, 2.1))
        sipka(a, (10.05, 2.1), (11.35, 2.1))

    @obrazek(("22", 1), "Sběrnice KNX: přístroje sdílejí dvoužilový kabel a posílají si zprávy.", 4.4)
    def f(a):
        cara(a, (1, 2), (15, 2), c=Z, w=3)
        for i, (x, n) in enumerate(((2, "napájecí\nzdroj"), (5.5, "tlačítko"), (9, "čidlo"), (12.5, "spínací\nakční člen"))):
            y = 3.4 if i % 2 == 0 else .7
            cara(a, (x, 2), (x, y), c=Z, w=2)
            box(a, x, y, 2.6, .9, n, s=9.5)
        sipka(a, (9.6, 2.4), (15, 2.4), c=O, t="telegram: „rozsviť 1/1/3“")

    @obrazek(("22", 2), "Zabezpečení chytré domácnosti ve vrstvách.", 3.8)
    def f(a):
        krok(a, ["změnit heslo\nz výroby", "aktualizovat\nfirmware", "oddělená síť\npro zařízení", "důležité funkce\njdou i ručně"], 2, h=1.6, barvy=[C, O, M, Z])

    @obrazek(("23", 0), "Transformátor: U₁ / U₂ = N₁ / N₂ = I₂ / I₁.", 4.8)
    def f(a):
        a.add_patch(Rectangle((5, .7), 6, 3.6, fc="#C8CDD3", ec=K, lw=1.5))
        a.add_patch(Rectangle((6, 1.5), 4, 2, fc="white", ec=K, lw=1.5))
        for i in range(8):
            cara(a, (4.7, 1.4 + i * .3), (6.3, 1.55 + i * .3), c=C, w=2)
        for i in range(4):
            cara(a, (9.7, 1.8 + i * .4), (11.3, 1.95 + i * .4), c=M, w=2.6)
        T(a, 2.6, 3, "primární\nN₁ = 1000 z\nU₁ = 230 V", 10.5, C)
        T(a, 13.4, 3, "sekundární\nN₂ = 100 z\nU₂ = 23 V", 10.5, M)
        sipka(a, (6.6, 3.9), (9.4, 3.9), c=O, w=2.4)
        T(a, 8, 2.5, "magnetický tok Φ\nteče jádrem", 9, O, True)

    @obrazek(("23", 1), "Ztráty v transformátoru: v železe stálé, ve vinutí rostou s druhou mocninou proudu.", 5.0, True)
    def f(fig):
        a = fig.subplots()
        x = L(50, 120)
        a.plot(x, [1 for _ in x], color=M, lw=2, label="ztráty naprázdno (železo)")
        a.plot(x, [5 * (v / 100) ** 2 for v in x], color=C, lw=2, label="ztráty nakrátko (vinutí)")
        a.legend(fontsize=8)
        a.set_yticks([])
        graf(a, None, None, "zatížení [%]", "ztráty (příklad)")

    @obrazek(("23", 2), "Cesta elektřiny od elektrárny do zásuvky.", 3.8)
    def f(a):
        krok(a, ["elektrárna\n~ 6 až 20 kV", "přenos\n400 a\n220 kV", "distribuce\n110 kV", "vedení\n22 kV", "trafostanice\n→ 400/230 V", "zásuvka"], 2.2, h=2, s=8.5, barvy=[Z, C, C, O, O, M])


def c24_26():
    @obrazek(("24", 0), "Otáčky pole a skluz: n_s = 60 · f / p, rotor se točí o něco pomaleji.", 4.8)
    def f(a):
        a.add_patch(Circle((3, 2.4), 2, fc=S, ec=K, lw=2))
        a.add_patch(Circle((3, 2.4), 1.15, fc="#D0D4DA", ec=K, lw=1.5))
        for u, n in ((90, "U"), (210, "V"), (330, "W")):
            T(a, 3 + 1.57 * math.cos(math.radians(u)), 2.4 + 1.57 * math.sin(math.radians(u)), n, 12, C, True)
        a.add_patch(Arc((3, 2.4), 1.4, 1.4, theta1=20, theta2=300, color=M, lw=2))
        sipka(a, (3.3, 1.77), (3.55, 1.97), c=M)
        tabulka(a, [["pólové dvojice p", "otáčky pole při 50 Hz", "typický rotor"], ["1", "3000 ot/min", "asi 2850"], ["2", "1500 ot/min", "asi 1430"], ["3", "1000 ot/min", "asi 950"]], 5.6, 3.9, (3.6, 4.1, 2.6), h=.7, s=9)

    @obrazek(("24", 1), "Samodržné zapojení: STOP rozpíná, START spíná a kontakt stykače KM ho drží.", 5.2)
    def f(a):
        cara(a, (1, 3.2), (14, 3.2))
        T(a, .6, 3.2, "L", 11, C, True)
        T(a, 14.5, 3.2, "N", 11, M, True)
        a.add_patch(Rectangle((2.5, 3.05), 1, .3, fc="white", ec="none", zorder=2))
        cara(a, (2.5, 3.2), (2.5, 3.55))  # rozpínací kontakt
        cara(a, (3.5, 3.2), (2.4, 3.55), w=2)
        for x, y in ((3, 3.4), (6.5, 3.45)):  # tlačítkové ovládání
            cara(a, (x, y), (x, 3.85), ls="--", w=1.2)
            cara(a, (x - .25, 3.75), (x - .25, 3.9), (x + .25, 3.9), (x + .25, 3.75), w=1.4)
        spinac(a, 6.5, 3.2, "")
        T(a, 3, 4.3, "S0 STOP", 10)
        T(a, 6.5, 4.3, "S1 START", 10)
        cara(a, (5, 3.2), (5, 1.6), (8, 1.6), (8, 3.2))
        spinac(a, 6.5, 1.6, "kontakt KM")
        a.add_patch(Rectangle((10.4, 2.8), 1.2, .8, fc="white", ec=K, lw=1.6, zorder=2))
        T(a, 11, 4, "cívka KM", 10)
        T(a, 10.1, 3.45, "A1", 9)
        T(a, 11.9, 3.45, "A2", 9)

    @obrazek(("24", 2), "PLC čte vstupy, spočítá program a zapíše výstupy, pořád dokola.", 4.0)
    def f(a):
        krok(a, ["vstupy:\ntlačítka, čidla", "program:\nAND, OR, NOT,\nčasovače", "výstupy:\nstykače, kontrolky"], 2.6, 1.5, 14.5, h=1.5, s=10, barvy=[Z, O, M])
        cara(a, (12.4, 1.85), (12.4, .8), (3.6, .8), c=M)
        sipka(a, (3.6, .8), (3.6, 1.85), c=M)
        T(a, 8, .4, "jeden cyklus trvá milisekundy", 9.5)

    @obrazek(("25", 0), "Střídač skládá z pulzů proměnné šířky napětí, které motor vnímá jako sinusové.", 5.0, True)
    def f(fig):
        a = fig.subplots()
        t = [i / 4000 for i in range(4001)]
        tri = lambda v: 4 * abs((v * 21) % 1 - .5) - 1
        a.plot(t, [1 if .9 * math.sin(2 * math.pi * v) > tri(v) else -1 for v in t], color=M, lw=.9, label="pulzy")
        a.plot(t, [.9 * math.sin(2 * math.pi * v) for v in t], color=C, lw=2.2, label="střední hodnota")
        a.legend(fontsize=8, loc="upper right")
        a.set_ylim(-1.2, 1.7)
        a.set_xticks([])
        a.set_yticks([])
        graf(a, None, None, "čas", "napětí")

    @obrazek(("25", 1), "Stejnosměrný motor: U = Uᵢ + R · I. Protinapětí roste s otáčkami, proud klesá.", 5.0, True)
    def f(fig):
        a = fig.subplots()
        n = L(50, 100)
        a.plot(n, [600 - 5.4 * v for v in n], color=M, lw=2, label="protinapětí zbývá na odpor")
        a.clear()
        a.plot(n, [5.4 * v for v in n], color=M, lw=2, label="protinapětí Uᵢ")
        a.plot(n, [600 - 5.4 * v for v in n], color=C, lw=2, label="úbytek R · I")
        a.axhline(600, color=K, ls="--", lw=1, label="napětí zdroje U")
        a.set_ylim(0, 800)
        a.legend(fontsize=8, ncol=3, loc="upper center")
        a.set_yticks([0, 600], ["0", "U"])
        graf(a, None, None, "otáčky [%]", "")

    @obrazek(("25", 2), "Proud jde z troleje přes vůz a vrací se kolejí. Při brzdění se energie vrací do sítě.", 5.4)
    def f(a):
        cara(a, (.5, 4.6), (15.5, 4.6), c=K, w=2)
        cara(a, (.5, 1), (15.5, 1), c="#666", w=4)
        box(a, 1.6, 2.8, 2, 1.4, "měnírna\n600 V DC", s=9.5)
        cara(a, (1.6, 3.5), (1.6, 4.6), c=C)
        cara(a, (1.6, 2.1), (1.6, 1), c=M)
        box(a, 9, 2.3, 5.4, 1.8, "tramvaj (motor)", s=11)
        cara(a, (9, 3.2), (8.4, 3.9), (9.4, 4.55))
        for x in (7.3, 10.7):
            a.add_patch(Circle((x, 1.35), .32, fc="white", ec=K, lw=1.8))
        sipka(a, (3, 4.95), (6.5, 4.95), c=C, t="odběr", dy=.22)
        sipka(a, (6.5, .5), (3, .5), c=M, t="zpět kolejí", dy=-.3)
        sipka(a, (14.8, 3.8), (11.9, 3.8), c=Z, t="rekuperace", dy=-.35)

    @obrazek(("26", 0), "Články v sérii sčítají napětí. Přemosťovací dioda obejde zastíněnou část.", 4.8)
    def f(a):
        for i in range(3):
            x = 2.5 + i * 4.5
            a.add_patch(Rectangle((x - 1.6, 1.2), 3.2, 1.8, fc="#22406B" if i != 1 else "#8D98A8", ec=K))
            for k in range(1, 4):
                cara(a, (x - 1.6 + k * .8, 1.2), (x - 1.6 + k * .8, 3), c="white", w=1)
            cara(a, (x - 1.6, 3), (x - 1.6, 3.8), (x + 1.6, 3.8), (x + 1.6, 3))
            dioda(a, x, 3.8, 0)
            if i < 2:
                cara(a, (x + 1.6, 2.1), (x + 2.9, 2.1), c=C, w=2.4)
        T(a, 7, .6, "stín", 11, M, True)
        sipka(a, (6.0, 4.35), (8.0, 4.35), c=C, w=2)
        sipka(a, (13.6, 1.8), (15.6, 1.8), c=C, w=2.4, t="proud", dy=-.35)
        cara(a, (11.5 + 1.6, 2.1), (13.6, 2.1), c=C, w=2.4)
        cara(a, (.3, 2.1), (.9, 2.1), c=C, w=2.4)
        T(a, .45, 2.5, "−", 13, b=True)
        T(a, 13.9, 2.5, "+", 13, b=True)
        T(a, 11, 4.6, "proud obejde stín diodou", 10, M)

    @obrazek(("26", 1), "Výroba během dne podle orientace panelů (schematicky).", 5.0, True)
    def f(fig):
        a = fig.subplots()
        h = [5 + i * .1 for i in range(161)]
        for s, k, c, n in ((13, 1, M, "jih"), (10.5, .78, O, "východ"), (15.5, .78, Z, "západ")):
            a.plot(h, [k * math.exp(-((v - s) / 3) ** 2) for v in h], color=c, lw=2, label=n)
        a.legend(fontsize=8)
        a.set_yticks([])
        a.set_xticks(range(6, 22, 3))
        graf(a, None, None, "hodina (letní čas)", "výkon")

    @obrazek(("26", 2), "Pozor: panely na světle dodávají napětí i po vypnutí jističe v domě.", 3.8)
    def f(a):
        krok(a, ["panely\nstovky V DC\n(pod napětím)", "DC odpojovač", "střídač", "jistič AC", "dům a síť\n230 V AC"], 2.2, h=1.8, s=9.5, barvy=[C, O, M, M, Z])


def c27_29():
    @obrazek(("27", 0), "Střídavé nabíjení usměrňuje nabíječka v autě, rychlé stejnosměrné jde přímo do baterie.", 5.0)
    def f(a):
        for y, s, c, n in ((3.6, "stanice AC\n(Typ 2)", M, "palubní nabíječka\nv autě: AC → DC"), (1.2, "stanice DC\n(CCS)", C, "")):
            box(a, 2, y, 2.8, 1.2, s, c, s=10)
            if n:
                sipka(a, (3.4, y), (6.6, y), c=c, t="AC")
                box(a, 8.6, y, 4, 1.2, n, c, s=10)
                sipka(a, (10.6, y), (12.8, 2.7), c=c, t="DC")
            else:
                sipka(a, (3.4, y), (12.8, 2.1), c=c, t="")
                T(a, 8, 1.9, "DC, velký výkon", 10, C)
        box(a, 14.2, 2.4, 2.6, 2, "baterie", Z, "#E8F5EE", 11)

    @obrazek(("27", 1), "Doba nabití 40 kWh při různém výkonu (bez ztrát).", 5.0, True)
    def f(fig):
        a = fig.subplots()
        p = [2.3, 3.7, 11, 22, 50]
        t = [40 / v for v in p]
        a.barh([f"{v:g} kW".replace(".", ",") for v in p], t, color=M)
        for i, v in enumerate(t):
            a.text(v + .2, i, f"{v:.1f} h".replace(".", ","), va="center", fontsize=9)
        a.set_xlim(0, 20)
        a.invert_yaxis()
        graf(a, None, None, "hodiny", "")

    @obrazek(("27", 2), "Řízení zátěže: nabíjení ubere, když dům spotřebovává hodně.", 5.0, True)
    def f(fig):
        a = fig.subplots()
        h = list(range(25))
        dum = [2, 2, 2, 2, 2, 3, 6, 8, 5, 4, 4, 6, 7, 5, 4, 4, 6, 10, 13, 12, 9, 6, 4, 3, 2]
        nab = [min(11, 15 - d) for d in dum]
        a.stackplot(h, dum, nab, labels=["dům", "nabíjení auta"], colors=["#8FA3B8", M], step="mid")
        a.axhline(15, color=C, ls="--", lw=1.5, label="mez jističe (příklad)")
        a.set_ylim(0, 21)
        a.legend(fontsize=8, ncol=3, loc="upper center")
        graf(a, None, None, "hodina", "příkon [kW]")

    @obrazek(("28", 0), "Online UPS (dvojí přeměna): výstup jde pořád přes střídač, při výpadku se nepřepíná.", 4.6)
    def f(a):
        krok(a, ["síť", "usměrňovač", "stejnosměrná\nsběrnice", "střídač", "spotřebič"], 3.4, h=1.2, barvy=[M, O, Z, O, M])
        box(a, 8, 1, 2.8, 1, "baterie", Z, "#E8F5EE", 11)
        sipka(a, (8, 1.55), (8, 2.75), c=Z, oba=True)

    @obrazek(("28", 1), "Při výpadku: baterie drží hned, agregát naběhne za chvíli a převezme zátěž.", 4.8, True)
    def f(fig):
        a = fig.subplots()
        for y, x0, x1, c, n in ((3, 0, 2, M, "síť"), (2, 2, 3.5, Z, "UPS z baterie"), (1, 3.5, 8, O, "dieselagregát"), (3, 8, 10, M, "síť")):
            a.barh(y, x1 - x0, left=x0, color=c, height=.6)
            a.text((x0 + x1) / 2, y + .5, n, ha="center", fontsize=9)
        for x, n in ((2, "výpadek"), (8, "síť se vrátila")):
            a.axvline(x, color=C, ls="--", lw=1)
            a.text(x + .1, 3.95, n, ha="left", fontsize=8, color=C)
        a.set_ylim(.4, 4.3)
        a.set_yticks([])
        a.set_xticks([])
        graf(a, None, None, "čas (schematicky)", "")

    @obrazek(("28", 2), "Zdravotnická IT soustava: oddělovací transformátor a hlídač izolačního stavu.", 5.0)
    def f(a):
        box(a, 2, 3, 2.4, 1.6, "síť TN", s=11)
        for x in (5.6, 6.6):
            a.add_patch(Circle((x, 3), .8, fc="none", ec=K, lw=1.8))
        T(a, 6.1, 1.7, "oddělovací\ntransformátor", 9.5)
        sipka(a, (3.2, 3), (4.8, 3))
        cara(a, (7.4, 3.4), (12.5, 3.4))
        cara(a, (7.4, 2.6), (12.5, 2.6))
        box(a, 13.9, 3, 2.8, 1.6, "přístroje\nna sále", Z, "#E8F5EE", 10)
        T(a, 10, 3.9, "žádný vodič není spojen se zemí", 9.5, M)
        cara(a, (9, 2.6), (9, 1.6))
        box(a, 9, 1.2, 2.8, .8, "hlídač izolace", C, "#FBEAE8", 9.5)
        cara(a, (9, .8), (9, .7))
        zem(a, 9, .7)

    @obrazek(("29", 0), "Osvětlenost klesá s druhou mocninou vzdálenosti (bodový zdroj).", 4.8)
    def f(a):
        a.add_patch(Circle((1.2, 2.4), .4, fc="#FFF3B0", ec=O, lw=2))
        for i, (x, h, lx) in enumerate(((5, 1, "100 lx"), (9, 2, "25 lx"), (13, 3, "11 lx")), 1):
            a.add_patch(Rectangle((x - .12, 2.4 - h / 2), .24, h, fc=M, alpha=1 - i * .22))
            T(a, x, .4, f"{i} m: {lx}", 11, M, True)
            T(a, x, 2.4 + h / 2 + .35, f"plocha {i * i}×", 9)
        cara(a, (1.6, 2.5), (13, 3.9), c=O, w=1)
        cara(a, (1.6, 2.3), (13, .9), c=O, w=1)

    @obrazek(("29", 1), "Fázové stmívání: stmívač pustí jen část každé půlvlny.", 4.8, True)
    def f(fig):
        a, b = fig.subplots(1, 2)
        x = L(400, 720)
        for o, al, n in ((a, 45, "více světla"), (b, 120, "méně světla")):
            o.plot(x, [math.sin(math.radians(v)) for v in x], color="#AAA", ls="--", lw=1)
            o.plot(x, [math.sin(math.radians(v)) if v % 180 >= al else 0 for v in x], color=M, lw=2)
            o.set_xticks([])
            o.set_yticks([0])
            graf(o, None, None, "čas", "", n)

    @obrazek(("29", 2), "Vzorce, které se v opakování hodí nejčastěji.", 4.4)
    def f(a):
        for i, (n, v) in enumerate((("Ohmův zákon", "I = U / R"), ("Výkon", "P = U · I"), ("Energie", "W = P · t"), ("Sériově", "R = R₁ + R₂"), ("Tři fáze", "P = √3·U·I·cos φ"), ("Kondenzátor", "τ = R · C"))):
            x, y = 2.9 + (i % 3) * 5.1, 3.2 - (i // 3) * 2
            box(a, x, y, 4.6, 1.5, "")
            T(a, x, y + .38, n, 9.5, M)
            T(a, x, y - .25, v, 12.5, b=True)
