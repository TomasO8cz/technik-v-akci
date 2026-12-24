"""Společná knihovna pro výrobu postav do obchodu (Blender 4.2 + rozšíření MPFB 2).

Postup: MPFB vytvoří člověka a obleče ho, tahle knihovna z něj udělá jeden mesh na
společné kostře (stejná klidová póza pro všechny postavy), přidá doplňky a vyexportuje FBX pro UE.
Všechny délky v Blenderu jsou v metrech, až export převádí na centimetry.
"""
import json, math, os, re, sys
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector, Quaternion
from mathutils.bvhtree import BVHTree
from bl_ext.user_default.mpfb.services.humanservice import HumanService
from bl_ext.user_default.mpfb.services.targetservice import TargetService
from bl_ext.user_default.mpfb.services.locationservice import LocationService

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("POSTAVY_OUT", os.path.dirname(HERE))
DATA = LocationService.get_user_data()
MPFB = LocationService.get_mpfb_data("")
WORK = os.environ.get("POSTAVY_WORK", os.path.join(HERE, "_prace"))
os.makedirs(WORK, exist_ok=True)


def clean_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.preferences.addon_enable(module="bl_ext.user_default.mpfb")


# ---------------------------------------------------------------- MPFB
def phenotype(gender, age=.5, muscle=.55, weight=.5, height=.5, race="caucasian", proportions=.65, cup=.4):
    r = {"asian": 0., "caucasian": 0., "african": 0.}
    if isinstance(race, dict):
        r.update(race)
    else:
        r[race] = 1.
    return dict(gender=gender, age=age, muscle=muscle, weight=weight, proportions=proportions,
                height=height, cupsize=cup, firmness=.6, race=r)


def make_human(ph, targets=()):
    body = HumanService.create_human(True, True, True, True, .1, ph)
    for t, w in targets:
        p = os.path.join(MPFB, "targets", t + ".target.gz")
        TargetService.load_target(body, p, weight=w, name=os.path.basename(t))
    lo = min((v.co.z for v in evaluated_mesh(body).vertices))
    body.location.z -= lo
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT"); body.select_set(True); bpy.context.view_layer.objects.active = body
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    rig = HumanService.add_builtin_rig(body, "game_engine")
    return body, rig


def add_asset(body, rel, kind="Clothes"):
    return HumanService.add_mhclo_asset(os.path.join(DATA, rel), body, asset_type=kind, subdiv_levels=0, material_type="NONE")


def evaluated_mesh(o):
    dg = bpy.context.evaluated_depsgraph_get()
    return bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)


def freeze(o):
    """Zapeče shape keys a masky (schovaná kůže pod oblečením), armaturu nechá stranou."""
    for m in list(o.modifiers):
        if m.type in {"ARMATURE", "SUBSURF"}:
            o.modifiers.remove(m)
    me = evaluated_mesh(o)
    names = [g.name for g in o.vertex_groups]
    n = bpy.data.objects.new(o.name + "_f", me)
    bpy.context.collection.objects.link(n)
    n.matrix_world = o.matrix_world.copy()
    for g in names:
        if g not in n.vertex_groups:
            n.vertex_groups.new(name=g)
    me.transform(n.matrix_world); n.matrix_world = Matrix()
    return n


# ---------------------------------------------------------------- váhy
def weights(o, bones):
    idx = {o.vertex_groups[b].index: i for i, b in enumerate(bones) if b in o.vertex_groups}
    W = np.zeros((len(o.data.vertices), len(bones)))
    for v in o.data.vertices:
        for g in v.groups:
            i = idx.get(g.group)
            if i is not None:
                W[v.index, i] = g.weight
    return W


def set_weights(o, W, bones, limit=4):
    W = W.copy()
    if limit < W.shape[1]:
        o4 = np.argsort(-W, axis=1, kind="stable")[:, limit:]            # nejvýš 4 kosti na vrchol
        np.put_along_axis(W, o4, 0, axis=1)
    W[W < .01] = 0
    s = W.sum(1, keepdims=True)
    bad = (s[:, 0] <= 0)
    W = W / np.where(s > 0, s, 1)
    W[bad, bones.index("pelvis")] = 1
    o.vertex_groups.clear()
    for i, b in enumerate(bones):
        g = o.vertex_groups.new(name=b)
        nz = np.nonzero(W[:, i])[0]
        for val in np.unique(np.round(W[nz, i], 3)):
            g.add([int(k) for k in nz[np.round(W[nz, i], 3) == val]], float(val), "REPLACE")
    return int(bad.sum())


def transfer_weights(src, dst, bones):
    """Váhy z nejbližšího místa oblečení (pro popruhy, vestu, visačku)."""
    bm = bmesh.new(); bm.from_mesh(src.data); bmesh.ops.triangulate(bm, faces=bm.faces)
    bvh = BVHTree.FromBMesh(bm); bm.faces.ensure_lookup_table()
    WS = weights(src, bones); W = np.zeros((len(dst.data.vertices), len(bones)))
    for v in dst.data.vertices:
        loc, _, fi, _ = bvh.find_nearest(v.co)
        f = bm.faces[fi]; vs = [x.index for x in f.verts]
        a, b, c = (np.array(x.co) for x in f.verts); d = np.clip(np.linalg.lstsq(np.vstack([np.c_[a, b, c], np.ones(3)]), np.r_[np.array(loc), 1], rcond=None)[0], 0, 1); d /= d.sum()     # barycentricky
        W[v.index] = (WS[vs] * d[:, None]).sum(0)
    bm.free(); set_weights(dst, W, bones)


# ---------------------------------------------------------------- společná kostra
def rig_data(rig):
    """Klidová data kostí: matice (svět), délka, rodič."""
    d = {}
    for b in rig.data.bones:
        d[b.name] = dict(m=np.array(rig.matrix_world @ b.matrix_local), len=b.length, parent=b.parent.name if b.parent else None)
    return d


def save_master(rig, path):
    out = []
    order = []
    def walk(b):
        order.append(b)
        for c in sorted(b.children, key=lambda c: c.name):
            walk(c)
    for b in rig.data.bones:
        if b.parent is None:
            walk(b)
    for b in order:
        m = rig.matrix_world @ b.matrix_local
        out.append(dict(name=b.name, parent=b.parent.name if b.parent else None,
                        matrix=[[round(x, 7) for x in r] for r in m], length=round(b.length, 7)))
    json.dump(out, open(path, "w"), indent=0)


def load_master():
    return json.load(open(os.path.join(HERE, "kostra.json")))


def build_armature(master, scale=1., name="Armature"):
    arm = bpy.data.armatures.new(name); rig = bpy.data.objects.new(name, arm)
    bpy.context.collection.objects.link(rig)
    bpy.ops.object.select_all(action="DESELECT"); rig.select_set(True); bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for b in master:
        e = arm.edit_bones.new(b["name"]); m = Matrix(b["matrix"])
        e.head = m.translation * scale; e.tail = (m.translation + m.to_3x3() @ Vector((0, b["length"], 0))) * scale
        e.align_roll(m.to_3x3() @ Vector((0, 0, 1)))
        if b["parent"]:
            e.parent = arm.edit_bones[b["parent"]]; e.use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def conform(objs, rd, master, girth=1., zvlast=None):
    """Převede meshe z kostry konkrétní postavy na společnou kostru (stejné klouby pro všechny)."""
    bones = [b["name"] for b in master]; T = []
    for b in master:
        c = rd[b["name"]]; Mm = np.array(b["matrix"]); Cm = c["m"]; f = b["length"] / max(c["len"], 1e-6)
        if re.match(r"root|pelvis|head|foot|ball", b["name"]):
            R = np.eye(3); S = np.eye(3) * girth * (zvlast or {}).get(b["name"], 1.)                       # hlava a chodidla: jen posun a měřítko
        else:                                                          # jinak natočit osu kosti (bez zkroucení) a upravit délku
            R = np.array(Vector(Cm[:3, 1]).rotation_difference(Vector(Mm[:3, 1])).to_matrix())
            F = Cm[:3, :3]; S = F @ np.diag([girth, f, girth]) @ F.T
        A = np.eye(4); A[:3, :3] = R @ S; A[:3, 3] = Mm[:3, 3] - A[:3, :3] @ Cm[:3, 3]; T.append(A)
    T = np.array(T)
    for o in objs:
        W = weights(o, bones); W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
        n = len(o.data.vertices); co = np.empty(n * 3); o.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
        h = np.c_[co, np.ones(n)]
        r = np.einsum("vb,bij,vj->vi", W, T, h)[:, :3]
        o.data.vertices.foreach_set("co", r.ravel()); o.data.update()


# ---------------------------------------------------------------- vrstvy oblečení
def _bvh(objs):
    bm = bmesh.new()
    for o in objs: bm.from_mesh(o.data)
    b = BVHTree.FromBMesh(bm); bm.free(); return b


def nad(horni, spodni, d=.005, dosah=.035, kde=None, kol=3):
    """Vytlačí vrchní vrstvu ven tam, kde ji spodní prostupuje."""
    b = _bvh([spodni]); me = horni.data
    for _ in range(kol):
        for v in me.vertices:
            if kde and not kde(v.co): continue
            q, n, _, _ = b.find_nearest(v.co, dosah)
            if q is None: continue
            s = (v.co - q).dot(n)
            if s < d: v.co += n * (d - s)
    me.update()


def orizni(o, z, nad_rovinou=True):
    """Odstraní část dílu nad (pod) vodorovnou rovinou, třeba pas kalhot schovaný pod svetrem."""
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, z), plane_no=(0, 0, 1), clear_outer=nad_rovinou, clear_inner=not nad_rovinou)
    bm.to_mesh(o.data); bm.free()


def skryj_kuzi(skin, oblec, ven=.035, dovnitr=.02):
    """Smaže kůži, která je celá pod oblečením, aby při pohybu neprostupovala. Okraje (límec, rukávy) zůstanou."""
    b = _bvh(oblec); bm = bmesh.new(); bm.from_mesh(skin.data); bm.normal_update(); H = {}
    for v in bm.verts:
        h = b.ray_cast(v.co + v.normal * 1e-4, v.normal, ven)[0] is not None
        if not h and v.link_faces:
            q, n, _, dist = b.ray_cast(v.co - v.normal * 1e-4, -v.normal, dovnitr); h = q is not None and n.dot(v.normal) > .3
        H[v] = h
    vid = {v for v in bm.verts if not H[v]}
    for _ in range(2): vid |= {e.other_vert(v) for v in list(vid) for e in v.link_edges}     # dvě řady navíc u okraje
    f = [f for f in bm.faces if not any(v in vid for v in f.verts)]; n = len(f)
    bmesh.ops.delete(bm, geom=f, context="FACES"); bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS"); bm.to_mesh(skin.data); bm.free(); return n


def zjednodus(o, cil):
    n = sum(len(p.vertices) - 2 for p in o.data.polygons)
    if n <= cil: return
    m = o.modifiers.new("dec", "DECIMATE"); m.ratio = cil / n; me = evaluated_mesh(o); g = [x.name for x in o.vertex_groups]
    o.modifiers.clear(); o.data = me; print("ZJEDNODUSENO", o.name, n, "->", sum(len(p.vertices) - 2 for p in me.polygons))


def mapa_poloh(o, size=1024):
    """Pro každý bod textury vrátí polohu na modelu (NaN mimo UV), aby šlo barvit podle tvaru těla."""
    me = o.data; me.calc_loop_triangles(); uv = me.uv_layers.active.data; P = np.full((size, size, 3), np.nan, np.float32)
    co = np.array([v.co for v in me.vertices])
    for t in me.loop_triangles:
        a = np.array([uv[i].uv for i in t.loops]) * size; a[:, 1] = size - a[:, 1]; p = co[list(t.vertices)]
        x0, y0 = np.floor(a.min(0) - 2).astype(int); x1, y1 = np.ceil(a.max(0) + 2).astype(int); x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, size), min(y1, size)
        if x1 <= x0 or y1 <= y0: continue
        X, Y = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5); (ax, ay), (bx, by), (cx, cy) = a; den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(den) < 1e-9: continue
        u = ((by - cy) * (X - cx) + (cx - bx) * (Y - cy)) / den; v = ((cy - ay) * (X - cx) + (ax - cx) * (Y - cy)) / den; w = 1 - u - v; e = 2. / max(np.sqrt(abs(den)), 1)
        m = (u > -e) & (v > -e) & (w > -e); inside = (u >= 0) & (v >= 0) & (w >= 0); S = P[y0:y1, x0:x1]; m &= np.isnan(S[..., 0]) | inside
        S[m] = (u[..., None] * p[0] + v[..., None] * p[1] + w[..., None] * p[2])[m]
    return P


# ---------------------------------------------------------------- materiály
def material(name, bc=None, normal=None, rough=.75, metal=0., alpha=None, color=(.8, .8, .8), orm=None, emissive=None, twosided=False):
    """Jednoduchý materiál, který přežije FBX. alpha: None | 'mask' | 'blend'."""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; p = nt.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value = rough; p.inputs["Metallic"].default_value = metal
    p.inputs["Base Color"].default_value = (*color, 1)
    if bc:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(bc, check_existing=True)
        nt.links.new(t.outputs["Color"], p.inputs["Base Color"])
        if alpha:
            nt.links.new(t.outputs["Alpha"], p.inputs["Alpha"])
    if normal:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(normal, check_existing=True)
        t.image.colorspace_settings.name = "Non-Color"
        n = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(t.outputs["Color"], n.inputs["Color"]); nt.links.new(n.outputs["Normal"], p.inputs["Normal"])
    if orm:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(orm, check_existing=True)
        t.image.colorspace_settings.name = "Non-Color"
        s = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(t.outputs["Color"], s.inputs["Color"])
        nt.links.new(s.outputs["Green"], p.inputs["Roughness"]); nt.links.new(s.outputs["Blue"], p.inputs["Metallic"])
    if emissive:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(emissive, check_existing=True)
        nt.links.new(t.outputs["Color"], p.inputs["Emission Color"]); p.inputs["Emission Strength"].default_value = 2.
    m.use_backface_culling = not (twosided or alpha)
    return m


def use_material(o, m):
    o.data.materials.clear(); o.data.materials.append(m)
    o.data.polygons.foreach_set("material_index", np.zeros(len(o.data.polygons), dtype=np.int32))
    if o.data.uv_layers:
        o.data.uv_layers.active.name = "UVMap"
        for l in list(o.data.uv_layers)[1:]:
            o.data.uv_layers.remove(l)


def join(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        for a in list(o.data.attributes):
            if a.name.startswith("custom_normal") or a.name == "sharp_edge":
                try: o.data.attributes.remove(a)
                except Exception: pass
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active; o.name = name; o.data.name = name
    for p in o.data.polygons:
        p.use_smooth = True
    return o


# ---------------------------------------------------------------- export
def export_fbx(path, objs, anim=False, zjednodusit=0.):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"ARMATURE", "MESH"},
                             global_scale=1., apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                             axis_forward="-Z", axis_up="Y", use_mesh_modifiers=False, mesh_smooth_type="FACE",
                             use_tspace=False, add_leaf_bones=False, primary_bone_axis="Y", secondary_bone_axis="X",
                             use_armature_deform_only=False, armature_nodetype="NULL", path_mode="RELATIVE", embed_textures=False,
                             bake_anim=anim, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False,
                             bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True, bake_anim_step=1., bake_anim_simplify_factor=zjednodusit)
