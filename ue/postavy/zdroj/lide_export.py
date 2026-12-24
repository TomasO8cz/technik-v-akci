"""Náhodní lidé ven do her: ../lide.json (kdo, jaké barvy, kde a jak se hýbe) a ../gltf/lide*.glb pro HTML verzi.
Spuštění: blender -b -P lide_export.py -- [json] [gltf]   (glTF potřebuje gltfpack v proměnné GLTFPACK)
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import json, subprocess, tempfile, shutil
import numpy as np
import lide_seznam as LS

H = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.dirname(H); W = os.environ.get("POSTAVY_WORK", os.path.join(H, "_prace"))


def rychlosti():
    """Skutečná rychlost chůze (m/s) z pohybu chodidla, které zrovna stojí na zemi. Podle ní nohy nekloužou."""
    from klip import JM, IX, RODIC, R0, P0, q2mat; V = {}
    for n in ("Walk", "WalkFormal", "WalkPhone", "WalkOld", "WalkHurry", "WalkBag", "WalkHappy", "WalkTired", "Run", "Carry"):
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
    "ve_voze": dict(popis="uvnitř šaliny, autobusu a trolejbusu", typy=dict(zena=29, muz=27, seniorka=12, senior=9, holka=4, kluk=4, student=14, revizor=1), sedi=[("SitRide", 55), ("SitPhone", 32), ("SitTalk", 13)], stoji=[("HoldPole", 60), ("HoldBar", 30), ("Phone", 10)], brzdeni="HoldBrake", nastup=["Walk", "Validate"], prednost_sedadla=["seniorka", "senior"], obsazenost=dict(rano=(.5, .95), den=(.2, .6), vecer=(.05, .3))),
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
    n = 1
    for x in L:
        k = 1
        for b in x["barvy"].values(): k *= len(b)
        n += k
    J["kombinaci"] = n; json.dump(J, open(os.path.join(OUT, "lide.json"), "w"), indent=1, ensure_ascii=False); print("HOTOVO lide.json", len(L), "lidí,", n, "barevných kombinací, rychlosti", ry)


def napis_gltf():
    from lib import bpy, build_armature, load_master, Matrix
    from PIL import Image
    from gltf import uprav, cti
    bpy.ops.wm.read_factory_settings(use_empty=True); tmp = tempfile.mkdtemp(); sc = bpy.context.scene; rig = build_armature(load_master()); obr = os.path.join(tmp, "T_Lide.jpg"); Image.open(os.path.join(OUT, "textury", "T_Lide_BC.jpg")).resize((2048, 2048), Image.LANCZOS).save(obr, quality=88)
    m = bpy.data.materials.new("M_Lide"); m.use_nodes = True; nt = m.node_tree; p = nt.nodes["Principled BSDF"]; t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(obr); nt.links.new(t.outputs[0], p.inputs["Base Color"]); p.inputs["Roughness"].default_value = .82; m.use_backface_culling = True
    for k in LS.LIDE:
        with bpy.data.libraries.load(os.path.join(W, "lide_" + k + ".blend")) as (src, dst): dst.objects = [n for n in src.objects if n.startswith("SK_Lide")]
        o = dst.objects[0]; sc.collection.objects.link(o); o.name = k; o.data.name = k; o.data.materials.clear(); o.data.materials.append(m); o.parent = rig; o.modifiers.clear(); o.modifiers.new("Armature", "ARMATURE").object = rig
    hr = os.path.join(tmp, "a.glb"); kw = dict(filepath=hr, export_format="GLB", export_animations=False, export_yup=True, export_apply=False, export_skins=True, export_morph=False, export_extras=False)
    try: bpy.ops.export_scene.gltf(**kw, export_vertex_color="ACTIVE")
    except TypeError: bpy.ops.export_scene.gltf(**kw)
    def mat(J):
        for q in J["materials"]: q["doubleSided"] = False; q.pop("alphaMode", None)
    uprav(hr, mat); J, _ = cti(hr); print("atributy", list(J["meshes"][0]["primitives"][0]["attributes"]))
    def bez_textury(J):
        for q in J["materials"]: q["pbrMetallicRoughness"].pop("baseColorTexture", None)
        for x in ("textures", "images", "samplers"): J.pop(x, None)
    for i, (jm, par) in enumerate((("lide", ["-si", ".42"]), ("lide_l1", ["-si", ".14"]), ("lide_l2", ["-si", ".045", "-sa"]))):
        if i == 1: uprav(hr, bez_textury)
        cil = os.path.join(OUT, "gltf", jm + ".glb"); r = subprocess.run([os.environ["GLTFPACK"], "-i", hr, "-o", cil, "-kn", "-km", "-kv", "-vtf", *par], capture_output=True, text=True)
        if r.returncode: raise RuntimeError(r.stdout + r.stderr)
        J, _ = cti(cil); tr = [sum(J["accessors"][q["indices"]]["count"] for q in m["primitives"]) // 3 for m in J["meshes"]]; print("HOTOVO", jm + ".glb", os.path.getsize(cil) // 1024, "kB", len(tr), "lidí, trojúhelníků na člověka", min(tr), "až", max(tr), "materiálů", len(J["materials"]), list(J["meshes"][0]["primitives"][0]["attributes"]), J.get("extensionsUsed"))
    shutil.rmtree(tmp)


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []; a = a or ["json", "gltf"]
    if "json" in a: napis_json()
    if "gltf" in a: napis_gltf()
