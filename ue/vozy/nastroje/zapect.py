"""python3 zapect.py id... : zapečené světlo interiéru a druhá sada UV (kanál 1) do detail/<id>_<článek>_int.fbx.

Výstup: ../detail/<...>_int.fbx (UVMap = dlaždice 1 UV = 1 m, UVSvetlo = atlas) a ../textury/<...>_svetlo.png.
Textura drží osvětlení bez barvy materiálu (sRGB, hodnota 1.0 = SILA_SVETLA). Ve hře: barva * textura detailu * světlo."""
import sys, os, json, math, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import bpy
from scipy import ndimage
from detail import rozloz, VOZY, DET
import export as E

TEX = os.path.join(HERE, "..", "textury")
SILA_SVETLA = 2.0


def svet():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.max_bounces = 4
    w = bpy.data.worlds.new("w"); sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (.80, .80, .90, 1)          # světlo oblohy a sněhu z oken
    bg.inputs[1].default_value = 1.7


def slunce():
    """Nízké teplé slunce z jedné strany jako v úvodu (slabé, ať nevadí, že se vůz otáčí)."""
    L = bpy.data.lights.new("s", "SUN"); L.energy = 1.6; L.color = (1.0, .76, .48); L.angle = .25
    o = bpy.data.objects.new("s", L); o.rotation_euler = (math.radians(62), 0, math.radians(20)); bpy.context.scene.collection.objects.link(o)


def lampy():
    """Svítidla (materiál int_svetlo) opravdu svítí, teple bíle."""
    m = E.material("int_svetlo")
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Emission Color"].default_value = (1.0, .84, .62, 1)
    b.inputs["Emission Strength"].default_value = 8.0


def atlas(ob):
    me = ob.data
    uv = me.uv_layers.new(name="UVSvetlo")
    me.uv_layers.active = uv
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.002, area_weight=0.0)
    bpy.ops.object.mode_set(mode="OBJECT")


def zapec(ob, jmeno, px, vzorky):
    img = bpy.data.images.new(jmeno, px, px, alpha=True, float_buffer=True)
    img.generated_color = (0, 0, 0, 0)
    for m in ob.data.materials:
        nt = m.node_tree
        n = nt.nodes.get("bake") or nt.nodes.new("ShaderNodeTexImage")
        n.name, n.image = "bake", img
        nt.nodes.active = n
    sc = bpy.context.scene
    sc.cycles.samples = vzorky
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"}, margin=0, use_clear=True)
    a = np.array(img.pixels[:], np.float32).reshape(px, px, 4)
    rgb, al = a[..., :3], a[..., 3] > .5
    # potlačení šumu jen uvnitř ostrůvků a rozšíření okrajů
    for i in range(3):
        rgb[..., i] = ndimage.median_filter(rgb[..., i], 3)
        g = ndimage.gaussian_filter(rgb[..., i] * al, 1.0)
        rgb[..., i] = g / np.maximum(ndimage.gaussian_filter(al.astype(np.float32), 1.0), 1e-4)
    idx = ndimage.distance_transform_edt(~al, return_distances=False, return_indices=True)
    rgb = rgb[idx[0], idx[1]]
    v = np.clip(rgb / SILA_SVETLA, 0, 1)
    v = np.where(v <= .0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - .055)
    from PIL import Image
    Image.fromarray((v[::-1] * 255 + .5).astype(np.uint8)).save(os.path.join(TEX, jmeno + ".png"))
    return float(np.median(rgb))


def main(ids, px=1024, vzorky=128):
    os.makedirs(TEX, exist_ok=True)
    for i in ids:
        v = VOZY[i]()
        casti, _ = rozloz(v)
        for k, (c, d, z) in enumerate(casti):
            t = time.time()
            E.reset(); svet(); slunce()
            nm, K, xc = d["interier"]
            ob = E.mesh_object(K, nm, xc)
            lampy()
            for m in ob.data.materials:                  # pečeme jen světlo: kov by v difuzním průchodu vyšel černý
                m.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 0.0
            E.mesh_object(d["karoserie"][1], nm + "_kar", d["karoserie"][2])     # stíní, ale nepeče se
            atlas(ob)
            med = zapec(ob, nm.replace("_int", "_svetlo"), px, vzorky)
            ob.data.uv_layers.active_index = 0
            E.save_fbx(ob, os.path.join(DET, nm + ".fbx"))
            print(nm, len(ob.data.polygons), "trojúhelníků, medián světla", round(med, 2), f"{time.time() - t:.0f} s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
