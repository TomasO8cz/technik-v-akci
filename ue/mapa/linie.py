"""Liniové prvky: obrubníky, přechody, ploty, zdi, koleje, troleje, mosty, tunely, vodní toky.

Body linií jsou [E, N, výška]. Obrubník, plot a zeď mají v souřadnicích výšku země u paty
a v atributu `vyska` svoji výšku nad ní. Troleje a mostovky mají výšku přímo v bodech.
"""
import numpy as np
import shapely
from shapely.geometry import LineString, Point

import povrchy
import ruian
from nacteni import Layer
from povrchy import VOZOVKY, highway, on_bridge, road_width, underground
from spolecne import block_box, block_name, densify, feature, lines_of, write_geojson

TRAM_WIRE = 5.6      # výška troleje nad temenem kolejnice (m)
BUS_WIRE = 5.8
POLE_TOP = 8.0       # uchycení převěsu na trakčním stožáru (m)
BARRIERS = {"fence": ("plot", 1.6), "wall": ("zed", 2.0), "city_wall": ("hradba", 5.0),
            "retaining_wall": ("operna_zed", 2.0), "hedge": ("zivy_plot", 1.4),
            "guard_rail": ("svodidlo", 0.75), "handrail": ("zabradli", 1.0), "kerb": (None, 0)}


def gardens():
    """Hranice parcel typu zahrada z RÚIAN (na ulici u nich obvykle stojí plot)."""
    rings = [LineString(r) for r in ruian.parse()[1] if len(r) > 1]
    return Layer(rings, [{}] * len(rings))


def line3(xy, z, ndigits=2):
    return {"type": "LineString",
            "coordinates": [[round(float(x), ndigits), round(float(y), ndigits), round(float(h), ndigits)]
                            for (x, y), h in zip(xy, z)]}


def smooth(z, k=5):
    if len(z) < 3:
        return z
    k = min(k, len(z) | 1)
    pad = np.pad(z, k // 2, mode="edge")
    return np.convolve(pad, np.ones(k) / k, mode="valid")[:len(z)]


def deck_profile(xy, dmt, dmp):
    """Výška mostovky: povrch z DMP, očištěný o auta a koruny stromů nad mostem."""
    z = dmp.at(xy[:, 0], xy[:, 1]).astype(np.float64)
    ends = dmt.at(xy[[0, -1], 0], xy[[0, -1], 1]).astype(np.float64)
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(xy, axis=0).T))])
    straight = np.interp(s, [0, max(s[-1], 1e-6)], ends)
    k = 7
    pad = np.pad(z, k // 2, mode="edge")
    med = np.array([np.median(pad[i:i + k]) for i in range(len(z))])
    med = np.where((np.abs(med - straight) > 3.5) | ~np.isfinite(med), straight, med)
    med[0], med[-1] = ends
    return smooth(med)


class Clip:
    """Zahustí linii, ořízne ji na blok a vrací kusy i s výškou z dané funkce."""

    def __init__(self, area):
        self.area = area

    def __call__(self, g, zfn, step=4.0):
        for part in lines_of(g.intersection(self.area)):
            xy = densify(part.coords, step)
            if len(xy) >= 2:
                yield xy, zfn(xy)


def curbs(block, data, parts, crossings, ground, buildings):
    """Obrubník = okraj zpevněné vozovky a parkovišť v zastavěném území."""
    wide = povrchy.collect(block, data, margin=25)
    road = wide.get("vozovka", []) + wide.get("parkoviste", [])
    if not road:
        return []
    fast = [g.buffer((road_width(t) or 6) / 2 + 0.3, quad_segs=2)
            for g, t in data["osm_roads"].items(block_box(block, 25))
            if highway(t) in ("motorway", "trunk") and g.geom_type == "LineString"]
    road = shapely.union_all(np.array(road, dtype=object), grid_size=0.05)
    edge = shapely.boundary(road)
    built = [g for g in buildings] + wide.get("chodnik", [])
    if not built:
        return []
    near_town = shapely.union_all(shapely.buffer(np.array(built, dtype=object), 12, quad_segs=2))
    edge = edge.intersection(near_town).intersection(block_box(block))
    if fast:
        edge = edge.difference(shapely.union_all(np.array(fast, dtype=object)))
    edge = shapely.simplify(edge, 0.2)
    low = (shapely.union_all(np.array([c.buffer(2.0, cap_style="flat") for c in crossings], dtype=object))
           if crossings else None)
    feats = []
    for typ, geom in (("obrubnik", edge if low is None else edge.difference(low)),
                      ("obrubnik_snizeny", None if low is None else edge.intersection(low))):
        for part in lines_of(geom):
            if part.length < 0.8:
                continue
            xy = densify(part.coords, 4.0)
            feats.append(feature(line3(xy, ground(xy)), typ=typ, vyska=0.12 if typ == "obrubnik" else 0.02))
    return feats


def crossing_lines(block, data):
    """Přechody: z městské sady, doplněné o ty, které zná jen OSM."""
    area = block_box(block)
    out = [p for g, _ in data["prechody"].items(area) for p in lines_of(g)]
    roads = [(g, road_width(t)) for g, t in data["osm_roads"].items(area.buffer(10))
             if highway(t) in VOZOVKY and g.geom_type == "LineString" and not underground(t)]
    if not roads:
        return out
    tree = shapely.STRtree(np.array([g for g, _ in roads], dtype=object))
    for g, t in data["osm_points"].items(area):
        if t.get("highway") != "crossing" or t.get("crossing") in ("unmarked", "no"):
            continue
        if any(line.distance(g) < 8 for line in out):
            continue
        i = int(tree.nearest(g))
        line, width = roads[i]
        if line.distance(g) > 4:
            continue
        s = line.project(g)
        a, b = line.interpolate(max(s - 1, 0)), line.interpolate(min(s + 1, line.length))
        d = np.array([b.x - a.x, b.y - a.y])
        d /= np.linalg.norm(d) or 1.0
        n = np.array([-d[1], d[0]]) * width / 2
        out.append(LineString([(g.x - n[0], g.y - n[1]), (g.x + n[0], g.y + n[1])]))
    return out


def build(block, data, parts, dmt, dmp, poles, outdir):
    """poles = [(x, y)] trakčních stožárů v bloku (z městských lamp)."""
    area = block_box(block)
    clip = Clip(area)
    wide = block_box(block, 25)

    def ground(xy):
        return dmt.at(xy[:, 0], xy[:, 1])

    buildings = [g for g, _ in data["pruzkum_budov"].items(wide)]
    crossings = crossing_lines(block, data)
    feats = []
    for c in crossings:
        for xy, z in clip(c, ground, 2.0):
            feats.append(feature(line3(xy, z), typ="prechod", sirka=4.0))
    feats += curbs(block, data, parts, crossings, ground, buildings)

    barrier_lines = []
    for g, t in data["osm_lines"].items(area):
        kind = t.get("barrier")
        if kind not in BARRIERS or BARRIERS[kind][0] is None or g.geom_type != "LineString":
            continue
        typ, height = BARRIERS[kind]
        if typ == "zed" and t.get("wall") == "noise_barrier":
            typ, height = "protihlukova_stena", 3.5
        try:
            height = float(t["height"].split()[0].replace(",", "."))
        except (KeyError, ValueError, IndexError):
            pass
        barrier_lines.append(g)
        for xy, z in clip(g, ground):
            feats.append(feature(line3(xy, z), typ=typ, vyska=round(height, 2),
                                 material=t.get("fence_type") or t.get("material")))
    for g, p in data["technicke_prvky"].items(area):
        if "Zídka" in (p.get("druh_bio_kod") or ""):
            for xy, z in clip(shapely.boundary(g), ground, 2.0):
                feats.append(feature(line3(xy, z), typ="zidka", vyska=0.6, material="beton"))

    # plot na okraji zahrady směrem do ulice – odhad z katastru, kde OSM plot nezná
    street = [g for g, _ in data["chodniky"].items(wide)]
    street += [g for g, t in data["osm_roads"].items(wide) if highway(t) in VOZOVKY and not underground(t)]
    yards = [g for g, _ in data["zahrady"].items(area)]
    if street and yards:
        near = shapely.union_all(shapely.buffer(np.array(street, dtype=object), 7, quad_segs=2))
        edge = shapely.union_all(np.array(yards, dtype=object), grid_size=0.05).intersection(near)
        for blockers, grow in ((buildings, 0.6), (barrier_lines, 2.5)):
            if blockers:
                edge = edge.difference(shapely.union_all(shapely.buffer(np.array(blockers, dtype=object), grow,
                                                                        quad_segs=1)))
        for part in lines_of(shapely.line_merge(edge) if edge.geom_type == "MultiLineString" else edge):
            if part.length >= 3:
                for xy, z in clip(part, ground):
                    feats.append(feature(line3(xy, z), typ="plot", vyska=1.4, odhad=True))

    wires = []        # body trolejí pro převěsy: (x, y, z)
    for g, t in data["osm_rails"].items(area):
        rail = t.get("railway")
        if rail not in ("tram", "rail", "light_rail") or g.geom_type != "LineString":
            continue
        typ = "kolej_tram" if rail == "tram" else "kolej_zeleznice"
        if underground(t):
            for xy, z in clip(g, ground):
                feats.append(feature(line3(xy, z), typ=typ, tunel=True))
            continue
        if on_bridge(t):
            full = densify(g.coords, 4.0)
            deck = deck_profile(full, dmt, dmp)
            zfn = _interp_along(full, deck)
        else:
            zfn = lambda xy: smooth(ground(xy))  # noqa: E731
        for xy, z in clip(g, zfn, 3.0):
            feats.append(feature(line3(xy, z), typ=typ, most=True if on_bridge(t) else None,
                                 pouzivana=None if t.get("service") is None else "vlecka"))
            if typ == "kolej_tram":
                feats.append(feature(line3(xy, z + TRAM_WIRE), typ="trolej_tram"))
                wires += [(x, y, h + TRAM_WIRE) for (x, y), h in zip(xy, z)]
    for g, t in data["osm_roads"].items(area):
        if g.geom_type != "LineString" or underground(t):
            continue
        if t.get("trolley_wire") != "yes" and t.get("trolleywire") not in ("yes", "both", "forward", "backward"):
            continue
        for side in (-0.3, 0.3):
            shifted = shapely.offset_curve(g, side + (1.5 if t.get("oneway") != "yes" else 0))
            for part in lines_of(shifted):
                for xy, z in clip(part, lambda xy: smooth(ground(xy)) + BUS_WIRE):
                    feats.append(feature(line3(xy, z), typ="trolej_trolejbus"))
                    if side < 0:
                        wires += [(x, y, h) for (x, y), h in zip(xy, z)]
    if wires:
        pts = shapely.points(np.array([(x, y) for x, y, _ in wires]))
        tree = shapely.STRtree(pts)
        for px, py in poles:
            i = int(tree.nearest(Point(px, py)))
            x, y, z = wires[i]
            if 1.0 < np.hypot(x - px, y - py) < 18:
                base = float(dmt.at(px, py))
                feats.append(feature(line3([(px, py), (x, y)], [base + POLE_TOP, z + 0.2]), typ="prevesny_drat"))

    # mosty a tunely silnic, chodníků a kolejí
    for layer in ("osm_roads", "osm_rails"):
        for g, t in data[layer].items(area):
            if g.geom_type != "LineString":
                continue
            if layer == "osm_roads":
                width = road_width(t)
                druh = ("silnice" if highway(t) in VOZOVKY else "lavka")
            else:
                width, druh = 4.0, "tram" if t.get("railway") == "tram" else "zeleznice"
            if width is None:
                continue
            if on_bridge(t):
                full = densify(g.coords, 3.0)
                if len(full) < 2:
                    continue
                zfn = _interp_along(full, deck_profile(full, dmt, dmp))
                for xy, z in clip(g, zfn, 3.0):
                    feats.append(feature(line3(xy, z), typ="most", druh=druh, sirka=round(width + 1.0, 1),
                                         uroven=t.get("layer")))
            elif t.get("tunnel") in ("yes", "building_passage") and layer == "osm_roads":
                for xy, z in clip(g, ground):
                    feats.append(feature(line3(xy, z), typ="tunel", druh=druh, sirka=round(width + 1.0, 1),
                                         prujezd=True if t.get("tunnel") == "building_passage" else None))
    for g, t in data["osm_water"].items(area):
        width = {"river": 16, "canal": 8, "stream": 2.5, "ditch": 1.0}.get(t.get("waterway"))
        if width and g.geom_type == "LineString":
            for xy, z in clip(g, ground, 6.0):
                feats.append(feature(line3(xy, z), typ="vodni_tok", sirka=width, nazev=t.get("name"),
                                     tunel=True if underground(t) else None))
    feats = [f for f in feats if all(c == c for p in f["geometry"]["coordinates"] for c in p)]
    write_geojson(outdir / f"{block_name(block)}.geojson", feats)
    return len(feats)


def _interp_along(full, z):
    """Funkce výšky podle polohy promítnuté na původní linii (pro ořezané kusy mostu)."""
    line = LineString(full)
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(full, axis=0).T))])

    def fn(xy):
        return np.interp(shapely.line_locate_point(line, shapely.points(xy)), s, z)

    return fn
