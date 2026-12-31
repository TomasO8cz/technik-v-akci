#!/usr/bin/env python3
"""Stáhne otevřená data Brna pro webovou 3D hru do web3d/_raw (jen co chybí).

    python3 web3d/tools/fetch_data.py [domy teren stromy vrstvy orto osm]

Zdroje a licence jsou ve web3d/ZDROJE.md. Data Googlu se nepoužívají.
"""
import gzip, json, math, os, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

KOREN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(KOREN, "_raw")
UA = "technik-v-akci-web3d/1.0 (vzdelavaci hra)"

GIS = "https://gis.brno.cz/ags1/rest/services/OMI"
MC = GIS + "/OMI_mc_web_brno/FeatureServer/0/query"
DMT = GIS + "/OMI_DMT_2019_elevation/ImageServer/exportImage"
STROMY = GIS + "/OMI_3D_vyska_stromu/FeatureServer/0/query"
DOMY = GIS + "/OMI_3D_budovy_lod2_obarveny_sjtsk/SceneServer/layers/0"
E0, N0 = -598000.0, -1160000.0          # počátek herního světa (S-JTSK)
BLOK = 2000.0


def get(url, params=None, data=None, tries=6, timeout=240):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                b = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    b = gzip.decompress(b)
                return b
        except Exception as e:
            print(f"  chyba {e} (pokus {i + 1}/{tries}) {url[:120]}", flush=True)
            time.sleep(4 * (i + 1))
    raise RuntimeError("nepodařilo se stáhnout " + url[:200])


def uloz(cesta, b):
    os.makedirs(os.path.dirname(cesta), exist_ok=True)
    with open(cesta + ".tmp", "wb") as f:
        f.write(b)
    os.replace(cesta + ".tmp", cesta)


def mc():
    p = os.path.join(RAW, "mc.geojson")
    if not os.path.exists(p):
        uloz(p, get(MC, {"where": "1=1", "outFields": "kod,nazev,nazev_kratky", "outSR": 5514, "f": "geojson"}))
    return json.load(open(p, encoding="utf-8"))


def prstence(geom):
    polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    return [r for poly in polys for r in poly]


def bod_v_prstencich(x, y, rings):
    uvnitr = False
    for r in rings:
        j = len(r) - 1
        for i in range(len(r)):
            xi, yi, xj, yj = r[i][0], r[i][1], r[j][0], r[j][1]
            if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
                uvnitr = not uvnitr
            j = i
    return uvnitr


def bloky_mesta(gj, okraj=300.0):
    """Bloky BLOK×BLOK m, které leží (i s okrajem) v Brně."""
    rings = [r for f in gj["features"] for r in prstence(f["geometry"])]
    xs = [p[0] for r in rings for p in r]
    ys = [p[1] for r in rings for p in r]
    out = []
    for bx in range(math.floor(min(xs) / BLOK), math.ceil(max(xs) / BLOK)):
        for by in range(math.floor(min(ys) / BLOK), math.ceil(max(ys) / BLOK)):
            x0, y0 = bx * BLOK - okraj, by * BLOK - okraj
            s = BLOK + 2 * okraj
            zkus = [(x0 + s * i / 6, y0 + s * j / 6) for i in range(7) for j in range(7)]
            if any(bod_v_prstencich(x, y, rings) for x, y in zkus) or any(
                    x0 <= p[0] <= x0 + s and y0 <= p[1] <= y0 + s for r in rings for p in r):
                out.append((bx, by))
    return out


def domy():
    d = os.path.join(RAW, "domy")
    uzly_p = os.path.join(d, "uzly.json")
    if not os.path.exists(uzly_p):
        uzly, i = [], 0
        while True:
            try:
                b = get(f"{DOMY}/nodepages/{i}", tries=2)
                nodes = json.loads(b)["nodes"]
            except Exception:
                break
            uzly += nodes
            i += 1
        listy = [n for n in uzly if not n.get("children") and "mesh" in n]
        if len(listy) < 500:
            raise RuntimeError(f"3D model budov: jen {len(listy)} listových uzlů")
        uloz(uzly_p, json.dumps(listy).encode())
    listy = json.load(open(uzly_p))

    def jeden(n):
        r = n["mesh"]["geometry"]["resource"]
        p = os.path.join(d, f"{r}.drc")
        if not os.path.exists(p):
            b = get(f"{DOMY}/nodes/{r}/geometries/1")
            if len(b) < 100:
                raise RuntimeError(f"prázdná geometrie uzlu {r}")
            uloz(p, b)

    with ThreadPoolExecutor(6) as ex:
        for k, _ in enumerate(ex.map(jeden, listy)):
            if k % 100 == 0:
                print(f"domy {k}/{len(listy)}", flush=True)
    print(f"domy hotovo: {len(listy)} uzlů", flush=True)


def teren(bloky):
    """DMT 2019 po blocích, mřížka 10 m (201×201 uzlů na blok 2 km)."""
    krok = 10.0
    n = int(BLOK / krok)

    def jeden(b):
        bx, by = b
        p = os.path.join(RAW, "dmt", f"{bx}_{by}.tif")
        if os.path.exists(p):
            return
        h = krok / 2
        bbox = f"{bx * BLOK - h},{by * BLOK - h},{(bx + 1) * BLOK + h},{(by + 1) * BLOK + h}"
        r = get(DMT, {"bbox": bbox, "bboxSR": 5514, "imageSR": 5514, "size": f"{n + 1},{n + 1}",
                      "format": "tiff", "pixelType": "F32",
                      "interpolation": "RSP_BilinearInterpolation", "f": "image"})
        if r[:2] not in (b"II", b"MM"):
            raise RuntimeError(f"DMT {b}: odpověď není TIFF: {r[:200]!r}")
        uloz(p, r)

    with ThreadPoolExecutor(4) as ex:
        list(ex.map(jeden, bloky))
    print(f"terén hotovo: {len(bloky)} bloků", flush=True)


def stromy():
    p = os.path.join(RAW, "stromy.json")
    if os.path.exists(p):
        return
    pocet = json.loads(get(STROMY, {"where": "1=1", "returnCountOnly": "true", "f": "json"}))["count"]

    def strana(off):
        d = json.loads(get(STROMY, {"where": "1=1", "outFields": "*", "outSR": 5514, "f": "json",
                                    "resultOffset": off, "resultRecordCount": 2000,
                                    "orderByFields": "objectid"}))
        return d["features"]

    vse = []
    with ThreadPoolExecutor(4) as ex:
        for f in ex.map(strana, range(0, pocet, 2000)):
            vse += f
    uloz(p, json.dumps(vse).encode())
    print(f"stromy hotovo: {len(vse)}", flush=True)


AGOL = "https://services6.arcgis.com/fUWVlHWZNxUvTUh8/arcgis/rest/services/"
ORTHO = "https://ags.cuzk.gov.cz/arcgis1/rest/services/ORTOFOTO/MapServer/export"
# Overpass i Geofabrik bývají z cloudu nedostupné, hotový výřez BBBike funguje.
OSM_PBF = "https://download.bbbike.org/osm/bbbike/Brno/Brno.osm.pbf"
VRSTVY = {
    "chodniky": (AGOL + "chodniky/FeatureServer/0/query", ""),
    "prechody": (AGOL + "prechody_pro_chodce/FeatureServer/0/query", ""),
    "zelen": (AGOL + "plochy_zelene/FeatureServer/0/query", "druh_bio_kod"),
    "lampy": (GIS.replace("/OMI", "/ODAE") + "/ODAE_street_lights/FeatureServer/0/query", "typ_stožáru"),
}


def vrstvy():
    for jm, (url, pole) in VRSTVY.items():
        p = os.path.join(RAW, "vrstvy", jm + ".json")
        if os.path.exists(p):
            continue
        pocet = json.loads(get(url, {"where": "1=1", "returnCountOnly": "true", "f": "json"}))["count"]
        meta = json.loads(get(url.replace("/query", ""), {"f": "json"}))
        krok = min(2000, meta.get("maxRecordCount", 1000))
        oid = meta.get("objectIdField") or next(f["name"] for f in meta["fields"] if f["type"] == "esriFieldTypeOID")

        def strana(off):
            d = json.loads(get(url, {"where": "1=1", "outFields": pole or oid, "outSR": 5514, "f": "json",
                                     "resultOffset": off, "resultRecordCount": krok, "orderByFields": oid,
                                     "geometryPrecision": 1}))
            return d["features"]

        vse = []
        with ThreadPoolExecutor(4) as ex:
            for f in ex.map(strana, range(0, pocet, krok)):
                vse += f
        uloz(p, json.dumps(vse, separators=(",", ":")).encode())
        print(f"{jm} hotovo: {len(vse)} z {pocet}", flush=True)


def orto(bloky):
    """Ortofoto ČÚZK ~1 m/px po blocích 2 km (jen pro barvy střech)."""
    def jeden(b):
        bx, by = b
        p = os.path.join(RAW, "orto", f"{bx}_{by}.jpg")
        if os.path.exists(p):
            return
        bbox = f"{bx * BLOK},{by * BLOK},{(bx + 1) * BLOK},{(by + 1) * BLOK}"
        r = get(ORTHO, {"bbox": bbox, "bboxSR": 5514, "imageSR": 5514, "size": "2048,2048",
                        "format": "jpg", "f": "image"})
        if r[:2] != b"\xff\xd8":
            raise RuntimeError(f"ortofoto {b}: odpověď není JPEG: {r[:200]!r}")
        uloz(p, r)

    with ThreadPoolExecutor(4) as ex:
        list(ex.map(jeden, bloky))
    print(f"ortofoto hotovo: {len(bloky)} bloků", flush=True)


def osm():
    p = os.path.join(RAW, "brno.osm.pbf")
    if not os.path.exists(p):
        uloz(p, get(OSM_PBF, timeout=600))
    print("OSM hotovo", flush=True)


def main():
    kroky = sys.argv[1:] or ["domy", "teren", "stromy", "vrstvy", "orto", "osm"]
    gj = mc()
    bloky = bloky_mesta(gj)
    print(f"{len(gj['features'])} městských částí, {len(bloky)} bloků {int(BLOK)} m", flush=True)
    if "domy" in kroky:
        domy()
    if "teren" in kroky:
        teren(bloky)
    if "stromy" in kroky:
        stromy()
    if "vrstvy" in kroky:
        vrstvy()
    if "orto" in kroky:
        orto(bloky)
    if "osm" in kroky:
        osm()
    print("hotovo")


if __name__ == "__main__":
    main()
