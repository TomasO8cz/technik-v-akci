"""Z dat v ue/_raw/mapa_zdroje vyrobí vrstvy mapy do ue/_raw/<vrstva>/.

Spouštět z adresáře ue (po mapa/stahnout.py):
  .venv/Scripts/python.exe -I mapa/zpracovat.py                       # celé Brno
  .venv/Scripts/python.exe -I mapa/zpracovat.py --casti Brno-Slatina  # jen ukázka
"""
import argparse
import json
import multiprocessing
import os
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import budovy  # noqa: E402
import chodci  # noqa: E402
import linie  # noqa: E402
import mobiliar  # noqa: E402
import mosty  # noqa: E402
import nacteni  # noqa: E402
import obchody  # noqa: E402
import okoli  # noqa: E402
import parkoviste  # noqa: E402
import povrchy  # noqa: E402
import stromy  # noqa: E402
import teren  # noqa: E402
import tunely  # noqa: E402
import vozovka  # noqa: E402
import znaceni  # noqa: E402
from spolecne import RAW, SRC, Raster, all_blocks, block_box, block_name, districts, log, selected_blocks  # noqa: E402

VEKTORY = ["plochy_zelene", "technicke_prvky", "stromy_kere", "lampy", "mobiliar_nabytek", "mobiliar_doprava",
           "mobiliar_jine", "mobiliar_hriste", "mobiliar_voda", "kose", "kontejnery", "hroby", "pruzkum_budov",
           "chodniky", "prechody", "placene_stani", "maloobchod2021"]


def load(blocks):
    from shapely.ops import unary_union
    area = unary_union([block_box(b, 100) for b in blocks])
    bounds = area.bounds
    data = {name: nacteni.brno(name) for name in VEKTORY}
    data["parkovaci_domy"] = nacteni.brno_points("parkovaci_domy")
    data["osm_roads"] = nacteni.osm("brno.osm.pbf", "lines", bounds, lambda t: "highway" in t)
    data["osm_rails"] = nacteni.osm("brno.osm.pbf", "lines", bounds, lambda t: "railway" in t)
    data["osm_water"] = nacteni.osm("brno.osm.pbf", "lines", bounds, lambda t: "waterway" in t)
    data["osm_lines"] = nacteni.osm("brno.osm.pbf", "lines", bounds, lambda t: "barrier" in t)
    data["osm_points"] = nacteni.osm("brno.osm.pbf", "points", bounds)
    polys = nacteni.osm("brno.osm.pbf", "multipolygons", bounds)
    data["osm_areas"] = nacteni.Layer([g for g, t in zip(polys.g, polys.p) if "building" not in t],
                                      [t for t in polys.p if "building" not in t])
    data["osm_buildings"] = nacteni.Layer([g for g, t in zip(polys.g, polys.p) if "building" in t],
                                          [t for t in polys.p if "building" in t])
    data["zahrady"] = linie.gardens()
    return data


def poles_in(block, data):
    out = []
    for g, p in data["lampy"].items(block_box(block)):
        if "DPMB" in (p.get("typ_stožáru") or ""):
            out += [(pt.x, pt.y) for pt in getattr(g, "geoms", [g])]
    return out


def one_block(block, data, heights, plocha, portals=()):
    name = block_name(block)
    dmt = Raster.load(SRC / "dmt1m" / f"{name}.tif", block)
    dmp = Raster.load(SRC / "dmp1m" / f"{name}.tif", block)
    if dmt is None or dmp is None:
        return None
    parts = povrchy.build(block, data, RAW / "povrchy")
    s = {"povrchy": sum(len(v) for v in parts.values())}
    areas = vozovka.plochy(block, data, cut=portals)
    zem = vozovka.Zem(block, dmt, plocha, areas)                    # na zpevněné ploše její výška, jinde DMT
    s["vozovka"] = vozovka.build(block, data, areas, plocha, dmt, RAW / "vozovka")
    s["stromy"] = stromy.build(block, data, parts, zem, dmp, RAW / "stromy")
    s["mobiliar"] = mobiliar.build(block, data, parts, zem, RAW / "mobiliar", heights)
    s["linie"] = linie.build(block, data, parts, zem, poles_in(block, data), RAW / "linie", heights)
    s["znaceni"] = znaceni.build(block, data, parts, zem, RAW / "znaceni")
    s["teren_posun_max_m"] = round(teren.build(block, dmt, heights, RAW / "dmt_upraveny", areas, plocha), 1)
    return s


JOB = None          # (bloky, data, výšky, pole, vjezdy do tunelů): procesy je zdědí při fork, nic se nepředává


def run_block(i):
    blocks, data, heights, plocha, portals = JOB
    try:
        return i, one_block(blocks[i], data, heights, plocha, portals), None
    except Exception:
        return i, None, traceback.format_exc()


def run_blocks(cores):
    """Bloky jeden po druhém, nebo na více jádrech tam, kde systém umí fork (Linux)."""
    count = len(JOB[0])
    if cores > 1 and count > 1 and "fork" in multiprocessing.get_all_start_methods():
        JOB[3].workers = 1
        with multiprocessing.get_context("fork").Pool(cores) as pool:
            yield from pool.imap_unordered(run_block, range(count))
    else:
        yield from map(run_block, range(count))


def main():
    global JOB
    ap = argparse.ArgumentParser()
    ap.add_argument("--casti", nargs="*", help="jen tyto městské části")
    ap.add_argument("--jen-konec", action="store_true", help="přeskočit vrstvy po blocích (už jsou hotové)")
    ap.add_argument("--jen-vrstvy", action="store_true",
                    help="jen vrstvy po blocích (oprava vybraných bloků), souhrnné soubory neměnit")
    ap.add_argument("--bez-okoli", action="store_true", help="nezpracovávat krajinu za hranicí města")
    ap.add_argument("--bloky", help="jen tyto bloky oddělené čárkou, např. --bloky=-298_-581,-298_-580")
    ap.add_argument("--jader", type=int, default=min(4, os.cpu_count() or 1), help="počet procesů pro bloky")
    args = ap.parse_args()
    t0 = time.time()
    gj = districts()
    blocks = selected_blocks(args.casti, gj)
    if args.bloky:
        blocks = [b for b in all_blocks(gj) if block_name(b) in args.bloky.split(",")]
    log(f"{len(blocks)} bloků, načítám zdroje…")
    data = load(blocks)
    log(f"načteno za {time.time() - t0:.0f} s")

    log("výšky silnic a kolejí, mosty…")
    heights = mosty.Result(data)
    log(f"hladké pole povrchu… ({time.time() - t0:.0f} s)")
    plocha = vozovka.Plocha(heights)
    plocha.settle(heights)
    if not args.jen_vrstvy:
        mosty.write(heights, blocks, RAW / "vysky", RAW / "mosty")

    stats = {}
    failed = []
    JOB = (blocks, data, heights, plocha, [] if args.jen_konec else tunely.portal_zones(heights, plocha))
    for done, (i, s, error) in enumerate([] if args.jen_konec else run_blocks(args.jader), 1):
        name = block_name(blocks[i])
        if error:
            log(f"{name}: CHYBA\n{error}")
            failed.append(name)
        elif s is None:
            log(f"{name}: chybí výšky, přeskakuji")
        else:
            stats[name] = s
            log(f"[{done}/{len(blocks)}] {name} {s} ({time.time() - t0:.0f} s)")

    (RAW / "povrchy" / "tridy.json").write_text(json.dumps(povrchy.TRIDY, ensure_ascii=False), encoding="utf-8")
    if args.jen_vrstvy:
        log(f"hotovo za {time.time() - t0:.0f} s" + (f", CHYBY v blocích: {failed}" if failed else ""))
        return
    log("tunely…")
    tunely.build(heights, plocha, RAW / "tunely")
    chodci.build(data, heights, plocha, blocks, RAW / "chodci")
    log("budovy…")
    table = budovy.build(blocks, data, gj, RAW / "budovy_info")
    log(f"  {len(table)} budov")
    log("parkoviště…")
    parkoviste.build(blocks, data, gj, RAW / "parkoviste")
    log("obchody…")
    obchody.build(blocks, data, gj, RAW / "obchody")
    log(f"3D mosty: {teren.bridges3d(blocks, RAW / 'mosty3d')} trojúhelníků")
    if not args.bez_okoli:
        log("okolí…")
        okoli.build(gj, RAW / "okoli")
    (RAW / "mapa_statistika.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"hotovo za {time.time() - t0:.0f} s" + (f", CHYBY v blocích: {failed}" if failed else ""))


if __name__ == "__main__":
    main()
