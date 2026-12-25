"""Převod sítí na FBX (cm, Z nahoru, předek +X), náhledy a kontrola."""
import math, os
import numpy as np
import bpy
from vozy_lib import MATERIALY


def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c]


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 0.01


def material(n):
    m = bpy.data.materials.get(n)
    if m:
        return m
    hexc, rough, metal, emit = MATERIALY[n]
    m = bpy.data.materials.new(n)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    c = (*lin(hexc), 1)
    b.inputs["Base Color"].default_value = c
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = c
        b.inputs["Emission Strength"].default_value = emit * .3
    m.diffuse_color = c
    m.roughness, m.metallic = rough, metal
    return m


def mesh_object(M, name, xc):
    """Mesh (m) -> objekt Blenderu v cm s počátkem v xc."""
    V = np.asarray(M.v, float)
    V[:, 0] -= xc
    V *= 100
    N = np.asarray(M.n, float)
    F = np.asarray(M.f)
    key = np.round(V, 2)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    F2 = inv[F]
    ok = (F2[:, 0] != F2[:, 1]) & (F2[:, 1] != F2[:, 2]) & (F2[:, 0] != F2[:, 2])
    F2, Fo = F2[ok], F[ok]
    mats = [m for m, k in zip(M.m, ok) if k]
    order = [m for m in MATERIALY if m in set(mats)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(V[first].tolist(), [], F2.tolist())
    for m in order:
        me.materials.append(material(m))
    idx = {m: i for i, m in enumerate(order)}
    me.polygons.foreach_set("material_index", [idx[m] for m in mats])
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    # UV: krabicové promítání, 1 UV = 1 m
    uv = me.uv_layers.new(name="UVMap")
    co = V[first][F2]
    fn = np.abs(np.cross(co[:, 1] - co[:, 0], co[:, 2] - co[:, 0]))
    ax = fn.argmax(1)
    pick = np.array([(1, 2), (0, 2), (0, 1)])[ax]
    u = np.take_along_axis(co, pick[:, None, None, 0].repeat(3, 1), 2)[..., 0]
    w = np.take_along_axis(co, pick[:, None, None, 1].repeat(3, 1), 2)[..., 0]
    uv.data.foreach_set("uv", (np.stack([u, w], -1) / 100).reshape(-1))
    me.update()
    nn = N[Fo].reshape(-1, 3)
    nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9)
    if len(me.polygons) != len(F2):
        raise RuntimeError("ztracené plochy " + name)
    me.normals_split_custom_set(nn.tolist())
    me.validate(clean_customdata=False)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def save_fbx(ob, path):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(
        filepath=path, use_selection=True, object_types={"MESH"}, axis_forward="Y", axis_up="Z",
        global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE", bake_space_transform=False,
        mesh_smooth_type="EDGE", use_mesh_modifiers=False, use_tspace=False, bake_anim=False, add_leaf_bones=False,
        path_mode="STRIP", embed_textures=False)


def studio(samples=24, res=(1600, 700)):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("w"); sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ"); cr = nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0]); mm = nt.nodes.new('ShaderNodeMapRange'); mm.inputs[1].default_value = -1; nt.links.new(sep.outputs[2], mm.inputs[0]); nt.links.new(mm.outputs[0], cr.inputs[0]); nt.links.new(cr.outputs[0], bg.inputs[0])
    e = cr.color_ramp.elements
    e[0].position, e[0].color = 0.49, (.25, .26, .27, 1)
    e[1].position, e[1].color = 0.9, (.16, .33, .72, 1)
    m = cr.color_ramp.elements.new(0.505); m.color = (.72, .82, .95, 1)
    bg.inputs[1].default_value = .75
    L = bpy.data.lights.new("s", "SUN"); L.energy = 2.6; L.angle = .06
    lo = bpy.data.objects.new("s", L); lo.rotation_euler = (math.radians(48), math.radians(12), math.radians(35)); sc.collection.objects.link(lo)
    me = bpy.data.meshes.new("g"); S = 9000
    me.from_pydata([(-S, -S, 0), (S, -S, 0), (S, S, 0), (-S, S, 0)], [], [(0, 1, 2, 3)])
    g = bpy.data.objects.new("zem", me); sc.collection.objects.link(g)
    mt = bpy.data.materials.new("zem"); mt.use_nodes = True
    b = mt.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (.23, .23, .235, 1); b.inputs["Roughness"].default_value = .9
    me.materials.append(mt)


def shot(path, loc, target, lens=50, ortho=None, res=None):
    from mathutils import Vector
    sc = bpy.context.scene
    c = bpy.data.cameras.new("c"); o = bpy.data.objects.new("c", c); sc.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    c.lens = lens; c.clip_end = 1e5; c.clip_start = 10
    if ortho:
        c.type = "ORTHO"; c.ortho_scale = ortho
    if res:
        sc.render.resolution_x, sc.render.resolution_y = res
    sc.camera = o
    sc.render.filepath = path
    sc.render.image_settings.file_format = 'JPEG' if path.endswith('.jpg') else 'PNG'
    sc.render.image_settings.quality = 88
    bpy.ops.render.render(write_still=True)
