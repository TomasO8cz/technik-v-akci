"""Kontrola znacky.json a modelů: každá značka má model, sloupky nestojí ve vozovce, FBX mají správné rozměry.

    python zkontroluj_znacky.py            # s nainstalovaným bpy zkontroluje i FBX
"""
import collections
import json
import sys

import numpy as np
from shapely.geometry import LineString

from spolecne import HERE, Prekazky

d = json.loads((HERE / "sit.json").read_text(encoding="utf-8"))
sloupky = json.loads((HERE / "znacky.json").read_text(encoding="utf-8"))["sloupky"]
sem = json.loads((HERE / "semafory.json").read_text(encoding="utf-8"))["krizovatky"]
koleje = json.loads((HERE / "koleje.json").read_text(encoding="utf-8"))["koleje"]
katalog = json.loads((HERE / "modely" / "katalog.json").read_text(encoding="utf-8"))
chyby = []

for s in sloupky:
    for x in s["desky"]:
        if x["kod"] not in katalog["znacky"]:
            chyby.append(f"značka {x['kod']} nemá model")
chyby = sorted(set(chyby))

povrch = [u for u in d["useky"] if not u.get("tunel")]
prek = Prekazky([LineString(np.array(u["body"], float).reshape(-1, 2)) for u in povrch],
                [u["sirka"] / 2 for u in povrch],
                [LineString(np.array(k["body"], float).reshape(-1, 2)) for k in koleje], -10, 120)
for jmeno, body in (("sloupky značek", [(s["x"], s["y"]) for s in sloupky]),
                    ("semafory", [(h["x"], h["y"]) for k in sem for h in k["navestidla"]])):
    vadne = sum(not prek.volno(p) for p in body)
    print(f"{jmeno}: {len(body)}, ve vozovce nebo v průjezdu šaliny {vadne} ({100 * vadne / len(body):.1f} %)")
    if vadne > 0.03 * len(body):
        chyby.append(f"{jmeno}: moc jich stojí ve vozovce")
print("desek podle kódu:", len(collections.Counter(x["kod"] for s in sloupky for x in s["desky"])), "druhů")

try:
    import bpy
except ImportError:
    bpy = None
    print("bpy není nainstalované, FBX nekontroluji")
if bpy:
    def nacti(jmeno):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.scene.unit_settings.scale_length = 0.01                        # jako UE: 1 jednotka = 1 cm
        bpy.ops.import_scene.fbx(filepath=str(HERE / "modely" / jmeno))
        ob = next(o for o in bpy.context.scene.objects if o.type == "MESH")
        V = np.array([ob.matrix_world @ v.co for v in ob.data.vertices])
        return ob, V

    for kod, z in katalog["znacky"].items():
        ob, V = nacti(z["fbx"])
        rozmer = V.max(0) - V.min(0)
        if abs(rozmer[1] - z["sirka_cm"]) > 1.5 or abs(rozmer[2] - z["vyska_cm"]) > 1.5:
            chyby.append(f"{z['fbx']}: rozměr {rozmer.round()} místo {z['sirka_cm']}×{z['vyska_cm']}")
        uv = ob.data.uv_layers.active.data
        for p in ob.data.polygons:
            if ob.data.materials[p.material_index].name == f"znacka_{kod}":
                y = np.array([V[ob.data.loops[i].vertex_index][1] for i in p.loop_indices])
                u = np.array([uv[i].uv[0] for i in p.loop_indices])
                x = np.mean([V[ob.data.loops[i].vertex_index][0] for i in p.loop_indices])
                if x < 4 or np.corrcoef(y, u)[0, 1] < 0.99:
                    chyby.append(f"{z['fbx']}: líc není k +X nebo je zrcadlově")
                break
        else:
            chyby.append(f"{z['fbx']}: chybí materiál s grafikou")
    for jmeno, s in katalog["semafory"].items():
        ob, V = nacti(s["fbx"])
        mats = {m.name for m in ob.data.materials}
        if not set(s["svetla"]) <= mats:
            chyby.append(f"{s['fbx']}: chybí sloty světel {set(s['svetla']) - mats}")
        if abs(V[:, 2].max() - s["vyska_cm"]) > 2 or abs(V[:, 2].min()) > 1:
            chyby.append(f"{s['fbx']}: výška {V[:, 2].min():.0f}..{V[:, 2].max():.0f}")
    print(f"FBX zkontrolováno: {len(katalog['znacky'])} značek a {len(katalog['semafory'])} semafory")

for c in chyby[:20]:
    print("CHYBA", c)
print("chyb:", len(chyby))
sys.exit(1 if chyby else 0)
