"""Seznam postav. Všechny jsou smyšlené; základ těla, oblečení a vlasů je z MakeHuman (CC0)."""
import os
import textury as T
from skorapka import vesta, brneni, skraboska

SH = "clothes/{0}/{0}.mhclo"; HA = "hair/{0}/{0}.mhclo"


def dily(*clothes, vlasy=None, oci=True, oboci="eyebrow001", rasy="eyelashes01"):
    d = [("oci", "eyes/low-poly/low-poly.mhclo", "Eyes"), ("oboci", f"eyebrows/{oboci}/{oboci}.mhclo", "Eyebrows"), ("rasy", f"eyelashes/{rasy}/{rasy}.mhclo", "Eyelashes")]
    d += [(k, SH.format(n), "Clothes") for k, n in clothes]
    if vlasy:
        d.append(("vlasy", HA.format(vlasy), "Hair"))
    return d


def cesta(c, rel):
    return os.path.join(c["DATA"], rel)


def ukaz(c, name):                                  # jméno textury už hotové?
    return os.path.join(c["TEX"], name)


def spolecne(c, kuze, oci="brown", vlasy=None, barva_vlasu=None, oboci="eyebrow001", rasy="eyelashes01", detail=1., kuze_uprava=None):
    """Kůže, oči, obočí, řasy a vlasy."""
    pid = c["S"]["asset"]
    n = f"T_{pid}_Kuze_BC.jpg"; a = T.load(cesta(c, kuze))
    if kuze_uprava: a = kuze_uprava(a)
    T.save(a, ukaz(c, n)); c["slot"](c["skin"], "M_Kuze", n, None, .52)
    n = f"T_Oci_{oci}_BC.png"
    if not os.path.exists(ukaz(c, n)): T.save(T.load(cesta(c, f"eyes/materials/{oci}_eye.png"), 512) * (np.array([.80, .86, .88], np.float32) if oci == "brown" else 1), ukaz(c, n))
    c["slot"](c["fr"]["oci"], "M_Oci", n, None, .12)
    def vlas(src, dst, color, size, nrm=None):
        a = T.load(cesta(c, src), size, "RGBA")
        if color:
            m = a[..., 3] > .4; L = a[..., :3] @ np.array([.3, .59, .11], dtype=np.float32); k = np.clip(L / max(np.median(L[m]), .02), .2, 2.4)[..., None] ** .85
            b = T.rgb(color) * k; g = b.mean(-1, keepdims=True); a[..., :3] = np.clip(b + (g - b) * np.clip((k - .9) * .35, 0, .4), 0, 1)       # odlesky méně syté
        T.save(a, ukaz(c, dst))
    bc = barva_vlasu or (60, 42, 30)
    tm = tuple(int(x * .75) for x in bc)
    vlas(f"eyebrows/{oboci}/{oboci}.png", f"T_{pid}_Oboci_BC.png", tm, 512); c["slot"](c["fr"]["oboci"], "M_Oboci", f"T_{pid}_Oboci_BC.png", None, .8, 0, "mask")
    vlas(f"eyelashes/{rasy}/{rasy}.png", f"T_Rasy_{rasy}_BC.png", None, 512); c["slot"](c["fr"]["rasy"], "M_Rasy", f"T_Rasy_{rasy}_BC.png", None, .8, 0, "mask")
    if vlasy and "vlasy" in c["fr"]:
        bcf, nf = vlasy
        vlas(bcf, f"T_{pid}_Vlasy_BC.png", barva_vlasu, 1024)
        nn = None
        if nf:
            nn = f"T_{os.path.basename(nf).split('.')[0]}_N.jpg"; T.normal_dx(cesta(c, nf), ukaz(c, nn), 1024)
        c["slot"](c["fr"]["vlasy"], "M_Vlasy", f"T_{pid}_Vlasy_BC.png", nn, .55, 0, "mask")


def normala(c, src, name, size=2048):
    n = f"T_{name}_N.jpg"
    if not os.path.exists(ukaz(c, n)): T.normal_dx(cesta(c, src), ukaz(c, n), size)
    return n


def pod_prilbu(c, z, dz=.012):
    """Vlasy nad okrajem přilby odstraní, aby neprostupovaly."""
    import bmesh
    o = c["fr"]["vlasy"]; bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, z + dz), plane_no=(0, 0, 1), clear_outer=True)
    bm.to_mesh(o.data); bm.free()


def delka_vlasu(c, z):
    """Dlouhé vlasy zkrátí a jejich konce naváže na hrudník, aby při otočení hlavy neprojely ramenem."""
    from lib import orizni, weights, set_weights
    o = c["fr"]["vlasy"]; orizni(o, z, False); B = c["bones"]; W = weights(o, B); zz = np.array([v.co.z for v in o.data.vertices]); k = np.clip((zz - z) / .13, 0, 1)[:, None]; k = k * k * (3 - 2 * k)
    N = np.zeros_like(W); N[:, B.index("spine_03")] = .6; N[:, B.index("neck_01")] = .4; set_weights(o, W * k + N * (1 - k), B)


def opalena(a):
    return np.clip(a * np.array([.97, .90, .83], np.float32), 0, 1)


def pod_vestou(c):
    """Oblečení schované pod poslední přidanou vestou pryč, aby při pohybu neprostupovalo."""
    from lib import skryj_kuzi
    for q in c["S"]["povrch"]: skryj_kuzi(c["fr"][q], [c["kit"].parts[-1]], .07, .03)


def boty(c, key, name, color=None, rough=.6, detail=.9):
    import bmesh                                                    # ponožky schované v nohavicích pryč, ať neprostupují
    lem = min(min(v.co.z for v in c["fr"][q].data.vertices) for q in c["S"]["povrch"]); o = c["fr"][key]; bm = bmesh.new(); bm.from_mesh(o.data)
    if lem < .3: bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, max(lem + .02, .105)), plane_no=(0, 0, 1), clear_outer=True)
    bm.to_mesh(o.data); bm.free()
    n = f"T_{c['S']['asset']}_Boty_BC.jpg"; d = cesta(c, f"clothes/{name}"); a = T.load(os.path.join(d, name + "_diffuse.png"), 1024)
    import numpy as np
    from lide_atlas import bez_znacky                                # na fotkách bot v MakeHuman jsou značky skutečných výrobců, do hry nepatří
    a = np.concatenate([bez_znacky(a[..., :3], name), a[..., 3:]], 2) if a.shape[2] > 3 else bez_znacky(a, name)
    if color: a = T.tint(a, np.ones(a.shape[:2], np.float32), color, detail)
    T.save(a, ukaz(c, n)); nn = None
    if os.path.exists(os.path.join(d, name + "_normal.png")): nn = normala(c, f"clothes/{name}/{name}_normal.png", name, 1024)
    c["slot"](c["fr"][key], "M_Boty", n, nn, rough)


# ---------------------------------------------------------------- jednotlivé postavy
def elektrikar(c, k):
    a = T.load(cesta(c, "clothes/male_worksuit01/male_worksuit01_diffuse.png")); h, s, v = T.hsv(a)
    bila = T.rect(.30, .04, .69, .345); mont = ((h > .5) & (h < .75) & (s > .25)).astype("float32")
    mont = T.blur(mont, 1.2)
    a = T.tint(a, mont, (34, 52, 98), .9); a = T.flat(a, bila, (188, 194, 200), 3, .035)
    a = T.ao(a, cesta(c, "clothes/male_worksuit01/male_worksuit01_ao.png"), .7)
    T.save(a, ukaz(c, "T_Elektrikar_Obleceni_BC.jpg"))
    c["slot"](c["fr"]["oblek"], "M_Obleceni", "T_Elektrikar_Obleceni_BC.jpg", normala(c, "clothes/male_worksuit01/male_worksuit01_normal.png", "Montérky".replace("é", "e")), .82)
    boty(c, "boty", "shoes02", (70, 52, 38))
    z = k.helmet("zluta", "cerna"); k.belt(.985)
    pod_prilbu(c, z)
    spolecne(c, "skins/young_caucasian_male/young_lightskinned_male_diffuse.png", "blue", ("hair/short02/short02_diffuse.png", "hair/short02/short02_normal.png"), (74, 50, 32))


import numpy as np


def svetr_pres_kalhoty(fr, skin):
    from lib import nad, orizni
    s, k = fr.get("svetr") or fr["halena"], fr["kalhoty"]; lem = min(v.co.z for v in s.data.vertices if abs(v.co.x) < .12)
    nad(s, k, .006, .04, lambda q: q.z < lem + .16); orizni(k, lem + .05)


def latka(c, key, slot, soubor, barva, n=None, rough=.85, size=2048, rezim="tint", detail=.9, nazev=None, ao=None, maska=None):
    """Jednobarevná látka: tint = nechá původní švy a strukturu, flat = nová tkanina místo textury (i místo loga)."""
    if soubor:
        a = T.load(cesta(c, soubor), size)
    else:
        a = np.ones((size, size, 3), np.float32) * .6
    m = np.ones(a.shape[:2], np.float32) if maska is None else maska(a)
    if barva is not None:
        a = T.tint(a, m, barva, detail) if rezim == "tint" else T.flat(a, m, barva, sum(map(ord, slot)) % 7 + 1, .05 if size > 1000 else .012)
    if ao: a = T.ao(a, cesta(c, ao), .7, size)
    f = f"T_{c['S']['asset']}_{nazev or slot[2:]}_BC.jpg"; T.save(a, ukaz(c, f)); c["slot"](c["fr"][key], slot, f, n, rough)


KUZE = {
    "m": "skins/young_caucasian_male/young_lightskinned_male_diffuse.png", "f": "skins/young_caucasian_female/young_lightskinned_female_diffuse.png", "am": "skins/young_asian_male/young_asian_male_diffuse.png",
}


def kuze(slozka):
    import glob
    from lib import DATA
    f = [x for x in glob.glob(os.path.join(DATA, "skins", slozka, "*")) if x.lower().endswith((".png", ".jpg")) and "norm" not in x.lower() and "spec" not in x.lower() and "bump" not in x.lower()]
    return os.path.relpath(sorted(f, key=lambda p: ("diff" not in p.lower(), p))[0], DATA)


def vlasy(n):
    import glob
    from lib import DATA
    d = os.path.join(DATA, "hair", n); f = [x for x in sorted(glob.glob(d + "/*")) if x.lower().endswith((".png", ".jpg", ".tif"))]
    nn = [x for x in f if "norm" in x.lower()]; bc = [x for x in f if not any(q in x.lower() for q in ("norm", "bump", "spec", "_ao", "disp"))]
    return os.path.relpath(bc[0], DATA), (os.path.relpath(nn[0], DATA) if nn else None)


def bryle(c, key="bryle", barva=(22, 22, 26)):
    n = "T_Bryle_BC.png"
    c["slot"](c["fr"][key], "M_Bryle", None, None, .3)
    m = c["fr"][key].data.materials[0].node_tree.nodes["Principled BSDF"]; m.inputs["Base Color"].default_value = (*[(x / 255) ** 2.2 for x in barva], 1)
    f = f"T_Bryle_{'%02x%02x%02x' % barva}_BC.png"; T.save(np.ones((8, 8, 3), np.float32) * T.rgb(barva), ukaz(c, f)); c["slot_bc"]("M_Bryle", f)


def triko_mh(c, key, slot, name, triko, kalhoty=None, y=.43, lem=None):
    """Oblečení MakeHuman tričko + džíny: tričko v jedné barvě bez loga, džíny zůstanou nebo se přebarví."""
    a = T.load(cesta(c, f"clothes/{name}/{name}_diffuse.png")); h, s, v = T.hsv(a); dz = np.zeros(a.shape[:2], np.float32)
    yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]] / a.shape[0]
    pas = c["S"].get("dziny", ((0, .43), (.78, 1.)))
    dz[(yy > pas[0][1]) & (xx < pas[1][0])] = 1
    a = T.flat(a, 1 - dz, triko, 5, .045)
    if kalhoty: a = T.tint(a, dz, kalhoty, .9)
    a = T.ao(a, cesta(c, f"clothes/{name}/{name}_ao.png"), .75); f = f"T_{c['S']['asset']}_Obleceni_BC.jpg"; T.save(a, ukaz(c, f))
    c["slot"](c["fr"][key], slot, f, normala(c, f"clothes/{name}/{name}_normal.png", name), .84)


def technik(c, k):
    triko_mh(c, "obleceni", "M_Obleceni", "male_casualsuit06", (20, 112, 136), (70, 74, 84)); boty(c, "boty", "shoes05", (222, 226, 230), .5, .8)
    k.backpack("antracit", "tyrkys"); k.lanyard("tyrkys", 1.20); k.decal("odznak", .082, 1.33, .05)
    spolecne(c, kuze("young_caucasian_male2"), "green", vlasy("short04"), (72, 48, 30))


def technicka(c, k):
    triko_mh(c, "obleceni", "M_Obleceni", "female_casualsuit01", (24, 150, 150), (58, 74, 104)); boty(c, "boty", "shoes06", (240, 240, 242), .5, .8)
    delka_vlasu(c, 1.405); k.backpack("namornicka", "oranzova", (.27, .13, .38), 1.25); k.decal("mesh", 0, 1.27, .12)
    spolecne(c, kuze("young_caucasian_female"), "brown", vlasy("long01"), (86, 58, 40), kuze_uprava=opalena, rasy="eyelashes02")


def revizni(c, k):
    latka(c, "halena", "M_Halena", "clothes/toigo_fisherman_sweater/shirt-knit.png", (52, 60, 78), normala(c, "clothes/toigo_fisherman_sweater/shirt-knit-NORM.png", "Svetr"), .9)
    latka(c, "kalhoty", "M_Kalhoty", "clothes/cortu_cargo_pants/cargo_pants_diff.png", (44, 54, 78), normala(c, "clothes/cortu_cargo_pants/cargo_pants_norm.png", "Kapsace"), .85, detail=.7)
    boty(c, "boty", "shoes02", (58, 50, 44)); z = k.helmet("bila", "oranzova"); vesta(k, c["telo"], "reflex_zluta"); pod_vestou(c); k.decal("REVIZE", 0, 1.32, .25, 1); bryle(c); pod_prilbu(c, z, -.004)
    spolecne(c, kuze("middleage_caucasian_female"), "blue", vlasy("toigo_curled_under_bob"), (74, 48, 32), rasy="eyelashes02")


def sitar(c, k):
    n = "male_casualsuit05"; a = T.load(cesta(c, f"clothes/{n}/{n}_diffuse.png")); h, s, v = T.hsv(a)
    bunda = ((s < .22) & (v > .12) & (v < .6)).astype("float32"); kos = (((h > .9) | (h < .05)) & (s > .25)).astype("float32"); yy, xx = np.mgrid[0:2048, 0:2048] / 2048
    dz = ((yy > .55) & (xx < .60)).astype("float32"); bunda *= 1 - dz
    kosile = np.zeros_like(bunda)
    for r in ((0, .11, .16, .23), (.57, 0, .71, .31), (.83, .24, .96, .56), (.60, .55, .81, .64)): kosile = np.maximum(kosile, T.rect(*r))
    a = T.flat(a, kosile * 1., (226, 230, 236), 3, .03); a = T.tint(a, T.blur(np.clip(bunda - kosile, 0, 1), 1), (38, 78, 96), .9)
    a = T.ao(a, cesta(c, f"clothes/{n}/{n}_ao.png"), .7); T.save(a, ukaz(c, "T_Sitar_Obleceni_BC.jpg")); c["slot"](c["fr"]["obleceni"], "M_Obleceni", "T_Sitar_Obleceni_BC.jpg", normala(c, f"clothes/{n}/{n}_normal.png", n), .84)
    boty(c, "boty", "shoes06", (196, 200, 206), .5, .8); k.headset("cerna", "tyrkys"); k.decal("SITE", 0, 1.33, .23, 1)
    spolecne(c, kuze("young_african_male"), "brown", vlasy("short01"), (26, 22, 20), oboci="eyebrow001")


def solar(c, k):
    n = "male_casualsuit01"; a = T.load(cesta(c, f"clothes/{n}/{n}_diffuse.png")); h, s, v = T.hsv(a); yy, xx = np.mgrid[0:2048, 0:2048] / 2048
    ruk = ((xx > .70) & (yy > .19)).astype("float32"); kal = ((xx > .355) & (xx < .705)).astype("float32"); obl = np.clip(1 - kal - ((yy < .31) & (xx < .32)) - ((yy < .19) & (xx > .7)), 0, 1).astype("float32")
    a = T.tint(a, obl, (212, 206, 190), .8); a = T.tint(a, kal, (104, 88, 62), .8); a = T.ao(a, cesta(c, f"clothes/{n}/{n}_ao.png"), .6); T.save(a, ukaz(c, "T_Solar_Obleceni_BC.jpg"))
    c["slot"](c["fr"]["obleceni"], "M_Obleceni", "T_Solar_Obleceni_BC.jpg", normala(c, f"clothes/{n}/{n}_normal.png", n), .86); boty(c, "boty", "shoes02", (120, 84, 48))
    vesta(k, c["telo"], "reflex_oranz"); pod_vestou(c); k.decal("SOLAR", 0, 1.32, .21, 1); z = k.cap("reflex_oranz", "cerna"); latka(c, "rukavice", "M_Rukavice", None, (74, 70, 64), None, .8, 512, "flat"); k.belt(1.03, "cerna", pouch="platno", out=.024)
    pod_prilbu(c, k.helmet_z, .006); spolecne(c, kuze("young_asian_male"), "brown", vlasy("short02"), (30, 24, 22), oboci="eyebrow002")


def energetik(c, k):
    a = T.load(cesta(c, "clothes/male_worksuit01/male_worksuit01_diffuse.png")); h, s, v = T.hsv(a); bila = T.rect(.30, .04, .69, .345); mont = T.blur(((h > .5) & (h < .75) & (s > .25)).astype("float32"), 1.2)
    a = T.tint(a, mont, (222, 92, 22), .75); a = T.flat(a, bila, (40, 44, 54), 3, .035)
    for y0, y1 in ((.80, .825), (.86, .885)):                       # odrazové pruhy na nohavicích
        for x0, x1 in ((.03, .165), (.25, .395), (.565, .70), (.84, .98)): r = T.rect(x0, y0, x1, y1) * mont; a = T.flat(a, r, (205, 210, 214), 2, .02)
    a = T.ao(a, cesta(c, "clothes/male_worksuit01/male_worksuit01_ao.png"), .7); T.save(a, ukaz(c, "T_Energetik_Obleceni_BC.jpg"))
    c["slot"](c["fr"]["oblek"], "M_Obleceni", "T_Energetik_Obleceni_BC.jpg", normala(c, "clothes/male_worksuit01/male_worksuit01_normal.png", "Monterky"), .82); boty(c, "boty", "shoes03", (34, 34, 38))
    latka(c, "rukavice", "M_Rukavice", None, (176, 40, 34), None, .7, 512, "flat"); z = k.helmet("cervena", None, lamp=True, ears="cerna"); k.belt(.985, "cerna", pouch="cerna"); pod_prilbu(c, z); k.decal("ENERGETIKA", 0, 1.17, .17, 1)
    spolecne(c, kuze("jartur69_middleage_slavic_male_with_genitals_and_beard"), "grey", vlasy("short02"), (70, 58, 50), oboci="eyebrow001")


def ucitel(c, k):
    latka(c, "svetr", "M_Svetr", "clothes/toigo_fisherman_sweater/shirt-knit.png", (124, 38, 48), normala(c, "clothes/toigo_fisherman_sweater/shirt-knit-NORM.png", "Svetr"), .92)
    latka(c, "kalhoty", "M_Kalhoty", "clothes/toigo_wool_pants/Pants_wool.png", (74, 72, 70), None, .9, 1024); boty(c, "boty", "shoes01", None, .45); bryle(c, barva=(60, 36, 22)); k.lanyard("cervena", 1.17)
    spolecne(c, kuze("old_caucasian_male"), "bluegreen", vlasy("short02"), (150, 150, 155), oboci="eyebrow001")


def ridicka(c, k):
    n = "toigo_female_double-breasted_suit"; a = T.load(cesta(c, f"clothes/{n}/DB-suit-Fem.png")); L = a.mean(2); yy, xx = np.mgrid[0:2048, 0:2048] / 2048; det = ((xx > .42) & (xx < .78) & (yy < .21)) | ((xx > .82) & (yy < .2))
    m = 1 - det.astype("float32"); a = T.tint(a, m, (30, 42, 74), .8); a = T.tint(a, ((xx > .46) & (xx < .56) & (yy > .17) & (yy < .32)).astype("float32"), (170, 32, 36), .5); a = T.tint(a, ((xx > .82) & (yy < .2)).astype("float32"), (206, 164, 70), .8)
    T.save(a, ukaz(c, "T_Ridicka_Uniforma_BC.jpg")); c["slot"](c["fr"]["oblek"], "M_Uniforma", "T_Ridicka_Uniforma_BC.jpg", normala(c, f"clothes/{n}/DB-suit-Fem-norm.png", "Uniforma"), .85); boty(c, "boty", "shoes03", (26, 26, 30), .35)
    k.cap("namornicka", "cerna", badge="mosaz", band="cervena"); pod_prilbu(c, k.helmet_z, .004); k.lanyard("cervena", 1.19)
    spolecne(c, kuze("young_caucasian_female2"), "deepblue", vlasy("toigo_blunt_bob"), (120, 78, 40), rasy="eyelashes02")


def makerka(c, k):
    triko_mh(c, "obleceni", "M_Obleceni", "female_casualsuit01", (30, 30, 36), (46, 46, 54)); boty(c, "boty", "shoes06", (226, 60, 130), .5, .8); k.decal("spoj", 0, 1.255, .17); k.belt(.955, "fialova", tools=True, pouch="cerna"); bryle(c, barva=(90, 50, 170))
    spolecne(c, kuze("young_asian_female"), "brownlight", vlasy("toigo_inverted_bob_with_bangs"), (214, 62, 136), rasy="eyelashes02")


def vanocni(c, k):
    latka(c, "svetr", "M_Svetr", "clothes/toigo_fisherman_sweater/shirt-knit.png", (168, 26, 34), normala(c, "clothes/toigo_fisherman_sweater/shirt-knit-NORM.png", "Svetr"), .92); k.decal("vlocka", 0, 1.26, .20)
    latka(c, "kalhoty", "M_Kalhoty", "clothes/cortu_cargo_pants/cargo_pants_diff.png", (34, 74, 52), normala(c, "clothes/cortu_cargo_pants/cargo_pants_norm.png", "Kapsace"), .85, detail=.7); boty(c, "boty", "shoes02", (54, 40, 32)); k.belt(1.0, "cerna", out=.009)
    k.santa(); pod_prilbu(c, k.helmet_z, .012)
    spolecne(c, kuze("toigo_light_skin_male_ginger"), "lightblue", vlasy("short02"), (132, 66, 30), oboci="eyebrow001")


def volt(c, k):
    from lib import mapa_poloh
    P = mapa_poloh(c["fr"]["oblek"]); x, y, z = np.abs(P[..., 0]), P[..., 1], P[..., 2]; ok = ~np.isnan(x); x, y, z = (np.nan_to_num(q) for q in (x, y, z))
    zl = ok & ((z - 1.285) > 1.25 * (.165 - x)) & (z > .98); lem = ok & ~zl & ((z - 1.268) > 1.25 * (.165 - x)) & (z > .98)          # žluté sedlo a rukávy, tmavý lem
    up = lambda m: T.blur(np.asarray(__import__("PIL.Image").Image.fromarray((m * 255).astype(np.uint8)).resize((2048, 2048), 1)).astype(np.float32) / 255, 1.5)
    a = T.flat(np.zeros((2048, 2048, 3), np.float32), np.ones((2048, 2048), np.float32), (28, 64, 160), 2, .05); a = T.flat(a, up(lem.astype(np.float32)), (18, 28, 70), 4, .03); a = T.flat(a, up(zl.astype(np.float32)), (246, 194, 34), 3, .05)
    T.save(a, ukaz(c, "T_Volt_Oblek_BC.jpg")); c["slot"](c["fr"]["oblek"], "M_Oblek", "T_Volt_Oblek_BC.jpg", None, .72)
    latka(c, "boty", "M_Boty", None, (250, 200, 36), None, .45, 512, "flat"); latka(c, "rukavice", "M_Rukavice", None, (250, 200, 36), None, .45, 512, "flat"); k.decal("blesk", 0, 1.27, .17); k.decal("blesk", 0, 1.27, .17, 1); k.belt(.965, "zluta", tools=False, buckle="blesk")
    skraboska(k, c["fr"]["oci"]); spolecne(c, kuze("young_caucasian_male2"), "ice", vlasy("short04"), (30, 26, 24), oboci="eyebrow003")


def budoucnost(c, k):
    n = "matcreator_mc-bodysuit-2021"; latka(c, "oblek", "M_Oblek", f"clothes/{n}/MC-BodySuit-2021_diffuse.jpg", (46, 52, 66), None, .78)
    boty(c, "boty", "shoes06", (226, 231, 236), .4, .8); brneni(k, c["telo"]); k.belt(.955, "antracit", tools=False, out=.006)
    k.headset("robot_bila", "svit_tyrkys", mic=True); spolecne(c, kuze("young_african_female"), "brownlight", vlasy("rehmanpolanski_hair_bun_brown"), (36, 26, 22), rasy="eyelashes02")


def pruh(c, key, soubor, X, Z, barva):
    """Vodorovný barevný pruh na hrudi, namalovaný přímo do textury látky (x a z v klidové póze)."""
    me = c["fr"][key].data; a = T.load(ukaz(c, soubor)); H, W = a.shape[:2]; m = np.zeros((H, W), np.float32); uv = me.uv_layers.active.data; me.calc_loop_triangles()
    for t in me.loop_triangles:
        P = np.array([me.vertices[v].co for v in t.vertices])
        if t.normal.y > -.2 or P[:, 2].max() < Z[0] or P[:, 2].min() > Z[1] or P[:, 0].max() < X[0] or P[:, 0].min() > X[1]: continue
        U = np.array([uv[l].uv for l in t.loops]) * (W, -H) + (0, H); u0, v0 = np.floor(U.min(0)).astype(int) - 1; u1, v1 = np.ceil(U.max(0)).astype(int) + 2
        xx, yy = np.meshgrid(np.arange(max(u0, 0), min(u1, W)), np.arange(max(v0, 0), min(v1, H))); M = np.linalg.inv(np.c_[U, np.ones(3)].T); b = np.stack([xx + .5, yy + .5, np.ones_like(xx)], -1) @ M.T; q = b @ P
        m[yy, xx] = np.maximum(m[yy, xx], (b.min(-1) > -.03) & (q[..., 0] > X[0]) & (q[..., 0] < X[1]) & (q[..., 2] > Z[0]) & (q[..., 2] < Z[1]))
    T.save(T.tint(a, T.blur(m, 1), barva, .9), ukaz(c, soubor))


def marta(c, k):
    """Šéfová Marta: fialový svetr a zrzavé vlasy jako ve webové hře."""
    latka(c, "svetr", "M_Svetr", "clothes/toigo_fisherman_sweater/shirt-knit.png", (104, 60, 176), normala(c, "clothes/toigo_fisherman_sweater/shirt-knit-NORM.png", "Svetr"), .92)
    latka(c, "kalhoty", "M_Kalhoty", "clothes/toigo_wool_pants/Pants_wool.png", (44, 50, 66), None, .9, 1024); boty(c, "boty", "shoes02", (70, 48, 34))
    delka_vlasu(c, 1.40); k.lanyard("zluta", 1.19)
    spolecne(c, kuze("middleage_caucasian_female"), "green", vlasy("long01"), (112, 56, 34), rasy="eyelashes02")


def viktor(c, k):
    """Viktor Zámek: tmavý svetr s červeným pruhem jako ve webové hře."""
    latka(c, "svetr", "M_Svetr", "clothes/toigo_fisherman_sweater/shirt-knit.png", (44, 50, 62), normala(c, "clothes/toigo_fisherman_sweater/shirt-knit-NORM.png", "Svetr"), .92)
    latka(c, "kalhoty", "M_Kalhoty", "clothes/cortu_cargo_pants/cargo_pants_diff.png", (34, 36, 44), normala(c, "clothes/cortu_cargo_pants/cargo_pants_norm.png", "Kapsace"), .85, detail=.7); boty(c, "boty", "shoes06", (196, 200, 206), .5, .8)
    pruh(c, "svetr", "T_Viktor_Svetr_BC.jpg", (-.11, .11), (1.297, 1.322), (214, 58, 44))
    spolecne(c, kuze("young_caucasian_male"), "brown", vlasy("culturalibre_hair_05"), (40, 32, 30), oboci="eyebrow001")


USMEV = [("expression/units/caucasian/mouth-corner-puller", .35)]
M = dict(gender=1., age=.5, muscle=.6, weight=.5, height=.5); F = dict(gender=0., age=.5, muscle=.5, weight=.48, height=.55)

POSTAVY = {
    "technik": dict(asset="Technik", nazev="Technik Kuba", cena=0, popis="Základní výbava: tričko, džíny, visačka a batoh s nářadím. Připravený na první zakázku.", telo=dict(M, age=.45, muscle=.55), tvar=USMEV,
                    dily=dily(("obleceni", "male_casualsuit06"), ("boty", "shoes05"), vlasy="short04"), povrch=["obleceni"], oblec=technik),
    "technicka": dict(asset="Technicka", nazev="Technička Eliška", cena=0, popis="Základní výbava: tričko se sítí mesh, džíny a batoh. Umí to samé co Kuba.", telo=dict(F, age=.47), tvar=USMEV,
                      dily=dily(("obleceni", "female_casualsuit01"), ("boty", "shoes06"), vlasy="long01", rasy="eyelashes02"), povrch=["obleceni"], oblec=technicka),
    "elektrikar": dict(asset="Elektrikar", nazev="Elektrikář Ondra", cena=5000, popis="Montérky, přilba a opasek s multimetrem a šroubováky. Klasika ze stavby.", telo=dict(gender=1., age=.52, muscle=.62, weight=.52, height=.5), tvar=USMEV + [("chin/chin-width-incr", .3), ("head/head-square", .3)],
                       dily=dily(("oblek", "male_worksuit01"), ("boty", "shoes02"), vlasy="short02"), povrch=["oblek"], oblec=elektrikar),
    "sitar": dict(asset="Sitar", nazev="Síťař Marek", cena=8000, popis="Bunda, džíny a náhlavní souprava. Drží server i zákaznickou linku.", telo=dict(M, race="african", age=.5), tvar=USMEV,
                  dily=dily(("obleceni", "male_casualsuit05"), ("boty", "shoes06"), vlasy="short01", oboci="eyebrow001"), povrch=["obleceni"], oblec=sitar),
    "makerka": dict(asset="Makerka", nazev="Makerka Nela", cena=10000, popis="Tričko s plošným spojem, růžové vlasy a pájka vždycky po ruce.", telo=dict(F, race="asian", age=.45), tvar=USMEV,
                    dily=dily(("obleceni", "female_casualsuit01"), ("boty", "shoes06"), ("bryle", "spamrakuen_tbm_glasses_frames_01"), vlasy="toigo_inverted_bob_with_bangs", rasy="eyelashes02"), povrch=["obleceni"], oblec=makerka),
    "revizni": dict(asset="Revizni", nazev="Revizní technička Jana", cena=15000, popis="Bílá přilba a reflexní vesta. Bez jejího razítka se nic nezapne.", telo=dict(F, age=.6), tvar=USMEV,
                    dily=dily(("halena", "toigo_fisherman_sweater"), ("kalhoty", "cortu_cargo_pants"), ("boty", "shoes02"), ("bryle", "spamrakuen_tbm_glasses_frames_01"), vlasy="toigo_curled_under_bob", rasy="eyelashes02"), povrch=["halena", "kalhoty"], pred=svetr_pres_kalhoty, oblec=revizni),
    "solar": dict(asset="Solar", nazev="Montér solárů Dan", cena=18000, popis="Oranžová vesta, kšiltovka a pracovní rukavice. Nejradši pracuje na střeše.", telo=dict(M, race="asian", muscle=.62), tvar=USMEV,
                  dily=dily(("obleceni", "male_casualsuit01"), ("boty", "shoes02"), ("rukavice", "toigo_gloves_short"), vlasy="short02", oboci="eyebrow002"), povrch=["obleceni"], oblec=solar),
    "ucitel": dict(asset="Ucitel", nazev="Učitel Karel", cena=20000, popis="Svetr, brýle a čtyřicet let praxe. Ohmův zákon vysvětlí i lednici.", telo=dict(M, age=.85, muscle=.45, weight=.55), tvar=USMEV,
                   dily=dily(("svetr", "toigo_fisherman_sweater"), ("kalhoty", "toigo_wool_pants"), ("boty", "shoes01"), ("bryle", "spamrakuen_tbm_glasses_frames_01"), vlasy="short02", oboci="eyebrow001"), povrch=["svetr", "kalhoty"], pred=svetr_pres_kalhoty, oblec=ucitel),
    "ridicka": dict(asset="Ridicka", nazev="Řidička šaliny Lenka", cena=25000, popis="Uniforma a čepice. Troleje zná líp než vlastní kuchyň.", telo=dict(F, age=.55), tvar=USMEV,
                    dily=dily(("oblek", "toigo_female_double-breasted_suit"), ("boty", "shoes03"), vlasy="toigo_blunt_bob", rasy="eyelashes02"), povrch=["oblek"], oblec=ridicka),
    "energetik": dict(asset="Energetik", nazev="Energetik Standa", cena=35000, popis="Přilba s čelovkou, chrániče sluchu a izolační rukavice. Rozvodna je jeho druhý domov.", vzacnost="vzácná", telo=dict(M, age=.62, muscle=.68, weight=.58), tvar=USMEV + [("head/head-square", .4)],
                      dily=dily(("oblek", "male_worksuit01"), ("boty", "shoes03"), ("rukavice", "toigo_gloves_short"), vlasy="short02"), povrch=["oblek"], oblec=energetik),
    "vanocni": dict(asset="Vanocni", nazev="Vánoční směna Matěj", cena=24120, popis="Pohotovost na Štědrý den. Opravuje světýlka na stromku i spálené pojistky.", vzacnost="vzácná", telo=dict(M, age=.48), tvar=USMEV,
                    dily=dily(("svetr", "toigo_fisherman_sweater"), ("kalhoty", "cortu_cargo_pants"), ("boty", "shoes02"), vlasy="short02"), povrch=["svetr", "kalhoty"], pred=svetr_pres_kalhoty, oblec=vanocni),
    "volt": dict(asset="Volt", nazev="Kapitán Volt", cena=60000, popis="Hrdina s bleskem na hrudi. Odpor je marný, pokud ho nespočítáš.", vzacnost="epická", telo=dict(M, muscle=.85, age=.5), tvar=USMEV + [("chin/chin-width-incr", .5)],
                 dily=dily(("oblek", "culturalibre_hero_suit_1"), ("boty", "culturalibre_hero_boots_1"), ("rukavice", "culturalibre_hero-heroine_gloves_1"), vlasy="short04", oboci="eyebrow003"), povrch=["oblek"], oblec=volt),
    "budoucnost": dict(asset="Budoucnost", nazev="Technička 2099", cena=80000, popis="Kombinéza s pancířem a svítícími linkami. Diagnostiku má přímo v obleku.", vzacnost="epická", telo=dict(F, race="african", muscle=.6), tvar=USMEV,
                       dily=dily(("oblek", "matcreator_mc-bodysuit-2021"), ("boty", "shoes06"), vlasy="rehmanpolanski_hair_bun_brown", rasy="eyelashes02"), povrch=["oblek"], oblec=budoucnost),
    "robot": dict(asset="Robot", nazev="Robot VOLT-3", cena=120000, popis="Robotický kolega na 230 V. Nikdy nespí, jen se nabíjí.", vzacnost="legendární", robot=True),
    # postavy příběhu, v obchodě nejsou (npc.json)
    "marta": dict(asset="Marta", nazev="Šéfová Marta", npc=True, popis="Vedoucí firmy.", telo=dict(F, age=.68, weight=.52, height=.5), tvar=USMEV,
                  dily=dily(("svetr", "toigo_fisherman_sweater"), ("kalhoty", "toigo_wool_pants"), ("boty", "shoes02"), vlasy="long01", rasy="eyelashes02"), povrch=["svetr", "kalhoty"], pred=svetr_pres_kalhoty, oblec=marta),
    "viktor": dict(asset="Viktor", nazev="Viktor Zámek", npc=True, popis="Kolega na zkoušku.", telo=dict(M, age=.54, muscle=.5, weight=.5, height=.54), tvar=USMEV + [("head/head-oval", .5)],
                   dily=dily(("svetr", "toigo_fisherman_sweater"), ("kalhoty", "cortu_cargo_pants"), ("boty", "shoes06"), vlasy="culturalibre_hair_05", oboci="eyebrow001"), povrch=["svetr", "kalhoty"], pred=svetr_pres_kalhoty, oblec=viktor),
}
