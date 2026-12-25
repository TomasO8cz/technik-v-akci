"""Načtení stažených zdrojů do paměti (shapely geometrie v S-JTSK + prostorový index)."""
import json
import re

import numpy as np
import shapely
from shapely.geometry import shape

from spolecne import SRC, log

TAG = re.compile(r'"((?:[^"\\]|\\.)*)"=>"((?:[^"\\]|\\.)*)"')


class Layer:
    def __init__(self, geoms, props):
        self.g = np.array(geoms, dtype=object)
        self.p = props
        self.tree = shapely.STRtree(self.g) if len(geoms) else None

    def __len__(self):
        return len(self.p)

    def query(self, area):
        """Indexy prvků, které zasahují do oblasti."""
        if self.tree is None:
            return []
        return np.sort(self.tree.query(area, predicate="intersects")).tolist()

    def items(self, area=None):
        for i in (self.query(area) if area is not None else range(len(self.p))):
            yield self.g[i], self.p[i]


def brno(name):
    """Sada z data.brno.cz uložená stahnout.py."""
    data = json.loads((SRC / f"{name}.geojson").read_text(encoding="utf-8"))
    geoms, props = [], []
    for f in data["features"]:
        if not f.get("geometry"):
            continue
        g = shape(f["geometry"])
        if g.geom_type in ("Polygon", "MultiPolygon") and not g.is_valid:
            g = shapely.make_valid(g)
        if not g.is_empty:
            geoms.append(g)
            props.append(f["properties"])
    log(f"  {name}: {len(props)}")
    return Layer(geoms, props)


def brno_points(name):
    """Sada bez geometrie, která má polohu jen v polích Latitude a Longitude."""
    data = json.loads((SRC / f"{name}.geojson").read_text(encoding="utf-8"))
    t = transformer()
    props = [f["properties"] for f in data["features"] if f["properties"].get("Latitude")]
    geoms = [shapely.Point(*t.transform(float(p["Longitude"]), float(p["Latitude"]))) for p in props]
    log(f"  {name}: {len(props)}")
    return Layer(geoms, props)


def transformer(src="EPSG:4326", dst="EPSG:5514"):
    from pyproj import Transformer
    return Transformer.from_crs(src, dst, always_xy=True)


def osm(name, layer, bounds=None, keep=None):
    """Vrstva z OSM PBF (points / lines / multipolygons). bounds je v S-JTSK,
    keep(tags) rozhodne, které prvky vůbec převádět."""
    import pyogrio
    t = transformer()
    bbox = None
    if bounds is not None:
        x0, y0, x1, y1 = bounds
        lon, lat = transformer("EPSG:5514", "EPSG:4326").transform([x0, x1, x0, x1], [y0, y0, y1, y1])
        bbox = (min(lon), min(lat), max(lon), max(lat))
    meta, _, wkb, data = pyogrio.raw.read(str(SRC / "osm" / name), layer=layer, bbox=bbox)
    fields = list(meta["fields"])
    cols = {f: data[i] for i, f in enumerate(fields)}
    geoms, props = [], []
    for i, g in enumerate(wkb):
        tags = {}
        for f in fields:
            v = cols[f][i]
            if f == "other_tags":
                if v:
                    tags.update((k, val.replace('\\"', '"')) for k, val in TAG.findall(v))
            elif v is not None and v == v and v != "":
                tags[f] = v
        if keep is not None and not keep(tags):
            continue
        geoms.append(g)
        props.append(tags)
    if not geoms:
        return Layer([], [])
    g = shapely.from_wkb(np.array(geoms, dtype=object))
    g = shapely.transform(g, lambda c: np.column_stack(t.transform(c[:, 0], c[:, 1])))
    bad = ~shapely.is_valid(g)
    if bad.any():
        g[bad] = shapely.make_valid(g[bad])
    log(f"  OSM {layer} ({name}): {len(props)}")
    return Layer(list(g), props)
