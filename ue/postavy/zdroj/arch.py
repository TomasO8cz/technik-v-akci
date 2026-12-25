"""Kontrolní arch animací na jedné postavě. blender -b -P arch.py -- <id> <výstup.png> <jméno[:pohled[:výška středu]]>… (4 snímky na animaci, 3 animace v řádku)"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
import anim_data, tempfile, pomucky, tvorba
from PIL import Image, ImageDraw
a = sys.argv[sys.argv.index("--") + 1:]; pid, out, jm = a[0], a[1], a[2:]; W, H, NF = 190, 250, 4
bpy.ops.wm.open_mainfile(filepath=os.path.join(WORK, pid + ".blend")); rig = bpy.data.objects["Armature"]; sc = bpy.context.scene
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 4; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 2; sc.render.resolution_x, sc.render.resolution_y = W, H; sc.render.use_persistent_data = True
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.62, .68, .78, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .8
d = bpy.data.lights.new("l", "SUN"); d.energy = 2.6; d.angle = .2; l = bpy.data.objects.new("l", d); sc.collection.objects.link(l); l.rotation_euler = (.75, .2, -.5)
bpy.ops.mesh.primitive_plane_add(size=30); g = bpy.context.object; g.data.materials.append(material("zem", color=(.42, .47, .54), rough=.9))
VECI = {o.name[3:]: o for o in pomucky.udelej()}; RT = {b.name: b.matrix_local.inverted() for b in rig.data.bones}
def pripni(n):
    """Věci do rukou: rodič kost ruky, místní transformace = inverze klidové polohy."""
    ma = dict(tvorba.VEC.get(n, ())); ma.update({"Zebrik": None} if n.startswith("Ladder") else {})
    for k, o in VECI.items():
        o.hide_render = k not in ma
        if ma.get(k): b = "hand_" + ma[k]; o.matrix_world = rig.matrix_world @ rig.pose.bones[b].matrix @ RT[b]
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.lens = 62
def cam_to(az, vys=None):                                                       # s výškou středu: detail rukou
    R = Matrix.Rotation(math.radians(az), 3, "Z"); tg = Vector((0, -.15, float(vys))) if vys else Vector((0, 0, .98)); cam.location = tg + R @ Vector((0, -2.3 if vys else -5, .35 if vys else .4)); cam.rotation_euler = (tg - cam.location).to_track_quat("-Z", "Y").to_euler()
o = Image.new("RGB", (W * NF * 3 + 20, H * ((len(jm) + 2) // 3)), (20, 24, 32)); dr = ImageDraw.Draw(o); tmp = os.path.join(tempfile.mkdtemp(), "x.png")
for i, q in enumerate(jm):
    n, v, z = (q.split(":") + ["", ""])[:3]; act, F = anim_data.apply(rig, n); cam_to(float(v or -25), z); x0, y0 = i % 3 * (W * NF + 10), i // 3 * H
    for k in range(NF):
        sc.frame_set(1 + int(round((F - 1) * (k + .35) / NF))); pripni(n); sc.render.filepath = tmp; bpy.ops.render.render(write_still=True); o.paste(Image.open(tmp).convert("RGB"), (x0 + k * W, y0))
    dr.text((x0 + 5, y0 + 5), n, fill=(255, 240, 60)); o.save(out)
print("HOTOVO", out)
