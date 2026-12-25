"""Převod sítí do Blenderu a uložení FBX (cm) a glTF (m), náhledy."""
import math

import bpy
import numpy as np
from mathutils import Vector

# název: (sRGB barva, drsnost, kov, svítivost, neprůhlednost)
MATERIALY = {
    "lak": ("#a9adb2", 0.28, 0.45, 0.0, 1.0),
    "sklo": ("#3d4c55", 0.04, 0.0, 0.0, 0.38),
    "sklo_dalka": ("#232c33", 0.08, 0.2, 0.0, 1.0),
    "plast": ("#19191b", 0.55, 0.0, 0.0, 1.0),
    "pryz": ("#121212", 0.90, 0.0, 0.0, 1.0),
    "disk": ("#b4b8bd", 0.30, 0.85, 0.0, 1.0),
    "brzda": ("#5a5b5e", 0.45, 0.8, 0.0, 1.0),
    "chrom": ("#d6d8db", 0.15, 1.0, 0.0, 1.0),
    "svetlo_predni": ("#eef3fa", 0.08, 0.3, 0.3, 1.0),
    "svetlo_kryt": ("#9fabb8", 0.06, 0.85, 0.0, 1.0),
    "svetlo_zadni": ("#8f0b08", 0.12, 0.0, 0.25, 1.0),
    "blinkr": ("#e07a10", 0.15, 0.0, 0.0, 1.0),
    "interier": ("#2a2b2e", 0.80, 0.0, 0.0, 1.0),
    "sedadlo": ("#3b3e46", 0.92, 0.0, 0.0, 1.0),
    "spz": ("#f1f1ec", 0.35, 0.0, 0.0, 1.0),
    "spz_modra": ("#123c9c", 0.35, 0.0, 0.0, 1.0),
    "tma": ("#060606", 0.95, 0.0, 0.0, 1.0),
    "strop": ("#8f918e", 0.92, 0.0, 0.0, 1.0),
    "obrazovka": ("#14324d", 0.12, 0.0, 0.6, 1.0),
    "ocel": ("#2b2d31", 0.55, 0.6, 0.0, 1.0),
    "hlinik": ("#b7bbc0", 0.38, 0.85, 0.0, 1.0),
    "plachta": ("#1f4a85", 0.55, 0.0, 0.0, 1.0),
    "korba": ("#c98d17", 0.45, 0.3, 0.0, 1.0),
    "korba_skrin": ("#e6e7e3", 0.42, 0.1, 0.0, 1.0),
}


def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c]


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"


def material(n, barva=None):
    jmeno = n if barva is None else f"{n}_{barva}"
    m = bpy.data.materials.get(jmeno)
    if m:
        return m
    hexc, rough, metal, emit, alfa = MATERIALY[n]
    hexc = barva or hexc
    m = bpy.data.materials.new(jmeno)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    c = (*lin(hexc), 1)
    b.inputs["Base Color"].default_value = c
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = c
        b.inputs["Emission Strength"].default_value = emit
    if alfa < 1:
        b.inputs["Alpha"].default_value = alfa
        m.surface_render_method = "BLENDED"
    m.diffuse_color = (*c[:3], alfa)
    return m


def objekt(M, name, meritko=1.0, barva_laku=None):
    """Mesh (metry) -> objekt Blenderu s vrcholy vynásobenými `meritko`."""
    V = np.asarray(M.v, float) * meritko
    N = np.asarray(M.n, float)
    F = np.asarray(M.f)
    key = np.round(V / meritko, 4)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    F2 = inv[F]
    ok = (F2[:, 0] != F2[:, 1]) & (F2[:, 1] != F2[:, 2]) & (F2[:, 0] != F2[:, 2])
    # stejná trojice vrcholů dvakrát by Blender zahodil
    _, uniq = np.unique(np.sort(F2, 1), axis=0, return_index=True)
    jen = np.zeros(len(F2), bool)
    jen[uniq] = True
    ok &= jen
    F2, Fo = F2[ok], F[ok]
    mats = [m for m, k in zip(M.m, ok) if k]
    order = [m for m in MATERIALY if m in set(mats)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(V[first].tolist(), [], F2.tolist())
    for m in order:
        me.materials.append(material(m, barva_laku if m == "lak" else None))
    idx = {m: i for i, m in enumerate(order)}
    if len(me.polygons) != len(F2):
        raise RuntimeError("ztracené plochy " + name)
    me.polygons.foreach_set("material_index", [idx[m] for m in mats])
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    uv = me.uv_layers.new(name="UVMap")
    co = (V[first] / meritko)[F2]
    fn = np.abs(np.cross(co[:, 1] - co[:, 0], co[:, 2] - co[:, 0]))
    pick = np.array([(1, 2), (0, 2), (0, 1)])[fn.argmax(1)]
    u = np.take_along_axis(co, pick[:, None, None, 0].repeat(3, 1), 2)[..., 0]
    w = np.take_along_axis(co, pick[:, None, None, 1].repeat(3, 1), 2)[..., 0]
    uv.data.foreach_set("uv", np.stack([u, w], -1).reshape(-1))
    me.update()
    nn = N[Fo].reshape(-1, 3)
    nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9)
    me.normals_split_custom_set(nn.tolist())
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def fbx(ob, path):
    bpy.context.scene.unit_settings.scale_length = 0.01
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(
        filepath=path, use_selection=True, object_types={"MESH"}, axis_forward="Y", axis_up="Z",
        global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE", bake_space_transform=False,
        mesh_smooth_type="EDGE", use_mesh_modifiers=False, use_tspace=False, bake_anim=False, add_leaf_bones=False,
        path_mode="STRIP", embed_textures=False)
    bpy.context.scene.unit_settings.scale_length = 1.0


def glb(obs, path):
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True,
                              export_apply=False, export_animations=False, export_texcoords=False)


def prazdny(name, rodic=None):
    o = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(o)
    o.parent = rodic
    return o


def studio(samples=16, res=(800, 500)):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
    sc.cycles.transparent_max_bounces = 12
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    cr = nt.nodes.new("ShaderNodeValToRGB")
    mm = nt.nodes.new("ShaderNodeMapRange")
    mm.inputs[1].default_value = -1
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs[2], mm.inputs[0])
    nt.links.new(mm.outputs[0], cr.inputs[0])
    nt.links.new(cr.outputs[0], bg.inputs[0])
    e = cr.color_ramp.elements
    e[0].position, e[0].color = 0.49, (.25, .26, .27, 1)
    e[1].position, e[1].color = 0.9, (.16, .33, .72, 1)
    m = cr.color_ramp.elements.new(0.505)
    m.color = (.80, .88, .98, 1)
    bg.inputs[1].default_value = .8
    s = bpy.data.lights.new("s", "SUN")
    s.energy = 2.4
    s.angle = .1
    so = bpy.data.objects.new("s", s)
    so.rotation_euler = (math.radians(46), math.radians(14), math.radians(40))
    sc.collection.objects.link(so)
    me = bpy.data.meshes.new("zem")
    S = 80
    me.from_pydata([(-S, -S, 0), (S, -S, 0), (S, S, 0), (-S, S, 0)], [], [(0, 1, 2, 3)])
    g = bpy.data.objects.new("zem", me)
    sc.collection.objects.link(g)
    mt = bpy.data.materials.new("zem")
    mt.use_nodes = True
    b = mt.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (.24, .24, .245, 1)
    b.inputs["Roughness"].default_value = .9
    me.materials.append(mt)


def zaber(path, loc, cil, lens=60, res=None):
    sc = bpy.context.scene
    c = bpy.data.cameras.new("c")
    o = bpy.data.objects.new("c", c)
    sc.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(cil) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    c.lens = lens
    if res:
        sc.render.resolution_x, sc.render.resolution_y = res
    sc.camera = o
    sc.render.filepath = path
    sc.render.image_settings.file_format = "JPEG" if path.endswith(".jpg") else "PNG"
    sc.render.image_settings.quality = 88
    bpy.ops.render.render(write_still=True)
