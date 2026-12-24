#!/usr/bin/env python3
"""Zkontroluje data a modely zastávek. Kontrola polohy vůči kolejím a silnicím potřebuje .cache/.

    python zkontroluj.py     # návratový kód 1 = chyba
"""
import collections
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
chyby = []


def nacti(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return json.load(f)


def over(podminka, text):
    if not podminka:
        chyby.append(text)


def v_brne(c):
    return -615000 < c[0] < -580000 and -1180000 < c[1] < -1140000


def main():
    katalog = {m["id"]: m for m in nacti("katalog.json")}
    materialy = nacti("materialy.json")
    stops = nacti("../dpmb/dpmb.json")["zastavky"]
    body = nacti("zastavky.geojson")["features"]
    plochy = nacti("nastupiste.geojson")["features"]
    mob = nacti("mobiliar.geojson")["features"]

    for m in katalog.values():
        over(os.path.getsize(os.path.join(HERE, m["fbx"])) > 1000, f"chybí FBX {m['fbx']}")
        over(m["trojuhelniku"] < 6000, f"{m['id']}: {m['trojuhelniku']} trojúhelníků")
    over({"sklo_ciry", "modra", "bila"} <= set(materialy), "materialy.json je neúplný")

    over([f["properties"]["zastavka"] for f in body] == list(range(len(stops))),
         "zastavky.geojson nemá právě jedno stanoviště na zastávku z dpmb.json")
    for f in body:
        p = f["properties"]
        over(p["nazev"] == stops[p["zastavka"]]["nazev"], f"jiný název u zastávky {p['zastavka']}")
        over(v_brne(f["geometry"]["coordinates"]), f"stanoviště {p['zastavka']} mimo Brno")

    hrany = [f for f in plochy if f["properties"]["prvek"] == "hrana"]
    clenove = collections.Counter(i for f in hrany for i in f["properties"]["zastavky"])
    over(set(clenove) == set(range(len(stops))) and max(clenove.values()) == 1,
         "každá zastávka má mít právě jednu nástupní hranu")

    oznacniky = set()
    for f in mob:
        p, c = f["properties"], f["geometry"]["coordinates"]
        over(p["model"] in katalog, f"model {p['model']} není v katalogu")
        over(-180 <= p["yaw_ue"] <= 180 and v_brne(c), f"špatné umístění: {p['model']} u {p['zastavka']}")
        if p["model"].startswith("oznacnik_"):
            oznacniky.add(p["zastavka"])
        s = body[p["zastavka"]]["geometry"]["coordinates"]
        over(math.dist(c, s) < 150, f"{p['model']} je {math.dist(c, s):.0f} m od zastávky {p['zastavka']}")
    over(oznacniky == set(range(len(stops))), "některá zastávka nemá označník")

    if os.path.exists(os.path.join(HERE, ".cache", "osm_ways.json")):
        kolize(body, hrany, mob)
    else:
        print("bez .cache/: polohu vůči kolejím a silnicím nekontroluji")

    print(f"stanovišť {len(body)}, nástupních hran {len(hrany)}, kusů mobiliáře {len(mob)}, modelů {len(katalog)}")
    for c in chyby[:20]:
        print("CHYBA:", c)
    print("v pořádku" if not chyby else f"chyb: {len(chyby)}")
    return 1 if chyby else 0


def kolize(body, hrany, mob):
    """Kolik prvků zasahuje do průjezdního profilu tramvaje (blíž než 1,2 m k ose koleje)."""
    import sestav
    ways = sestav.Ways()

    def u_koleje(p, mez):
        return any(seg[4] == "tram" for _, _, seg in ways.near(p, mez))

    spatne = [f["properties"]["zastavky"][0] for f in hrany
              if any(u_koleje(q, 1.15) for q in f["geometry"]["coordinates"][1:-1])]
    veci = [f["properties"] for f in mob if u_koleje(f["geometry"]["coordinates"], 1.4)]
    print(f"hran blíž než 1,15 m k ose koleje: {len(spatne)} z {len(hrany)}"
          + (f" (zastávky {spatne[:15]}…)" if spatne else ""))
    print(f"mobiliáře blíž než 1,4 m k ose koleje: {len(veci)} z {len(mob)} "
          f"{dict(collections.Counter(p['model'] for p in veci))}")


if __name__ == "__main__":
    sys.exit(main())
