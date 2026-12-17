"""Postavy pro v2: technik (hráč), přebarvitelný chodec/zákazník a příběhové postavy.

Spuštění:  venv/bin/python build_people.py [jméno ...]
Výstup:    out/people/<jméno>.glb + .blend
Materiály shirt / pants / hair / skin jdou ve hře přebarvit (generická postava „person“).
Animace (NLA): Idle, Walk, Run, Drive, Talk, Phone, Type, Crouch, Carry, Cheer.
"""
import math, os, sys
import bpy
from build_assets import reset, mat, tiedye, part, MATS, OUT

PEOPLE = os.path.join(OUT, "people")
os.makedirs(PEOPLE, exist_ok=True)

SPECS = {
    "technik":   dict(shirt="tiedye", pants=(44, 48, 58), hair=(92, 58, 34), backpack=True, cuff=(36, 74, 168)),
    "person":    dict(shirt=(230, 230, 230), pants=(70, 76, 90), hair=(60, 40, 25)),
    "person_f":  dict(shirt=(230, 230, 230), pants=(70, 76, 90), hair=(60, 40, 25), long_hair=True),
    "petr":      dict(shirt=(14, 165, 233), pants=(40, 44, 54), hair=(17, 17, 17), lanyard=True),
    "viktor":    dict(shirt=(31, 41, 55), pants=(17, 24, 39), hair=(17, 17, 17), skin=(232, 191, 156), hood_up=True, stripe=True, laptop=True),
    "marta":     dict(shirt=(124, 58, 237), pants=(31, 41, 55), hair=(124, 45, 18), long_hair=True, badge=True),
    "plechacek": dict(shirt=(107, 107, 78), pants=(63, 63, 58), hair=(163, 163, 163), skin=(238, 196, 162), beanie=(75, 85, 99),
                      beard=(163, 163, 163), glasses=(17, 17, 17), sign=True, can_bag=True),
    "profesor":  dict(shirt=(91, 70, 54), pants=(55, 50, 45), hair=(243, 244, 246), skin=(238, 196, 162), wild_hair=True,
                      glasses=(37, 99, 235), moustache=(189, 189, 189), tie=(31, 41, 55)),
    "ridic":     dict(shirt="plaid", pants=(55, 65, 81), hair=(184, 184, 184), skin=(238, 196, 162), glasses=(17, 17, 17),
                      stubble=(184, 184, 184), cap=(30, 64, 175)),
    "sefova":    dict(shirt=(190, 24, 93), pants=(31, 41, 55), hair=(250, 204, 21), long_hair=True),
}


def plaid(name):
    import numpy as np
    W = 128
    y, x = np.mgrid[0:W, 0:W]
    img = np.ones((W, W, 3)) * np.array([232, 240, 251])
    band = ((x % 32) < 12) | ((y % 32) < 12)
    img[band] = img[band] * .45 + np.array([59, 111, 196]) * .55
    thin = ((x % 32) == 20) | ((y % 32) == 20)
    img[thin] = [192, 57, 43]
    im = bpy.data.images.new(name, W, W)
    px = np.concatenate([img / 255, np.ones((W, W, 1))], axis=2).astype("float32")
    im.pixels.foreach_set(px.ravel())
    im.filepath_raw = os.path.join(PEOPLE, name + ".png"); im.file_format = "PNG"; im.save()
    m = bpy.data.materials.new("shirt"); m.use_nodes = True
    t = m.node_tree.nodes.new("ShaderNodeTexImage"); t.image = im
    m.node_tree.links.new(t.outputs["Color"], m.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    return m


def canvas_mat(name, lines, size=(256, 160), bg=(200, 164, 110), fg=(43, 43, 43)):
    """Cedulka s textem (PIL → obrázek → materiál)."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGB", size, bg); d = ImageDraw.Draw(im)
    try:
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 24)
    except OSError:
        f = ImageFont.load_default()
    for i, l in enumerate(lines):
        w = d.textlength(l, font=f)
        d.text(((size[0] - w) / 2, 20 + i * 42), l, fill=fg, font=f)
    p = os.path.join(PEOPLE, name + ".png"); im.save(p)
    img = bpy.data.images.load(p)
    m = bpy.data.materials.new(name); m.use_nodes = True
    t = m.node_tree.nodes.new("ShaderNodeTexImage"); t.image = img
    m.node_tree.links.new(t.outputs["Color"], m.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    return m


def build(name):
    S = SPECS[name]
    reset(); MATS.clear()
    skin = mat("skin", S.get("skin", (238, 196, 160)), .6)
    hair = mat("hair", S["hair"], .7)
    if S["shirt"] == "tiedye":
        shirt = tiedye("hoodie_tiedye")
    elif S["shirt"] == "plaid":
        shirt = plaid("plaid")
    else:
        shirt = mat("shirt", S["shirt"], .85)
    cuff = mat("cuff", S.get("cuff", tuple(int(c * .7) for c in (S["shirt"] if isinstance(S["shirt"], tuple) else (90, 110, 160)))))
    pants = mat("pants", S["pants"])
    shoe = mat("shoes", (245, 245, 245) if name == "technik" else (40, 36, 34), .5)
    sole = mat("sole", (60, 60, 64))
    eye = mat("eye", (25, 25, 30), .2)
    white = mat("eye_white", (250, 250, 250), .3)
    mouth = mat("mouth", (150, 70, 70))

    arm = bpy.data.armatures.new("rig"); rig = bpy.data.objects.new(name, arm)
    bpy.context.collection.objects.link(rig); bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    B = {}

    def bone(n, h, t, parent=None):
        b = arm.edit_bones.new(n); b.head = h; b.tail = t
        if parent:
            b.parent = B[parent]
        B[n] = b
    bone("root", (0, 0, 0), (0, 0, .3))
    bone("hips", (0, 0, .95), (0, 0, 1.05), "root")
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
    A = P.append
    A(part("torso", "box", (.46, .27, .52), (0, 0, 1.2), shirt, "spine", bevel=.09))
    A(part("waist", "box", (.44, .26, .08), (0, 0, .95), cuff, "hips", bevel=.03))
    if name == "technik":
        A(part("hood", "sphere", (.42, .2, .16), (0, .1, 1.44), shirt, "spine"))
        A(part("pocket", "box", (.3, .03, .12), (0, -.14, 1.05), cuff, "spine", bevel=.02))
        for x in (-.06, .06):
            A(part("string", "cyl", (.015, .015, .16), (x, -.14, 1.33), mat("string", (240, 240, 240)), "spine", seg=6))
    else:
        A(part("collar", "cyl", (.2, .2, .05), (0, 0, 1.45), cuff, "spine", seg=14))
    # hlava
    A(part("neckm", "cyl", (.12, .12, .1), (0, 0, 1.48), skin, "neck"))
    A(part("headm", "sphere", (.34, .32, .38), (0, 0, 1.68), skin, "head", seg=20, rings=14))
    if S.get("wild_hair"):
        A(part("hair_top", "sphere", (.46, .4, .26), (0, .03, 1.84), hair, "head", seg=12, rings=8))
        for x in (-1, 1):
            A(part("hair_side", "sphere", (.16, .3, .3), (x * .2, .04, 1.72), hair, "head", seg=10, rings=6))
    elif S.get("beanie"):
        A(part("beanie", "sphere", (.37, .35, .3), (0, .01, 1.81), mat("beanie", S["beanie"]), "head", seg=20, rings=10))
        A(part("beanie_rim", "cyl", (.36, .34, .07), (0, .01, 1.76), mat("beanie", S["beanie"]), "head", seg=20))
    elif S.get("hood_up"):
        A(part("hood_up", "sphere", (.42, .4, .44), (0, .04, 1.71), shirt, "head", seg=20, rings=12))
    else:
        A(part("hairm", "sphere", (.36, .34, .26), (0, .02, 1.80), hair, "head", seg=20, rings=10))
        if not S.get("cap"):
            A(part("fringe", "box", (.3, .08, .08), (0, -.13, 1.82), hair, "head", bevel=.03, rot=(math.radians(20), 0, 0)))
    if S.get("long_hair"):
        A(part("hair_back", "box", (.36, .12, .42), (0, .13, 1.6), hair, "head", bevel=.05))
        for x in (-1, 1):
            A(part("hair_l", "box", (.06, .22, .34), (x * .17, .03, 1.62), hair, "head", bevel=.03))
    if S.get("cap"):
        c = mat("cap", S["cap"])
        A(part("cap", "sphere", (.37, .35, .2), (0, .01, 1.84), c, "head", seg=20, rings=8))
        A(part("visor", "box", (.26, .16, .025), (0, -.2, 1.82), c, "head", bevel=.01))
    for x in (-.075, .075):
        A(part("eyew", "sphere", (.075, .03, .085), (x, -.155, 1.7), white, "head"))
        A(part("eyep", "sphere", (.04, .02, .05), (x, -.17, 1.69), eye, "head"))
        A(part("brow", "box", (.08, .02, .018), (x, -.16, 1.77), hair, "head"))
        if not S.get("hood_up"):
            A(part("ear", "sphere", (.05, .07, .09), (x * 2.25, 0, 1.68), skin, "head"))
    A(part("nose", "sphere", (.05, .05, .06), (0, -.175, 1.65), skin, "head"))
    A(part("mouthm", "box", (.08, .02, .02), (0, -.16, 1.585), mouth, "head", bevel=.008))
    if S.get("glasses"):
        g = mat("glasses", S["glasses"], .3)
        for x in (-.075, .075):
            A(part("lens", "cyl", (.1, .1, .015), (x, -.18, 1.7), g, "head", seg=12, rot=(math.radians(90), 0, 0)))
        A(part("bridge", "box", (.06, .015, .015), (0, -.185, 1.71), g, "head"))
    if S.get("beard"):
        A(part("beard", "sphere", (.3, .14, .2), (0, -.1, 1.55), mat("beard", S["beard"]), "head", seg=14, rings=8))
    if S.get("stubble"):
        A(part("stubble", "box", (.24, .04, .08), (0, -.14, 1.565), mat("beard", S["stubble"]), "head", bevel=.02))
    if S.get("moustache"):
        A(part("moustache", "box", (.14, .03, .03), (0, -.17, 1.61), mat("beard", S["moustache"]), "head", bevel=.012))
    if S.get("tie"):
        A(part("tie", "box", (.06, .02, .3), (0, -.145, 1.27), mat("tie", S["tie"]), "spine", bevel=.01))
        A(part("shirt_v", "box", (.14, .015, .14), (0, -.138, 1.38), mat("white", (245, 245, 245)), "spine"))
    if S.get("stripe"):
        A(part("stripe", "box", (.3, .02, .03), (0, -.14, 1.33), mat("red", (239, 68, 68), emit=None), "spine"))
    if S.get("lanyard"):
        A(part("card", "box", (.08, .015, .11), (0, -.145, 1.15), mat("card", (250, 250, 250)), "spine"))
    if S.get("badge"):
        A(part("badge", "box", (.08, .015, .05), (.12, -.14, 1.34), mat("gold", (250, 204, 21)), "spine"))
    if S.get("backpack"):
        bag = mat("backpack", (30, 34, 40))
        A(part("bagm", "box", (.36, .16, .44), (0, .21, 1.2), bag, "spine", bevel=.06))
        A(part("bagpocket", "box", (.26, .05, .16), (0, .3, 1.08), mat("bag2", (52, 58, 70)), "spine", bevel=.03))
        for x in (-.13, .13):
            A(part("strap", "box", (.05, .3, .04), (x, .0, 1.42), bag, "spine", bevel=.01))
    if S.get("sign"):
        sg = part("sign", "box", (.5, .015, .32), (0, -.2, 1.15), canvas_mat("sign", ["Sbírám plechovky", "a petky ♻", "Ptej se na sítě!"]), "spine")
        uv = sg.data.uv_layers.active.data
        for poly in sg.data.polygons:
            for li in poly.loop_indices:
                v = sg.data.vertices[sg.data.loops[li].vertex_index].co
                uv[li].uv = (v.x / .5 + .5, v.z / .32 + .5)
        A(sg)
    # ruce
    for s, x in (("L", 1), ("R", -1)):
        A(part("uarm", "cyl", (.13, .13, .32), (x * .25, 0, 1.26), shirt, "upperarm." + s, rot=(0, math.radians(x * 8), 0)))
        A(part("farm", "cyl", (.12, .12, .24), (x * .275, 0, 1.0), shirt, "forearm." + s))
        A(part("cuffm", "cyl", (.12, .12, .05), (x * .28, 0, .88), cuff, "forearm." + s))
        A(part("hand", "sphere", (.1, .09, .12), (x * .282, 0, .81), skin, "forearm." + s))
        A(part("thighm", "cyl", (.19, .19, .42), (x * .105, 0, .73), pants, "thigh." + s))
        A(part("shinm", "cyl", (.16, .16, .36), (x * .108, 0, .32), pants, "shin." + s))
        A(part("shoe", "box", (.15, .27, .1), (x * .108, -.04, .07), shoe, "shin." + s, bevel=.04))
        A(part("solem", "box", (.155, .275, .03), (x * .108, -.04, .02), sole, "shin." + s, bevel=.01))
    if S.get("laptop"):
        lp = mat("laptop", (107, 114, 128), .4, .6)
        A(part("laptop", "box", (.36, .25, .025), (-.282, -.1, .78), lp, "forearm.R", bevel=.005))
        A(part("laptop_scr", "box", (.36, .015, .22), (-.282, .02, .9), mat("screen", (34, 211, 238), .2, emit=(34, 211, 238)), "forearm.R"))
    if S.get("can_bag"):
        A(part("canbag", "box", (.32, .26, .38), (.36, .05, .6), mat("bagblue", (37, 99, 235)), "forearm.L", bevel=.04))

    bpy.ops.object.select_all(action="DESELECT")
    for o in P:
        o.select_set(True)
    bpy.context.view_layer.objects.active = P[0]
    bpy.ops.object.join()
    body = bpy.context.active_object; body.name = name + "_mesh"
    body.parent = rig
    mod = body.modifiers.new("rig", "ARMATURE"); mod.object = rig

    # ---------------- animace ----------------
    BONES = ["hips", "spine", "neck", "head", "upperarm.L", "upperarm.R", "forearm.L", "forearm.R", "thigh.L", "thigh.R", "shin.L", "shin.R"]
    zero = {b: (0, 0, 0) for b in BONES}

    def action(nm, keys):
        rig.animation_data_create()
        act = bpy.data.actions.new(nm); rig.animation_data.action = act
        for f, pose in keys:
            for bn, v in pose.items():
                if bn == "_hips":
                    pb = rig.pose.bones["hips"]; pb.location = v; pb.keyframe_insert("location", frame=f); continue
                pb = rig.pose.bones[bn]; pb.rotation_mode = "XYZ"
                pb.rotation_euler = tuple(math.radians(a) for a in v)
                pb.keyframe_insert("rotation_euler", frame=f)
        act.use_fake_user = True
        tr = rig.animation_data.nla_tracks.new(); tr.name = nm
        tr.strips.new(nm, 1, act)
        rig.animation_data.action = None

    def walk_pose(t, amp, lean=0, knee=1.0, arms=True):
        s = math.sin(t)
        return {**zero,
                "thigh.L": (s * amp, 0, 0), "thigh.R": (-s * amp, 0, 0),
                "shin.L": (-max(0, -math.sin(t + .9)) * amp * 1.3 * knee, 0, 0), "shin.R": (-max(0, math.sin(t + .9)) * amp * 1.3 * knee, 0, 0),
                "upperarm.L": (-s * amp * .8 if arms else 0, 0, 0), "upperarm.R": (s * amp * .8 if arms else 0, 0, 0),
                "forearm.L": (abs(s) * -20 - 15, 0, 0), "forearm.R": (abs(s) * -20 - 15, 0, 0),
                "spine": (lean, math.sin(t) * 4, 0), "head": (-lean * .6, 0, 0), "hips": (0, -math.sin(t) * 3, 0),
                "_hips": (0, 0, abs(math.cos(t)) * .03)}

    def br(f, n=48):
        return math.sin((f - 1) / n * 2 * math.pi)
    action("Idle", [(f, {**zero, "spine": (br(f) * 1.5, 0, 0), "head": (-br(f) * 1.5, br(f) * 2, 0), "upperarm.L": (0, 0, -6 - br(f)),
                         "upperarm.R": (0, 0, 6 + br(f)), "forearm.L": (-8, 0, 0), "forearm.R": (-8, 0, 0), "_hips": (0, 0, 0)}) for f in (1, 25, 49)])
    action("Walk", [(1 + i * 3, walk_pose(i / 8 * 2 * math.pi, 32)) for i in range(9)])
    action("Run", [(1 + i * 2, walk_pose(i / 8 * 2 * math.pi, 55, lean=12, knee=1.4)) for i in range(9)])
    drive = {**zero, "thigh.L": (85, 0, 0), "thigh.R": (85, 0, 0), "shin.L": (-80, 0, 0), "shin.R": (-80, 0, 0),
             "upperarm.L": (55, 0, 0), "upperarm.R": (55, 0, 0), "forearm.L": (-25, 0, 0), "forearm.R": (-25, 0, 0), "_hips": (0, 0, 0)}
    action("Drive", [(1, drive), (2, drive)])
    action("Talk", [(f, {**zero, "upperarm.R": (0, 0, 40 + 25 * math.sin(f / 48 * 4 * math.pi)), "forearm.R": (-60, 0, 0),
                         "head": (math.sin(f / 48 * 6 * math.pi) * 5, 0, 0), "upperarm.L": (0, 0, -6), "forearm.L": (-8, 0, 0), "_hips": (0, 0, 0)})
                    for f in (1, 13, 25, 37, 49)])
    action("Phone", [(f, {**zero, "upperarm.R": (-20, 0, 35), "forearm.R": (-140, 0, 0), "upperarm.L": (0, 0, -6), "forearm.L": (-8, 0, 0),
                          "head": (br(f) * 4, 8, 0), "_hips": (0, 0, 0)}) for f in (1, 25, 49)])
    action("Type", [(f, {**zero, "upperarm.L": (-35, 0, -8), "upperarm.R": (-35, 0, 8), "forearm.L": (-55 + 8 * math.sin(f * 1.7), 0, 0),
                         "forearm.R": (-55 + 8 * math.cos(f * 1.9), 0, 0), "head": (12, 0, 0), "_hips": (0, 0, 0)}) for f in range(1, 26, 3)])
    action("Crouch", [(f, {**zero, "thigh.L": (95, 0, 0), "thigh.R": (60, 0, 0), "shin.L": (-120, 0, 0), "shin.R": (-100, 0, 0),
                           "spine": (25, 0, 0), "upperarm.L": (-60 + 15 * math.sin(f), 0, 0), "upperarm.R": (-55 + 15 * math.cos(f * 1.3), 0, 0),
                           "forearm.L": (-30, 0, 0), "forearm.R": (-40, 0, 0), "_hips": (0, .15, -.42)}) for f in range(1, 26, 4)])
    action("Carry", [(1 + i * 3, {**walk_pose(i / 8 * 2 * math.pi, 28, arms=False), "upperarm.L": (-55, 0, -5), "upperarm.R": (-55, 0, 5),
                                  "forearm.L": (-45, 0, 0), "forearm.R": (-45, 0, 0)}) for i in range(9)])
    action("Cheer", [(f, {**zero, "upperarm.L": (0, 0, -150 + 15 * math.sin(f / 4)), "upperarm.R": (0, 0, 150 - 15 * math.sin(f / 4)),
                          "head": (-10, 0, 0), "_hips": (0, 0, abs(math.sin(f / 6)) * .08)}) for f in range(1, 26, 3)])

    path = os.path.join(PEOPLE, name)
    bpy.ops.export_scene.gltf(filepath=path + ".glb", export_format="GLB", export_yup=True, export_animations=True,
                              export_animation_mode="NLA_TRACKS", export_skins=True, export_apply=False)
    bpy.ops.wm.save_as_mainfile(filepath=path + ".blend")
    print(name, os.path.getsize(path + ".glb") // 1024, "KB")


for n in (sys.argv[1:] if len(sys.argv) > 1 else SPECS):
    build(n)
