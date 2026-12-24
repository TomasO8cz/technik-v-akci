"""Kontrola sit.json a semafory.json: odkazy, pruhy, souvislost, hledání tras a fáze semaforů.

    python zkontroluj_silnice.py
"""
import collections
import heapq
import json
import math
import random
import sys

from spolecne import HERE, UE

d = json.loads((HERE / "sit.json").read_text(encoding="utf-8"))
sem = json.loads((HERE / "semafory.json").read_text(encoding="utf-8"))
dpmb = json.loads((UE / "dpmb" / "dpmb.json").read_text(encoding="utf-8"))
U, uzly, chyby = d["useky"], d["uzly"], []

stavy = [(i, r) for i, u in enumerate(U) for r, k in ((0, "dal_b"), (1, "dal_a")) if k in u]


def dal(s):
    return U[s[0]].get("dal_a" if s[1] else "dal_b", [])


def pocet(k, r):
    return U[k]["vzad" if r else "vpred"]


for s in stavy:
    k, r = s
    konec = uzly[U[k]["a" if r else "b"]]
    for k2, r2, typ, dvojice in dal(s):
        zac = uzly[U[k2]["b" if r2 else "a"]]
        if math.dist(konec, zac) > 2:
            chyby.append(f"{s} -> {(k2, r2)}: úseky se nepotkávají")
        if (k2, r2) not in stavy_set if "stavy_set" in globals() else False:
            chyby.append(f"{s} -> {(k2, r2)}: jízda v protisměru")
        for a, b in dvojice:
            if not (0 <= a < pocet(k, r) and 0 <= b < pocet(k2, r2)):
                chyby.append(f"{s} -> {(k2, r2)}: pruh {a}->{b} mimo rozsah")
        if not dvojice:
            chyby.append(f"{s} -> {(k2, r2)}: žádný pruh")
stavy_set = set(stavy)
for s in stavy:
    for k2, r2, *_ in dal(s):
        if (k2, r2) not in stavy_set:
            chyby.append(f"{s} -> {(k2, r2)}: jízda v protisměru")

bez = collections.Counter(U[s[0]]["trida"] for s in stavy if not dal(s))
print(f"úseků {len(U)}, stavů {len(stavy)}, bez pokračování {sum(bez.values())} {dict(bez)}")
pruh_bez = 0
for s in stavy:
    if dal(s):
        ma = {a for _k, _r, _t, dv in dal(s) for a, _b in dv}
        pruh_bez += pocet(*s) - len(ma)
print(f"pruhů, ze kterých se nedá nikam odbočit: {pruh_bez}")
venku = collections.Counter(U[k]["trida"] for k, r in stavy if not U[k]["sit"] & (1 << r))
print(f"mimo hlavní souvislou síť: {sum(venku.values())} stavů {dict(venku.most_common(5))}")


# hledání tras mezi místy ve hře (stejný algoritmus může použít navigace)
def nejblizsi(x, y):
    nej = None
    for k, r in stavy:
        u = U[k]
        if not u["sit"] & (1 << r) or u["trida"] in ("motorway", "trunk") or u.get("tunel"):
            continue
        b = u["body"]
        for i in range(0, len(b), 2):
            q = (b[i] - x) ** 2 + (b[i + 1] - y) ** 2
            if nej is None or q < nej[0]:
                nej = (q, (k, r))
    return nej[1]


def trasa(od, do):
    cil = uzly[U[do[0]]["a" if not do[1] else "b"]]

    def odhad(s):
        return math.dist(uzly[U[s[0]]["a" if s[1] else "b"]], cil) / 100 / (80 / 3.6)

    halda, nejlepsi, zpet = [(odhad(od), 0.0, od)], {od: 0.0}, {}
    while halda:
        _f, g, s = heapq.heappop(halda)
        if s == do:
            cesta = [s]
            while s in zpet:
                s = zpet[s]
                cesta.append(s)
            return g, cesta[::-1]
        if g > nejlepsi[s]:
            continue
        for k2, r2, typ, _d in dal(s):
            n = (k2, r2)
            cena = g + U[k2]["delka"] / 100 / (U[k2]["v"] / 3.6) * (3 if U[k2].get("jen_cil") else 1) + {"vlevo": 8, "vpravo": 3, "otocit": 30}.get(typ, 0)
            if cena < nejlepsi.get(n, math.inf):
                nejlepsi[n], zpet[n] = cena, s
                heapq.heappush(halda, (cena + odhad(n), cena, n))
    return None


def zastavka(nazev):
    z = [x for x in dpmb["zastavky"] if x["nazev"] == nazev]
    return sum(x["x"] for x in z) / len(z), sum(x["y"] for x in z) / len(z)


for od, do in (("Hlavní nádraží", "Zoologická zahrada"), ("Slatina, závodní", "Hlavní nádraží"),
               ("Česká", "Nemocnice Bohunice"), ("Řečkovice", "Líšeň, hřbitov")):
    try:
        a, b = nejblizsi(*zastavka(od)), nejblizsi(*zastavka(do))
    except ZeroDivisionError:
        continue
    t = trasa(a, b)
    if not t:
        chyby.append(f"nenašla se trasa {od} -> {do}")
        continue
    ulice = []
    for k, _r in t[1]:
        n = U[k].get("nazev")
        if n and (not ulice or ulice[-1] != n):
            ulice.append(n)
    print(f"trasa {od} -> {do}: {sum(U[k]['delka'] for k, _ in t[1]) / 1e5:.1f} km, {t[0] / 60:.0f} min, "
          + ", ".join(ulice[:12]))
random.seed(1)
hlavni = [(k, r) for k, r in stavy if U[k]["sit"] & (1 << r)]
nenalezeno = sum(trasa(*random.sample(hlavni, 2)) is None for _ in range(60))
print(f"náhodné dvojice bez trasy: {nenalezeno} z 60")
if nenalezeno:
    chyby.append("v hlavní síti chybí trasy")

# semafory
n_hlav = collections.Counter(h["model"] for k in sem["krizovatky"] for h in k["navestidla"])
for k in sem["krizovatky"]:
    ids = {s["id"] for s in k["skupiny"]}
    for s in k["skupiny"]:
        a, b = s["zelena"]
        if not 0 <= a < b <= k["cyklus"]:
            chyby.append(f"semafor {k['id']}: zelená {s['zelena']} mimo cyklus")
    for h in k["navestidla"]:
        if h["skupina"] not in ids:
            chyby.append(f"semafor {k['id']}: návěstidlo bez skupiny {h['skupina']}")
    auta = [s for s in k["skupiny"] if s["typ"] == "auta"]
    for i, a in enumerate(auta):
        for b in auta[i + 1:]:
            if a["zelena"][0] < b["zelena"][1] and b["zelena"][0] < a["zelena"][1]:
                chyby.append(f"semafor {k['id']}: zelená pro dva kolmé směry najednou")
for u in U:
    for klic in ("rizeni_a", "rizeni_b"):
        r = u.get(klic)
        if r and r["typ"] == "semafor" and r["krizovatka"] >= len(sem["krizovatky"]):
            chyby.append("odkaz na neexistující křižovatku")
print(f"semafory: {len(sem['krizovatky'])} míst, návěstidla {dict(n_hlav)}")

# povolená rychlost
for i, u in enumerate(U):
    if not all(10 <= u.get(k, u.get("limit", 0)) <= 130 for k in ("limit", "limit_zpet")):
        chyby.append(f"úsek {i}: povolená rychlost {u.get('limit')}")
km = collections.Counter()
for u in U:
    km[u["limit"]] += u["delka"] / 1e5
print("povolená rychlost, km:", {v: round(n) for v, n in sorted(km.items())},
      f"ze značky v datech {100 * sum(u['delka'] for u in U if u.get('limit_znacka')) / sum(u['delka'] for u in U):.0f} %")

# jezdí se vpravo: protisměrný pás stejné ulice musí být po levé ruce
import numpy as np
import shapely
from shapely.geometry import LineString, Point

L = [LineString(np.array(u["body"], float).reshape(-1, 2)) for u in U]
jed = [i for i, u in enumerate(U) if u["vzad"] == 0 and u["trida"] in ("motorway", "trunk", "primary", "secondary", "tertiary")
       and not u.get("rampa") and not u.get("kruhac") and L[i].length > 3000]
strom = shapely.STRtree([L[i] for i in jed])


def smer(i, s):
    a = np.array(L[i].interpolate(max(0, s - 500)).coords[0])
    v = np.array(L[i].interpolate(min(L[i].length, s + 500)).coords[0]) - a
    return v / max(np.linalg.norm(v), 1e-9)


dobre = spatne = 0
for i in jed:
    s = L[i].length / 2
    m, h = np.array(L[i].interpolate(s).coords[0]), smer(i, s)
    nej = None
    for k in strom.query(Point(*m), predicate="dwithin", distance=4000):
        j = jed[int(k)]
        if j == i or U[j].get("nazev") != U[i].get("nazev") or U[j]["trida"] != U[i]["trida"]:
            continue
        sj = L[j].project(Point(*m))
        q = np.array(L[j].interpolate(sj).coords[0])
        if np.dot(smer(j, sj), h) < -0.9 and (nej is None or np.linalg.norm(q - m) < nej[0]):
            nej = (np.linalg.norm(q - m), q)
    if nej:
        vpravo = np.dot(nej[1] - m, (-h[1], h[0])) > 0
        spatne += vpravo
        dobre += not vpravo
print(f"rozdělené silnice: správná strana na {dobre} úsecích, obrácená na {spatne}")
if spatne > 0.01 * (dobre + spatne):
    chyby.append("na rozdělených silnicích se jezdí vlevo")

for c in chyby[:20]:
    print("CHYBA", c)
print("chyb:", len(chyby))
sys.exit(1 if chyby else 0)
