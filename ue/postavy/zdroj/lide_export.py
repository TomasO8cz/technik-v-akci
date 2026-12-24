"""Náhodní lidé ven do her: ../lide.json (kdo, jaké barvy, kde a jak se hýbe) a ../gltf/lide*.glb pro HTML verzi.
Pro UE navíc zjednodušené verze ../lide/lod/SK_Lide_X_LOD1.fbx a _LOD2.fbx.
Spuštění: blender -b -P lide_export.py -- [json] [gltf] [lod [id…]]   (glTF potřebuje gltfpack v proměnné GLTFPACK)
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import json, subprocess, tempfile, shutil
import numpy as np
import lide_seznam as LS

H = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.dirname(H); W = os.environ.get("POSTAVY_WORK", os.path.join(H, "_prace"))


def rychlosti():
    """Skutečná rychlost chůze (m/s) z pohybu chodidla, které zrovna stojí na zemi. Podle ní nohy nekloužou."""
    from klip import JM, IX, RODIC, R0, P0, q2mat; V = {}
    for n in ("Walk", "WalkFormal", "WalkPhone", "WalkOld", "WalkHurry", "WalkBag", "WalkHappy", "WalkTired", "Run", "Carry", "RideWalk"):
        d = np.load(os.path.join(H, "animace_data", n + ".npz")); ii = [list(d["bones"]).index(b) for b in JM]; Q = d["rot"][:, ii].astype(float); L = d["loc"][:, IX["pelvis"]].astype(float); F = len(Q); R = np.zeros((F, len(JM), 3, 3)); P = np.zeros((F, len(JM), 3))
        for i in range(len(JM)):
            p = RODIC[i]; q = q2mat(Q[:, i])
            if p < 0: R[:, i] = R0[i] @ q; P[:, i] = P0[i]; continue
            t = R0[p].T @ (P0[i] - P0[p]) + ((R0[p].T @ R0[i] @ L.T).T if JM[i] == "pelvis" else 0); P[:, i] = P[:, p] + np.einsum("fij,fj->fi", R[:, p], np.broadcast_to(t, (F, 3))); R[:, i] = R[:, p] @ (R0[p].T @ R0[i]) @ q
        v = []
        for b in ("ball_l", "ball_r"): p = P[:, IX[b]]; m = p[:, 2] < np.percentile(p[:, 2], 30); v.append(np.median((np.gradient(p[:, 1]) * 30)[m]))
        V[n] = round(float(np.mean(v)), 2)
    return V


# chůze: (pohyb, váha, skutečná rychlost chodce od–do v m/s)
CHUZE = {
    "zena": [("Walk", 45, 1.05, 1.35), ("WalkPhone", 15, .95, 1.15), ("WalkHurry", 14, 1.45, 1.75), ("WalkBag", 12, 1.0, 1.25), ("WalkHappy", 8, 1.1, 1.35), ("WalkTired", 6, .75, .95)],
    "muz": [("Walk", 40, 1.1, 1.4), ("WalkFormal", 12, 1.05, 1.3), ("WalkPhone", 14, .95, 1.15), ("WalkHurry", 16, 1.5, 1.85), ("WalkBag", 10, 1.05, 1.3), ("WalkTired", 8, .75, .95)],
    "seniorka": [("WalkOld", 60, .40, .55), ("WalkTired", 25, .65, .85), ("WalkBag", 15, .75, .95)], "senior": [("WalkOld", 60, .40, .55), ("WalkTired", 30, .65, .85), ("WalkFormal", 10, .8, .95)],
    "holka": [("WalkHappy", 50, .85, 1.1), ("Walk", 40, .8, 1.0), ("Run", 10, 2.6, 3.2)], "kluk": [("WalkHappy", 40, .85, 1.1), ("Walk", 45, .8, 1.0), ("Run", 15, 2.6, 3.2)],
    "student": [("Walk", 35, 1.1, 1.35), ("WalkPhone", 35, .95, 1.15), ("WalkHappy", 15, 1.1, 1.35), ("WalkTired", 10, .75, .95), ("WalkHurry", 5, 1.5, 1.8)],
    "ridic": [("WalkFormal", 60, 1.0, 1.25), ("WalkTired", 40, .75, .95)], "revizor": [("WalkFormal", 100, .85, 1.1)], "prodavac": [("Walk", 100, .9, 1.2)], "straznik": [("WalkFormal", 100, .85, 1.1)], "delnik": [("Walk", 60, .95, 1.2), ("Carry", 40, .6, .75)],
}
MERITKO = dict(zena=(.92, .99), muz=(.97, 1.05), seniorka=(.87, .94), senior=(.92, .99), holka=(.66, .82), kluk=(.66, .84), student=(.95, 1.03), ridic=(.96, 1.03), revizor=(.95, 1.03), prodavac=(.94, 1.02), straznik=(.98, 1.05), delnik=(.96, 1.04))
VAHY = dict(chodnik=dict(zena=30, muz=30, seniorka=8, senior=8, holka=3, kluk=3, student=14, delnik=2, straznik=1, prodavac=1))
MISTA = {
    "chodnik": dict(popis="ulice a chodníky", typy=VAHY["chodnik"], chodi=.93, na_100m=5, stoji=[("Phone", 40), ("LookAround", 25), ("Talk", 20), ("CheckWatch", 15)], dvojice=.12),
    "zastavka": dict(popis="nástupiště a okolí označníku", typy=dict(zena=30, muz=28, seniorka=12, senior=9, holka=3, kluk=3, student=15), chodi=.12, pocet=(1, 9), stoji=[("Wait", 28), ("Phone", 28), ("LookAround", 14), ("CheckWatch", 10), ("Idle", 8), ("HandsOnHips", 4), ("Drink", 4), ("Stretch", 2)], dvojice=.18, prijezd=[("LookAround", 70), ("Hail", 10), ("Point", 20)], jen_smyslene="Hail jen u zastávky na znamení a jen jeden člověk"),
    "ve_voze": dict(popis="uvnitř šaliny, autobusu a trolejbusu", typy=dict(zena=29, muz=27, seniorka=12, senior=9, holka=4, kluk=4, student=14, revizor=1), sedi=[("SitRide", 52), ("SitPhone", 30), ("SitTalk", 12), ("SitDoze", 6)], stoji=[("HoldPole", 34), ("HoldPoleL", 26), ("HoldBar", 20), ("HoldSeat", 14), ("Phone", 6)], brzdeni="HoldBrake", nastup=["Walk", "Validate"], schody=["StairsUp", "StairsDown"], ulicka="RideWalk", k_oknu=["SideStepL", "SideStepR"], otocka=["TurnL", "TurnR"], usednuti=["SitDown", "StandUp"], prednost_sedadla=["seniorka", "senior"], obsazenost=dict(rano=(.5, .95), den=(.2, .6), vecer=(.05, .3))),
    "namesti": dict(popis="náměstí Svobody, Zelný trh, nádraží, trhy", typy=dict(zena=30, muz=29, seniorka=8, senior=8, holka=5, kluk=5, student=12, straznik=2, delnik=1), chodi=.62, na_100m2=1.2, stoji=[("Talk", 22), ("Listen", 14), ("Phone", 18), ("LookAround", 14), ("Laugh", 8), ("Drink", 10), ("Point", 5), ("Clap", 3), ("Explain", 6)], dvojice=.35),
    "u_skoly": dict(popis="do 80 m od školy", typy=dict(student=48, holka=14, kluk=14, zena=12, muz=9, seniorka=3), chodi=.55, casy=["7:20-8:05", "12:30-15:30"], stoji=[("Talk", 26), ("Phone", 24), ("Laugh", 14), ("Listen", 12), ("Wave", 8), ("Shrug", 5), ("Drink", 6), ("LookAround", 5)], dvojice=.5),
    "obchod": dict(popis="před obchodem a u pultu", typy=dict(zena=36, muz=28, seniorka=14, senior=8, student=9, prodavac=5), chodi=.5, stoji=[("LookAround", 40), ("Phone", 25), ("Talk", 20), ("Think", 15)], dvojice=.2),
    "stavba": dict(popis="výkopy a opravy sítí", typy=dict(delnik=100), chodi=.3, pocet=(2, 4), stoji=[("RepairLoop", 30), ("CablePull", 20), ("HandsOnHips", 15), ("Point", 15), ("Drill", 10), ("Drink", 10)], dvojice=0),
}
PRACE = {
    "ridic": dict(kde="v kabině vozu DPMB, na konečné vedle vozu", pohyby=dict(salina="DriveTram", autobus="DriveBus", trolejbus="DriveBus"), prestavka=["Drink", "Phone", "Stretch", "Talk"]),
    "revizor": dict(kde="ve voze, dvojice, nejvýš v jednom z dvaceti spojů", pohyby=["WalkFormal", "Talk", "Listen", "Yes", "No", "HoldPole"]),
    "prodavac": dict(kde="za pultem nebo před obchodem", pohyby=["Idle", "Talk", "Explain", "Yes", "Wave", "HandsOnHips"]),
    "straznik": dict(kde="náměstí, okolí nádraží, u školy na přechodu", pohyby=["WalkFormal", "LookAround", "HandsOnHips", "Talk", "Point", "Salute"]),
    "delnik": dict(kde="výkopy, opravy tratí a rozvaděčů", pohyby=["RepairLoop", "CablePull", "Drill", "Carry", "Point"]),
}


VECI = ("SM_Mobil", "SM_Hrnek", "SM_Hulka", "SM_Kufrik", "SM_Sroubovak", "SM_Vrtacka", "SM_Karta", "SM_Tablet")      # co lidé v davu drží


def hexa(c): return "#" + "".join("%02x" % round(255 * (12.92 * v if v <= .0031308 else 1.055 * v ** (1 / 2.4) - .055)) for v in c)


def napis_json():
    L = []; ry = rychlosti()
    for k, s in LS.LIDE.items():
        m = json.load(open(os.path.join(W, "lide_" + k + ".json"))); b = LS.POVOLENE[k]; ob = m["oblasti"]
        barvy = {n: ["#" + x for x in b[n]] for i, n in enumerate(("vlasy", "vrch", "spodek", "doplnek"), 1) if i in ob}
        L.append(dict(id=k, typ=s["typ"], mesh=f"lide/SK_Lide_{k}.fbx", sezona=s["sezona"], barvy=barvy, oblek=bool(b["oblek"]), trojuhelniky=m["trojuhelniky"], vyska_cm=m["vyska_cm"]))
    J = dict(popis="Náhodní lidé do města. Hra vybere člověka podle místa a typu, vylosuje měřítko a barvy. Postup je v README.", textura="textury/T_Lide_BC.jpg", material="M_Lide", seda_linearni=.515, oblasti=dict(vlasy="R", vrch="G", spodek="B", doplnek="A"),
             pravidla=dict(sezona_zima=dict(zima=.92, lehke=.08), sezona_leto=dict(zima=0, lehke=1), sezona_uvnitr=dict(zima=.7, lehke=.3), stejny_clovek_nejblize_m=35, naposledy_neopakovat=14, lod_m=[0, 14, 35, 80], animace_rychlost="skutečná rychlost / (rychlost pohybu × měřítko)", deti="děti do 10 let jen ve dne a poblíž dospělého (do 6 m), večer po 20:00 vůbec", dvojice="dva lidé 0,9 m proti sobě, jeden Talk, druhý Listen, po 4 až 8 s se vystřídají"),
             rychlost_ms=ry, typy={t: dict(meritko=MERITKO[t], chuze=[dict(pohyb=a, vaha=v, od_ms=o, do_ms=d) for a, v, o, d in CHUZE[t]]) for t in CHUZE}, mista={n: {a: ([dict(pohyb=q[0], vaha=q[1]) for q in b] if a in ("stoji", "sedi", "prijezd") else b) for a, b in m.items()} for n, m in MISTA.items()}, prace=PRACE, lide=L)
    A = json.load(open(os.path.join(OUT, "animace", "animace.json"))); pouz = {a for t in CHUZE.values() for a, *_ in t} | {q[0] for m in MISTA.values() for a in ("stoji", "sedi", "prijezd") for q in m.get(a, [])}; ch = [a for a in pouz if a not in A]; assert not ch, ch
    R = json.load(open(os.path.join(OUT, "rekvizity", "rekvizity.json"))); J["veci"] = {v: [hexa(R["materialy"][m]["barva"]) for m in R["modely"][v]["sloty"]][:4] for v in VECI}
    J["v_ruce"] = {n: a["v_ruce"][0]["model"] for n, a in A.items() if a.get("v_ruce") and a["v_ruce"][0]["model"] in VECI}
    n = 1
    for x in L:
        k = 1
        for b in x["barvy"].values(): k *= len(b)
        n += k
    J["kombinaci"] = n; json.dump(J, open(os.path.join(OUT, "lide.json"), "w"), indent=1, ensure_ascii=False); print("HOTOVO lide.json", len(L), "lidí,", n, "barevných kombinací, rychlosti", ry)


def obal(V, T, k=.02):
    """Uzavřený obal: prostor se rozdělí na krychličky, zvenku se zaplaví a co zůstane suché, je člověk. Vrací body a čtverce hranice."""
    A, B, C = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]; n = np.maximum(1, np.ceil(np.maximum(np.linalg.norm(B - A, axis=1), np.linalg.norm(C - A, axis=1)) / (k * .45)).astype(int)); L = [V]
    for m in np.unique(n):
        i = n == m; u, v = np.meshgrid(np.arange(m + 1) / m, np.arange(m + 1) / m); q = u + v <= 1 + 1e-6; u, v = u[q], v[q]; L.append((A[i][:, None] + (B - A)[i][:, None] * u[None, :, None] + (C - A)[i][:, None] * v[None, :, None]).reshape(-1, 3))
    P = np.concatenate(L); lo = P.min(0) - 3 * k; I = ((P - lo) / k).astype(int); G = np.zeros(I.max(0) + 4, bool); G[tuple(I.T)] = True; ven = np.zeros_like(G); ven[0] = True
    while True:
        d = ven.copy(); d[1:] |= ven[:-1]; d[:-1] |= ven[1:]; d[:, 1:] |= ven[:, :-1]; d[:, :-1] |= ven[:, 1:]; d[:, :, 1:] |= ven[:, :, :-1]; d[:, :, :-1] |= ven[:, :, 1:]; d &= ~G
        if (d == ven).all(): break
        ven = d
    S = ~ven; Q = []; R = np.array([[[0, 0, 0], [0, 1, 0], [0, 1, 1], [0, 0, 1]], [[0, 0, 0], [0, 0, 1], [1, 0, 1], [1, 0, 0]], [[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]]])
    for o in range(3):
        a = np.moveaxis(S, o, 0); e = np.eye(3, dtype=int)[o]
        for x, sm in ((a[1:] & ~a[:-1], -1), (~a[1:] & a[:-1], 1)):
            j = np.argwhere(x); j[:, 0] += 1; j = np.insert(np.delete(j, 0, 1), o, j[:, 0], 1); f = j[:, None] + R[o]; Q.append(f if sm > 0 else f[:, ::-1])
    Q = np.concatenate(Q).reshape(-1, 3); u, i = np.unique(Q, axis=0, return_inverse=True); return u * k + lo, i.reshape(-1, 4)


def dalka(o, cil=460, k=.02):
    """Nejjednodušší verze do dálky: jeden uzavřený povrch kolem celého člověka, zjednodušený na pár set trojúhelníků. Nic neupadne a nejsou v něm díry."""
    import bpy
    from mathutils.bvhtree import BVHTree
    from mathutils.interpolate import poly_3d_calc
    global BARVY
    if "BARVY" not in globals():
        from PIL import Image
        BARVY = np.asarray(Image.open(os.path.join(OUT, "textury", "T_Lide_BC.jpg")).resize((1024, 1024), Image.BOX)).astype(float)
    me = o.data; me.calc_loop_triangles(); V = np.array([v.co for v in me.vertices]); T = np.array([t.vertices for t in me.loop_triangles]); TL = np.array([t.loops for t in me.loop_triangles]); t = BVHTree.FromPolygons(V.tolist(), T.tolist()); u = np.empty(len(me.loops) * 2, np.float32); me.uv_layers[0].data.foreach_get("uv", u); u = u.reshape(-1, 2); c = np.empty(len(me.loops) * 4, np.float32); me.color_attributes["Oblast"].data.foreach_get("color_srgb", c); c = c.reshape(-1, 4)
    vahy = [{g.group: g.weight for g in v.groups} for v in me.vertices]; bo, ct = obal(V, T, k); q = bpy.data.meshes.new("d"); q.from_pydata(bo.tolist(), [], ct.tolist()); n = bpy.data.objects.new("d", q); bpy.context.collection.objects.link(n); bpy.context.view_layer.objects.active = n; bpy.ops.object.select_all(action="DESELECT"); n.select_set(True)
    m = n.modifiers.new("r", "REMESH"); m.mode = "VOXEL"; m.voxel_size = k * .9; m.adaptivity = 0; m = n.modifiers.new("h", "SMOOTH"); m.factor = .5; m.iterations = 3; m = n.modifiers.new("s", "SHRINKWRAP"); m.target = o; m.wrap_method = "NEAREST_SURFACEPOINT"; m.wrap_mode = "ON_SURFACE"; m = n.modifiers.new("h2", "SMOOTH"); m.factor = .5; m.iterations = 1
    for x in ("r", "h", "s", "h2"): bpy.ops.object.modifier_apply(modifier=x)
    m = n.modifiers.new("d", "DECIMATE"); m.ratio = min(1, cil / sum(len(p.vertices) - 2 for p in n.data.polygons)); m.use_collapse_triangulate = True; bpy.ops.object.modifier_apply(modifier="d")
    q = n.data; N = len(q.polygons); U = np.zeros((N * 3, 2), np.float32); C = np.zeros((N * 3, 4), np.float32); H = np.array([[1, 1, 1], [4, 1, 1], [1, 4, 1], [1, 1, 4], [3, 3, 1], [1, 3, 3], [3, 1, 3]], float); H /= H.sum(1, keepdims=True)
    for p in q.polygons:                                        # barva podle většiny ze sedmi míst, ať popruh nebo obočí neobarví celou plochu
        vz = []
        for b in H @ np.array([q.vertices[i].co for i in p.vertices]):
            x, _, i, _ = t.find_nearest(b); w = poly_3d_calc([V[j] for j in T[i]], x); uv = np.array(w) @ u[TL[i]]; ob = int(c[TL[i][0]].argmax()) if c[TL[i][0]].sum() > .5 else -1; vz.append((ob, uv, BARVY[min(1023, int((1 - uv[1]) * 1024)), min(1023, int(uv[0] * 1024))]))
        ob = max(set(z[0] for z in vz), key=[z[0] for z in vz].count); s = p.loop_start
        if ob >= 0: C[s:s + 3, ob] = 1; U[s:s + 3] = (4080 / 4096, 1 - 4080 / 4096)
        else: z = [z for z in vz if z[0] < 0]; st = np.median([y[2] for y in z], 0); U[s:s + 3] = min(z, key=lambda y: np.abs(y[2] - st).sum())[1]
    q.uv_layers.new(name=me.uv_layers[0].name).data.foreach_set("uv", U.ravel()); a = q.color_attributes.new("Oblast", "BYTE_COLOR", "CORNER"); a.data.foreach_set("color_srgb", C.ravel()); q.color_attributes.active_color = a; q.color_attributes.render_color_index = 0
    for g in o.vertex_groups: n.vertex_groups.new(name=g.name)
    for v in q.vertices:
        x, _, i, _ = t.find_nearest(v.co); w = poly_3d_calc([V[j] for j in T[i]], x); s = {}
        for j, h in zip(T[i], w):
            for g, y in vahy[j].items(): s[g] = s.get(g, 0) + h * y
        for g, y in sorted(s.items(), key=lambda t: -t[1])[:4]: n.vertex_groups[g].add([v.index], y, "REPLACE")
    q.materials.append(me.materials[0]); q.shade_smooth(); return n


def napis_lod(ids):
    from lib import bpy, build_armature, load_master, Matrix, export_fbx
    D = os.path.join(OUT, "lide", "lod"); os.makedirs(D, exist_ok=True); master = load_master()
    for k in ids or LS.LIDE:
        for i in (1, 2):
            bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
            with bpy.data.libraries.load(os.path.join(W, "lide_" + k + ".blend")) as (src, dst): dst.objects = [n for n in src.objects if n.startswith("SK_Lide")]
            o = dst.objects[0]; sc.collection.objects.link(o); o.parent = None; o.modifiers.clear(); bpy.context.view_layer.objects.active = o; o.select_set(True)
            if i == 1: vse = [o]
            if i == 1 and LS.LIDE[k]["typ"] in ("delnik", "straznik"):          # reflexní pruhy jsou samostatné plošky, zjednodušení by je roztrhalo
                x0, y0, w0, h0 = np.load(os.path.join(W, "lide_atlas.npz"))["d_paleta"]; u = o.data.uv_layers[0].data; ve = lambda q: x0 <= q[0] <= x0 + w0 and y0 <= 1 - q[1] <= y0 + h0
                for q in o.data.polygons: q.select = ve(u[q.loop_start].uv)
                bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_mode(type="FACE"); bpy.ops.mesh.separate(type="SELECTED"); bpy.ops.object.mode_set(mode="OBJECT"); vse = [q for q in sc.collection.objects if q.type == "MESH"]
            if i == 1:
                tr = sum(len(p.vertices) - 2 for p in o.data.polygons); m = o.modifiers.new("d", "DECIMATE"); m.ratio = min(1, (2600 if len(vse) == 1 else 1900) / tr); bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier="d")
                if len(vse) > 1:
                    for q in vse: q.select_set(True)
                    bpy.ops.object.join()
            else: n = dalka(o); bpy.data.objects.remove(o); o = n
            for v in o.data.vertices:                              # nejvýš 4 kosti na vrchol, součet 1
                g = sorted(((e.weight, e.group) for e in v.groups), reverse=True); q = sum(w for w, _ in g[:4])
                for _, e in g[4:]: o.vertex_groups[e].remove([v.index])
                for w, e in g[:4]: o.vertex_groups[e].add([v.index], w / q, "REPLACE")
            o.name = o.data.name = "SK_Lide_" + k + f"_LOD{i}"; ma = bpy.data.materials.new("M"); o.data.materials.clear(); o.data.materials.append(ma)
            for x in list(bpy.data.materials):
                if x is not ma: bpy.data.materials.remove(x)
            ma.name = "M_Lide"; sc.unit_settings.system = "METRIC"; sc.unit_settings.scale_length = .01; o.data.transform(Matrix.Scale(100, 4)); rig = build_armature(master, 100.); o.parent = rig; o.modifiers.new("Armature", "ARMATURE").object = rig; export_fbx(os.path.join(D, o.name + ".fbx"), [rig, o])
        print("HOTOVO", k, "LOD")


def napis_gltf():
    from lib import bpy, build_armature, load_master, Matrix
    from PIL import Image
    from gltf import uprav, cti
    bpy.ops.wm.read_factory_settings(use_empty=True); tmp = tempfile.mkdtemp(); sc = bpy.context.scene; rig = build_armature(load_master()); obr = os.path.join(tmp, "T_Lide.jpg"); Image.open(os.path.join(OUT, "textury", "T_Lide_BC.jpg")).resize((2048, 2048), Image.LANCZOS).save(obr, quality=88)
    m = bpy.data.materials.new("M_Lide"); m.use_nodes = True; nt = m.node_tree; p = nt.nodes["Principled BSDF"]; t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(obr); nt.links.new(t.outputs[0], p.inputs["Base Color"]); p.inputs["Roughness"].default_value = .82; m.use_backface_culling = True
    for k in LS.LIDE:
        with bpy.data.libraries.load(os.path.join(W, "lide_" + k + ".blend")) as (src, dst): dst.objects = [n for n in src.objects if n.startswith("SK_Lide")]
        o = dst.objects[0]; sc.collection.objects.link(o); o.name = k; o.data.name = k; uvj = o.data.uv_layers[0].name; o.data.materials.clear(); o.data.materials.append(m); o.parent = rig; o.modifiers.clear(); o.modifiers.new("Armature", "ARMATURE").object = rig
    # věci do ruky jako další „lidé“ s jedinou kostí: materiály jsou oblasti, barvy k nim v lide.json
    import pomucky
    at = Image.open(os.path.join(OUT, "textury", "T_Lide_BC.jpg")); assert at.getpixel((4080, 4080)) == (189, 189, 189), "v rohu atlasu není neutrální šedá"
    for o in pomucky.udelej():
        if o.name not in VECI: bpy.data.objects.remove(o); continue
        me = o.data; r = np.array([min(q.material_index, 3) for q in me.polygons]); n = [q.loop_total for q in me.polygons]
        for u in list(me.uv_layers): me.uv_layers.remove(u)
        u = me.uv_layers.new(name=uvj); u.data.foreach_set("uv", np.tile([4080 / 4096, 1 - 4080 / 4096], len(me.loops)))
        for q in list(me.color_attributes): me.color_attributes.remove(q)
        q = me.color_attributes.new("Oblast", "BYTE_COLOR", "CORNER"); q.data.foreach_set("color_srgb", np.eye(4, dtype=np.float32)[np.repeat(r, n)].ravel()); me.color_attributes.active_color = q; me.color_attributes.render_color_index = 0
        me.polygons.foreach_set("material_index", [0] * len(n)); me.materials.clear(); me.materials.append(m); o.vertex_groups.clear(); o.vertex_groups.new(name="hand_l" if o.name in ("SM_Tablet",) else "hand_r").add(range(len(me.vertices)), 1, "REPLACE"); me.name = o.name; o.parent = rig; o.modifiers.new("Armature", "ARMATURE").object = rig
    hr = os.path.join(tmp, "a.glb"); kw = dict(filepath=hr, export_format="GLB", export_animations=False, export_yup=True, export_apply=False, export_skins=True, export_morph=False, export_extras=False)
    bpy.ops.export_scene.gltf(**kw, export_vertex_color="ACTIVE")
    def mat(J):
        for q in J["materials"]: q["doubleSided"] = False; q.pop("alphaMode", None)
    uprav(hr, mat); J, _ = cti(hr); print("atributy", list(J["meshes"][0]["primitives"][0]["attributes"]))
    def bez_textury(J):
        for q in J["materials"]: q["pbrMetallicRoughness"].pop("baseColorTexture", None)
        for x in ("textures", "images", "samplers"): J.pop(x, None)
    for i, (jm, par) in enumerate((("lide", ["-si", "0.36", "-se", "0.0025", "-sv"]), ("lide_l1", ["-si", "0.14", "-se", "0.04"]), ("lide_l2", []))):
        if i == 1: uprav(hr, bez_textury)
        if i == 2:
            for o in [o for o in sc.collection.all_objects if o.type == "MESH"]:
                if o.name not in LS.LIDE: bpy.data.objects.remove(o); continue
                k = o.name; n = dalka(o); bpy.data.objects.remove(o); n.name = k; n.data.name = k; n.parent = rig; n.modifiers.new("Armature", "ARMATURE").object = rig
            bpy.ops.export_scene.gltf(**kw, export_vertex_color="ACTIVE"); uprav(hr, mat); uprav(hr, bez_textury)
        cil = os.path.join(OUT, "gltf", jm + ".glb"); r = subprocess.run([os.environ["GLTFPACK"], "-i", hr, "-o", cil, "-kn", "-km", "-kv", "-vpf", "-vtf", *par], capture_output=True, text=True)
        if r.returncode: raise RuntimeError(r.stdout + r.stderr)
        J, _ = cti(cil); tr = [sum(J["accessors"][q["indices"]]["count"] for q in m["primitives"]) // 3 for m in J["meshes"]]; print("HOTOVO", jm + ".glb", os.path.getsize(cil) // 1024, "kB", len(tr), "lidí, trojúhelníků na člověka", min(tr), "až", max(tr), "materiálů", len(J["materials"]), list(J["meshes"][0]["primitives"][0]["attributes"]), J.get("extensionsUsed"))
    shutil.rmtree(tmp)


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []; a = a or ["json", "gltf", "lod"]
    if "json" in a: napis_json()
    if "gltf" in a: napis_gltf()
    if "lod" in a: napis_lod(a[a.index("lod") + 1:])
