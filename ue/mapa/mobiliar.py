"""Mobiliář: lampy, lavičky, koše, kontejnery, sloupky, hroby, parkovací místa, ...

Body mají `typ`, výšku země v souřadnici z a `uhel` (stupně, 0 = na východ, proti směru
hodinových ručiček), kde ho zdroj nebo okolí prozrazuje.
"""
import math
import re

import numpy as np
import shapely
from shapely.geometry import Point

from povrchy import VOZOVKY, highway, road_width, underground
from spolecne import block_box, block_name, hash_int, point, polygons_of, write_geojson

BARVY_KONTEJNERU = {"papír": "modra", "plast": "zluta", "sklo barevné": "zelena", "sklo bílé": "bila",
                    "sklo": "zelena", "bio": "hneda", "kov": "seda", "textil": "cervena",
                    "nápojový": "oranzova", "elektro": "cervena"}


def bearing(dx, dy):
    return round(math.degrees(math.atan2(dy, dx)) % 360, 1)


def lamp_height(code, place):
    m = re.match(r"^\D*?(\d+(?:[,.]\d)?)", (code or "").replace("Typ Brno", ""))
    if m:
        h = float(m.group(1).replace(",", "."))
        if 3 <= h <= 25:
            return h
    return 4.5 if "sadový" in (place or "") else 8.0


class Roads:
    """Nejbližší silnice k bodu (pro natočení lamp, laviček a kontejnerů)."""

    def __init__(self, data, area):
        items = [(g, road_width(t)) for g, t in data["osm_roads"].items(area)
                 if highway(t) in VOZOVKY and not underground(t) and g.geom_type == "LineString"]
        self.lines = np.array([g for g, _ in items], dtype=object)
        self.width = [w for _, w in items]
        self.tree = shapely.STRtree(self.lines) if len(items) else None

    def nearest(self, x, y, limit=30.0):
        """(vzdálenost, bod na ose, směr osy (dx, dy), šířka) nebo None."""
        if self.tree is None:
            return None
        p = Point(x, y)
        i = int(self.tree.nearest(p))
        line = self.lines[i]
        d = line.distance(p)
        if d > limit:
            return None
        s = line.project(p)
        q = line.interpolate(s)
        a, b = line.interpolate(max(s - 1, 0)), line.interpolate(min(s + 1, line.length))
        length = math.hypot(b.x - a.x, b.y - a.y) or 1.0
        return d, (q.x, q.y), ((b.x - a.x) / length, (b.y - a.y) / length), self.width[i]


def graves(layer, area, dmt, add):
    for g, _p in layer.items(area):
        for poly in polygons_of(g):
            c = poly.representative_point()
            rect = poly.minimum_rotated_rectangle
            if rect.geom_type != "Polygon":
                continue
            pts = np.asarray(rect.exterior.coords)[:4]
            a, b = pts[1] - pts[0], pts[2] - pts[1]
            long_, short = (a, b) if np.linalg.norm(a) >= np.linalg.norm(b) else (b, a)
            add(c.x, c.y, "hrob", uhel=bearing(*long_), delka=round(float(np.linalg.norm(long_)), 1),
                sirka=round(float(np.linalg.norm(short)), 1))


def parked(poly, roads, add, blocked):
    """Místa k zaparkování v pruhu nebo na parkovišti (auta do nich dává vlákno o dopravě)."""
    rect = poly.minimum_rotated_rectangle
    if rect.geom_type != "Polygon":
        return
    pts = np.asarray(rect.exterior.coords)[:4]
    a, b = pts[1] - pts[0], pts[2] - pts[1]
    u, v = (a, b) if np.linalg.norm(a) >= np.linalg.norm(b) else (b, a)
    lu, lv = float(np.linalg.norm(u)), float(np.linalg.norm(v))
    if lu < 4.5 or lv < 1.6:
        return
    u, v = u / lu, v / lv
    centre = np.asarray(rect.centroid.coords)[0]
    inner = poly.buffer(-0.5)
    if inner.is_empty:
        return
    if lv < 3.8:                                   # podélné stání
        rows, step, along, car = [0.0], 5.8, u, 4.4
    elif lv < 8:                                   # jedna řada kolmých
        rows, step, along, car = [0.0], 2.6, v, 1.9
    else:                                          # parkoviště: řady po 5 m s uličkami
        k = int(lv // 8)
        rows = [(i - (k - 1) / 2) * 8.0 for i in range(k)]
        step, along, car = 2.6, v, 1.9
    n = int(lu // step)
    for row in rows:
        for i in range(n):
            q = centre + u * ((i - (n - 1) / 2) * step) + v * row
            if not inner.contains(Point(*q)) or blocked(*q):
                continue
            direction = along if hash_int(round(q[0], 1), round(q[1], 1)) & 1 else -along
            add(q[0], q[1], "parkovaci_misto", uhel=bearing(*direction))


def build(block, data, parts, dmt, outdir, heights):
    area = block_box(block)
    wide = block_box(block, 30)
    x0, y0, x1, y1 = area.bounds
    roads = Roads(data, wide)
    feats, taken = [], {}

    def near(x, y, typ, radius):
        for i in range(-1, 2):
            for j in range(-1, 2):
                for px, py in taken.get((typ, int(x // 4) + i, int(y // 4) + j), ()):
                    if (px - x) ** 2 + (py - y) ** 2 <= radius * radius:
                        return True
        return False

    def add(x, y, typ, dedupe=0.0, **props):
        """Přidá bod, pokud leží v bloku a není to opakování stejné věci z jiné sady."""
        if not (x0 <= x < x1 and y0 <= y < y1):
            return False
        if dedupe and near(x, y, typ, dedupe):
            return False
        taken.setdefault((typ, int(x // 4), int(y // 4)), []).append((x, y))
        deck = heights.on_deck(x, y)
        feats.append(point(x, y, dmt.at(x, y) if deck is None else deck, typ=typ, **props))
        return True

    def points_of(layer):
        for g, p in data[layer].items(area):
            for pt in getattr(g, "geoms", [g]):
                if pt.geom_type == "Point":
                    yield pt.x, pt.y, p

    for x, y, p in points_of("lampy"):
        place, code = p.get("typ_sv__místa") or "", p.get("typ_stožáru") or ""
        if place in ("Mimo provoz", "Podchod", "Slavnostní osvětlení", "Girlanda", "Stropní-Most-Zídka-Zemní"):
            continue
        if "DPMB" in code:
            typ = "stozar_trakcni"
        elif "Historick" in code or "LUCERNA" in code:
            typ = "lampa_historicka"
        elif place == "Výložník":
            typ = "lampa_na_zdi"
        elif place == "Převěs":
            typ = "lampa_prevesova"
        elif "sadový" in place:
            typ = "lampa_sadova"
        else:
            typ = "lampa"
        nr = roads.nearest(x, y, 20)
        angle = bearing(nr[1][0] - x, nr[1][1] - y) if nr and nr[0] > 0.3 else None
        add(x, y, typ, vyska=lamp_height(code, place), uhel=angle, stozar=code or None,
            svetel=p.get("počet_svítidel"))

    for x, y, p in points_of("mobiliar_nabytek"):
        kind = p.get("typ_tid") or ""
        typ = ("lavicka" if "Lavičky" in kind else "susak" if "Sušáky" in kind else
               "klepadlo" if "Klepadla" in kind else "stul" if "Stoly" in kind else
               "pristresek" if "Přístřešky" in kind else "ohniste" if "Ohniště" in kind else None)
        if not typ:
            continue
        angle = p.get("uhel")
        if typ == "lavicka" and not angle:
            nr = roads.nearest(x, y, 25)
            angle = bearing(nr[1][0] - x, nr[1][1] - y) if nr else None
        add(x, y, typ, uhel=angle, delka=p.get("delka") or None, sirka=p.get("sirka") or None,
            material=p.get("material_tid"))
    for x, y, p in points_of("mobiliar_doprava"):
        if (p.get("typ_tid") or "").startswith("Stojany"):
            add(x, y, "stojan_na_kola")
    for x, y, p in points_of("mobiliar_jine"):
        kind = p.get("typ_tid") or ""
        if "Stožáry" in kind:
            if not (near(x, y, "lampa", 2) or near(x, y, "lampa_sadova", 2) or near(x, y, "stozar_trakcni", 2)):
                add(x, y, "sloup")
        elif "zimní posyp" in kind:
            add(x, y, "nadoba_na_posyp")
        elif "Telefonní" in kind:
            add(x, y, "telefonni_budka")
        elif "Poštovní" in kind:
            add(x, y, "postovni_schranka")
        elif "Mříže" in kind:
            add(x, y, "mriz_stromu")
        elif "Plakát" in kind:
            add(x, y, "reklama")
    for x, y, p in points_of("mobiliar_hriste"):
        kind = p.get("typ_tid") or ""
        if "Herní" in kind:
            add(x, y, "herni_prvek")
        elif "Sportovní" in kind:
            add(x, y, "sportovni_prvek")
    for x, y, p in points_of("mobiliar_voda"):
        kind = p.get("typ_tid") or ""
        typ = "pitko" if "Pítka" in kind else "kasna" if "Kašny" in kind else "hydrant" if "Hydrant" in kind else None
        if typ:
            add(x, y, typ)
    for x, y, p in points_of("kose"):
        add(x, y, "kos", dedupe=0.5)
    for x, y, p in points_of("kontejnery"):
        kind = (p.get("komodita_odpad_separovany") or "").lower()
        color = next((v for k, v in BARVY_KONTEJNERU.items() if k in kind), "seda")
        # kontejnery jednoho stanoviště mají stejné souřadnice, rozestaví se vedle sebe
        k = len([1 for q in taken.get(("kontejner", int(x // 4), int(y // 4)), ()) if math.dist(q, (x, y)) < 0.5])
        nr = roads.nearest(x, y, 25)
        d = nr[2] if nr else (1.0, 0.0)
        if add(x, y, "kontejner", barva=color, uhel=bearing(*d), posun=round(k * 1.6, 1) or None):
            pass

    graves(data["hroby"], area, dmt, add)

    for g, t in data["osm_points"].items(area):
        x, y = g.x, g.y
        barrier = t.get("barrier")
        # semafory a dopravní značky dělá vlákno o dopravě, sem nepatří
        if barrier in ("bollard", "gate", "lift_gate", "block"):
            add(x, y, {"bollard": "sloupek", "gate": "brana", "lift_gate": "zavora", "block": "zabrana"}[barrier],
                dedupe=0.8)
        elif t.get("emergency") == "fire_hydrant":
            add(x, y, "hydrant", dedupe=2)
        elif t.get("amenity") == "post_box":
            add(x, y, "postovni_schranka", dedupe=8)
        elif t.get("amenity") == "bench":
            add(x, y, "lavicka", dedupe=4)
        elif t.get("amenity") == "waste_basket":
            add(x, y, "kos", dedupe=5)
        elif t.get("amenity") == "vending_machine":
            add(x, y, "automat", dedupe=1)
        elif t.get("historic") == "wayside_cross" or t.get("man_made") == "cross":
            add(x, y, "kriz", dedupe=2)
        elif t.get("historic") == "memorial" or t.get("tourism") == "artwork":
            add(x, y, "socha" if t.get("tourism") == "artwork" else "pomnik", dedupe=2, nazev=t.get("name"))
        elif t.get("advertising"):
            add(x, y, "reklama", dedupe=2)
        elif t.get("power") in ("pole", "tower"):
            add(x, y, "stozar_elektricky" if t["power"] == "tower" else "sloup_elektricky", dedupe=2)
        elif t.get("man_made") in ("chimney", "tower", "water_tower", "mast"):
            add(x, y, {"chimney": "komin", "tower": "vez", "water_tower": "vodojem", "mast": "stozar_vysilaci"}
                [t["man_made"]], dedupe=5, vyska=_number(t.get("height")))

    # parkovací místa: placená stání z města a parkoviště z OSM
    water_or_rail = shapely.union_all(np.array(parts.get("voda", []) + parts.get("koleje", [])
                                               + [Point(0, 0).buffer(0.1)], dtype=object))
    shapely.prepare(water_or_rail)

    def blocked(x, y):
        return water_or_rail.contains(Point(x, y))

    paid = [p for g, _ in data["placene_stani"].items(area) for p in polygons_of(g)]
    lots = [p for g, t in data["osm_areas"].items(area)
            if t.get("amenity") == "parking" and t.get("parking") not in ("underground", "multi-storey", "rooftop")
            for p in polygons_of(g)]
    for poly in paid + lots:
        parked(poly, roads, lambda x, y, typ, **kw: add(x, y, typ, dedupe=2.0, **kw), blocked)

    write_geojson(outdir / f"{block_name(block)}.geojson", feats)
    return len(feats)


def _number(v):
    try:
        return float(str(v).split()[0].replace(",", "."))
    except (ValueError, IndexError):
        return None
