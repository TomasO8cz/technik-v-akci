"""Kontrola náhodných lidí zpětným importem: kostra, výška, váhy, oblasti barev a počty trojúhelníků ve všech třech úrovních, a jestli lide.json sedí na soubory."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
J = json.load(open(os.path.join(OUT, "lide.json"))); names = {b["name"] for b in load_master()}; chyby = []; AN = json.load(open(os.path.join(OUT, "animace", "animace.json")))
MEZ = [(3000, 14000), (1200, 5200), (300, 470)]


def ck(ok, t):
    if not ok: chyby.append(t); print("CHYBA", t)


jen = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for x in J["lide"]:
    if jen and x["id"] not in jen: continue
    v = []; k = x["id"]
    for i, f in enumerate((x["mesh"], f"lide/lod/SK_Lide_{k}_LOD1.fbx", f"lide/lod/SK_Lide_{k}_LOD2.fbx")):
        bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, f)); t = f"{k} LOD{i}"
        rig = next(o for o in bpy.data.objects if o.type == "ARMATURE"); ms = [o for o in bpy.data.objects if o.type == "MESH"]; ck(len(ms) == 1, t + ": víc meshů"); o = ms[0]; me = o.data
        ck({b.name for b in rig.data.bones} == names, t + ": jiné kosti"); ck([m.name for m in me.materials] == ["M_Lide"], f"{t}: materiály {[m.name for m in me.materials]}")
        co = np.array([o.matrix_world @ q.co for q in me.vertices]); lo, hi = co[:, 2].min(), co[:, 2].max(); ck(abs(lo) < .03, f"{t}: chodidla {lo:.3f}"); ck(abs(hi * 100 - x["vyska_cm"]) < (1, 2, 6)[i], f"{t}: výška {hi*100:.1f} proti {x['vyska_cm']}")
        ck(not [q for q in me.vertices if abs(sum(g.weight for g in q.groups) - 1) > .02 or sum(g.weight > 0 for g in q.groups) > 4], t + ": váhy")
        tr = sum(len(p.vertices) - 2 for p in me.polygons); v.append(tr); ck(MEZ[i][0] <= tr <= MEZ[i][1], f"{t}: {tr} trojúhelníků")
        c = np.empty(len(me.loops) * 4, np.float32); ck(len(me.color_attributes) == 1, t + ": bez barev"); me.color_attributes[0].data.foreach_get("color_srgb", c); c = c.reshape(-1, 4); ck(np.all((c < .01) | (c > .99)) and c.sum(1).max() < 1.01, t + ": oblasti nejsou čisté"); ob = {n for n, j in zip(("vlasy", "vrch", "spodek", "doplnek"), range(4)) if c[:, j].any()}
        if i == 0: ck(ob == set(x["barvy"]), f"{t}: oblasti {ob}")
    print("OK", k, v)
for t, d in J["typy"].items():
    ck(any(x["typ"] == t or (t == "student" and x["typ"] == "student") for x in J["lide"]), "typ bez lidí " + t)
    for c in d["chuze"]: ck(c["pohyb"] in AN and c["pohyb"] in J["rychlost_ms"], "chůze " + c["pohyb"])
for n, m in J["mista"].items():
    for t in m["typy"]: ck(t in J["typy"], f"{n}: typ {t}")
for m in J["prace"].values():
    for a in (m["pohyby"].values() if isinstance(m["pohyby"], dict) else m["pohyby"]): ck(a in AN, "práce " + a)
print("HOTOVO kontrola lidí, chyb", len(chyby)); [print("-", c) for c in chyby]
