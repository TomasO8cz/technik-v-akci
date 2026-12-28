"""python export_rukavice.py : ruce v rukavicích s hroty jako FBX a zapečené textury pro UE (modely/).

Počátek každého FBX je na špičce hrotu (dotyk se svorkou), osy jako v záběru mereni.py (Z nahoru, kamera z +Y)."""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import bpy
from mathutils import Vector
from PIL import Image
import mereni as M
import rukavice as R

VEN = os.path.join(HERE, "modely")
TEX = 2048
CIL = dict(rukavice=14000, dlan=900, klouby=900, clanky=1200, spicky=1500, hrbet=700, manzeta=900, pasek=900, lem=700, rukav=2000, poutko=200)


def vyber(obs, aktivni):
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = aktivni


def spoj(obs, n):
    vyber(obs, obs[0]); bpy.ops.object.convert(target="MESH")
    obs = list(bpy.context.selected_objects)
    vyber(obs, obs[0])
    if len(obs) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active; o.name = n
    return o


def ruka(jmeno, barva, kam, prava):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    pred = set(sc.collection.objects)
    o = Vector(kam).normalized()
    M.hrot(Vector((0, 0, 0)), o, barva, [-o * .20 + Vector((0, 0, -.012))])
    hrotove = [x for x in sc.collection.objects if x not in pred]
    strana = -1 if prava else 1
    casti = R.ruka((0, 0, 0), o, prava, (strana * .55, .80, .12), natoc=8, meritko=.9, sklon=24)
    bpy.context.view_layer.update()
    stehy = [x for x in casti if x.type == "CURVE"]
    dily = [x for x in casti if x.type == "MESH"]

    nizke = []
    for d in dily:
        k = d.copy(); k.data = d.data.copy(); sc.collection.objects.link(k)
        k.data.calc_loop_triangles()
        pomer = min(1.0, CIL.get(d.name.split(".")[0], 800) / len(k.data.loop_triangles))
        vyber([k], k)
        md = k.modifiers.new("d", "DECIMATE"); md.ratio = pomer; bpy.ops.object.modifier_apply(modifier=md.name)
        nizke.append(k)
    low = spoj(nizke, "SM_" + jmeno)
    high = spoj(dily + stehy, "vysoky")
    low.data.materials.clear()
    for p in low.data.polygons:
        p.material_index = 0
    mt = bpy.data.materials.new("M_rukavice"); mt.use_nodes = True; low.data.materials.append(mt)
    while low.data.uv_layers:
        low.data.uv_layers.remove(low.data.uv_layers[0])
    low.data.uv_layers.new(name="UVMap")
    vyber([low], low)
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=.004)
    bpy.ops.object.mode_set(mode="OBJECT")

    sc.render.engine = "CYCLES"; sc.cycles.samples = 4
    for x in hrotove:
        x.hide_render = True
    nt = mt.node_tree; uzel = nt.nodes.new("ShaderNodeTexImage"); nt.nodes.active = uzel
    for druh, typ, kw, barevny in (("barva", "DIFFUSE", dict(pass_filter={"COLOR"}), True), ("normal", "NORMAL", {}, False), ("drsnost", "ROUGHNESS", {}, False)):
        im = bpy.data.images.new(druh, TEX, TEX, alpha=False)
        if not barevny:
            im.colorspace_settings.name = "Non-Color"
        uzel.image = im
        vyber([high, low], low)
        bpy.ops.object.bake(type=typ, use_selected_to_active=True, cage_extrusion=.0025, max_ray_distance=.006, margin=8, **kw)
        cesta = os.path.join(VEN, f"T_{jmeno}_{druh}.png")
        im.filepath_raw = cesta; im.file_format = "PNG"; im.save()
        obr = Image.open(cesta).convert("RGB")
        if druh == "normal":                     # Unreal chce zelený kanál obráceně než Blender
            a = np.asarray(obr).copy(); a[..., 1] = 255 - a[..., 1]; obr = Image.fromarray(a)
        if druh == "drsnost":
            obr = obr.convert("L").resize((TEX // 2, TEX // 2))
        obr.save(cesta)

    # hrot zůstává s jednoduchými materiály (kov, plast, kabel)
    ht = spoj(hrotove, "hrot")
    vyber([low, ht], low); bpy.ops.object.join()
    barvy = {}
    for m in low.data.materials:
        b = m.node_tree.nodes.get("Principled BSDF")
        if m.name != "M_rukavice":
            c = b.inputs["Base Color"].default_value
            barvy[m.name] = dict(barva_linearni=[round(v, 4) for v in c[:3]], drsnost=round(b.inputs["Roughness"].default_value, 2), kov=round(b.inputs["Metallic"].default_value, 2))
    low.data.calc_loop_triangles(); tri = len(low.data.loop_triangles)
    high.hide_set(True)
    for v in low.data.vertices:
        v.co *= 100
    sc.unit_settings.scale_length = .01
    vyber([low], low)
    bpy.ops.export_scene.fbx(filepath=os.path.join(VEN, f"SM_{jmeno}.fbx"), use_selection=True, object_types={"MESH"}, mesh_smooth_type="FACE", bake_anim=False)
    return barvy, tri


def main():
    os.makedirs(VEN, exist_ok=True)
    info = dict(ruce={}, materialy={},
                zaber=dict(svorka_plus_m=list(M.PLUS), svorka_minus_m=list(M.MINUS), kamera_m=[-.012, .075, 1.455], cil_kamery_m=[-.028, -.465, .965], ohnisko_mm=45, snimac_mm=36))
    for jmeno, barva, kam, prava, svorka in (("RukaPrava", "#c01812", (.60, -.46, -.65), True, M.PLUS), ("RukaLeva", "#151515", (-.60, -.46, -.65), False, M.MINUS)):
        barvy, tri = ruka(jmeno, barva, kam, prava)
        info["materialy"].update(barvy)
        info["ruce"][jmeno] = dict(trojuhelniku=tri, poloha_v_zaberu_m=list(svorka))
        print(jmeno, tri, flush=True)
    json.dump(info, open(os.path.join(VEN, "rukavice.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
