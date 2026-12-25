"""python3 postav_nakladni.py [--nahled DIR] [id…]

Postaví nákladní auta a návěsy (FBX v cm, glTF v m) do ue/auta/nakladni/ a zapíše katalog nakladni/kamiony.json.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = os.path.join(os.path.dirname(HERE), "nakladni")

import interier                      # noqa: E402
import nakladni                      # noqa: E402
from sit import Mesh                 # noqa: E402

# odhad zastoupení mezi nákladními v provozu (registr po typech nástaveb to neuvádí)
VAHY = {"tahac": 45, "skrin": 40, "sklapec": 15, "naves_plachta": 80, "naves_cisterna": 20}
BARVY = [("bila", "#e9eaec", 45), ("cervena", "#9e1616", 18), ("modra", "#1e3f73", 17), ("stribrna", "#a9adb2", 10),
         ("cerna", "#141416", 10)]
PLACHTY = [("modra", "#1f4a85", 35), ("seda", "#8b8f94", 30), ("cervena", "#8e1c1c", 15), ("bila", "#dfe1e0", 20)]


def cm(v):
    return round(float(v) * 100, 1)


def s_koly(telo, kola, lod):
    M = Mesh()
    M.add(telo)
    for k in kola:
        M.add(nakladni.kolo_nakladni(k["druh"], lod), (k["x"], k["y"], k["z"]), k["otoceno"])
    return M


def postav_jedno(i, nahled):
    import bpy
    import export as E
    lody = [nakladni.postav(i, lod) for lod in (0, 1, 2)]
    telo, kola, info, body = lody[0]
    E.reset()
    o = E.objekt(telo, i, 100)
    tris = len(o.data.polygons)
    E.fbx(o, os.path.join(OUT, i + ".fbx"))
    trisy = [tris]
    for lod in (1, 2):
        t, k = lody[lod][:2]
        o = E.objekt(s_koly(t, k, lod), f"{i}_lod{lod}", 100)
        trisy.append(len(o.data.polygons))
        E.fbx(o, os.path.join(OUT, f"{i}_lod{lod}.fbx"))
    E.reset()
    koren = [E.prazdny(f"lod{n}") for n in range(3)]
    E.objekt(telo, "karoserie").parent = koren[0]
    site = {}
    for k in kola:
        if k["druh"] not in site:
            site[k["druh"]] = E.objekt(nakladni.kolo_nakladni(k["druh"], 0), "kolo_" + k["druh"]).data
        n = bpy.data.objects.new("kolo_" + k["nazev"], site[k["druh"]])
        bpy.context.scene.collection.objects.link(n)
        n.location = (k["x"], k["y"], k["z"])
        n.rotation_euler = (0, 0, math.pi if k["otoceno"] else 0)
        n.parent = koren[0]
    for ob in [o for o in bpy.data.objects if o.type == "MESH" and o.name in ("kolo_predni", "kolo_zadni", "kolo_naves")]:
        bpy.data.objects.remove(ob)
    if info:
        ob = E.objekt(interier.volant(0.185 * info["meritko_volantu"]), "volant")
        ob.location, ob.parent = tuple(info["volant"]), koren[0]
        ob.rotation_euler = (0, math.radians(interier.SKLON_VOLANTU + 6), 0)
        ob = E.objekt(interier.rucicka(), "rucicka")
        ob.location, ob.parent = tuple(info["rucicka"]), koren[0]
        ob.rotation_euler = (0, math.radians(interier.SKLON_PRISTROJU), 0)
    for lod in (1, 2):
        t, k = lody[lod][:2]
        E.objekt(s_koly(t, k, lod), f"vuz_lod{lod}").parent = koren[lod]
    E.glb(list(bpy.context.scene.collection.objects), os.path.join(OUT, "glb", i + ".glb"))
    V = telo.v
    lo = [min(v[a] for v in V) for a in range(3)]
    hi = [max(v[a] for v in V) for a in range(3)]
    x = dict(
        id=i, delka_cm=cm(hi[0] - lo[0]), sirka_cm=cm(hi[1] - lo[1]), vyska_cm=cm(hi[2]), vaha=VAHY[i],
        fbx=i + ".fbx", lod1=f"{i}_lod1.fbx", lod2=f"{i}_lod2.fbx", glb=f"glb/{i}.glb", trojuhelniku=trisy,
        kola=[dict(nazev=k["nazev"], fbx=nakladni.NAZVY_KOL[k["druh"]] + ".fbx", x=cm(k["x"]), y=cm(k["y"]),
                   z=cm(k["z"]), polomer_cm=cm(k["z"]), otoceni_z=180 if k["otoceno"] else 0, ridi=k["ridi"])
              for k in kola])
    if "tocnice" in body:
        x["tocnice_cm"] = dict(zip("xyz", map(cm, body["tocnice"])))
    if "cep" in body:
        x["cep_cm"] = dict(zip("xyz", map(cm, body["cep"])))
        x["cep_k_naprave_cm"] = cm(body["cep"][0] - body["osa_naprav"])
    if info:
        x["kabina"] = dict(
            oko_cm=dict(zip("xyz", map(cm, info["oko"]))),
            volant=dict(zip("xyz", map(cm, info["volant"])), sklon=interier.SKLON_VOLANTU + 6,
                        meritko=info["meritko_volantu"]),
            rucicka=dict(zip("xyz", map(cm, info["rucicka"])), sklon=interier.SKLON_PRISTROJU,
                         uhel_0=interier.UHLY[0], uhel_max=interier.UHLY[1], max_kmh=interier.MAX_KMH))
    if nahled:
        E.reset()
        E.studio(int(os.environ.get("VZORKY", 10)))
        barva = BARVY[[*nakladni.VOZY, *nakladni.NAVESY].index(i) % len(BARVY)][1]
        E.objekt(s_koly(telo, kola, 0), "t", barva_laku=barva)
        L, H = x["delka_cm"] / 100, x["vyska_cm"] / 100
        E.zaber(os.path.join(nahled, f"{i}_predek.jpg"), (L * 1.0 + 4, -L * 0.85 - 4, 3.6), (0.2, 0, 1.7), lens=55,
                res=(800, 520))
        E.zaber(os.path.join(nahled, f"{i}_zadek.jpg"), (-L * 1.0 - 4, L * 0.85 + 4, 3.6), (-0.2, 0, 1.7), lens=55,
                res=(800, 520))
    print(f"{i:16} troj. {trisy}", flush=True)
    return x


def main():
    a = sys.argv[1:]
    nahled = None
    if "--nahled" in a:
        k = a.index("--nahled")
        nahled = a[k + 1]
        del a[k:k + 2]
        os.makedirs(nahled, exist_ok=True)
    os.makedirs(os.path.join(OUT, "glb"), exist_ok=True)
    import export as E
    vsechny = [*nakladni.VOZY, *nakladni.NAVESY]
    hotove = {i: postav_jedno(i, nahled) for i in vsechny if not a or i in a}
    for druh, nazev in nakladni.NAZVY_KOL.items():
        E.reset()
        E.fbx(E.objekt(nakladni.kolo_nakladni(druh, 0), nazev, 100), os.path.join(OUT, nazev + ".fbx"))
    cesta = os.path.join(OUT, "kamiony.json")
    if os.path.exists(cesta):
        stare = json.load(open(cesta, encoding="utf-8"))
        hotove = {**{x["id"]: x for x in stare["kamiony"] + stare["navesy"]}, **hotove}
    ven = dict(barvy=[dict(nazev=n, barva=c, vaha=v) for n, c, v in BARVY],
               plachty=[dict(nazev=n, barva=c, vaha=v) for n, c, v in PLACHTY], kamiony=[], navesy=[])
    for i, (nazev, druh, _f) in nakladni.VOZY.items():
        ven["kamiony"].append({**hotove[i], "nazev": nazev, "druh": druh})
    for i, (nazev, _f) in nakladni.NAVESY.items():
        ven["navesy"].append({**hotove[i], "nazev": nazev})
    with open(cesta, "w", encoding="utf-8") as f:
        f.write("{\n" + ",\n".join(
            f'"{k}": [\n' + ",\n".join(json.dumps(x, ensure_ascii=False) for x in v) + "\n]" for k, v in ven.items())
            + "\n}\n")
    # materiály sdílené s auty
    mats = {n: dict(barva=c, drsnost=r, kov=k, svitivost=s, nepruhlednost=al) for n, (c, r, k, s, al) in E.MATERIALY.items()}
    with open(os.path.join(os.path.dirname(OUT), "materialy.json"), "w", encoding="utf-8") as f:
        json.dump(mats, f, indent=1)


if __name__ == "__main__":
    main()
