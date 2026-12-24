"""Společná textura pro všechny náhodné lidi (../textury/T_Lide_BC.jpg) a popis dlaždic (_prace/lide_atlas.npz).
Spuštění: blender -b -P lide_atlas.py. Látky a vlasy jsou v ní šedé, barvu jim dá až hra podle oblasti (vlasy, vrch, spodek, doplněk)."""
import sys, os, glob; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import textury as T

N = 4096; KRAJ = 8; NIC, VLASY, VRCH, SPODEK, DOPLNEK = range(5)
# kůže: (složka, obočí, barva obočí)
KUZE = {
    "m1": ("young_caucasian_male", 1, (62, 42, 28)), "m2": ("young_caucasian_male2", 2, (52, 36, 26)), "m3": ("middleage_caucasian_male", 1, (70, 52, 40)), "m4": ("old_caucasian_male", 2, (150, 140, 130)),
    "m5": ("jartur69_middleage_slavic_male_with_genitals_and_beard", 2, (58, 42, 32)), "m6": ("jartur69_old_slavic_male_with_genitals_and_beard", 2, (140, 130, 122)), "m7": ("young_asian_male", 1, (28, 22, 20)), "m8": ("young_african_male", 2, (16, 12, 10)),
    "z1": ("young_caucasian_female", 1, (74, 52, 38)), "z2": ("young_caucasian_female2", 1, (60, 42, 32)), "z3": ("middleage_caucasian_female", 1, (84, 62, 48)), "z4": ("old_caucasian_female", 1, (140, 128, 118)),
    "z5": ("young_asian_female", 1, (30, 24, 22)), "z6": ("young_african_female", 1, (18, 14, 12)),
}
# oblečení: (textura, AO, {část sítě podle velikosti: oblast}, výchozí oblast)
SATY = {
    "female_casualsuit01": ("_diffuse", {0: VRCH, 1: SPODEK}, VRCH), "female_elegantsuit01": ("_diffuse", {0: VRCH, 1: SPODEK}, VRCH), "female_sportsuit01": ("_diffuse", {0: VRCH, 1: SPODEK}, VRCH),
    "male_casualsuit01": ("_diffuse", {}, VRCH), "male_casualsuit03": ("_diffuse", {0: VRCH, 1: SPODEK}, VRCH), "male_casualsuit05": ("_diffuse", {0: VRCH, 1: SPODEK, 2: NIC, 3: VRCH}, VRCH),
    "male_casualsuit06": ("_diffuse", {0: VRCH, 1: SPODEK}, VRCH), "male_worksuit01": ("_diffuse", {1: VRCH}, SPODEK), "male_elegantsuit01": ("_diffuse", {0: VRCH, 1: SPODEK}, NIC),
    "toigo_female_suit_2": ("Fsuit2.png", {0: VRCH, 1: SPODEK, 4: NIC, 5: NIC}, NIC), "toigo_male_double-breasted_suit": ("DB-suit.png", {0: SPODEK, 1: VRCH}, NIC),
    "toigo_fisherman_sweater": ("shirt-knit.png", {}, VRCH), "namuhekam_male_polo_shirt": ("Polo_Base_Color.png", {}, VRCH), "cortu_cargo_pants": ("cargo_pants_diff.png", {}, SPODEK), "toigo_wool_pants": ("Pants_wool.png", {}, SPODEK),
}
BOTY = {"shoes01": (84, 54, 36), "shoes02": (58, 46, 38), "shoes03": None, "shoes05": (138, 141, 146), "shoes06": (52, 56, 66), "toigo_ankle_boots_female": (66, 50, 42)}
HLAVY = ["afro01", "bob01", "bob02", "braid01", "long01", "ponytail01", "short01", "short02", "short03", "short04", "cortu_straight_bangs", "culturalibre_hair_05", "toigo_blunt_bob"]
VLASY_JAKO = {"toigo_blunt_bob_with_bangs": "AuburnHair.png", "toigo_curled_under_bob": "GingerHair.png", "toigo_inverted_bob": "GoldenBlondHair.png", "toigo_inverted_bob_with_bangs": "BlackHair.png"}
OCI = ["brown", "blue", "green", "grey"]
PLASTE = ["prosivka", "kabat", "mikina", "bunda"]
# paleta doplňků: navíc látky, které hra přebarví
LATKY = {"latka": .74, "latka_tmava": .5, "latka_svetla": .92, "latka_zebra": .62}

fx = (np.array([.638, .72, 1.0]), np.array([0, .2, 1.])); fy = (np.array([.175, .38, .655, .855]), np.array([0, .22, .78, 1.]))      # obličej dostane víc místa než temeno


SATY_JAKO = {"toigo_female_double-breasted_suit": "toigo_male_double-breasted_suit"}


def obj(p):
    V, U, F = [], [], []
    for l in open(p, errors="ignore"):
        q = l.split()
        if not q: continue
        if q[0] == "v": V.append(q[1:4])
        elif q[0] == "vt": U.append(q[1:3])
        elif q[0] == "f": F.append([tuple(int(x or 0) - 1 for x in w.split("/")[:2]) for w in q[1:]])
    return np.array(V, float), np.array(U, float), F


def casti(V, F):
    par = list(range(len(V)))
    def f(a):
        while par[a] != a: par[a] = par[par[a]]; a = par[a]
        return a
    for q in F:
        for a, _ in q[1:]: par[f(a)] = f(q[0][0])
    G = {}
    for i, q in enumerate(F): G.setdefault(f(q[0][0]), []).append(i)
    return sorted(G.values(), key=len, reverse=True)


def mapa_oblasti(jm, D, n=1024):
    """Pro každý bod textury oblečení: 0 = mimo, jinak oblast + 1."""
    _, dil, vych = SATY[jm]; V, U, F = obj(glob.glob(f"{D}/clothes/{jm}/*.obj")[0]); im = Image.new("L", (n, n), 0); d = ImageDraw.Draw(im)
    for i, c in enumerate(casti(V, F)):
        o = dil.get(i, vych)
        for k in c:
            p = [(U[t][0] * n, (1 - U[t][1]) * n) for _, t in F[k]]
            if jm == "male_casualsuit01": m = V[[v for v, _ in F[k]]].mean(0); u = np.mean(p, 0) / n; o = VRCH if abs(m[0]) > 3 or m[1] > 1.35 else SPODEK; o = NIC if (u[0] <= .345 and u[1] < .31) or (u[0] >= .70 and u[1] < .195) else o
            d.polygon(p, fill=o + 1, outline=o + 1)
    return np.asarray(im)


def roztahni(m, a, kol=24):
    """Barva kolem dílků se protáhne do okolí, aby na švech neprosvítalo pozadí."""
    a = a.copy(); m = m.astype(bool).copy()
    for k in (1, 2, 4, 8, 16):
        s = np.zeros_like(a); w = np.zeros(m.shape, np.float32)
        for dy, dx in ((-k, 0), (k, 0), (0, -k), (0, k)):
            r = np.roll(m, (dy, dx), (0, 1)); s += np.roll(a, (dy, dx), (0, 1)) * r[..., None]; w += r
        n = ~m & (w > 0); a[n] = s[n] / w[n][:, None]; m |= n
    a[~m] = a[m].mean(0) if m.any() else .5; return a


def sedy(a, m, stred=.74, kontrast=1.):
    """Šedá s mediánem stred: hra ji vynásobí barvou."""
    L = a @ np.array([.3, .59, .11], np.float32); med = max(np.median(L[m]), .02); return np.clip(stred * np.clip(L / med, .05, 2.2) ** kontrast, 0, 1)


def bez_znacky(a, jm):
    """Fotky bot v MakeHuman mají na sobě značky skutečných výrobců, ty do hry nepatří."""
    n = a.shape[0]; q = n / 2048; a = a.copy()
    def zaplata(x0, y0, x1, y1, dx, dy=0):
        x0, y0, x1, y1, dx, dy = (int(v * q) for v in (x0, y0, x1, y1, dx, dy)); m = np.zeros((n, n), np.float32); m[y0:y1, x0:x1] = 1; m = T.blur(m, 7 * q)[..., None]; a[:] = a * (1 - m) + (np.roll(a, (dy, dx), (0, 1)) + np.roll(a, (dy, -dx), (0, 1))) / 2 * m
    if jm == "shoes06": zaplata(938, 1612, 1078, 1712, 0, 118); zaplata(985, 1190, 1110, 1300, 0, -70)
    if jm == "shoes05":
        L = a.mean(2); yy, xx = np.mgrid[0:n, 0:n] / q; r = (yy > 1080) & (yy < 1475) & (((xx > 440) & (xx < 790)) | ((xx > 1180) & (xx < 1590)))
        m = T.blur((r & (L < .42)).astype(np.float32), 5 * q); m = T.blur((m > .06).astype(np.float32), 2 * q)[..., None]; sv = np.median(a[r & (L > .6)], 0); a = a * (1 - m) + sv * T.noise(n, 3, .05)[..., None] * m
        g = (a[..., 1] > a[..., 0] + .06) & (a[..., 1] > a[..., 2] + .06); g = T.blur((T.blur(g.astype(np.float32), 4 * q) > .15).astype(np.float32), 2 * q)[..., None]; a = a * (1 - g) + a.mean(2, keepdims=True) * 1.2 * g
    return np.clip(a, 0, 1)


def vzorek(a, X, Y):
    h, w = a.shape[:2]; x = np.clip(X * w - .5, 0, w - 1.001); y = np.clip(Y * h - .5, 0, h - 1.001); i, j = x.astype(int), y.astype(int); f, g = (x - i)[..., None], (y - j)[..., None]
    return a[j, i] * (1 - f) * (1 - g) + a[j, i + 1] * f * (1 - g) + a[j + 1, i] * (1 - f) * g + a[j + 1, i + 1] * f * g


def plast_vzor(jm, n=512):
    """Kreslená látka pláště: vlevo 60 % trup (u = úhel, uprostřed zapínání; v = výška), vpravo rukáv."""
    s = 2; M = n * s; yy, xx = np.mgrid[0:M, 0:M] / M; sum_ = T.noise(M, 11, .06); trup = xx < .6; u = np.where(trup, xx / .6, (xx - .6) / .4); r = np.random.default_rng(5); a = np.ones((M, M), np.float32) * .74
    cara = lambda d, w: np.exp(-(d / w) ** 2)
    if jm == "prosivka":
        p = 13.; f = (yy * p + .05 * np.sin(u * 40) + .03 * np.sin(u * 93 + yy * 7)) % 1; a *= .70 + .46 * np.sin(np.pi * f) ** .55 - .16 * f; vr = np.asarray(Image.fromarray((r.random((60, 170)) * 255).astype(np.uint8)).resize((M, M), Image.BICUBIC)) / 255. - .5; a *= 1 + .22 * vr * np.sin(np.pi * f)
    elif jm == "kabat": big = np.asarray(Image.fromarray((r.random((300, 300)) * 255).astype(np.uint8)).resize((M, M), Image.BICUBIC)) / 255. - .5; a *= 1 + .16 * big; a *= T.noise(M, 4, .10)
    elif jm == "mikina": a *= 1 + .05 * np.sin(xx * M * .9) * np.sin(yy * M * .45); a *= T.noise(M, 9, .06)
    else: a *= T.noise(M, 2, .04); vr = np.asarray(Image.fromarray((r.random((22, 34)) * 255).astype(np.uint8)).resize((M, M), Image.BICUBIC)) / 255. - .5; a *= 1 + .16 * vr
    c = np.where(trup, np.abs(u - .5), 9.); lem = (yy > .955); hore = yy < .02
    if jm in ("prosivka", "bunda", "mikina"):                                          # zip, kapsy
        a *= 1 - .45 * cara(c, .006); a = np.where(c < .0035, .28, a)
        if jm != "mikina":
            for sx in (-1, 1): d = np.abs((u - .5) - sx * (.115 + .10 * (yy - .62))); k = trup & (yy > .58) & (yy < .76); a = np.where(k, a * (1 - .5 * cara(d, .005)), a)
        else:                                                                         # klokaní kapsa
            k = trup & (yy > .60) & (yy < .86) & (c < .15 - .06 * np.clip((.70 - yy) / .1, 0, 1)); h = T.blur(k.astype(np.float32), 3 * s); a *= 1 - .9 * h * (1 - h); a = np.where((c < .035) & (c > .028) & trup & (yy < .22), .95, a)
    if jm == "bunda":
        for z in (.30, .33): a *= np.where(trup, 1 - .28 * cara(yy - z, .003), 1)
        k = trup & (np.abs(np.abs(u - .5) - .10) < .035) & (yy > .36) & (yy < .43); h = T.blur(k.astype(np.float32), 2 * s); a *= 1 - 1.1 * h * (1 - h)
    if jm == "kabat":
        kl = trup & (np.abs(u - .525) < .004); a *= 1 - .4 * T.blur(kl.astype(np.float32), 2 * s)
        for sx in (-1, 1):                                                            # klopy a kapsy
            d = (u - .5) - sx * np.clip(.10 - .42 * np.abs(yy - .10), 0, 1); k = trup & (yy < .30) & (np.sign(u - .5) == sx) & (np.abs(u - .5) < np.clip(.105 - .34 * np.abs(yy - .06), 0, 1)); h = T.blur(k.astype(np.float32), 3 * s); a *= 1 - .9 * h * (1 - h); a *= 1 + .06 * h
            k = trup & (np.abs(u - .5 - sx * .16) < .055) & (yy > .52) & (yy < .56); h = T.blur(k.astype(np.float32), 2 * s); a *= 1 - 1.2 * h * (1 - h)
        for y in (.34, .43, .52):
            for ux in (.485, .55): d = np.hypot((u - ux) * 1.6, yy - y); a = np.where(trup & (d < .010), .22, a); a = np.where(trup & (d < .013) & (d >= .010), .5, a)
    if jm in ("mikina", "prosivka", "bunda"): z = 1 + .10 * np.sin(xx * M * .35); a = np.where(lem, .58 * z, a); a = np.where(np.abs(yy - .955) < .003, .4, a)
    a *= sum_ ** .5; a *= 1 - .10 * np.clip((yy - .5) * 2, 0, 1); im = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).resize((n, n), Image.LANCZOS); return np.repeat(np.asarray(im)[..., None].astype(np.float32) / 255, 3, 2)


def oboci_masky(D):
    """Obočí se namaluje rovnou do obličeje, aby nepotřebovalo průhledný materiál. V textuře kůže leží obličej na boku: dolů je +x, nos má y = 1058."""
    V = {}
    for i in (1, 2, 3):
        A = Image.open(f"{D}/eyebrows/eyebrow00{i}/eyebrow00{i}.png").convert("RGBA").resize((980, 980), Image.LANCZOS).getchannel("A").crop((20, 270, 960, 560)); b = A.getbbox(); a = np.asarray(A.crop((0, 0, 940, 260)).crop(A.crop((0, 0, 940, 260)).getbbox()).resize((112, 27), Image.LANCZOS)).astype(np.float32) / 255; M = np.zeros((2048, 2048), np.float32); x0 = 1662
        for r in range(a.shape[0]):
            for c in range(a.shape[1]): M[1058 - 27 - c, x0 + r] = M[1058 + 27 + c, x0 + r] = a[r, c]
        V[str(i)] = np.clip(T.blur(M, .7) * 1.25, 0, 1)
    return V


def vyrob(D, W, OUT):
    ims = []; ob = {}                                                                 # (název, š, v, obrázek)
    oboci = oboci_masky(D)
    for k, (sl, ob_i, bar) in KUZE.items():
        f = [p for p in glob.glob(f"{D}/skins/{sl}/*.png") if "diffuse" in p or "lsdif" in p][0]; a = T.load(f); cil = np.array([.86, .69, .59] if k in ("z1", "z2", "z5") else [.83, .66, .56], np.float32); c = a[840:1270, 1560:1900].reshape(-1, 3); c = np.median(c, 0); a = np.clip(a * (cil / c) ** (.8 if k not in ("m8", "z6") else .12), 0, 1); m = oboci[str(ob_i)][..., None] * (.62 if k[0] == "z" else .8); w, h = 576 - 2 * KRAJ, 704 - 2 * KRAJ
        b = a * (1 - m) + T.rgb(bar) * m; X = np.interp((np.arange(w * 2) + .5) / w / 2, fx[1], fx[0]); Y = np.interp((np.arange(h * 2) + .5) / h / 2, fy[1], fy[0]); q = vzorek(b, *np.meshgrid(X, Y)); q = q.reshape(h, 2, w, 2, 3).mean((1, 3)); ims.append(("oblicej_" + k, q)); ims.append(("telo_" + k, np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize((256 - 2 * KRAJ,) * 2, Image.LANCZOS)) / 255.))
    for jm, (tx, _, _) in SATY.items():
        f = f"{D}/clothes/{jm}/{jm}_diffuse.png" if tx == "_diffuse" else f"{D}/clothes/{jm}/{tx}"; a = T.load(f, 1024); R = mapa_oblasti(jm, D); ob[jm] = R; v = np.zeros((1024, 1024, 3), np.float32) + .74
        if jm == "male_elegantsuit01": L = a.mean(2); R = R.copy(); R[(R == VRCH + 1) & (T.blur((L > .30).astype(np.float32), 2) > .5)] = NIC + 1; ob[jm] = R
        for o in (NIC, VRCH, SPODEK):
            m = R == o + 1
            if not m.any(): continue
            if o == NIC: q = a * .25 + a.mean(2, keepdims=True) * .75; q = np.clip(q * (.86 / max(np.percentile(q[m], 80), .5)), 0, 1); v[m] = q[m]
            else:
                flat_ = jm in ("female_casualsuit01", "female_sportsuit01", "male_casualsuit06") and o == VRCH or jm == "male_worksuit01" and o == VRCH       # trička měla potisk, dostanou čistou látku
                g = T.noise(1024, 5, .05) * .76 if flat_ else sedy(a, m, .74, .8 if jm not in ("cortu_cargo_pants", "male_elegantsuit01", "toigo_wool_pants") else .45); v[m] = np.clip(g, 0, 1)[m][:, None]
        ao = f"{D}/clothes/{jm}/{jm}_ao.png"
        if os.path.exists(ao): v = T.ao(v, ao, .75, 1024)
        v = roztahni(R > 0, v); ims.append(("saty_" + jm, v))
    for jm in PLASTE: ims.append(("plast_" + jm, plast_vzor(jm)))
    for jm in HLAVY:
        f = [p for p in glob.glob(f"{D}/hair/{jm}/*.png") if not any(s in p.lower() for s in ("norm", "spec", "bump"))][0]; a = np.asarray(Image.open(f).convert("RGBA").resize((1024, 1024), Image.LANCZOS)).astype(np.float32) / 255; m = a[..., 3] > .45
        g = sedy(a[..., :3], m, .66, .5); g = np.repeat(np.clip(g, .34, 1)[..., None], 3, 2); ims.append(("vlasy_" + jm, roztahni(m, g)))
    for jm, bar in BOTY.items():
        f = [p for p in glob.glob(f"{D}/clothes/{jm}/*.png") if not any(s in p.lower() for s in ("norm", "spec"))][0]; a = bez_znacky(T.load(f, 1024), jm); a = T.tint(a, np.ones(a.shape[:2], np.float32), bar, .75) if bar else np.clip(a * 1.5 + .02, 0, 1); ims.append(("boty_" + jm, a))
    for jm in OCI: ims.append(("oko_" + jm, T.load(f"{D}/eyes/materials/{jm}_eye.png", 256) * np.array([.84, .87, .88], np.float32)))
    pal = np.zeros((16 * 8, 16 * 8, 3), np.float32); kl = list(T.PALETA) + list(LATKY)
    for i, k in enumerate(kl): pal[i // 8 * 16:i // 8 * 16 + 16, i % 8 * 16:i % 8 * 16 + 16] = T.rgb(T.PALETA[k][0]) if k in T.PALETA else LATKY[k]
    ims.append(("paleta", pal))
    vel = lambda n: (576, 704) if n.startswith("oblicej") else (512, 512) if n[:4] in ("saty", "plas") else (320, 320) if n.startswith("vlasy") else (256, 256) if n[:4] in ("telo", "boty") else (112, 112) if n.startswith("oko") else (144, 144)
    at = np.zeros((N, N, 3), np.float32) + .74; D_ = {}      # volné místo je neutrální šedá, z ní se barví věci do ruky
    x = y = rada = 0
    for n, a in sorted(ims, key=lambda t: (-vel(t[0])[1], t[0])):
        w, h = vel(n)
        if x + w > N: x = 0; y += rada; rada = 0
        rada = max(rada, h)
        if y + h > N: raise RuntimeError("atlas je plný u " + n)
        i = np.asarray(Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).resize((w - 2 * KRAJ, h - 2 * KRAJ), Image.LANCZOS)).astype(np.float32) / 255; at[y:y + h, x:x + w] = np.pad(i, ((KRAJ, KRAJ), (KRAJ, KRAJ), (0, 0)), "edge"); D_[n] = np.array([x + KRAJ, y + KRAJ, w - 2 * KRAJ, h - 2 * KRAJ]) / N; x += w
    T.save(at, os.path.join(OUT, "textury", "T_Lide_BC.jpg"), 90); np.savez_compressed(os.path.join(W, "lide_atlas.npz"), **{"d_" + k: v for k, v in D_.items()}, **{"o_" + k: v for k, v in ob.items()}); print("HOTOVO atlas", len(ims), "dlaždic, zaplněno do", (y + rada) / N)


if __name__ == "__main__":
    import lib
    vyrob(lib.DATA, lib.WORK, lib.OUT)
