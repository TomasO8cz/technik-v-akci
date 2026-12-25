#!/usr/bin/env python3
"""Ke každé misi spočítá skutečnou městskou část, nejbližší zastávku a spojení MHD z předchozí mise. Výsledek uloží do doprava.json.

    python3 ue/obsah/nastroje/doprava.py [SLOZKA_S_DATY_DPMB]     # výchozí ue/dpmb (dpmb.json, mestske_casti.json)
    python3 ue/obsah/nastroje/sestav.py                           # přenese výsledek do kapitol

Potřebuje pyproj. Spouští se jen po změně míst misí nebo jízdních řádů, sestav.py ji sama nepotřebuje.
Spojení je orientační: počítá s všedním dnem 6 až 20 h, na každý spoj se čeká 4 minuty a pěšky se chodí 1,2 m/s.
"""
import collections, heapq, itertools, json, math, os, sys
import pyproj

KOREN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = sys.argv[1] if len(sys.argv) > 1 else os.path.join(KOREN, "..", "dpmb")
CEKANI, CHUZE, KLIKATOST = 240, 1.2, 1.3
TYPY = {"tram": "tramvaj", "trolejbus": "trolejbus", "bus": "autobus"}

T = pyproj.Transformer.from_crs(4326, 5514, always_xy=True)
D = json.load(open(os.path.join(DATA, "dpmb.json"), encoding="utf-8"))
CASTI = json.load(open(os.path.join(DATA, "mestske_casti.json"), encoding="utf-8"))["casti"]


def ue(lat, lon):
    e, n = T.transform(lon, lat)
    return (e + 598000) * 100, -(n + 1160000) * 100


def uvnitr(x, y, p):
    v = False
    for i in range(0, len(p), 2):
        x1, y1, x2, y2 = p[i], p[i + 1], p[i - 2], p[i - 1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            v = not v
    return v


def cast(x, y):
    for c in CASTI:
        if sum(uvnitr(x, y, kruh) for polygon in c["polygony"] for kruh in polygon) % 2:
            return c["nazev"]
    return None


# jen běžné denní linky a varianty, které v tu dobu jezdí aspoň desetkrát
pocet = collections.Counter(v for v, s in D["jizdy"]["vsedni"] if 6 * 3600 <= s <= 20 * 3600)
VZORY = [v for i, v in enumerate(D["vzory"]) if pocet[i] >= 10 and D["linky"][v["linka"]]["cislo"].isdigit()]
Z = [(z["x"] / 100, z["y"] / 100, z["nazev"]) for z in D["zastavky"]]
LINKY_ZASTAVKY = collections.defaultdict(set)
JIZDY = collections.defaultdict(list)
for v in VZORY:
    for i, a in enumerate(v["zastavky"]):
        LINKY_ZASTAVKY[a].add(v["linka"])
        JIZDY[a].append((v, i))
ZIVE = sorted(LINKY_ZASTAVKY)


def pesky(x, y, dosah):
    return [(math.hypot(Z[a][0] - x, Z[a][1] - y) * KLIKATOST, a) for a in ZIVE if math.hypot(Z[a][0] - x, Z[a][1] - y) * KLIKATOST <= dosah]


PRESTUP = {a: [(d, b) for d, b in pesky(Z[a][0], Z[a][1], 350) if b != a] for a in ZIVE}


def spojeni(od, do):
    """Dijkstra přes zastávky, hrana = jízda jednou linkou nebo přestup pěšky. Vrací (sekundy, [úseky])."""
    cil = {a: d / CHUZE for d, a in pesky(*do, 2000)}
    fronta, hotovo, odkud, n = [], {}, {}, itertools.count()
    for d, a in pesky(*od, 2000):
        heapq.heappush(fronta, (d / CHUZE, next(n), a, None, None))
    nej = (math.hypot(od[0] - do[0], od[1] - do[1]) * KLIKATOST / CHUZE, None)
    while fronta:
        t, _, a, pred, usek = heapq.heappop(fronta)
        if a in hotovo or t >= nej[0]:
            continue
        hotovo[a], odkud[a] = t, (pred, usek)
        if a in cil and t + cil[a] < nej[0]:
            nej = (t + cil[a], a)
        for v, i in JIZDY[a]:
            for j in range(i + 1, len(v["zastavky"])):
                jizda = v["cas"][j] - v["cas"][i]
                heapq.heappush(fronta, (t + CEKANI + jizda, next(n), v["zastavky"][j], a, (v["linka"], jizda)))
        if usek is None or usek[0] is not None:
            for d, b in PRESTUP[a]:
                heapq.heappush(fronta, (t + d / CHUZE, next(n), b, a, (None, 0)))
    useky, a = [], nej[1]
    while a is not None and odkud[a][0] is not None:
        b, (linka, jizda) = odkud[a]
        if linka is not None:
            l = D["linky"][linka]
            useky.append({"linka": l["cislo"], "typ": TYPY.get(l["typ"], l["typ"]), "z": Z[b][2], "do": Z[a][2], "minut": max(1, round(jizda / 60))})
        a = b
    return nej[0], useky[::-1]


vysledek, jinde, bez = {}, [], []
for r in json.load(open(os.path.join(KOREN, "index.json"), encoding="utf-8"))["kapitoly"]:
    k = json.load(open(os.path.join(KOREN, r["soubor"]), encoding="utf-8"))
    minule = None
    for m in k["mise"]:
        lat, lon = m["misto"]["lat"], m["misto"]["lon"]
        x, y = ue(lat, lon)
        z = {"bod": [lat, lon], "mestska_cast": cast(x, y)}
        x, y = x / 100, y / 100
        d, a = min(pesky(x, y, 10000))
        linky = set().union(*(LINKY_ZASTAVKY[b] for b in ZIVE if Z[b][2] == Z[a][2] and math.hypot(Z[b][0] - Z[a][0], Z[b][1] - Z[a][1]) < 300))
        z["zastavka"] = {"nazev": Z[a][2], "metru": int(round(d, -1)), "linky": sorted((D["linky"][l]["cislo"] for l in linky), key=int)}
        if minule and math.hypot(x - minule[0], y - minule[1]) > 1000:
            t, useky = spojeni(minule, (x, y))
            if useky:
                z["cesta"] = {"minut": round(t / 60), "useky": useky}
            else:
                bez.append(m["id"])
        if z["mestska_cast"] != k["mestska_cast"]:
            jinde.append(f"{m['id']} {k['mestska_cast']} -> {z['mestska_cast']} ({m['misto']['ulice']})")
        vysledek[m["id"]], minule = z, (x, y)
json.dump({"zdroj": D["zdroj"], "stazeno": D["stazeno"], "licence": D["licence"], "mise": vysledek},
          open(os.path.join(KOREN, "doprava.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"{len(vysledek)} misí, mimo svou městskou část {len(jinde)}:", *jinde, "bez spojení: " + (", ".join(bez) or "nic"), sep="\n  ")
