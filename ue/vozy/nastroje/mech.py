"""Měch kloubu jako samostatný díl, který se ohýbá: vnější a vnitřní vlnovec s počátkem v ose kloubu.

Každý bod má váhu u: 0 = drží s předním článkem, 1 = drží se zadním. Uložená je dvakrát: jako váhy kostí
"predni" (1 - u) a "zadni" (u) a jako souřadnice U druhé sady UV ("ohyb"). Ohnutý bod = lerp(P, R * P, u),
kde R je natočení zadního článku vůči přednímu kolem počátku. Konce měchu tak přesně sedí na čelech článků."""
import math
import numpy as np
import bpy
from scipy.spatial import cKDTree
from vozy_lib import Mesh, rnd, box
import export as E


def obrys(w, z0, z1, r, ins):
    p = rnd(box(-w, z0, w, z1), r, 3)
    b = np.array(p.exterior.coords)[:-1]
    c = b.mean(0)
    return c + (b - c) * np.array([(w - ins) / w, (z1 - z0 - 2 * ins) / (z1 - z0)])


def mech(L, w, z0, z1, r, mat, wi, zp, zs, ram=None):
    """L = mezera mezi články, w/z0/z1/r = vnější obrys, wi/zp/zs = půlšířka, podlaha a strop průchodu; ram = (materiál, šířka) pevného rámu uprostřed."""
    M, U = Mesh(), []

    def pasy(prurez, n, vlna, m, ven, a, b, ua, ub):
        """Vlnovec od x = a (u = ua) do x = b (u = ub)."""
        rows = []
        for i in range(2 * n + 1):
            t = i / (2 * n)
            q = prurez(vlna if i % 2 else 0.0)
            rows.append((np.c_[np.full(len(q), a + (b - a) * t), q], ua + (ub - ua) * t))
        for (p, u), (q, v) in zip(rows[:-1], rows[1:]):
            k = len(p)
            for i in range(k if ven else k - 1):
                j = (i + 1) % k
                c = [(p[i], u), (p[j], u), (q[j], v), (q[i], v)]
                if not ven:
                    c = c[::-1]
                M.quad(*[tuple(x) for x, _ in c], m)
                U.extend([c[0][1], c[1][1], c[2][1], c[0][1], c[2][1], c[3][1]])
    useky = [(L / 2, -L / 2, 0.0, 1.0)]
    if ram:
        useky = [(L / 2, ram[1] / 2, 0.0, .5), (-ram[1] / 2, -L / 2, .5, 1.0)]
        pasy(lambda i: obrys(w + .035, z0 - .03, z1 + .05, r + .02, i), 1, 0.0, ram[0], True, ram[1] / 2, -ram[1] / 2, .5, .5)
        for x, d in ((ram[1] / 2, 1), (-ram[1] / 2, -1)):      # čela rámu
            A, B = obrys(w + .035, z0 - .03, z1 + .05, r + .02, 0), obrys(w, z0, z1, r, .06)
            for i in range(len(A)):
                j = (i + 1) % len(A)
                q = [(x, *A[i]), (x, *A[j]), (x, *B[j]), (x, *B[i])]
                M.quad(*(q if d > 0 else q[::-1]), ram[0]); U.extend([.5] * 6)
    for a, b, ua, ub in useky:
        pasy(lambda i: obrys(w, z0, z1, r, i), max(3, round((a - b) / .083)), .05, mat, True, a, b, ua, ub)

        def vnitrek(i):
            v, zt = wi - i, zs - i
            return np.array([(v, zp), (v, zs - .16), (v - .16, zt), (.16 - v, zt), (-v, zs - .16), (-v, zp)])
        pasy(vnitrek, max(3, round((a - b) / .095)), .035, "int_tmava", False, a, b, ua, ub)
    return M, np.array(U)


def ohni(P, u, yaw, pitch=0.0):
    """Ohnutí bodů (x, y, z) v soustavě Unrealu: yaw a pitch zadního článku vůči přednímu ve stupních."""
    a, b = math.radians(yaw), math.radians(pitch)
    R = np.array([[math.cos(b) * math.cos(a), -math.sin(a), -math.sin(b) * math.cos(a)],
                  [math.cos(b) * math.sin(a), math.cos(a), -math.sin(b) * math.sin(a)],
                  [math.sin(b), 0, math.cos(b)]])
    P = np.asarray(P, float)
    return P + (P @ R.T - P) * np.asarray(u)[:, None]


def objekt(M, U, name):
    """Síť s druhou sadou UV a kostrou predni -> zadni."""
    ob = E.mesh_object(M, name, 0.0)
    me = ob.data
    X = np.zeros(len(me.vertices) * 3)
    me.vertices.foreach_get("co", X)
    X = X.reshape(-1, 3)
    # u je funkcí x, jen v rámu je konstantní: přiřadit podle nejbližšího bodu zdroje
    u = U[cKDTree(np.asarray(M.v) * 100).query(X)[1]]
    lay = me.uv_layers.new(name="ohyb")
    li = np.zeros(len(me.loops), int)
    me.loops.foreach_get("vertex_index", li)
    lay.data.foreach_set("uv", np.c_[u[li], np.zeros(len(li))].ravel())
    me.uv_layers.active_index = 0
    for g, w in (("predni", 1 - u), ("zadni", u)):
        vg = ob.vertex_groups.new(name=g)
        for i, x in enumerate(w):
            if x > 1e-4:
                vg.add([i], float(x), "REPLACE")
    ar = bpy.data.armatures.new("kostra_" + name)
    ao = bpy.data.objects.new("kostra_" + name, ar)
    bpy.context.scene.collection.objects.link(ao)
    bpy.context.view_layer.objects.active = ao
    bpy.ops.object.mode_set(mode="EDIT")
    a = ar.edit_bones.new("predni"); a.head, a.tail = (0, 0, 0), (0, 30, 0)
    b = ar.edit_bones.new("zadni"); b.head, b.tail = (0, 0, 0), (0, 30, 0); b.parent = a
    bpy.ops.object.mode_set(mode="OBJECT")
    ob.parent = ao
    ob.modifiers.new("kostra", "ARMATURE").object = ao
    return ob, ao


def uloz(ob, ao, path):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True); ao.select_set(True)
    bpy.context.view_layer.objects.active = ao
    bpy.ops.export_scene.fbx(
        filepath=path, use_selection=True, object_types={"MESH", "ARMATURE"}, axis_forward="Y", axis_up="Z",
        global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE", bake_space_transform=False,
        mesh_smooth_type="EDGE", use_mesh_modifiers=False, use_tspace=False, bake_anim=False, add_leaf_bones=False,
        primary_bone_axis="Y", secondary_bone_axis="X", path_mode="STRIP", embed_textures=False)
