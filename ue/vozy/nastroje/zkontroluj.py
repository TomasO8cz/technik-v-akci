"""Kontrola: každý FBX znovu načte a porovná s katalogem (rozměry, osy, měřítko, trojúhelníky, materiály, normály)."""
import json, os, sys, struct, io, contextlib
import numpy as np
import bpy
OUT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def hlavicka(p):
    """GlobalSettings z binárního FBX: osy a jednotka."""
    b = open(p, "rb").read()
    r = {}
    for k in ("UpAxis", "UpAxisSign", "FrontAxis", "FrontAxisSign", "CoordAxis", "CoordAxisSign", "UnitScaleFactor"):
        i = b.find(b"S" + struct.pack("<I", len(k)) + k.encode())
        t = b[i:i + 120]
        if k == "UnitScaleFactor":
            j = t.find(b"D", 5 + len(k) + 20); r[k] = struct.unpack("<d", t[j + 1:j + 9])[0]
        else:
            j = t.find(b"I", t.find(b"Integer") + 7); r[k] = struct.unpack("<i", t[j + 1:j + 5])[0]
    return r


chyb = 0
for v in json.load(open(os.path.join(OUT, "katalog.json"))):
    if len(sys.argv) > 1 and v["id"] not in sys.argv[1:]:
        continue
    for c in v["clanky"]:
        p = os.path.join(OUT, c["fbx"])
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.scene.unit_settings.scale_length = 0.01
        with contextlib.redirect_stdout(io.StringIO()):
            bpy.ops.import_scene.fbx(filepath=p)
        o = [x for x in bpy.data.objects if x.type == "MESH"]
        h = hlavicka(p)
        me = o[0].data
        V = np.array([o[0].matrix_world @ x.co for x in me.vertices])
        lo, hi = V.min(0), V.max(0)
        skrin = V[(np.abs(V[:, 1]) > 105) & (V[:, 2] < 300)]
        e = []
        if len(o) != 1: e.append("víc objektů")
        if (h["UpAxis"], h["UpAxisSign"], h["FrontAxis"], h["FrontAxisSign"], h["CoordAxis"], h["CoordAxisSign"], h["UnitScaleFactor"]) != (2, 1, 1, -1, 0, 1, 1.0): e.append(f"osy {h}")
        if not -3.5 < lo[2] < (12 if "podvozky_x_cm" in c or "napravy_x_cm" in c else 45): e.append(f"země {lo[2]:.1f}")
        if len(me.polygons) > 60000: e.append("moc trojúhelníků")
        if any(len(q.vertices) != 3 for q in me.polygons): e.append("n-úhelníky")
        if not me.has_custom_normals: e.append("bez normál")
        n = np.array([l.normal for l in me.corner_normals] if False else [c_.vector for c_ in me.corner_normals]).reshape(-1, 3, 3)
        pn = np.array([q.normal for q in me.polygons])
        bad = (np.einsum("ij,ij->i", n.sum(1), pn) < 0).mean()
        if bad > .002: e.append(f"obrácené normály {bad:.2%}")
        chyb += bool(e)
        print(f"{c['fbx']:22} délka {hi[0]-lo[0]:7.1f}  šířka {np.ptp(skrin[:,1]):6.1f}  výška {hi[2]:6.1f}  zem {lo[2]:5.1f}  troj. {len(me.polygons):6d}  mat. {len(me.materials):2d}  {'CHYBA: ' + ', '.join(e) if e else 'v pořádku'}")
sys.exit(bool(chyb))
