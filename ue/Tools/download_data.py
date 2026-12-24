"""Stáhne otevřená data pro mapu Brna do ue/_raw (jen co chybí).

Zdroje a licence viz ue/ZDROJE.md. Spouštět: .venv/Scripts/python.exe -I Tools/download_data.py
"""
import io
import json
import math
import sys
import time
import zipfile
from pathlib import Path

import requests

RAW = Path(__file__).resolve().parents[1] / "_raw"
S = requests.Session()
S.headers["User-Agent"] = "technik-v-akci-mapbuilder/1.0 (skolni hra)"

BRNO_MC = "https://gis.brno.cz/ags1/rest/services/OMI/OMI_mc_web_brno/FeatureServer/0/query"
DMT = "https://gis.brno.cz/ags1/rest/services/OMI/OMI_DMT_2019_elevation/ImageServer/exportImage"
ORTHO = "https://ags.cuzk.gov.cz/arcgis1/rest/services/ORTOFOTO/MapServer/export"
BUILDINGS = ("https://mmbonline.sharepoint.com/:u:/s/public/OMI/gis/"
             "EeBFnltlgA9Khp-XR-hgeJUBXTocdgp-IplkZFSqELwTww?e=YjUW2K&download=1")
OVERPASS = ["https://overpass-api.de/api/interpreter",
            "https://overpass.kumi.systems/api/interpreter"]

BLOCK = 2000          # blok stahování v metrech
ORTHO_PX = 4096       # ~0,49 m/px
DMT_STEP = 4          # m


def get(url, tries=5, **kw):
    for i in range(tries):
        try:
            r = S.get(url, timeout=180, **kw)
            r.raise_for_status()
            return r
        except Exception as e:
            print(f"  chyba ({e}), pokus {i + 1}/{tries}", flush=True)
            time.sleep(5 * (i + 1))
    raise RuntimeError(f"nepodařilo se stáhnout {url}")


def districts():
    out = RAW / "districts.geojson"
    if not out.exists():
        r = get(BRNO_MC, params={"where": "1=1", "outFields": "kod,nazev,nazev_kratky",
                                 "outSR": 5514, "f": "geojson"})
        out.write_bytes(r.content)
    return json.loads(out.read_text(encoding="utf-8"))


def rings(geom):
    if geom["type"] == "Polygon":
        return [geom["coordinates"]]
    return geom["coordinates"]


def city_blocks(gj, margin=300):
    """Bloky BLOCK×BLOCK m, které se dotýkají území Brna."""
    from shapely.geometry import box, shape
    from shapely.ops import unary_union
    city = unary_union([shape(f["geometry"]) for f in gj["features"]]).buffer(margin)
    x0, y0, x1, y1 = city.bounds
    blocks = []
    for bx in range(math.floor(x0 / BLOCK), math.ceil(x1 / BLOCK)):
        for by in range(math.floor(y0 / BLOCK), math.ceil(y1 / BLOCK)):
            if city.intersects(box(bx * BLOCK, by * BLOCK, (bx + 1) * BLOCK, (by + 1) * BLOCK)):
                blocks.append((bx, by))
    return blocks


def buildings():
    out = RAW / "brno3d" / "Multipatch_S_JTSK.zip"
    gdb = RAW / "brno3d" / "x" / "Multipatch_S_JTSK" / "Multipatch_S_JTSK.gdb"
    if not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(get(BUILDINGS).content)
    if not gdb.exists():
        zipfile.ZipFile(out).extractall(RAW / "brno3d" / "x")


def terrain(blocks):
    d = RAW / "dmt"
    d.mkdir(parents=True, exist_ok=True)
    n = BLOCK // DMT_STEP
    for i, (bx, by) in enumerate(blocks):
        out = d / f"{bx}_{by}.tif"
        if out.exists():
            continue
        # o půl buňky širší výřez, aby středy pixelů padly přesně na uzly mřížky
        h = DMT_STEP / 2
        bbox = f"{bx * BLOCK - h},{by * BLOCK - h},{(bx + 1) * BLOCK + h},{(by + 1) * BLOCK + h}"
        r = get(DMT, params={"bbox": bbox, "bboxSR": 5514, "imageSR": 5514,
                             "size": f"{n + 1},{n + 1}", "format": "tiff", "pixelType": "F32",
                             "interpolation": "RSP_BilinearInterpolation", "f": "image"})
        if r.content[:2] not in (b"II", b"MM"):
            raise RuntimeError(f"DMT {bx},{by}: odpověď není TIFF: {r.content[:200]!r}")
        out.write_bytes(r.content)
        print(f"DMT {i + 1}/{len(blocks)}", flush=True)


def ortho(blocks):
    d = RAW / "ortho"
    d.mkdir(parents=True, exist_ok=True)
    for i, (bx, by) in enumerate(blocks):
        out = d / f"{bx}_{by}.jpg"
        if out.exists():
            continue
        bbox = f"{bx * BLOCK},{by * BLOCK},{(bx + 1) * BLOCK},{(by + 1) * BLOCK}"
        r = get(ORTHO, params={"bbox": bbox, "bboxSR": 5514, "imageSR": 5514,
                               "size": f"{ORTHO_PX},{ORTHO_PX}", "format": "jpg", "f": "image"})
        if r.content[:2] != b"\xff\xd8":
            raise RuntimeError(f"ortofoto {bx},{by}: odpověď není JPEG: {r.content[:200]!r}")
        out.write_bytes(r.content)
        print(f"ortofoto {i + 1}/{len(blocks)} ({len(r.content) // 1024} kB)", flush=True)
        time.sleep(0.5)


def osm(gj):
    from pyproj import Transformer
    from shapely.geometry import shape
    from shapely.ops import unary_union
    d = RAW / "osm"
    d.mkdir(parents=True, exist_ok=True)
    city = unary_union([shape(f["geometry"]) for f in gj["features"]]).buffer(300)
    x0, y0, x1, y1 = city.bounds
    t = Transformer.from_crs("EPSG:5514", "EPSG:4326", always_xy=True)
    lons, lats = t.transform([x0, x1, x0, x1], [y0, y0, y1, y1])
    bbox = f"{min(lats)},{min(lons)},{max(lats)},{max(lons)}"
    queries = {
        "roads": f'way["highway"]({bbox});',
        "rails": f'way["railway"~"^(tram|rail|light_rail)$"]({bbox});',
        "areas": f'way["natural"~"^(water|wood)$"]({bbox});way["landuse"~"^(forest|reservoir|basin)$"]({bbox});'
                 f'way["leisure"="park"]({bbox});way["waterway"~"^(river|stream)$"]({bbox});'
                 f'relation["natural"~"^(water|wood)$"]({bbox});relation["landuse"="forest"]({bbox});',
        "trees": f'node["natural"="tree"]({bbox});way["natural"="tree_row"]({bbox});',
    }
    for name, body in queries.items():
        out = d / f"{name}.json"
        if out.exists():
            continue
        q = f"[out:json][timeout:300];({body});out geom;"
        for url in OVERPASS * 3:
            try:
                r = S.post(url, data={"data": q}, timeout=360)
                r.raise_for_status()
                r.json()
                out.write_bytes(r.content)
                print(f"OSM {name}: {len(r.content) // 1024} kB", flush=True)
                break
            except Exception as e:
                print(f"OSM {name}: {e}", flush=True)
                time.sleep(20)
        else:
            raise RuntimeError(f"OSM {name} se nepodařilo stáhnout")


def main():
    RAW.mkdir(exist_ok=True)
    gj = districts()
    blocks = city_blocks(gj)
    print(f"{len(gj['features'])} městských částí, {len(blocks)} bloků {BLOCK} m", flush=True)
    steps = sys.argv[1:] or ["buildings", "osm", "terrain", "ortho"]
    if "buildings" in steps:
        buildings()
    if "osm" in steps:
        osm(gj)
    if "terrain" in steps:
        terrain(blocks)
    if "ortho" in steps:
        ortho(blocks)
    print("hotovo")


if __name__ == "__main__":
    main()
