"""Vodorovné značení: zebry na přechodech, čáry mezi pruhy a stopčáry.

Výstup znaceni/{blok}.geojson: plošky bílé barvy s výškou v bodech, stačí je položit na vozovku.
Šířka pruhu vychází ze stejné šířky silnice jako povrch `vozovka` (lanes × 3 m nebo typ silnice).
"""
from collections import Counter

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import substring

from linie import crossing_lines
from povrchy import VOZOVKY, highway, on_bridge, road_width, underground
from spolecne import block_box, block_name, feature, lines_of, polygons_of, write_geojson

LINE_W = 0.125
DASH, GAP = 3.0, 6.0
MAIN = {"motorway", "trunk", "primary", "secondary", "tertiary"}


def direction(line, s):
    a, b = line.interpolate(max(s - 0.5, 0)), line.interpolate(min(s + 0.5, line.length))
    d = np.array([b.x - a.x, b.y - a.y])
    return d / (np.linalg.norm(d) or 1.0)


def rectangle(centre, u, along, across):
    n = np.array([-u[1], u[0]])
    c = np.asarray(centre)
    return Polygon([c + u * sa * along / 2 + n * sn * across / 2
                    for sa, sn in ((-1, -1), (1, -1), (1, 1), (-1, 1))])


def zebra(line):
    """Pruhy zebry kladené po směru chůze; samy leží podél osy silnice."""
    for s in np.arange(0.25, line.length, 1.0):
        p = line.interpolate(s)
        yield rectangle((p.x, p.y), direction(line, s), 0.5, 4.0)


def junctions(roads):
    """Body, kde se potkávají aspoň tři větve."""
    degree = Counter()
    for g, _t in roads:
        c = np.round(np.asarray(g.coords), 1)
        for i, p in enumerate(c):
            degree[tuple(p)] += 1 if i in (0, len(c) - 1) else 2
    return [Point(p) for p, d in degree.items() if d >= 3]


def lanes_of(tags):
    try:
        return max(1, min(int(tags["lanes"]), 8))
    except (KeyError, ValueError):
        if highway(tags) not in MAIN:
            return 1
        return 1 if tags.get("oneway") == "yes" else 2


def lane_lines(line, tags):
    """Osy čar mezi pruhy jako (lomená čára, přerušovaná?)."""
    n, width = lanes_of(tags), road_width(tags)
    if n < 2:
        return
    oneway = tags.get("oneway") in ("yes", "-1") or highway(tags) in ("motorway",)
    for k in range(1, n):
        offset = -width / 2 + k * width / n
        dashed = not (not oneway and n >= 4 and k == n // 2)     # střed čtyřpruhu je plná čára
        for part in lines_of(shapely.offset_curve(line, offset, join_style="mitre") if offset else line):
            yield part, dashed


def build(block, data, parts, dmt, outdir):
    area = block_box(block)
    road = shapely.union_all(np.array(parts.get("vozovka", []) + [Point(0, 0).buffer(0.01)], dtype=object))
    shapely.prepare(road)
    roads = [(g, t) for g, t in data["osm_roads"].items(block_box(block, 20))
             if highway(t) in VOZOVKY and g.geom_type == "LineString" and not underground(t) and not on_bridge(t)]
    crossings = crossing_lines(block, data)
    skip = [j.buffer(9, quad_segs=2) for j in junctions(roads)]
    skip += [c.buffer(3, quad_segs=2) for c in crossings]
    skip = shapely.union_all(np.array(skip, dtype=object)) if skip else None

    paint = []                                  # (typ, polygon)
    for c in crossings:
        paint += [("zebra", r) for r in zebra(c)]
    for g, t in roads:
        for axis, dashed in lane_lines(g, t):
            if skip is not None:
                axis = axis.difference(skip)
            for part in lines_of(axis):
                if not dashed:
                    for s in np.arange(0, part.length, 4.0):
                        piece = substring(part, s, min(s + 4.0, part.length))
                        paint.append(("cara_plna", piece.buffer(LINE_W / 2, cap_style="flat")))
                    continue
                for s in np.arange(0, part.length - 1.0, DASH + GAP):
                    dash = substring(part, s, min(s + DASH, part.length))
                    paint.append(("cara_prerusovana", dash.buffer(LINE_W / 2, cap_style="flat")))

    if roads:
        tree = shapely.STRtree(np.array([g for g, _ in roads], dtype=object))
        for g, t in data["osm_points"].items(area):
            if t.get("highway") not in ("traffic_signals", "stop"):
                continue
            line, tags = roads[int(tree.nearest(g))]
            if line.distance(g) > 1.5:
                continue
            u, width = direction(line, line.project(g)), road_width(tags)
            if tags.get("oneway") == "yes":
                paint.append(("stopcara", rectangle((g.x, g.y), u, 0.5, width)))
                continue
            side = t.get("traffic_signals:direction") or t.get("direction")
            if side not in ("forward", "backward"):
                continue
            d = u if side == "forward" else -u
            right = np.array([d[1], -d[0]])
            paint.append(("stopcara", rectangle(np.array([g.x, g.y]) + right * width / 4, d, 0.5, width / 2)))

    feats = []
    for typ, geom in paint:
        if geom.is_empty or not road.intersects(geom):
            continue
        for p in polygons_of(geom.intersection(road).intersection(area)):
            if p.area < 0.08:
                continue
            c = np.asarray(shapely.segmentize(p, 2.0).exterior.coords)
            z = dmt.at(c[:, 0], c[:, 1]) + 0.015
            if not np.isfinite(z).all():
                continue
            ring = [[round(float(x), 2), round(float(y), 2), round(float(h), 2)] for (x, y), h in zip(c, z)]
            feats.append(feature({"type": "Polygon", "coordinates": [ring]}, typ=typ))
    write_geojson(outdir / f"{block_name(block)}.geojson", feats)
    return len(feats)
