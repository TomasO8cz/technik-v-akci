"""python3 zapect.py [--nahled out.png]: kabina hráčovy dodávky (transporter) zblízka se zapečeným světlem.

Výstup: ../dodavka/transporter_kabina_hd.fbx (cm; UVMap = 1 UV = 1 m, UVSvetlo = atlas),
../dodavka/transporter_bez_kabiny.fbx (stejná karoserie jako transporter.fbx bez vnitřku) a ../textury/dodavka_svetlo.png
(1024, sRGB, hodnota 1.0 = SILA světla). Barvy a režimy materiálů: ../dodavka/materialy_int.json."""
import sys, os, json, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import bpy
from mathutils import Vector
from scipy import ndimage
from PIL import Image
import export as E
import karoserie as K
import modely
import interier as I
from sit import Mesh
import vybaveni as V
E.MATERIALY.update(V.MATERIALY)

TEX = os.path.join(HERE, "..", "textury")
TEXV = os.path.join(HERE, "..", "..", "vozy", "textury")        # látka a podlaha jsou společné s vozy
FBX = os.path.join(HERE, "..", "dodavka", "transporter_kabina_hd.fbx")
FBX_KAR = os.path.join(HERE, "..", "dodavka", "transporter_bez_kabiny.fbx")
P = next(q for q in modely.VSECHNA if q["id"] == "transporter")
CFG = json.load(open(os.path.join(HERE, "..", "dodavka", "materialy_int.json"), encoding="utf-8"))
SILA = 2.0


def vyber(ob):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True); bpy.context.view_layer.objects.active = ob


def postav():
    """Kabina se sraženými hranami a druhou sadou UV. Vrací i karoserii bez vnitřku."""
    telo, _, _, _, kab = K.postav(P, 0)
    M = Mesh()
    M.add(kab["sit"])
    a = K.Auto(P)
    # posun z výpočtových souřadnic do souřadnic hotového modelu zjistíme z polohy oka
    xs = P["L"] - P["okna"][0]
    posun = kab["oko"][0] - (xs + .09)
    zf = a.spodek(P["L"] / 2) + .14
    xc = P["L"] - P["cowl"][0]
    V.vybaveni(M, xc + posun, a.pas(xc - .2), xs + posun, -.37, zf + .405)
    ob = E.objekt(M, "dodavka_kabina_hd", 100)
    vyber(ob)
    ob.data.attributes.remove(ob.data.attributes["custom_normal"])
    b = ob.modifiers.new("b", "BEVEL"); b.width = .7; b.segments = 2; b.limit_method = "ANGLE"; b.angle_limit = math.radians(40)
    b.harden_normals = False; b.use_clamp_overlap = True
    bpy.ops.object.modifier_apply(modifier="b")
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(42))
    uv = ob.data.uv_layers.new(name="UVSvetlo")
    ob.data.uv_layers.active = uv
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.002)
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob, kab, telo


def bez_skel(telo):
    T = Mesh()
    T.add(telo)
    ok = [not m.startswith("sklo") for m in T.m]
    T.f = [f for f, k in zip(T.f, ok) if k]
    T.m = [m for m, k in zip(T.m, ok) if k]
    return T


def zapec(ob, oko, px=1024, vzorky=96, cil=None):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.max_bounces = 5; sc.cycles.samples = vzorky
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (.74, .80, .95, 1); bg.inputs[1].default_value = 2.2

    def svetlo(typ, poloha, smer, barva, e, vel):
        L = bpy.data.lights.new("l", typ); L.energy = e; L.color = barva
        if typ == "AREA":
            L.size = vel
        else:
            L.angle = vel
        o = bpy.data.objects.new("l", L); sc.collection.objects.link(o); o.location = poloha
        o.rotation_euler = Vector(smer).to_track_quat("-Z", "Y").to_euler()
    svetlo("SUN", (0, 0, 500), (-.75, -.35, -.55), (1.0, .76, .48), 2.4, .3)        # nízké teplé slunce čelním sklem
    svetlo("AREA", (oko[0] + 15, 0, oko[2] + 25), (0, 0, -1), (1.0, .88, .70), 6e4, 25)              # stropní světlo
    img = bpy.data.images.new("svetlo", px, px, alpha=True, float_buffer=True)
    img.generated_color = (0, 0, 0, 0)
    for m in ob.data.materials:
        nt = m.node_tree
        m.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 0.0
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.45, .45, .45, 1)
        m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 0.0
        n = nt.nodes.new("ShaderNodeTexImage"); n.image = img; nt.nodes.active = n
    vyber(ob)
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"}, margin=0, use_clear=True)
    a = np.array(img.pixels[:], np.float32).reshape(px, px, 4)
    rgb, al = a[..., :3], a[..., 3] > .5
    g1 = np.maximum(ndimage.gaussian_filter(al.astype(np.float32), 1.4), 1e-4)
    for i in range(3):
        rgb[..., i] = ndimage.gaussian_filter(ndimage.median_filter(rgb[..., i], 3) * al, 1.4) / g1
    idx = ndimage.distance_transform_edt(~al, return_distances=False, return_indices=True)
    v = np.clip(rgb[idx[0], idx[1]] / SILA, 0, 1)
    v = np.where(v <= .0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - .055)
    cil = cil or os.path.join(TEX, "dodavka_svetlo.png")
    os.makedirs(os.path.dirname(cil), exist_ok=True)
    Image.fromarray((v[::-1] * 255 + .5).astype(np.uint8)).save(cil)


def herni(m, nazev, svetlo=None):
    """Materiál tak, jak ho složí hra: barva * detail * zapečené světlo (kov: fresnel)."""
    v = CFG["materialy"].get(nazev)
    if not v:
        return
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs[0], out.inputs[0])
    col = nt.nodes.new("ShaderNodeRGB"); col.outputs[0].default_value = (*E.lin(v["barva"]), 1)
    res = col.outputs[0]

    def tex(path, uv, k=1.0, data=False):
        n = nt.nodes.new("ShaderNodeTexImage"); n.image = bpy.data.images.load(path, check_existing=True)
        if data:
            n.image.colorspace_settings.name = "Non-Color"
        u = nt.nodes.new("ShaderNodeUVMap"); u.uv_map = uv
        mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (k, k, 1)
        nt.links.new(u.outputs[0], mp.inputs[0]); nt.links.new(mp.outputs[0], n.inputs[0])
        return n.outputs[0]

    def nasob(a, b):
        x = nt.nodes.new("ShaderNodeMix"); x.data_type = "RGBA"; x.blend_type = "MULTIPLY"; x.inputs[0].default_value = 1
        nt.links.new(a, x.inputs[6]); nt.links.new(b, x.inputs[7]); return x.outputs[2]
    if v.get("detail"):
        res = nasob(res, tex(os.path.join(TEXV, v["detail"] + ".png"), "UVMap", v["opakovani"], True))
    if v.get("chrom"):
        lw = nt.nodes.new("ShaderNodeLayerWeight"); mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs[3].default_value, mr.inputs[4].default_value = v["chrom"]
        nt.links.new(lw.outputs["Facing"], mr.inputs[0]); nt.links.new(mr.outputs[0], em.inputs["Strength"])
    elif v.get("sviti"):
        em.inputs["Strength"].default_value = v["sviti"]
    else:
        res = nasob(res, tex(svetlo or os.path.join(TEX, "dodavka_svetlo.png"), "UVSvetlo"))
        em.inputs["Strength"].default_value = SILA * CFG["sila_svetla"]
    nt.links.new(res, em.inputs["Color"])


def main():
    E.reset()
    ob, kab, telo = postav()
    print("kabina HD", len(ob.data.polygons), "ploch")
    E.objekt(bez_skel(telo), "prekazka", 100)
    zapec(ob, kab["oko"] * 100)
    ob.data.uv_layers.active_index = 0
    E.fbx(ob, FBX)
    E.reset()
    E.fbx(E.objekt(telo, "transporter_bez_kabiny", 100), FBX_KAR)
    if "--nahled" not in sys.argv:
        return
    out = sys.argv[sys.argv.index("--nahled") + 1]
    E.reset()
    E.studio(24, res=(1280, 720))
    ob, kab, telo = postav()
    for s in ob.material_slots:
        herni(s.material, s.material.name.split(".")[0])
    E.objekt(bez_skel(telo), "karoserie", 100)
    # volant a ručička (ve hře samostatné díly)
    M = Mesh()
    M.add(I.natoceny(I.volant(), kab["volant"], I.SKLON_VOLANTU))
    M.add(I.natoceny(I.rucicka(uhel=-65), kab["rucicka"], I.SKLON_PRISTROJU))
    E.objekt(M, "volant", 100)
    oko = kab["oko"] * 100
    E.zaber(out, tuple(oko), (oko[0] + 300, oko[1] - 75, oko[2] - 100), lens=17)
    E.zaber(out[:-4] + "_vpravo.png", tuple(oko), (oko[0] + 90, oko[1] - 200, oko[2] - 140), lens=17)


if __name__ == "__main__":
    main()
