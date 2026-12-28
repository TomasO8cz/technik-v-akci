"""python3 nahled_int.py evo2 out.png: náhled interiéru tak, jak ho složí materiál ve hře (barva * detail * zapečené světlo)."""
import sys, os, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import bpy
from detail import rozloz, VOZY, DET
import export as E
from zapect import TEX, SILA_SVETLA
from mathutils import Vector

# barvy a lesk jen pro interiér zblízka (stejné jako ../materialy_int.json)
import json
INT = json.load(open(os.path.join(HERE, "..", "materialy_int.json"), encoding="utf-8"))


def tex(nt, path, uv, meritko=1.0, data=False):
    n = nt.nodes.new("ShaderNodeTexImage")
    n.image = bpy.data.images.load(path, check_existing=True)
    if data:
        n.image.colorspace_settings.name = "Non-Color"
    u = nt.nodes.new("ShaderNodeUVMap"); u.uv_map = uv
    m = nt.nodes.new("ShaderNodeMapping"); m.inputs["Scale"].default_value = (meritko, meritko, 1)
    nt.links.new(u.outputs[0], m.inputs[0]); nt.links.new(m.outputs[0], n.inputs[0])
    return n


def herni(mat, nazev, svetlo):
    v = INT["materialy"].get(nazev)
    if not v:
        return
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(emit.outputs[0], out.inputs[0])
    col = nt.nodes.new("ShaderNodeRGB"); col.outputs[0].default_value = (*E.lin(v["barva"]), 1)
    res = col.outputs[0]

    def nasob(a, b):
        m = nt.nodes.new("ShaderNodeMix"); m.data_type = "RGBA"; m.blend_type = "MULTIPLY"; m.inputs[0].default_value = 1
        nt.links.new(a, m.inputs[6]); nt.links.new(b, m.inputs[7]); return m.outputs[2]
    if v.get("detail"):
        res = nasob(res, tex(nt, os.path.join(TEX, v["detail"] + ".png"), "UVMap", v["opakovani"], True).outputs[0])
    if v.get("chrom"):
        lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = .5
        mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs[3].default_value = v["chrom"][0]; mr.inputs[4].default_value = v["chrom"][1]
        nt.links.new(lw.outputs["Facing"], mr.inputs[0]); nt.links.new(mr.outputs[0], emit.inputs["Strength"])
    elif v.get("sviti"):
        emit.inputs["Strength"].default_value = v["sviti"]
    else:
        res = nasob(res, tex(nt, os.path.join(TEX, svetlo + ".png"), "UVSvetlo").outputs[0])
        emit.inputs["Strength"].default_value = SILA_SVETLA * INT["sila_svetla"]
    nt.links.new(res, emit.inputs["Color"])


def main(vid, out, co="ulicka"):
    v = VOZY[vid]()
    casti, _ = rozloz(v)
    E.reset()
    sc = bpy.context.scene
    for k, (c, d, z) in enumerate(casti):
        nm, _, xc = d["interier"]
        X = xc * 100
        bpy.ops.import_scene.fbx(filepath=os.path.join(DET, nm + ".fbx"), axis_forward="Y", axis_up="Z")
        ob = bpy.context.selected_objects[0]
        ob.location.x += X
        for i, slot in enumerate(ob.material_slots):
            zakl = slot.material.name.split(".")[0]
            m = slot.material.copy()
            slot.material = m
            herni(m, zakl, nm.replace("_int", "_svetlo"))
        kar = E.mesh_object(d["karoserie"][1], nm + "_kar", xc); kar.location.x = X
        if k == 0:
            pred = (c, d, z, X)
    E.studio(samples=24, res=(1280, 720))
    sc.view_settings.view_transform = "Standard"
    # oko sedícího/stojícího v uličce předního článku, pohled dozadu
    c, d, z, X = pred
    p = z["podlaha_cm"][0][2]
    xf = X + (c.x1 - c.x0) * 100 / 2
    if co == "kabina":                                    # očima řidiče dopředu
        P = json.load(open(os.path.join(HERE, "..", "pohyb.json"), encoding="utf-8"))
        x, y, zz = P[vid][0]["kabina"]["ridic_cm"][:3]        # soustava UE: Y doprava
        x, y = x + X, -y
        E.shot(out, (x - 18, y, zz + 80), (x + 100, y - 12, zz + 38), lens=17)
    else:
        E.shot(out, (xf - 330, 0, p + 158), (xf - 1500, 0, p + 95), lens=19)


if __name__ == "__main__":
    main(*sys.argv[1:])
