"""Obchody, restaurace a služby: kde jsou, jak se jmenují a kam mají výlohu.

Názvy a otevírací doby z OpenStreetMap (ODbL), doplněné o provozovny z městského
průzkumu maloobchodu 2021 (CC BY, názvy neobsahuje). Novější průzkum 2025 nemá
uvedenou licenci, proto se nepoužívá. Loga řetězců se nepřebírají, název je jen text.

Výstup ue/_raw/obchody/{blok}.geojson: bod v místě výlohy na fasádě,
`uhel` míří ven z domu do ulice (stupně, 0 = východ, proti směru hodinových ručiček).
"""
import csv
import json

import numpy as np
import shapely
from shapely.geometry import LineString, Point, shape
from shapely.geometry.polygon import orient

import vylohy
from spolecne import SRC, BLOCK, Raster, block_name, log, point, polygons_of, write_geojson

AMENITY = {"restaurant": "restaurace", "fast_food": "obcerstveni", "food_court": "obcerstveni",
           "cafe": "kavarna", "ice_cream": "kavarna", "bar": "bar", "pub": "bar", "biergarten": "bar",
           "pharmacy": "lekarna", "bank": "banka", "post_office": "posta", "fuel": "cerpaci_stanice",
           "cinema": "kultura", "theatre": "kultura", "marketplace": "trznice"}

SHOP = {
    "potraviny": "convenience greengrocer butcher deli wine alcohol beverages cheese dairy farm seafood coffee tea "
                 "health_food frozen_food general food spices chocolate",
    "supermarket": "supermarket wholesale",
    "pekarna": "bakery",
    "cukrarna": "pastry confectionery",
    "odevy": "clothes fashion boutique fabric underwear baby_goods second_hand charity bag leather sewing "
             "fashion_accessories",
    "obuv": "shoes",
    "elektro": "electronics electrical appliance hifi computer mobile_phone lighting radiotechnics video_games "
               "vacuum_cleaner security telecommunication camera",
    "drogerie": "chemist cosmetics perfumery",
    "kvetinarstvi": "florist garden_centre",
    "trafika": "newsagent tobacco kiosk e-cigarette lottery ticket",
    "sport": "sports bicycle outdoor hunting fishing ski",
    "nabytek": "furniture kitchen bed interior_decoration carpet flooring curtain doors bathroom_furnishing",
    "hobby": "doityourself hardware paint trade building_materials agrarian",
    "auto": "car car_repair car_parts tyres motorcycle",
    "knihy": "books stationery art music musical_instrument toys games gift antiques",
    "klenoty": "jewelry watches optician",
    "kadernictvi": "hairdresser",
    "kosmetika": "beauty massage tattoo",
    "nakupni_centrum": "mall department_store",
    "sluzby": "copyshop laundry dry_cleaning travel_agency funeral_directors locksmith pawnbroker tailor "
              "repair rental outpost photo estate_agent bookmaker money_lender",
}
SHOP = {value: typ for typ, values in SHOP.items() for value in values.split()}
SHOP.update({"optician": "optika", "pet": "zverimex", "variety_store": "obchod", "houseware": "domaci_potreby"})

ELEKTRO = {"electronics": "spotrebice", "appliance": "spotrebice", "hifi": "spotrebice", "vacuum_cleaner": "spotrebice",
           "electrical": "elektromaterial", "computer": "pocitace", "video_games": "pocitace",
           "mobile_phone": "mobily", "telecommunication": "mobily", "lighting": "svitidla"}

# kategorie městského průzkumu (začátek textu) -> typ
PRUZKUM = [("POTR - pečivo", "pekarna"), ("POTR - cukr", "cukrarna"), ("POTR - tabák", "trafika"),
           ("POTR", "potraviny"), ("OBL", "odevy"), ("OBUV", "obuv"), ("EL", "elektro"), ("PC", "elektro"),
           ("DROG - barvy", "hobby"), ("DROG", "drogerie"), ("OST - lékárna", "lekarna"),
           ("OST - oční", "optika"), ("OST - knihy", "knihy"), ("OST - antikv", "knihy"), ("OST", "obchod"),
           ("DOM - květiny", "kvetinarstvi"), ("DOM - železářství", "hobby"), ("DOM", "domaci_potreby"),
           ("ZOO", "zverimex"), ("SP", "sport"), ("NAB", "nabytek"), ("STAV", "hobby"), ("AUTO", "auto"),
           ("PAP", "knihy"), ("HUD", "knihy"), ("KL", "klenoty"),
           ("POH - restaurace", "restaurace"), ("POH - bistro", "restaurace"), ("POH - kavárna", "kavarna"),
           ("POH - čajovna", "kavarna"), ("POH - občerstvení", "obcerstveni"), ("POH", "bar"),
           ("KS - kadeřnictví", "kadernictvi"), ("KS", "kosmetika"), ("PPP - banka", "banka"),
           ("PPP - bankomat", None), ("PPP", "sluzby"), ("SC - posilovna", "fitness"), ("SC", None),
           ("SRV - servis elektroniky", "elektro"), ("SRV - auto", "auto"), ("SRV - pneu", "auto"),
           ("SRV", "sluzby"), ("ZAB - herna", "bar"), ("ZAB - noční", "bar"), ("ZAB", "kultura"),
           ("TUR", "sluzby"), ("OSS", "sluzby"), ("PŮJ", "sluzby")]

GASTRO = {"restaurace", "obcerstveni", "kavarna", "bar", "cukrarna", "pekarna"}
SKUPINY = [GASTRO, {"potraviny", "supermarket", "trafika", "pekarna"}, {"kosmetika", "kadernictvi"},
           {"obchod", "domaci_potreby", "knihy", "klenoty"}, {"sluzby", "banka"}]

SIRKA = {"supermarket": 9.0, "nakupni_centrum": 12.0, "hobby": 8.0, "nabytek": 7.0, "auto": 7.0,
         "restaurace": 4.5, "bar": 3.6, "trafika": 2.4, "kadernictvi": 2.8, "sluzby": 2.8}
PLOCHA = {"51 - 200": 4.5, "201 - 400": 6.0, "401 - 1 000": 8.0, "1 001 - 3 000": 10.0}
MIN_SIRKA = 1.8


def osm_type(t):
    """(typ, druh elektro) provozovny z OSM, nebo None."""
    shop, craft = t.get("shop"), t.get("craft")
    if shop:
        if shop in ("vacant", "no"):
            return None
        if shop == "trade" and t.get("trade") in ("electrical", "electronics"):
            return "elektro", "elektromaterial"
        if shop == "repair" and any(w in (t.get("repair") or "") for w in ("electronics", "phone", "computer", "appliance")):
            return "elektro", "servis"
        typ = SHOP.get(shop, "obchod")
        return typ, ELEKTRO.get(shop) if typ == "elektro" else None
    if t.get("amenity") in AMENITY:
        return AMENITY[t["amenity"]], None
    if craft in ("electrician", "electronics_repair"):
        return "elektro", "servis"
    if t.get("leisure") == "fitness_centre":
        return "fitness", None
    return None


def survey_type(p):
    text = next((p[k].strip() for k in ("zbozi_typ", "sluzba_typ") if (p.get(k) or "").strip()), "")
    typ = next((typ for prefix, typ in PRUZKUM if text.startswith(prefix)), None)
    if typ is None:
        return None
    kind = None
    if typ == "elektro":
        kind = ("elektromaterial" if "materiál" in text else "svitidla" if "svítidla" in text
                else "servis" if text.startswith("SRV") else "mobily" if "mobil" in text or "komunika" in text
                else "pocitace" if text.startswith("PC") else "spotrebice")
    return typ, kind


def survey_hours(p):
    """Otevírací doba průzkumu ve tvaru OSM opening_hours."""
    out = []
    for days, key in (("Mo-Fr", "vd"), ("Sa", "so"), ("Su", "ne")):
        start, end = (p.get(f"od_{key}") or "").strip(), (p.get(f"do_{key}") or "").strip()
        if start and end:
            out.append(f"{days} {start}-{end}")
    return "; ".join(out) or None


def compatible(a, b):
    return a == b or any(a in s and b in s for s in SKUPINY)


def collect(data):
    """Provozovny z OSM a z průzkumu jako jeden seznam bez zdvojení."""
    items = []
    layers = [data["osm_points"], data["osm_areas"], data["osm_buildings"]]
    for layer in layers:
        for g, t in layer.items():
            kind = osm_type(t)
            if not kind:
                continue
            p = g if g.geom_type == "Point" else g.representative_point()
            items.append({"x": p.x, "y": p.y, "typ": kind[0], "elektro": kind[1],
                          "nazev": t.get("name") or t.get("brand") or t.get("operator"),
                          "otevreno": t.get("opening_hours"), "level": t.get("level"),
                          "area": g if g.geom_type != "Point" else None, "zdroj": "osm"})
    # stejná provozovna zakreslená bodem i plochou se počítá jednou
    areas = [i for i in items if i["area"] is not None]
    drop = set()
    if areas:
        tree = shapely.STRtree(np.array([i["area"] for i in areas], dtype=object))
        for n, i in enumerate(items):
            if i["area"] is not None:
                continue
            for k in tree.query(Point(i["x"], i["y"]), predicate="within"):
                a = areas[int(k)]
                if a["typ"] == i["typ"] and (a["nazev"] or "").lower() == (i["nazev"] or "").lower():
                    drop.add(n)
                    for field in ("otevreno", "elektro"):
                        a[field] = a[field] or i[field]
    items = [i for n, i in enumerate(items) if n not in drop]

    survey = []
    for g, p in data["maloobchod2021"].items():
        kind = survey_type(p)
        if not kind or (p.get("automat") or "").strip() == "ano":
            continue
        pt = g if g.geom_type == "Point" else g.representative_point()
        survey.append({"x": pt.x, "y": pt.y, "typ": kind[0], "elektro": kind[1], "nazev": None,
                       "otevreno": survey_hours(p), "plocha": p.get("plocha"),
                       "objekt": (p.get("objekt") or "").strip(), "level": None, "area": None,
                       "zdroj": "pruzkum2021"})
    used = set()
    if survey:
        tree = shapely.STRtree(shapely.points([[s["x"], s["y"]] for s in survey]))
        for i in items:
            near = tree.query(Point(i["x"], i["y"]), predicate="dwithin", distance=30.0)
            near = [int(k) for k in near if int(k) not in used and compatible(i["typ"], survey[int(k)]["typ"])]
            if not near:
                continue
            k = min(near, key=lambda k: np.hypot(survey[k]["x"] - i["x"], survey[k]["y"] - i["y"]))
            used.add(k)
            s = survey[k]
            i.update(zdroj="osm+pruzkum2021", otevreno=i["otevreno"] or s["otevreno"], plocha=s["plocha"],
                     objekt=s["objekt"], elektro=i["elektro"] or s["elektro"])
    return items + [s for k, s in enumerate(survey) if k not in used]


class Buildings:
    """Půdorysy domů (průzkum budov s číslem RÚIAN, mimo něj OSM) a jejich fasády do ulice."""

    def __init__(self, data):
        parts = {}
        for g, p in data["pruzkum_budov"].items():
            if p.get("kod_ruian"):
                parts.setdefault(str(int(p["kod_ruian"])), []).append(g)
        polys, codes = [], []
        for code, geoms in parts.items():
            for q in polygons_of(shapely.union_all(np.array(geoms, dtype=object), grid_size=0.05)):
                polys.append(q)
                codes.append(code)
        known = shapely.STRtree(np.array(polys, dtype=object))
        for g, _ in data["osm_buildings"].items():
            for q in polygons_of(g):
                if not len(known.query(q.representative_point(), predicate="within")):
                    polys.append(q)
                    codes.append(None)
        self.polys, self.codes = polys, codes
        self.tree = shapely.STRtree(np.array(polys, dtype=object))
        roads = [g for g, t in data["osm_roads"].items()
                 if t.get("highway") not in ("motorway", "motorway_link", "trunk", "trunk_link", "proposed",
                                             "construction", "corridor")
                 and t.get("tunnel") != "yes"]
        self.roads = np.array(roads, dtype=object)
        self.road_tree = shapely.STRtree(self.roads)
        self.cache = {}

    def find(self, x, y, limit=12.0):
        p = Point(x, y)
        inside = self.tree.query(p, predicate="within")
        if len(inside):
            return int(inside[0])
        near = self.tree.query(p, predicate="dwithin", distance=limit)
        return int(min(near, key=lambda i: self.polys[i].distance(p))) if len(near) else None

    def facades(self, i):
        """Strany domu s volným výhledem: (začátek, směr, normála ven, délka, vzdálenost k ulici)."""
        if i in self.cache:
            return self.cache[i]
        out = []
        ring = np.asarray(orient(self.polys[i], 1.0).exterior.simplify(0.25).coords)[:, :2]
        for a, b in zip(ring[:-1], ring[1:]):
            length = float(np.hypot(*(b - a)))
            if length < 1.5:
                continue
            u = (b - a) / length
            n = np.array([u[1], -u[0]])
            mid = (a + b) / 2
            if len(self.tree.query(Point(*(mid + n * 0.8)), predicate="within")):
                continue                                    # sousední dům přilepený na stěnu
            ray = LineString([mid + n * 0.3, mid + n * 35.0])
            road = 60.0
            hits = self.road_tree.query(ray, predicate="intersects")
            if len(hits):
                cross = shapely.intersection(self.roads[hits], ray)
                road = float(min(Point(*mid).distance(c) for c in cross))
                blocked = self.tree.query(LineString([mid + n * 0.3, mid + n * max(road, 0.4)]),
                                          predicate="intersects")
                if any(int(k) != i for k in blocked):
                    road = 45.0
            out.append((a, u, n, length, road))
        self.cache[i] = out
        return out


def level_of(value):
    try:
        return min(float(v) for v in str(value).replace(",", ".").split(";"))
    except ValueError:
        return 0.0


def district_index(gj):
    names = [f["properties"]["nazev"] for f in gj["features"]]
    tree = shapely.STRtree(np.array([shape(f["geometry"]) for f in gj["features"]], dtype=object))

    def find(x, y):
        hit = tree.query(Point(x, y), predicate="within")
        return names[int(hit[0])] if len(hit) else None
    return find


def place(items, data, gj):
    """Každé provozovně najde dům a stranu do ulice a rozmístí výlohy, ať se nepřekrývají."""
    buildings = Buildings(data)
    entrances = [g for g, t in data["osm_points"].items() if "entrance" in t]
    entrance_tree = shapely.STRtree(np.array(entrances, dtype=object)) if entrances else None
    malls = [(i["area"], i["nazev"]) for i in items if i["typ"] == "nakupni_centrum" and i["area"] is not None]
    mall_tree = shapely.STRtree(np.array([m[0] for m in malls], dtype=object)) if malls else None
    district = district_index(gj)

    walls = {}
    for it in items:
        x, y = it["x"], it["y"]
        it["mc"] = district(x, y)
        it["sirka"] = max(SIRKA.get(it["typ"], 3.2), PLOCHA.get(it.get("plocha"), 0))
        it["misto"] = "fasada"
        i = buildings.find(x, y)
        it["budova"] = buildings.codes[i] if i is not None else None
        if mall_tree is not None and it["typ"] != "nakupni_centrum":
            hit = mall_tree.query(Point(x, y), predicate="within")
            if len(hit):
                it["v_centru"] = malls[int(hit[0])][1]
                it["misto"] = "uvnitr"
        if it.get("objekt") in ("nákupní centrum", "obchodní dům") and it["typ"] != "nakupni_centrum":
            it["misto"] = "uvnitr"
        if it.get("level") is not None and level_of(it["level"]) != 0:
            it["misto"] = "uvnitr"
        if it.get("objekt") == "stánek" or i is None or it["typ"] in ("cerpaci_stanice", "trznice"):
            it["misto"] = "volne" if it["misto"] == "fasada" else it["misto"]
            continue
        if it["misto"] == "uvnitr":
            continue
        poly = buildings.polys[i]
        if poly.area > 1500 and poly.exterior.distance(Point(x, y)) > 15 and it["area"] is None \
                and it["typ"] != "nakupni_centrum":
            it["misto"] = "uvnitr"                          # hluboko uvnitř velké budovy
            continue
        sides = buildings.facades(i)
        if not sides:
            it["misto"] = "uvnitr"
            continue
        p = np.array([x, y])

        def score(k):
            a, u, _n, length, road = sides[k]
            t = np.clip((p - a) @ u, 0, length)
            return np.hypot(*(a + u * t - p)) + 0.4 * road + (6 if length < it["sirka"] else 0)

        k = min(range(len(sides)), key=score)
        a, u, n, length, _road = sides[k]
        t = float(np.clip((p - a) @ u, 0, length))
        if entrance_tree is not None:                       # vchod z OSM na téže stěně
            near = entrance_tree.query(Point(x, y), predicate="dwithin", distance=10.0)
            wall = LineString([a, a + u * length])
            near = [entrances[int(e)] for e in near if wall.distance(entrances[int(e)]) < 0.8]
            if near:
                e = min(near, key=lambda g: g.distance(Point(x, y)))
                t = float((np.array([e.x, e.y]) - a) @ u)
                it["vchod_osm"] = True
        it["t"] = t
        walls.setdefault((i, k), []).append(it)

    for (i, k), group in walls.items():
        a, u, n, length, _road = buildings.facades(i)[k]
        room = max(length - 0.4, 0.0)
        group.sort(key=lambda it: (it["nazev"] is None, it["t"]))
        fit = max(int(room // MIN_SIRKA), 1)
        for it in group[fit:]:
            it["misto"] = "uvnitr"                          # na stěnu se už nevejde
        group = sorted(group[:fit], key=lambda it: it["t"])
        total = sum(it["sirka"] for it in group)
        scale = min(room / total, 1.0) if total else 1.0
        for it in group:
            it["sirka"] = round(max(it["sirka"] * scale, min(MIN_SIRKA, length)), 2)
        edge = 0.2
        for it in group:
            it["t"] = max(it["t"], edge + it["sirka"] / 2)
            edge = it["t"] + it["sirka"] / 2
        edge = length - 0.2
        for it in reversed(group):
            it["t"] = min(it["t"], edge - it["sirka"] / 2)
            edge = it["t"] - it["sirka"] / 2
        for it in group:
            pos = a + u * it["t"]
            it["x"], it["y"] = float(pos[0]), float(pos[1])
            it["uhel"] = round(float(np.degrees(np.arctan2(n[1], n[0])) % 360), 1)
    return items


def build(blocks, data, gj, outdir):
    items = place(collect(data), data, gj)
    index = {b: [] for b in blocks}
    for it in items:
        b = (int(it["x"] // BLOCK), int(it["y"] // BLOCK))
        if b in index and it["mc"]:
            index[b].append(it)

    counts, rows = {}, []
    for b, group in index.items():
        dmt = Raster.load(SRC / "dmt1m" / f"{block_name(b)}.tif", b)
        features = []
        for it in group:
            x, y = it["x"], it["y"]
            a = np.radians(it.get("uhel", 0))
            out = 0.7 if "uhel" in it else 0.0
            z = float(dmt.at(x + out * np.cos(a), y + out * np.sin(a))) if dmt is not None else None
            inside = it["misto"] == "uvnitr"
            features.append(point(x, y, z, typ=it["typ"], nazev=it["nazev"], elektro=it["elektro"],
                                  otevreno=it["otevreno"], budova=it["budova"], uhel=it.get("uhel"),
                                  sirka=None if inside else it["sirka"], misto=it["misto"],
                                  v_centru=it.get("v_centru"), vchod_osm=it.get("vchod_osm"),
                                  mc=it["mc"], zdroj=it["zdroj"]))
            rows.append([it["typ"], it["elektro"] or "", it["nazev"] or "", it["mc"], round(x, 1), round(y, 1),
                         it["budova"] or "", it["otevreno"] or "", it["misto"], it["zdroj"]])
            counts[it["typ"]] = counts.get(it["typ"], 0) + 1
        write_geojson(outdir / f"{block_name(b)}.geojson", features)

    outdir.mkdir(parents=True, exist_ok=True)
    with (outdir / "obchody.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["typ", "elektro", "nazev", "mestska_cast", "E", "N", "ruian_ibo", "otevreno", "misto", "zdroj"])
        w.writerows(sorted(rows, key=lambda r: (r[3], r[0], r[2])))
    (outdir / "pocty.json").write_text(json.dumps(dict(sorted(counts.items(), key=lambda c: -c[1])),
                                                  ensure_ascii=False), encoding="utf-8")
    vylohy.build(outdir)
    log(f"  obchody: {len(rows)}, z toho elektro {counts.get('elektro', 0)}")
    return rows
