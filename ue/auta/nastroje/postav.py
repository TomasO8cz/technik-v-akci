"""python3 postav.py [--nahled DIR] [--zabery bok,predek,zadek] [--jen-nahled] [id…]

Postaví auta, uloží FBX (ue/auta/*.fbx, cm), glTF (ue/auta/glb/*.glb, m), katalog.json a materialy.json.
"""
import json
import math
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = os.path.dirname(HERE)

import interier                        # noqa: E402
import karoserie                       # noqa: E402
from modely import BARVY, VSECHNA      # noqa: E402
from sit import Mesh                   # noqa: E402

# kombi verze sdílí váhu s liftbackem: v Brně je Octavia zhruba půl na půl
VARIANTY = {"octavia_kombi": ("octavia", 0.5), "octavia": ("octavia", 0.5)}
ZEBRICEK = {
    "octavia": "Škoda Octavia", "fabia": "Škoda Fabia", "golf": "Volkswagen Golf", "superb": "Škoda Superb",
    "passat": "Volkswagen Passat", "focus": "Ford Focus", "i30": "Hyundai i30", "kodiaq": "Škoda Kodiaq",
    "megane": "Renault Mégane", "ceed": "Kia Ceed", "rapid": "Škoda Rapid", "karoq": "Škoda Karoq",
    "astra": "Opel Astra", "yaris": "Toyota Yaris", "mondeo": "Ford Mondeo", "clio": "Renault Clio",
    "bmw3": "BMW řada 3", "felicia": "Škoda Felicia", "scala": "Škoda Scala", "transporter": "Volkswagen Transporter",
}


def jmeno_kola(p):
    return f"kolo_{round(p['R'] * 1000)}_{round(p['pneu'] * 1000)}_{p['paprsky']}"


def s_koly(telo, kolo, kola):
    M = Mesh()
    M.add(telo)
    for k in kola:
        M.add(kolo, (k["x"], k["y"], k["z"]), k["otoceno"])
    return M


def barva_nahledu(i):
    poradi = [1, 4, 0, 5, 3, 2, 1, 0, 4, 5, 6, 2, 0, 3, 1, 4, 5, 8, 2, 0, 1]
    return BARVY[poradi[i % len(poradi)]][1]


def postav_jedno(args):
    p, nahled, zabery, jen_nahled = args
    import export as E
    t = time.time()
    i = p["id"]
    lody = [karoserie.postav(p, lod) for lod in ((0,) if jen_nahled else (0, 1, 2))]
    telo, kolo, kola, ridic, kab = lody[0]
    vsechno = Mesh()
    vsechno.add(telo)
    vsechno.add(kab["sit"])
    E.reset()
    info = None
    if not jen_nahled:
        kk = jmeno_kola(p)
        o = E.objekt(vsechno, i, 100)
        tri0 = len(o.data.polygons)
        E.fbx(o, os.path.join(OUT, i + ".fbx"))
        ok = E.objekt(kolo, kk, 100)
        tri_kolo = len(ok.data.polygons)
        E.fbx(ok, os.path.join(OUT, kk + ".fbx"))
        tris = [tri0 + 4 * tri_kolo]
        for lod in (1, 2):
            t2, k2, ko2 = lody[lod][:3]
            o = E.objekt(s_koly(t2, k2, ko2), f"{i}_lod{lod}", 100)
            tris.append(len(o.data.polygons))
            E.fbx(o, os.path.join(OUT, f"{i}_lod{lod}.fbx"))
        # glTF: všechny tři úrovně v jednom souboru, v metrech
        E.reset()
        koren = [E.prazdny(f"lod{n}") for n in range(3)]
        o = E.objekt(telo, "karoserie")
        o.parent = koren[0]
        o = E.objekt(kab["sit"], "interier")
        o.parent = koren[0]
        for n, m in dily_rizeni(kab).items():
            ob = E.objekt(m[0], n)
            ob.location, ob.rotation_euler, ob.parent = tuple(m[1]), (0, math.radians(m[2]), 0), koren[0]
        kolo_ob = E.objekt(kolo, "kolo")
        for k in kola:
            n = bpy_kopie(kolo_ob, "kolo_" + k["nazev"])
            n.location = (k["x"], k["y"], k["z"])
            n.rotation_euler = (0, 0, math.pi if k["otoceno"] else 0)
            n.parent = koren[0]
        import bpy
        bpy.data.objects.remove(kolo_ob)
        for lod in (1, 2):
            t2, k2, ko2 = lody[lod][:3]
            o = E.objekt(s_koly(t2, k2, ko2), f"auto_lod{lod}")
            o.parent = koren[lod]
        os.makedirs(os.path.join(OUT, "glb"), exist_ok=True)
        E.glb(list(bpy.context.scene.collection.objects), os.path.join(OUT, "glb", i + ".glb"))
        cm = lambda v: round(v * 100, 1)
        info = dict(
            id=i, nazev=p["nazev"], generace=p["generace"], karoserie=p["styl"],
            delka_cm=round(p["L"] * 100), sirka_cm=round(p["W"] * 100), vyska_cm=round(p["H"] * 100),
            rozvor_cm=round(p["WB"] * 100), polomer_kola_cm=cm(p["R"]), fbx=i + ".fbx", kolo=kk + ".fbx",
            kola=[dict(nazev=k["nazev"], x=cm(k["x"]), y=cm(k["y"]), z=cm(k["z"]),
                       otoceni_z=180 if k["otoceno"] else 0, ridi=k["nazev"][1] == "P" and k["x"] > 0) for k in kola],
            ridic_cm=dict(x=cm(ridic[0]), y=cm(ridic[1]), z=cm(ridic[2])),
            kabina=dict(
                oko_cm=dict(zip("xyz", map(cm, kab["oko"]))),
                volant=dict(zip("xyz", map(cm, kab["volant"])), sklon=interier.SKLON_VOLANTU),
                rucicka=dict(zip("xyz", map(cm, kab["rucicka"])), sklon=interier.SKLON_PRISTROJU,
                             uhel_0=interier.UHLY[0], uhel_max=interier.UHLY[1], max_kmh=interier.MAX_KMH)),
            lod1=f"{i}_lod1.fbx", lod2=f"{i}_lod2.fbx", glb=f"glb/{i}.glb", trojuhelniku=tris)
        print(f"{i:14} troj. {tris} {time.time() - t:.0f} s", flush=True)
    if nahled:
        E.reset()
        E.studio(int(os.environ.get("VZORKY", 12)))
        barva = barva_nahledu([q["id"] for q in VSECHNA].index(i))
        E.objekt(vsechno, "t", barva_laku=barva)
        for n, m in dily_rizeni(kab).items():
            ob = E.objekt(m[0], n)
            ob.location, ob.rotation_euler = tuple(m[1]), (0, math.radians(m[2]), 0)
        ok = E.objekt(kolo, "k")
        for k in kola:
            n = bpy_kopie(ok, k["nazev"])
            n.location = (k["x"], k["y"], k["z"])
            n.rotation_euler = (0, 0, math.pi if k["otoceno"] else 0)
        import bpy
        bpy.data.objects.remove(ok)
        L = p["L"]
        H = p["H"]
        for z in zabery:
            path = os.path.join(nahled, f"{i}_{z}.png")
            if z == "bok":
                E.zaber(path, (0, -22, H * 0.55), (0, 0, H * 0.52), lens=130, res=(900, 420))
            elif z == "predek":
                E.zaber(path, (L * 1.55, -L * 1.25, 2.1), (0.15, 0, 0.62), lens=70, res=(800, 500))
            elif z == "zadek":
                E.zaber(path, (-L * 1.55, L * 1.25, 2.1), (-0.15, 0, 0.62), lens=70, res=(800, 500))
    return info


def dily_rizeni(kab):
    """Pohyblivé díly kabiny: název -> (síť s počátkem v ose otáčení, umístění, sklon)."""
    return {"volant": (interier.volant(), kab["volant"], interier.SKLON_VOLANTU),
            "rucicka": (interier.rucicka(), kab["rucicka"], interier.SKLON_PRISTROJU)}


def bpy_kopie(ob, name):
    import bpy
    n = bpy.data.objects.new(name, ob.data)
    bpy.context.scene.collection.objects.link(n)
    return n


def main():
    a = sys.argv[1:]

    def volba(jmeno, vychozi=None):
        if jmeno in a:
            k = a.index(jmeno)
            v = a[k + 1]
            del a[k:k + 2]
            return v
        return vychozi

    nahled = volba("--nahled")
    zabery = volba("--zabery", "predek").split(",")
    jen_nahled = "--jen-nahled" in a
    ids = [x for x in a if not x.startswith("--")] or [p["id"] for p in VSECHNA]
    if nahled:
        os.makedirs(nahled, exist_ok=True)
    prace = [(p, nahled, zabery, jen_nahled) for p in VSECHNA if p["id"] in ids]
    with ProcessPoolExecutor(min(4, len(prace))) as ex:
        hotove = [r for r in ex.map(postav_jedno, prace) if r]
    if jen_nahled:
        return
    import export as E
    E.reset()
    E.fbx(E.objekt(interier.volant(), "volant", 100), os.path.join(OUT, "volant.fbx"))
    E.fbx(E.objekt(interier.rucicka(), "rucicka", 100), os.path.join(OUT, "rucicka.fbx"))
    katalog(hotove)


def katalog(hotove):
    import export as E
    cesta = os.path.join(OUT, "katalog.json")
    stare = {x["id"]: x for x in json.load(open(cesta, encoding="utf-8"))["auta"]} if os.path.exists(cesta) else {}
    stare.update({x["id"]: x for x in hotove})
    zeb = {m["model"]: m for m in json.load(open(os.path.join(OUT, "zebricek.json"), encoding="utf-8"))["modely"]}
    auta = []
    for p in VSECHNA:
        x = stare.get(p["id"])
        if not x:
            continue
        zaklad, podil = VARIANTY.get(p["id"], (p["id"], 1.0))
        m = zeb[ZEBRICEK[zaklad]]
        x["poradi_brno"] = m["poradi"]
        x["vaha"] = round(m["pocet_brno"] * podil)
        auta.append(x)
    barvy = [dict(nazev=n, barva=c, vaha=v) for n, c, v in BARVY]
    with open(cesta, "w", encoding="utf-8") as f:
        f.write('{\n"volant": "volant.fbx",\n"rucicka": "rucicka.fbx",\n"barvy": '
                + json.dumps(barvy, ensure_ascii=False) + ',\n"auta": [\n'
                + ",\n".join(json.dumps(x, ensure_ascii=False) for x in auta) + "\n]\n}\n")
    mats = {n: dict(barva=c, drsnost=r, kov=k, svitivost=s, nepruhlednost=al) for n, (c, r, k, s, al) in E.MATERIALY.items()}
    with open(os.path.join(OUT, "materialy.json"), "w", encoding="utf-8") as f:
        json.dump(mats, f, indent=1)


if __name__ == "__main__":
    main()
