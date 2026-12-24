#!/usr/bin/env python3
"""Data MHD v Brně (DPMB) pro hru Technik v akci v Unreal Enginu.

Stáhne oficiální otevřená data (jízdní řád GTFS IDS JMK od KORDIS, trasy linek,
ulice, městské části a obrysy budov z data.brno.cz), sestaví trasu každé varianty
linky jako souvislou lomenou čáru a uloží ji ve formátu z ue/KONTRAKT.md.

    python build_dpmb.py              # stáhne do .cache/ a zapíše dpmb.json
    python build_dpmb.py --refresh    # znovu stáhne čerstvá data

Jen standardní knihovna Pythonu (3.9+). Popis výstupu je v README.md.
"""
import argparse
import collections
import csv
import datetime
import heapq
import io
import json
import math
import os
import sys
import urllib.parse
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
GTFS_URL = "https://kordis-jmk.cz/gtfs/gtfs.zip"
ARCGIS = "https://services6.arcgis.com/fUWVlHWZNxUvTUh8/arcgis/rest/services/{}/FeatureServer/0/query"
LAYERS = {
    "transit_routes": "transit_routes",            # trasy linek (CC BY-SA)
    "streets": "ulicni_sit",                       # uliční síť (CC BY)
    "districts": "hranice_mc",                     # městské části (CC BY)
    "seg_tram": "od_pentlogram_tramvaj_wgs84_1",   # úseková síť MHD – doplní chybějící místa (CC BY)
    "seg_bus": "od_pentlogram_bus_wgs84_1",
    "seg_trolley": "od_pentlogram_trolejbus_wgs84_1",
    "ids_network": "https://gis.brno.cz/ags1/rest/services/ODAE/ODAE_ids_jmk_sit/FeatureServer/0/query",
    "buildings": "stavebni_objekty_opendata",      # jen pro kontrolu --validate
}
DEFAULT_ORIGIN = (-598000.0, -1160000.0)           # E0, N0 (S-JTSK) z ue/KONTRAKT.md


# ---------------------------------------------------------------- stahování
def http_get(url, timeout=120):
    req = urllib.request.Request(url, headers={"User-Agent": "dpmb-mapdata/1.0"})
    last = None
    for _ in range(4):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:  # síťová chyba – zkusit znovu
            last = e
    raise RuntimeError(f"nejde stáhnout {url}: {last}")


def fetch_gtfs(cache):
    path = os.path.join(cache, "gtfs.zip")
    if not os.path.exists(path):
        data = http_get(GTFS_URL, 300)
        open(path, "wb").write(data)
    return zipfile.ZipFile(path)


def fetch_layer(cache, name):
    path = os.path.join(cache, name + ".geojson")
    if not os.path.exists(path):
        feats, off = [], 0
        while True:
            q = urllib.parse.urlencode(dict(where="1=1", outFields="*", f="geojson", outSR=4326,
                                            resultOffset=off, resultRecordCount=2000))
            url = LAYERS[name] if LAYERS[name].startswith("https://") else ARCGIS.format(LAYERS[name])
            d = json.loads(http_get(url + "?" + q))
            if "features" not in d:
                raise RuntimeError(f"{name}: {str(d)[:300]}")
            got = d["features"]
            feats += got
            off += len(got)
            more = d.get("exceededTransferLimit") or d.get("properties", {}).get("exceededTransferLimit")
            if not got or not more:
                break
        json.dump({"type": "FeatureCollection", "features": feats}, open(path, "w", encoding="utf-8"),
                  ensure_ascii=False)
    return json.load(open(path, encoding="utf-8"))["features"]


def read_csv(z, name):
    with z.open(name) as f:
        yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig", newline=""))


# ---------------------------------------------------------------- projekce
WGS_A, WGS_F = 6378137.0, 1 / 298.257223563


def sjtsk(lat, lon):
    """WGS84 -> S-JTSK / Krovak East North (EPSG:5514). Přesnost řádově 1 m."""
    # 1) WGS84 -> Bessel (Helmertova transformace, opačná k EPSG:1623)
    phi, lam = math.radians(lat), math.radians(lon)
    e2 = WGS_F * (2 - WGS_F)
    N = WGS_A / math.sqrt(1 - e2 * math.sin(phi) ** 2)
    X = N * math.cos(phi) * math.cos(lam)
    Y = N * math.cos(phi) * math.sin(lam)
    Z = N * (1 - e2) * math.sin(phi)
    tx, ty, tz = -570.8, -85.7, -462.8
    sec = math.pi / 180 / 3600
    rx, ry, rz = -4.998 * sec, -1.587 * sec, -5.261 * sec   # position vector, obrácené znaménko
    s = -3.56e-6
    X2 = tx + (1 + s) * (X - rz * Y + ry * Z)
    Y2 = ty + (1 + s) * (rz * X + Y - rx * Z)
    Z2 = tz + (1 + s) * (-ry * X + rx * Y + Z)
    a, f = 6377397.155, 1 / 299.1528128
    eb2 = f * (2 - f)
    lam_b = math.atan2(Y2, X2)
    p = math.hypot(X2, Y2)
    phi_b = math.atan2(Z2, p * (1 - eb2))
    for _ in range(6):
        Nb = a / math.sqrt(1 - eb2 * math.sin(phi_b) ** 2)
        phi_b = math.atan2(Z2 + eb2 * Nb * math.sin(phi_b), p)
    # 2) Křovákovo zobrazení
    e = math.sqrt(eb2)
    phic, lam0 = math.radians(49.5), math.radians(24 + 50 / 60)
    alc, phip, k = math.radians(30 + 17 / 60 + 17.30311 / 3600), math.radians(78.5), 0.9999
    A = a * math.sqrt(1 - eb2) / (1 - eb2 * math.sin(phic) ** 2)
    B = math.sqrt(1 + eb2 * math.cos(phic) ** 4 / (1 - eb2))
    g0 = math.asin(math.sin(phic) / B)
    t0 = (math.tan(math.pi / 4 + g0 / 2) * ((1 + e * math.sin(phic)) / (1 - e * math.sin(phic))) ** (e * B / 2)
          / math.tan(math.pi / 4 + phic / 2) ** B)
    nk = math.sin(phip)
    r0 = k * A / math.tan(phip)
    U = 2 * (math.atan(t0 * math.tan(phi_b / 2 + math.pi / 4) ** B
                       / ((1 + e * math.sin(phi_b)) / (1 - e * math.sin(phi_b))) ** (e * B / 2)) - math.pi / 4)
    V = B * (lam0 - lam_b)
    T = math.asin(math.cos(alc) * math.sin(U) + math.sin(alc) * math.cos(U) * math.cos(V))
    D = math.asin(math.cos(U) * math.sin(V) / math.cos(T))
    theta = nk * D
    r = r0 * math.tan(math.pi / 4 + phip / 2) ** nk / math.tan(T / 2 + math.pi / 4) ** nk
    # EPSG:5514: X (east) = -westing, Y (north) = -southing
    return -(r * math.sin(theta)), -(r * math.cos(theta))


def ue_xy(p, origin):
    """Bod v místní metrické rovině -> UE cm podle ue/KONTRAKT.md (X východ, Y jih)."""
    e, n = sjtsk(*Metric.ll(*p))
    return round((e - origin[0]) * 100), round((origin[1] - n) * 100)


# ---------------------------------------------------------------- geometrie
class Metric:
    """Rychlá místní metrická rovina pro výpočty (ne pro výstup)."""
    LAT, LON = 49.2, 16.6
    KY = 111230.0
    KX = 111320.0 * math.cos(math.radians(49.2)) * 1.0017

    @classmethod
    def m(cls, lon, lat):
        return (lon - cls.LON) * cls.KX, (lat - cls.LAT) * cls.KY

    @classmethod
    def ll(cls, x, y):
        return cls.LAT + y / cls.KY, cls.LON + x / cls.KX


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def seg_dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = dx * dx + dy * dy
    t = 0.0 if L == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L))
    return math.hypot(p[0] - a[0] - dx * t, p[1] - a[1] - dy * t)


def simplify(pts, tol):
    """Douglas-Peucker (nerekurzivně)."""
    if len(pts) < 3:
        return list(pts)
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        i, j = stack.pop()
        best, bi = 0.0, None
        for k in range(i + 1, j):
            d = seg_dist(pts[k], pts[i], pts[j])
            if d > best:
                best, bi = d, k
        if best > tol:
            keep[bi] = True
            stack += [(i, bi), (bi, j)]
    return [p for p, k in zip(pts, keep) if k]


def resample(pts, step):
    out = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        n = max(1, int(math.ceil(dist(a, b) / step)))
        out += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(1, n + 1)]
    return out


def lines_of(geom):
    if geom["type"] == "LineString":
        return [geom["coordinates"]]
    return geom["coordinates"]


def rings_of(geom):
    return [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]


def in_ring(x, y, r):
    c = False
    j = len(r) - 1
    for i in range(len(r)):
        xi, yi = r[i]
        xj, yj = r[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            c = not c
        j = i
    return c


class Districts:
    def __init__(self, feats):
        self.items = []
        for f in feats:
            polys = [[[Metric.m(*c[:2]) for c in ring] for ring in poly] for poly in rings_of(f["geometry"])]
            xs = [p[0] for poly in polys for p in poly[0]]
            ys = [p[1] for poly in polys for p in poly[0]]
            self.items.append((f["properties"]["nazev"], f["properties"]["kod"], polys,
                               (min(xs), min(ys), max(xs), max(ys))))

    def at(self, p):
        for name, _, polys, (x0, y0, x1, y1) in self.items:
            if x0 <= p[0] <= x1 and y0 <= p[1] <= y1:
                for poly in polys:
                    if in_ring(p[0], p[1], poly[0]) and not any(in_ring(p[0], p[1], h) for h in poly[1:]):
                        return name
        return None


# ---------------------------------------------------------------- graf tras
STREET = "*street"
SEGMENTS = "*segments"       # úseková síť MHD
IDS = "*ids"                 # celková síť IDS JMK (nejhrubší, obsahuje i železnici)
REGIONAL = "*regional"       # trasy regionálních autobusů (i za hranicí Brna)


class Graph:
    """Uzly po nejvýš STEP metrech na všech čarách, propojené i blízké body různých čar."""
    STEP, LINK, CELL = 8.0, 6.0, 40.0

    def __init__(self):
        self.pos, self.index, self.adj, self.tags = [], {}, [], []
        self.grid = collections.defaultdict(list)

    def node(self, p):
        key = (round(p[0] * 2), round(p[1] * 2))       # 0,5 m
        n = self.index.get(key)
        if n is None:
            n = self.index[key] = len(self.pos)
            self.pos.append(p)
            self.adj.append({})
            self.tags.append(set())
            self.grid[(int(p[0] // self.CELL), int(p[1] // self.CELL))].append(n)
        return n

    def add_line(self, pts, tag):
        pts = resample(pts, self.STEP)
        prev = self.node(pts[0])
        self.tags[prev].add(tag)
        for p in pts[1:]:
            n = self.node(p)
            self.tags[n].add(tag)
            if n != prev:
                length = dist(self.pos[prev], self.pos[n])
                # [délka, {linky po směru}, {linky proti směru}, je to spojka]
                e = self.adj[prev].get(n)
                if e is None:
                    e = self.adj[prev][n] = [length, set(), set(), False]
                    self.adj[n][prev] = [length, e[2], e[1], False]
                e[1].add(tag)
                prev = n

    def near(self, p, radius):
        cx, cy, r = int(p[0] // self.CELL), int(p[1] // self.CELL), int(radius // self.CELL) + 1
        for i in range(cx - r, cx + r + 1):
            for j in range(cy - r, cy + r + 1):
                for n in self.grid.get((i, j), ()):
                    d = dist(p, self.pos[n])
                    if d <= radius:
                        yield d, n

    def link(self):
        for n, p in enumerate(self.pos):
            for d, m in self.near(p, self.LINK):
                if m > n and m not in self.adj[n]:
                    self.adj[n][m] = [d, set(), set(), True]
                    self.adj[m][n] = [d, set(), set(), True]

    def components(self):
        """Číslo souvislé části sítě pro každý uzel (různá čísla = v datech chybí kus ulice)."""
        comp = [-1] * len(self.pos)
        for start in range(len(self.pos)):
            if comp[start] >= 0:
                continue
            comp[start] = start
            todo = [start]
            while todo:
                for m in self.adj[todo.pop()]:
                    if comp[m] < 0:
                        comp[m] = start
                        todo.append(m)
        return comp

    def nearest(self, p, radius, pred):
        best = None
        for d, n in self.near(p, radius):
            if (best is None or d < best[0]) and pred(self.tags[n]):
                best = (d, n)
        return best

    def route(self, a, b, cost, limit=150000, jump=0.0):
        """A* z uzlu a do uzlu b. cost(n, m, edge) -> násobek délky."""
        goal = self.pos[b]
        best = {a: 0.0}
        came = {}
        heap = [(dist(self.pos[a], goal), 0.0, a)]
        steps = 0
        while heap:
            _, g, n = heapq.heappop(heap)
            if n == b:
                path = [b]
                while path[-1] != a:
                    path.append(came[path[-1]])
                return path[::-1]
            if g > best.get(n, 1e18):
                continue
            steps += 1
            if steps > limit:
                break
            steps_to = [(m, e[0] * cost(n, m, e) + (2.0 if e[3] else 0.0)) for m, e in self.adj[n].items()]
            if jump:
                steps_to += [(m, d * 12.0 + 20.0) for d, m in self.near(self.pos[n], jump) if m not in self.adj[n]]
            for m, c in steps_to:
                ng = g + c
                if ng < best.get(m, 1e18):
                    best[m] = ng
                    came[m] = n
                    heapq.heappush(heap, (ng + dist(self.pos[m], goal), ng, m))
        return None


def route_key(mode, short):
    """Jméno linky ve vrstvě transit_routes (tramvaje T01, trolejbusy TB25, autobusy B40, noční B89…)."""
    if mode == "tram":
        return "T%02d" % int(short) if short.isdigit() else short
    if mode == "trolleybus":
        return "TB" + short
    if short.startswith("N"):
        return "B" + short[1:]
    if short.startswith("E"):
        return short
    return "B" + short


def make_cost(own, mode, in_building):
    """Cena hrany: vlastní trasa linky < stejná trakce < ostatní MHD < ulice.

    Cizí geometrie vedoucí skrz budovu je silně penalizovaná. Vlastní trasa linky
    se ponechává, i když vede tunelem nebo průjezdem.
    """
    def same_mode(t):
        if t[0] == "*":
            return False
        if mode == "tram":
            return t[0] == "T"
        if mode == "trolleybus":
            return t.startswith("TB")
        return t[0] in "BE"

    def cost(n, m, e):
        _, fwd, back, is_link = e
        if is_link:
            return 1.6
        if own in fwd:
            return 1.0
        if own in back:
            return 1.2
        tags = fwd | back
        if any(map(same_mode, tags)):
            k = 1.45
        elif tags == {STREET}:
            k = 2.4
        elif tags == {IDS}:
            k = 3.5
        else:
            k = 1.6
        return k * 8 if in_building(n, m) else k

    return cost


# ---------------------------------------------------------------- jízdní řád
MODES = {"0": "tram", "800": "trolleybus", "3": "bus"}


def is_city_line(r):
    """Linky DPMB: tramvaje, trolejbusy, městské autobusy 40–84, E, noční N a školní š."""
    short, mode = r["route_short_name"], MODES.get(r["route_type"])
    if mode in ("tram", "trolleybus"):
        return True
    if mode != "bus":
        return False
    if short[:1] in ("E", "N", "š") and short[1:].isdigit():
        return True
    return short.isdigit() and 40 <= int(short) <= 84


def secs(t):
    h, m, s = t.split(":")
    return int(h) * 3600 + int(m) * 60 + int(s)


def load_timetable(z):
    routes = {r["route_id"]: r for r in read_csv(z, "routes.txt") if is_city_line(r)}
    trips = {t["trip_id"]: t for t in read_csv(z, "trips.txt") if t["route_id"] in routes}
    times = collections.defaultdict(list)
    for r in read_csv(z, "stop_times.txt"):
        if r["trip_id"] in trips:
            times[r["trip_id"]].append((int(r["stop_sequence"]), r["stop_id"],
                                        secs(r["arrival_time"]), secs(r["departure_time"])))
    for v in times.values():
        v.sort()
    stops = {s["stop_id"]: s for s in read_csv(z, "stops.txt")}
    return routes, trips, times, stops


def day_types(z, service_ids, start):
    """Služby platné v typickém pracovním dni, sobotě a neděli po datu start."""
    cal = {c["service_id"]: c for c in read_csv(z, "calendar.txt")}
    exc = collections.defaultdict(dict)
    for c in read_csv(z, "calendar_dates.txt"):
        exc[c["date"]][c["service_id"]] = c["exception_type"]
    days = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]

    def active(d):
        key = d.strftime("%Y%m%d")
        out = []
        for s in service_ids:
            c = cal.get(s)
            on = bool(c) and c["start_date"] <= key <= c["end_date"] and c[days[d.weekday()]] == "1"
            e = exc.get(key, {}).get(s)
            if e == "1":
                on = True
            elif e == "2":
                on = False
            if on:
                out.append(s)
        return out

    result = {}
    for name, wd in (("weekday", 2), ("saturday", 5), ("sunday", 6)):
        d = start + datetime.timedelta(days=(wd - start.weekday()) % 7)
        result[name] = {"date": d.isoformat(), "services": active(d)}
    return result


# ---------------------------------------------------------------- hlavní sestavení
def build(args):
    cache = args.cache
    os.makedirs(cache, exist_ok=True)
    z = fetch_gtfs(cache)
    districts = Districts(fetch_layer(cache, "districts"))
    routes, trips, times, stops = load_timetable(z)
    print(f"linek {len(routes)}, spojů {len(trips)}")

    # grafy: tramvaje jen po kolejích, ostatní po trasách autobusů/trolejbusů a ulicích
    rail, road = Graph(), Graph()
    for f in fetch_layer(cache, "transit_routes"):
        p = f["properties"]
        name, typ = str(p["naz_linky"]), p["typ"]
        if name.startswith(("V_", "z_", "Z-")):
            continue                                   # vlaky
        if name.startswith(("x_", "y_")):
            name = REGIONAL
        g = rail if typ == "tramvaj" else road
        for coords in lines_of(f["geometry"]):
            if len(coords) > 1:
                g.add_line([Metric.m(*c[:2]) for c in coords], name)
    for layer, g in (("seg_tram", rail), ("seg_bus", road), ("seg_trolley", road)):
        for f in fetch_layer(cache, layer):
            for coords in lines_of(f["geometry"]):
                if len(coords) > 1:
                    g.add_line([Metric.m(*c[:2]) for c in coords], SEGMENTS)
    for f in fetch_layer(cache, "streets"):
        for coords in lines_of(f["geometry"]):
            if len(coords) > 1:
                road.add_line([Metric.m(*c[:2]) for c in coords], STREET)
    # kde chybí ulice (za hranicí Brna, nové silnice): celková síť IDS JMK
    for f in fetch_layer(cache, "ids_network"):
        for coords in lines_of(f["geometry"]):
            pts = [Metric.m(*c[:2]) for c in coords]
            if len(pts) > 1:
                road.add_line(pts, IDS)
    rail.link()
    road.link()
    comps = {rail: rail.components(), road: road.components()}

    from check_dpmb import Buildings, runs_inside
    buildings = Buildings(fetch_layer(cache, "buildings"))
    hit_cache = {}

    def in_building(n, m):
        key = (n, m) if n < m else (m, n)
        v = hit_cache.get(key)
        if v is None:
            a, b = road.pos[n], road.pos[m]
            v = hit_cache[key] = any(
                buildings.inside((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)) for t in (0.2, 0.5, 0.8))
        return v

    print(f"graf: koleje {len(rail.pos)} uzlů, silnice {len(road.pos)} uzlů")

    stop_m = {s: Metric.m(float(v["stop_lon"]), float(v["stop_lat"])) for s, v in stops.items()}

    # varianty linek = stejná posloupnost zastávek
    patterns = collections.OrderedDict()
    for tid in sorted(times, key=lambda t: (trips[t]["route_id"], int(t) if t.isdigit() else 0)):
        t, seq = trips[tid], times[tid]
        if len(seq) < 2:
            continue
        key = (t["route_id"], t["direction_id"], tuple(x[1] for x in seq))
        patterns.setdefault(key, []).append(tid)
    print(f"variant {len(patterns)}")

    cache_pair = {}
    out_patterns = []
    pattern_no = collections.Counter()
    for (rid, direction, seq), tids in patterns.items():
        r = routes[rid]
        short, mode = r["route_short_name"], MODES[r["route_type"]]
        own = route_key(mode, short)
        g = rail if mode == "tram" else road
        cost = make_cost(own, mode, in_building if g is road else lambda n, m: False)
        issues = []

        # uzel, kde vozidlo u zastávky staví
        nodes = []
        for i, sid in enumerate(seq):
            p = stop_m[sid]
            hit = (g.nearest(p, 45, lambda tags: own in tags)
                   or g.nearest(p, 45, lambda tags: any(t != STREET for t in tags))
                   or g.nearest(p, 150, lambda tags: True))
            if hit is None:
                issues.append({"type": "stopOffNetwork", "stopIndex": i})
                nodes.append(None)
            else:
                if hit[0] > 40:
                    issues.append({"type": "stopFarFromPath", "stopIndex": i, "meters": round(hit[0])})
                nodes.append(hit[1])

        path, marks = [], []
        for i, sid in enumerate(seq):
            if i == 0:
                path.append(g.pos[nodes[0]] if nodes[0] is not None else stop_m[sid])
                marks.append(0)
                continue
            a, b = nodes[i - 1], nodes[i]
            leg = None
            if a is not None and b is not None:
                ck = (mode, own, a, b)
                if ck not in cache_pair:
                    # když síť nenavazuje (chybí kus ulice v datech), povolit drahý přeskok do 150 m
                    jump = 150.0 if comps[g][a] != comps[g][b] else 0.0
                    cache_pair[ck] = g.route(a, b, cost, jump=jump) if a != b else [a]
                leg = cache_pair[ck]
            straight = dist(stop_m[seq[i - 1]], stop_m[sid])
            if leg is None:
                issues.append({"type": "straightLine", "fromStopIndex": i - 1, "meters": round(straight)})
                path.append(stop_m[sid] if b is None else g.pos[b])
            else:
                pts = [g.pos[n] for n in leg]
                length = sum(dist(u, v) for u, v in zip(pts, pts[1:]))
                # tak dlouhá trasa se do času z jízdního řádu nevejde: v datech nejspíš chybí spojka
                ride = times[tids[0]][i][2] - times[tids[0]][i - 1][3]
                if length > 2.2 * straight + 350 and length > (ride + 60) * 14:
                    alt = g.route(a, b, cost, jump=400.0)
                    alt_pts = [g.pos[n] for n in alt] if alt else []
                    alt_len = sum(dist(u, v) for u, v in zip(alt_pts, alt_pts[1:]))
                    if alt and alt_len < 0.7 * length:
                        pts, length = alt_pts, alt_len
                if length > 2.2 * straight + 350:
                    issues.append({"type": "detour", "fromStopIndex": i - 1, "meters": round(length),
                                   "straightMeters": round(straight)})
                path += pts[1:]
            marks.append(len(path) - 1)

        # zjednodušit po úsecích mezi zastávkami, spočítat polohu zastávek na trase
        simple, stop_at = [path[0]], [0]
        for a, b in zip(marks, marks[1:]):
            simple += simplify(path[a:b + 1], args.tolerance)[1:]
            stop_at.append(len(simple) - 1)
        cum = [0.0]
        for u, v in zip(simple, simple[1:]):
            cum.append(cum[-1] + dist(u, v))

        pattern_no[short] += 1
        pid = f"{short}_{pattern_no[short]}"
        seen_d = []
        for p in resample(simple, 100):
            d = districts.at(p)
            if d and d not in seen_d:
                seen_d.append(d)

        # úseky, kde oficiální trasa vede pod budovou (tunel, průjezd, zastřešené nádraží)
        hidden = [[round(start * 100), round((start + length) * 100)]
                  for start, length, _ in runs_inside(simple, buildings) if length >= 80]

        out_patterns.append({
            "id": pid, "line": short, "routeId": rid,
            "headsign": trips[tids[0]].get("trip_headsign", ""), "stops": list(seq),
            "stopAt": stop_at, "stopM": [cum[k] for k in stop_at], "lengthM": round(cum[-1]),
            "districts": seen_d, "issues": issues, "hidden": hidden, "_path": simple, "_trips": tids,
        })

    return z, districts, routes, trips, times, stops, stop_m, out_patterns


def spread_times(t, pos):
    """GTFS má jen celé minuty, takže sousední zastávky mívají stejný čas.

    Takové skupiny rozloží (podle vzdálenosti po trase) do intervalu k další
    zastávce, aby vozidlo ve hře neskákalo.
    """
    t = list(t)
    n, i = len(t), 0
    while i < n:
        j = i
        while j + 1 < n and t[j + 1] == t[i]:
            j += 1
        if j > i:
            if j + 1 < n:
                a, b, ta, tb = i, j + 1, t[i], t[j + 1]
            else:
                a, b, ta, tb = max(i - 1, 0), j, t[max(i - 1, 0)], t[j]
            span = (pos[b] - pos[a]) or 1
            for k in range(a + 1, b):
                t[k] = ta + round((tb - ta) * (pos[k] - pos[a]) / span)
        i = j + 1
    return tuple(t)


def write(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
    print(f"  {path}: {os.path.getsize(path) // 1024} kB")


def export(args, z, districts, routes, trips, times, stops, stop_m, patterns):
    """Zapíše dpmb.json ve struktuře z ue/KONTRAKT.md a městské části."""
    start = datetime.date.fromisoformat(args.date)
    services = sorted({t["service_id"] for t in trips.values()})
    days = day_types(z, services, start)
    day_keys = {"vsedni": "weekday", "sobota": "saturday", "nedele": "sunday"}
    active = {k: set(days[v]["services"]) for k, v in day_keys.items()}

    lines, line_no, shapes, shape_no, stop_rows, stop_no = [], {}, [], {}, [], {}
    variants, variant_no = [], {}
    journeys = {k: [] for k in day_keys}
    typ = {"tram": "tram", "trolleybus": "trolejbus", "bus": "bus"}
    mode_order = {"tram": 0, "trolleybus": 1, "bus": 2}
    order = sorted(patterns, key=lambda p: (mode_order[MODES[routes[p["routeId"]]["route_type"]]],
                                            len(p["line"]), p["line"]))
    for p in order:
        r = routes[p["routeId"]]
        for tid in p["_trips"]:
            svc = trips[tid]["service_id"]
            day_list = [k for k in day_keys if svc in active[k]]
            if not day_list:
                continue
            seq_t = times[tid]
            t0 = seq_t[0][3]
            # odjezd ze zastávky, na konečné příjezd
            offs = tuple(x[3] - t0 for x in seq_t[:-1]) + (seq_t[-1][2] - t0,)
            offs = spread_times(offs, p["stopM"])
            vk = (p["id"], offs)
            if vk not in variant_no:
                if p["line"] not in line_no:
                    line_no[p["line"]] = len(lines)
                    lines.append({"cislo": p["line"], "typ": typ[MODES[r["route_type"]]],
                                  "barva": "#" + (r["route_color"] or "888888").lower(),
                                  "nocni": p["line"].startswith("N")})
                pts = [ue_xy(pt, args.origin) for pt in p["_path"]]
                body = tuple(c for pt in pts for c in pt)
                # vzdálenosti k zastávkám měřené přímo po zapsané čáře (v cm)
                cum = [0.0]
                for u, v in zip(pts, pts[1:]):
                    cum.append(cum[-1] + dist(u, v))
                if body not in shape_no:
                    shape_no[body] = len(shapes)
                    shape = {"body": list(body)}
                    if p["hidden"]:
                        k = cum[-1] / max(p["lengthM"] * 100, 1)     # na stejné měřítko jako „vzdalenost“
                        shape["skryte"] = [[round(a * k), round(b * k)] for a, b in p["hidden"]]
                    shapes.append(shape)
                for sid in p["stops"]:
                    if sid not in stop_no:
                        stop_no[sid] = len(stop_rows)
                        x, y = ue_xy(stop_m[sid], args.origin)
                        stop_rows.append({"nazev": stops[sid]["stop_name"], "x": x, "y": y,
                                          "mc": districts.at(stop_m[sid])})
                variant_no[vk] = len(variants)
                variants.append({"linka": line_no[p["line"]], "trasa": shape_no[body], "cil": p["headsign"],
                                 "zastavky": [stop_no[s] for s in p["stops"]], "cas": list(offs),
                                 "vzdalenost": [round(cum[i]) for i in p["stopAt"]]})
            for k in day_list:
                journeys[k].append([variant_no[vk], t0])
    for v in journeys.values():
        v.sort(key=lambda j: (j[1], j[0]))

    downloaded = datetime.date.fromtimestamp(os.path.getmtime(os.path.join(args.cache, "gtfs.zip")))
    head = {
        "zdroj": "KORDIS JMK GTFS (CC BY 4.0); trasy linek, ulice a městské části: statutární město Brno, "
                 "data.brno.cz (CC BY-SA, CC BY 4.0); upraveno",
        "stazeno": downloaded.isoformat(),
    }
    os.makedirs(args.out, exist_ok=True)
    write(os.path.join(args.out, "dpmb.json"),
          {**head, "licence": "CC BY-SA 4.0",
           "dny": {k: days[v]["date"] for k, v in day_keys.items()},
           "zastavky": stop_rows, "linky": lines, "trasy": shapes, "vzory": variants, "jizdy": journeys})

    areas = []
    for name, code, polys, _ in sorted(districts.items):
        areas.append({
            "nazev": name, "kod": code,
            "polygony": [[[c for pt in simplify(ring, 3.0) for c in ue_xy(pt, args.origin)] for ring in poly]
                         for poly in polys],
            "linky": [l["cislo"] for l in lines
                      if any(p["line"] == l["cislo"] and name in p["districts"] for p in patterns)],
        })
    write(os.path.join(args.out, "mestske_casti.json"), {**head, "casti": areas})
    print(f"linky {len(lines)}, zastávky {len(stop_rows)}, trasy {len(shapes)}, vzory {len(variants)}, "
          f"jízdy " + ", ".join(f"{k} {len(v)}" for k, v in journeys.items()))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--origin", default="%f,%f" % DEFAULT_ORIGIN, help="E0,N0 počátku UE v S-JTSK")
    ap.add_argument("--cache", default=os.path.join(HERE, ".cache"))
    ap.add_argument("--out", default=HERE)
    ap.add_argument("--refresh", action="store_true", help="zahodit stažená data a stáhnout znovu")
    ap.add_argument("--tolerance", type=float, default=0.6, help="zjednodušení čar v metrech (max 1)")
    ap.add_argument("--date", default="2027-01-11", help="od tohoto data se vybírají typické dny")
    ap.add_argument("--validate", action="store_true", help="zapsat kontrola.json (průchod budovami)")
    args = ap.parse_args()
    args.origin = tuple(float(v) for v in args.origin.split(","))
    if args.refresh and os.path.isdir(args.cache):
        for f in os.listdir(args.cache):
            os.remove(os.path.join(args.cache, f))

    z, districts, routes, trips, times, stops, stop_m, patterns = build(args)
    export(args, z, districts, routes, trips, times, stops, stop_m, patterns)

    counts = collections.Counter(i["type"] for p in patterns for i in p["issues"])
    print("problémy:", dict(counts) or "žádné")
    if args.validate:
        from check_dpmb import validate
        validate(args, patterns, fetch_layer(args.cache, "buildings"))


if __name__ == "__main__":
    sys.path.insert(0, HERE)
    main()
