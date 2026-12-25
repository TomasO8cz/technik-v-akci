"""Svislé dopravní značky: kde stojí a kam jsou natočené. Vyrobí znacky.json ze sit.json a OSM.

    python znacky.py                        # po silnice.py
    python znacky.py --pbf Brno.osm.pbf

Skutečné značky jsou v otevřených datech skoro jen na hranici města. Ostatní se odvozují z toho,
co o ulicích známe (přednosti, jednosměrky, zóny, zákazy odbočení, přechody), a mají to u sebe napsané.
"""
import argparse
import collections
import json
import math
import time

import numpy as np
import osmium
import shapely
from shapely.geometry import LineString, Point

from koleje import mestske_casti
from spolecne import HERE, Prekazky, jtsk, pbf, ue, unit, uloz_json

# poloměr sloučení na jeden sloupek a pořadí desek shora
SLOUCIT_CM, SPODEK_CM = 400, 220
PORADI = ["P2", "P4", "P6", "B2", "IP4b", "C1"]
VYSKA_CM = {"P2": 71, "P4": 79, "P6": 70, "IP": 75, "IP4b": 60, "IP10a": 75, "IZ4a": 50, "IZ4b": 50, "IZ5": 75, "IZ8": 100,
            "A": 79, "B": 70, "C": 70}
RANK = {"motorway": 7, "trunk": 6, "primary": 5, "secondary": 4, "tertiary": 3, "unclassified": 2,
        "residential": 2, "living_street": 1, "service": 0}
ZAKAZY = {"no_left_turn": "B24b", "no_right_turn": "B24a", "only_straight_on": "C2a", "only_right_turn": "C2b",
          "only_left_turn": "C2c", "no_straight_on": "C2f"}


def vyska(kod):
    for k in (kod.split("_")[0], kod.split("_")[0].rstrip("ab"), kod.rstrip("0123456789ab_")[:2], kod[0]):
        if k in VYSKA_CM:
            return VYSKA_CM[k]
    return 70


class Usek:
    def __init__(self, u):
        self.u = u
        self.b = np.array(u["body"], float).reshape(-1, 2)
        seg = np.hypot(*np.diff(self.b, axis=0).T)
        self.s = np.concatenate([[0], np.cumsum(seg)])
        self.L = float(self.s[-1])

    def bod(self, s):
        s = min(max(s, 0.0), self.L)
        return np.array([np.interp(s, self.s, self.b[:, 0]), np.interp(s, self.s, self.b[:, 1])])

    def misto(self, r, od_zacatku):
        """Bod a směr jízdy `od_zacatku` cm od začátku stavu (r = 1 jede se od b k a)."""
        s = self.L - od_zacatku if r else od_zacatku
        h = unit(self.bod(s + 100) - self.bod(s - 100))
        return self.bod(s), -h if r else h


def natoceni(v):
    return round(math.degrees(math.atan2(v[1], v[0])), 1)


class Znacky:
    def __init__(self, prekazky):
        self.vse = []
        self.prekazky = prekazky
        self.vypusteno = 0

    def pridej(self, usek, r, od_zacatku, kod, zdroj, strana=1, celem_vzad=True, odsazeni=70):
        """Sloupek vedle vozovky. strana 1 = vpravo po směru jízdy; celem_vzad = čelem k přijíždějícím."""
        def misto(bok, dozadu, ven):
            p, h = usek.misto(r, od_zacatku - dozadu)
            vpravo = np.array([-h[1], h[0]])
            return p + vpravo * bok * (usek.u["sirka"] / 2 + odsazeni + ven), h

        # nejdřív na správné straně; druhá strana jen pro značky, které z dat plynou
        strany = (strana,) if zdroj == "odhad" else (strana, -strana)
        for bok, dozadu, ven in ((b, d, v) for b in strany for d in (0, 150, 300, 500, 800, 1200)
                                 for v in (0, 60, 130, 220, 340, 500) if d <= max(od_zacatku, 0)):
            bod, h = misto(bok, dozadu, ven)
            if self.prekazky.volno(bod):
                break
        else:                                                   # není kam: odhadnutou značku radši vynechat
            if zdroj == "odhad":
                self.vypusteno += 1
                return
            bod, h = misto(strana, 0, 0)
        self.vse.append({"bod": bod, "yaw": natoceni(-h if celem_vzad else h), "kod": kod, "zdroj": zdroj})

    def sloupky(self):
        hotove, mrizka = [], collections.defaultdict(list)
        for z in self.vse:
            klic = (int(z["bod"][0] // SLOUCIT_CM), int(z["bod"][1] // SLOUCIT_CM))
            nasel = None
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for s in mrizka.get((klic[0] + dx, klic[1] + dy), []):
                        if math.dist(s["bod"], z["bod"]) < SLOUCIT_CM and abs((s["yaw"] - z["yaw"] + 180) % 360 - 180) < 25:
                            nasel = s
            if nasel:
                if z["kod"] not in nasel["kody"] and len(nasel["kody"]) < 3:
                    nasel["kody"].append(z["kod"])
                if z["zdroj"] == "osm":
                    nasel["zdroj"] = "osm"
                continue
            s = {"bod": z["bod"], "yaw": z["yaw"], "kody": [z["kod"]], "zdroj": z["zdroj"]}
            mrizka[klic].append(s)
            hotove.append(s)
        out = []
        for s in hotove:
            kody = sorted(s["kody"], key=lambda k: PORADI.index(k) if k in PORADI else len(PORADI))
            z, desky = SPODEK_CM, []
            for kod in reversed(kody):
                h = vyska(kod)
                desky.append({"kod": kod, "z": int(z + h / 2)})
                z += h + 4
            out.append({"x": int(round(s["bod"][0])), "y": int(round(s["bod"][1])), "yaw": s["yaw"],
                        "desky": desky[::-1], "zdroj": s["zdroj"]})
        return out


def odvod(d, z):
    U = [Usek(u) for u in d["useky"]]
    u_uzlu = collections.defaultdict(list)                     # uzel -> [(úsek, konec)]
    for i, u in enumerate(d["useky"]):
        u_uzlu[u["a"]].append((i, 0))
        u_uzlu[u["b"]].append((i, 1))
    stavy = [(i, r) for i, u in enumerate(d["useky"]) for r, k in ((0, "dal_b"), (1, "dal_a")) if k in u]
    pred = collections.defaultdict(list)                       # stav -> [(předchozí stav, typ odbočení)]
    for i, r in stavy:
        for j, q, typ, _p in d["useky"][i]["dal_a" if r else "dal_b"]:
            pred[(j, q)].append(((i, r), typ))

    def rizeni(i, r):
        return d["useky"][i]["rizeni_a" if r else "rizeni_b"]

    def uzel_konce(i, r):
        return d["useky"][i]["a" if r else "b"]

    # přednosti
    podrizene = collections.defaultdict(list)                  # uzel -> stavy, které tam dávají přednost
    for i, r in stavy:
        t = rizeni(i, r)["typ"]
        if t in ("dej", "stop") and U[i].u["trida"] != "service" and U[i].L > 1500:
            podrizene[uzel_konce(i, r)].append((i, r))
    for i, r in stavy:
        u, ri = U[i], rizeni(i, r)
        t, stop, L = ri["typ"], ri["stop"], U[i].L
        if u.u["trida"] == "service" or u.u.get("tunel"):
            continue
        node = uzel_konce(i, r)
        kruh = any(d["useky"][j].get("kruhac") for j, _c in u_uzlu[node])
        if t in ("dej", "stop") and L > 1500:
            kde = L - min(stop + 120, L * 0.8)
            z.pridej(u, r, kde, "P6" if t == "stop" else "P4", "odhad")
            if kruh and not u.u.get("kruhac"):
                z.pridej(u, r, kde, "C1", "odhad")
        elif t == "hlavni" and RANK[u.u["trida"]] >= 3 and not u.u.get("kruhac") and L > 3000 \
                and any(j != i for j, _q in podrizene.get(node, [])):
            z.pridej(u, r, L - min(stop + 1200, L * 0.8), "P2", "odhad")
        om = ri.get("omezeni")
        if om in ZAKAZY and L > 1200:
            z.pridej(u, r, L - min(stop + 500, L * 0.6), ZAKAZY[om], "osm_omezeni")

    # jednosměrky (ne u dělených silnic, kruháků a ramp)
    jednosmerky = [i for i, u in enumerate(d["useky"]) if u["vzad"] == 0]
    linie = [LineString(U[i].b) for i in jednosmerky]
    strom = shapely.STRtree(linie)

    def delena(i):
        u = U[i]
        stred = u.bod(u.L / 2)
        h = unit(u.bod(u.L / 2 + 200) - u.bod(u.L / 2 - 200))
        for k in strom.query(Point(*stred), predicate="dwithin", distance=4000):
            j = jednosmerky[int(k)]
            v = U[j]
            if j == i or v.u.get("nazev") != u.u.get("nazev"):
                continue
            s = linie[int(k)].project(Point(*stred))
            h2 = unit(v.bod(s + 200) - v.bod(s - 200))
            if float(np.dot(h, h2)) < -0.85:
                return True
        return False

    for i in jednosmerky:
        u = U[i]
        x = u.u
        if x.get("kruhac") or x.get("rampa") or x.get("tunel") or x["trida"] in ("service", "motorway", "trunk") \
                or u.L < 1500 or delena(i):
            continue
        stejna = lambda j: d["useky"][j]["vzad"] == 0 and d["useky"][j].get("nazev") == x.get("nazev")
        vjezd = not any(stejna(j) and c == 1 for j, c in u_uzlu[x["a"]] if j != i) and len(u_uzlu[x["a"]]) >= 3
        vyjezd = not any(stejna(j) and c == 0 for j, c in u_uzlu[x["b"]] if j != i) and len(u_uzlu[x["b"]]) >= 3
        if vjezd:
            z.pridej(u, 0, min(700, u.L * 0.3), "IP4b", "osm_omezeni")
        if vyjezd:
            z.pridej(u, 0, u.L - min(700, u.L * 0.3), "B2", "osm_omezeni", strana=-1, celem_vzad=False)

    # rychlost a zóny
    for i, r in stavy:
        u = U[i]
        x = u.u
        if x["trida"] in ("service", "living_street") or x.get("rampa") or x.get("tunel") or u.L < 4000:
            continue
        rovne = [p for p, typ in pred.get((i, r), []) if typ == "rovne" and d["useky"][p[0]]["trida"] != "service"]
        stejne = [p for p in rovne if d["useky"][p[0]].get("nazev") == x.get("nazev")] or rovne
        if not stejne:
            continue
        lim = lambda e, s: e.get("limit_zpet", e["limit"]) if s else e["limit"]
        p = max(stejne, key=lambda q: lim(d["useky"][q[0]], q[1]))
        predchozi = d["useky"][p[0]]
        pv, v = lim(predchozi, p[1]), lim(x, r)
        # bez značky v datech na obou stranách jde o hranici obce nebo mezeru v datech, ne o značku rychlosti
        if v == pv or x.get("zona30") or any(d["useky"][p[0]].get("zona30") for p in stejne) \
                or not (x.get("limit_znacka") or predchozi.get("limit_znacka")):
            continue
        if any(d["useky"][p[0]]["trida"] == "living_street" for p in stejne):
            continue
        if v == 50 or not x.get("limit_znacka"):                # zpět na zákonný limit: značí se konec omezení
            if predchozi.get("limit_znacka"):
                z.pridej(u, r, 800, f"B20b_{pv}", "osm_omezeni")
        else:
            z.pridej(u, r, 800, f"B20a_{v}", "osm_omezeni")

    def zona(i):
        x = d["useky"][i]
        return "IZ5" if x["trida"] == "living_street" else "IZ8" if x.get("zona30") else None

    for node, inc in u_uzlu.items():
        venku = [j for j, _c in inc if d["useky"][j]["trida"] != "service" and zona(j) is None]
        if not venku:
            continue
        # stejná ulice třídy residential bez zóny je nejspíš jen mezera v datech, ne hranice zóny
        ulice = {d["useky"][j].get("nazev") for j in venku if RANK[d["useky"][j]["trida"]] <= 2}
        hlavni = any(RANK[d["useky"][j]["trida"]] >= 3 for j in venku)
        for i, c in inc:
            druh = zona(i)
            u = U[i]
            if druh is None or u.L < 1500 or u.u["trida"] == "service":
                continue
            if druh == "IZ8" and not hlavni and u.u.get("nazev") in ulice:
                continue
            kde = min(600, u.L * 0.3)
            if not (c == 1 and u.u["vzad"] == 0):              # vjezd: od uzlu dovnitř
                z.pridej(u, c, kde, f"{druh}a", "osm_omezeni")
            if not (c == 0 and u.u["vzad"] == 0):              # výjezd: k uzlu
                z.pridej(u, 1 - c, u.L - kde, f"{druh}b", "osm_omezeni")

    # slepé ulice: postupně otrhat konce
    stupen = collections.Counter()
    zive = {i for i, u in enumerate(d["useky"]) if u["trida"] != "service"}
    for i in zive:
        stupen[d["useky"][i]["a"]] += 1
        stupen[d["useky"][i]["b"]] += 1
    delka_za = collections.defaultdict(float)                  # uzel -> délka slepé části za ním
    fronta = [n for n, s in stupen.items() if s == 1]
    vstupy = {}
    while fronta:
        n = fronta.pop()
        if stupen[n] != 1:
            continue
        i, c = next((i, c) for i, c in u_uzlu[n] if i in zive)
        x = d["useky"][i]
        jinde = x["b"] if c == 0 else x["a"]
        zive.discard(i)
        stupen[n] -= 1
        stupen[jinde] -= 1
        delka_za[jinde] += delka_za[n] + U[i].L
        vstupy[n] = None
        vstupy[jinde] = vstupy.get(jinde, [])
        vstupy[jinde].append((i, 1 - c, delka_za[n] + U[i].L))
        if stupen[jinde] == 1:
            fronta.append(jinde)
    for n, seznam in vstupy.items():
        if not seznam or stupen[n] < 2:                        # jen tam, kde slepá větev odbočuje z průjezdné
            continue
        for i, c, delka in seznam:
            u = U[i]
            if u.u["trida"] in ("residential", "unclassified") and delka > 6000 and u.L > 1500 \
                    and not (c == 1 and u.u["vzad"] == 0):
                z.pridej(u, c, min(700, u.L * 0.3), "IP10a", "odhad")

    # přechody na větších ulicích bez semaforu a zpomalovací prahy
    for i, r in stavy:
        u = U[i]
        x = u.u
        if x["trida"] == "service" or x.get("tunel"):
            continue
        sem = any(rizeni(i, q)["typ"] == "semafor" for q, k in ((0, "rizeni_b"), (1, "rizeni_a")) if k in x)
        if RANK[x["trida"]] >= 3 and not sem and not x.get("rampa"):
            for s in x.get("prechody", []):
                z.pridej(u, r, (u.L - s if r else s) - 50, "IP6", "odhad", odsazeni=60)
        if not x.get("zona30"):
            for s in x.get("prahy", []):
                z.pridej(u, r, max(0, (u.L - s if r else s) - 1500), "A7b", "odhad")


def hranice_mesta(d, z, cesta):
    """Začátek a konec obce Brno z uzlů traffic_sign=city_limit."""
    body = []
    for o in osmium.FileProcessor(cesta).with_locations():
        if o.is_node() and o.tags.get("traffic_sign") == "city_limit" and o.tags.get("name") == "Brno":
            body.append(ue(*jtsk(o.location.lon, o.location.lat)))
    plocha = shapely.union_all(np.array([p for _n, p in mestske_casti()], dtype=object)).buffer(0)
    shapely.prepare(plocha)
    U = [Usek(u) for u in d["useky"]]
    linie = [LineString(u.b) for u in U]
    strom = shapely.STRtree(linie)
    n = 0
    for x, y in body:
        p = Point(x, y)
        blizke = strom.query(p, predicate="dwithin", distance=300)
        if not len(blizke):
            continue
        i = int(min(blizke, key=lambda k: linie[int(k)].distance(p)))
        u = U[i]
        s = linie[i].project(p)
        a, b = u.bod(s - 8000), u.bod(s + 8000)
        ua, ub = plocha.contains(Point(*a)), plocha.contains(Point(*b))
        if ua == ub:                                          # z okolí bodu to nejde poznat: podle středu města
            ua, ub = np.linalg.norm(a) < np.linalg.norm(b), np.linalg.norm(b) <= np.linalg.norm(a)
        dovnitr = 0 if ub else 1                              # směr jízdy, kterým se vjíždí do Brna
        for r in (0, 1):
            if r == 1 and u.u["vzad"] == 0:
                continue
            od = u.L - s if r else s
            z.pridej(u, r, od, "IZ4a_Brno" if r == dovnitr else "IZ4b_Brno", "osm")
            n += 1
    return len(body), n


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pbf")
    args = ap.parse_args()
    d = json.loads((HERE / "sit.json").read_text(encoding="utf-8"))
    kol = json.loads((HERE / "koleje.json").read_text(encoding="utf-8"))["koleje"]
    povrch = [u for u in d["useky"] if not u.get("tunel")]
    z = Znacky(Prekazky([LineString(np.array(u["body"], float).reshape(-1, 2)) for u in povrch],
                        [u["sirka"] / 2 for u in povrch],
                        [LineString(np.array(k["body"], float).reshape(-1, 2)) for k in kol], 20, 150))
    odvod(d, z)
    uzlu, desek = hranice_mesta(d, z, pbf(args.pbf))
    sloupky = z.sloupky()
    uloz_json(HERE / "znacky.json", {
        "zdroj": "© přispěvatelé OpenStreetMap (ODbL); upraveno", "licence": "ODbL 1.0",
        "stazeno": time.strftime("%Y-%m-%d"),
        "poznamka": "zdroj: osm = značka je v datech; osm_omezeni = pravidlo je v datech, poloha odvozená; odhad",
        "sloupky": sloupky})
    kody = collections.Counter(x["kod"] for s in sloupky for x in s["desky"])
    print(f"sloupků {len(sloupky)}, desek {sum(kody.values())}; hranice města {uzlu} bodů -> {desek} značek; "
          f"pro {z.vypusteno} odhadnutých nebylo místo")
    print(dict(sorted(kody.items(), key=lambda t: -t[1])))
    print("zdroj:", dict(collections.Counter(s["zdroj"] for s in sloupky)))


if __name__ == "__main__":
    main()
