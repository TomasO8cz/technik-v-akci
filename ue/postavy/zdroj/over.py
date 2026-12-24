"""Kontrola hotových FBX zpětným importem: kostra, měřítko, váhy, podlaha, textury, animace."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
import struct
from klip import Klip, Cas, IX as KIX
master = load_master(); names = [b["name"] for b in master]; chyby = []; katalog = [x for f in ("katalog.json", "npc.json") for x in json.load(open(os.path.join(OUT, f)))]


def ck(ok, txt):
    if not ok: chyby.append(txt); print("CHYBA", txt)


def nacti(p):
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=p)
    return next(o for o in bpy.data.objects if o.type == "ARMATURE"), [o for o in bpy.data.objects if o.type == "MESH"]


for k in katalog:
    rig, ms = nacti(os.path.join(OUT, k["mesh"])); me = ms[0]; dep = bpy.context.evaluated_depsgraph_get()
    ck(len(ms) == 1, f'{k["id"]}: víc meshů'); ck([b.name for b in rig.data.bones] == names or set(b.name for b in rig.data.bones) == set(names), f'{k["id"]}: jiné kosti')
    raw = open(os.path.join(OUT, k["mesh"]), "rb").read(); i = raw.find(b"UnitScaleFactor"); v = struct.unpack("<d", raw[raw.find(b"D", i + 40 - 20):][1:9])[0] if i > 0 else None
    ck(raw[:18] == b"Kaydara FBX Binary", f'{k["id"]}: není binární FBX')
    mw = rig.matrix_world; d = max((mw @ rig.data.bones[b["name"]].head_local - Vector([r[3] for r in b["matrix"][:3]])).length for b in master)
    ck(d < 1e-3, f'{k["id"]}: klouby se liší o {d:.4f} m'); sc = mw.to_scale()
    co = np.array([me.matrix_world @ v.co for v in me.data.vertices]); lo, hi = co.min(0), co.max(0)
    ck(abs(lo[2]) < .012, f'{k["id"]}: chodidla {lo[2]*100:.1f} cm od země'); ck(1.6 < hi[2] < 2.0, f'{k["id"]}: výška {hi[2]:.2f} m')
    ck(k["mesh_vyska_cm"] - hi[2] * 100 < .5, f'{k["id"]}: měřítko')
    bad = [v.index for v in me.data.vertices if abs(sum(g.weight for g in v.groups) - 1) > .02 or len([g for g in v.groups if g.weight > 0]) > 4]
    ck(not bad, f'{k["id"]}: špatné váhy {len(bad)}'); mats = [m.name.split(".")[0] for m in me.data.materials]
    ck(mats == [m["slot"] for m in k["materialy"]], f'{k["id"]}: sloty {mats}'); tr = sum(len(p.vertices) - 2 for p in me.data.polygons); ck(tr < 60000, f'{k["id"]}: {tr} trojúhelníků')
    # doplňky lícem ven: hra kreslí jen líc, obrácený díl by byl vidět zevnitř
    import bmesh
    bm = bmesh.new(); bm.from_mesh(me.data); zb = {f for f in bm.faces if mats[f.material_index] == "M_Doplnky"}; obr = 0
    while zb:
        q = [zb.pop()]; ost = []
        while q:
            f = q.pop(); ost.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g in zb: zb.discard(g); q.append(g)
        if any(len(e.link_faces) == 1 for f in ost for e in f.edges): continue
        z = ost[0].verts[0].co.copy(); obr += sum((f.verts[0].co - z).dot((f.verts[i].co - z).cross(f.verts[i + 1].co - z)) for f in ost for i in range(1, len(f.verts) - 1)) < 0
    bm.free(); ck(obr == 0, f'{k["id"]}: obrácené díly {obr}')
    for m in k["materialy"]:
        for x in ("bc", "n", "orm", "e"):
            if m.get(x): ck(os.path.exists(os.path.join(OUT, "textury", m[x])), f'{k["id"]}: chybí {m[x]}')
    if k.get("nahled"): ck(os.path.exists(os.path.join(OUT, k["nahled"])), f'{k["id"]}: chybí náhled')
    face = co[co[:, 2] > 1.55]; print("OK" if not bad else "??", k["id"], f"{tr} troj., výška {hi[2]*100:.1f} cm, UnitScale {v}, měřítko uzlu {tuple(round(x, 3) for x in sc)}")
A = json.load(open(os.path.join(OUT, "animace", "animace.json"))); jen = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else list(A); A = {n: A[n] for n in jen}
for n, a in A.items():
    rig, _ = nacti(os.path.join(OUT, a["soubor"])); sc = bpy.context.scene; act = rig.animation_data.action if rig.animation_data else None
    ck(act is not None, f"{n}: bez animace"); s, e = act.frame_range; ck(int(round(e - s)) + 1 == a["snimky"], f"{n}: snímky {e - s + 1}")
    lo = 9; drift = 0; P = []
    for f in range(int(s), int(e) + 1, 2):
        sc.frame_set(f); M = rig.matrix_world; lo = min(lo, *[(M @ rig.pose.bones[b].head).z for b in ("ball_l", "ball_r", "foot_l", "foot_r", "hand_l", "hand_r")]); P.append(tuple(M @ rig.pose.bones["pelvis"].head)); drift = max(drift, (M @ rig.pose.bones["root"].head).length)
    P = np.array(P); ck(lo > (-.06 if n in ("JumpStart", "JumpLoop") else -.09 if n.startswith("Stairs") else -.02), f"{n}: propadá se {lo:.3f}")      # ve skoku a na schodech kapsli zvedá hra
    ck(drift < 2e-3, f"{n}: kořen se hýbe {drift:.4f}")
    # shoda s daty: natočení kostí po importu proti animace_data, u smyčky i první snímek proti poslednímu
    d = np.load(os.path.join(HERE, "animace_data", n + ".npz")); K = Klip(n, Cas((len(d["rot"]) - 1) / 30, a["smycka"])); od = 0
    for f in (0, len(d["rot"]) // 3, len(d["rot"]) - 1):
        sc.frame_set(int(s) + f); od = max(od, max((rig.matrix_world @ rig.pose.bones[b].head - Vector(K.P[f, KIX[b]])).length for b in ("hand_l", "hand_r", "foot_l", "foot_r", "head", "index_03_r")))
    ck(od < .004, f"{n}: jiná póza než ve zdroji o {od*100:.1f} cm")
    if a["smycka"]: v = np.abs(K.P[0] - K.P[-1]).max(); ck(v < .012, f"{n}: smyčka nenavazuje o {v*100:.1f} cm")
    rych = np.abs(np.diff(K.P, axis=0)).max(); ck(rych < (.40 if n in ("Sprint", "JumpStart") else .30), f"{n}: skok {rych*100:.0f} cm mezi snímky")
    for x in a.get("v_ruce", []): ck(os.path.exists(os.path.join(OUT, "rekvizity", x["model"] + ".fbx")), f'{n}: chybí {x["model"]}')
    print("OK", n, a["snimky"], f"nejníž {lo*100:.1f} cm, pánev {P[:,2].min():.2f}-{P[:,2].max():.2f} m, odchylka {od*1000:.1f} mm, nejrychlejší kloub {rych*100:.0f} cm/snímek")
print("KONTROLA", "chyb:", len(chyby)); [print("  -", c) for c in chyby]
