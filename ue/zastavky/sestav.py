#!/usr/bin/env python3
"""Sestaví zastávky MHD: stanoviště, nástupiště s hranami a mobiliář v S-JTSK (EPSG:5514).

    python stahni.py     # jednou, do .cache/
    python sestav.py     # zapíše zastavky.geojson, nastupiste.geojson, mobiliar.geojson

Popis formátu je v README.md. Jen standardní knihovna Pythonu.
"""
import collections
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, ".cache")
DPMB = os.path.join(HERE, "..", "dpmb")
sys.path.insert(0, DPMB)
import build_dpmb as B  # noqa: E402

ORIGIN = (-598000.0, -1160000.0)

# výšky nástupní hrany nad vozovkou / temenem kolejnice v metrech (odhad podle druhu)
VYSKA = {"tram": 0.20, "bus": 0.16}
# polovina šířky vozovky, když ji OSM neuvádí
POL_SIRKY = {"motorway": 4.0, "trunk": 4.0, "primary": 4.0, "secondary": 3.75, "tertiary": 3.5,
             "unclassified": 3.0, "residential": 3.0, "living_street": 2.75, "service": 2.75,
             "busway": 3.25, "bus_guideway": 3.0, "pedestrian": 3.0, "road": 3.0}
AUTA = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential",
        "motorway_link", "trunk_link", "primary_link", "secondary_link", "tertiary_link"}
# městské části, kde už stojí nové antracitové přístřešky (výměna 2023 a 2026)
NOVE_MC = {"Brno-střed", "Brno-Žabovřesky"}


# ---------------------------------------------------------------- vektory
def add(a, b, k=1.0):
    return (a[0] + b[0] * k, a[1] + b[1] * k)


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


def norm(a):
    n = math.hypot(*a)
    return (a[0] / n, a[1] / n) if n > 1e-9 else (1.0, 0.0)


def right(t):
    """Pravá normála směru jízdy (souřadnice E, N)."""
    return (t[1], -t[0])


def yaw_ue(v):
    """Směr v rovině (E, N) -> yaw v Unrealu ve stupních (X východ, Y jih)."""
    return round(math.degrees(math.atan2(-v[1], v[0])), 1)


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def clip(v, a, b):
    return max(a, min(b, v))


def ll(lat, lon):
    return B.sjtsk(lat, lon)


class Grid:
    def __init__(self, cell=50.0):
        self.cell, self.d = cell, collections.defaultdict(list)

    def add(self, p, item):
        self.d[(int(p[0] // self.cell), int(p[1] // self.cell))].append(item)

    def near(self, p, r):
        c = self.cell
        for i in range(int((p[0] - r) // c), int((p[0] + r) // c) + 1):
            for j in range(int((p[1] - r) // c), int((p[1] + r) // c) + 1):
                yield from self.d.get((i, j), ())


class Line:
    """Lomená čára s délkovým parametrem s; s0 je hodnota v prvním bodě."""

    def __init__(self, pts, s0=0.0):
        self.p = pts
        self.s = [s0]
        for a, b in zip(pts, pts[1:]):
            self.s.append(self.s[-1] + dist(a, b))

    def project(self, q):
        """(s, příčná vzdálenost; kladná vpravo)"""
        best = None
        n = len(self.p) - 1
        for i, (a, b) in enumerate(zip(self.p, self.p[1:])):
            d = sub(b, a)
            L = math.hypot(*d)
            if L < 1e-6:
                continue
            t = (d[0] / L, d[1] / L)
            u = dot(sub(q, a), t)
            lo, hi = (-1e9 if i == 0 else 0.0), (1e9 if i == n - 1 else L)
            u = clip(u, lo, hi)
            f = add(a, t, u)
            e = dist(q, f)
            if best is None or e < best[0]:
                best = (e, self.s[i] + u, math.copysign(e, dot(sub(q, f), right(t))))
        return best[1], best[2]

    def at(self, s):
        """(bod, směr) v délce s; za konci pokračuje rovně."""
        i = 0
        while i < len(self.p) - 2 and self.s[i + 1] < s:
            i += 1
        t = norm(sub(self.p[i + 1], self.p[i]))
        return add(self.p[i], t, s - self.s[i]), t

    def point(self, s, lat):
        p, t = self.at(s)
        return add(p, right(t), lat)


# ---------------------------------------------------------------- jízdní řád
def load_dpmb():
    d = json.load(open(os.path.join(DPMB, "dpmb.json"), encoding="utf-8"))

    def en(x, y):
        return (x / 100 + ORIGIN[0], -y / 100 + ORIGIN[1])

    shapes = []
    for t in d["trasy"]:
        b = t["body"]
        shapes.append(Line([en(b[i], b[i + 1]) for i in range(0, len(b), 2)]))
    jizd = collections.Counter(v for v, _ in d["jizdy"]["vsedni"])
    jine = collections.Counter(v for k in ("sobota", "nedele") for v, _ in d["jizdy"][k])

    stops = [dict(i=i, nazev=z["nazev"], mc=z.get("mc"), xy=(z["x"], z["y"]), p=en(z["x"], z["y"]),
                  druhy=set(), linky=set(), odjezdu=0, smery=[], cile=collections.Counter())
             for i, z in enumerate(d["zastavky"])]
    for v, vz in enumerate(d["vzory"]):
        linka = d["linky"][vz["linka"]]
        line = shapes[vz["trasa"]]
        vaha = jizd[v] + 0.01 * jine[v]
        n = len(vz["zastavky"])
        for k, (i, cm) in enumerate(zip(vz["zastavky"], vz["vzdalenost"])):
            z = stops[i]
            z["druhy"].add(linka["typ"])
            z["linky"].add(linka["cislo"])
            if k < n - 1:
                z["odjezdu"] += jizd[v]
                z["cile"][(linka["cislo"], vz["cil"])] += jizd[v] + jine[v]
            s = cm / 100
            L = line.s[-1]
            a = line.at(clip(s - 12, 0, max(L - 24, 0)))[0]
            b = line.at(clip(s + 12, min(24, L), L))[0]
            if dist(a, b) > 1:
                z["smery"].append((norm(sub(b, a)), vaha))
    for z in stops:
        sm = z["smery"] or [((1.0, 0.0), 1)]
        hlavni = max(sm, key=lambda m: sum(w for v, w in sm if dot(v, m[0]) > 0.5))[0]
        z["smer"] = norm((sum(v[0] * w for v, w in sm if dot(v, hlavni) > 0.5),
                          sum(v[1] * w for v, w in sm if dot(v, hlavni) > 0.5)))
    return d, stops


def gtfs_ids(stops):
    """Přiřadí stanovištím stop_id z GTFS (stabilní klíč pro ruční opravy)."""
    z = B.fetch_gtfs(CACHE)
    by_xy = collections.defaultdict(list)
    for s in B.read_csv(z, "stops.txt"):
        if s["stop_id"].endswith("N") or s.get("location_type") == "1":
            continue
        xy = B.ue_xy(B.Metric.m(float(s["stop_lon"]), float(s["stop_lat"])), ORIGIN)
        by_xy[(s["stop_name"], xy)].append(s["stop_id"])
    for st in stops:
        ids = by_xy.get((st["nazev"], st["xy"]))
        st["stop_id"] = sorted(ids)[0] if ids else None


# ---------------------------------------------------------------- OpenStreetMap
def klic(nazev):
    n = nazev.lower().replace("náměstí", "nám").replace("nádraží", "nádr")
    n = re.sub(r"\s*-\s*smyčka$", "", n)
    return re.sub(r"[\s.,\-–]+", "", n)


def load_json(name):
    with open(os.path.join(CACHE, name), encoding="utf-8") as f:
        return json.load(f)


def load_osm():
    nodes, plats, shelters = [], [], []
    g_nodes, g_plats, g_shel = Grid(), Grid(), Grid()
    for e in load_json("osm_stops.json")["elements"]:
        t = e.get("tags", {})
        if e["type"] == "node":
            p = ll(e["lat"], e["lon"])
            geom = [p]
        elif e["type"] == "way" and e.get("geometry"):
            geom = [ll(g["lat"], g["lon"]) for g in e["geometry"]]
            p = (sum(x for x, _ in geom) / len(geom), sum(y for _, y in geom) / len(geom))
        else:
            continue
        o = dict(id=f"{e['type'][0]}{e['id']}", tags=t, p=p, geom=geom, type=e["type"])
        is_plat = (t.get("public_transport") == "platform" or t.get("railway") in ("platform", "platform_edge")
                   or t.get("highway") in ("platform", "bus_stop"))
        if t.get("amenity") == "shelter":
            if t.get("shelter_type") not in (None, "public_transport", "weather_shelter", "sun_shelter"):
                continue
            shelters.append(o)
            g_shel.add(p, o)
        elif is_plat and t.get("train") != "yes":
            if e["type"] == "node":
                if t.get("public_transport") == "platform" or t.get("highway") == "bus_stop":
                    nodes.append(o)
                    g_nodes.add(p, o)
            else:
                plats.append(o)
                body = Line(geom).s[-1]
                n = max(1, int(body / 2))
                line = Line(geom)
                o["body"] = [line.at(body * k / n)[0] for k in range(n + 1)]
                o["area"] = len(geom) > 3 and dist(geom[0], geom[-1]) < 0.1
                for q in o["body"][:: max(1, len(o["body"]) // 12)]:
                    g_plats.add(q, o)
    return g_nodes, g_plats, g_shel


class Ways:
    """Osy kolejí a silnic po úsecích, propojené přes společné body."""

    def __init__(self):
        self.grid = Grid()
        self.adj = collections.defaultdict(list)
        for e in load_json("osm_ways.json")["elements"]:
            t = e.get("tags", {})
            if e["type"] != "way" or not e.get("geometry"):
                continue
            if t.get("service") in ("parking_aisle", "driveway", "drive-through", "yard", "siding"):
                continue
            kind = "tram" if t.get("railway") == "tram" else t.get("highway")
            keys = [(g["lat"], g["lon"]) for g in e["geometry"]]
            pts = [ll(*k) for k in keys]
            for i in range(len(pts) - 1):
                a, b = pts[i], pts[i + 1]
                L = dist(a, b)
                if L < 0.05:
                    continue
                seg = (a, b, keys[i], keys[i + 1], kind, t)
                n = int(L / 25) + 1
                for k in range(n + 1):
                    self.grid.add(add(a, sub(b, a), k / n), seg)
                self.adj[keys[i]].append((keys[i + 1], b, kind == "tram"))
                self.adj[keys[i + 1]].append((keys[i], a, kind == "tram"))

    def near(self, p, r):
        seen = set()
        for seg in self.grid.near(p, r + 13):    # úsek je v mřížce po bodech nejvýš 25 m od sebe
            if id(seg) in seen:
                continue
            seen.add(id(seg))
            a, b = seg[0], seg[1]
            d = sub(b, a)
            u = clip(dot(sub(p, a), d) / dot(d, d), 0, 1)
            q = add(a, d, u)
            e = dist(p, q)
            if e <= r:
                yield e, q, seg

    def walk(self, key, pt, t, tram, length):
        """Body dál po síti od uzlu key směrem t, nejrovnější pokračování."""
        out, used, total = [], {key}, 0.0
        while total < length:
            best = None
            for k2, p2, is_tram in self.adj[key]:
                if k2 in used or is_tram != tram:
                    continue
                c = dot(norm(sub(p2, pt)), t)
                if c > 0.7 and (best is None or c > best[0]):
                    best = (c, k2, p2)
            if not best:
                break
            _, key, p2 = best
            used.add(key)
            total += dist(pt, p2)
            t, pt = norm(sub(p2, pt)), p2
            out.append(p2)
        return out

    def axis(self, p, smer, tram, cos=0.7, radius=30.0):
        """Osa, u které stanoviště leží (přednostně po pravé straně). Vrací (Line, kind, tags)."""
        best = None
        for e, q, seg in self.near(p, radius):
            a, b, ka, kb, kind, tags = seg
            if (kind == "tram") != tram:
                continue
            t = norm(sub(b, a))
            c = dot(t, smer)
            if abs(c) < cos:
                continue
            proti = tags.get("oneway") == ("yes" if c < 0 else "-1")     # jednosměrka opačným směrem
            if c < 0:
                a, b, ka, kb, t = b, a, kb, ka, (-t[0], -t[1])
            lat = dot(sub(p, q), right(t))
            score = e + (0 if lat >= -0.8 else 8 if lat > -3.5 and tram else 20) + (3 if kind in ("service", "pedestrian") else 0) \
                + 6 * (1 - abs(c)) + (15 if proti else 0)
            if tram and any(sg[4] == "tram" and 1.8 < dot(sub(q2, q), right(t)) < 3.9
                            and abs(dot(norm(sub(sg[1], sg[0])), t)) > 0.95 for _, q2, sg in self.near(q, 4.0)):
                score += 12     # vpravo je hned další kolej, nástupiště by se tam nevešlo
            if best is None or score < best[0]:
                best = (score, q, a, b, ka, kb, kind, tags, t)
        if best is None:
            return None
        _, q, a, b, ka, kb, kind, tags, t = best
        ahead = self.walk(kb, b, t, tram, 90)
        back = self.walk(ka, a, (-t[0], -t[1]), tram, 90)
        pts = list(reversed(back)) + [a, b] + ahead
        line = Line(pts)
        sq = line.project(q)[0]
        return Line(pts, -sq), kind, tags


# ---------------------------------------------------------------- přiřazení OSM uzlů
def match_nodes(stops, g_nodes):
    pary = []
    for z in stops:
        t = z["smer"]
        for o in g_nodes.near(z["p"], 60):
            d = dist(z["p"], o["p"])
            if d > 60 or klic(o["tags"].get("name", "")) != klic(z["nazev"]):
                continue
            tags = o["tags"]
            tram = "tram" in z["druhy"]
            kolej = tags.get("tram") == "yes"
            silnice = tags.get("bus") == "yes" or tags.get("trolleybus") == "yes"
            druh = 25 if (tram and silnice and not kolej) or (not tram and kolej and not silnice) else 0
            # uzel proti směru jízdy vlevo od stanoviště patří opačnému směru
            vlevo = dot(sub(o["p"], z["p"]), right(t))
            pary.append((d + druh + (20 if vlevo < -6 else 0), z["i"], o["id"], z, o))
    pary.sort(key=lambda p: p[:3])
    used, out = {}, {}
    for skore, i, oid, z, o in pary:
        if i in out:
            continue
        if oid in used and dist(used[oid]["p"], z["p"]) > 8:
            continue
        out[i] = o
        used.setdefault(oid, z)
    return out


# ---------------------------------------------------------------- nástupiště
def sirka_silnice(kind, tags):
    lanes = tags.get("lanes", "")
    if lanes.isdigit() and int(lanes) > 0:
        return clip(int(lanes) * 1.6, 2.75, 7.0)
    return POL_SIRKY.get(kind, 3.0)


def platforma(z, ways, node, g_plats):
    """Geometrie jednoho nástupiště: osa, hrana (odstup a rozsah), šířka, typ."""
    tram = "tram" in z["druhy"]
    p = node["p"] if node else z["p"]
    ax = None
    for t, cos, r in ((tram, 0.75, 22), (tram, 0.5, 35), (not tram, 0.75, 30), (not tram, 0.4, 45)):
        ax = ways.axis(p, z["smer"], t, cos, r)
        if ax:
            break
    odhad = []
    if ax:
        line, kind, tags = ax
    else:
        line, kind, tags = Line([add(p, z["smer"], -30), add(p, z["smer"], 30)]), "residential", {}
        line = Line([add(line.p[0], right(z["smer"]), -3), add(line.p[1], right(z["smer"]), -3)], -30)
        odhad.append("osa")
    koleje = kind == "tram"
    sp, latp = line.project(p)

    # nástupiště nakreslené v OSM po pravé straně
    best, seen = None, set()
    for o in g_plats.near(p, 45):
        if o["id"] in seen:
            continue
        seen.add(o["id"])
        pts = [line.project(q) for q in o["body"]]
        pts = [(s, lat) for s, lat in pts if 0.3 < lat < 13 and abs(s - sp) < 90]
        if len(pts) < 2:
            continue
        s0, s1 = min(s for s, _ in pts), max(s for s, _ in pts)
        if not (s0 - 15 <= sp <= s1 + 15) or s1 - s0 < 5:
            continue
        lats = sorted(lat for _, lat in pts)
        near = lats[len(lats) // 10]
        jmeno = o["tags"].get("name")
        skore = near + (0 if not jmeno or klic(jmeno) == klic(z["nazev"]) else 8)
        if best is None or skore < best[0]:
            best = (skore, s0, s1, lats, o)
    plat = None
    if best:
        _, s0, s1, lats, o = best
        plat = dict(s0=s0, s1=s1, near=lats[len(lats) // 10], med=lats[len(lats) // 2], far=lats[-1],
                    area=o["area"], id=o["id"], tags=o["tags"])

    typ = "chodnik"
    if koleje:
        kand = plat["near"] if plat else (latp if node and latp > 0.6 else None)
        if kand is not None and kand > 4.8:
            typ, e = "z_vozovky", kand - 0.8          # mezi kolejí a chodníkem je jízdní pruh
        else:
            e = 1.30
            if kand is None:
                odhad.append("hrana")
    else:
        hw = sirka_silnice(kind, tags)
        if plat and plat["area"]:
            e = plat["near"]
        elif node and latp >= 2.2:
            e = latp - 0.6
        elif plat:
            e = plat["med"] - 1.0
        else:
            e = hw
            odhad.append("hrana")
        e = clip(e, 2.6, 10.0)

    vytizena = z["odjezdu"] >= 150
    delka = (45.0 if vytizena else 35.0) if tram else (25.0 if vytizena else 19.0)
    if plat and 8 <= plat["s1"] - plat["s0"] <= 130:
        s0, s1 = max(plat["s0"], sp - 90), min(plat["s1"], sp + 90)
    else:
        s1 = sp + 2.5
        s0 = s1 - delka
        odhad.append("delka")
    s_sign = clip(sp, s0 + 0.8, s1 - 0.8) if node else s1 - 1.5

    if plat and plat["area"]:
        sirka = clip(plat["far"] - e, 1.5, 9.0)
    else:
        sirka = 2.5
        odhad.append("sirka")

    if koleje and typ == "chodnik":
        silnice = []
        for s in (s0 + (s1 - s0) * 0.3, s_sign, s0 + (s1 - s0) * 0.7):
            c, t = line.at(s)
            probe = add(c, right(t), e + 5.0)
            for _, q, seg in ways.near(probe, 8.0):
                a, b, _, _, k2, tg = seg
                if k2 not in AUTA or abs(dot(norm(sub(b, a)), t)) < 0.8:
                    continue
                lat = dot(sub(q, c), right(t))
                if e + 1.5 < lat < e + max(10.0, sirka + 6.0):
                    silnice.append(lat - sirka_silnice(k2, tg) - e)
        silnice = [w for w in silnice if 0.8 <= w <= 9]
        if silnice:
            typ = "ostruvek"
            if not (plat and plat["area"]):
                sirka = clip(min(silnice), 1.6, 6.0)
    if node and node["tags"].get("name") is None:
        odhad.append("poloha")
    if not node:
        odhad.append("poloha")
    return dict(z=z, line=line, koleje=koleje, typ=typ, e=e, s0=s0, s1=s1, s_sign=s_sign, sirka=sirka,
                node=node, plat=plat, odhad=odhad)


def slouc(platformy):
    """Stanoviště se stejným názvem na téže hraně sdílejí jedno nástupiště."""
    podle = collections.defaultdict(list)
    for pf in platformy:
        podle[klic(pf["z"]["nazev"])].append(pf)
    out = []
    for skupina in podle.values():
        skupina.sort(key=lambda p: (-p["z"]["odjezdu"], p["z"]["i"]))
        hlavni = []
        for pf in skupina:
            sign = pf["line"].point(pf["s_sign"], pf["e"])
            for h in hlavni:
                s, lat = h["line"].project(sign)
                t = h["line"].at(s)[1]
                if dot(t, pf["z"]["smer"]) > 0.7 and abs(lat - h["e"]) < 2.2 and h["s0"] - 6 < s < h["s1"] + 6:
                    h["s0"] = min(h["s0"], s - (pf["s_sign"] - pf["s0"]))
                    h["s1"] = max(h["s1"], s + (pf["s1"] - pf["s_sign"]))
                    h["clenove"].append((pf["z"], clip(s, h["s0"] + 0.8, h["s1"] - 0.8), pf["node"]))
                    break
            else:
                pf["clenove"] = [(pf["z"], pf["s_sign"], pf["node"])]
                hlavni.append(pf)
        out += hlavni
    out.sort(key=lambda p: p["z"]["i"])
    return out


def rozdel_ostruvky(pfs):
    """Dvě protisměrná nástupiště na společném ostrůvku si rozdělí šířku napůl."""
    g = Grid(60)
    for pf in pfs:
        g.add(pf["line"].point((pf["s0"] + pf["s1"]) / 2, pf["e"]), pf)
    nove = []
    for pf in pfs:
        mid = pf["line"].point((pf["s0"] + pf["s1"]) / 2, pf["e"])
        t = pf["line"].at((pf["s0"] + pf["s1"]) / 2)[1]
        w = pf["sirka"]
        for o in g.near(mid, 60):
            if o is pf:
                continue
            for k in (0.2, 0.5, 0.8):
                s_o = o["s0"] + (o["s1"] - o["s0"]) * k
                q = o["line"].point(s_o, o["e"])
                s, lat = pf["line"].project(q)
                if (pf["s0"] <= s <= pf["s1"] and dot(t, o["line"].at(s_o)[1]) < -0.8
                        and pf["e"] + 1.0 < lat < pf["e"] + w + 1.5):
                    w = min(w, max(1.2, (lat - pf["e"]) / 2))
        nove.append(w)
    for pf, w in zip(pfs, nove):
        pf["sirka"] = w


def posun_k_pristresku(pfs, g_shel):
    """Když se nastupuje přes pruh a přístřešek stojí za odhadnutou hranou, hrana patří k jeho chodníku."""
    for pf in pfs:
        if pf["typ"] != "z_vozovky" or pf["plat"]:
            continue
        mid = pf["line"].point((pf["s0"] + pf["s1"]) / 2, pf["e"])
        lats = []
        for o in g_shel.near(mid, (pf["s1"] - pf["s0"]) / 2 + 20):
            s, lat = pf["line"].project(o["p"])
            if pf["s0"] - 8 <= s <= pf["s1"] + 8 and pf["e"] + 3.0 < lat < pf["e"] + 14:
                lats.append((o["type"] != "way", lat))
        if lats:        # nakreslená stavba je spolehlivější než osamocený bod
            pf["e"] = min(lats)[1] - 2.0


def od_koleje(ways, q):
    """Vzdálenost k nejbližší ose tramvajové koleje (do 3 m, jinak 9)."""
    return min((e for e, _, seg in ways.near(q, 3.0) if seg[4] == "tram"), default=9.0)


def odsun_od_koleji(pfs, ways):
    """Hrana nesmí ležet v průjezdním profilu tramvaje (smyčky, sbíhající se koleje, souběh s autobusem)."""
    n = 16
    for pf in pfs:
        for _ in range(4):
            line, e, s0, s1 = pf["line"], pf["e"], pf["s0"], pf["s1"]
            ss = [s0 + (s1 - s0) * k / n for k in range(n + 1)]
            spatne = [od_koleje(ways, line.point(s, e)) < 1.22 for s in ss]
            if not any(spatne):
                break
            # zasahuje jen na konci: nástupiště zkrátit
            useky, i = [], 0
            while i <= n:
                if spatne[i]:
                    i += 1
                    continue
                j = i
                while j < n and not spatne[j + 1]:
                    j += 1
                useky.append((ss[j] - ss[i], ss[i], ss[j]))
                i = j + 1
            signs = [sg for _, sg, _ in pf["clenove"]]
            useky = [u for u in useky if u[0] >= 9 and u[1] - 0.8 <= min(signs) and max(signs) <= u[2] + 0.8]
            if useky and sum(spatne) <= 0.45 * (n + 1):
                _, pf["s0"], pf["s1"] = max(useky)
                pf["odhad"].append("delka")
                break
            # jinak hranu odsunout za krajní kolej
            lats = []
            for s, zle in zip(ss, spatne):
                if zle:
                    c, t = line.at(s)
                    lats += [dot(sub(q, c), right(t)) for _, q, seg in ways.near(line.point(s, e), 1.3)
                             if seg[4] == "tram"]
            nove = max(lats) + 1.32 if lats else e
            if not 0.01 < nove - e < 6.0:
                break
            pf["e"] = nove
            pf["odhad"].append("hrana")
        # označník u sbíhající se koleje posunout po nástupišti
        clenove = []
        for zz, sg, node in pf["clenove"]:
            for k in range(25):
                s = sg - 0.5 * k
                if s < pf["s0"] + 0.8:
                    break
                if od_koleje(ways, pf["line"].point(s, pf["e"] + 0.45)) >= 1.45:
                    sg = s
                    break
            clenove.append((zz, sg, node))
        pf["clenove"] = clenove


# ---------------------------------------------------------------- mobiliář
def city_points(name):
    g = Grid(25)
    for f in load_json(name)["features"]:
        geom = f.get("geometry")
        if not geom:
            continue
        cs = [geom["coordinates"]] if geom["type"] == "Point" else geom["coordinates"]
        for lon, lat in (c[:2] for c in cs):
            if name.startswith("brno_lavicky") and f["properties"].get("typ_tid") != "Lavičky, sedátka":
                continue
            p = ll(lat, lon)
            g.add(p, dict(p=p, src="brno", tags=f["properties"]))
    return g


def load_around():
    g = {"bench": Grid(25), "waste_basket": Grid(25), "automat": Grid(25), "plot": Grid(25)}
    for e in load_json("osm_around.json")["elements"]:
        t = e.get("tags", {})
        if e["type"] == "node":
            p = ll(e["lat"], e["lon"])
            a = t.get("amenity")
            if a in ("bench", "waste_basket"):
                g[a].add(p, dict(p=p, src="osm", tags=t))
            elif a == "vending_machine" and "public_transport_tickets" in t.get("vending", ""):
                g["automat"].add(p, dict(p=p, src="osm", tags=t))
        elif e.get("geometry"):
            for gg in e["geometry"]:
                p = ll(gg["lat"], gg["lon"])
                g["plot"].add(p, p)
    return g


def v_pasu(pf, grids, s_pad, lat_pad):
    """Body (z několika mřížek) v obdélníku nástupiště rozšířeném o okraj: [(s, lat, bod)]."""
    mid = pf["line"].point((pf["s0"] + pf["s1"]) / 2, pf["e"])
    r = (pf["s1"] - pf["s0"]) / 2 + s_pad + lat_pad + pf["sirka"]
    out = []
    for g in grids:
        for o in g.near(mid, r):
            s, lat = pf["line"].project(o["p"])
            if pf["s0"] - s_pad <= s <= pf["s1"] + s_pad and pf["e"] - 0.2 <= lat <= pf["e"] + pf["sirka"] + lat_pad:
                if not any(dist(o["p"], q["p"]) < 2.0 for _, _, q in out):
                    out.append((s, lat, o))
    return out


def tag(pf, klic_):
    """yes/no z uzlů zastávky nebo z nástupiště v OSM, jinak None."""
    vals = [n["tags"].get(klic_) for _, _, n in pf["clenove"] if n]
    if pf["plat"]:
        vals.append(pf["plat"]["tags"].get(klic_))
    vals = [v for v in vals if v]
    if not vals:
        return None
    return "no" if all(v == "no" for v in vals) else "yes"


def prirad_pristresky(platformy, g_shel):
    """Každý přístřešek z OSM dostane nanejvýš jedno nástupiště (nejbližší)."""
    pary = []
    for k, pf in enumerate(platformy):
        mid = pf["line"].point((pf["s0"] + pf["s1"]) / 2, pf["e"])
        for o in g_shel.near(mid, (pf["s1"] - pf["s0"]) / 2 + 20):
            s, lat = pf["line"].project(o["p"])
            dosah = 11 if pf["typ"] == "z_vozovky" else 7    # u z_vozovky je chodník až za pruhem
            if not (pf["s0"] - 8 <= s <= pf["s1"] + 8 and pf["e"] - 0.3 <= lat <= pf["e"] + pf["sirka"] + dosah):
                continue
            if pf["typ"] == "ostruvek" and lat > pf["e"] + pf["sirka"] + 1:
                continue
            signs = min(abs(s - sg) for _, sg, _ in pf["clenove"])
            skore = signs * 0.3 + (lat - pf["e"]) + (6 if tag(pf, "shelter") == "no" else 0)
            pary.append((skore, k, o["id"], o))
    pary.sort(key=lambda p: p[:3])
    used, out = set(), collections.defaultdict(list)
    for _, k, oid, o in pary:
        if oid not in used:
            used.add(oid)
            out[k].append(o)
    return out


def typ_pristresku(pf):
    z = pf["z"]
    if z["mc"] in NOVE_MC:
        return "mestsky", "výměna v městské části"
    return "dpmb", "odhad"


def obdelnik(geom):
    """Nejmenší opsaný obdélník: (střed, osa delší strany, délka, šířka)."""
    best = None
    for a, b in zip(geom, geom[1:]):
        if dist(a, b) < 0.3:
            continue
        u = norm(sub(b, a))
        v = right(u)
        us, vs = [dot(p, u) for p in geom], [dot(p, v) for p in geom]
        area = (max(us) - min(us)) * (max(vs) - min(vs))
        if best is None or area < best[0]:
            c = add(((max(us) + min(us)) / 2 * u[0], (max(us) + min(us)) / 2 * u[1]), v, (max(vs) + min(vs)) / 2)
            lu, lv = max(us) - min(us), max(vs) - min(vs)
            best = (area, c, u if lu >= lv else v, max(lu, lv), min(lu, lv))
    return best[1:] if best else None


class Mobiliar:
    def __init__(self):
        self.items = []

    def add(self, model, p, k_silnici, pf, zdroj, delka=None):
        f = dict(model=model, zastavka=pf["z"]["i"], yaw_ue=yaw_ue(k_silnici), zdroj=zdroj,
                 odhad=zdroj == "odhad")
        if delka:
            f["delka_m"] = round(delka, 1)
        if model.startswith("pristresek_"):     # délka je součást id modelu v katalog.json
            f["model"] = "%s_%d" % (model, round(delka * 10))
        self.items.append((p, f))

    def na(self, model, pf, s, lat, zdroj, delka=None):
        """Umístění v souřadnicích nástupiště, čelem k hraně."""
        t = pf["line"].at(s)[1]
        r = right(t)
        self.add(model, pf["line"].point(s, lat), (-r[0], -r[1]), pf, zdroj, delka)


def delka_modelu(typ, delka):
    if typ == "zeleny":
        return 4.5
    return min((3.0, 4.5, 6.0, 9.0, 12.0), key=lambda d: abs(d - delka))


def vybav(platformy, g_shel, around, lavicky, kose, rucne):
    m = Mobiliar()
    pristresky = prirad_pristresky(platformy, g_shel)
    for k, pf in enumerate(platformy):
        z, line, e, w = pf["z"], pf["line"], pf["e"], pf["sirka"]
        s0, s1 = pf["s0"], pf["s1"]
        odj = sum(c[0]["odjezdu"] for c in pf["clenove"])
        druhy = set().union(*(c[0]["druhy"] for c in pf["clenove"]))
        # označníky
        for zz, sg, _ in pf["clenove"]:
            model = ("oznacnik_tram" if "tram" in zz["druhy"] else
                     "oznacnik_bus" if "bus" in zz["druhy"] else "oznacnik_trolejbus")
            m.na(model, dict(pf, z=zz), sg, e + 0.45, "osm" if "poloha" not in pf["odhad"] else "odhad")
        sign = max(sg for _, sg, _ in pf["clenove"])

        # přístřešek
        typ, proc = typ_pristresku(pf)
        r = rucne.get(z["stop_id"] or "", {})
        typ = r.get("pristresek_typ", typ)
        otoceny = r.get("pristresek_otoceny", False)
        pf["pristresek"] = None
        hrbet = clip(w - 0.9, 1.6, 2.6)

        def umisti(c, k_silnici, zdroj, delka):
            if otoceny:
                k_silnici = (-k_silnici[0], -k_silnici[1])
            d = delka_modelu(typ, delka)
            m.add("pristresek_" + typ, c, k_silnici, pf, zdroj, d)
            pf["pristresek"] = dict(typ=typ, zdroj=zdroj, proc_typ=proc)

        osm = pristresky.get(k, [])
        if r.get("pristresek") is False:
            pass
        elif osm:
            for o in osm:
                box = obdelnik(o["geom"]) if o["type"] == "way" else None
                s, lat = line.project(o["p"])
                t = line.at(s)[1]
                if box:
                    c, u, delka, sirka = box
                    n = right(u)
                    if dot(n, right(t)) > 0:       # čelo míří k ose
                        n = (-n[0], -n[1])
                    if delka < 1.3 * sirka or abs(dot(u, t)) < 0.5:
                        n = (-right(t)[0], -right(t)[1])
                    if delka > 13:                  # souvislá střecha: poskládat z dílů
                        pocet = int(round(delka / 9.0))
                        for i in range(pocet):
                            umisti(add(c, u, delka * ((i + 0.5) / pocet - 0.5)), n, "osm", 9.0)
                    else:
                        umisti(c, n, "osm", delka)
                else:
                    umisti(o["p"], (-right(t)[0], -right(t)[1]), "osm", 4.5)
        else:
            ano = tag(pf, "shelter")
            zdroj = "osm" if ano else "odhad"
            if r.get("pristresek"):
                ano, zdroj = "yes", "rucne"
            if ano == "yes" or (ano is None and odj >= 170):
                delka = 6.0 if odj >= 400 else 4.5
                s = clip(sign - 4.0 - delka / 2, s0 + delka / 2, max(s0 + delka / 2, s1 - delka / 2))
                t = line.at(s)[1]
                umisti(line.point(s, e + hrbet), (-right(t)[0], -right(t)[1]), zdroj, delka)

        ma = pf["pristresek"] is not None
        # lavičky: skutečné polohy z dat města a OSM; pod přístřeškem je lavička součástí modelu
        real = v_pasu(pf, (lavicky, around["bench"]), 1.0, 1.0)
        if not ma:
            for s, lat, o in real[:6]:
                m.na("lavicka", pf, s, max(lat, e + 0.9), o["src"])
            if not real and tag(pf, "bench") == "yes":
                m.na("lavicka", pf, clip(sign - 4, s0 + 1, s1 - 1), e + max(w - 0.5, 1.2), "odhad")
        # koše
        real = v_pasu(pf, (kose, around["waste_basket"]), 4.0, 3.0)
        real.sort(key=lambda x: abs(x[0] - sign))
        for s, lat, o in real[:3]:
            m.na("kos", pf, s, max(lat, e + 0.6), o["src"])
        if not real and (tag(pf, "bin") == "yes" or (tag(pf, "bin") is None and odj >= 170)):
            m.na("kos", pf, clip(sign - 1.8, s0 + 0.5, s1 - 0.5), e + min(1.7, w - 0.3),
                 "osm" if tag(pf, "bin") else "odhad")
        # elektronický panel odjezdů
        if tag(pf, "passenger_information_display") == "yes" or any(
                n and n["tags"].get("departures_board") == "realtime" for _, _, n in pf["clenove"]):
            m.na("panel_odjezdu", pf, clip(sign - 3.0, s0 + 0.5, s1 - 0.5), e + min(1.0, w - 0.4), "osm")
        # automat na jízdenky
        for s, lat, o in v_pasu(pf, (around["automat"],), 8.0, 5.0)[:1]:
            m.na("automat", pf, s, max(lat, e + 1.6), "osm")
        # zábradlí na zadní straně ostrůvku
        if pf["typ"] == "ostruvek" and r.get("zabradli", True):
            plot = any(True for s in (s0 + (s1 - s0) * f for f in (0.25, 0.5, 0.75))
                       for q in around["plot"].near(line.point(s, e + w), 6) if dist(q, line.point(s, e + w)) < 6)
            n = int((s1 - s0 - 2.0) // 2.0)
            for i in range(n):
                m.na("zabradli", pf, s0 + 2.0 + 2.0 * i, e + w - 0.1, "osm" if plot else "odhad", 2.0)
        pf["druhy"] = druhy
        pf["varovny_pas"] = tag(pf, "tactile_paving") == "yes"
    return m


# ---------------------------------------------------------------- zápis
def xy(p):
    return [round(p[0], 2), round(p[1], 2)]


def write(name, feats, popis):
    head = {"type": "FeatureCollection",
            "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:EPSG::5514"}},
            "licence": "ODbL 1.0", "popis": popis,
            "zdroj": "© přispěvatelé OpenStreetMap (ODbL); KORDIS JMK GTFS (CC BY 4.0); "
                     "statutární město Brno, data.brno.cz (CC BY 4.0); upraveno"}
    with open(os.path.join(HERE, name), "w", encoding="utf-8") as f:
        f.write(json.dumps(head, ensure_ascii=False)[:-1] + ', "features": [\n')
        f.write(",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in feats))
        f.write("\n]}\n")
    print(f"{name}: {len(feats)} prvků, {os.path.getsize(os.path.join(HERE, name)) // 1024} kB")


def feature(typ, coords, props):
    return {"type": "Feature", "geometry": {"type": typ, "coordinates": coords}, "properties": props}


def main():
    d, stops = load_dpmb()
    gtfs_ids(stops)
    g_nodes, g_plats, g_shel = load_osm()
    ways = Ways()
    nodes = match_nodes(stops, g_nodes)
    pfs = [platforma(z, ways, nodes.get(z["i"]), g_plats) for z in stops]
    path = os.path.join(HERE, "rucne.json")
    rucne = json.load(open(path, encoding="utf-8"))["stanoviste"] if os.path.exists(path) else {}
    for pf in pfs:
        r = rucne.get(pf["z"]["stop_id"] or "", {})
        if "typ" in r:
            pf["typ"] = r["typ"]
    pfs = slouc(pfs)
    rozdel_ostruvky(pfs)
    posun_k_pristresku(pfs, g_shel)
    odsun_od_koleji(pfs, ways)
    mob = vybav(pfs, g_shel, load_around(), city_points("brno_lavicky.geojson"),
                city_points("brno_kose.geojson"), rucne)
    # drobnosti, které by stály v kolejišti, vypustit
    mob.items = [(p, f) for p, f in mob.items
                 if f["model"].startswith("oznacnik_") or od_koleje(ways, p) >= 1.4]

    body, plochy = [], []
    for pf in pfs:
        line, e, w = pf["line"], pf["e"], pf["sirka"]
        s0, s1 = pf["s0"], pf["s1"]
        n = max(2, int((s1 - s0) / 3) + 1)
        ss = [s0 + (s1 - s0) * i / (n - 1) for i in range(n)]
        hrana = [xy(line.point(s, e)) for s in ss]
        zad = [xy(line.point(s, e + w)) for s in ss]
        idx = [c[0]["i"] for c in pf["clenove"]]
        vyska = VYSKA["tram" if pf["koleje"] else "bus"]
        common = dict(zastavka=idx[0], nazev=pf["z"]["nazev"], typ=pf["typ"])
        plochy.append(feature("LineString", hrana, dict(
            common, prvek="hrana", zastavky=idx, vyska_m=vyska, delka_m=round(s1 - s0, 1),
            varovny_pas=pf["varovny_pas"], odhad=sorted(set(pf["odhad"])) + ["vyska"])))
        plochy.append(feature("Polygon", [hrana + zad[::-1] + hrana[:1]], dict(
            common, prvek="plocha", zastavky=idx, vyska_m=vyska, sirka_m=round(w, 1),
            povrch=pf["plat"]["tags"].get("surface") if pf["plat"] else None)))
        for zz, sg, node in pf["clenove"]:
            t = line.at(sg)[1]
            # kam má vozidlo dojet čelem: tramvaj po koleji, ostatní pravým bokem 25 cm od hrany
            front = line.point(min(sg + 1.0, s1), 0.0 if pf["koleje"] else e - 1.52)
            body.append(feature("Point", xy(line.point(sg, e + 0.45)), dict(
                zastavka=zz["i"], stop_id=zz["stop_id"], nazev=zz["nazev"], mc=zz["mc"],
                druhy=sorted(zz["druhy"]), linky=sorted(zz["linky"], key=lambda x: (len(x), x)),
                odjezdu_vsedni=zz["odjezdu"], typ=pf["typ"], smer_ue=yaw_ue(t),
                celo_vozidla=xy(front), pristresek=pf["pristresek"],
                osm=node["id"] if node else None, odhad=sorted(set(pf["odhad"])))))
    body.sort(key=lambda f: f["properties"]["zastavka"])
    mfeat = [feature("Point", xy(p), props) for p, props in mob.items]
    write("zastavky.geojson", body, "stanoviště (označníky), jedno na zastávku z ue/dpmb/dpmb.json")
    write("nastupiste.geojson", plochy, "nástupní hrany (LineString) a plochy nástupišť (Polygon)")
    write("mobiliar.geojson", mfeat, "mobiliář zastávek; model = id v katalog.json, yaw_ue = natočení osy +X modelu")

    c = collections.Counter(pf["typ"] for pf in pfs)
    print("stanovišť", len(body), "nástupišť", len(pfs), dict(c))
    print("uzel OSM nalezen:", sum(1 for f in body if f["properties"]["osm"]),
          "| nástupiště z OSM:", sum(1 for p in pfs if p["plat"]))
    print("mobiliář:", dict(collections.Counter((p["model"], p["zdroj"]) for _, p in mob.items)))


if __name__ == "__main__":
    main()
