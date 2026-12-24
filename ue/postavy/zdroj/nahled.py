"""Náhled postavy (Cycles). blender -b -P nahled.py -- <id> <výstup.png> [pohled] [šířka výška vzorky] [animace|- snímek] [alfa]
Náhled do obchodu: nahled.py -- <id> ../nahledy/<id>.png front 768 1024 48 - alfa"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
a = sys.argv[sys.argv.index("--") + 1:]
pid, out = a[0], a[1]; view = a[2] if len(a) > 2 else "front"; W, H, N = (int(x) for x in (a[3:6] if len(a) > 5 else (640, 900, 24)))
bpy.ops.wm.open_mainfile(filepath=os.path.join(WORK, pid + ".blend"))
meta = json.load(open(os.path.join(WORK, pid + ".json"))); TEX = os.path.join(OUT, "textury")
# normály (DirectX) jen pro náhled
for m in meta["materialy"]:
    if m["n"]:
        mt = bpy.data.materials[m["slot"]]; nt = mt.node_tree; p = nt.nodes["Principled BSDF"]
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(os.path.join(TEX, m["n"])); t.image.colorspace_settings.name = "Non-Color"
        s = nt.nodes.new("ShaderNodeSeparateColor"); c = nt.nodes.new("ShaderNodeCombineColor"); i = nt.nodes.new("ShaderNodeMath"); i.operation = "SUBTRACT"; i.inputs[0].default_value = 1
        n = nt.nodes.new("ShaderNodeNormalMap"); L = nt.links.new
        L(t.outputs[0], s.inputs[0]); L(s.outputs[0], c.inputs[0]); L(s.outputs[1], i.inputs[1]); L(i.outputs[0], c.inputs[1]); L(s.outputs[2], c.inputs[2]); L(c.outputs[0], n.inputs["Color"]); L(n.outputs[0], p.inputs["Normal"])
rig = bpy.data.objects["Armature"]; sc = bpy.context.scene
if any(x.startswith("seq=") for x in a):
    pass
elif len(a) > 6 and a[6] not in ("-", "alfa"):
    import anim_data
    anim_data.apply(rig, a[6]); sc.frame_set(int(a[7]) if len(a) > 7 and a[7].isdigit() else 1)
elif view != "apose":
    import anim_data
    if os.path.exists(anim_data.path("Idle")):
        anim_data.apply(rig, "Idle"); sc.frame_set(10)
sc.render.engine = "CYCLES"; sc.cycles.samples = N; sc.cycles.use_denoising = True; sc.render.resolution_x, sc.render.resolution_y = W, H
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"; sc.render.film_transparent = "alfa" in a
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.55, .62, .72, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .42
def light(loc, e, size, col=(1, 1, 1)):
    d = bpy.data.lights.new("l", "AREA"); d.energy = e; d.size = size; d.color = col; o = bpy.data.objects.new("l", d); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector((0, 0, 1.1)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
az = {"front": -18, "apose": 0, "side": 75, "back": 165, "head": -22, "headside": 60}.get(view, -18)
R = Matrix.Rotation(math.radians(az), 3, "Z")
light(R @ Vector((-1.6, -2.4, 2.9)), 120, 1.6, (1, .95, .88)); light(R @ Vector((2.4, -1.4, 1.6)), 42, 2., (.85, .92, 1)); light(R @ Vector((1.2, 2.4, 2.6)), 140, 1.2)
if "alfa" not in a:
    bpy.ops.mesh.primitive_plane_add(size=30); g = bpy.context.object; mt = material("zem", color=(.42, .47, .54), rough=.9); g.data.materials.append(mt)
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam
hd = view.startswith("head"); tgt = Vector((0, 0, 1.62 if hd else .93)); dist = 1.35 if hd else 4.6; cam.data.lens = 70
cam.location = tgt + R @ Vector((0, -dist, .06 if hd else .35)); cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
if hd: cam.data.lens = 75
elif "alfa" in a: cam.data.lens = 78                                 # náhled do obchodu: postava přes celou výšku
sc.cycles.device = "CPU"
def cam_to(v):
    az = {"front": -18, "apose": 0, "side": 75, "back": 165, "head": -22, "headside": 60}.get(v, -18); R = Matrix.Rotation(math.radians(az), 3, "Z")
    hd = v.startswith("head"); tg = Vector((0, 0, 1.62 if hd else .93)); cam.location = tg + R @ Vector((0, -(1.35 if hd else 4.6), .06 if hd else .35)); cam.rotation_euler = (tg - cam.location).to_track_quat("-Z", "Y").to_euler(); cam.data.lens = 75 if hd else 70
seq = [x[4:] for x in a if x.startswith("seq=")]
if seq:                                             # seq=Walk:5:side,Run:9:front → jeden obrázek vedle sebe
    from PIL import Image
    import anim_data
    ims = []
    for i, it in enumerate(seq[0].split(",")):
        n, f, v = it.split(":"); 
        if n == "-":
            rig.animation_data_clear()
            for pb in rig.pose.bones: pb.matrix_basis = Matrix()
        else: anim_data.apply(rig, n); sc.frame_set(int(f))
        cam_to(v); p = out + f".{i}.png"; sc.render.filepath = p; bpy.ops.render.render(write_still=True); ims.append(Image.open(p).convert("RGB")); os.remove(p)
    c = min(len(ims), 7); o = Image.new("RGB", (W * c, H * ((len(ims) + c - 1) // c)))
    for i, m in enumerate(ims): o.paste(m, (i % c * W, i // c * H))
    o.save(out)
else:
    sc.render.filepath = out; bpy.ops.render.render(write_still=True)
