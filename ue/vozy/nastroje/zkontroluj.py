"""Kontrola: každý FBX znovu načte a porovná s katalogem (rozměry, osy, měřítko, trojúhelníky, materiály, normály)."""
import json, os, sys, struct, io, contextlib
import numpy as np
import bpy
OUT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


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


def nacti(p):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.scale_length = 0.01
    with contextlib.redirect_stdout(io.StringIO()):
        bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, p))
    o = [x for x in bpy.data.objects if x.type == "MESH"]
    h = hlavicka(os.path.join(OUT, p))
    me = o[0].data
    V = np.array([o[0].matrix_world @ x.co for x in me.vertices])
    e = []
    if len(o) != 1: e.append("víc objektů")
    if (h["UpAxis"], h["UpAxisSign"], h["FrontAxis"], h["FrontAxisSign"], h["CoordAxis"], h["CoordAxisSign"], h["UnitScaleFactor"]) != (2, 1, 1, -1, 0, 1, 1.0): e.append(f"osy {h}")
    if len(me.polygons) > 60000: e.append("moc trojúhelníků")
    if any(len(q.vertices) != 3 for q in me.polygons): e.append("n-úhelníky")
    if not me.has_custom_normals: e.append("bez normál")
    n = np.array([c.vector for c in me.corner_normals]).reshape(-1, 3, 3)
    pn = np.array([q.normal for q in me.polygons])
    bad = (np.einsum("ij,ij->i", n.sum(1), pn) < 0).mean()
    if bad > .002: e.append(f"obrácené normály {bad:.2%}")
    return V, len(me.polygons), [m.name for m in me.materials], e


def mech(v):
    """Měchy: váhy na koncích, délka podle mezery, ohnutí kostí musí odpovídat vzorci a konce sedět na článcích."""
    from mathutils import Matrix
    from mech import ohni
    e = []
    for n, q in enumerate(v["klouby"]):
        a, b = (v["clanky"][k] for k in q["clanky"])
        if abs(q["osa_predni_cm"][0] + a["delka_cm"] / 2 + a["mezera_cm"] / 2) > 1.1 or abs(q["osa_zadni_cm"][0] - b["delka_cm"] / 2 - a["mezera_cm"] / 2) > 1.1: e.append(f"kloub {n}: osa není uprostřed mezery")
        V, t, m, x = nacti(q["mech"])
        e += [f"{q['mech']}: {y}" for y in x]
        ob = next(o for o in bpy.data.objects if o.type == "MESH"); ao = next(o for o in bpy.data.objects if o.type == "ARMATURE")
        u = np.zeros(len(V))
        lay = ob.data.uv_layers["ohyb"].data
        for l in ob.data.loops:
            u[l.vertex_index] = lay[l.index].uv[0]
        if abs(np.ptp(V[:, 0]) - q["delka_mechu_cm"]) > .2 or abs(q["delka_mechu_cm"] - a["mezera_cm"]) > 1.1: e.append(f"{q['mech']}: délka {np.ptp(V[:, 0]):.1f}")
        if u[V[:, 0] > V[:, 0].max() - .1].max() > .001 or u[V[:, 0] < V[:, 0].min() + .1].min() < .999: e.append(f"{q['mech']}: váhy na koncích")
        pb = ao.pose.bones["zadni"]
        pb.matrix = ao.matrix_world.inverted() @ Matrix.Rotation(-np.radians(30), 4, "Z") @ ao.matrix_world @ pb.bone.matrix_local
        bpy.context.view_layer.update()
        ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
        W = np.array([ob.matrix_world @ x.co for x in ev.data.vertices])
        f = np.array([1, -1, 1])
        if np.abs(W - ohni(V * f, u, 30) * f).max() > .05: e.append(f"{q['mech']}: kosti neodpovídají vzorci")
    return e


def rozlozeny(c, V, vpredu, vzadu):
    """Díly pro zblízka: složené podle katalogu musí dát stejný obrys jako model z jednoho kusu."""
    d = c["detail"]
    e, body, T = [], [], 0
    hot = {}

    def dil(p):
        if p not in hot:
            hot[p] = nacti(p)
            e.extend(f"{p}: {x}" for x in hot[p][3])
        return hot[p]
    for key in ("karoserie", "skla", "interier"):
        if key in d:
            v, t, m, _ = dil(d[key]); T += t
            if key != "interier":
                body.append(v)
            else:
                iv = v
            if key != "skla" and "sklo" in m and key == "interier": e.append("sklo v interiéru")
    for q in d["kola"]:
        v, t, *_ = dil(q["fbx"]); T += t
        r = np.hypot(v[:, 0], v[:, 2]).max()
        if np.abs(v[:, [0, 2]].max(0) + v[:, [0, 2]].min(0)).max() > 1 or not -1 < r - q["polomer_cm"] < 4: e.append(f"kolo {q['fbx']} mimo osu (r {r:.1f})")
        body.append(v + np.array([1, -1, 1]) * q["poloha_cm"])
    for q in d["podvozky"]:
        v, t, *_ = dil(q["fbx"]); T += t
        body.append(v + np.array([1, -1, 1]) * q["poloha_cm"])
    for q in d["dvere"]:
        for k in q["kridla"]:
            v, t, *_ = dil(k["fbx"]); T += t
            o = k["otevreni"]
            if o[0]["t"] != 0 or o[-1]["t"] != 1 or any(o[0]["posun_cm"]) or o[0]["yaw"]: e.append("klíče dveří")
            body.append(v + np.array([1, -1, 1]) * k["poloha_cm"])
    B = np.vstack(body)
    jen = np.array([not vzadu, 1, 1, not vpredu, 1, 1])      # u kloubu má model z jednoho kusu navíc válec, rozložený točnu
    r = np.abs(np.r_[B.min(0) - V.min(0), B.max(0) - V.max(0)]) * jen
    if r.max() > 3: e.append(f"složený vůz má jiný obrys: {np.round(r, 1)}")
    r = np.r_[B.min(0) - iv.min(0), iv.max(0) - B.max(0)] * jen
    if (r > 0).any(): e.append(f"interiér přesahuje karoserii: {np.round(r, 1)}")
    return e, T


if __name__ == "__main__":
    chyb = 0
    ids = [a for a in sys.argv[1:] if not a.startswith("--")]
    for v in json.load(open(os.path.join(OUT, "katalog.json"))):
        if ids and v["id"] not in ids:
            continue
        for i, c in enumerate(v["clanky"]):
            V, t, m, e = nacti(c["fbx"])
            lo, hi = V.min(0), V.max(0)
            skrin = V[(np.abs(V[:, 1]) > 105) & (V[:, 2] < 300)]
            if not -3.5 < lo[2] < (12 if "podvozky_x_cm" in c or "napravy_x_cm" in c else 45): e.append(f"země {lo[2]:.1f}")
            T = 0
            if "detail" in c and "--jen-celek" not in sys.argv:
                e2, T = rozlozeny(c, V, i > 0, i + 1 < len(v["clanky"]))
                e += e2
            chyb += bool(e)
            print(f"{c['fbx']:22} délka {hi[0]-lo[0]:7.1f}  šířka {np.ptp(skrin[:,1]):6.1f}  výška {hi[2]:6.1f}  zem {lo[2]:5.1f}  troj. {t:6d}  z dílů {T:6d}  mat. {len(m):2d}  {'CHYBA: ' + '; '.join(e) if e else 'v pořádku'}", flush=True)
        if "klouby" in v and "--jen-celek" not in sys.argv:
            e = mech(v)
            chyb += bool(e)
            print(f"{v['id']:9} měchy: {len(v['klouby'])}  {'CHYBA: ' + '; '.join(e) if e else 'v pořádku'}", flush=True)
    sys.exit(bool(chyb))
