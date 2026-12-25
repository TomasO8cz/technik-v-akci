"""Náhodní lidé do města: z dílů složí postavy na společné kostře. Všichni mají jeden materiál (M_Lide) a jednu texturu (T_Lide_BC).
Spuštění: blender -b -P lide.py -- <id> [<id> …]   (seznam je v lide_seznam.py, nejdřív musí proběhnout lide_atlas.py)
Barva vrcholů říká hře, co smí přebarvit: R = vlasy, G = vrchní oblečení, B = spodní oblečení, A = doplněk (čepice, šála, taška).
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
import textury as T, doplnky, skorapka
from doplnky import Kit
from skorapka import Telo, Skorapka, paprsek, hl_max, vesta
from lide_atlas import SATY, SATY_JAKO, VLASY_JAKO, LATKY, NIC, VLASY, VRCH, SPODEK, DOPLNEK, fx, fy, N

FBX = os.path.join(OUT, "lide"); os.makedirs(FBX, exist_ok=True)
_a = np.load(os.path.join(WORK, "lide_atlas.npz")); DL = {k[2:]: _a[k] for k in _a.files if k.startswith("d_")}; MAPY = {k[2:]: _a[k] for k in _a.files if k.startswith("o_")}
_kl = list(T.PALETA) + list(LATKY)


def pal_uv(n):
    i = _kl.index(n); x, y, w, h = DL["paleta"]; return (x + w * (i % 8 + .5) / 8, 1 - (y + h * (i // 8 + .5) / 8))
T.palette_uv = pal_uv; doplnky.palette_uv = pal_uv


def uvs(o):
    u = o.data.uv_layers.active.data; a = np.empty(len(u) * 2, np.float32); u.foreach_get("uv", a); return a.reshape(-1, 2)
def zapis(o, U): o.data.uv_layers.active.data.foreach_set("uv", U.astype(np.float32).ravel())
def smycky(o): return [np.arange(p.loop_start, p.loop_start + p.loop_total) for p in o.data.polygons]
def dlazdice(U, jm):
    x, y, w, h = DL[jm]; return np.c_[x + np.clip(U[:, 0], 0, 1) * w, 1 - (y + np.clip(1 - U[:, 1], 0, 1) * h)]


def oblast(o, R):
    """Oblast (jedna, nebo po plochách) se zapíše do atributu ploch."""
    a = o.data.attributes.get("oblast") or o.data.attributes.new("oblast", "INT", "FACE"); a.data.foreach_set("value", np.broadcast_to(np.asarray(R, np.int32), len(o.data.polygons)).copy())


def usporne(q):
    """Doplňky: rovné plochy sloučí (hranice barev zůstanou), jednobarevné díly potom ještě zjednoduší."""
    if "cil" in q: return zjednodus(q, q["cil"])
    U = uvs(q); jedna = np.ptp(U, 0).max() < 1e-5; n = sum(len(p.vertices) - 2 for p in q.data.polygons)
    if n < 60: return
    m = q.modifiers.new("d", "DECIMATE"); m.decimate_type = "DISSOLVE"; m.angle_limit = math.radians(7 if jedna else 11); m.delimit = {"UV"}; t = q.modifiers.new("t", "TRIANGULATE"); me = evaluated_mesh(q); q.modifiers.clear(); q.data = me
    if jedna: zjednodus(q, 420)


def smaz(o, kde):
    bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[f for f, k in zip(bm.faces[:], kde) if k], context="FACES"); bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS"); bm.to_mesh(o.data); bm.free()


def stred_uv(o):
    U = uvs(o); return np.array([U[s].mean(0) for s in smycky(o)])


# ---------------------------------------------------------------- mapování na atlas
def kuze_uv(o, k):
    c = stred_uv(o); x, y = c[:, 0], 1 - c[:, 1]; usta = ((x > .755) & (x < .93) & (y > .857)) | ((x < .156) & (y > .36) & (y < .46)) | ((y > .635) & (y < .838) & (x > .378 - (y - .622) * .63 + .012) & (x < .383 + (y - .622) * .6 - .012))
    smaz(o, usta); c = stred_uv(o); U = uvs(o); V = np.empty_like(U); hl = (c[:, 0] > .637) & (1 - c[:, 1] > .17) & (1 - c[:, 1] < .857)
    for s, h in zip(smycky(o), hl):
        u = U[s]; V[s] = dlazdice(np.c_[np.interp(u[:, 0], *fx), 1 - np.interp(1 - u[:, 1], *fy)], "oblicej_" + k) if h else dlazdice(u, "telo_" + k)
    zapis(o, V); oblast(o, NIC)


def saty_uv(o, jm, jen=None):
    jm = SATY_JAKO.get(jm, jm); R = MAPY[jm]; n = R.shape[0]; c = stred_uv(o); r = R[np.clip(((1 - c[:, 1]) * n).astype(int), 0, n - 1), np.clip((c[:, 0] * n).astype(int), 0, n - 1)].astype(int) - 1; r[r < 0] = VRCH if SATY[jm][2] == VRCH else SPODEK
    if jen is not None: smaz(o, r != jen); r = r[r == jen]
    zapis(o, dlazdice(uvs(o), "saty_" + jm)); oblast(o, r)


def vlasy_uv(o, jm):
    """Vlasy jdou bez průhlednosti: plošky, kde je v textuře vidět skrz, se smažou."""
    from PIL import Image
    f = [p for p in glob_(f"hair/{jm}") if not any(s in p.lower() for s in ("norm", "spec", "bump"))][0]; A = np.asarray(Image.open(f).convert("RGBA").resize((512, 512)))[..., 3] / 255.; U = uvs(o)
    if jm in ("short01", "short02", "short04", "afro01", "ponytail01"):
        P = []
        for s in smycky(o):
            u = U[s]; q = np.r_[[u.mean(0)], (u + u.mean(0)) / 2]; P.append(A[np.clip(((1 - q[:, 1]) * 511).astype(int), 0, 511), np.clip((q[:, 0] * 511).astype(int), 0, 511)].mean() < .42)
        smaz(o, P); U = uvs(o)
    zapis(o, dlazdice(U % 1.0 if jm == "faydaen_hair_1" else U, "vlasy_" + ("toigo_blunt_bob" if jm in VLASY_JAKO else jm))); oblast(o, VLASY)


def zkrat_vlasy(o, z, bones):
    """Dlouhé vlasy zkrátí a konce naváže na hrudník, ať při otočení hlavy neprojedou ramenem."""
    orizni(o, z, False); W = weights(o, bones); zz = np.array([v.co.z for v in o.data.vertices]); k = np.clip((zz - z) / .13, 0, 1)[:, None]; k = k * k * (3 - 2 * k); M = np.zeros_like(W); M[:, bones.index("spine_03")] = .6; M[:, bones.index("neck_01")] = .4; set_weights(o, W * k + M * (1 - k), bones)


def glob_(r):
    import glob; return sorted(glob.glob(os.path.join(DATA, r, "*.png")))


# ---------------------------------------------------------------- pláště, límce, čepice
def krk_osa(t):
    p, a, L = t.kost("neck_01"); return p, a


def obruc(t, k, out=.0, n=28, pas=.022):
    """Obvod krku (kolmo na jeho osu) ve vzdálenosti k od kloubu: body tvaru (n, 3). Začíná vepředu."""
    p, a = krk_osa(t); x = np.array([1., 0, 0]); y = np.cross(a, x); d = t.V - p; h = d @ a; s = (np.abs(h - k) < pas) & (t.w("neck_01", "head", "spine_03", "clavicle_l", "clavicle_r") > .6) & (np.abs(d[:, 0]) < .11); q = np.c_[d[s] @ x, d[s] @ y]; c = np.array([0, (q[:, 1].min() + q[:, 1].max()) / 2]); q = q - c; an = np.arctan2(q[:, 0], q[:, 1]); r = np.hypot(*q.T); R = np.zeros(n)
    if y[1] > 0: pass
    for i in range(n):
        g = i / n * 2 * math.pi; dd = np.abs((an - g + math.pi) % (2 * math.pi) - math.pi); m = dd < 2.4 * math.pi / n; R[i] = np.percentile(r[m], 85) if m.any() else np.nan
    R = np.where(np.isnan(R), np.nanmean(R), R); R = np.minimum(R, np.median(R) * (1.16 if k > .02 else 1.3))
    for _ in range(4): R = (np.roll(R, 1) + 2 * R + np.roll(R, -1)) / 4
    g = np.arange(n) / n * 2 * math.pi; R = np.minimum(R, .105) + out; return p + a * k + (c[0] + np.sin(g) * R)[:, None] * x + (c[1] + np.cos(g) * R)[:, None] * y, np.sin(g)[:, None] * x + np.cos(g)[:, None] * y, a, g, y


def tor(kit, t, k, r, barva, posun=0., vaha=(("neck_01", .55), ("spine_03", .45)), sploust=1., m=8, jm="tor", dolu=None):
    """Šála, stažená kapuce nebo límec: trubka kolem krku s proměnným poloměrem r(g), g = 0 je vpředu nebo vzadu podle osy."""
    P, ven, a, g, y = obruc(t, k, posun); vzad = (1 + np.cos(g) * (1 if y[1] > 0 else -1)) / 2; rr = r(vzad) if callable(r) else np.full(len(g), r); G = []
    dz = dolu(vzad) if dolu else np.zeros(len(g))
    for j in range(m):
        b = j / m * 2 * math.pi; G.append([tuple(P[i] + ven[i] * (rr[i] * (.85 + math.cos(b))) + a * (rr[i] * math.sin(b) * sploust) + np.array([0, 0, -dz[i]])) for i in range(len(g))])
    G.append(G[0]); bm = bmesh.new(); V = [[bm.verts.new(p) for p in row] for row in G[:-1]]
    for j in range(m):
        for i in range(len(g)): bm.faces.new((V[j][i], V[j][(i + 1) % len(g)], V[(j + 1) % m][(i + 1) % len(g)], V[(j + 1) % m][i]))
    return kit.add(bm, barva, list(vaha), jm)


def plast(kit, t, typ, hem=.86, out=.020, sukne=None, limec=.045, ramena=.004):
    """Bunda, mikina nebo kabát přes celé tělo i rukávy. sukne = výška spodního okraje kabátu."""
    z = t.V[:, 2]; ru = ("upperarm_l", "upperarm_r", "lowerarm_l", "lowerarm_r"); tr = ("pelvis", "spine_01", "spine_02", "spine_03", "clavicle_l", "clavicle_r", "neck_01"); hem0 = .93 if sukne else hem
    vyb = (t.w(*tr, *ru, "thigh_l", "thigh_r") + t.w("hand_l", "hand_r", "head") * .6 > .45) & (z > hem0 - .06); np_, na = krk_osa(t); vyb &= ~((((t.V - np_) @ na) > .07) & (np.abs(t.V[:, 0]) < .12))
    S = Skorapka(t, vyb, out, hladit=7, prilis=lambda P: .010 * np.clip((1.20 - P[:, 2]) / .3, 0, 1) * (np.abs(P[:, 0]) < .26) - ramena * np.clip((np.abs(P[:, 0]) - .11) / .06, 0, 1) * np.clip((P[:, 2] - 1.25) / .1, 0, 1))
    sr, ar, L = t.kost("lowerarm_l"); ab = lambda P: np.c_[np.abs(P[:, 0]), P[:, 1], P[:, 2]]; sr = np.array([abs(sr[0]), sr[1], sr[2]]); ar = ar * [np.sign(ar[0]), 1, 1]; ur, ua, UL = t.kost("upperarm_l"); ur = np.array([abs(ur[0]), ur[1], ur[2]]); ua = ua * [np.sign(ua[0]), 1, 1]
    iru = [t.bones.index(b) for b in ru + ("hand_l", "hand_r")]
    S.rozdel(lambda P: np.where(np.linalg.norm(ab(P) - (sr + ar * L), axis=1) < .16, L * .985 - (ab(P) - sr) @ ar, 1.), True)
    S.rozdel(lambda P: np.where((np.abs(P[:, 0]) < .30) & (paprsek(ab(P), sr, ar) > .085), P[:, 2] - hem0, 1.), True)
    S.rozdel(lambda P: np.where(np.abs(P[:, 0]) < .15, .030 - (P - np_) @ na, 1.), True)
    o = S.hotovo(kit, "latka", .012, name="plast"); W = weights(o, t.bones); V = np.array([v.co for v in o.data.vertices]); yc = V[(np.abs(V[:, 0]) < .1) & (V[:, 2] < 1.3)][:, 1].mean(); top = 1.50; dole = sukne or hem
    dily = [o]
    if sukne:                                                                             # sukně kabátu: prstence od boků ke kolenům
        kr = V[(np.abs(V[:, 2] - .955) < .022) & (np.abs(V[:, 0]) < .30) & (W[:, iru].sum(1) < .3)]; an = np.arctan2(kr[:, 0], -(kr[:, 1] - yc)); n = 40; r = np.zeros(n)
        for i in range(n): d = np.abs((an - i / n * 2 * math.pi + math.pi) % (2 * math.pi) - math.pi); r[i] = np.percentile(np.hypot(kr[:, 0], kr[:, 1] - yc)[d < 1.6 * math.pi / n * 1.5], 80) if (d < 2.4 * math.pi / n).any() else np.nan
        r = np.where(np.isnan(r), np.nanmean(r), r); G = []; zz = np.r_[np.linspace(.955, sukne, 7), sukne + .012]
        for _ in range(2): r = (np.roll(r, 1) + 2 * r + np.roll(r, -1)) / 4
        for j, z_ in enumerate(zz):
            f = (.955 - z_) / .4; R = r * (1 + .16 * f) + .004 + .012 * f - (.012 if j == len(zz) - 1 else 0); G.append([(math.sin(i / n * 2 * math.pi) * R[i], yc - math.cos(i / n * 2 * math.pi) * R[i], z_) for i in range(n)])
        q = kit.grid(G, "latka", "pelvis", closed_u=True, name="sukne"); B = t.bones; Wq = np.zeros((len(q.data.vertices), len(B)))
        for v in q.data.vertices: f = min(max((.955 - v.co.z) / .22, 0), 1); f = .15 + .72 * f * f * (3 - 2 * f); l = min(max(v.co.x / .09 / 2 + .5, 0), 1); l = l * l * (3 - 2 * l); Wq[v.index, B.index("thigh_l")] = f * l; Wq[v.index, B.index("thigh_r")] = f * (1 - l); Wq[v.index, B.index("pelvis")] = 1 - f
        set_weights(q, Wq, B); dily.append(q)
    ob = [o]
    if limec:
        G = []
        for k, e in ((.006, .016), (.028, .013), (.028 + limec * .6, .012), (.028 + limec, .014), (.028 + limec + .003, .006), (.028 + limec * .4, .003), (.03, .001)):
            P = obruc(t, k, e + out * .35)[0]; G.append([tuple(p) for p in P])
        q = kit.grid(G, "latka", [("neck_01", .45), ("spine_03", .55)], closed_u=True, name="limec"); dily.append(q)
    x, y, w, h = DL["plast_" + typ]
    for q in dily:                                                                        # souřadnice na látce: trup podle úhlu, rukáv podél paže
        W = weights(q, t.bones); V = np.array([v.co for v in q.data.vertices]); A = W[:, iru].sum(1); U = np.zeros((len(q.data.loops), 2)); vl = np.array([l.vertex_index for l in q.data.loops])
        uh = np.arctan2(V[:, 0], -(V[:, 1] - yc)) / (2 * math.pi) + .5; vy = (top - V[:, 2]) / (top - dole)
        s3 = ab(V); k1 = (s3 - ur) @ ua; k2 = (s3 - sr) @ ar; po = np.where(k2 > 0, UL + k2, np.minimum(k1, UL)) / (UL + L); oso = np.where((k2 > 0)[:, None], s3 - sr - k2[:, None] * ar, s3 - ur - k1[:, None] * ua); zd = np.cross(ar, [0, 1., 0]); ur_u = np.arctan2(oso[:, 1], oso @ zd) / (2 * math.pi) + .5
        for p in q.data.polygons:
            s = np.arange(p.loop_start, p.loop_start + p.loop_total); v = vl[s]; rk = A[v].mean() > .55 and q is o; a = (ur_u if rk else uh)[v].copy(); 
            if a.max() - a.min() > .5: a[a < .5] += 1; a -= max(0, a.max() - 1.02) if a.mean() > 1 else 0
            a = np.clip(a, 0, 1); b = np.clip(po[v] if rk else vy[v], .0, 1); U[s] = np.c_[(.615 + a * .37) if rk else (.006 + a * .588), .02 + b * .96]
        if q.name.startswith("limec"): U[:, 1] = .03 + .05 * U[:, 1]
        U[:, 1] = 1 - U[:, 1]; zapis(q, dlazdice(U, "plast_" + typ)); q["obl"] = VRCH; q["cil"] = 1500 if q is o else 320 if q.name.startswith("sukne") else 170
    kit.dily_plaste = dily; return dily


def cepice(kit, barva="latka", bambule=False, lem=None, vys=.0):
    h = kit.head; top = h[:, 2].max(); zb = top - .088; s = h[h[:, 2] > zb - .02]; cy = (s[:, 1].min() + s[:, 1].max()) / 2; rx = (s[:, 0].max() - s[:, 0].min()) / 2; ry = (s[:, 1].max() - s[:, 1].min()) / 2; n = 28; H = top - zb + .020 + vys; G = []
    nak = lambda sn: -.020 * (sn + .2)                                                    # vzadu níž než vpředu
    for z, o in ((.0, .008), (-.004, .015), (.020, .018), (.038, .017), (.040, .011)): G.append([(math.cos(i / n * 2 * math.pi) * (rx + o), cy + math.sin(i / n * 2 * math.pi) * (ry + o), zb + z + nak(math.sin(i / n * 2 * math.pi))) for i in range(n)])
    kit.grid(G, lem or barva, "head", closed_u=True, name="lem"); K = []
    for f in [.30, .5, .72, .95, 1.2, 1.42, 1.56]:
        k = math.cos(f) ** .62; K.append([(math.cos(i / n * 2 * math.pi) * (rx + .012) * k, cy + math.sin(i / n * 2 * math.pi) * (ry + .012) * k, zb + H * math.sin(f) + nak(math.sin(i / n * 2 * math.pi)) * (1 - math.sin(f)) + 0) for i in range(n)])
    K[0] = [(x, y, zb + .030 + nak(math.sin(i / n * 2 * math.pi))) for i, (x, y, z) in enumerate(K[0])]; kit.grid(K, barva, "head", closed_u=True, name="cepice")
    if bambule: kit.sphere(.028, (0, cy + .004, zb + H + .016), "latka_svetla", "head", seg=10, rings=7)
    kit.helmet_z = zb; return zb, cy, rx, ry


def temeno(skin, vlasy, jm):
    """Kůže hlavy schovaná pod vlasy dostane barvu vlasů, aby řídkými vlasy a ve zjednodušené verzi neprosvítala."""
    t = BVHTree.FromPolygons([v.co for v in vlasy.data.vertices], [list(p.vertices) for p in vlasy.data.polygons]); me = skin.data; zem = min(v.co.z for v in vlasy.data.vertices); U = uvs(skin); r = np.array([a.value for a in me.attributes["oblast"].data])
    from PIL import Image, ImageFilter
    x, y, w, h = DL["vlasy_" + ("toigo_blunt_bob" if jm in VLASY_JAKO else jm)]; im = np.asarray(Image.open(os.path.join(OUT, "textury", "T_Lide_BC.jpg")).crop([round(v * N) for v in (x, y, x + w, y + h)]).convert("L").filter(ImageFilter.GaussianBlur(3))).astype(float); j, i = np.unravel_index(np.abs(im - np.percentile(im, 40)).argmin(), im.shape); bod = ((x * N + i + .5) / N, 1 - (y * N + j + .5) / N)      # jedno místo z vlasů, ať plochy zůstanou spojené
    kryte = [v.co.z > max(zem, 1.40) and t.ray_cast(v.co + v.normal * .0005, v.normal, .045)[0] is not None for v in me.vertices]
    kr = np.array([sum(kryte[i] for i in p.vertices) + (t.ray_cast(p.center + p.normal * .0005, p.normal, .045)[0] is not None) >= len(p.vertices) + 1 for p in me.polygons]); hr = {}
    for p in me.polygons:
        for e in p.edge_keys: hr.setdefault(e, []).append(p.index)
    for _ in range(4):                                          # ojedinělé skvrny mezi zakrytými plochami
        d = kr.copy()
        for p in me.polygons:
            if not kr[p.index] and sum(any(kr[j] for j in hr[e] if j != p.index) for e in p.edge_keys) >= 2: d[p.index] = True
        kr = d
    for p in me.polygons:
        if kr[p.index]: U[p.loop_start:p.loop_start + p.loop_total] = bod; r[p.index] = VLASY
    zapis(skin, U); me.attributes["oblast"].data.foreach_set("value", r)


def vlasy_pod(o, zb, cy, rx, ry, dz=.012):
    """Vlasy pod čepicí: nad lemem pryč, co leží těsně u lemu, přitáhnout k hlavě."""
    orizni(o, zb + dz, True)
    for v in o.data.vertices:
        if v.co.z > zb - .05:
            d = math.hypot(v.co.x / (rx + .012), (v.co.y - cy) / (ry + .012)); f = (v.co.z - zb + .05) / .05; f = min(max(f, 0), 1)
            if d > 1: q = 1 + (1 / d - 1) * f; v.co.x *= q; v.co.y = cy + (v.co.y - cy) * q


def taska_pres_rameno(kit, barva="latka_tmava", vel=(.25, .075, .20), strana=-1, popruh="cerna", z=.93):
    """Taška na boku, popruh přes opačné rameno. strana -1 = pravý bok."""
    W, D, H = vel; R = kit.ring(z, band=.05); i = 24 if strana < 0 else 0; p = R[i]; b = [("pelvis", .8), ("thigh_r" if strana < 0 else "thigh_l", .2)]; M = Matrix.Rotation(math.radians(9) * strana, 4, "Y"); c = Vector((p[0] + strana * (D / 2 + .002), p[1] + .02, z - H * .42))
    kit.box((D, W, H), c, barva, b, .028, seg=2, rot=M, name="taska"); kit.box((D * .55, W * .97, H * .58), c + M @ Vector((strana * D * .30, 0, H * .20)), barva, b, .018, seg=2, rot=M, name="klopa"); kit.box((.012, .035, .022), c + M @ Vector((strana * D * .60, 0, -H * .06)), "seda", b, .003, rot=M)
    for sd in (-1, 1):                                                                    # popruh vpředu a vzadu
        A = []
        for f in np.linspace(0, 1, 9):
            xx = strana * (abs(p[0]) - .012) * (1 - f) - strana * .085 * f; zz = z + .01 + (1.42 - z) * f ** .9; q = kit.hit(xx, zz, sd, .005)
            if q: A.append(q)
        t = kit.top(-strana * .10, A[-1].y * .55, .005)
        if t: A.append(t)
        t = kit.top(-strana * .103, .0, .005)
        if t: A.append(t)
        G = []
        for j, q in enumerate(A):
            a = A[max(j - 1, 0)]; e_ = A[min(j + 1, len(A) - 1)]; d = (e_ - a).normalized(); n = kit.bvh.find_nearest(q)[1]; s = d.cross(n).normalized() * .017; r = []
            for e in (-1, 1): w = q + s * e; l, nn, _, _ = kit.bvh.find_nearest(w); r.append(l + nn * .006)
            G.append(r)
        kit.grid(G, popruh, None, name="popruh")


def zastera(kit, barva="latka", z1=1.30, z0=.62):
    """Zástěra: náprsenka a přední díl přes stehna, tkanice kolem pasu a krku."""
    G = []; Y = None; B = kit.bones
    for z in np.linspace(z1, z0, 14):
        w = .105 if z > 1.10 else .105 + .075 * min((1.10 - z) / .08, 1); r = []
        for x in np.linspace(-w, w, 11):
            h = kit.hit(float(x), float(max(z, .80)), -1, .010); r.append(h.y if h else np.nan)
        r = np.array(r); r = np.where(np.isnan(r), np.nanmax(r), r); m = np.minimum(r, np.interp(np.arange(11), [0, 5, 10], [r[0], r.min() + .012, r[-1]])); m = np.convolve(np.pad(m, 1, "edge"), [.25, .5, .25], "valid") - .020 * min(max((1.0 - z) / .15, 0), 1); m = m if Y is None or z > .92 else np.minimum(m, Y); Y = m; G.append([(float(x), float(y), float(z)) for x, y in zip(np.linspace(-w, w, 11), m)])
    o = kit.grid(G, barva, None, thick=-.003, name="zastera"); W = weights(o, B)
    for v in o.data.vertices:
        if v.co.z < .90: f = min((.90 - v.co.z) / .2, 1); f = .8 * f; l = min(max(v.co.x / .2 + .5, 0), 1); W[v.index] *= 1 - f; W[v.index, B.index("thigh_l")] += f * l; W[v.index, B.index("thigh_r")] += f * (1 - l)
    set_weights(o, W, B); R = kit.ring(1.03, out=.008); R2 = kit.ring(1.045, out=.008); kit.grid([[tuple(q) for q in R], [tuple(q) for q in R2]], barva, "spine_01", closed_u=True, name="tkanice")
    for sx in (-1, 1): P = [q for q in (kit.hit(sx * (.095 - .02 * f), z1 - .01 + (1.44 - z1) * f, -1, .006) for f in np.linspace(0, 1, 5)) if q]; t = kit.top(sx * .07, .0, .006); P += [t] if t else []; kit.strap(P, .018, barva, .003)


def batoh(kit, barva="latka_tmava", vel=(.28, .13, .40), z=1.24, druha="cerna"): kit.backpack(barva, druha, vel, z)


def pas(kit, z, barva="odraz", v=.040, out=.004):
    G = []
    for h in (z - v / 2, z, z + v / 2):
        R = kit.ring(h, out=.02); c = Vector((0, (R[:, 1].min() + R[:, 1].max()) / 2, h)); r = []
        for p in R: d = (Vector(p) - c).normalized(); l = kit.bvh.ray_cast(Vector(p), -d, .12)[0]; r.append(tuple((l if l else Vector(p) - d * .02) + d * out))
        G.append(r)
    kit.grid(G, barva, None, closed_u=True, name="pas")


def doplnky_(S, kit, t):
    d = S.get("doplnky", {})
    if "vesta" in d: vesta(kit, t, *d["vesta"])
    if "zastera" in d: zastera(kit, d["zastera"])
    if "pas" in d: pas(kit, *d["pas"])
    if "visacka" in d: kit.lanyard(*d["visacka"])
    if "opasek" in d: pas(kit, d["opasek"], "cerna", .045, .006); p = kit.hit(0, d["opasek"], -1, .010); kit.box((.05, .010, .040), p, "seda", "pelvis", .003); [kit.box((.045, .035, .075), (q.x + s * .012, q.y - .012, q.z - .01), "cerna", [("pelvis", 1.)], .008) for s in (-1, 1) for q in [kit.hit(s * .125, d["opasek"], -1, .004)] if q]
    if "batoh" in d: batoh(kit, **d["batoh"])
    if "taska" in d: taska_pres_rameno(kit, **d["taska"])
    if "sluchatka" in d: kit.headset("antracit", d["sluchatka"], mic=False)


# ---------------------------------------------------------------- sestavení
def sestav(S, uloz=True):
    clean_scene(); master = load_master(); bones = [b["name"] for b in master]; body, rig = make_human(phenotype(**S["telo"]), S.get("tvar", []))
    for b in rig.data.bones:
        if b.name == "Root": b.name = "root"
    ob = {"oci": add_asset(body, "eyes/low-poly/low-poly.mhclo", "Eyes")}
    for i, (jm, jen) in enumerate(S["saty"]): ob[f"saty{i}"] = add_asset(body, f"clothes/{jm}/{jm}.mhclo")
    ob["boty"] = add_asset(body, f"clothes/{S['boty']}/{S['boty']}.mhclo")
    if S.get("vlasy"): ob["vlasy"] = add_asset(body, f"hair/{S['vlasy']}/{S['vlasy']}.mhclo", "Hair")
    if S.get("klobouk"): ob["klobouk"] = add_asset(body, "clothes/{0}/{0}.mhclo".format(S["klobouk"]))
    if S.get("bryle"): ob["bryle"] = add_asset(body, "clothes/{0}/{0}.mhclo".format(S["bryle"]))
    for g in body.vertex_groups:
        if g.name == "Root": g.name = "root"
    rd = rig_data(rig); masky = [m for m in body.modifiers if m.type == "MASK"]
    for m in masky: m.show_viewport = "elper" in m.name
    fr = {k: freeze(o) for k, o in ob.items()}; cele = freeze(body)
    for m in masky: m.show_viewport = True
    skin = freeze(body); g = next(b for b in master if b["name"] == "head")["matrix"][2][3] / rd["head"]["m"][2, 3]
    conform([skin, cele, *fr.values()], rd, master, S.get("sirka", 1.) * g, S.get("zvlast")); lo = min(v.co.z for v in fr["boty"].data.vertices)
    for o in [skin, cele, *fr.values()]: o.data.transform(Matrix.Translation((0, 0, -lo)))
    # oblečení: mapování, vrstvy
    saty = []
    for i, (jm, jen) in enumerate(S["saty"]): o = fr[f"saty{i}"]; saty_uv(o, jm, jen); saty.append(o)
    vr = [o for o, (jm, jen) in zip(saty, S["saty"]) if any(a.value == VRCH for a in o.data.attributes["oblast"].data)]; sp = [o for o in saty if o not in vr]
    if vr and sp: lem = min(v.co.z for v in vr[0].data.vertices if abs(v.co.x) < .12); nad(vr[0], sp[0], .011, .045, lambda q: q.z < lem + .18); orizni(sp[0], lem + .05)
    lemk = min(v.co.z for o in saty for v in o.data.vertices)
    if lemk < .3 and not S["boty"].startswith("toigo"): orizni(fr["boty"], max(lemk + .02, .105), True)
    kuze_uv(skin, S["kuze"]); telo = Telo(cele, saty, bones, master); kopie = []
    for o in saty: c = o.copy(); c.data = o.data.copy(); bpy.context.collection.objects.link(c); kopie.append(c)
    povrch = join(kopie, "povrch") if len(kopie) > 1 else kopie[0]; kit = Kit(bones, povrch, skin, skin); kryt = list(saty); PL = []
    if S.get("plast"):
        P = dict(S["plast"]); P.setdefault("ramena", .010 if S["telo"]["gender"] < .5 else .004); PL = plast(kit, telo, **P); kryt += PL[:2] if P.get("sukne") else PL[:1]; hem = P.get("sukne") or P.get("hem", .86)
        for o in saty: skryj_kuzi(o, PL[:2] if P.get("sukne") else PL[:1], .10, .03)
        for o in saty:                                                                    # tričko pod bundou není vidět
            if any(a.value == VRCH for a in o.data.attributes["oblast"].data): smaz(o, [a.value == VRCH for a in o.data.attributes["oblast"].data])
        o = saty[0].copy(); o.data = o.data.copy(); bpy.context.collection.objects.link(o); c = [o]
        for q in saty[1:] + PL: r = q.copy(); r.data = q.data.copy(); bpy.context.collection.objects.link(r); c.append(r)
        povrch = join(c, "povrch2"); d = kit.parts; kit = Kit(bones, povrch, skin, skin); kit.parts = d
    kit.telo = telo; skryj_kuzi(skin, kryt + [fr["boty"]])
    W = weights(skin, bones); W /= np.maximum(W.sum(1, keepdims=True), 1e-9); pryc = ["foot_l", "foot_r", "ball_l", "ball_r"] + (["pelvis", "spine_01", "spine_02", "thigh_l", "thigh_r", "calf_l", "calf_r"] if not S.get("hole_nohy") else ["pelvis", "spine_01", "spine_02"]) + (["upperarm_l", "upperarm_r"] if PL else []); q = W[:, [bones.index(b) for b in pryc]].sum(1) > .6
    if PL: sr, ar, L = telo.kost("lowerarm_l"); V = np.array([v.co for v in skin.data.vertices]); A = V * [1, 1, 1]; A[:, 0] = np.abs(A[:, 0]); sr = np.array([abs(sr[0]), sr[1], sr[2]]); ar = ar * [np.sign(ar[0]), 1, 1]; q |= (W[:, [bones.index(b) for b in ("lowerarm_l", "lowerarm_r", "upperarm_l", "upperarm_r")]].sum(1) > .4) & ((A - sr) @ ar < L * .88)
    smaz(skin, [all(q[i] for i in p.vertices) for p in skin.data.polygons]); doplnky_(S, kit, telo)
    if S.get("vlasy"):
        vlasy_uv(fr["vlasy"], S["vlasy"])
        if min(v.co.z for v in fr["vlasy"].data.vertices) < 1.33: zkrat_vlasy(fr["vlasy"], S.get("vlasy_z", 1.36), bones)
        if PL: nad(fr["vlasy"], povrch, .010, .05, lambda q: q.z < 1.50, 2)
    if S.get("cepice"):
        c = dict(S["cepice"]); jak = c.pop("jak", "kulich"); m = cepice(kit, **c) if jak == "kulich" else kit.cap(**c) if jak == "ksilt" else kit.helmet(**c)
        if "vlasy" in fr:
            if not isinstance(m, tuple): h = kit.head; s = h[h[:, 2] > kit.helmet_z - .02]; m = (kit.helmet_z, (s[:, 1].min() + s[:, 1].max()) / 2, (s[:, 0].max() - s[:, 0].min()) / 2, (s[:, 1].max() - s[:, 1].min()) / 2)
            vlasy_pod(fr["vlasy"], *m)
    if S.get("sala"): tor(kit, telo, .035, S["sala"].get("r", .026), S["sala"].get("barva", "latka"), .010 + .02 * bool(PL), sploust=1.25, jm="sala"); tor(kit, telo, .070, .020, S["sala"].get("barva", "latka"), .006, vaha=(("neck_01", .8), ("spine_03", .2)), sploust=1.2, jm="sala2")
    if S.get("kapuce"): q = tor(kit, telo, .035, lambda v: .010 + .040 * v ** 1.5, "latka", .022, sploust=1.15, jm="kapuce", dolu=lambda v: .035 * v ** 2); q["obl"] = VRCH
    zapis(fr["oci"], dlazdice(uvs(fr["oci"]), "oko_" + S.get("oko", "brown"))); oblast(fr["oci"], NIC); zapis(fr["boty"], dlazdice(uvs(fr["boty"]), "boty_" + S["boty"])); oblast(fr["boty"], NIC)
    if "bryle" in fr: zapis(fr["bryle"], np.tile(pal_uv(S.get("bryle_barva", "cerna")), (len(fr["bryle"].data.loops), 1))); oblast(fr["bryle"], NIC)
    if "klobouk" in fr:
        q = fr["klobouk"]; zapis(q, np.tile(pal_uv("latka_tmava"), (len(q.data.loops), 1))); oblast(q, DOPLNEK); zjednodus(q, 500)
        if "vlasy" in fr:
            zb = min(v.co.z for v in q.data.vertices); s_ = np.array([v.co for v in q.data.vertices]); orizni(fr["vlasy"], zb + .035, True)
    L = {pal_uv(k): DOPLNEK for k in LATKY}
    for q in kit.parts:
        if "obl" in q: oblast(q, q["obl"])
        else: U = uvs(q); oblast(q, [next((r for u, r in L.items() if abs(U[p.loop_start][0] - u[0]) + abs(U[p.loop_start][1] - u[1]) < 1e-4), NIC) for p in q.data.polygons])
    # úspora trojúhelníků po dílech
    zjednodus(skin, S.get("cil_kuze", 3300)); n = len(saty)
    for o in saty: zjednodus(o, 3000 if n == 1 else 1900)
    zjednodus(fr["boty"], 800)
    if "vlasy" in fr: zjednodus(fr["vlasy"], 1900)
    if "vlasy" in fr and len(fr["vlasy"].data.polygons): temeno(skin, fr["vlasy"], S["vlasy"])
    if "bryle" in fr: zjednodus(fr["bryle"], 260)
    for q in kit.parts: usporne(q)
    casti_ = [skin, *fr.values(), *kit.parts]; casti_ = [o for o in casti_ if len(o.data.polygons)]
    mat = material("M_Lide", os.path.join(OUT, "textury", "T_Lide_BC.jpg"), rough=.82)
    for o in casti_:
        use_material(o, mat); bad = set_weights(o, weights(o, bones), bones)
        if bad: print("BEZ VAHY", o.name, bad)
    for o in list(bpy.data.objects):
        if o not in casti_: bpy.data.objects.remove(o)
    rig = build_armature(master); name = "SK_Lide_" + S["id"]; mesh = join(casti_, name); me = mesh.data
    r = np.array([a.value for a in me.attributes["oblast"].data]); C = np.zeros((5, 4), np.float32); C[1:] = np.eye(4); ko = me.color_attributes.new("Oblast", "BYTE_COLOR", "CORNER"); pl = np.repeat(r, [p.loop_total for p in me.polygons]); ko.data.foreach_set("color_srgb", C[pl].ravel()); me.color_attributes.active_color = ko; me.color_attributes.render_color_index = 0; me.attributes.remove(me.attributes["oblast"])
    bpy.ops.object.select_all(action="DESELECT"); mesh.select_set(True); bpy.context.view_layer.objects.active = mesh; bpy.ops.object.shade_smooth_by_angle(angle=math.radians(62)); mesh.parent = rig; mesh.modifiers.new("Armature", "ARMATURE").object = rig
    zs = [v.co.z for v in me.vertices]; tris = sum(len(p.vertices) - 2 for p in me.polygons); bpy.ops.file.make_paths_absolute(); bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, "lide_" + S["id"] + ".blend"))
    if uloz:
        sc = bpy.context.scene; sc.unit_settings.system = "METRIC"; sc.unit_settings.scale_length = .01; me.transform(Matrix.Scale(100, 4)); bpy.ops.object.select_all(action="DESELECT"); bpy.data.objects.remove(rig); mesh.modifiers.clear(); rig = build_armature(master, 100.); mesh.parent = rig; mesh.modifiers.new("Armature", "ARMATURE").object = rig
        for x in [x for x in mat.node_tree.nodes if x.type == "TEX_IMAGE"]: mat.node_tree.nodes.remove(x)
        export_fbx(os.path.join(FBX, name + ".fbx"), [rig, mesh])
    ob = sorted(set(r.tolist())); json.dump(dict(id=S["id"], trojuhelniky=tris, vyska_cm=round(max(zs) * 100, 1), spodek_cm=round(min(zs) * 100, 1), oblasti=ob), open(os.path.join(WORK, "lide_" + S["id"] + ".json"), "w")); print("HOTOVO", S["id"], "troj.", tris, "výška", round(max(zs), 3), "oblasti", ob)


if __name__ == "__main__":
    import lide_seznam, time, traceback
    for a in sys.argv[sys.argv.index("--") + 1:] or list(lide_seznam.LIDE):
        t0 = time.time()
        try: sestav(dict(lide_seznam.LIDE[a], id=a)); print("ČAS", a, round(time.time() - t0, 1))
        except Exception: print("Error u", a); traceback.print_exc()
