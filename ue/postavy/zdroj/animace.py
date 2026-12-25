"""Animace z Quaternius Universal Animation Library 1 a 2 (CC0) převedené na společnou kostru.
Vstup: cesty k AL_Standard.fbx a UAL2_Standard.glb v proměnných UAL1 a UAL2. Výstup: animace_data/*.npz a ../animace/A_*.fbx
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
import anim_data, tvorba
FPS = 30
# jméno: (knihovna, zdrojová akce, od, do snímek [None = celé], smyčka)
ANIM = {
    "Idle": (1, "Idle_Loop", None, True), "Walk": (1, "Walk_Loop", None, True), "Run": (1, "Jog_Fwd_Loop", None, True), "Sprint": (1, "Sprint_Loop", None, True),
    "JumpStart": (1, "Jump_Start", None, False), "JumpLoop": (1, "Jump_Loop", None, True), "JumpLand": (1, "Jump_Land", None, False),
    "Interact": (1, "Interact", None, False), "Talk": (1, "Idle_Talking_Loop", None, True), "Drive": (1, "Driving_Loop", None, True),
    "Sit": (1, "Sitting_Idle_Loop", None, True), "Repair": (1, "Fixing_Kneeling", None, False), "PickUp": (1, "PickUp_Table", None, False),
    "Phone": (2, "Idle_TalkingPhone_Loop", None, True), "Carry": (2, "Walk_Carry_Loop", None, True), "Yes": (2, "Yes", None, False), "No": (2, "Idle_No_Loop", None, True),
    "Wait": (2, "Idle_FoldArms_Loop", None, True), "Dance": (1, "Dance_Loop", None, True),
    "SitDown": (1, "Sitting_Enter", None, False), "StandUp": (1, "Sitting_Exit", None, False), "SitTalk": (1, "Sitting_Talking_Loop", None, True), "WalkFormal": (1, "Walk_Formal_Loop", None, True),
    "Push": (1, "Push_Loop", None, True), "LeanRail": (2, "Idle_Rail_Loop", None, True), "OpenToolbox": (2, "Chest_Open", None, False),
}
UCEL = {"Idle": "klid ve stoje", "Walk": "chůze", "Run": "běh", "Sprint": "sprint", "JumpStart": "odraz", "JumpLoop": "let vzduchem", "JumpLand": "dopad", "Interact": "stisk tlačítka, použití věci", "Talk": "rozhovor", "Drive": "řízení auta rovně", "Sit": "sezení",
        "Repair": "klekne, opraví a vstane", "PickUp": "zvednutí věci ze stolu", "Phone": "telefonování ve stoje", "Carry": "nesení krabice", "Yes": "souhlas", "No": "nesouhlas", "Wait": "čekání se založenýma rukama", "Dance": "tanec",
        "SitDown": "sednutí ze stoje, navazuje na Idle a Sit", "StandUp": "vstávání, navazuje na Sit a Idle", "SitTalk": "rozhovor vsedě", "WalkFormal": "klidná vzpřímená chůze, chodci v obleku", "Push": "tlačení těžké věci nebo zaseklého vozíku",
        "LeanRail": "opření o zábradlí, čekání na mostě nebo na zastávce", "OpenToolbox": "sehne se a otevře bednu s nářadím"}
# úprava postoje: (záda nahoru °, hlava nahoru °, šířka stoje) – knihovní pózy jsou bojovnější, než se hodí pro technika
POSTOJ = {"Idle": (9, 11, .5), "Talk": (9, 11, .5), "Phone": (9, 9, .5), "Wait": (9, 9, .5), "Yes": (9, 10, .5), "No": (9, 14, .5), "Dance": (5, 6, 1), "Interact": (6, 6, .8),
          "Walk": (11, 12, .85), "Carry": (6, 6, .85), "Run": (18, 15, 1), "Sprint": (14, 12, 1), "JumpStart": (6, 6, 1), "JumpLoop": (6, 8, 1), "JumpLand": (4, 4, 1),
          "WalkFormal": (8, 8, .85)}
NAVAZ = {"SitDown": ("Idle", "Sit"), "StandUp": ("Sit", "Idle"), "OpenToolbox": ("Idle", "Idle")}      # začátek a konec plynule navázat na tyto klipy
DIR = os.path.join(HERE, "animace_data"); FB = os.path.join(OUT, "animace"); os.makedirs(DIR, exist_ok=True); os.makedirs(FB, exist_ok=True)


def zdroj(lib):
    clean_scene(); bpy.context.scene.render.fps = 30
    if lib == 1: bpy.ops.import_scene.fbx(filepath=os.environ["UAL1"])
    else: bpy.ops.import_scene.gltf(filepath=os.environ["UAL2"])
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    acts = {re.sub(r"_Armature$", "", a.name.split("|")[-1]): a for a in bpy.data.actions}
    return rig, acts


def sample(rig, act):
    rig.animation_data_create()
    for t in list(rig.animation_data.nla_tracks): rig.animation_data.nla_tracks.remove(t)
    rig.animation_data.action = act; s, e = act.frame_range; n = int(round(e - s)) + 1; sc = bpy.context.scene; R = []
    for i in range(n):
        f = s + i; sc.frame_set(int(f), subframe=f - int(f)); R.append([np.array(rig.matrix_world @ pb.matrix) for pb in rig.pose.bones])
    return np.array(R)


def swing(a, b):
    return np.array(Vector(a).rotation_difference(Vector(b)).to_matrix())


def rot(M):
    M = M[..., :3, :3]; U, _, V = np.linalg.svd(M); return U @ V


def preved(rig, R, master, postoj=(0, 0, 1)):
    """R: snímky × kosti × 4×4 (svět). Vrátí lokální kvaterniony a posun pánve pro společnou kostru."""
    sn = [b.name for b in rig.data.bones]; low = {n.lower(): i for i, n in enumerate(sn)}
    rest = np.array([np.array(rig.matrix_world @ b.matrix_local) for b in rig.data.bones])
    Mm = {b["name"]: np.array(b["matrix"]) for b in master}; par = {b["name"]: b["parent"] for b in master}
    child = {"clavicle": "upperarm", "upperarm": "lowerarm", "lowerarm": "hand", "hand": "middle_01", "thigh": "calf", "calf": "foot"}
    for f in ("index", "middle", "ring", "pinky", "thumb"):
        child[f + "_01"] = f + "_02"; child[f + "_02"] = f + "_03"
    names = [b["name"] for b in master]; F = len(R); W = {}
    sp = lambda n: rest[low[n]][:3, 3]; mp = lambda n: Mm[n][:3, 3]
    leg_s = (sp("thigh_l")[2] - sp("foot_l")[2]); leg_m = np.linalg.norm(mp("thigh_l") - mp("calf_l")) + np.linalg.norm(mp("calf_l") - mp("foot_l")); k = leg_m / (np.linalg.norm(sp("thigh_l") - sp("calf_l")) + np.linalg.norm(sp("calf_l") - sp("foot_l")))
    for n in names:
        if n == "root" or n not in low:
            W[n] = None; continue
        D = rot(R[:, low[n]]) @ rot(rest[low[n]]).T                       # globální otočení proti klidové póze zdroje
        st, sfx = (n[:-2], n[-2:]) if n[-2:] in ("_l", "_r") else (n, "")
        A = np.eye(3)
        if st in child and st != "clavicle":
            c = child[st] + sfx; A = swing(mp(c) - mp(n), sp(c) - sp(n))
        elif st.endswith("_03") and st[:-3] in ("index", "middle", "ring", "pinky", "thumb"):
            c = st[:-3] + "_02" + sfx; A = swing(mp(n) - mp(c), sp(n) - sp(c))
        up = {"spine_01": .3 * postoj[0], "spine_02": .65 * postoj[0], "spine_03": postoj[0], "neck_01": (postoj[0] + postoj[1]) / 2, "head": postoj[1], "clavicle": postoj[0] * .8}.get(st, 0)
        W[n] = np.array(Matrix.Rotation(-math.radians(up), 3, "X")) @ D @ A @ rot(Mm[n])
    # pozice kloubů dopřednou kinematikou, pánev podle zdroje v poměru délky nohou
    P = {"root": np.zeros((F, 3))}; Wr = {"root": np.repeat(rot(Mm["root"])[None], F, 0)}
    src_p = R[:, low["pelvis"], :3, 3]; hip_s = (R[:, low["thigh_l"], :3, 3] + R[:, low["thigh_r"], :3, 3]) / 2
    for n in names:
        if n == "root": continue
        p = par[n]
        if W[n] is None: W[n] = Wr[p] @ (rot(Mm[p]).T @ rot(Mm[n]))
        Wr[n] = W[n]
        if n == "pelvis":
            off = np.einsum("fij,j->fi", Wr[n] @ rot(Mm[n]).T, (mp("thigh_l") + mp("thigh_r")) / 2 - mp(n))
            ank_s = (sp("foot_l")[2]); ank_m = mp("foot_l")[2]
            h = hip_s.copy(); fl, fr = (R[:, low["foot" + q], :3, 3].copy() for q in ("_l", "_r")); wd = postoj[2]
            c0 = [np.linalg.norm(q - hip_s, axis=1) for q in (fl, fr)]
            if wd != 1:                                                   # užší stoj a pánev o to výš, aby kolena zůstala stejně propnutá
                for q in (fl, fr):
                    q[:, 0] = hip_s[:, 0] + (q[:, 0] - hip_s[:, 0]) * wd
                    if wd <= .5: q[:, 1] = hip_s[:, 1] + (q[:, 1] - hip_s[:, 1]) * .6
                up_ = [np.sqrt(np.maximum(c ** 2 - ((q - hip_s)[:, :2] ** 2).sum(1), 0)) - (hip_s[:, 2] - q[:, 2]) for c, q in zip(c0, (fl, fr))]
                h[:, 2] += np.minimum(*up_)
            FT = {"_l": fl, "_r": fr}; h[:, 2] = (h[:, 2] - ank_s) * k + ank_m; h[:, :2] *= k; P[n] = h - off
        else:
            P[n] = P[p] + np.einsum("fij,j->fi", Wr[p] @ rot(Mm[p]).T, mp(n) - mp(p))
    # nohy: dvoukostní IK, kotník přesně tam, kde ho má zdroj (žádné klouzání ani propadání)
    for s in ("_l", "_r"):
        t = FT[s].copy(); t[:, 2] = (t[:, 2] - sp("foot" + s)[2]) * k + mp("foot" + s)[2]; t[:, :2] *= k
        a, b, c = "thigh" + s, "calf" + s, "foot" + s; l1 = np.linalg.norm(mp(b) - mp(a)); l2 = np.linalg.norm(mp(c) - mp(b))
        for f in range(F):
            A0, B0, C0 = P[a][f], P[b][f], P[c][f]; d = t[f] - A0; L = np.linalg.norm(d); L = min(L, (l1 + l2) * .9995); d = d / np.linalg.norm(d)
            pole = B0 - A0; pole = pole - d * (pole @ d); pn = np.linalg.norm(pole); fw = Wr["pelvis"][f] @ rot(Mm["pelvis"]).T @ np.array([0, -1., 0]); fw = fw - d * (fw @ d); fw /= np.linalg.norm(fw)
            pole = pole / pn if pn > .02 else fw; pole = pole + fw * .15 if pn > .02 else pole; pole = pole - d * (pole @ d); pole /= np.linalg.norm(pole)
            x = (l1 * l1 - l2 * l2 + L * L) / (2 * L); y = math.sqrt(max(l1 * l1 - x * x, 0)); B1 = A0 + d * x + pole * y; C1 = A0 + d * L
            Wr[a][f] = swing(B0 - A0, B1 - A0) @ Wr[a][f]; Wr[b][f] = swing(C0 - B0, C1 - B1) @ Wr[b][f]; P[b][f] = B1; P[c][f] = C1
    Q = np.zeros((F, len(names), 4)); Lp = np.zeros((F, len(names), 3)); Q[..., 0] = 1
    for i, n in enumerate(names):
        if n == "root": continue
        p = par[n]; rl = rot(Mm[p]).T @ rot(Mm[n]); B = np.transpose(rl)[None] @ np.transpose(Wr[p], (0, 2, 1)) @ Wr[n]
        prev = None
        for f in range(F):
            q = Matrix(B[f]).to_quaternion()
            if prev is not None and q.dot(prev) < 0: q.negate()
            Q[f, i] = q; prev = q
    i = names.index("pelvis"); Lp[:, i] = np.einsum("ij,fj->fi", rot(Mm["pelvis"]).T, P["pelvis"] - mp("pelvis"))
    return names, Q, Lp


def navaz(Q, L, zac, kon, n=12):
    F = len(Q); u = np.arange(F)
    for jm, w in ((zac, 1 - u / n), (kon, 1 - (F - 1 - u) / n)):
        d = np.load(anim_data.path(jm)); w = np.clip(w, 0, 1); w = (w * w * (3 - 2 * w))[:, None, None]; q = np.where((Q * d["rot"][0]).sum(-1, keepdims=True) < 0, -1, 1) * d["rot"][0]; Q = Q * (1 - w) + q * w; Q /= np.linalg.norm(Q, axis=-1, keepdims=True); L = L * (1 - w) + d["loc"][0] * w
    return Q, L


if __name__ == "__main__":
    master = load_master(); chce = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else list(ANIM) + list(tvorba.S); D = {}
    for lib in (1, 2):
        sel = [n for n in chce if n in ANIM and ANIM[n][0] == lib]
        if not sel: continue
        rig, acts = zdroj(lib)
        for n in sel:
            names, Q, L = preved(rig, sample(rig, acts[ANIM[n][1]]), master, POSTOJ.get(n, (0, 0, 1)))
            if n in NAVAZ: Q, L = navaz(Q, L, *NAVAZ[n])
            if ANIM[n][3]:                                               # smyčka: poslední snímek = první
                d = abs((Q[0] * Q[-1]).sum(-1)).min(); print("SMYCKA", n, "shoda", round(float(d), 4))
            np.savez_compressed(anim_data.path(n), bones=np.array(names), rot=Q.astype(np.float32), loc=L.astype(np.float32)); D[n] = len(Q)
    for n in chce:                                                       # vlastní animace složené ze základních klipů
        if n in tvorba.S: tvorba.S[n][0]().uloz(n)
        if n in tvorba.UPRAVY: tvorba.UPRAVY[n]().uloz(n)
    meta = {}; vse = {**{n: (a[3], UCEL[n]) for n, a in ANIM.items()}, **{n: a[1:] for n, a in tvorba.S.items()}}
    for n in chce:                                                       # FBX v centimetrech, jen kostra
        clean_scene(); sc = bpy.context.scene; sc.render.fps = FPS; sc.unit_settings.system = "METRIC"; sc.unit_settings.scale_length = .01
        rig = build_armature(master, 100.); act, F = anim_data.apply(rig, n)
        for fc in act.fcurves:
            if fc.data_path.endswith("location"):
                v = np.empty(len(fc.keyframe_points) * 2); fc.keyframe_points.foreach_get("co", v); v[1::2] *= 100; fc.keyframe_points.foreach_set("co", v); fc.update()
        sc.frame_start = 1; sc.frame_end = F; act.name = "A_" + n; export_fbx(os.path.join(FB, "A_" + n + ".fbx"), [rig], anim=True, zjednodusit=.1)
        meta[n] = dict(soubor=f"animace/A_{n}.fbx", snimky=F, delka_s=round((F - 1) / FPS, 3), smycka=vse[n][0], k_cemu=vse[n][1])
        if n in tvorba.VEC: meta[n]["v_ruce"] = [dict(model=f"SM_{v}", kost="hand_" + r) for v, r in tvorba.VEC[n]]
        if n in tvorba.MISTO: meta[n]["okoli_cm"] = {k: [round(q, 1) for q in v] if isinstance(v, list) else round(v, 1) for k, v in tvorba.MISTO[n].items()}
    p = os.path.join(FB, "animace.json"); old = json.load(open(p)) if os.path.exists(p) else {}
    old.update(meta); json.dump({k: old[k] for k in vse if k in old}, open(p, "w"), indent=1, ensure_ascii=False); print("ANIMACE", D)
