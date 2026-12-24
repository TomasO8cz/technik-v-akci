"""Skládání vlastních animací na společné kostře: základní klip + cíle pro ruce a nohy (IK), prsty, natočení trupu.
Souřadnice v metrech, postava čelem k -Y (Blender), +X je její levá ruka, Z nahoru. Čas v sekundách, 30 snímků/s.
"""
import json, math, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); FPS = 30
MASTER = json.load(open(os.path.join(HERE, "kostra.json"))); JM = [b["name"] for b in MASTER]; IX = {n: i for i, n in enumerate(JM)}
RODIC = [IX[b["parent"]] if b["parent"] else -1 for b in MASTER]; M0 = np.array([b["matrix"] for b in MASTER])
def _ort(M):
    U, _, V = np.linalg.svd(M); return U @ V
R0 = _ort(M0[:, :3, :3]); P0 = M0[:, :3, 3]
POT = [[j for j in range(len(JM)) if j == i or i in (lambda k: [k := RODIC[k] for _ in range(20) if k >= 0])(j)] for i in range(len(JM))]      # potomci včetně sebe


def j(v): v = np.asarray(v, float); return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
def rotv(osa, uhel):
    """Rotace kolem osy (…,3) o úhel ve stupních (…)."""
    osa = j(osa); a = np.radians(np.asarray(uhel, float)); osa, a = np.broadcast_arrays(osa, a[..., None]); a = a[..., 0]; x, y, z = osa[..., 0], osa[..., 1], osa[..., 2]; c, s = np.cos(a), np.sin(a); C = 1 - c
    return np.stack([np.stack([c + x * x * C, x * y * C - z * s, x * z * C + y * s], -1), np.stack([y * x * C + z * s, c + y * y * C, y * z * C - x * s], -1), np.stack([z * x * C - y * s, z * y * C + x * s, c + z * z * C], -1)], -2)
def euler(predklon=0, uklon=0, otoceni=0):
    """Stupně: předklon (+ dopředu), úklon (+ na její levou stranu), otočení (+ doleva)."""
    p, u, o = np.broadcast_arrays(*(np.asarray(q, float) for q in (predklon, uklon, otoceni))); return rotv([0, 0, 1], o) @ rotv([0, 1, 0], u) @ rotv([1, 0, 0], p)
def ram(a, b):
    """Ortonormální báze (sloupce) z hlavního směru a a vedlejšího b."""
    a = j(a); b = np.asarray(b, float); b = j(b - a * (a * b).sum(-1, keepdims=True)); return np.stack([a, b, np.cross(a, b)], -1)
def T(M): return np.swapaxes(M, -1, -2)
def mat2q(M):
    """Rotační matice → kvaternion (w, x, y, z)."""
    m = M; t = np.stack([1 + m[..., 0, 0] + m[..., 1, 1] + m[..., 2, 2], 1 + m[..., 0, 0] - m[..., 1, 1] - m[..., 2, 2], 1 - m[..., 0, 0] + m[..., 1, 1] - m[..., 2, 2], 1 - m[..., 0, 0] - m[..., 1, 1] + m[..., 2, 2]], -1); k = t.argmax(-1); s = .5 / np.sqrt(np.maximum(np.take_along_axis(t, k[..., None], -1)[..., 0], 1e-12))
    a, b, c = m[..., 2, 1] - m[..., 1, 2], m[..., 0, 2] - m[..., 2, 0], m[..., 1, 0] - m[..., 0, 1]; d, e, f = m[..., 0, 1] + m[..., 1, 0], m[..., 0, 2] + m[..., 2, 0], m[..., 1, 2] + m[..., 2, 1]
    q = np.stack([np.stack([t[..., 0], a, b, c], -1), np.stack([a, t[..., 1], d, e], -1), np.stack([b, d, t[..., 2], f], -1), np.stack([c, e, f, t[..., 3]], -1)], -2); return j(np.take_along_axis(q, k[..., None, None], -2)[..., 0, :] * s[..., None])
def q2mat(q):
    w, x, y, z = np.moveaxis(j(q), -1, 0); return np.stack([np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)], -1), np.stack([2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)], -1), np.stack([2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)], -1)], -2)
def smes(A, B, w):
    """Plynulý přechod mezi natočeními A a B (slerp přes osu a úhel)."""
    q = mat2q(T(A) @ B); q = np.where(q[..., :1] < 0, -q, q); a = 2 * np.arctan2(np.linalg.norm(q[..., 1:], axis=-1), q[..., 0]); return A @ rotv(np.where(a[..., None] > 1e-7, q[..., 1:], [0, 0, 1.]), np.degrees(a * w))


# ---------------------------------------------------------------- křivky v čase
class Cas:
    def __init__(self, delka, smycka): self.F = int(round(delka * FPS)) + 1; self.t = np.arange(self.F) / FPS; self.d = (self.F - 1) / FPS; self.smycka = smycka

    def k(self, *klice, ostre=0.):
        """Klíče (čas, hodnota): mezi nimi plynulý rozjezd a dojezd. U smyčky naváže poslední na první."""
        kl = sorted(klice, key=lambda q: q[0]); ts = [q[0] for q in kl]; vs = [np.asarray(q[1], float) for q in kl]
        if self.smycka:
            ts = [ts[-1] - self.d] + ts + [ts[0] + self.d]; vs = [vs[-1]] + vs + [vs[0]]
        o = []
        for x in self.t:
            i = np.searchsorted(ts, x, "right") - 1
            if i < 0: o.append(vs[0]); continue
            if i >= len(ts) - 1: o.append(vs[-1]); continue
            u = (x - ts[i]) / max(ts[i + 1] - ts[i], 1e-6); u = u ** 3 * (10 - 15 * u + 6 * u * u); o.append(vs[i] + (vs[i + 1] - vs[i]) * u)
        return np.array(o)

    def s(self, n=1, faze=0., a=1.):
        """Sinus, n celých cyklů za klip (u jednorázových n cyklů za sekundu)."""
        return a * np.sin(2 * math.pi * (self.t / self.d * n if self.smycka else self.t * n) + faze)

    def sum(self, a=1., seed=0, n=(1, 2, 3)):
        r = np.random.default_rng(seed); return sum(self.s(k, r.uniform(0, 6.28), a / (1 + i) * .6) for i, k in enumerate(n))

    def v(self, x, y, z): return np.stack(np.broadcast_arrays(*(np.asarray(q, float) + np.zeros(self.F) for q in (x, y, z))), -1)


# ---------------------------------------------------------------- ruka: klidové směry a prsty
def _ruka(s):
    h = P0[IX["hand" + s]]; d = j(P0[IX["middle_01" + s]] - h); c = j(P0[IX["middle_03" + s]] - P0[IX["middle_02" + s]]); dl = j((c - d) - d * ((c - d) @ d)); st = P0[IX["index_01" + s]] - P0[IX["pinky_01" + s]]; n = j(np.cross(d, st)); dl = n if n @ dl > 0 else -n
    return d, dl, j(st - d * (st @ d))
RUKA = {s: _ruka(s) for s in ("_l", "_r")}
UCHOP = (.088, .030)                                                          # střed drženého předmětu: podél prstů a do dlaně
PRSTY = {  # (ukazovák, prostředník, prsteník, malík) × (kořen, střed, špička), palec (k dlani, ohyb)
    "volne": ((10, 16, 8), (12, 18, 10), (14, 20, 10), (16, 20, 10), (5, 5)), "rovne": ((-10, -12, -8), (-10, -14, -8), (-10, -14, -8), (-8, -10, -6), (-8, -10)),
    "pest": ((62, 78, 40), (64, 80, 42), (66, 80, 42), (66, 76, 40), (42, 40)), "drzi": ((40, 52, 26), (44, 54, 28), (47, 55, 28), (50, 55, 28), (34, 22)),
    "tyc": ((52, 62, 32), (55, 64, 34), (57, 64, 34), (58, 62, 34), (42, 30)), "spetka": ((48, 34, 12), (54, 40, 16), (60, 48, 20), (62, 50, 20), (38, 6)),
    "ukaz": ((-6, -6, -4), (62, 80, 42), (66, 80, 42), (66, 76, 40), (40, 40)), "palec": ((62, 80, 44), (64, 82, 44), (66, 82, 44), (66, 78, 42), (-28, -12)),
    "telefon": ((22, 30, 20), (28, 34, 22), (30, 36, 22), (34, 38, 22), (22, 12)), "deska": ((0, 5, 4), (0, 5, 4), (0, 5, 4), (0, 5, 4), (34, 18)), "hrnek": ((30, 42, 24), (32, 42, 24), (34, 42, 24), (36, 42, 24), (30, 16)),
    "psani": ((24, 30, 14), (26, 32, 16), (26, 32, 16), (26, 30, 14), (12, 8)), "roztazene": ((-12, -10, -6), (-12, -12, -8), (-12, -12, -8), (-12, -10, -6), (-30, -10)),
}

# Držené věci v souřadnicích ruky (podél prstů, do dlaně, k ukazováku): bod úchopu, hlavní osa, vedlejší osa, prsty. Tvary dělá pomucky.py.
OSA_HROT = (.56, .80, -.20); OSA_SROUB = (.88, .22, .42); OSA_BATERKA = (.62, .05, .78)
VECI = {
    "hrot": dict(bod=(.092, .080, .035), osa=OSA_HROT, ref=(1, 0, 0), prsty="spetka"), "sroubovak": dict(bod=(.070, .038, .010), osa=OSA_SROUB, ref=(0, 1, 0), prsty="drzi"),
    "multimetr": dict(bod=(.078, .034, 0), osa=(0, 1, 0), ref=(0, 0, 1), prsty="telefon"), "mobil": dict(bod=(.078, .026, .01), osa=(0, 1, 0), ref=(0, 0, 1), prsty="telefon"), "tablet": dict(bod=(.165, .034, 0), osa=(0, 1, 0), ref=(0, 0, 1), prsty="deska"),
    "vrtacka": dict(bod=(.068, .030, -.01), osa=(1, 0, 0), ref=(0, 1, 0), prsty="pest"), "kleste": dict(bod=(.070, .034, 0), osa=(0, 0, 1), ref=(1, 0, 0), prsty="tyc"), "baterka": dict(bod=(.072, .034, 0), osa=OSA_BATERKA, ref=(0, 1, 0), prsty="tyc"),
    "hrnek": dict(bod=(.082, .048, .01), osa=(0, 0, 1), ref=(1, 0, 0), prsty="hrnek"), "hulka": dict(bod=(.070, .034, 0), osa=(0, 0, 1), ref=(1, 0, 0), prsty="tyc"), "kufrik": dict(bod=(.070, .034, 0), osa=(1, 0, 0), ref=(0, 1, 0), prsty="tyc"),
    "prst": dict(bod=(.182, .023, .035), osa=(.95, .3, 0), ref=(0, 1, 0), prsty="ukaz"),
}
def lok(s, v): d, p, q = RUKA[s]; return d * v[0] + p * v[1] + q * v[2]


class Klip:
    def __init__(self, zaklad, cas, cykly=1, od=0, do=None, cesta=None):
        """Základ = klip z animace_data, převzorkovaný na délku cas (cykly = kolikrát proběhne)."""
        d = np.load(cesta or os.path.join(HERE, "animace_data", zaklad + ".npz")); ii = [list(d["bones"]).index(n) for n in JM]; Q = d["rot"][od:do][:, ii]; L = d["loc"][od:do][:, ii]; n = len(Q)
        x = np.linspace(0, cykly * (n - 1), cas.F); x = np.where(x >= cykly * (n - 1) - 1e-9, n - 1 if not cas.smycka or cykly == int(cykly) else x, np.mod(x, n - 1)); i = np.minimum(x.astype(int), n - 2); u = x - i
        B = smes(q2mat(Q[i]), q2mat(Q[i + 1]), np.repeat(u[:, None], len(JM), 1)); self.cas = cas; self.F = cas.F; self.pan = P0[IX["pelvis"]] + (L[i, IX["pelvis"]] * (1 - u[:, None]) + L[i + 1, IX["pelvis"]] * u[:, None]) @ R0[IX["pelvis"]].T
        W = np.zeros((self.F, len(JM), 3, 3))
        for k, p in enumerate(RODIC): W[:, k] = R0[k] if p < 0 else W[:, p] @ (R0[p].T @ R0[k]) @ B[:, k]
        self.D = W @ T(R0)[None]; self.fk()

    def fk(self):
        self.P = np.zeros((self.F, len(JM), 3))
        for k, p in enumerate(RODIC):
            if p >= 0: self.P[:, k] = self.pan if JM[k] == "pelvis" else self.P[:, p] + np.einsum("fij,j->fi", self.D[:, p], P0[k] - P0[p])

    def zmraz(self, w=1., f=0):
        """Uklidní základ: přiblíží všechny snímky k jednomu (w = 1 úplně)."""
        A = np.repeat(self.D[f:f + 1], self.F, 0); self.D = smes(self.D, A, np.full(self.D.shape[:2], w)); self.pan = self.pan * (1 - w) + self.pan[f] * w; self.fk(); return self

    def otoc(self, kost, R, jen=False):
        """Natočí kost i s potomky (R ve světě, snímky × 3 × 3)."""
        R = np.broadcast_to(R, (self.F, 3, 3)); k = IX[kost]
        for q in ([k] if jen else POT[k]): self.D[:, q] = R @ self.D[:, q]
        self.fk(); return self

    def trup(self, predklon=0, uklon=0, otoceni=0, hlava=0.):
        """Rozloží natočení na tři díly páteře; hlava = kolik z toho hlava vyrovná zpátky."""
        for b, w in (("spine_01", .3), ("spine_02", .35), ("spine_03", .35)): self.otoc(b, euler(np.multiply(predklon, w), np.multiply(uklon, w), np.multiply(otoceni, w)))
        if hlava: self.hlava(np.multiply(predklon, -hlava), np.multiply(uklon, -hlava), np.multiply(otoceni, -hlava))
        return self

    def hlava(self, predklon=0, uklon=0, otoceni=0):
        for b, w in (("neck_01", .4), ("head", .6)): self.otoc(b, euler(np.multiply(predklon, w), np.multiply(uklon, w), np.multiply(otoceni, w)))
        return self

    def rameno(self, s, nahoru=0, dopredu=0):
        z = 1 if s == "_l" else -1; self.otoc("clavicle" + s, euler(0, np.multiply(nahoru, -z), np.multiply(dopredu, -z))); return self

    def panev(self, posun=(0, 0, 0), R=None, drz_nohy=True):
        """Posune a natočí pánev; chodidla zůstanou stát."""
        n = {s: (self.P[:, IX["foot" + s]].copy(), self.D[:, IX["foot" + s]].copy()) for s in ("_l", "_r")}; self.pan = self.pan + np.asarray(posun, float)
        if R is not None: self.otoc("pelvis", R)
        self.fk()
        if drz_nohy:
            for s, (p, D) in n.items(): self.noha(s, p, D)
        return self

    def _dva(self, a, b, c, cil, pol):
        """Dvoukostní IK z klidové polohy: vrátí natočení obou kostí."""
        A = self.P[:, IX[a]]; u0, l0 = P0[IX[b]] - P0[IX[a]], P0[IX[c]] - P0[IX[b]]; l1, l2 = np.linalg.norm(u0), np.linalg.norm(l0); d = cil - A; L = np.clip(np.linalg.norm(d, axis=-1), abs(l1 - l2) + .02, (l1 + l2) * .9985); d = j(d); pol = np.broadcast_to(np.asarray(pol, float), d.shape); pol = j(pol - d * (pol * d).sum(-1, keepdims=True))
        x = (l1 * l1 - l2 * l2 + L * L) / (2 * L); y = np.sqrt(np.maximum(l1 * l1 - x * x, 0)); B = d * x[:, None] + pol * y[:, None]; u, l = B, d * L[:, None] - B; n = np.cross(d, pol); n0 = np.cross(u0, l0); s = np.sign(np.einsum("fi,fi->f", np.cross(u, l), n))[:, None]; n = j(n) * np.where(s == 0, 1, s)
        return ram(u, n) @ ram(u0, n0).T, ram(l, n) @ ram(l0, n0).T

    def noha(self, s, kotnik, D=None, koleno=None):
        k = [IX[q + s] for q in ("thigh", "calf", "foot", "ball")]
        if koleno is None:
            c = self.P[:, k[1]] - self.P[:, k[0]]; koleno = np.einsum("fij,j->fi", self.D[:, IX["pelvis"]], np.array([.12 if s == "_l" else -.12, -1, .1])) + j(c) * .2
        a, b = self._dva("thigh" + s, "calf" + s, "foot" + s, np.broadcast_to(np.asarray(kotnik, float), (self.F, 3)), koleno); self.D[:, k[0]], self.D[:, k[1]] = a, b
        if D is not None: self.D[:, k[2]] = D; self.D[:, k[3]] = D
        self.fk(); return self

    def ruka(self, s, cil, smer, dlan, prsty="volne", loket=None, w=1., uchop=True, prsty_w=None, zapesti=None, H=None):
        """Ruku dostane na cíl (střed drženého předmětu, nebo zápěstí při uchop=False). smer = kam míří prsty, dlan = kam se dívá dlaň."""
        z = 1. if s == "_l" else -1.; F = self.F; ar = lambda v: np.broadcast_to(np.asarray(v, float), (F, 3)); d0, p0, s0 = RUKA[s]; H = ram(ar(smer), ar(dlan)) @ ram(d0, p0).T if H is None else np.broadcast_to(H, (F, 3, 3))
        if zapesti is not None: H = zapesti @ H
        c = ar(cil) - (np.einsum("fij,j->fi", H, d0 * UCHOP[0] + p0 * UCHOP[1]) if uchop else 0); lo = ar(loket if loket is not None else (.75 * z, .35, -1.))
        a, b = self._dva("upperarm" + s, "lowerarm" + s, "hand" + s, c, lo); l0 = j(P0[IX["hand" + s]] - P0[IX["lowerarm" + s]]); q = mat2q(T(b) @ H); tw = 2 * np.degrees(np.arctan2(q[:, 1:] @ l0, q[:, 0])); tw = (tw + 180) % 360 - 180; b = b @ rotv(l0, np.unwrap(np.radians(tw)) * 180 / math.pi * .5)
        w = np.broadcast_to(np.asarray(w, float), (F,)); pw = w if prsty_w is None else np.broadcast_to(np.asarray(prsty_w, float), (F,)); st = {IX[k + s]: self.D[:, IX[k + s]].copy() for k in ("upperarm", "lowerarm", "hand")}; h0 = self.D[:, IX["hand" + s]].copy()
        fin = [q for q in POT[IX["hand" + s]] if q != IX["hand" + s]]; rel = {q: T(h0) @ self.D[:, q] for q in fin}
        for q, N in zip((IX[k + s] for k in ("upperarm", "lowerarm", "hand")), (a, b, H)): self.D[:, q] = smes(st[q], N, w)
        for q in fin: self.D[:, q] = self.D[:, IX["hand" + s]] @ rel[q]
        self.fk(); self.prsty(s, prsty, pw); return self

    def nastroj(self, s, vec, cil, kam, ref=None, prsty=None, kroutit=0, w=1., loket=None, posun=0., prsty_w=None):
        """Ruka s věcí z VECI: bod věci přijde na cil, její osa míří kam (ref = kam míří vedlejší osa), kroutit = otočení kolem osy ve °, posun = cil leží o tolik dál na ose."""
        v = VECI[vec]; F = self.F; ar = lambda q: np.broadcast_to(np.asarray(q, float), (F, 3)); kam = j(ar(kam)); H = ram(kam, ar(ref)) @ ram(lok(s, v["osa"]), lok(s, v["ref"])).T; H = rotv(kam, np.broadcast_to(np.asarray(kroutit, float), (F,))) @ H
        return self.ruka(s, ar(cil) - kam * posun - np.einsum("fij,j->fi", H, lok(s, v["bod"])), None, None, prsty or v["prsty"], loket, w, uchop=False, prsty_w=prsty_w, H=H)

    def bod(self, s, v):
        """Bod zadaný v ruce (podél prstů, do dlaně, k ukazováku) ve světě."""
        return self.P[:, IX["hand" + s]] + np.einsum("fij,j->fi", self.D[:, IX["hand" + s]], lok(s, v))

    def prsty(self, s, poza, w=1.):
        """poza = jméno z PRSTY, nebo seznam (jméno, váha po snímcích)."""
        d0, p0, s0 = RUKA[s]; H = self.D[:, IX["hand" + s]]; w = np.broadcast_to(np.asarray(w, float), (self.F,)); osa = np.cross(d0, p0); poza = [(poza, 1.)] if isinstance(poza, str) else poza
        U = sum(np.broadcast_to(np.asarray(v, float), (self.F,))[:, None, None] * np.array([np.r_[PRSTY[n][i], [0] * (3 - len(PRSTY[n][i]))] for i in range(5)])[None] for n, v in poza)
        for i, f in enumerate(("index", "middle", "ring", "pinky")):
            c = 0
            for k in range(3): c = c + U[:, i, k]; q = IX[f"{f}_0{k+1}{s}"]; self.D[:, q] = smes(self.D[:, q], H @ rotv(osa, c), w)
        t = j(P0[IX["thumb_02" + s]] - P0[IX["thumb_01" + s]]); o = j(np.cross(t, p0 * .75 - s0 * .65))
        for k in range(3): q = IX[f"thumb_0{k+1}{s}"]; self.D[:, q] = smes(self.D[:, q], H @ rotv(o, U[:, 4, 0] * (.55, .85, 1)[k] + U[:, 4, 1] * (0, .5, 1.3)[k]), w)
        self.fk(); return self

    def data(self):
        """Lokální kvaterniony a posun pánve ve formátu animace_data."""
        W = self.D @ R0[None]; Q = np.zeros((self.F, len(JM), 4)); Q[..., 0] = 1; L = np.zeros((self.F, len(JM), 3))
        if self.cas.smycka: W[-1] = W[0]; self.pan[-1] = self.pan[0]
        for k, p in enumerate(RODIC):
            if p >= 0: Q[:, k] = mat2q(T(R0[p].T @ R0[k]) @ T(W[:, p]) @ W[:, k])
        for f in range(1, self.F): Q[f] = np.where((Q[f] * Q[f - 1]).sum(-1, keepdims=True) < 0, -Q[f], Q[f])
        L[:, IX["pelvis"]] = (self.pan - P0[IX["pelvis"]]) @ R0[IX["pelvis"]]; return Q, L

    def uloz(self, jm):
        Q, L = self.data(); np.savez_compressed(os.path.join(HERE, "animace_data", jm + ".npz"), bones=np.array(JM), rot=Q.astype(np.float32), loc=L.astype(np.float32)); return self


def drat(jmena, cesta, n=8, vel=170):
    """Rychlý náhled: drátěné postavičky, řádek = klip, zepředu zprava a z boku."""
    from PIL import Image, ImageDraw
    o = Image.new("RGB", (n * vel * 2, len(jmena) * vel), (20, 24, 32)); g = ImageDraw.Draw(o); C = {"_l": (90, 200, 255), "_r": (255, 150, 70)}
    for r, jm in enumerate(jmena):
        d = np.load(os.path.join(HERE, "animace_data", jm + ".npz")); c = Cas((len(d["rot"]) - 1) / FPS, True); K = Klip(jm, c)
        for i in range(n):
            f = int(i * (K.F - 1) / n if i else 0)
            for v, az in enumerate((-32, -90)):
                a = math.radians(az); X = K.P[f] @ np.array([[math.cos(a), 0], [-math.sin(a), 0], [0, 1]]); x0 = (i * 2 + v) * vel + vel / 2; y0 = (r + 1) * vel - 12; s = (vel - 24) / 2.05; pt = lambda q: (x0 + X[q, 0] * s, y0 - X[q, 1] * s)
                g.line((x0 - 60, y0, x0 + 60, y0), fill=(60, 70, 85))
                for k, p in enumerate(RODIC):
                    if p > 0: g.line((*pt(p), *pt(k)), fill=C.get(JM[k][-2:], (230, 235, 240)), width=1 if "0" in JM[k] and JM[k][-1] in "lr" else 3)
                h = X[IX["head"]] + (X[IX["head"]] - X[IX["neck_01"]]) * .7; g.ellipse((x0 + h[0] * s - 8, y0 - h[1] * s - 9, x0 + h[0] * s + 8, y0 - h[1] * s + 8), outline=(230, 235, 240))
        g.text((4, r * vel + 4), f"{jm} {K.F}", fill=(255, 230, 90))
    o.save(cesta)
