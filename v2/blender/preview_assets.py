import bpy, math, mathutils, sys
def setup(cam_loc, target, lens=50, res=(640,640)):
    sc = bpy.context.scene; sc.render.engine = "BLENDER_EEVEE"
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = res
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.62, 0.75, 0.92, 1)
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun","SUN")); sun.data.energy = 3; sun.rotation_euler=(math.radians(45),0,math.radians(-30)); sc.collection.objects.link(sun)
    bpy.ops.mesh.primitive_plane_add(size=20); 
    g = bpy.context.active_object; m = bpy.data.materials.new("g"); m.use_nodes=True; m.node_tree.nodes["Principled BSDF"].inputs[0].default_value=(.5,.6,.45,1); g.data.materials.append(m)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
    cam.location = cam_loc; cam.rotation_euler = (mathutils.Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler(); cam.data.lens = lens
for name, frames, cam, tgt, lens in (("technik", [(1,"Idle"),(7,"Walk")], (1.6,-3.6,1.7), (0,0,1.05), 50), ("car", [(1,None)], (5.5,6.5,3.2), (0,0,.7), 40)):
    for f, act in frames:
        bpy.ops.wm.open_mainfile(filepath=f"out/{name}.blend")
        setup(cam, tgt, lens)
        if act:
            rig = bpy.data.objects["technik"]
            for tr in rig.animation_data.nla_tracks: tr.mute = tr.name != act
        bpy.context.scene.frame_set(f)
        bpy.context.scene.render.filepath = f"out/prev_{name}_{act or 'x'}.png"
        bpy.ops.render.render(write_still=True)
