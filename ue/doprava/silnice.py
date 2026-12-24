"""Síť jízdních pruhů Brna pro auta a navigaci, hustota provozu a semafory.

    python silnice.py                       # stáhne zdroje do ue/_raw/doprava/, zapíše sit.json a semafory.json
    python silnice.py --pbf Brno.osm.pbf

Ulice jsou z OpenStreetMap, intenzity z BKOM (data.brno.cz). Šířka silnice se počítá stejně jako
v ue/mapa/povrchy.py, aby pruhy seděly na vozovku v mapě.
"""
import argparse
import collections
import json
import math
import time
import urllib.parse

import numpy as np
import osmium
import shapely
from shapely.geometry import LineString, Point

from koleje import mestske_casti
from spolecne import HERE, UE, Prekazky, jtsk, pbf, stahni, ue, ue_body, unit, uloz_json, z_ue

INTENZITA_URL = ("https://services6.arcgis.com/fUWVlHWZNxUvTUh8/arcgis/rest/services/"
                 "intenzita_dopravy_pentlogram_2024/FeatureServer/0/query")

# stejné šířky a pravidla jako ue/mapa/povrchy.py
SIRKY = {"motorway": 11, "trunk": 10, "primary": 9, "secondary": 8, "tertiary": 7, "unclassified": 6,
         "residential": 6, "living_street": 5.5, "service": 4}
HLAVNI_TRIDY = {"motorway", "trunk", "primary", "secondary", "tertiary"}
RANK = {"motorway": 7, "trunk": 6, "primary": 5, "secondary": 4, "tertiary": 3, "unclassified": 2,
        "residential": 2, "living_street": 1, "service": 0}
# odhad vozidel za 24 h v obou směrech tam, kde BKOM nepočítal
VOZ_ODHAD = {"motorway": 35000, "trunk": 25000, "primary": 14000, "secondary": 8000, "tertiary": 4000,
             "unclassified": 900, "residential": 500, "living_street": 100, "service": 60}
# podíl denní intenzity v jednotlivých hodinách pracovního dne (odhad typického městského průběhu)
DEN = [0.8, 0.5, 0.4, 0.4, 0.8, 2.0, 4.8, 7.6, 7.2, 5.6, 5.2, 5.4,
       5.6, 5.8, 6.6, 7.8, 8.2, 7.4, 5.8, 4.2, 3.0, 2.3, 1.6, 1.0]


def trida(tags):
    return tags.get("highway", "").replace("_link", "")


def sirka_silnice(tags):
    kind = trida(tags)
    width = SIRKY[kind]
    try:
        return min(max(float(tags["width"].split()[0].replace(",", ".")), 1.0), 30.0)
    except (KeyError, ValueError, IndexError):
        pass
    if "lanes" in tags:
        try:
            width = max(width, min(int(tags["lanes"]), 6) * 3.0)
        except ValueError:
            pass
    return width


def pristup(tags):
    """Nejkonkrétnější omezení vjezdu pro osobní auto."""
    for klic in ("motorcar", "motor_vehicle", "vehicle", "access"):
        if klic in tags:
            return tags[klic]
    return "yes"


def sjizdna(tags):
    if trida(tags) not in SIRKY or tags.get("area") == "yes":
        return False
    if pristup(tags) in ("no", "private", "agricultural", "forestry", "permit", "delivery", "military"):
        return False
    return tags.get("service") not in ("parking_aisle", "driveway", "drive-through", "emergency_access")


def cislo(text, vychozi=None):
    try:
        return int(text)
    except (TypeError, ValueError):
        return vychozi


def pruhy(tags, sirka, jednosmerka):
    """(počet po směru, počet proti, úzká společná stopa)"""
    n = cislo(tags.get("lanes"))
    if n is None:
        n = 1 if trida(tags) not in HLAVNI_TRIDY or jednosmerka else 2
    n = max(1, min(n, 8))
    if jednosmerka:
        return n, 0, False
    if n == 1:
        return 1, 1, sirka < 5.0
    vpred = cislo(tags.get("lanes:forward"), (n + 1) // 2)
    vzad = cislo(tags.get("lanes:backward"), n - vpred)
    return max(1, vpred), max(1, vzad), False


def zona30(tags):
    return any("zone" in tags.get(k, "") for k in ("maxspeed:type", "source:maxspeed", "zone:maxspeed"))


def rychlost(tags):
    v = tags.get("maxspeed", "")
    if v.isdigit():
        return int(v)
    if v == "walk":
        return 10
    kind = trida(tags)
    if kind == "living_street":
        return 20
    if kind == "service":
        return 20
    if zona30(tags):
        return 30
    return {"motorway": 80, "trunk": 70}.get(kind, 50)


def _kmh(text):
    return int(text) if text.isdigit() else 20 if text == "walk" else None


def limit_z_dat(tags):
    """Povolená rychlost (po směru, proti směru), pokud plyne ze značky; None = platí zákonný limit."""
    v = _kmh(tags.get("maxspeed", ""))
    if v is None and trida(tags) == "living_street":
        v = 20                                                  # obytná zóna
    if v is None and zona30(tags):
        v = 30
    return (_kmh(tags.get("maxspeed:forward", "")) or v, _kmh(tags.get("maxspeed:backward", "")) or v)


def druh_limitu(tags):
    """Co o zákonném limitu říkají data: v obci / mimo obec / silnice pro motorová vozidla."""
    text = " ".join(tags.get(k, "") for k in ("maxspeed", "maxspeed:type", "source:maxspeed", "zone:maxspeed"))
    obec = True if "urban" in text else False if any(s in text for s in ("rural", "motorway", "trunk")) else None
    silnice = "dalnice" if trida(tags) == "motorway" else \
        "motorova" if tags.get("motorroad") == "yes" or "CZ:trunk" in text else "bezna"
    return silnice, obec


def limit_zakonny(silnice, v_obci):
    """Zákon 361/2000 Sb.: v obci 50, mimo obec 90, silnice pro motorová vozidla 80/110, dálnice 80/130."""
    return {"dalnice": (80, 130), "motorova": (80, 110), "bezna": (50, 90)}[silnice][0 if v_obci else 1]


class Zastavba:
    """Odhad, co je obec: u zastavěné plochy (landuse) nebo mezi domy. Souřadnice S-JTSK v metrech."""

    def __init__(self, cesta):
        plochy, domy = [], []
        for o in osmium.FileProcessor(cesta).with_areas():
            if not o.is_area():
                continue
            druh = o.tags.get("landuse")
            if druh in ("residential", "commercial", "retail", "industrial"):
                plochy += [[(n.lon, n.lat) for n in r] for r in o.outer_rings()]
            elif "building" in o.tags:
                for r in o.outer_rings():
                    body = [(n.lon, n.lat) for n in r][:-1]
                    domy.append(tuple(np.mean(body, axis=0)))
                    break
        self.plochy = shapely.STRtree([shapely.Polygon(np.column_stack(jtsk(*zip(*r)))) for r in plochy
                                       if len(r) > 3])
        self.domy = shapely.STRtree(shapely.points(np.column_stack(jtsk(*zip(*domy)))))

    def v_obci(self, linie):
        body = [linie.interpolate(s) for s in np.linspace(0, linie.length, max(3, int(linie.length // 50) + 2))]
        uvnitr = sum(bool(len(self.plochy.query(p, predicate="dwithin", distance=40)))
                     or len(self.domy.query(p, predicate="dwithin", distance=80)) >= 4 for p in body)
        return uvnitr >= len(body) / 2


# ---------------------------------------------------------------- vstupy
def nacti_osm(cesta):
    ways, xy, body, omezeni = {}, {}, {}, []
    for o in osmium.FileProcessor(cesta).with_locations():
        if o.is_node():
            t = o.tags
            if t.get("highway") in ("traffic_signals", "stop", "give_way", "crossing") or "traffic_calming" in t \
                    or "traffic_sign" in t:
                body[o.id] = (dict(t), o.location.lon, o.location.lat)
        elif o.is_way():
            if "highway" in o.tags and sjizdna(dict(o.tags)):
                refs = []
                for n in o.nodes:
                    if n.location.valid():
                        refs.append(n.ref)
                        xy[n.ref] = (n.location.lon, n.location.lat)
                if len(refs) > 1:
                    ways[o.id] = (dict(o.tags), refs)
        elif o.is_relation():
            if o.tags.get("type") == "restriction":
                kind = o.tags.get("restriction", o.tags.get("restriction:motorcar", ""))
                if "bus" in o.tags.get("except", "") and "motorcar" in o.tags.get("except", ""):
                    continue
                od = [m.ref for m in o.members if m.role == "from" and m.type == "w"]
                via = [m.ref for m in o.members if m.role == "via" and m.type == "n"]
                na = [m.ref for m in o.members if m.role == "to" and m.type == "w"]
                if kind and od and via and na:
                    omezeni.append((od[0], via[0], na[0], kind))
    ids = list(xy)
    e, n = jtsk([xy[i][0] for i in ids], [xy[i][1] for i in ids])
    pos = {i: np.array([a, b]) for i, a, b in zip(ids, e, n)}
    for i, (t, lon, lat) in body.items():
        if i not in pos:
            pos[i] = np.array(jtsk(lon, lat))
    return ways, pos, {i: v[0] for i, v in body.items()}, omezeni


def intenzity():
    path = None
    feats, off = [], 0
    soubor = "intenzita_2024.geojson"
    from spolecne import CACHE
    if (CACHE / soubor).exists():
        path = CACHE / soubor
        return json.loads(path.read_text(encoding="utf-8"))["features"]
    while True:
        q = urllib.parse.urlencode({"where": "1=1", "outFields": "car_24,truc_24,car_25,truc_25", "f": "geojson",
                                    "outSR": 4326, "resultOffset": off, "resultRecordCount": 2000,
                                    "orderByFields": "objectid"})
        cast = stahni(INTENZITA_URL + "?" + q, f"intenzita_{off}.json")
        d = json.loads(cast.read_text(encoding="utf-8"))
        cast.unlink()
        feats += d["features"]
        off += len(d["features"])
        if not d["features"] or not (d.get("exceededTransferLimit") or d.get("properties", {}).get("exceededTransferLimit")):
            break
    CACHE.mkdir(parents=True, exist_ok=True)
    (CACHE / soubor).write_text(json.dumps({"features": feats}), encoding="utf-8")
    return feats


def v_brne(pos, ways, casti, okraj_m=1500.0):
    """Jen cesty, které aspoň jedním uzlem leží v Brně nebo do okraj_m za hranicí."""
    plocha = shapely.union_all(np.array([p for _n, p in casti], dtype=object)).buffer(okraj_m * 100)
    shapely.prepare(plocha)
    ids = list({n for _t, refs in ways.values() for n in refs})
    xy = np.array([ue(*pos[n]) for n in ids], float)
    uvnitr = set(np.array(ids)[shapely.contains_xy(plocha, xy[:, 0], xy[:, 1])].tolist())
    return {w: v for w, v in ways.items() if any(n in uvnitr for n in v[1])}


# ---------------------------------------------------------------- graf
def postav_graf(ways, pos, omezeni):
    stupen = collections.Counter()
    for _t, refs in ways.values():
        for i, n in enumerate(refs):
            stupen[n] += 1 if i in (0, len(refs) - 1) else 2
    via = {o[1] for o in omezeni}
    useky = []
    for w, (tags, refs) in ways.items():
        jedno = tags.get("oneway") in ("yes", "1", "true", "-1") or tags.get("junction") == "roundabout" \
            or (tags.get("highway") == "motorway" and tags.get("oneway") != "no")
        if tags.get("oneway") == "-1":
            refs = refs[::-1]
        sirka = sirka_silnice(tags)
        vpred, vzad, uzka = pruhy(tags, sirka, jedno)
        otocene = tags.get("oneway") == "-1"
        attr = {"trida": trida(tags), "rampa": tags.get("highway", "").endswith("_link"), "jedno": jedno,
                "sirka": round(sirka, 2), "vpred": vpred, "vzad": vzad, "uzka": uzka, "v": rychlost(tags),
                "zona30": zona30(tags) and rychlost(tags) == 30, "nazev": tags.get("name", tags.get("ref", "")),
                "tunel": tags.get("tunnel") == "yes" or tags.get("layer", "0").startswith("-"),
                "most": tags.get("bridge") not in (None, "no"),
                "jen_cil": pristup(tags) in ("destination", "customers"), "kruhac": tags.get("junction") == "roundabout",
                "turn_f": tags.get("turn:lanes:forward" if not otocene else "turn:lanes:backward")
                or (tags.get("turn:lanes") if jedno else None),
                "turn_b": tags.get("turn:lanes:backward" if not otocene else "turn:lanes:forward")}
        lim = limit_z_dat(tags)
        attr["lim"] = lim[::-1] if otocene else lim
        attr["druh_lim"] = druh_limitu(tags)
        attr["v_tag"] = tags.get("maxspeed", "").isdigit() or tags.get("maxspeed") == "walk" or attr["zona30"]
        start = 0
        for i in range(1, len(refs)):
            if stupen[refs[i]] != 2 or refs[i] in via or i == len(refs) - 1:
                useky.append({"n": refs[start:i + 1], "attr": attr, "ways": [w]})
                start = i

    konce = collections.defaultdict(list)
    for k, u in enumerate(useky):
        konce[u["n"][0]].append(k)
        konce[u["n"][-1]].append(k)
    zruseno = set()
    for node in list(konce):
        ks = konce[node]                                        # aktuální, slučování seznamy mění
        if node in via or len(ks) != 2 or ks[0] == ks[1]:
            continue
        a, b = ks
        A, B = useky[a], useky[b]
        if A["attr"] != B["attr"]:
            continue
        na, nb = A["n"], B["n"]
        smerove = A["attr"]["jedno"] or A["attr"]["turn_f"] or A["attr"]["turn_b"] or A["attr"]["vpred"] != A["attr"]["vzad"] \
            or A["attr"]["lim"][0] != A["attr"]["lim"][1]
        if smerove:
            if na[-1] != node:
                a, b, A, B, na, nb = b, a, B, A, nb, na
            if na[-1] != node or nb[0] != node:
                continue
        else:
            na = na if na[-1] == node else na[::-1]
            nb = nb if nb[0] == node else nb[::-1]
        if na[0] == nb[-1]:
            continue
        A["n"] = na + nb[1:]
        A["ways"] = A["ways"] + B["ways"]
        for x in (B["n"][0], B["n"][-1]):
            if x != node:
                konce[x] = [a if k == b else k for k in konce[x]]
        konce[node] = []
        zruseno.add(b)
    return [u for k, u in enumerate(useky) if k not in zruseno]


class Sit:
    def __init__(self, useky, pos):
        self.useky, self.pos = useky, pos
        self.linie = []
        for u in useky:
            line = LineString([pos[n] for n in u["n"]])
            self.linie.append(line)
            u["xy"] = np.asarray(line.simplify(0.2).coords)
            u["L"] = line.length
        self.u_uzlu = collections.defaultdict(list)            # uzel -> [(úsek, konec 0/1)]
        for k, u in enumerate(useky):
            self.u_uzlu[u["n"][0]].append((k, 0))
            self.u_uzlu[u["n"][-1]].append((k, 1))
        self.strom = shapely.STRtree(np.array(self.linie, dtype=object))

    def od_uzlu(self, k, konec, d=8.0):
        line, L = self.linie[k], self.useky[k]["L"]
        d = min(d, L)
        p = line.interpolate(0 if konec == 0 else L)
        q = line.interpolate(d if konec == 0 else L - d)
        return unit((q.x - p.x, q.y - p.y))

    def smi(self, k, r):
        return r == 0 or not self.useky[k]["attr"]["jedno"]

    def prijezdy(self, node):
        """Stavy (úsek, obraceně), které do uzlu přijíždějí."""
        return [(k, 1 - c) for k, c in self.u_uzlu[node] if self.smi(k, 1 - c)]

    def vyjezdy(self, node):
        return [(k, c) for k, c in self.u_uzlu[node] if self.smi(k, c)]

    def uzel_konce(self, k, r):
        return self.useky[k]["n"][0 if r else -1]

    def smer_jizdy(self, k, r):
        """Směr jízdy na konci stavu (jednotkový vektor v S-JTSK)."""
        return -self.od_uzlu(k, 1 - r)

    def pocet_pruhu(self, k, r):
        a = self.useky[k]["attr"]
        return a["vzad"] if r else a["vpred"]


def prirad_intenzity(sit, feats):
    linie, hodnoty = [], []
    for f in feats:
        p, g = f["properties"], f["geometry"]
        if not g or g["type"] != "LineString":
            continue
        car = p.get("car_25") or p.get("car_24")
        if not car:
            continue
        c = np.array(g["coordinates"], float)
        e, n = jtsk(c[:, 0], c[:, 1])
        linie.append(LineString(np.column_stack([e, n])))
        hodnoty.append((car * 1000, (p.get("truc_25") if p.get("car_25") else p.get("truc_24")) or 0))
    strom = shapely.STRtree(np.array(linie, dtype=object))
    for u, line in zip(sit.useky, sit.linie):
        nalezene = []
        kusu = max(1, int(line.length // 25))
        for i in range(kusu):
            s = (i + 0.5) / kusu * line.length
            p = line.interpolate(s)
            a, b = line.interpolate(max(s - 4, 0)), line.interpolate(min(s + 4, line.length))
            h = unit((b.x - a.x, b.y - a.y))
            nej = None
            for j in strom.query(p, predicate="dwithin", distance=18):
                g = linie[int(j)]
                t = g.project(p)
                c, d = g.interpolate(max(t - 4, 0)), g.interpolate(min(t + 4, g.length))
                if abs(np.dot(h, unit((d.x - c.x, d.y - c.y)))) < 0.9:
                    continue
                dist = g.distance(p)
                if nej is None or dist < nej[0]:
                    nej = (dist, hodnoty[int(j)])
            if nej:
                nalezene.append(nej[1])
        if len(nalezene) >= max(1, kusu // 2) and u["attr"]["trida"] != "service":
            nalezene.sort()
            voz, nakl = nalezene[len(nalezene) // 2]
            u["voz24"], u["nakladni"], u["voz24_odhad"] = int(voz), int(nakl), False
        else:
            voz = VOZ_ODHAD[u["attr"]["trida"]]
            u["voz24"] = int(voz * (0.4 if u["attr"]["rampa"] else 1))
            u["nakladni"], u["voz24_odhad"] = 5, True


# ---------------------------------------------------------------- křižovatky
def zkraceni(sit):
    """O kolik před uzlem končí pruh (kvůli ploše křižovatky)."""
    out = {}
    for node, inc in sit.u_uzlu.items():
        for k, c in inc:
            h = sit.od_uzlu(k, c)
            t = 0.0
            if len(inc) >= 3:
                for k2, c2 in inc:
                    if (k2, c2) == (k, c):
                        continue
                    h2 = sit.od_uzlu(k2, c2)
                    sinus = abs(h[0] * h2[1] - h[1] * h2[0])
                    if sinus > 0.25:
                        t = max(t, sit.useky[k2]["attr"]["sirka"] / 2 / max(sinus, 0.6) + 1.0)
            out[(k, c)] = min(t, 14.0, 0.45 * sit.useky[k]["L"])
    return out


def prednosti(sit, znacky_na_useku):
    """rizeni[(úsek, obraceně)] na konci stavu: hlavni / dej / stop / zprava / volno."""
    rizeni = {}
    for node, inc in sit.u_uzlu.items():
        prijezdy = sit.prijezdy(node)
        if len(inc) < 3:
            for st in prijezdy:
                rizeni[st] = "volno"
        else:
            def vaha(kc):
                u = sit.useky[kc[0]]
                return (RANK[u["attr"]["trida"]] - (0.5 if u["attr"]["rampa"] else 0), u["voz24"])

            kruh = [kc for kc in inc if sit.useky[kc[0]]["attr"]["kruhac"]]
            ranky = [vaha(kc)[0] for kc in inc]
            nejvyssi = max(ranky)
            hlavni, rovnocenne = set(), False
            if kruh:
                hlavni = {kc[0] for kc in kruh}
            else:
                top = [kc for kc in inc if vaha(kc)[0] == nejvyssi]
                if min(ranky) == nejvyssi:                      # všechny větve stejné třídy
                    silne = sorted(inc, key=lambda kc: -vaha(kc)[1])
                    if len(silne) >= 3 and vaha(silne[1])[1] >= 2 * vaha(silne[2])[1]:
                        hlavni = {silne[0][0], silne[1][0]}
                    else:
                        rovnocenne = True
                elif len(top) <= 2:
                    hlavni = {kc[0] for kc in top}
                else:                                           # tři a víc hlavních: nejpřímější dvojice
                    par = max(((a, b) for i, a in enumerate(top) for b in top[i + 1:]),
                              key=lambda p: (-float(np.dot(sit.od_uzlu(*p[0]), sit.od_uzlu(*p[1]))) > 0.8,
                                             vaha(p[0])[1] + vaha(p[1])[1]))
                    hlavni = {par[0][0], par[1][0]}
            for k, r in prijezdy:
                rizeni[(k, r)] = "zprava" if rovnocenne else "hlavni" if k in hlavni else "dej"
        for k, r in prijezdy:                                    # skutečná značka z OSM má přednost
            for s, typ in znacky_na_useku.get((k, r), []):
                if typ in ("stop", "give_way") and sit.useky[k]["L"] - s < 35:
                    rizeni[(k, r)] = "stop" if typ == "stop" else "dej"
    return rizeni


def body_na_usecich(sit, body):
    """Body z OSM, které leží na úsecích: {(úsek, obraceně): [(s po směru jízdy, typ)]}."""
    uzly_useku = collections.defaultdict(list)
    for k, u in enumerate(sit.useky):
        s = 0.0
        for i, n in enumerate(u["n"]):
            if i:
                s += math.dist(sit.pos[u["n"][i - 1]], sit.pos[n])
            if n in body:
                uzly_useku[n].append((k, s, i))
    out = collections.defaultdict(list)
    for n, mista in uzly_useku.items():
        t = body[n]
        typ = t.get("highway")
        smer = t.get("traffic_signals:direction") or t.get("direction")
        for k, s, i in mista:
            L = sit.useky[k]["L"]
            for r in (0, 1):
                if not sit.smi(k, r):
                    continue
                if typ in ("stop", "give_way", "traffic_signals"):
                    if smer in ("forward", "backward"):
                        # "forward" se vztahuje k cestě OSM; u sloučených úseků drží pořadí první cesta
                        if (smer == "backward") != bool(r):
                            continue
                    elif not sit.useky[k]["attr"]["jedno"] and ((L - s) > s) != bool(r):
                        continue                                  # platí pro bližší konec
                x = L - s if r else s
                if typ:
                    out[(k, r)].append((x, typ))
                if t.get("traffic_calming") in ("bump", "hump", "table", "cushion"):
                    out[(k, r)].append((x, "prah"))
    return out


def odboceni(sit, omezeni):
    """dal[(úsek, obraceně)] = [(cíl, typ, [[z pruhu, do pruhu]])]"""
    zakaz = collections.defaultdict(list)
    cesta_useku = collections.defaultdict(set)
    for k, u in enumerate(sit.useky):
        for w in u["ways"]:
            cesta_useku[w].add(k)
    for od, via, na, kind in omezeni:
        zakaz[via].append((cesta_useku.get(od, set()), cesta_useku.get(na, set()), kind))
    dal, pouzita = {}, []
    for k, u in enumerate(sit.useky):
        for r in (0, 1):
            if not sit.smi(k, r):
                continue
            node = sit.uzel_konce(k, r)
            h = sit.smer_jizdy(k, r)
            moznosti = []
            for k2, r2 in sit.vyjezdy(node):
                if (k2, r2) == (k, 1 - r):
                    continue
                h2 = sit.od_uzlu(k2, r2)
                uhel = math.degrees(math.atan2(h[0] * h2[1] - h[1] * h2[0], h[0] * h2[0] + h[1] * h2[1]))
                typ = "rovne" if abs(uhel) < 38 else "otocit" if abs(uhel) > 155 else "vlevo" if uhel > 0 else "vpravo"
                moznosti.append((uhel, typ, (k2, r2)))
            for od, na, kind in zakaz.get(node, []):
                if k not in od:
                    continue
                if kind.startswith("no_"):
                    zbyle = [m for m in moznosti if not (m[2][0] in na and (kind != "no_u_turn" or m[1] != "rovne"))]
                else:
                    zbyle = [m for m in moznosti if m[2][0] in na]
                if zbyle and len(zbyle) < len(moznosti):
                    pouzita.append((k, r, node, kind))
                    moznosti = zbyle
            if not moznosti and sit.smi(k, 1 - r):                # slepá ulice: otočit
                moznosti = [(180.0, "otocit", (k, 1 - r))]
            dal[(k, r)] = pridel_pruhy(sit, k, r, moznosti)
    return dal, pouzita


def pridel_pruhy(sit, k, r, moznosti):
    n = sit.pocet_pruhu(k, r)
    tag = sit.useky[k]["attr"]["turn_b" if r else "turn_f"]
    znacene = None
    if tag:
        lanes = [set(x.split(";")) for x in tag.split("|")][::-1]          # OSM zleva, my zprava
        if len(lanes) == n:
            znacene = lanes
    typy = [m[1] for m in moznosti]
    out = []
    for _uhel, typ, cil in sorted(moznosti, key=lambda m: m[0]):
        odkud = []
        if znacene:
            hledane = {"rovne": {"through"}, "vlevo": {"left", "slight_left", "sharp_left"},
                       "vpravo": {"right", "slight_right", "sharp_right"}, "otocit": {"reverse", "left"}}[typ]
            odkud = [i for i, z in enumerate(znacene) if z & hledane or (typ == "rovne" and z <= {"", "none"})]
        if not odkud:
            if n == 1 or len(moznosti) == 1:
                odkud = list(range(n))
            elif typ == "vpravo":
                odkud = [0] if "rovne" in typy else list(range(max(1, n // 2)))
            elif typ in ("vlevo", "otocit"):
                odkud = [n - 1] if "rovne" in typy else list(range(n // 2, n))
            else:
                odkud = list(range(n - 1)) if "vlevo" in typy and n >= 3 else list(range(n))
        m = sit.pocet_pruhu(*cil)
        if typ == "vpravo":
            dvojice = [[i, min(j, m - 1)] for j, i in enumerate(odkud)]
        elif typ in ("vlevo", "otocit"):
            dvojice = [[i, max(0, m - len(odkud) + j)] for j, i in enumerate(odkud)]
        else:
            dvojice = [[i, min(j, m - 1)] for j, i in enumerate(odkud)]
            if len(moznosti) == 1:                               # víc pruhů dál: rozšíření
                dvojice += [[odkud[-1], j] for j in range(len(odkud), m)]
        out.append((cil, typ, dvojice))
    if out:                                                      # žádný pruh nesmí zůstat bez pokračování
        rovne = next((o for o in out if o[1] == "rovne"), out[0])
        pouzite = {a for _c, _t, dv in out for a, _b in dv}
        m = sit.pocet_pruhu(*rovne[0])
        rovne[2].extend([i, min(i, m - 1)] for i in range(n) if i not in pouzite)
    return out


def silne_souvisla(dal):
    """Největší silně souvislá komponenta stavů (Tarjan bez rekurze)."""
    index, low, zas, na_zas, nej = {}, {}, [], set(), set()
    for start in dal:
        if start in index:
            continue
        fronta = [(start, iter(c for c, _t, _p in dal[start]))]
        index[start] = low[start] = len(index)
        zas.append(start)
        na_zas.add(start)
        while fronta:
            v, it = fronta[-1]
            w = next(it, None)
            if w is not None:
                if w not in index:
                    index[w] = low[w] = len(index)
                    zas.append(w)
                    na_zas.add(w)
                    fronta.append((w, iter(c for c, _t, _p in dal.get(w, []))))
                elif w in na_zas:
                    low[v] = min(low[v], index[w])
                continue
            fronta.pop()
            if fronta:
                p = fronta[-1][0]
                low[p] = min(low[p], low[v])
            if low[v] == index[v]:
                komp = set()
                while True:
                    x = zas.pop()
                    na_zas.discard(x)
                    komp.add(x)
                    if x == v:
                        break
                if len(komp) > len(nej):
                    nej = komp
    return nej


# ---------------------------------------------------------------- semafory
def yaw(vek):
    """Vektor v S-JTSK -> natočení v Unrealu (stupně)."""
    return round(math.degrees(math.atan2(-vek[1], vek[0])), 1)


def vpravo_od(h):
    return np.array([h[1], -h[0]])


def bod_stavu(sit, k, r, pred_koncem):
    """Bod a směr jízdy na stavu, `pred_koncem` metrů před jeho koncem."""
    L = sit.useky[k]["L"]
    s = pred_koncem if r else L - pred_koncem
    line = sit.linie[k]
    p = line.interpolate(s)
    a, b = line.interpolate(max(s - 1, 0)), line.interpolate(min(s + 1, L))
    h = unit((b.x - a.x, b.y - a.y))
    return np.array([p.x, p.y]), -h if r else h


def prekazky(sit):
    povrch = [i for i, u in enumerate(sit.useky) if not u["attr"]["tunel"]]
    koleje = []
    cesta = HERE / "koleje.json"
    if cesta.exists():
        for k in json.loads(cesta.read_text(encoding="utf-8"))["koleje"]:
            b = np.array(k["body"], float).reshape(-1, 2)
            koleje.append(LineString(np.column_stack(z_ue(b[:, 0], b[:, 1]))))
    return Prekazky([sit.linie[i] for i in povrch], [sit.useky[i]["attr"]["sirka"] / 2 for i in povrch],
                    koleje, 0.2, 1.5)


def volne_misto(prek, bod, ven, podel):
    """Nejbližší místo pro sloupek: dál od vozovky (vektor ven) nebo podél ní (vektor podel)."""
    posuny = sorted(((a, b) for a in (0, 0.5, 1.0, 1.6, 2.4, 3.4, 4.8) for b in (0, 1.0, -1.0, 2.0, -2.0, 4.0, 6.0, -4.0)),
                    key=lambda t: t[0] + abs(t[1]) * 0.8)
    for a, b in posuny:
        p = bod + ven * a + podel * b
        if prek.volno(p):
            return p
    return bod


def semafory(sit, body, zkr, casti_hry):
    prek = prekazky(sit)
    na_siti = {}                                                 # uzel OSM -> [(úsek, s)]
    for k, u in enumerate(sit.useky):
        s = 0.0
        for i, n in enumerate(u["n"]):
            if i:
                s += math.dist(sit.pos[u["n"][i - 1]], sit.pos[n])
            t = body.get(n)
            if t and (t.get("highway") == "traffic_signals" or t.get("crossing") == "traffic_signals"
                      or t.get("crossing:signals") == "yes"):
                na_siti.setdefault(n, []).append((k, s))
    ids = list(na_siti)
    rodic = list(range(len(ids)))

    def najdi(i):
        while rodic[i] != i:
            rodic[i] = rodic[rodic[i]]
            i = rodic[i]
        return i

    if ids:
        pts = shapely.points(np.array([sit.pos[n] for n in ids]))
        strom = shapely.STRtree(pts)
        for i, p in enumerate(pts):
            for j in strom.query(p, predicate="dwithin", distance=38):
                rodic[najdi(int(j))] = najdi(i)
    shluky = collections.defaultdict(list)
    for i, n in enumerate(ids):
        shluky[najdi(i)].append(n)

    krizovatky_uzly = [n for n, inc in sit.u_uzlu.items()
                       if sum(sit.useky[k]["attr"]["trida"] != "service" for k, _c in inc) >= 3]
    kpts = shapely.points(np.array([sit.pos[n] for n in krizovatky_uzly]))
    kstrom = shapely.STRtree(kpts)

    out, rizeni, uvnitr = [], {}, set()
    for clen in shluky.values():
        auta = any(body[n].get("highway") == "traffic_signals" for n in clen)
        J = set()
        if auta:
            for n in clen:
                for j in kstrom.query(Point(*sit.pos[n]), predicate="dwithin", distance=30):
                    J.add(krizovatky_uzly[int(j)])
        prijezdy = {}                                            # stav -> vzdálenost stopčáry před koncem
        if J:
            for node in J:
                for k, r in sit.prijezdy(node):
                    jiny = sit.uzel_konce(k, 1 - r)
                    if jiny in J and sit.useky[k]["L"] < 60:
                        uvnitr.add((k, r))                       # spojka uvnitř křižovatky
                        continue
                    stop = max(zkr[(k, 1 - r)], 3.0)
                    for n in clen:
                        if body[n].get("highway") != "traffic_signals":
                            continue
                        for k2, s in na_siti[n]:
                            pred = s if r else sit.useky[k]["L"] - s
                            if k2 == k and 2.0 < pred < 45:
                                stop = pred
                    prijezdy[(k, r)] = min(stop, sit.useky[k]["L"] - 0.5)
        else:
            for n in clen:
                k, s = na_siti[n][0]
                for r in (0, 1):
                    if sit.smi(k, r):
                        pred = (s if r else sit.useky[k]["L"] - s)
                        prijezdy.setdefault((k, r), pred + (3.0 if body[n].get("highway") == "crossing" else 0.0))
        if not prijezdy:
            continue

        def osa(h):
            return math.degrees(math.atan2(h[1], h[0])) % 180

        hlavni = max(prijezdy, key=lambda st: sit.useky[st[0]]["voz24"])
        osa0 = osa(sit.smer_jizdy(*hlavni))

        def skupina_smeru(h):
            d = abs(osa(h) - osa0)
            return 0 if min(d, 180 - d) < 42 else 1

        sk = {st: (skupina_smeru(bod_stavu(sit, st[0], st[1], prijezdy[st])[1]) if J else 0) for st in prijezdy}
        dve = bool(J) and any(v == 1 for v in sk.values())
        kid = len(out)
        if dve:
            cyklus = 80
            i0 = max(sit.useky[s[0]]["voz24"] for s in prijezdy if sk[s] == 0)
            i1 = max(sit.useky[s[0]]["voz24"] for s in prijezdy if sk[s] == 1)
            g0 = int(round(min(46, max(20, 66 * i0 / (i0 + i1)))))
            faze = [{"id": 0, "typ": "auta", "zelena": [0, g0]}, {"id": 1, "typ": "auta", "zelena": [g0 + 7, 73]}]
        else:
            cyklus = 60
            faze = [{"id": 0, "typ": "auta", "zelena": [0, 38]}]
        stred = np.mean([sit.pos[n] for n in (J or clen)], axis=0)

        navestidla = []

        def hlava(bod, smer_celem, model, skupina, stav=None):
            x, y = ue(*bod)
            h = {"x": x, "y": y, "yaw": yaw(smer_celem), "model": model, "skupina": skupina}
            if stav:
                h["usek"], h["obracene"] = stav
            navestidla.append(h)

        for st, stop in prijezdy.items():
            k, r = st
            a = sit.useky[k]["attr"]
            p, h = bod_stavu(sit, k, r, stop)
            bok = vpravo_od(h)
            strany = (1, -1) if a["jedno"] and sit.pocet_pruhu(k, r) >= 2 else (1,)
            for strana in strany:
                kraj = p + bok * strana * (a["sirka"] / 2 + 0.6)
                hlava(volne_misto(prek, kraj, bok * strana, -h), -h, "semafor_auta", sk[st], st)
            rizeni[st] = (kid, sk[st], stop)

        chodci = {}
        for n in clen:
            t = body[n]
            if not (t.get("crossing") == "traffic_signals" or t.get("crossing:signals") == "yes"):
                continue
            k, s = na_siti[n][0]
            a, b = sit.linie[k].interpolate(max(s - 1, 0)), sit.linie[k].interpolate(min(s + 1, sit.useky[k]["L"]))
            h = unit((b.x - a.x, b.y - a.y))
            if dve:
                krizi = skupina_smeru(h)                         # přes kterou skupinu se jde
                jina = faze[1 - krizi]["zelena"]
                gid = 2 + krizi
                zel = [jina[0] + 1, max(jina[0] + 8, jina[1] - 6)]
            else:
                gid, zel = 1, [43, 52]
            chodci[gid] = zel
            p = sit.pos[n]
            bok = vpravo_od(h) * (sit.useky[k]["attr"]["sirka"] / 2 + 0.7)
            ven = unit(bok)
            for strana in (1, -1):
                hlava(volne_misto(prek, p + bok * strana, ven * strana, h), -bok * strana, "semafor_chodci", gid)
        faze += [{"id": g, "typ": "chodci", "zelena": z} for g, z in sorted(chodci.items())]
        x, y = ue(*stred)
        zaznam = {"id": kid, "x": x, "y": y, "cyklus": cyklus, "posun": (kid * 17) % cyklus,
                  "skupiny": faze, "navestidla": navestidla}
        mc = casti_hry(stred)
        if mc:
            zaznam["mc"] = mc
        out.append(zaznam)
    return out, rizeni, uvnitr - set(rizeni)


# ---------------------------------------------------------------- výstup
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pbf")
    args = ap.parse_args()
    t0 = time.time()
    casti = mestske_casti()
    strom_mc = shapely.STRtree([p for _n, p in casti])

    def casti_hry(p):
        j = strom_mc.query(Point(*ue(*p)), predicate="intersects")
        return casti[int(j[0])][0] if len(j) else None

    ways, pos, body, omezeni = nacti_osm(pbf(args.pbf))
    ways = v_brne(pos, ways, casti)
    useky = postav_graf(ways, pos, omezeni)
    sit = Sit(useky, pos)
    prirad_intenzity(sit, intenzity())
    zkr = zkraceni(sit)
    na_usecich = body_na_usecich(sit, body)
    rizeni = prednosti(sit, na_usecich)
    dal, pouzita = odboceni(sit, omezeni)
    signaly, rizeni_sem, uvnitr = semafory(sit, body, zkr, casti_hry)
    zastavba = Zastavba(pbf(args.pbf))
    for st in uvnitr:                                            # za stopčárou už se uvnitř nezastavuje
        rizeni[st] = "volno"
    omezene = {(k, r): kind for k, r, _n, kind in pouzita}
    hlavni = silne_souvisla(dal)

    uzly, cislo_uzlu = [], {}

    def uzel(n):
        if n not in cislo_uzlu:
            cislo_uzlu[n] = len(uzly)
            x, y = ue(*pos[n])
            uzly.append([x, y])
        return cislo_uzlu[n]

    ven = []
    for k, u in enumerate(useky):
        a = u["attr"]
        z = {"a": uzel(u["n"][0]), "b": uzel(u["n"][-1]), "trida": a["trida"], "v": a["v"],
             "sirka": int(round(a["sirka"] * 100)), "vpred": a["vpred"], "vzad": a["vzad"],
             "delka": int(round(u["L"] * 100)), "voz24": u["voz24"], "body": ue_body(u["xy"])}
        if u["voz24_odhad"]:
            z["voz24_odhad"] = True
        if u["nakladni"]:
            z["nakladni"] = u["nakladni"]
        for klic in ("rampa", "uzka", "tunel", "most", "kruhac", "zona30", "jen_cil"):
            if a[klic]:
                z[klic] = True
        if a["nazev"]:
            z["nazev"] = a["nazev"]
        mc = casti_hry(sit.linie[k].interpolate(0.5, normalized=True).coords[0])
        if mc:
            z["mc"] = mc
        silnice_druh, obec = a["druh_lim"]
        if obec is None:                                        # dálnice vede obcí bez značky Obec
            obec = silnice_druh != "dalnice" and (a["trida"] in ("residential", "living_street")
                                                  or zastavba.v_obci(sit.linie[k]))
        zakon = limit_zakonny(silnice_druh, obec)
        vpred_l, vzad_l = (x or zakon for x in a["lim"])
        z["limit"] = vpred_l
        if a["vzad"] and vzad_l != vpred_l:
            z["limit_zpet"] = vzad_l
        if a["lim"][0]:
            z["limit_znacka"] = True
        if obec:
            z["obec"] = True
        if not a["v_tag"] and a["trida"] not in ("service", "living_street") and not a["rampa"]:
            z["v"] = vpred_l
        v_siti = (1 if (k, 0) in hlavni else 0) + (2 if (k, 1) in hlavni else 0)
        z["sit"] = v_siti
        prechody, prahy = set(), set()
        for r in (0, 1):
            for s, typ in na_usecich.get((k, r), []):
                x = int(round((u["L"] - s if r else s) * 100))
                if typ == "crossing":
                    prechody.add(x)
                elif typ == "prah":
                    prahy.add(x)
        if prechody:
            z["prechody"] = sorted(prechody)
        if prahy:
            z["prahy"] = sorted(prahy)
        for r, konec, zacatek_konec, klic_r, klic_d in ((0, 1, 0, "rizeni_b", "dal_b"), (1, 0, 1, "rizeni_a", "dal_a")):
            if not sit.smi(k, r):
                continue
            zaz = {"typ": rizeni.get((k, r), "volno"), "stop": int(round(zkr[(k, konec)] * 100))}
            if (k, r) in rizeni_sem:
                kid, skup, stop = rizeni_sem[(k, r)]
                zaz = {"typ": "semafor", "stop": int(round(stop * 100)), "krizovatka": kid, "skupina": skup}
            elif zaz["typ"] in ("stop", "dej"):
                for s, typ in na_usecich.get((k, r), []):
                    if typ in ("stop", "give_way") and 0 < u["L"] - s < 35:
                        zaz["stop"] = int(round((u["L"] - s) * 100))
            if (k, r) in omezene:
                zaz["omezeni"] = omezene[(k, r)]
            z[klic_r] = zaz
            z[klic_d] = [[c[0], c[1], typ, dvojice] for c, typ, dvojice in dal[(k, r)]]
        ven.append(z)

    spolecne = {"zdroj": "© přispěvatelé OpenStreetMap (ODbL); intenzity BKOM, data.brno.cz (CC BY 4.0); upraveno",
                "licence": "ODbL 1.0", "stazeno": time.strftime("%Y-%m-%d")}
    uloz_json(HERE / "sit.json", {**spolecne, "denni_prubeh_procenta": DEN, "uzly": uzly, "useky": ven})
    uloz_json(HERE / "semafory.json", {**spolecne,
              "poznamka": "polohy z OSM; fázové plány jsou odhad", "zluta_s": 3, "cervenozluta_s": 2,
              "krizovatky": signaly})
    km = sum(u["L"] for u in useky) / 1000
    print(f"{len(ways)} cest -> {len(useky)} úseků, {km:.0f} km, uzlů {len(uzly)}")
    print(f"intenzita z BKOM na {sum(not u['voz24_odhad'] for u in useky)} úsecích "
          f"({sum(u['L'] for u in useky if not u['voz24_odhad']) / 1000:.0f} km)")
    print(f"omezení odbočení použito {len(pouzita)} z {len(omezeni)}")
    stavu = sum(sit.smi(k, r) for k in range(len(useky)) for r in (0, 1))
    print(f"hlavní souvislá síť: {len(hlavni)} z {stavu} stavů")
    print(f"semafory: {len(signaly)} řízených míst, {sum(len(s['navestidla']) for s in signaly)} návěstidel")
    print("řízení na koncích:", dict(collections.Counter(
        u[k]["typ"] for u in ven for k in ("rizeni_a", "rizeni_b") if k in u)))
    print(f"hotovo za {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
