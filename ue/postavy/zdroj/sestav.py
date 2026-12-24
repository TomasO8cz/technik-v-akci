"""Sestaví postavu podle postavy.py: mesh + kostra → FBX, textury a .blend pro náhled.
Spuštění: blender -b -P sestav.py -- <id> [<id> …]
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
import textury as T
from doplnky import Kit
from skorapka import Telo
import postavy

TEX = os.path.join(OUT, "textury"); FBX = os.path.join(OUT, "postavy")
os.makedirs(TEX, exist_ok=True); os.makedirs(FBX, exist_ok=True)


def sestav(pid):
    S = postavy.POSTAVY[pid]; clean_scene()
    master = load_master(); bones = [b["name"] for b in master]
    parts = []; info = []            # (objekt, materiál), popis slotů do katalogu

    def slot(o, name, bc=None, n=None, rough=.75, metal=0., alpha=None, orm=None, em=None, two=False):
        m = material(name, bc and os.path.join(TEX, bc), None, rough, metal, alpha, orm=orm and os.path.join(TEX, orm), emissive=em and os.path.join(TEX, em), twosided=two)
        use_material(o, m); parts.append(o)
        info.append(dict(slot=name, bc=bc, n=n, orm=orm, e=em, rough=rough, metal=metal, alpha=alpha, dvoustranny=bool(two or alpha)))

    def slot_bc(name, f):                                       # textura doplněná dodatečně
        next(i for i in info if i["slot"] == name)["bc"] = f

    if S.get("robot"):
        import robot
        rig = build_armature(master); robot.postav(S, master, bones, slot, os.path.join(TEX, ""))
        if not os.path.exists(os.path.join(TEX, "T_Doplnky_BC.png")): T.write_palette(TEX)
    else:
        body, rig = make_human(phenotype(**S["telo"]), S.get("tvar", []))
        for b in rig.data.bones:
            if b.name == "Root": b.name = "root"
        ob = {}
        for key, rel, kind in S["dily"]:
            ob[key] = add_asset(body, rel, kind)
        for g in body.vertex_groups:
            if g.name == "Root": g.name = "root"
        rd = rig_data(rig)
        for m in [m for m in body.modifiers if m.type == "MASK"]:
            m.show_viewport = True
        fr = {k: freeze(o) for k, o in ob.items()}; masky = [m for m in body.modifiers if m.type == "MASK" and "elper" not in m.name]
        for m in masky: m.show_viewport = False
        cele = freeze(body)                                                      # celé tělo jako předloha pro vestu a brnění
        for m in masky: m.show_viewport = True
        skin = freeze(body)
        # pro hlavu a krk potřebujeme i nezakrytou kůži
        g = next(b for b in master if b["name"] == "head")["matrix"][2][3] / rd["head"]["m"][2, 3]
        conform([skin, cele, *fr.values()], rd, master, S.get("sirka", 1.) * g)
        lo = min(v.co.z for o in fr.values() for v in o.data.vertices)          # podrážky přesně na zem
        shoes = [fr[k] for k in fr if k.startswith("boty")]
        print("PODRAZKA", round(lo, 4))
        for o in [skin, cele, *fr.values()]:
            o.data.transform(Matrix.Translation((0, 0, -lo)))
        if S.get("pred"): S["pred"](fr, skin)                                     # úpravy vrstev konkrétní postavy
        for o in fr.values(): zjednodus(o, 14000)
        obl = [o for k, o in fr.items() if k not in ("oci", "oboci", "rasy", "vlasy", "bryle", "cepice")]
        print("KUZE POD OBLECENIM", skryj_kuzi(skin, obl))
        ctx = dict(T=T, TEX=TEX, DATA=DATA, id=pid, slot=slot, slot_bc=slot_bc, fr=fr, skin=skin, bones=bones, S=S)
        surf_src = [fr[k] for k in S["povrch"]]
        cp = []
        for o in surf_src:
            c = o.copy(); c.data = o.data.copy(); bpy.context.collection.objects.link(c); cp.append(c)
        surf = join(cp, "povrch") if len(cp) > 1 else cp[0]
        T.write_prints(TEX); kit = Kit(bones, surf, skin, skin); ctx["kit"] = kit; ctx["telo"] = Telo(cele, surf_src, bones, master)
        S["oblec"](ctx, kit)
        bpy.data.objects.remove(surf)
        if kit.prints:
            for p in kit.prints: p.data.materials.clear()
            slot(join(kit.prints, "potisky"), "M_Potisk", "T_Potisky_BC.png", None, .7, 0, "mask")
        if kit.parts:
            for p in kit.parts:
                p.data.materials.clear()
            acc = join(kit.parts, "doplnky")
            if not os.path.exists(os.path.join(TEX, "T_Doplnky_BC.png")): T.write_palette(TEX)
            slot(acc, "M_Doplnky", "T_Doplnky_BC.png", None, .5, 0, None, "T_Doplnky_ORM.png", "T_Doplnky_E.png")
            # hrany doplňků: tvrdé přechody podle úhlu
        for o in parts:
            W = weights(o, bones); bad = set_weights(o, W, bones)
            if bad: print("BEZ VAHY", o.name, bad)
        for o in list(bpy.data.objects):
            if o not in parts: bpy.data.objects.remove(o)
        rig = build_armature(master)
    if S.get("robot"):
        for o in parts: set_weights(o, weights(o, bones), bones)
    name = "SK_" + S["asset"]
    mesh = join(parts, name)
    # hladké normály, ale ostré hrany nad 40°
    bpy.ops.object.select_all(action="DESELECT"); mesh.select_set(True); bpy.context.view_layer.objects.active = mesh
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(48))
    mesh.parent = rig; mod = mesh.modifiers.new("Armature", "ARMATURE"); mod.object = rig
    zs = [v.co.z for v in mesh.data.vertices]; tris = sum(len(p.vertices) - 2 for p in mesh.data.polygons)
    # .blend pro náhledy a animace (metry), potom FBX v centimetrech
    bpy.ops.file.make_paths_absolute(); bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, pid + ".blend"))
    sc = bpy.context.scene; sc.unit_settings.system = "METRIC"; sc.unit_settings.scale_length = .01
    mesh.data.transform(Matrix.Scale(100, 4)); bpy.ops.object.select_all(action="DESELECT"); bpy.data.objects.remove(rig)
    mesh.modifiers.clear(); rig = build_armature(master, 100.); mesh.parent = rig; mesh.modifiers.new("Armature", "ARMATURE").object = rig
    for m in mesh.data.materials:                                       # ve FBX zůstanou jen pojmenované sloty, bez cest k texturám
        for x in [x for x in m.node_tree.nodes if x.type == "TEX_IMAGE"]: m.node_tree.nodes.remove(x)
    path = os.path.join(FBX, name + ".fbx"); export_fbx(path, [rig, mesh])
    seen = {}; [seen.setdefault(i["slot"], i) for i in info]
    order = [m.name for m in mesh.data.materials]
    meta = dict(id=pid, asset=name, trojuhelniky=tris, vyska_cm=round(max(zs) * 100, 1), spodek_cm=round(min(zs) * 100, 2), materialy=[seen[n] for n in order])
    json.dump(meta, open(os.path.join(WORK, pid + ".json"), "w"), indent=1, ensure_ascii=False)
    print("HOTOVO", pid, "tris", tris, "vyska", meta["vyska_cm"], "sloty", order, os.path.getsize(path) // 1024, "KB")


if __name__ == "__main__":
    for a in sys.argv[sys.argv.index("--") + 1:]:
        sestav(a)
