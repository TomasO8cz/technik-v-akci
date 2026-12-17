"""Ukázková cut scéna pro Technik v akci v2: průlet nad Brnem-Slatinou -> technik na ulici.

Spuštění:  venv/bin/python render_cutscene.py            (celý render, 240 snímků, 1280x720)
           venv/bin/python render_cutscene.py preview 1 120 230   (jen vybrané snímky do out/cs_prev_*.png)
Výstup:    out/cutscene/####.png
"""
import bpy, math, json, os, sys, time
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
FPS, FRAMES = 24, 240

bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, "slatina.blend"))
sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE"
sc.render.resolution_x, sc.render.resolution_y = 1280, 720
sc.render.fps = FPS
sc.frame_start, sc.frame_end = 1, FRAMES
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Punchy"
sc.eevee.taa_render_samples = 16
sc.eevee.use_shadows = True

# ---- obloha a slunce (zlatá hodinka)
w = bpy.data.worlds.new("sky"); sc.world = w; w.use_nodes = True
nt = w.node_tree
sky = nt.nodes.new("ShaderNodeTexSky")
try:
    sky.sky_type = "NISHITA"; sky.sun_elevation = math.radians(9); sky.sun_rotation = math.radians(250)
except Exception:
    pass
nt.links.new(sky.outputs["Color"], nt.nodes["Background"].inputs["Color"])
nt.nodes["Background"].inputs["Strength"].default_value = 0.28
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 6.5; sun.data.color = (1.0, 0.78, 0.55); sun.data.angle = math.radians(2)
sun.rotation_euler = (math.radians(78), 0, math.radians(250 - 180))
sc.collection.objects.link(sun)

# ---- velká zem kolem mapy (ať není vidět okraj) 
bpy.ops.mesh.primitive_plane_add(size=4000, location=(0, 0, -0.05))
g = bpy.context.active_object
gm = bpy.data.materials.new("far_ground"); gm.use_nodes = True
gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.19, 0.33, 0.12, 1)
gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1
g.data.materials.append(gm)

# ---- postava a auto z vlastních .blend souborů
def append(blend, names):
    with bpy.data.libraries.load(os.path.join(OUT, blend)) as (src, dst):
        dst.objects = [n for n in src.objects if n in names or any(n.startswith(p) for p in names)]
    obs = []
    for o in dst.objects:
        sc.collection.objects.link(o); obs.append(o)
    return obs

append("technik.blend", ["technik", "technik_mesh"])
append("car.blend", ["car", "wheel_"])
rig = bpy.data.objects["technik"]; carob = bpy.data.objects["car"]

# ---- kde: ulice Zemanova u Jihomoravského náměstí (z dat mapy)
M = json.load(open(os.path.join(OUT, "slatina.json")))
best = None
for r in M["roads"]:
    if r["name"] != "Zemanova":
        continue
    for (ax, az), (bx, bz) in zip(r["pts"], r["pts"][1:]):
        L = math.hypot(bx - ax, bz - az)
        if L > 25 and (best is None or math.hypot(ax, az) < math.hypot(*best[0])):
            best = ((ax, az), (bx, bz), L)
(ax, az), (bx, bz), L = best
# souřadnice hry (x, z) -> Blender (x, -z)
A = Vector((ax, -az, 0)); Bv = Vector((bx, -bz, 0)); d = (Bv - A).normalized()
side = Vector((-d.y, d.x, 0))
start = A + d * 4 + side * 1.6          # chodník vedle silnice
walk_len = 1.45 * FRAMES / FPS * 0.55   # jde jen v druhé polovině záběru
yaw = math.atan2(d.y, d.x) + math.pi / 2 - math.pi   # postava v Blenderu kouká do -Y

rig.location = start; rig.rotation_euler = (0, 0, yaw + math.pi)
rig.keyframe_insert("location", frame=1)
rig.location = start
rig.keyframe_insert("location", frame=100)
rig.location = start + d * walk_len
rig.keyframe_insert("location", frame=FRAMES)
for tr in rig.animation_data.nla_tracks:
    tr.mute = tr.name not in ("Idle", "Walk")
    for st in tr.strips:
        if tr.name == "Idle":
            st.frame_start = 1; st.repeat = 2.0
        if tr.name == "Walk":
            st.frame_start = 100; st.repeat = (FRAMES - 100) / 24 + 1
# Walk má přednost od snímku 100 (vyšší stopa vyhrává), Idle jen do 100
for tr in rig.animation_data.nla_tracks:
    if tr.name == "Idle":
        for st in tr.strips:
            st.frame_end = 100

carob.location = A + d * 13 + side * 4.2; carob.rotation_euler = (0, 0, math.atan2(d.y, d.x) - math.pi / 2)

# ---- kamera: vysoký průlet -> nízký záběr před technikem
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.lens = 28; cam.data.clip_end = 3000
tgt = bpy.data.objects.new("tgt", None); sc.collection.objects.link(tgt)
tc = cam.constraints.new("TRACK_TO"); tc.target = tgt; tc.track_axis = "TRACK_NEGATIVE_Z"; tc.up_axis = "UP_Y"

def key(f, cpos, tpos, lens):
    cam.location = cpos; cam.keyframe_insert("location", frame=f)
    tgt.location = tpos; tgt.keyframe_insert("location", frame=f)
    cam.data.lens = lens; cam.data.keyframe_insert("lens", frame=f)

head = Vector((0, 0, 1.5))
key(1, start - d * 160 + side * 120 + Vector((0, 0, 140)), Vector((0, 0, 0)), 24)
key(80, start - d * 70 + side * 60 + Vector((0, 0, 55)), start + d * 20, 26)
key(150, start + d * 14 + side * -3 + Vector((0, 0, 4)), start + head, 32)
key(FRAMES, start + d * (walk_len + 5.5) + side * -1.2 + Vector((0, 0, 1.9)), start + d * walk_len + head, 40)
for fc in cam.animation_data.action.fcurves if hasattr(cam.animation_data.action, "fcurves") else []:
    for kp in fc.keyframe_points:
        kp.interpolation = "BEZIER"

sc.render.image_settings.file_format = "PNG"
if len(sys.argv) > 1 and sys.argv[1] == "preview":
    for f in map(int, sys.argv[2:]):
        sc.frame_set(f); sc.render.filepath = os.path.join(OUT, f"cs_prev_{f:03d}.png")
        t = time.time(); bpy.ops.render.render(write_still=True); print("FRAME", f, round(time.time() - t, 1), "s")
else:
    os.makedirs(os.path.join(OUT, "cutscene"), exist_ok=True)
    sc.render.filepath = os.path.join(OUT, "cutscene", "")
    t = time.time(); bpy.ops.render.render(animation=True); print("DONE", round(time.time() - t), "s")
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "cutscene.blend"))
