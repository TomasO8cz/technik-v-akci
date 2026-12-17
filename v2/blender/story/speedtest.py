import bpy, math, os, sys, time
from mathutils import Vector
OUT="/home/user/blender/out"
bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT,"slatina.blend"))
sc=bpy.context.scene
sc.render.engine="BLENDER_EEVEE"
sc.view_settings.view_transform="AgX"; sc.view_settings.look="AgX - Punchy"
w=bpy.data.worlds.new("sky"); sc.world=w; w.use_nodes=True
nt=w.node_tree; sky=nt.nodes.new("ShaderNodeTexSky")
try: sky.sky_type="NISHITA"; sky.sun_elevation=math.radians(25); sky.sun_rotation=math.radians(250)
except Exception as e: print(e)
nt.links.new(sky.outputs["Color"], nt.nodes["Background"].inputs["Color"]); nt.nodes["Background"].inputs["Strength"].default_value=0.3
sun=bpy.data.objects.new("sun",bpy.data.lights.new("sun","SUN")); sun.data.energy=4; sun.rotation_euler=(math.radians(60),0,math.radians(70)); sc.collection.objects.link(sun)
def append(name):
    with bpy.data.libraries.load(f"{OUT}/people/{name}.blend") as (s,d): d.objects=[n for n in s.objects]
    for o in d.objects: sc.collection.objects.link(o)
    return bpy.data.objects[name]
D=(-163.25,-63.0); n=(0.6414,-0.7672)
P=Vector((D[0]+n[0]*4, -(D[1]+n[1]*4),0))
t=append("technik"); t.location=P+Vector((-1,0,0)); p=append("petr"); p.location=P+Vector((1.2,0.3,0))
cam=bpy.data.objects.new("cam",bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera=cam
cam.location=P+Vector((n[0]*7, -n[1]*7, 2.2)); 
d=(P+Vector((0,0,1.4))-cam.location); cam.rotation_euler=d.to_track_quat('-Z','Y').to_euler(); cam.data.lens=30
for res,smp in [((960,540),8),((1280,720),16),((960,540),4)]:
    sc.render.resolution_x,sc.render.resolution_y=res; sc.eevee.taa_render_samples=smp
    sc.render.filepath=f"/home/user/blender/story/st_{res[0]}_{smp}.png"
    for k in range(2):
        t0=time.time(); bpy.ops.render.render(write_still=True); print("TIME",res,smp,round(time.time()-t0,2))
