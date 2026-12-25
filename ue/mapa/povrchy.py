"""Povrchy: z čeho je která plocha na zemi (tráva, keře, dlažba, vozovka, koleje, voda, ...).

Výstup po blocích: povrchy/{blok}.geojson (plochy se nepřekrývají) a povrchy/{blok}.png
(0,5 m na pixel, hodnota = číslo třídy z TRIDY, řádek 0 je sever).
"""
import numpy as np
import shapely
from PIL import Image, ImageDraw

from spolecne import BLOCK, block_bounds, block_box, feature, geo_polygon, polygons_of, write_geojson

# pořadí = priorita: pozdější třída překryje dřívější
TRIDY = ["nic", "pole", "louka", "les", "zahrada", "travnik", "kere", "zivy_plot", "zahon", "hlina",
         "sterk", "pisek", "mlat", "umely_povrch", "beton", "dlazba", "asfalt_plocha", "parkoviste",
         "chodnik", "vozovka", "koleje", "schody", "voda"]

SIRKY = {"motorway": 11, "trunk": 10, "primary": 9, "secondary": 8, "tertiary": 7, "unclassified": 6,
         "residential": 6, "living_street": 5.5, "service": 4, "pedestrian": 6, "footway": 2,
         "path": 1.4, "track": 2.8, "cycleway": 2.4, "steps": 2}
VOZOVKY = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential",
           "living_street", "service"}
KOLEJE = {"rail", "tram", "light_rail", "narrow_gauge", "disused", "funicular", "miniature"}
NEZPEVNENE = {"unpaved", "gravel", "ground", "dirt", "grass", "fine_gravel", "compacted", "earth", "mud", "sand"}


def highway(tags):
    return tags.get("highway", "").replace("_link", "")


def road_width(tags):
    kind = highway(tags)
    width = SIRKY.get(kind)
    if width is None:
        return None
    try:
        return min(max(float(tags["width"].split()[0].replace(",", ".")), 1.0), 30.0)
    except (KeyError, ValueError, IndexError):
        pass
    if kind in VOZOVKY and "lanes" in tags:
        try:
            width = max(width, min(int(tags["lanes"]), 6) * 3.0)
        except ValueError:
            pass
    return width


def underground(tags):
    """Pod zemí a neviditelné. Samotné layer=-1 bývá ulice v zářezu pod mostem, ta vidět je."""
    return tags.get("tunnel") in ("yes", "culvert", "building_passage") or (
        tags.get("layer", "0").startswith("-") and "yes" in (tags.get("covered"), tags.get("indoor")))


def on_bridge(tags):
    return tags.get("bridge") not in (None, "no")


def zelen_trida(kod):
    k = kod.lower()
    if "živé ploty" in k:
        return "zivy_plot"
    if "záhony štěrkové" in k:
        return "sterk"
    if "zeleninové" in k or "předzahrádky" in k:
        return "zahrada"
    if "záhony" in k:
        return "zahon"
    if "luční" in k or "ruderal" in k or "mokřad" in k:
        return "louka"
    if "bez vegetačního" in k:
        return "hlina"
    if "vinice" in k:
        return "zahrada"
    if "trávní" in k:
        return "travnik"
    if "keř" in k or "popínavé" in k:
        return "kere"
    return "travnik"


def prvek_trida(kod):
    k = (kod or "").lower()
    for slovo, trida in (("schodiště", "schody"), ("pískoviště", "pisek"), ("vodoteč", "voda"),
                         ("rybník", "voda"), ("vodní plochy", "voda"), ("bazény", "voda"),
                         ("dlážděný", "dlazba"), ("vegetační tvár", "dlazba"), ("nášlap", "dlazba"),
                         ("betonový", "beton"), ("živičný", "asfalt_plocha"), ("štěrkový", "sterk"),
                         ("škvár", "sterk"), ("mulčov", "hlina"), ("mlatový", "mlat"), ("antuk", "mlat"),
                         ("pískový", "pisek"), ("umělý", "umely_povrch"), ("pryskyřice", "umely_povrch"),
                         ("travnatý", "travnik"), ("povrch - jiný", "asfalt_plocha")):
        if slovo in k:
            return trida
    return None


def osm_area_class(tags):
    natural, landuse, leisure = tags.get("natural"), tags.get("landuse"), tags.get("leisure")
    if natural == "water" or landuse in ("reservoir", "basin"):
        return None if tags.get("intermittent") == "yes" else "voda"
    if natural == "wood" or landuse == "forest":
        return "les"
    if landuse in ("farmland", "farmyard"):
        return "pole"
    if landuse in ("meadow",) or natural in ("grassland", "heath", "wetland"):
        return "louka"
    if landuse in ("grass", "village_green", "recreation_ground", "cemetery") or leisure == "park":
        return "travnik"
    if natural == "scrub":
        return "kere"
    if landuse in ("allotments", "orchard", "vineyard") or leisure == "garden":
        return "zahrada"
    if landuse == "railway":
        return "sterk"
    if tags.get("amenity") == "parking" and tags.get("parking") not in ("underground", "multi-storey", "rooftop"):
        return "parkoviste"
    if leisure == "pitch":
        s = tags.get("surface", "")
        return {"grass": "travnik", "artificial_turf": "umely_povrch", "clay": "mlat",
                "sand": "pisek", "asphalt": "asfalt_plocha"}.get(s, "umely_povrch")
    if tags.get("highway") == "pedestrian" or tags.get("place") == "square":
        return "dlazba"
    return None


def collect(block, data, margin=0):
    """Plochy jednotlivých tříd v bloku (před vyříznutím překryvů)."""
    area = block_box(block, margin)
    out = {}

    def add(trida, geom):
        if trida and geom is not None and not geom.is_empty:
            # oprava neplatných ploch umí vrátit i čáry, s těmi by sjednocení spadlo
            out.setdefault(trida, []).extend(polygons_of(geom))

    for g, p in data["plochy_zelene"].items(area):
        add(zelen_trida(p.get("druh_bio_kod") or ""), g)
    for g, p in data["technicke_prvky"].items(area):
        add(prvek_trida(p.get("druh_bio_kod")), g)
    for g, _p in data["placene_stani"].items(area):
        add("parkoviste", g)
    for g, _p in data["chodniky"].items(area):
        add("chodnik", g.buffer(1.25, cap_style="flat", join_style="round"))
    for g, tags in data["osm_areas"].items(area):
        trida = osm_area_class(tags)
        if trida and tags.get("location") != "underground":
            add(trida, g)
    for g, tags in data["osm_roads"].items(area):
        if underground(tags) or on_bridge(tags) or g.geom_type != "LineString":
            continue                     # mosty mají vlastní vrstvu s výškou mostovky
        kind, width = highway(tags), road_width(tags)
        if width is None:
            continue
        if kind in VOZOVKY:
            trida = "sterk" if tags.get("surface") in NEZPEVNENE else "vozovka"
        elif kind == "pedestrian":
            trida = "dlazba"
        elif kind == "steps":
            trida = "schody"
        elif kind == "track" or tags.get("surface") in NEZPEVNENE or kind == "path":
            trida = "hlina"
        else:
            trida = "chodnik"
        add(trida, g.buffer(width / 2, quad_segs=3))
    for g, tags in data["osm_rails"].items(area):
        if underground(tags) or on_bridge(tags) or g.geom_type != "LineString" or tags.get("railway") not in KOLEJE:
            continue                     # zrušené tratě a nástupiště povrch kolejí netvoří
        add("koleje", g.buffer(1.5, quad_segs=2))
    for g, tags in data["osm_water"].items(area):
        if not underground(tags) and g.geom_type == "LineString":
            width = {"river": 16, "canal": 8, "stream": 2.5}.get(tags.get("waterway"))
            if width:
                add("voda", g.buffer(width / 2, quad_segs=2))
    return out


def only_polygons(g):
    """Zahodí čáry a body, které vzniknou na dotycích ploch (GEOS je neumí dál odečítat)."""
    return shapely.multipolygons(np.array(polygons_of(g), dtype=object))


def partition(classes, area):
    """Rozdělí blok tak, aby se třídy nepřekrývaly (vyhrává vyšší priorita)."""
    covered = None
    out = {}
    for trida in reversed(TRIDY[1:]):
        parts = classes.get(trida)
        if not parts:
            continue
        g = only_polygons(shapely.intersection(
            shapely.union_all(np.array(parts, dtype=object), grid_size=0.05), area, grid_size=0.05))
        if g.is_empty:
            continue
        rest = g if covered is None else shapely.difference(g, covered, grid_size=0.05)
        covered = g if covered is None else only_polygons(shapely.union(covered, g, grid_size=0.05))
        polys = [p for p in polygons_of(shapely.simplify(rest, 0.12)) if p.area > 0.6]
        if polys:
            out[trida] = polys
    return out


def raster_mask(block, parts, res=0.5):
    x0, _y0, _x1, y1 = block_bounds(block)
    size = int(BLOCK / res)
    img = Image.new("L", (size, size), 0)
    for trida in TRIDY[1:]:
        value = TRIDY.index(trida)
        for p in parts.get(trida, []):
            bx0, by0, bx1, by1 = p.bounds
            left, top = max(int((bx0 - x0) / res), 0), max(int((y1 - by1) / res), 0)
            right, bottom = min(int((bx1 - x0) / res) + 2, size), min(int((y1 - by0) / res) + 2, size)
            if right <= left or bottom <= top:
                continue
            m = Image.new("1", (right - left, bottom - top), 0)
            d = ImageDraw.Draw(m)

            def px(ring):
                c = np.asarray(ring.coords)
                return list(zip((c[:, 0] - x0) / res - left, (y1 - c[:, 1]) / res - top))

            d.polygon(px(p.exterior), fill=1)
            for hole in p.interiors:
                d.polygon(px(hole), fill=0)
            img.paste(value, (left, top, right, bottom), m)
    return img


def build(block, data, outdir):
    parts = partition(collect(block, data), block_box(block))
    feats = [feature(geo_polygon(p), typ=trida) for trida in TRIDY[1:] for p in parts.get(trida, [])]
    from spolecne import block_name
    write_geojson(outdir / f"{block_name(block)}.geojson", feats)
    raster_mask(block, parts).save(outdir / f"{block_name(block)}.png", optimize=True)
    return parts
