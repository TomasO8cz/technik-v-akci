"""Náhled náhodných lidí vedle sebe: blender -b -P lide_nahled.py -- <výstup.png> <šířka> <výška> <vzorky> <azimut> <id:animace:snímek[:vlasy:vrch:spodek:doplněk]> … (barvy hex)"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
import anim_data
a = sys.argv[sys.argv.index("--") + 1:]; out, W, H, N, az = a[0], int(a[1]), int(a[2]), int(a[3]), float(a[4]); L = a[5:]; bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
hx = lambda h: tuple((int(h[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4)) + (1,)
def mat(barvy):
    m = bpy.data.materials.new("n"); m.use_nodes = True; nt = m.node_tree; p = nt.nodes["Principled BSDF"]; p.inputs["Roughness"].default_value = .8; t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(os.path.join(OUT, "textury", "T_Lide_BC.jpg"), check_existing=True); at = nt.nodes.new("ShaderNodeVertexColor"); at.layer_name = "Oblast"; s = nt.nodes.new("ShaderNodeSeparateColor"); K = nt.links.new; K(at.outputs[0], s.inputs[0]); c = t.outputs[0]
    for v, b in zip([s.outputs[0], s.outputs[1], s.outputs[2], at.outputs[1]], barvy): x = nt.nodes.new("ShaderNodeMix"); x.data_type = "RGBA"; x.blend_type = "MULTIPLY"; K(v, x.inputs[0]); K(c, x.inputs[6]); x.inputs[7].default_value = tuple(min(q / .52, 4) for q in hx(b)[:3]) + (1,); x.clamp_result = False; c = x.outputs[2]
    K(c, p.inputs["Base Color"]); return m
n = len(L); roz = .95
for i, it in enumerate(L):
    q = it.split(":"); f = os.path.join(WORK, "lide_" + q[0] + ".blend")
    with bpy.data.libraries.load(f) as (src, dst): dst.objects = list(src.objects)
    rig = next(o for o in dst.objects if o.type == "ARMATURE"); me = next(o for o in dst.objects if o.type == "MESH")
    for o in dst.objects: sc.collection.objects.link(o)
    b = q[3:] if len(q) > 3 else ["5a3d28", "7a2f35", "39465e", "c9b38a"]; me.data.materials.clear(); me.data.materials.append(mat(b))
    if q[1] != "-":
        for x in bpy.data.objects:
            if x.name == "Armature" and x is not rig: x.name = "stara"
        rig.name = "Armature"; anim_data.apply(rig, q[1])
        sc.frame_set(int(q[2])); M = {p.name: p.matrix_basis.copy() for p in rig.pose.bones}; rig.animation_data_clear()
        for p in rig.pose.bones: p.matrix_basis = M[p.name]
    rig.location.x = (i - (n - 1) / 2) * roz; rig.name = f"r{i}"
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = N; sc.cycles.use_denoising = True; sc.render.resolution_x, sc.render.resolution_y = W, H; sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.62, .68, .76, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .8
R = Matrix.Rotation(math.radians(az), 3, "Z"); d = bpy.data.lights.new("s", "SUN"); d.energy = 2.4; d.angle = .1; o = bpy.data.objects.new("s", d); sc.collection.objects.link(o); o.rotation_euler = (R @ Vector((.5, .75, -1))).to_track_quat("-Z", "Y").to_euler()
bpy.ops.mesh.primitive_plane_add(size=80); g = bpy.context.object; g.data.materials.append(material("zem", color=(.42, .45, .50), rough=.9))
c = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(c); sc.camera = c; hl = os.environ.get("HLAVA"); tg = Vector((0, 0, 1.55 if hl else .93)); c.data.type = "ORTHO"; c.data.ortho_scale = max((n * roz if not hl else n * roz), (.5 if hl else 2.05) * W / H); 
if hl: c.data.ortho_scale = .55 * W / H
for i in range(n):
    if az: bpy.data.objects[f"r{i}"].rotation_euler.z = math.radians(-az)
c.location = tg + Vector((0, -8, 1.2 if not hl else .3)); c.rotation_euler = (tg - c.location).to_track_quat("-Z", "Y").to_euler()
if hl:
    for i in range(n): bpy.data.objects[f"r{i}"].location.x = (i - (n - 1) / 2) * .42
    c.data.ortho_scale = n * .42 + .05
sc.render.filepath = out; bpy.ops.render.render(write_still=True); print("HOTOVO", out)
