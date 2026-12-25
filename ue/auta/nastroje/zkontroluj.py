"""Kontrola: každý FBX znovu načte a porovná s katalogem (rozměry, počátek, trojúhelníky, normály, materiály)."""
import contextlib
import io
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

OUT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def nacti(p):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.scale_length = 0.01
    with contextlib.redirect_stdout(io.StringIO()):
        bpy.ops.import_scene.fbx(filepath=p)
    o = [x for x in bpy.data.objects if x.type == "MESH"]
    me = o[0].data
    V = np.array([o[0].matrix_world @ x.co for x in me.vertices])
    e = []
    if len(o) != 1:
        e.append("víc objektů")
    if any(len(q.vertices) != 3 for q in me.polygons):
        e.append("n-úhelníky")
    n = np.array([c.vector for c in me.corner_normals]).reshape(-1, 3, 3)
    pn = np.array([q.normal for q in me.polygons])
    spatne = (np.einsum("ij,ij->i", n.sum(1), pn) < 0).mean()
    if spatne > .002:
        e.append(f"obrácené normály {spatne:.2%}")
    return V.min(0), V.max(0), len(me.polygons), [m.name.split(".")[0] for m in me.materials], e


def diry(a, slozka=OUT):
    """Z místa řidiče nesmí být pod sebe vidět ven: paprsky šikmo dolů musí trefit lícovou stranu dílu."""
    lo, hi, tri, mats, e = nacti(os.path.join(slozka, a["fbx"]))
    me = next(x for x in bpy.data.objects if x.type == "MESH")
    strom = BVHTree.FromObject(me, bpy.context.evaluated_depsgraph_get())
    M = me.matrix_world.inverted()
    o = a["kabina"]["oko_cm"]
    oko = Vector((o["x"], o["y"], o["z"]))
    ven = celkem = 0
    for sklon in range(35, 86, 5):
        for az in range(0, 360, 6):
            t, k = math.radians(sklon), math.radians(az)
            d = Vector((math.cos(t) * math.cos(k), math.cos(t) * math.sin(k), -math.sin(t)))
            p, smer = M @ oko, (M.to_3x3() @ d).normalized()
            for _ in range(40):
                bod, normala, _i, _d = strom.ray_cast(p, smer)
                if bod is None:
                    ven += 1
                    break
                if normala.dot(smer) < 0:
                    break
                p = bod + smer * 1e-3
            celkem += 1
    return ven / celkem


def nakladni(mat, jen):
    slozka = os.path.join(OUT, "nakladni")
    kat = json.load(open(os.path.join(slozka, "kamiony.json"), encoding="utf-8"))
    chyb, kola = 0, {}
    for a in kat["kamiony"] + kat["navesy"]:
        if jen and a["id"] not in jen:
            continue
        for klic in ("fbx", "lod1", "lod2"):
            lo, hi, tri, mats, e = nacti(os.path.join(slozka, a[klic]))
            d, s, v = hi - lo
            if klic != "fbx" and (abs(d - a["delka_cm"]) > 15 or not -1 < lo[2] < 3):
                e.append(f"délka {d:.0f} nebo země {lo[2]:.1f}")
            if not 245 <= s < 310 or not 300 < hi[2] <= 401:         # 2,55 m plus zrcátka, nejvýš 4 m vysoké
                e.append(f"šířka {s:.0f} nebo výška {hi[2]:.0f}")
            if set(mats) - mat:
                e.append(f"neznámý materiál {set(mats) - mat}")
            if tri > 40000:
                e.append("moc trojúhelníků")
            chyb += bool(e)
            print(f"nakladni/{a[klic]:28} {d:6.0f} × {s:4.0f} × {hi[2]:4.0f} cm  troj. {tri:6d}  "
                  f"{'CHYBA: ' + ', '.join(e) if e else 'v pořádku'}")
        for k in a["kola"]:
            kola[k["fbx"]] = k["polomer_cm"]
        if "kabina" in a:
            podil = diry(a, slozka)
            chyb += podil > 0.01
            print(f"{a['id']:26} z místa řidiče je pod sebe vidět ven v {100 * podil:.1f} % směrů"
                  + ("  CHYBA" if podil > 0.01 else ""))
    for k, r in sorted(kola.items()):
        lo, hi, tri, mats, e = nacti(os.path.join(slozka, k))
        if abs(hi[0] - r) > 1 or abs(lo[2] + r) > 1 or set(mats) - mat:
            e.append(f"osa nebo poloměr {lo} {hi}")
        chyb += bool(e)
        print(f"nakladni/{k:28} poloměr {hi[0]:5.1f} cm  troj. {tri:5d}  {'CHYBA: ' + ', '.join(e) if e else 'v pořádku'}")
    return chyb


def dodavka(mat):
    """Kabina dodávky: pod spodní hranou oken nesmí být z místa řidiče vidět ven."""
    slozka = os.path.join(OUT, "dodavka")
    a = json.load(open(os.path.join(slozka, "dodavka_kabina.json"), encoding="utf-8"))
    lo, hi, tri, mats, e = nacti(os.path.join(slozka, a["fbx"]))
    me = next(x for x in bpy.data.objects if x.type == "MESH")
    strom = BVHTree.FromObject(me, bpy.context.evaluated_depsgraph_get())
    M = me.matrix_world.inverted()
    oko = Vector([a["oko_cm"][k] for k in "xyz"])
    ven = celkem = 0
    for sklon in range(0, 86, 3):
        for az in range(0, 360, 3):
            t, k = math.radians(sklon), math.radians(az)
            d = Vector((math.cos(t) * math.cos(k), math.cos(t) * math.sin(k), -math.sin(t)))
            # kde paprsek opustí kabinu: boky, čelo, přepážka nebo podlaha
            meze = [(70 - oko.z) / d.z if d.z < 0 else 1e9]
            for osa, hodnoty in ((0, (10, 158)), (1, (-89, 89))):
                if abs(d[osa]) > 1e-9:
                    meze.append(max((h - oko[osa]) / d[osa] for h in hodnoty))
            if oko.z + d.z * min(meze) > 132:       # tudy se kouká oknem
                continue
            celkem += 1
            p, smer = M @ oko, (M.to_3x3() @ d).normalized()
            for _ in range(40):
                bod, normala, _i, _d = strom.ray_cast(p, smer)
                if bod is None:
                    ven += 1
                    break
                if normala.dot(smer) < 0:
                    break
                p = bod + smer * 1e-3
    if not (-91 < lo[1] and hi[1] < 91 and lo[2] > 68 and hi[2] < 216 and lo[0] > 8 and hi[0] < 162):
        e.append(f"přesahuje karoserii {lo} {hi}")
    if set(mats) - mat:
        e.append(f"neznámý materiál {set(mats) - mat}")
    if ven / celkem > 0.005:
        e.append("díry")
    print(f"dodavka/{a['fbx']:28} troj. {tri:5d}  dírami pod okny ven {100 * ven / celkem:.2f} % směrů  "
          f"{'CHYBA: ' + ', '.join(e) if e else 'v pořádku'}")
    return bool(e)


def main():
    kat = json.load(open(os.path.join(OUT, "katalog.json"), encoding="utf-8"))
    mat = set(json.load(open(os.path.join(OUT, "materialy.json"), encoding="utf-8")))
    chyb = 0
    kola = {}
    for a in kat["auta"]:
        if len(sys.argv) > 1 and a["id"] not in sys.argv[1:]:
            continue
        for klic in ("fbx", "lod1", "lod2"):
            lo, hi, tri, mats, e = nacti(os.path.join(OUT, a[klic]))
            d, s, v = hi - lo
            if abs(d - a["delka_cm"]) > 9:
                e.append(f"délka {d:.0f}")
            if not a["sirka_cm"] - 16 < s < a["sirka_cm"] + 40:     # se zrcátky
                e.append(f"šířka {s:.0f}")
            if klic == "fbx" and not -8 < v - (a["vyska_cm"] - lo[2]) < 12:
                e.append(f"výška {hi[2]:.0f}")
            if klic != "fbx" and not -1 < lo[2] < 3:
                e.append(f"země {lo[2]:.1f}")
            if abs(lo[0] + hi[0]) > 12 or abs(lo[1] + hi[1]) > 3:
                e.append("počátek není uprostřed")
            if set(mats) - mat:
                e.append(f"neznámý materiál {set(mats) - mat}")
            if tri > 40000:
                e.append("moc trojúhelníků")
            chyb += bool(e)
            print(f"{a[klic]:26} {d:6.0f} × {s:4.0f} × {hi[2]:4.0f} cm  troj. {tri:6d}  {'CHYBA: ' + ', '.join(e) if e else 'v pořádku'}")
        kola[a["kolo"]] = a["polomer_kola_cm"]
        podil = diry(a)
        chyb += podil > 0.01
        print(f"{a['id']:26} z místa řidiče je pod sebe vidět ven v {100 * podil:.1f} % směrů"
              + ("  CHYBA" if podil > 0.01 else ""))
    for k in ("volant", "rucicka"):
        lo, hi, tri, mats, e = nacti(os.path.join(OUT, kat[k]))
        if abs(lo[1] + hi[1]) > 1 or np.abs(np.r_[lo, hi]).max() > 25 or set(mats) - mat:
            e.append(f"rozměr nebo počátek {lo} {hi}")
        chyb += bool(e)
        print(f"{kat[k]:26} troj. {tri:5d}  {'CHYBA: ' + ', '.join(e) if e else 'v pořádku'}")
    for k, r in sorted(kola.items()):
        lo, hi, tri, mats, e = nacti(os.path.join(OUT, k))
        if abs(hi[0] - r) > 0.5 or abs(lo[2] + r) > 0.5 or abs(lo[1] + hi[1]) > 3:
            e.append(f"osa nebo poloměr {lo} {hi}")
        chyb += bool(e)
        print(f"{k:26} poloměr {hi[0]:5.1f} cm  troj. {tri:5d}  {'CHYBA: ' + ', '.join(e) if e else 'v pořádku'}")
    chyb += nakladni(mat, sys.argv[1:])
    if len(sys.argv) == 1 or "dodavka" in sys.argv:
        chyb += dodavka(mat)
    print("chyb:", chyb)
    sys.exit(bool(chyb))


if __name__ == "__main__":
    main()
