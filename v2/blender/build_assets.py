"""Postava technika (hráč) a auto pro Technik v akci v2.

Spuštění:  venv/bin/python build_assets.py
Výstup:    out/technik.glb  (rigovaná postava, animace Idle / Walk / Run / Drive)
           out/car.glb      (hatchback, kola jako samostatné uzly wheel_FL/FR/RL/RR)
"""
import math, os
import bpy, bmesh
from mathutils import Vector, Euler

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


MATS = {}


def mat(name, rgb, rough=0.8, metal=0.0, emit=None):
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*[c / 255 for c in rgb], 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*[c / 255 for c in emit], 1)
        b.inputs["Emission Strength"].default_value = 2.0
    MATS[name] = m
    return m


def tiedye(name):
    """Modrá batikovaná mikina – procedurální textura upečená do obrázku (ať jde do GLB)."""
    import numpy as np
    W = 256
    y, x = np.mgrid[0:W, 0:W] / W
    r = np.sqrt((x - .5) ** 2 + (y - .45) ** 2)
    a = np.arctan2(y - .45, x - .5)
    v = (np.sin(r * 38 + np.sin(a * 5) * 2.2) + 1) / 2
    c1 = np.array([40, 90, 200]); c2 = np.array([120, 185, 245]); c3 = np.array([235, 245, 255])
    img = np.where(v[..., None] > .78, c3, c1 + (c2 - c1) * v[..., None])
    im = bpy.data.images.new(name, W, W)
    px = np.concatenate([img / 255, np.ones((W, W, 1))], axis=2)[::-1].astype("float32")
    im.pixels.foreach_set(px.ravel())
    im.filepath_raw = os.path.join(OUT, name + ".png"); im.file_format = "PNG"; im.save()
    m = bpy.data.materials.new(name); m.use_nodes = True
    t = m.node_tree.nodes.new("ShaderNodeTexImage"); t.image = im
    b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = .9
    m.node_tree.links.new(t.outputs["Color"], b.inputs["Base Color"])
    return m


def part(name, prim, size, loc, material, bone, bevel=0.0, subsurf=0, rot=(0, 0, 0), **kw):
    """Jeden díl těla: primitiv, zaoblení, přiřazení ke kosti (tuhé skinování)."""
    if prim == "box":
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    elif prim == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=kw.get("seg", 16), ring_count=kw.get("rings", 10), radius=.5, location=loc, rotation=rot)
    elif prim == "cyl":
        bpy.ops.mesh.primitive_cylinder_add(vertices=kw.get("seg", 12), radius=.5, depth=1, location=loc, rotation=rot)
    o = bpy.context.active_object; o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(scale=True, rotation=True, location=False)
    if bevel:
        mb = o.modifiers.new("b", "BEVEL"); mb.width = bevel; mb.segments = 3; mb.limit_method = "NONE"
    if subsurf:
        ms = o.modifiers.new("s", "SUBSURF"); ms.levels = subsurf; ms.render_levels = subsurf
    o.data.materials.append(material)
    bpy.ops.object.modifier_apply_all = None
    for m in list(o.modifiers):
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier=m.name)
    vg = o.vertex_groups.new(name=bone)
    vg.add(list(range(len(o.data.vertices))), 1.0, "REPLACE")
    for p in o.data.polygons:
        p.use_smooth = True
    return o


# =====================================================================================
# POSTAVA
# =====================================================================================
def build_character():
    reset()
    skin = mat("skin", (238, 196, 160), .6)
    hair = mat("hair", (92, 58, 34), .7)
    hoodie = tiedye("hoodie_tiedye")
    cuff = mat("hoodie_cuff", (36, 74, 168))
    jog = mat("joggers", (44, 48, 58))
    shoe = mat("shoes", (245, 245, 245), .5)
    sole = mat("sole", (60, 60, 64))
    bag = mat("backpack", (30, 34, 40))
    eye = mat("eye", (25, 25, 30), .2)
    white = mat("eye_white", (250, 250, 250), .3)
    mouth = mat("mouth", (150, 70, 70))

    # ---- kostra (výšky v metrech, postava ~1.8 m, stylizovaná větší hlava)
    arm = bpy.data.armatures.new("rig"); rig = bpy.data.objects.new("technik", arm)
    bpy.context.collection.objects.link(rig); bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    B = {}

    def bone(n, h, t, parent=None):
        b = arm.edit_bones.new(n); b.head = h; b.tail = t
        if parent:
            b.parent = B[parent]
        B[n] = b
    bone("hips", (0, 0, .95), (0, 0, 1.05))
    bone("spine", (0, 0, 1.05), (0, 0, 1.35), "hips")
    bone("neck", (0, 0, 1.45), (0, 0, 1.52), "spine")
    bone("head", (0, 0, 1.52), (0, 0, 1.85), "neck")
    for s, x in (("L", .23), ("R", -.23)):
        bone("upperarm." + s, (x, 0, 1.40), (x * 1.15, 0, 1.12), "spine")
        bone("forearm." + s, (x * 1.15, 0, 1.12), (x * 1.2, 0, .86), "upperarm." + s)
        bone("thigh." + s, (x * .45, 0, .93), (x * .48, 0, .52), "hips")
        bone("shin." + s, (x * .48, 0, .52), (x * .48, 0, .1), "thigh." + s)
    bpy.ops.object.mode_set(mode="OBJECT")

    P = []
    # trup – mikina
    P.append(part("torso", "box", (.46, .27, .52), (0, 0, 1.2), hoodie, "spine", bevel=.09))
    P.append(part("hood", "sphere", (.42, .2, .16), (0, .1, 1.44), hoodie, "spine"))
    P.append(part("pocket", "box", (.3, .03, .12), (0, -.14, 1.05), cuff, "spine", bevel=.02))
    P.append(part("waist", "box", (.44, .26, .08), (0, 0, .95), cuff, "hips", bevel=.03))
    # šňůrky kapuce
    for x in (-.06, .06):
        P.append(part("string", "cyl", (.015, .015, .16), (x, -.14, 1.33), mat("string", (240, 240, 240)), "spine", seg=6))
    # hlava
    P.append(part("neckm", "cyl", (.12, .12, .1), (0, 0, 1.48), skin, "neck"))
    P.append(part("headm", "sphere", (.34, .32, .38), (0, 0, 1.68), skin, "head", seg=20, rings=14))
    P.append(part("hairm", "sphere", (.36, .34, .26), (0, .02, 1.80), hair, "head", seg=20, rings=10))
    P.append(part("fringe", "box", (.3, .08, .08), (0, -.13, 1.82), hair, "head", bevel=.03, rot=(math.radians(20), 0, 0)))
    for x in (-.075, .075):
        P.append(part("eyew", "sphere", (.075, .03, .085), (x, -.155, 1.7), white, "head"))
        P.append(part("eyep", "sphere", (.04, .02, .05), (x, -.17, 1.69), eye, "head"))
        P.append(part("brow", "box", (.08, .02, .018), (x, -.16, 1.77), hair, "head"))
        P.append(part("ear", "sphere", (.05, .07, .09), (x * 2.25, 0, 1.68), skin, "head"))
    P.append(part("nose", "sphere", (.05, .05, .06), (0, -.175, 1.65), skin, "head"))
    P.append(part("mouthm", "box", (.08, .02, .02), (0, -.16, 1.585), mouth, "head", bevel=.008))
    # ruce
    for s, x in (("L", 1), ("R", -1)):
        P.append(part("uarm", "cyl", (.13, .13, .32), (x * .25, 0, 1.26), hoodie, "upperarm." + s, bevel=.0, rot=(0, math.radians(x * 8), 0)))
        P.append(part("farm", "cyl", (.12, .12, .24), (x * .275, 0, 1.0), hoodie, "forearm." + s))
        P.append(part("cuffm", "cyl", (.12, .12, .05), (x * .28, 0, .88), cuff, "forearm." + s))
        P.append(part("hand", "sphere", (.1, .09, .12), (x * .282, 0, .81), skin, "forearm." + s))
        # nohy
        P.append(part("thighm", "cyl", (.19, .19, .42), (x * .105, 0, .73), jog, "thigh." + s))
        P.append(part("shinm", "cyl", (.16, .16, .36), (x * .108, 0, .32), jog, "shin." + s))
        P.append(part("cuffl", "cyl", (.15, .15, .05), (x * .108, 0, .15), cuff, "shin." + s))
        P.append(part("shoe", "box", (.15, .27, .1), (x * .108, -.04, .07), shoe, "shin." + s, bevel=.04))
        P.append(part("solem", "box", (.155, .275, .03), (x * .108, -.04, .02), sole, "shin." + s, bevel=.01))
    # batoh
    P.append(part("bagm", "box", (.36, .16, .44), (0, .21, 1.2), bag, "spine", bevel=.06))
    P.append(part("bagpocket", "box", (.26, .05, .16), (0, .3, 1.08), mat("bag2", (52, 58, 70)), "spine", bevel=.03))
    for x in (-.13, .13):
        P.append(part("strap", "box", (.05, .3, .04), (x, .0, 1.42), bag, "spine", bevel=.01))

    # spojit do jednoho meshe + armature modifier
    bpy.ops.object.select_all(action="DESELECT")
    for o in P:
        o.select_set(True)
    bpy.context.view_layer.objects.active = P[0]
    bpy.ops.object.join()
    body = bpy.context.active_object; body.name = "technik_mesh"
    body.parent = rig
    mod = body.modifiers.new("rig", "ARMATURE"); mod.object = rig

    # ---- animace (rotace kostí, smyčky)
    def action(name, frames, keys):
        rig.animation_data_create()
        act = bpy.data.actions.new(name); rig.animation_data.action = act
        for f, pose in keys:
            for bn, (rx, ry, rz) in pose.items():
                pb = rig.pose.bones[bn]; pb.rotation_mode = "XYZ"
                pb.rotation_euler = (math.radians(rx), math.radians(ry), math.radians(rz))
                pb.keyframe_insert("rotation_euler", frame=f)
            if "_z" in pose:
                pass
        # bouncing kyčle
        act.use_fake_user = True
        track = rig.animation_data.nla_tracks.new(); track.name = name
        track.strips.new(name, 1, act)
        rig.animation_data.action = None
        return act

    def walk_pose(t, amp, lean=0, knee=1.0):
        s = math.sin(t)
        return {
            "thigh.L": (s * amp, 0, 0), "thigh.R": (-s * amp, 0, 0),
            "shin.L": (-max(0, -math.sin(t + .9)) * amp * 1.3 * knee, 0, 0), "shin.R": (-max(0, math.sin(t + .9)) * amp * 1.3 * knee, 0, 0),
            "upperarm.L": (-s * amp * .8, 0, 0), "upperarm.R": (s * amp * .8, 0, 0),
            "forearm.L": (abs(s) * -20 - 15, 0, 0), "forearm.R": (abs(s) * -20 - 15, 0, 0),
            "spine": (lean, math.sin(t) * 4, 0), "head": (-lean * .6, 0, 0), "hips": (0, -math.sin(t) * 3, 0), "neck": (0, 0, 0),
        }
    zero = {b: (0, 0, 0) for b in ["hips", "spine", "neck", "head", "upperarm.L", "upperarm.R", "forearm.L", "forearm.R", "thigh.L", "thigh.R", "shin.L", "shin.R"]}

    idle = []
    for f in (1, 25, 49):
        k = dict(zero); br = math.sin((f - 1) / 48 * 2 * math.pi)
        k.update({"spine": (br * 1.5, 0, 0), "head": (-br * 1.5, br * 2, 0), "upperarm.L": (0, 0, -6 - br), "upperarm.R": (0, 0, 6 + br),
                  "forearm.L": (-8, 0, 0), "forearm.R": (-8, 0, 0)})
        idle.append((f, k))
    action("Idle", 48, idle)
    action("Walk", 24, [(1 + i * 3, walk_pose(i / 8 * 2 * math.pi, 32)) for i in range(9)])
    action("Run", 16, [(1 + i * 2, walk_pose(i / 8 * 2 * math.pi, 55, lean=12, knee=1.4)) for i in range(9)])
    drive = dict(zero); drive.update({"thigh.L": (85, 0, 0), "thigh.R": (85, 0, 0), "shin.L": (-80, 0, 0), "shin.R": (-80, 0, 0),
                                      "upperarm.L": (55, 0, 0), "upperarm.R": (55, 0, 0), "forearm.L": (-25, 0, 0), "forearm.R": (-25, 0, 0)})
    action("Drive", 2, [(1, drive), (2, drive)])
    wave = dict(zero)
    action("Talk", 48, [(f, {**zero, "upperarm.R": (0, 0, 40 + 25 * math.sin(f / 48 * 4 * math.pi)), "forearm.R": (-60, 0, 0),
                              "head": (math.sin(f / 48 * 6 * math.pi) * 5, 0, 0), "upperarm.L": (0, 0, -6), "forearm.L": (-8, 0, 0)}) for f in (1, 13, 25, 37, 49)])

    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "technik.glb"), export_format="GLB", export_yup=True,
                              export_animations=True, export_animation_mode="NLA_TRACKS", export_skins=True,
                              export_apply=False)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "technik.blend"))
    print("technik.glb", os.path.getsize(os.path.join(OUT, "technik.glb")) // 1024, "KB")


# =====================================================================================
# AUTO
# =====================================================================================
def build_car(color=(220, 50, 50), name="car"):
    reset()
    paint = mat("paint", color, .35, .2)
    glass = mat("glass", (40, 60, 80), .1, .3)
    tyre = mat("tyre", (28, 28, 30), .9)
    rim = mat("rim", (150, 154, 162), .3, .8)
    black = mat("trim", (35, 36, 40), .7)
    head = mat("headlight", (255, 250, 220), .2, emit=(255, 250, 220))
    tail = mat("taillight", (220, 30, 30), .3, emit=(255, 40, 40))
    plate = mat("plate", (245, 245, 245))

    def piece(nm, size, loc, m, bev=0.0, seg=3, prim="box", rot=(0, 0, 0)):
        if prim == "box":
            bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
        else:
            bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=.5, depth=1, location=loc, rotation=rot)
        o = bpy.context.active_object; o.name = nm; o.scale = size
        bpy.ops.object.transform_apply(scale=True, rotation=True, location=False)
        if bev:
            b = o.modifiers.new("b", "BEVEL"); b.width = bev; b.segments = seg
            bpy.ops.object.modifier_apply(modifier="b")
        o.data.materials.append(m)
        return o

    # karoserie (osa Y = dopředu)
    body = piece("body", (1.76, 3.9, .62), (0, 0, .62), paint, .18, 4)
    # kabina se šikmými okny: krabice, horní vrcholy zúžit
    cab = piece("cabin", (1.56, 2.1, .58), (0, .15, 1.2), glass, .0)
    bm = bmesh.new(); bm.from_mesh(cab.data)
    for v in bm.verts:
        if v.co.z > 0:   # lokální souřadnice: horní hrana kabiny
            v.co.x *= .86
            v.co.y = v.co.y * .62 + (-.08 if v.co.y > 0 else .1)
    bm.to_mesh(cab.data); bm.free()
    b = cab.modifiers.new("b", "BEVEL"); b.width = .08; b.segments = 3
    bpy.context.view_layer.objects.active = cab; bpy.ops.object.modifier_apply(modifier="b")
    roof = piece("roof", (1.36, 1.5, .08), (0, .05, 1.5), paint, .04)
    # sloupky
    # nárazníky, světla, SPZ
    piece("bumper_f", (1.8, .22, .24), (0, 1.95, .45), black, .08)
    piece("bumper_r", (1.8, .22, .24), (0, -1.95, .45), black, .08)
    for x in (-.6, .6):
        piece("headlight", (.38, .06, .16), (x, 1.96, .74), head, .04)
        piece("taillight", (.3, .06, .2), (x, -1.96, .78), tail, .04)
    piece("plate_f", (.52, .03, .12), (0, 2.07, .45), plate)
    piece("plate_r", (.52, .03, .12), (0, -2.07, .5), plate)
    piece("grille", (.7, .04, .14), (0, 1.97, .6), black, .03)
    for x in (-.92, .92):
        piece("mirror", (.16, .1, .1), (x, .75, 1.05), paint, .03)
    # sloučit karoserii
    bpy.ops.object.select_all(action="SELECT")
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    car = bpy.context.active_object; car.name = name
    for p in car.data.polygons:
        p.use_smooth = False
    # kola – samostatné objekty (hra je točí)
    for nm, x, y in (("wheel_FL", .82, 1.25), ("wheel_FR", -.82, 1.25), ("wheel_RL", .82, -1.25), ("wheel_RR", -.82, -1.25)):
        w = piece(nm, (.66, .66, .26), (x, y, .34), tyre, .05, 2, prim="cyl", rot=(0, math.radians(90), 0))
        r = piece(nm + "_rim", (.3, .3, .28), (x, y, .34), rim, prim="cyl", rot=(0, math.radians(90), 0))
        bpy.ops.object.select_all(action="DESELECT"); w.select_set(True); r.select_set(True)
        bpy.context.view_layer.objects.active = w; bpy.ops.object.join()
        # počátek do středu kola, aby se točilo kolem osy
        bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
        w.parent = car
        w.matrix_parent_inverse = car.matrix_world.inverted()
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, name + ".glb"), export_format="GLB", export_yup=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, name + ".blend"))
    print(name + ".glb", os.path.getsize(os.path.join(OUT, name + ".glb")) // 1024, "KB")


if __name__ == "__main__":
    import sys
    if "car" not in sys.argv: build_character()
    build_car()
