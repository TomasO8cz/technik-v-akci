#!/usr/bin/env python3
"""Najde každé misi místo na chodníku u její budovy: mista.yaml -> mista.json + mista_okoli.json.

    python3 ue/obsah/nastroje/mista.py               # vybere místa a uloží je
    python3 ue/obsah/nastroje/mista.py --kontrola    # jen ověří uložená místa proti plným datům města, nic nezapíše

Potřebuje: numpy, shapely, pyproj, pyogrio, skripty mapy v ue/mapa, stažené podklady
(`python3 ue/mapa/stahnout.py --casti Brno-Slatina --kroky vektory osm`, složku mění proměnná TVA_RAW),
3D model budov města, který hra vykresluje (_raw/brno3d, stahuje ho sestavení mapy hry),
a nástupiště ue/zastavky/nastupiste.geojson. Jiné umístění: --mapa SLOZKA, --zastavky SOUBOR.

Pravidla výběru: bod leží na chodníku, dlažbě nebo jiné pěší ploše, aspoň 0,6 m od vozovky, 1,2 m od kolejí,
1,3 m od budov a mimo parkoviště, vodu, keře, hřiště a schody. Vyhrává nejkratší cesta ke vchodu nebo adrese budovy
bez přecházení silnice. Vozovka se bere v širší ze dvou šířek, které používá mapa hry, a patří k ní i polní cesty.
Výběr je jen návrh. Po změně mista.yaml se nové místo musí zkontrolovat i na leteckém snímku.
Potom spusť sestav.py, doprava.py a znovu sestav.py.
"""
import argparse, json, os, struct, sys
import yaml

KOREN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser()
ap.add_argument("--kontrola", action="store_true")
ap.add_argument("--mapa", default=os.path.join(KOREN, "..", "mapa"))
ap.add_argument("--zastavky", default=os.path.join(KOREN, "..", "zastavky", "nastupiste.geojson"))
ARG = ap.parse_args()
sys.path.insert(0, ARG.mapa)

import numpy as np  # noqa: E402
import pyogrio  # noqa: E402
import shapely  # noqa: E402
from shapely.geometry import LineString, Point, shape  # noqa: E402
from shapely.ops import nearest_points, unary_union  # noqa: E402
import nacteni  # noqa: E402
import povrchy  # noqa: E402

# šířky silnic v mapě hry (ue/Tools/build_map.py)
SIRKY_HRY = {"motorway": 11, "trunk": 10, "primary": 9, "secondary": 8, "tertiary": 7, "unclassified": 6,
             "residential": 6, "living_street": 5.5, "service": 4, "track": 2.8}
# pěší plochy a přirážka v metrech: polní cesta nebo tráva jen tam, kde nic lepšího není
PESI = {"nastupiste": 0, "chodnik": 0, "dlazba": 0, "asfalt_plocha": 2, "beton": 3, "mlat": 3, "volna_plocha": 5,
        "hlina": 10, "kraj_cesty": 10, "sterk": 12, "louka": 40, "travnik": 40}
OD_VOZOVKY, OD_KOLEJI, OD_BUDOV, OD_OSTATNIHO = 0.6, 1.2, 1.3, 0.3
OKOLI = 15          # poloměr uloženého okolí v metrech
PRAZDNO = Point()
TAM = nacteni.transformer()
_trida_osm = povrchy.osm_area_class
# náměstí (place=square) obsahuje i trávníky a silnice, za pěší zónu se bere jen highway=pedestrian
povrchy.osm_area_class = lambda t: None if t.get("place") == "square" and t.get("highway") != "pedestrian" else _trida_osm(t)


def bod(lat, lon):
    return Point(*TAM.transform(lon, lat))


def na_wgs(x, y):
    """Přesný opak převodu TAM. Hotový opačný převod v PROJ volí na východě Brna jiné parametry a uhne o 0,8 m."""
    lat, lon = 49.2, 16.6
    for _ in range(6):
        e, n = TAM.transform(lon, lat)
        e1, n1 = TAM.transform(lon + 1e-4, lat)
        e2, n2 = TAM.transform(lon, lat + 1e-4)
        a, b, c, d = (e1 - e) / 1e-4, (e2 - e) / 1e-4, (n1 - n) / 1e-4, (n2 - n) / 1e-4
        r = a * d - b * c
        lon, lat = lon + (d * (x - e) - b * (y - n)) / r, lat + (a * (y - n) - c * (x - e)) / r
    return round(lat, 6), round(lon, 6)


def nacti():
    d = {n: nacteni.brno(n) for n in ("plochy_zelene", "technicke_prvky", "chodniky", "placene_stani")}
    f = "brno.osm.pbf"
    d["osm_roads"] = nacteni.osm(f, "lines", None, lambda t: "highway" in t)
    d["osm_rails"] = nacteni.osm(f, "lines", None, lambda t: "railway" in t)
    d["osm_water"] = nacteni.osm(f, "lines", None, lambda t: "waterway" in t)
    d["osm_points"] = nacteni.osm(f, "points", None, lambda t: "entrance" in t or "addr:street" in t)
    p = nacteni.osm(f, "multipolygons", None)
    for jm, je in (("osm_buildings", True), ("osm_areas", False)):
        v = [i for i, t in enumerate(p.p) if ("building" in t) == je]
        d[jm] = nacteni.Layer([p.g[i] for i in v], [p.p[i] for i in v])
    return d


def domy_3d():
    """Půdorysy budov z 3D modelu města, stejný soubor a stejné čtení jako ue/Tools/build_map.py."""
    gdb = os.path.join(os.environ.get("TVA_RAW") or os.path.join(KOREN, "..", "_raw"), "brno3d", "x", "Multipatch_S_JTSK", "Multipatch_S_JTSK.gdb")
    troj = np.dtype([("bo", "u1"), ("typ", "<u4"), ("nr", "<u4"), ("np", "<u4"), ("p", "<f8", (4, 3))])
    domy = []
    for g in pyogrio.raw.read(gdb, columns=[])[2]:
        casti, off = [], 9
        for _ in range(struct.unpack_from("<I", g, 5)[0]):
            n = struct.unpack_from("<I", g, off + 5)[0]
            casti.append(np.frombuffer(g, troj, n, off + 9)["p"][:, :3, :2])
            off += 9 + n * troj.itemsize
        if casti:
            domy.append(np.concatenate(casti))
    meze = shapely.box(*np.array([[*d.min((0, 1)), *d.max((0, 1))] for d in domy]).T)
    return domy, shapely.STRtree(meze)


def pudorysy_3d(area):
    out = []
    for i in DOMY[1].query(area):
        t = shapely.polygons(DOMY[0][i])
        t = t[shapely.area(t) > 0.01]
        out.append(shapely.union_all(t[shapely.intersects(t, area)], grid_size=0.01))
    return unary_union(out) if out else PRAZDNO


def polygony(g):
    if g.geom_type == "Polygon":
        return [] if g.is_empty else [g]
    return [x for y in getattr(g, "geoms", []) for x in polygony(y)]


def tridy(area):
    """Povrchy v oblasti podle ue/mapa/povrchy.py: třída -> plocha, vyšší priorita vyhrává."""
    povrchy.block_box = lambda b, m=0: area
    zdroj, out, hotovo = povrchy.collect(None, D), {}, None
    for t in reversed(povrchy.TRIDY[1:]):
        g = unary_union([q for x in zdroj.get(t, []) for q in polygony(x.buffer(0).intersection(area))])
        if g.is_empty:
            continue
        zbytek = polygony(g if hotovo is None else g.difference(hotovo))
        hotovo = g if hotovo is None else hotovo.union(g)
        if zbytek:
            out[t] = unary_union(zbytek)
    return out


def vozovky(area, druhy=tuple(SIRKY_HRY)):
    out = []
    for i in D["osm_roads"].query(area):
        t = D["osm_roads"].p[i]
        druh = povrchy.highway(t)
        if druh in druhy and not povrchy.underground(t):
            w = max(SIRKY_HRY[druh], povrchy.road_width(t) or 0)
            try:
                w = max(w, min(int(t.get("lanes", 0)), 6) * 3.0)
            except ValueError:
                pass
            out.append(D["osm_roads"].g[i].buffer(w / 2))
    return unary_union(out) if out else PRAZDNO


def okoli(area, zaznam):
    """Všechno, co rozhoduje o místě: pěší plochy, vozovka, koleje, budovy a další překážky."""
    t = tridy(area)
    vyrez = lambda jm, je=lambda t: True: unary_union([D[jm].g[i] for i in D[jm].query(area) if je(D[jm].p[i])] or [PRAZDNO]).intersection(area)
    pesi = {k: t[k] for k in PESI if k in t}
    if zaznam.get("plocha"):
        klic, hodnota = zaznam["plocha"].split("=")
        pesi["volna_plocha"] = vyrez("osm_areas", lambda x: x.get(klic) == hodnota)
    for i in zaznam.get("zastavky", []):
        n = [shape(f["geometry"]) for f in NASTUPISTE if f["properties"]["prvek"] == "plocha" and i in f["properties"]["zastavky"]]
        pesi["nastupiste"] = unary_union(n + ([pesi["nastupiste"]] if "nastupiste" in pesi else []))
    if zaznam.get("kraj_cesty"):
        polni = vozovky(area, ("track",))
        pesi["kraj_cesty"] = polni.buffer(3.5).difference(polni.buffer(1.2)).intersection(area)
    return {
        "pesi": pesi,
        "vozovka": vozovky(area).intersection(area).union(t.get("vozovka", PRAZDNO)),
        "koleje": t.get("koleje", PRAZDNO),
        "budovy": vyrez("osm_buildings").union(pudorysy_3d(area)).intersection(area),
        "ostatni": unary_union([t.get(k, PRAZDNO) for k in ("parkoviste", "voda", "kere", "zivy_plot", "zahon", "schody")]
                               + [vyrez("osm_areas", lambda x: x.get("leisure") in ("pitch", "playground", "swimming_pool"))]),
    }


def vzdalenosti(p, o):
    d = lambda g: 99.0 if g.is_empty else round(float(p.distance(g)), 1)
    return d(o["vozovka"]), d(o["koleje"]), d(o["budovy"]), d(o["ostatni"])


def vyber(z, dosah=60):
    dum, kotva = None, bod(*z["kotva"]) if z.get("kotva") else None
    if z.get("budova"):
        dum = D["osm_buildings"].g[BUDOVY[z["budova"]]]
        if kotva is None:
            v = [(t.get("entrance") not in ("main", "yes"), i) for i in D["osm_points"].query(dum) for t in [D["osm_points"].p[i]]
                 if t.get("entrance") in ("main", "yes") or t.get("addr:street") == z["ulice"]]
            kotva = D["osm_points"].g[min(v)[1]] if v else None
    od = kotva if kotva is not None else dum
    area = od.buffer(dosah)
    o = okoli(area.buffer(OKOLI), z)
    x0, y0, x1, y1 = area.bounds
    xs, ys = (a.ravel() for a in np.meshgrid(np.arange(x0, x1, .5), np.arange(y0, y1, .5)))
    cena, trida = np.full(len(xs), np.inf), np.full(len(xs), "", dtype=object)
    for k in sorted(o["pesi"], key=PESI.get, reverse=True):
        if z.get("zastavky") and k != "nastupiste" or z.get("kraj_cesty") and k != "kraj_cesty":
            continue
        m = shapely.contains_xy(o["pesi"][k], xs, ys)
        cena[m], trida[m] = PESI[k], k
    b = shapely.points(xs, ys)
    d = lambda g: np.full(len(b), 99.0) if g.is_empty else shapely.distance(b, g)
    voz, kol, bud, ost = (d(o[k]) for k in ("vozovka", "koleje", "budovy", "ostatni"))
    ok = np.isfinite(cena) & shapely.contains_xy(area, xs, ys) & (voz >= OD_VOZOVKY) & (kol >= OD_KOLEJI) & (bud >= OD_BUDOV) & (ost >= OD_OSTATNIHO)
    if not ok.any():
        return vyber(z, 150) if dosah < 150 else None
    b, cena, trida, voz, bud = b[ok], cena[ok], trida[ok], voz[ok], bud[ok]
    cena = cena + shapely.distance(b, od) + 4 * np.clip(1.2 - voz, 0, 2) + 4 * np.clip(2 - bud, 0, 2)
    osy = [D["chodniky"].g[i] for i in D["chodniky"].query(area)] + [
        D["osm_roads"].g[i] for i in D["osm_roads"].query(area)
        if povrchy.highway(D["osm_roads"].p[i]) in ("footway", "pedestrian", "path") and not povrchy.underground(D["osm_roads"].p[i])]
    if osy:
        cena = cena + np.minimum(shapely.distance(b, unary_union(osy)), 6)
    cil, prekazka = dum if dum is not None else kotva, o["vozovka"].union(o["koleje"])
    nej = None
    for i in np.argsort(cena)[:4000]:
        if nej and cena[i] >= nej[0]:
            break
        cesta = LineString([b[i], nearest_points(b[i], cil)[1]])
        c = cena[i] + (40 if cesta.length and cesta.intersection(prekazka).length > 1.5 else 0)
        if nej is None or c < nej[0]:
            nej = (c, i)
    p = b[nej[1]]
    return na_wgs(p.x, p.y)


def mistni(g, p):
    """Plocha v metrech od bodu (východ, sever) jako seznam kruhů, sudý počet průchodů = venku."""
    out = []
    for q in polygony(shapely.simplify(g.intersection(p.buffer(OKOLI, quad_segs=6)), 0.05)):
        for k in [q.exterior, *q.interiors]:
            out.append([round(v, 2) for x, y in list(k.coords)[:-1] for v in (x - p.x, y - p.y)])
    return out


def main():
    zadani = yaml.safe_load(open(os.path.join(KOREN, "mista.yaml"), encoding="utf-8"))["mista"]
    cesta, cesta_okoli = os.path.join(KOREN, "mista.json"), os.path.join(KOREN, "mista_okoli.json")
    ulozena = {m: v for v in json.load(open(cesta, encoding="utf-8"))["mista"] for m in v["mise"]} if ARG.kontrola else {}
    mista, okolni, chyby = [], [], []
    for z in zadani:
        if ARG.kontrola:
            lat, lon = ulozena[z["mise"][0]]["lat"], ulozena[z["mise"][0]]["lon"]
        else:
            v = vyber(z)
            if v is None:
                chyby.append(f"{z['mise'][0]}: v okolí není žádná pěší plocha")
                continue
            lat, lon = v
        p = bod(lat, lon)
        o = okoli(p.buffer(OKOLI + 60), z)
        trida = next((k for k in PESI if k in o["pesi"] and o["pesi"][k].buffer(0.05).contains(p)), None)
        voz, kol, bud, ost = vzdalenosti(p, o)
        if trida is None or voz < OD_VOZOVKY - .1 or kol < OD_KOLEJI - .1 or bud < OD_BUDOV - .1 or ost < OD_OSTATNIHO - .1:
            chyby.append(f"{z['mise'][0]}: špatné místo {lat}, {lon}: povrch {trida}, vozovka {voz} m, koleje {kol} m, budova {bud} m, ostatní {ost} m")
        cil = D["osm_buildings"].g[BUDOVY[z["budova"]]] if z.get("budova") else bod(*z["kotva"]) if z.get("kotva") else p
        mista.append({"mise": z["mise"], "lat": lat, "lon": lon, "ulice": z["ulice"], "povrch": trida, "u_ceho_m": round(p.distance(cil), 1),
                      "vozovka_m": voz, "koleje_m": kol, "budova_m": bud})
        okolni.append({"mise": z["mise"], "bod": [lat, lon], "pesi": mistni(unary_union(list(o["pesi"].values())), p),
                       **{k: mistni(o[k], p) for k in ("vozovka", "koleje", "budovy")}})
        print(f"{' '.join(z['mise']):24} {z['ulice']:22} {lat} {lon}  {trida}, k budově {mista[-1]['u_ceho_m']} m, vozovka {voz} m, koleje {kol} m, budova {bud} m")
    if not ARG.kontrola:
        licence = "Obsahuje data © přispěvatelé OpenStreetMap (ODbL) a © statutární město Brno, data.brno.cz (chodníky CC BY-SA 4.0, zeleň a technické prvky CC BY 4.0), upraveno."
        for c, d in ((cesta, mista), (cesta_okoli, okolni)):
            with open(c, "w", encoding="utf-8") as f:
                f.write('{"licence": ' + json.dumps(licence, ensure_ascii=False) + ',\n"mista": [\n')
                f.write(",\n".join(json.dumps(m, ensure_ascii=False, separators=(", ", ": ") if d is mista else (",", ":")) for m in d) + "\n]}\n")
    for c in chyby:
        print("CHYBA", c)
    print(f"{len(mista)} míst pro {sum(len(m['mise']) for m in mista)} misí, chyb {len(chyby)}")
    return 1 if chyby else 0


if __name__ == "__main__":
    D = nacti()
    DOMY = domy_3d()
    BUDOVY = {}
    for i, t in enumerate(D["osm_buildings"].p):
        BUDOVY[f"way/{t['osm_way_id']}" if t.get("osm_way_id") else f"relation/{t.get('osm_id')}"] = i
    NASTUPISTE = json.load(open(ARG.zastavky, encoding="utf-8"))["features"]
    sys.exit(main())
