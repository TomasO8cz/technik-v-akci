"""Kontrola koleje.json: návaznost, plynulost oblouků, výhybky a trasy linek.

    python zkontroluj_koleje.py
"""
import collections
import json
import math
import sys

import numpy as np
import shapely
from shapely.geometry import LineString

from spolecne import HERE, UE

d = json.loads((HERE / "koleje.json").read_text(encoding="utf-8"))
dpmb = json.loads((UE / "dpmb" / "dpmb.json").read_text(encoding="utf-8"))
koleje, chyby = d["koleje"], []
body = [np.array(k["body"], float).reshape(-1, 2) for k in koleje]


def stav_body(s):
    return body[s[0]][::-1] if s[1] else body[s[0]]


def heading(a, b):
    return math.atan2(b[1] - a[1], b[0] - a[0])


def rozdil(a, b):
    return abs((a - b + math.pi) % (2 * math.pi) - math.pi)


def dalsi(s):
    return [tuple(x) for x in koleje[s[0]]["dal_a" if s[1] else "dal_b"]]


stavy = [(i, r) for i, k in enumerate(koleje) for r in ((0, 1) if k["smer"] == 0 else (0,))]

# 1. napojení: konec úseku = začátek dalšího a bez zlomu
zlomy = []
for s in stavy:
    a = stav_body(s)
    for t in dalsi(s):
        b = stav_body(t)
        if math.dist(a[-1], b[0]) > 2:
            chyby.append(f"úsek {s} nenavazuje na {t}: mezera {math.dist(a[-1], b[0]):.0f} cm")
        zlomy.append(math.degrees(rozdil(heading(a[-2], a[-1]), heading(b[0], b[1]))))
z = np.array(zlomy)
print(f"napojení: {len(z)}, zlom medián {np.median(z):.1f}°, 99 % do {np.percentile(z, 99):.1f}°, nejvíc {z.max():.1f}°")

# 2. plynulost uvnitř úseků
kroky, ostre = [], collections.Counter()
for i, b in enumerate(body):
    d1 = np.diff(b, axis=0)
    h = np.arctan2(d1[:, 1], d1[:, 0])
    for j in range(len(h) - 1):
        u = math.degrees(rozdil(h[j], h[j + 1]))
        kroky.append(u)
        if u > 12:
            ostre[i] += 1
k = np.array(kroky)
print(f"lomy v bodech: {len(k)}, 99 % do {np.percentile(k, 99):.1f}°, 99,9 % do {np.percentile(k, 99.9):.1f}°, "
      f"nejvíc {k.max():.1f}°, úseků se zlomem nad 12°: {len(ostre)}")
r = np.array([x["polomer_min"] / 100 for x in koleje if "polomer_min" in x and x["druh"] == "trat"])
print(f"poloměry na trati: nejmenší {r.min():.0f} m, 5 % pod {np.percentile(r, 5):.0f} m, pod 15 m: {(r < 15).sum()}")

# 3. kde končí slepě
slepe = [s for s in stavy if not dalsi(s)]
druhy = collections.Counter(koleje[s[0]]["druh"] for s in slepe)
s_linkou = [s for s in slepe if koleje[s[0]].get("linky")]
print(f"stavů bez pokračování: {len(slepe)} {dict(druhy)}, z toho na trati linek: {len(s_linkou)}")

# 4. souvislost: ze kterých kolejí se dá dojet zpět do hlavní sítě
graf = {s: [t for t in dalsi(s)] for s in stavy}
zpet = collections.defaultdict(list)
for s, ts in graf.items():
    for t in ts:
        zpet[t].append(s)


def dosah(start, g):
    videno, fronta = {start}, [start]
    while fronta:
        x = fronta.pop()
        for y in g.get(x, []):
            if y not in videno:
                videno.add(y)
                fronta.append(y)
    return videno


start = tuple(max((t for t in d["trasy"]), key=lambda t: t["jizd"] if "jizd" in t else len(t["koleje"]))["koleje"][0])
hlavni = dosah(start, graf) & dosah(start, zpet)
delka = sum(koleje[i]["delka"] for i in {s[0] for s in hlavni}) / 1e5
print(f"hlavní souvislá síť: {len(hlavni)} z {len(stavy)} stavů, {delka:.1f} km")

# 5. výhybky
poc = collections.Counter(len(v["moznosti"]) for v in d["vyhybky"])
smery = collections.Counter(tuple(m["smer"] for m in v["moznosti"]) for v in d["vyhybky"])
print(f"výhybky: {len(d['vyhybky'])} {dict(poc)} {dict(smery)}")
for v in d["vyhybky"]:
    z_ = (v["z"]["kolej"], v["z"]["obracene"])
    for m in v["moznosti"]:
        if (m["kolej"], m["obracene"]) not in dalsi(z_):
            chyby.append(f"výhybka u uzlu {v['uzel']}: větev nenavazuje")

# 6. trasy linek
for i, t in enumerate(d["trasy"]):
    for a, b in zip(t["koleje"], t["koleje"][1:]):
        if tuple(b) not in dalsi(tuple(a)):
            chyby.append(f"trasa {i} (linka {t['linka']}): {a} -> {b} nenavazuje po směru")
    if any(y < x for x, y in zip(t["s"], t["s"][1:])):
        chyby.append(f"trasa {i}: zastávky nejdou za sebou")
tramvajove = {v for v, x in enumerate(dpmb["vzory"]) if dpmb["linky"][x["linka"]]["typ"] == "tram"}
chybi = tramvajove - {v["vzor"] for v in d["vzory"]}
if chybi:
    chyby.append(f"bez trasy {len(chybi)} tramvajových vzorů")

# 7. po které straně osy ulice se jezdí (dvoukolejná trať = vpravo)
vpravo = vsech = 0
for t in d["trasy"]:
    v = next(x for x in d["vzory"] if d["trasy"][x["trasa"]] is t)
    osa = np.array(dpmb["trasy"][dpmb["vzory"][v["vzor"]]["trasa"]]["body"], float).reshape(-1, 2)
    osa_l = LineString(osa)
    b = np.concatenate([stav_body(tuple(s)) for s in t["koleje"]])
    line = LineString(b)
    for x in np.arange(0, line.length, 5000):
        p = line.interpolate(x)
        q = line.interpolate(min(x + 100, line.length))
        u = osa_l.project(p)
        o = osa_l.interpolate(u)
        if not 60 < p.distance(o) < 600:
            continue
        h = np.array([q.x - p.x, q.y - p.y])
        k_ = np.array([p.x - o.x, p.y - o.y])
        vsech += 1
        vpravo += (h[0] * k_[1] - h[1] * k_[0]) > 0          # v souřadnicích UE (y na jih) je kladné vpravo
print(f"od osy linky v datech města: {100 * vpravo / max(vsech, 1):.0f} % vzorků leží vpravo po směru jízdy")

for c in chyby[:30]:
    print("CHYBA", c)
print("chyb:", len(chyby))
sys.exit(1 if chyby else 0)
