"""Stáhne podklady pro vrstvy mapy do ue/_raw/mapa_zdroje (jen co chybí).

Spouštět z adresáře ue:
  .venv/Scripts/python.exe -I mapa/stahnout.py                       # celé Brno i okolí
  .venv/Scripts/python.exe -I mapa/stahnout.py --casti Brno-Slatina  # jen ukázka
"""
import argparse
import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from spolecne import (SRC, block_bounds, block_name, get, log, save_bytes,  # noqa: E402
                      selected_blocks, HMARGIN, HRES, RAW, BLOCK)
import zdroje  # noqa: E402


def vectors():
    for name, (url, fields, _lic, _page) in zdroje.VEKTORY.items():
        out = SRC / f"{name}.geojson"
        if out.exists():
            continue
        info = get(url, params={"f": "json"}).json()
        oid = info.get("objectIdField") or next(
            f["name"] for f in info["fields"] if f["type"] == "esriFieldTypeOID")
        page = min(int(info.get("maxRecordCount") or 1000), 2000)
        total = get(url + "/query", params={"where": "1=1", "returnCountOnly": "true", "f": "json"}).json()["count"]
        features, offset = [], 0
        while offset < total:
            r = get(url + "/query", method="post", data={
                "where": "1=1", "outFields": fields or oid, "orderByFields": oid, "outSR": 5514,
                "resultOffset": offset, "resultRecordCount": page, "geometryPrecision": 2, "f": "geojson"}).json()
            part = r.get("features")
            if not part:
                raise RuntimeError(f"{name}: prázdná stránka na {offset}/{total}: {str(r)[:200]}")
            features += part
            offset += len(part)
            if offset // page % 10 == 0:
                log(f"  {name} {offset}/{total}")
        save_bytes(out, json.dumps({"type": "FeatureCollection", "features": features},
                                   ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        log(f"{name}: {len(features)} prvků")


def rasters(blocks):
    """DMT (terén) a DMP (povrch se stromy, domy a mosty) po blocích v 1 m."""
    for i, b in enumerate(blocks):
        x0, y0, x1, y1 = block_bounds(b, HMARGIN)
        n = int((x1 - x0) / HRES)
        for kind, url in (("dmt1m", zdroje.DMT), ("dmp1m", zdroje.DMP)):
            out = SRC / kind / f"{block_name(b)}.tif"
            if out.exists():
                continue
            r = get(url, params={"bbox": f"{x0},{y0},{x1},{y1}", "bboxSR": 5514, "imageSR": 5514,
                                 "size": f"{n},{n}", "format": "tiff", "pixelType": "F32",
                                 "interpolation": "RSP_BilinearInterpolation", "f": "image"})
            if r.content[:2] not in (b"II", b"MM"):
                raise RuntimeError(f"{kind} {b}: odpověď není TIFF: {r.content[:200]!r}")
            save_bytes(out, r.content)
            log(f"{kind} {i + 1}/{len(blocks)} {block_name(b)}")


def ortho(blocks):
    """Ortofoto pro barvy střech. Použije to, co už stáhl Tools/download_data.py."""
    for i, b in enumerate(blocks):
        name = block_name(b)
        if (RAW / "ortho" / f"{name}.jpg").exists():
            continue
        out = SRC / "ortho" / f"{name}.jpg"
        if out.exists():
            continue
        x0, y0, x1, y1 = block_bounds(b)
        r = get(zdroje.ORTHO, params={"bbox": f"{x0},{y0},{x1},{y1}", "bboxSR": 5514, "imageSR": 5514,
                                      "size": "4096,4096", "format": "jpg", "f": "image"})
        if r.content[:2] != b"\xff\xd8":
            raise RuntimeError(f"ortofoto {b}: odpověď není JPEG")
        save_bytes(out, r.content)
        log(f"ortofoto {i + 1}/{len(blocks)} {name}")


def osm():
    for name, url in (("brno.osm.pbf", zdroje.OSM_BRNO), ("jmk.osm.pbf", zdroje.OSM_JMK)):
        out = SRC / "osm" / name
        if not out.exists():
            r = get(url)
            if len(r.content) < 1_000_000:
                raise RuntimeError(f"{name}: podezřele malý soubor")
            save_bytes(out, r.content)
            log(f"OSM {name}: {len(r.content) // 2**20} MB")


def ruian():
    """Registr budov (počet podlaží, rok, konstrukce). ČÚZK vydává soubor ke konci měsíce."""
    out = SRC / "ruian_brno.xml.zip"
    if out.exists():
        return
    day = datetime.date.today().replace(day=1)
    for _ in range(4):
        day = day - datetime.timedelta(days=1)          # poslední den předchozího měsíce
        url = zdroje.RUIAN.format(datum=day.strftime("%Y%m%d"))
        try:
            r = get(url, tries=2)
        except RuntimeError:
            day = day.replace(day=1)
            continue
        save_bytes(out, r.content)
        log(f"RÚIAN k {day}: {len(r.content) // 2**20} MB")
        return
    raise RuntimeError("RÚIAN se nepodařilo stáhnout")


def bridges3d():
    """Uzly a geometrie 3D modelu mostů (formát I3S)."""
    d = SRC / "mosty3d"
    if (d / "hotovo").exists():
        return
    queue, count = ["root"], 0
    while queue:
        node = queue.pop()
        meta = get(f"{zdroje.MOSTY3D}/nodes/{node}").json()
        queue += [c["id"] for c in meta.get("children") or []]
        if meta.get("geometryData") and not meta.get("children"):    # jen nejpodrobnější úroveň
            r = get(f"{zdroje.MOSTY3D}/nodes/{node}/geometries/0")
            save_bytes(d / f"{node}.bin", r.content)
            save_bytes(d / f"{node}.json", json.dumps({"mbs": meta["mbs"]}).encode())
            count += 1
    save_bytes(d / "hotovo", str(count).encode())
    log(f"3D mosty: {count} uzlů")


def surroundings(blocks_all):
    """Krajina za hranicí města: terén 20 m (DMR 5G) a ortofoto 4 m, ať mapa nekončí do prázdna."""
    d = SRC / "okoli"
    meta = d / "rozsah.json"
    ring, size = 6000, 8192
    x0 = min(b[0] for b in blocks_all) * BLOCK - ring
    y0 = min(b[1] for b in blocks_all) * BLOCK - ring
    x1 = (max(b[0] for b in blocks_all) + 1) * BLOCK + ring
    y1 = (max(b[1] for b in blocks_all) + 1) * BLOCK + ring
    nx, ny = -(-(x1 - x0) // size), -(-(y1 - y0) // size)
    tiles = []
    for ix in range(nx):
        for iy in range(ny):
            e, n = x0 + ix * size, y0 + iy * size
            name = f"{ix}_{iy}"
            tiles.append({"nazev": name, "x0": e, "y0": n, "velikost": size})
            bbox = f"{e},{n},{e + size},{n + size}"
            out = d / f"orto_{name}.jpg"
            if not out.exists():
                r = get(zdroje.ORTHO, params={"bbox": bbox, "bboxSR": 5514, "imageSR": 5514,
                                              "size": "2048,2048", "format": "jpg", "f": "image"})
                if r.content[:2] != b"\xff\xd8":
                    raise RuntimeError(f"ortofoto okolí {name}: odpověď není JPEG")
                save_bytes(out, r.content)
            out = d / f"teren_{name}.tif"
            if not out.exists():
                step = 16                                        # 512 buněk, 513 uzlů
                n_px = size // step + 1
                h = step / 2
                r = get(zdroje.DMR5G, params={"bbox": f"{e - h},{n - h},{e + size + h},{n + size + h}",
                                              "bboxSR": 5514, "imageSR": 5514, "size": f"{n_px},{n_px}",
                                              "format": "tiff", "pixelType": "F32",
                                              "interpolation": "RSP_BilinearInterpolation", "f": "image"})
                if r.content[:2] not in (b"II", b"MM"):
                    raise RuntimeError(f"terén okolí {name}: odpověď není TIFF")
                save_bytes(out, r.content)
            log(f"okolí {name}")
    save_bytes(meta, json.dumps(tiles).encode())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--casti", nargs="*", help="jen tyto městské části")
    ap.add_argument("--kroky", nargs="*",
                    default=["vektory", "osm", "ruian", "rastry", "ortofoto", "mosty", "okoli"])
    args = ap.parse_args()
    SRC.mkdir(parents=True, exist_ok=True)
    blocks = selected_blocks(args.casti)
    log(f"{len(blocks)} bloků {BLOCK} m")
    steps = {"vektory": vectors, "osm": osm, "ruian": ruian, "rastry": lambda: rasters(blocks),
             "ortofoto": lambda: ortho(blocks), "mosty": bridges3d,
             "okoli": lambda: surroundings(selected_blocks())}
    for s in args.kroky:
        steps[s]()
    log("hotovo")


if __name__ == "__main__":
    main()
