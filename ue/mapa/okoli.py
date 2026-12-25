"""Okolí města (6 km za hranicí): terén, ortofoto, lesy, vesnice, silnice, voda.

Slouží jako kulisa do dálky, hráč se tam nedostane, proto je všechno hrubé.
"""
import json
import shutil

import numpy as np
import shapely
from shapely.geometry import box, shape
from shapely.ops import unary_union

import nacteni
from povrchy import highway, road_width
from spolecne import SRC, feature, geo_polygon, lines_of, log, polygons_of, write_geojson

SILNICE = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential"}


def house_height(tags):
    try:
        return max(3.0, float(tags["height"].split()[0].replace(",", ".")))
    except (KeyError, ValueError, IndexError):
        pass
    try:
        return 3.0 * max(1, int(float(tags["building:levels"]))) + 2.0
    except (KeyError, ValueError):
        kind = tags.get("building")
        return {"apartments": 14.0, "industrial": 8.0, "warehouse": 8.0, "church": 18.0, "garage": 3.0,
                "garages": 3.0, "shed": 3.0}.get(kind, 6.5)


def build(gj, outdir):
    src = SRC / "okoli"
    if not (src / "rozsah.json").exists():
        log("okolí není stažené, přeskakuji")
        return
    outdir.mkdir(parents=True, exist_ok=True)
    tiles = json.loads((src / "rozsah.json").read_bytes())
    for t in tiles:
        for name in (f"orto_{t['nazev']}.jpg", f"teren_{t['nazev']}.tif"):
            shutil.copy(src / name, outdir / name)
        t.update(orto=f"orto_{t['nazev']}.jpg", teren=f"teren_{t['nazev']}.tif", teren_krok_m=16)
    (outdir / "popis.json").write_text(json.dumps(tiles), encoding="utf-8")

    x0 = min(t["x0"] for t in tiles)
    y0 = min(t["y0"] for t in tiles)
    x1 = max(t["x0"] + t["velikost"] for t in tiles)
    y1 = max(t["y0"] + t["velikost"] for t in tiles)
    city = unary_union([shape(f["geometry"]) for f in gj["features"]])
    ring = box(x0, y0, x1, y1).difference(city)
    shapely.prepare(ring)

    def outside(g):
        return ring.intersects(g.representative_point())

    def clipped(layer, keep_area):
        for g, t in layer.items():
            if keep_area(t):
                for p in polygons_of(g):
                    if ring.intersects(p):
                        yield p.intersection(ring), t

    polys = nacteni.osm("jmk.osm.pbf", "multipolygons", (x0, y0, x1, y1),
                        lambda t: "building" in t or t.get("landuse") in ("forest", "reservoir", "residential",
                                                                          "vineyard", "orchard")
                        or t.get("natural") in ("wood", "water"))
    lines = nacteni.osm("jmk.osm.pbf", "lines", (x0, y0, x1, y1),
                        lambda t: highway(t) in SILNICE or t.get("railway") == "rail"
                        or t.get("waterway") == "river")

    for name, match in (("les", lambda t: t.get("landuse") == "forest" or t.get("natural") == "wood"),
                        ("voda", lambda t: t.get("natural") == "water" or t.get("landuse") == "reservoir"),
                        ("zastavba", lambda t: t.get("landuse") == "residential"),
                        ("sady", lambda t: t.get("landuse") in ("vineyard", "orchard"))):
        feats = []
        for g, t in clipped(polys, match):
            for p in polygons_of(shapely.simplify(g, 6)):
                if p.area > 400:
                    feats.append(feature(geo_polygon(p), typ=t.get("landuse") or t.get("natural")))
        write_geojson(outdir / f"{name}.geojson", feats)
        log(f"  okolí {name}: {len(feats)}")

    houses = []
    for g, t in polys.items():
        if "building" not in t or not outside(g):
            continue
        for p in polygons_of(shapely.simplify(g, 1.0)):
            if p.area > 20:
                houses.append(feature(geo_polygon(shapely.geometry.Polygon(p.exterior)), typ=t["building"],
                                      vyska=round(house_height(t), 1)))
    write_geojson(outdir / "budovy.geojson", houses)
    log(f"  okolí budovy: {len(houses)}")

    roads = []
    for g, t in lines.items():
        for part in lines_of(shapely.simplify(g.intersection(ring), 3)):
            if part.length < 10:
                continue
            typ = "zeleznice" if t.get("railway") else "reka" if t.get("waterway") else highway(t)
            width = 5.0 if t.get("railway") else 14.0 if t.get("waterway") else road_width(t)
            coords = [[round(float(x), 1), round(float(y), 1)] for x, y in np.asarray(part.coords)[:, :2]]
            roads.append(feature({"type": "LineString", "coordinates": coords}, typ=typ, sirka=width,
                                 nazev=t.get("name")))
    write_geojson(outdir / "cary.geojson", roads)
    log(f"  okolí silnice a řeky: {len(roads)}")
