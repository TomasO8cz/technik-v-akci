"""Parkoviště pro mapu ve hře (modré P): střed, vjezd, název, druh a přibližný počet míst.

Parkoviště, parkovací domy a P+R z OpenStreetMap (ODbL), parkovací domy města doplněné
z jeho sady o obsazenosti (CC BY). Stání podél ulic a soukromá parkoviště se vynechávají,
malá (pod 15 míst) také, aby mapa nebyla přeplněná.

Výstup ue/_raw/parkoviste/parkoviste.geojson (celé Brno v jednom souboru) a ikona P.png.
  .venv/Scripts/python.exe -I mapa/parkoviste.py
"""
import re
import sys
from pathlib import Path

import numpy as np
import shapely
from PIL import Image, ImageDraw
from shapely.geometry import Point, shape
from shapely.ops import nearest_points

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nacteni  # noqa: E402
from spolecne import (BLOCK, RAW, SRC, Raster, block_box, block_name, districts, log, point,  # noqa: E402
                      polygons_of, selected_blocks, write_geojson)

PODEL_ULICE = ("street_side", "lane", "on_kerb", "layby", "half_on_kerb")
NEVEREJNE = ("private", "no", "permit", "employees", "residents")
MIN_MIST = 15
PLOCHA_NA_MISTO = 27.0          # m² na jedno stání včetně uliček
PR = re.compile(r"\bP\s*\+\s*R\b")


def number(value):
    try:
        return int(float(str(value).split(";")[0]))
    except (TypeError, ValueError):
        return None


def structure(t):
    kind = t.get("parking") or t.get("parking_entrance") or ""
    if kind in ("multi-storey", "rooftop") or t.get("building") in ("parking", "yes"):
        return "parkovaci_dum"
    return "podzemni" if kind == "underground" else "povrchove"


def is_pr(t):
    return t.get("park_ride") not in (None, "no") or bool(PR.search(t.get("name") or ""))


def lots_from_areas(data):
    """Plochy z OSM; dílky jednoho parkoviště (do 6 m od sebe) se spojí do jednoho."""
    parts = []
    for layer in (data["osm_areas"], data["osm_buildings"]):
        for g, t in layer.items():
            if t.get("amenity") != "parking" or t.get("parking") in PODEL_ULICE or t.get("access") in NEVEREJNE:
                continue
            for poly in polygons_of(g):
                levels = number(t.get("building:levels") or t.get("levels")) or 3
                kind = structure(t)
                floors = levels if kind == "parkovaci_dum" else 1
                capacity = number(t.get("capacity"))
                parts.append({"geom": poly, "stavba": kind, "nazev": t.get("name"), "pr": is_pr(t),
                              "pristup": t.get("access"), "mist": capacity,
                              "odhad": None if capacity else poly.area * floors / PLOCHA_NA_MISTO})
    lots = []
    for kind in ("povrchove", "parkovaci_dum", "podzemni"):
        group = [p for p in parts if p["stavba"] == kind]
        if not group:
            continue
        merged = polygons_of(shapely.union_all(shapely.buffer(np.array([p["geom"] for p in group], dtype=object), 3.0)))
        tree = shapely.STRtree(np.array(merged, dtype=object))
        members = [[] for _ in merged]
        for p in group:
            hit = tree.query(p["geom"].representative_point(), predicate="within")
            if len(hit):
                members[int(hit[0])].append(p)
        for geom, own in zip(merged, members):
            if not own:
                continue
            access = {p["pristup"] for p in own}
            lots.append({"geom": geom.buffer(-2.5) if not geom.buffer(-2.5).is_empty else geom, "stavba": kind,
                         "nazev": next((p["nazev"] for p in own if p["nazev"] and len(p["nazev"]) > 1), None),
                         "pr": any(p["pr"] for p in own),
                         "pristup": "zakaznici" if access == {"customers"} else
                         "verejne" if access & {"yes", "permissive"} else "neuvedeno",
                         "mist": int(sum(p["mist"] or p["odhad"] for p in own)),
                         "mist_odhad": any(not p["mist"] for p in own), "zdroj": "osm"})
    return lots


def add_points(lots, data):
    """Parkoviště zakreslená jen bodem, podzemní a domy známé jen podle vjezdu."""
    entrances = []
    for g, t in data["osm_points"].items():
        amenity = t.get("amenity")
        if amenity == "parking_entrance" and t.get("access") not in NEVEREJNE:
            entrances.append((g, t))
        elif amenity == "parking" and t.get("parking") not in PODEL_ULICE and t.get("access") not in NEVEREJNE:
            if all(lot["geom"].distance(g) > 30 for lot in lots):
                lots.append({"geom": g, "stavba": structure(t), "nazev": t.get("name"), "pr": is_pr(t),
                             "pristup": "zakaznici" if t.get("access") == "customers" else "verejne",
                             "mist": number(t.get("capacity")), "mist_odhad": False, "zdroj": "osm"})
    for g, t in entrances:
        # samotný vjezd bez plochy: jen veřejné a pojmenované, jinak jde o domovní garáže
        if not (t.get("name") or t.get("access") in ("yes", "customers")):
            continue
        if all(lot["geom"].distance(g) > 80 for lot in lots):
            lots.append({"geom": g, "stavba": structure(t), "nazev": t.get("name"), "pr": is_pr(t),
                         "pristup": "zakaznici" if t.get("access") == "customers" else "verejne",
                         "mist": number(t.get("capacity")), "mist_odhad": False, "zdroj": "osm"})
    return [g for g, _t in entrances]


def add_city(lots, data):
    for g, p in data["parkovaci_domy"].items():
        pt = g if g.geom_type == "Point" else g.representative_point()
        name = (p.get("name") or "").strip() or None
        near = [lot for lot in lots if lot["geom"].distance(pt) < 60 and lot["stavba"] != "povrchove"]
        if near:
            lot = min(near, key=lambda item: item["geom"].distance(pt))
            lot["zdroj"] = "osm+mesto"
        else:
            lot = {"geom": pt, "stavba": "parkovaci_dum", "pr": False, "pristup": "verejne", "zdroj": "mesto"}
            lots.append(lot)
        lot.update(nazev=name or lot.get("nazev"), mist=number(p.get("capacity")) or lot.get("mist"),
                   mist_odhad=False, pr=lot["pr"] or bool(PR.search(name or "")))


def entrance_of(lot, entrances, entrance_tree, roads, road_tree):
    """Vjezd: z OSM, jinak kde do parkoviště vjíždí cesta, jinak nejbližší místo k silnici."""
    geom = lot["geom"]
    if entrance_tree is not None:
        near = [entrances[int(i)] for i in entrance_tree.query(geom, predicate="dwithin", distance=30.0)]
        if near:
            return min(near, key=geom.distance)
    if road_tree is None:
        return None
    if geom.geom_type == "Polygon":
        edge = geom.exterior
        crossings = []
        for i in road_tree.query(edge, predicate="intersects"):
            hit = shapely.intersection(roads[int(i)], edge)
            crossings += list(getattr(hit, "geoms", [hit]))
        crossings = [c for c in crossings if c.geom_type == "Point"]
        if crossings:
            main = [g for g, t in lot["streets"]]
            return min(crossings, key=lambda c: min((m.distance(c) for m in main), default=0.0))
    i = road_tree.nearest(geom)
    return nearest_points(geom, roads[int(i)])[0] if i is not None else None


def icon(path):
    img = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, 127, 127], 18, fill="#1565c0")
    d.rectangle([40, 26, 56, 102], fill="white")                     # písmeno P
    d.rounded_rectangle([40, 26, 94, 74], 22, fill="white")
    d.rectangle([40, 26, 66, 74], fill="white")
    d.rounded_rectangle([56, 40, 78, 60], 9, fill="#1565c0")
    d.rectangle([56, 40, 66, 60], fill="#1565c0")
    img.save(path)


def build(blocks, data, gj, outdir):
    lots = lots_from_areas(data)
    entrances = add_points(lots, data)
    add_city(lots, data)

    car = [(g, t) for g, t in data["osm_roads"].items()
           if t.get("highway") not in ("footway", "path", "steps", "cycleway", "pedestrian", "platform",
                                       "corridor", "proposed", "construction", "motorway", "trunk")]
    roads = np.array([g for g, _ in car], dtype=object)
    road_tree = shapely.STRtree(roads) if len(car) else None
    streets = [(g, t) for g, t in car if t.get("highway") != "service"]
    street_tree = shapely.STRtree(np.array([g for g, _ in streets], dtype=object)) if streets else None
    entrance_tree = shapely.STRtree(np.array(entrances, dtype=object)) if entrances else None
    city = shapely.union_all(np.array([shape(f["geometry"]) for f in gj["features"]], dtype=object))
    shapely.prepare(city)
    known = set(blocks)
    rasters, features = {}, []
    for lot in lots:
        keep = lot["pr"] or lot["nazev"] or lot["stavba"] != "povrchove" or (lot["mist"] or 0) >= MIN_MIST
        centre = lot["geom"] if lot["geom"].geom_type == "Point" else lot["geom"].representative_point()
        block = (int(centre.x // BLOCK), int(centre.y // BLOCK))
        if not keep or block not in known or not city.contains(centre):
            continue
        lot["streets"] = [streets[int(i)] for i in street_tree.query(lot["geom"], predicate="dwithin", distance=40.0)] \
            if street_tree is not None else []
        entry = entrance_of(lot, entrances, entrance_tree, roads, road_tree)
        if block not in rasters:
            rasters[block] = Raster.load(SRC / "dmt1m" / f"{block_name(block)}.tif", block)
        dmt = rasters[block]
        z = float(dmt.at(centre.x, centre.y)) if dmt is not None else None
        kind = "p_r" if lot["pr"] else lot["stavba"]
        features.append(point(centre.x, centre.y, z, druh=kind, stavba=lot["stavba"], nazev=lot["nazev"],
                              mist=lot["mist"], mist_odhad=lot["mist_odhad"] or None, pristup=lot["pristup"],
                              vjezd=[round(entry.x, 2), round(entry.y, 2)] if entry is not None else None,
                              zdroj=lot["zdroj"]))
    outdir.mkdir(parents=True, exist_ok=True)
    write_geojson(outdir / "parkoviste.geojson", features)
    icon(outdir / "P.png")
    kinds = {}
    for f in features:
        kinds[f["properties"]["druh"]] = kinds.get(f["properties"]["druh"], 0) + 1
    log(f"  parkoviště: {len(features)} {kinds}")
    return features


def main():
    from shapely.ops import unary_union
    gj = districts()
    blocks = selected_blocks(None, gj)
    bounds = unary_union([block_box(b, 100) for b in blocks]).bounds
    polys = nacteni.osm("brno.osm.pbf", "multipolygons", bounds,
                        lambda t: t.get("amenity") == "parking")
    data = {"osm_areas": polys, "osm_buildings": nacteni.Layer([], []),
            "osm_points": nacteni.osm("brno.osm.pbf", "points", bounds,
                                      lambda t: t.get("amenity") in ("parking", "parking_entrance")),
            "osm_roads": nacteni.osm("brno.osm.pbf", "lines", bounds, lambda t: "highway" in t),
            "parkovaci_domy": nacteni.brno_points("parkovaci_domy")}
    build(blocks, data, gj, RAW / "parkoviste")


if __name__ == "__main__":
    main()
