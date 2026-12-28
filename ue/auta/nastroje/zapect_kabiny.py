"""python3 zapect_kabiny.py [id...]: kabiny osobních aut a kamionů se zapečeným světlem (dodávku řeší zapect.py).

Výstup: ../kabiny_hd/<id>.fbx (jen vnitřek, počátek jako auto; UVSvetlo = atlas) a ../textury/kabina_<id>.png (512 px).
Modely v provozu se nemění. Materiály jsou v ../dodavka/materialy_int.json."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import bpy
import export as E
import karoserie as K
import modely
import nakladni as N
import zapect as Z
from sit import Mesh

VEN = os.path.join(HERE, "..", "kabiny_hd")
AUTA = {p["id"]: p for p in modely.VSECHNA}
KAMIONY = [i for i in ("tahac", "skrin", "sklapec")]


def cast(M, vyber):
    T = Mesh(); T.add(M)
    for q in ("f", "m"):
        setattr(T, q, [x for x, k in zip(getattr(T, q), vyber) if k])
    return T


def dily(i):
    """(kabina, karoserie pro stínění bez skel, oko řidiče v m)"""
    if i in AUTA:
        telo, _, _, _, kab = K.postav(AUTA[i], 0)
        return kab["sit"], Z.bez_skel(telo), kab["oko"]
    M, _, info, _ = N.postav(i, 0)
    uvnitr = [j >= M.interier_od or m in ("interier", "strop") for j, m in enumerate(M.m)] if hasattr(M, "interier_od") else None
    if uvnitr is None:
        raise SystemExit(i + ": chybí začátek kabiny")
    obal = cast(M, [not u for u in uvnitr])
    return cast(M, uvnitr), Z.bez_skel(obal), info["oko"]


def jedno(i):
    E.reset()
    sit, obal, oko = dily(i)
    ob = E.objekt(sit, i + "_kabina_hd", 100)
    E.objekt(obal, "prekazka", 100)
    uv = ob.data.uv_layers.new(name="UVSvetlo"); ob.data.uv_layers.active = uv
    Z.vyber(ob)
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=.004)
    bpy.ops.object.mode_set(mode="OBJECT")
    Z.zapec(ob, np.asarray(oko) * 100, 512, 48, os.path.join(Z.TEX, "kabina_" + i + ".png"))
    ob.data.uv_layers.active_index = 0
    Z.vyber(ob)
    E.fbx(ob, os.path.join(VEN, i + ".fbx"))
    ob.data.calc_loop_triangles()
    print("hotovo", i, len(ob.data.loop_triangles), flush=True)


if __name__ == "__main__":
    for i in sys.argv[1:] or [a for a in AUTA if a != "transporter"] + KAMIONY:
        jedno(i)
