"""Silniční síť z OSM pro navigaci a kreslení cest na mapě: Content/Data/map/roads.bin.

Formát (little endian): "TVAR", int32 verze=1,
  int32 počet uzlů, pro každý float32 x, y (m, místní souřadnice mapy),
  int32 počet cest, pro každou uint8 třída, uint8 příznaky, int32 n, n × int32 index uzlu.
Třída: 3 hlavní tahy, 2 městské ulice, 1 obslužné a pěší zóny, 0 chodníky a pěšiny.
Příznaky: 1 = smí auto, 2 = smí chodec, 4 = koleje (jen aby na nich nestál zákazník).
Nakonec int32 počet parkovišť a pro každé float32 x, y (střed shluku parkovacích uliček).
"""
import json
import struct
from pathlib import Path

import numpy as np
from pyproj import Transformer

UE = Path(__file__).resolve().parent.parent
RAW = UE / "_raw"
OUT = UE / "Content" / "Data" / "map" / "roads.bin"
E0, N0 = -598000.0, -1160000.0

KINDS = {  # typ: (třída, příznaky)
    "motorway": (3, 1), "trunk": (3, 1), "primary": (3, 3), "secondary": (3, 3), "tertiary": (2, 3),
    "unclassified": (2, 3), "residential": (2, 3), "living_street": (1, 3), "service": (1, 3),
    "pedestrian": (1, 2), "footway": (0, 2), "path": (0, 2), "track": (0, 2), "cycleway": (0, 2), "steps": (0, 2),
}


def main():
    t = Transformer.from_crs("EPSG:4326", "EPSG:5514", always_xy=True)
    ids, coords, ways, aisles = {}, [], [], []
    roads = json.loads((RAW / "osm" / "roads.json").read_text(encoding="utf-8"))["elements"]
    rails = json.loads((RAW / "osm" / "rails.json").read_text(encoding="utf-8"))["elements"]
    for w in roads + rails:
        tags = w.get("tags", {})
        if w.get("type") != "way" or "geometry" not in w or tags.get("area") == "yes":
            continue
        if "railway" in tags:
            kind = (0, 12 if tags["railway"] == "tram" else 4) if tags["railway"] in ("tram", "rail", "light_rail") and tags.get("tunnel") != "yes" else None
        else:
            kind = KINDS.get(tags.get("highway", "").replace("_link", ""))
        if not kind:
            continue
        cls, flags = kind
        if tags.get("access") in ("private", "no"):
            if cls < 2:
                flags &= ~1
        path = []
        for p in w["geometry"]:
            key = (round(p["lon"], 7), round(p["lat"], 7))  # společné body cest = křižovatky
            i = ids.get(key)
            if i is None:
                i = ids[key] = len(coords)
                coords.append(key)
            if not path or path[-1] != i:
                path.append(i)
        if len(path) > 1 and flags:
            ways.append((cls, flags, path))
            if tags.get("service") == "parking_aisle":
                aisles.append(path)
    lon, lat = np.array(coords).T
    e, n = t.transform(lon, lat)
    xy = np.column_stack([np.asarray(e) - E0, N0 - np.asarray(n)]).astype("<f4")
    lots = parking(xy, aisles)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("wb") as f:
        f.write(b"TVAR" + struct.pack("<ii", 1, len(xy)))
        f.write(xy.tobytes())
        f.write(struct.pack("<i", len(ways)))
        for cls, flags, path in ways:
            f.write(struct.pack("<BBi", cls, flags, len(path)))
            f.write(np.array(path, dtype="<i4").tobytes())
        f.write(struct.pack("<i", len(lots)))
        f.write(np.array(lots, dtype="<f4").tobytes())
    print(f"uzlů {len(xy)}, cest {len(ways)}, parkovišť {len(lots)}, {OUT.stat().st_size / 1e6:.1f} MB")


def parking(xy, aisles):
    """Uličky do 30 m od sebe tvoří jedno parkoviště; krátké kousky vynechá."""
    group = list(range(len(aisles)))

    def root(i):
        while group[i] != i:
            group[i] = group[group[i]]
            i = group[i]
        return i

    cells = {}
    for i, path in enumerate(aisles):
        for x, y in xy[path]:
            cx, cy = int(x // 30), int(y // 30)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for j in cells.get((cx + dx, cy + dy), ()):
                        group[root(i)] = root(j)
            cells.setdefault((cx, cy), set()).add(i)
    lots = {}
    for i, path in enumerate(aisles):
        lots.setdefault(root(i), []).append(xy[path])
    out = []
    for parts in lots.values():
        length = sum(float(np.hypot(*np.diff(p, axis=0).T).sum()) for p in parts)
        if length >= 40:
            out.append(np.concatenate(parts).mean(axis=0))
    return out


if __name__ == "__main__":
    main()
