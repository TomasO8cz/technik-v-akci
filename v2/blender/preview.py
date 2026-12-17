import bpy, sys, math, os, time
bpy.ops.wm.open_mainfile(filepath="out/slatina.blend")
sc = bpy.context.scene
engine = sys.argv[sys.argv.index("--")+1] if "--" in sys.argv else "BLENDER_EEVEE"
sc.render.engine = engine
sc.render.resolution_x, sc.render.resolution_y = 960, 540
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.72, 0.95, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 0.9
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sun.data.energy = 3.5
sun.rotation_euler = (math.radians(50), 0, math.radians(35)); sc.collection.objects.link(sun)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.location = (-260, -300, 220); 
import mathutils
d = mathutils.Vector((20, 40, 0)) - cam.location; cam.rotation_euler = d.to_track_quat('-Z','Y').to_euler()
cam.data.lens = 30; cam.data.clip_end = 3000
if engine == "CYCLES":
    sc.cycles.samples = 16; sc.cycles.use_denoising = True; sc.cycles.device = "CPU"
sc.render.filepath = f"out/preview_{engine}.png"
t=time.time(); bpy.ops.render.render(write_still=True); print("RENDER", engine, round(time.time()-t,1), "s")
