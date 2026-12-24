"""Skořápky z povrchu těla: vesta, pláty brnění a podobně. Tvar se vyřízne hladkými funkcemi, takže okraje nejsou zubaté
a váhy kostí sedí přesně jako u těla."""
import math
import bpy, bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from lib import weights, set_weights


class Telo:
    """Celé tělo bez oblečení (jen jako předloha) + vrstvy oblečení, nad kterými má skořápka ležet."""
    def __init__(self, telo, obleceni, bones, master):
        me = telo.data; me.calc_loop_triangles(); self.bones = bones
        self.V = np.array([v.co for v in me.vertices]); self.N = np.array([v.normal for v in me.vertices])
        self.T = np.array([t.vertices for t in me.loop_triangles]); self.W = weights(telo, bones); self.W /= np.maximum(self.W.sum(1, keepdims=True), 1e-9)
        bm = bmesh.new()
        for o in obleceni: bm.from_mesh(o.data)
        self.obl = BVHTree.FromBMesh(bm); bm.free(); V = []; F = []; ru = [bones.index(b) for b in bones if b[:-2] in ("upperarm", "lowerarm", "hand")]
        for o in obleceni:                                                   # totéž bez rukávů, aby se vesta nechytla za paži
            r = weights(o, bones)[:, ru].sum(1) > .8; n = len(V); V += [tuple(v.co) for v in o.data.vertices]; F += [tuple(n + i for i in q.vertices) for q in o.data.polygons if not any(r[i] for i in q.vertices)]
        self.obl_trup = BVHTree.FromPolygons(V, F)
        self.K = {b["name"]: np.array(b["matrix"]) for b in master}; self.L = {b["name"]: b["length"] for b in master}

    def w(self, *kosti): return self.W[:, [self.bones.index(k) for k in kosti]].sum(1)

    def kost(self, jm):
        M = self.K[jm]; return M[:3, 3], M[:3, 1] / np.linalg.norm(M[:3, 1]), self.L[jm]


def hladky_ray(b, p, n, dosah):
    """Nejvzdálenější vrstva oblečení nad bodem p."""
    d = 0.; q = p - n * .012; z = 0.
    for _ in range(8):
        h, _, _, l = b.ray_cast(Vector(q), Vector(n), dosah + .012 - z)
        if h is None: break
        z += l + 1e-4; q = p - n * .012 + n * z; d = z - .012
    return max(d, 0.)


class Skorapka:
    def __init__(self, telo, vyber, out=.008, dosah=.08, hladit=6, prilis=None, obl=None):
        obl = obl or telo.obl; T = telo.T[vyber[telo.T].all(1)]; idx = np.unique(T); m = -np.ones(len(telo.V), int); m[idx] = np.arange(len(idx))
        self.F = m[T]; self.V = telo.V[idx].copy(); self.N = telo.N[idx].copy(); self.W = telo.W[idx].copy(); self.bones = telo.bones
        n = len(self.V); e = np.unique(np.sort(np.r_[self.F[:, :2], self.F[:, 1:], self.F[:, ::2]], 1), axis=0); st = np.bincount(e.ravel(), minlength=n).clip(1)[:, None]
        def prumer(a):
            s = np.zeros_like(a); np.add.at(s, e[:, 0], a[e[:, 1]]); np.add.at(s, e[:, 1], a[e[:, 0]]); return s / st
        for _ in range(3): self.N = prumer(self.N) + self.N; self.N /= np.linalg.norm(self.N, axis=1, keepdims=True)
        d = np.array([hladky_ray(obl, v, k, dosah) for v, k in zip(self.V, self.N)])[:, None]
        for _ in range(hladit): d = np.maximum(d, prumer(d))
        d += out
        if prilis is not None: d += prilis(self.V)[:, None]
        P = self.V + self.N * d
        for _ in range(hladit * 2):                                          # přemostit prohlubně, nikdy dovnitř
            k = ((prumer(P) - P) * self.N).sum(1, keepdims=True); P += self.N * np.maximum(k, 0)
        for _ in range(3): k = prumer(P) - P; k -= self.N * np.minimum((k * self.N).sum(1, keepdims=True), 0); P += k * .5
        for _ in range(3):                                                   # co ještě trčí ven, to překrýt
            k = np.array([hladky_ray(obl, q, m, .04) for q, m in zip(P, self.N)])[:, None]; k = np.where(k > 0, k + .004, 0)
            if not k.any(): break
            for _ in range(2): k = np.maximum(k, prumer(k))
            P += self.N * k
        self.V = P; self.pole = []

    @classmethod
    def z_objektu(cls, o, bones, kde):
        """Výřez existujícího oblečení (pro potisky): trojúhelníky, pro jejichž střed a normálu platí kde(c, n)."""
        S = cls.__new__(cls); me = o.data; me.calc_loop_triangles(); S.V = np.array([v.co for v in me.vertices]); S.N = np.array([v.normal for v in me.vertices]); S.W = weights(o, bones); S.bones = bones; S.pole = []
        T = np.array([t.vertices for t in me.loop_triangles]); n = np.array([t.normal for t in me.loop_triangles]); S.F = T[kde(S.V[T], n)]; S._uklid(); return S

    @classmethod
    def z_mrizky(cls, G, kit, kost, hladit=8):
        """Skořápka z mřížky bodů G[v][u] na jedné kosti (třeba škraboška)."""
        S = cls.__new__(cls); G = np.array(G); nv, nu = G.shape[:2]; i = np.arange(nv * nu).reshape(nv, nu); a, b, c, d = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel()
        S.F = np.r_[np.c_[a, b, c], np.c_[a, c, d]]; c0 = np.array([0, G[..., 1].max() + .02, 0])
        for _ in range(hladit):                                              # přemostit oční důlky
            B = G.copy(); B[1:-1, 1:-1] = (G[:-2, 1:-1] + G[2:, 1:-1] + G[1:-1, :-2] + G[1:-1, 2:]) / 4; r = np.linalg.norm((B - c0)[..., :2], axis=-1) > np.linalg.norm((G - c0)[..., :2], axis=-1); G[r] = B[r]
        S.V = G.reshape(-1, 3); N = np.cross(np.gradient(G, axis=1), np.gradient(G, axis=0)); S.N = (N / np.linalg.norm(N, axis=-1, keepdims=True)).reshape(-1, 3); S.bones = kit.bones
        S.W = np.zeros((len(S.V), len(kit.bones))); S.W[:, kit.bones.index(kost)] = 1; S.pole = []; return S

    def rozdel(self, f, nech=None):
        """Rozřízne trojúhelníky podél f = 0; nech=True ponechá jen f > 0."""
        s = f(self.V).astype(float); s[np.abs(s) < 1e-6] = 1e-6; V, N, W = [list(a) for a in (self.V, self.N, self.W)]; H = {}; F = []
        def bod(a, b):
            k = (min(a, b), max(a, b))
            if k not in H:
                t = s[k[0]] / (s[k[0]] - s[k[1]]); t = min(max(t, .02), .98)
                for A in (V, N, W): A.append(A[k[0]] * (1 - t) + A[k[1]] * t)
                H[k] = len(V) - 1
            return H[k]
        for t in self.F:
            z = s[t] > 0
            if z.all(): F.append(t); continue
            if not z.any():
                if not nech: F.append(t)
                continue
            i = next(i for i in range(3) if z[i] != z[i - 1] and z[i] != z[(i + 1) % 3]); a, b, c = t[i], t[(i + 1) % 3], t[(i + 2) % 3]; p, q = bod(a, b), bod(a, c)
            if z[i] or not nech: F.append((a, p, q))
            if not z[i] or not nech: F += [(p, b, c), (p, c, q)]
        self.F = np.array(F); self.V, self.N, self.W = np.array(V), np.array(N), np.array(W)
        if nech: self.pole.append(f); self._uklid()

    def _uklid(self):
        u = np.unique(self.F); m = -np.ones(len(self.V), int); m[u] = np.arange(len(u)); self.F = m[self.F]; self.V, self.N, self.W = self.V[u], self.N[u], self.W[u]

    def okraj(self, P): return np.min([f(P) for f in self.pole], 0)

    def hotovo(self, kit, barva, lem=.010, lem_barva=None, name="skorapka", kryje=True):
        """lem = hloubka zahnutého okraje dovnitř; barva(P) → názvy barev z palety pro středy ploch."""
        E = {}
        for t in self.F:
            for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])): E[(a, b)] = 1
        kraj = [(a, b) for a, b in E if (b, a) not in E]; V = list(self.V); W = list(self.W); D = {}; R = []
        def dov(a):
            if a not in D: V.append(self.V[a] - self.N[a] * lem); W.append(self.W[a]); D[a] = len(V) - 1
            return D[a]
        for a, b in kraj: R.append((b, a, dov(a), dov(b)))
        c = barva(self.V[self.F].mean(1)) if callable(barva) else [barva] * len(self.F); cr = [lem_barva or (c[0] if not callable(barva) else None)] * len(R)
        if cr and cr[0] is None:
            hr = {}
            for t, k in zip(self.F, c):
                for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])): hr[(a, b)] = k
            cr = [hr[k] for k in kraj]
        me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in V], [], [tuple(int(i) for i in t) for t in self.F] + [tuple(int(i) for i in t) for t in R]); me.update()
        o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); uv = me.uv_layers.new(name="UVMap")
        from textury import palette_uv
        for p, k in zip(me.polygons, list(c) + cr):
            for l in p.loop_indices: uv.data[l].uv = palette_uv(k)
        set_weights(o, np.array(W), self.bones); kit.parts.append(o)
        if kryje: kit.cover(o)
        return o


def hl_max(a, b, k=.01): return .5 * (a + b + np.sqrt((a - b) ** 2 + k * k))
def hl_min(a, b, k=.01): return .5 * (a + b - np.sqrt((a - b) ** 2 + k * k))


def paprsek(P, s, ax):
    """Vzdálenost od polopřímky s + t·ax (t ≥ 0)."""
    d = P - s; t = np.maximum(d @ ax, 0); return np.linalg.norm(d - t[:, None] * ax, axis=1)


# ---------------------------------------------------------------- vesta
def vesta(kit, t, base="reflex_zluta", stripe="odraz", hem=.885, out=.010, vneck=1.275, zipper="seda"):
    trup = (t.w("pelvis", "spine_01", "spine_02", "spine_03", "clavicle_l", "clavicle_r", "neck_01") + .8 * t.w("thigh_l", "thigh_r", "upperarm_l", "upperarm_r") > .45) & (t.V[:, 2] > hem - .05) & (t.V[:, 2] < 1.53) & (np.abs(t.V[:, 0]) < .24)
    S = Skorapka(t, trup, out, obl=t.obl_trup, prilis=lambda P: .012 * np.clip((1.24 - P[:, 2]) / .35, 0, 1))
    r, ax, _ = t.kost("upperarm_l"); ax = np.abs(ax) * [1, 0, -1]; ax = ax / np.linalg.norm(ax); r = np.array([abs(r[0]), r[1], r[2]]); zr = r[2] + .10; yk = t.kost("neck_01")[0][1]
    ab = lambda P: np.c_[np.abs(P[:, 0]), P[:, 1], P[:, 2]]
    S.rozdel(lambda P: P[:, 2] - hem, True)
    S.rozdel(lambda P: paprsek(ab(P), r + ax * .068, ax) - .092, True)                    # průramky
    def krk(P):
        x = np.abs(P[:, 0]); pred = (2.9 * x - (P[:, 2] - vneck)) / 3.07; zad = hl_max(zr - .055 - P[:, 2] + 1.6 * x ** 2 * 10, x - .078); return np.where(P[:, 1] < yk, pred, zad)
    S.rozdel(krk, True)
    pasy = ((hem + .065, hem + .115), (hem + .205, hem + .255)); zv = pasy[1][1]; sv = (.082, .124)
    for a in (q for p in pasy for q in p): S.rozdel(lambda P: P[:, 2] - a)
    nahore = lambda P: P[:, 2] > zv - 1e-5
    for a in sv: S.rozdel(lambda P: np.where(nahore(P), np.abs(P[:, 0]) - a, np.where(np.abs(P[:, 0]) > a, 1., -1.) * 9))
    for a in (-.005, .005): S.rozdel(lambda P: np.where(P[:, 1] < yk, P[:, 0] - a, 9.))
    def barva(P):
        x = np.abs(P[:, 0]); z = P[:, 2]; c = np.full(len(P), base, object)
        c[((z > zv) & (x > sv[0]) & (x < sv[1])) | ((z > pasy[0][0]) & (z < pasy[0][1])) | ((z > pasy[1][0]) & (z < pasy[1][1]))] = stripe
        if zipper: c[(x < .005) & (P[:, 1] < yk)] = zipper
        return list(c)
    return S.hotovo(kit, barva, .012, name="vesta")


# ---------------------------------------------------------------- brnění
def brneni(kit, t, barva="robot_bila", svit="svit_tyrkys", tmava="antracit", linka=.004):
    """Hladké pláty s tenkou svítící linkou po obvodu: hruď, břicho, ramena, předloktí, stehna, kolena a holeně."""
    ab = lambda P: np.c_[np.abs(P[:, 0]), P[:, 1], P[:, 2]]; sym = lambda v: np.array([abs(v[0]), v[1], v[2]])
    def osa(j):
        s, a, L = t.kost(j + "_l"); return sym(s), np.array([abs(a[0]), a[1], a[2]]), L
    def plat(vyber, pole, out, extra=(), prilis=None, lem=.012, hladit=6, jm="plat", obl=None):
        S = Skorapka(t, vyber, out, hladit=hladit, prilis=prilis, obl=obl)
        for f in pole: S.rozdel(f, True)
        S.rozdel(lambda P: S.okraj(P) - linka)
        for f, _ in extra: S.rozdel(f)
        def b(P):
            c = np.full(len(P), barva, object)
            for f, k in extra: c[f(P) < 0] = k
            c[S.okraj(P) < linka] = svit; return list(c)
        return S.hotovo(kit, b, lem, name=jm)
    def konc(j):                                                           # souřadnice podél kosti a vektor kolmo na ni
        s, a, L = osa(j)
        def f(P):
            d = ab(P) - s; k = d @ a; return k, d - k[:, None] * a, L
        return f
    sr, ar, _ = osa("upperarm"); yk = t.kost("neck_01")[0][1]; z = t.V[:, 2]
    trup = (t.w("pelvis", "spine_01", "spine_02", "spine_03", "clavicle_l", "clavicle_r", "neck_01") + .8 * t.w("upperarm_l", "upperarm_r") > .45) & (z > .92) & (z < 1.54) & (np.abs(t.V[:, 0]) < .24)
    def krk(P):
        x = np.abs(P[:, 0]); return np.where(P[:, 1] < yk, (2.0 * x - (P[:, 2] - 1.365)) / 2.24, hl_max(sr[2] + .035 - P[:, 2] + 12 * x ** 2, x - .08))
    ruka = lambda P: paprsek(ab(P), sr + ar * .055, ar) - .098
    dole = lambda P: (P[:, 2] - np.where(P[:, 1] < yk, 1.125, 1.09) - .32 * np.abs(P[:, 0])) / 1.05
    plat(trup, [dole, ruka, krk], .012, jm="hrud", obl=t.obl_trup)
    b = (z > .94) & (z < 1.14) & (np.abs(t.V[:, 0]) < .14) & (t.V[:, 1] < yk) & (t.w("pelvis", "spine_01", "spine_02", "spine_03") > .6)
    plat(b, [lambda P: P[:, 2] - .995, lambda P: 1.098 + .32 * np.abs(P[:, 0]) - P[:, 2], lambda P: (.055 + .5 * (P[:, 2] - .995) - np.abs(P[:, 0])) / 1.12], .009, jm="bricho")
    b = (z > .97) & (z < 1.12) & (np.abs(t.V[:, 0]) < .12) & (t.V[:, 1] > yk) & (t.w("pelvis", "spine_01", "spine_02", "spine_03") > .6)
    plat(b, [lambda P: P[:, 2] - .995, lambda P: 1.065 - P[:, 2], lambda P: .045 - np.abs(P[:, 0])], .009, jm="kriz")
    f = konc("upperarm"); u = np.array([-ar[2], 0, ar[0]]); v = t.w("upperarm_l", "upperarm_r", "clavicle_l", "clavicle_r", "spine_03") > .5
    plat(v & (f(t.V)[0] > -.10) & (f(t.V)[0] < .16), [lambda P: f(P)[0] + .052, lambda P: .105 - f(P)[0] - 6 * (f(P)[1][:, 1] ** 2), lambda P: f(P)[1] @ u - .004], .019, jm="ramena", hladit=8)
    g = konc("lowerarm"); v = t.w("lowerarm_l", "lowerarm_r", "upperarm_l", "upperarm_r", "hand_l", "hand_r") > .5
    plat(v & (g(t.V)[0] > 0) & (g(t.V)[0] < g(t.V)[2] * 1.02), [lambda P: g(P)[0] - .055 - .35 * np.maximum(g(P)[1] @ np.array([.7, 0, .7]), -1), lambda P: g(P)[2] * .90 - g(P)[0]], .009, jm="predlokti")
    h = konc("thigh"); ven = np.array([.8, -.6, 0]); v = t.w("thigh_l", "thigh_r", "calf_l", "calf_r", "pelvis") > .5
    plat(v & (h(t.V)[0] > .04) & (h(t.V)[0] < h(t.V)[2] * .92), [lambda P: h(P)[0] - .10 + .25 * (h(P)[1] @ ven), lambda P: h(P)[2] * .76 - h(P)[0], lambda P: h(P)[1] @ ven - .012], .010, jm="stehna")
    k = konc("calf"); v = t.w("thigh_l", "thigh_r", "calf_l", "calf_r", "foot_l", "foot_r") > .5; pr = np.array([0, -1., 0])
    plat(v & (k(t.V)[0] > -.12) & (k(t.V)[0] < .12), [lambda P: .062 - np.sqrt((k(P)[0] + .005) ** 2 + (ab(P)[:, 0] - sym(t.kost("calf_l")[0])[0]) ** 2 * 1.5), lambda P: k(P)[1] @ pr - .01], .014, jm="kolena", hladit=8)
    plat(v & (k(t.V)[0] > .04) & (k(t.V)[0] < k(t.V)[2] * 1.02), [lambda P: k(P)[0] - .085 + .5 * np.maximum(-(k(P)[1] @ pr), 0) * 0, lambda P: k(P)[2] * .93 - k(P)[0]], .010, jm="holene")
    kit.over.reverse()
    q = kit.hit(0, 1.30, -1, 0); import math as m; from mathutils import Matrix
    y = min(b.ray_cast(Vector((0, -1, 1.30)), Vector((0, 1, 0)))[0].y for b in kit.over if b.ray_cast(Vector((0, -1, 1.30)), Vector((0, 1, 0)))[0]); R = Matrix.Rotation(m.pi / 2, 4, "X"); w = [("spine_03", 1.)]
    kit.cyl(.030, .014, (0, y - .002, 1.30), tmava, w, rot=R, seg=6, bevel=.003); kit.cyl(.021, .006, (0, y - .010, 1.30), svit, w, rot=R, seg=6, bevel=.001)


def skraboska(kit, oci, barva="cerna"):
    """Hrdinská škraboška: hladký tvar i otvory pro oči."""
    b = kit._skin_bvh(); h = kit.head; E = np.array([v.co for v in oci.data.vertices]); E = E[E[:, 0] > 0]; ex, ez = E[:, 0].mean(), (E[:, 2].min() + E[:, 2].max()) / 2; yc = h[:, 1].mean() - .01; G = []
    for z in np.linspace(ez - .036, ez + .036, 31):
        r = []
        for i in range(111):
            a = math.radians(-88 + 176 * i / 110); d = Vector((math.sin(a), -math.cos(a), 0)); q = b.ray_cast(Vector((0, yc, z)) + d * .3, -d)[0]; r.append(tuple(q + d * .0035))
        G.append(r)
    S = Skorapka.z_mrizky(G, kit, "head")
    uh = lambda P: np.degrees(np.arctan2(np.abs(P[:, 0]), -(P[:, 1] - yc)))
    def tvar(P):
        u = uh(P) / 86; w = .0225 * (1 - .5 * u ** 2) + .006 * np.exp(-((u - .42) / .22) ** 2); z = P[:, 2] - ez - .006 * u ** 2; return w - np.abs(z) - np.where(z < 0, .009 * np.exp(-(u / .11) ** 2), .004 * np.exp(-(u / .12) ** 2))
    S.rozdel(tvar, True); S.rozdel(lambda P: (84 - uh(P)) * .0015, True)
    S.rozdel(lambda P: (np.sqrt(((np.abs(P[:, 0]) - ex - .001) / .0205) ** 2 + ((P[:, 2] - ez - .12 * (np.abs(P[:, 0]) - ex)) / .0125) ** 2) - 1) * .012, True)
    return S.hotovo(kit, barva, .004, name="skraboska", kryje=False)
