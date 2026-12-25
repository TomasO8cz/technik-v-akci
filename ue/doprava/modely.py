"""Modely svislých značek, sloupku a semaforů (FBX v cm a glTF) a textury značek (PNG).

    pip install "bpy==5.1.0" "numpy<2" pillow shapely
    python modely.py                      # modely/ a modely/katalog.json
    python modely.py --nahled nahledy     # navíc obrázek všech značek a semaforů

Počátek značky je střed desky, lícem míří do +X. Sloupek a semafory mají počátek na zemi, +X je směr svícení.
Grafika značek je vlastní kresba podle vzorů z vyhlášky č. 294/2015 Sb. (zjednodušená).
"""
import argparse
import json
import math
import pathlib

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from spolecne import HERE

OUT = HERE / "modely"
BILA, CERVENA, MODRA, ZLUTA, CERNA, SEDA = "#f4f4f0", "#c4151c", "#0a57a4", "#f9c80e", "#141414", "#8d9196"
R = 512                                                      # delší strana textury
FONTY = ["DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
         "C:/Windows/Fonts/arialbd.ttf"]

# kód: (šířka cm, výška cm, tvar, český název)
ZNACKY = {
    "P2": (71, 71, "kosoctverec", "Hlavní pozemní komunikace"),
    "P4": (90, 79, "trojuhelnik_dolu", "Dej přednost v jízdě!"),
    "P6": (70, 70, "osmiuhelnik", "Stůj, dej přednost v jízdě!"),
    "A7b": (90, 79, "trojuhelnik", "Zpomalovací práh"),
    "B2": (70, 70, "kruh", "Zákaz vjezdu všech vozidel"),
    "B24a": (70, 70, "kruh", "Zákaz odbočování vpravo"),
    "B24b": (70, 70, "kruh", "Zákaz odbočování vlevo"),
    "C1": (70, 70, "kruh", "Kruhový objezd"),
    "C2a": (70, 70, "kruh", "Přikázaný směr jízdy přímo"),
    "C2b": (70, 70, "kruh", "Přikázaný směr jízdy vpravo"),
    "C2c": (70, 70, "kruh", "Přikázaný směr jízdy vlevo"),
    "C2f": (70, 70, "kruh", "Přikázaný směr jízdy vpravo a vlevo"),
    "IP4b": (60, 60, "obdelnik", "Jednosměrný provoz"),
    "IP6": (75, 75, "obdelnik", "Přechod pro chodce"),
    "IP10a": (75, 75, "obdelnik", "Slepá pozemní komunikace"),
    "IZ4a_Brno": (100, 50, "obdelnik", "Obec"),
    "IZ4b_Brno": (100, 50, "obdelnik", "Konec obce"),
    "IZ5a": (100, 75, "obdelnik", "Obytná zóna"),
    "IZ5b": (100, 75, "obdelnik", "Konec obytné zóny"),
    "IZ8a": (75, 100, "obdelnik", "Zóna s dopravním omezením"),
    "IZ8b": (75, 100, "obdelnik", "Konec zóny s dopravním omezením"),
}
for _v in (10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120, 130):
    ZNACKY[f"B20a_{_v}"] = (70, 70, "kruh", f"Nejvyšší dovolená rychlost {_v}")
    ZNACKY[f"B20b_{_v}"] = (70, 70, "kruh", f"Konec nejvyšší dovolené rychlosti {_v}")


def obrys(tvar, w, h):
    """Obrys desky v cm kolem středu (u doprava, v nahoru)."""
    a, b = w / 2, h / 2
    if tvar == "kruh":
        return [(a * math.cos(t), b * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 40, endpoint=False)]
    if tvar == "kosoctverec":
        return [(a, 0), (0, b), (-a, 0), (0, -b)]
    if tvar == "trojuhelnik":
        return [(-a, -b), (a, -b), (0, b)]
    if tvar == "trojuhelnik_dolu":
        return [(0, -b), (a, b), (-a, b)]
    if tvar == "osmiuhelnik":
        k = math.tan(math.pi / 8)
        return [(a, b * k), (a * k, b), (-a * k, b), (-a, b * k), (-a, -b * k), (-a * k, -b), (a * k, -b), (a, -b * k)]
    return [(-a, -b), (a, -b), (a, b), (-a, b)]


# ---------------------------------------------------------------- kresba
def font(px):
    for f in FONTY:
        try:
            return ImageFont.truetype(f, int(px))
        except OSError:
            continue
    return ImageFont.load_default(int(px))


class Platno:
    """Kresba v poměrných souřadnicích -1..1 (x doprava, y nahoru)."""

    def __init__(self, w, h, pozadi):
        k = R * 4 / max(w, h)
        self.W, self.H = int(w * k), int(h * k)
        self.im = Image.new("RGB", (self.W, self.H), pozadi)
        self.d = ImageDraw.Draw(self.im)

    def px(self, p):
        return ((p[0] + 1) / 2 * self.W, (1 - p[1]) / 2 * self.H)

    def poly(self, body, barva):
        self.d.polygon([self.px(p) for p in body], fill=barva)

    def cara(self, body, sirka, barva):
        s = max(1, int(sirka / 2 * min(self.W, self.H)))
        pts = [self.px(p) for p in body]
        self.d.line(pts, fill=barva, width=s, joint="curve")

    def elipsa(self, c, r, barva):
        (x, y), rx = self.px(c), r / 2 * min(self.W, self.H)
        ry = rx
        self.d.ellipse([x - rx, y - ry, x + rx, y + ry], fill=barva)

    def text(self, c, t, vyska, barva, max_sirka=1.7):
        px = vyska / 2 * self.H
        f = font(px)
        w = self.d.textlength(t, font=f)
        if w > max_sirka / 2 * self.W:
            f = font(px * max_sirka / 2 * self.W / w)
        self.d.text(self.px(c), t, font=f, fill=barva, anchor="mm")

    def sipka(self, body, sirka, barva, hlava=2.3):
        self.cara(body, sirka, barva)
        (x0, y0), (x1, y1) = body[-2], body[-1]
        u = np.array([x1 - x0, y1 - y0], float)
        u /= np.linalg.norm(u)
        n = np.array([-u[1], u[0]])
        k = sirka / 2 * hlava
        z = np.array([x1, y1])
        self.poly([z + u * k * 1.3, z + n * k, z - n * k], barva)

    def hotovo(self):
        return self.im.resize((self.W // 4, self.H // 4), Image.LANCZOS)


def chodec(p, cx, cy, m, barva):
    """Kráčející postavička výšky 2*m."""
    p.elipsa((cx + 0.05 * m, cy + 0.78 * m), 0.2 * m, barva)
    p.cara([(cx, cy + 0.55 * m), (cx - 0.08 * m, cy - 0.05 * m)], 0.3 * m, barva)
    p.cara([(cx - 0.02 * m, cy + 0.45 * m), (cx + 0.38 * m, cy + 0.1 * m)], 0.14 * m, barva)
    p.cara([(cx - 0.02 * m, cy + 0.45 * m), (cx - 0.42 * m, cy + 0.12 * m)], 0.14 * m, barva)
    p.cara([(cx - 0.08 * m, cy - 0.05 * m), (cx + 0.3 * m, cy - 0.45 * m), (cx + 0.36 * m, cy - 0.92 * m)], 0.18 * m, barva)
    p.cara([(cx - 0.08 * m, cy - 0.05 * m), (cx - 0.25 * m, cy - 0.5 * m), (cx - 0.55 * m, cy - 0.9 * m)], 0.18 * m, barva)


def auto_z_boku(p, cx, cy, m, barva, pozadi):
    p.poly([(cx - m, cy), (cx - 0.55 * m, cy + 0.05 * m), (cx - 0.3 * m, cy + 0.42 * m), (cx + 0.45 * m, cy + 0.42 * m),
            (cx + 0.7 * m, cy + 0.05 * m), (cx + m, cy - 0.02 * m), (cx + m, cy - 0.32 * m), (cx - m, cy - 0.32 * m)], barva)
    for x in (-0.55, 0.55):
        p.elipsa((cx + x * m, cy - 0.32 * m), 0.2 * m, barva)
        p.elipsa((cx + x * m, cy - 0.32 * m), 0.09 * m, pozadi)


def nakresli(kod):
    w, h, tvar, _n = ZNACKY[kod]
    z = kod.split("_")[0]
    if tvar == "kruh":
        if z == "B2":
            p = Platno(w, h, CERVENA)
            p.poly([(-0.66, -0.15), (0.66, -0.15), (0.66, 0.15), (-0.66, 0.15)], BILA)
        elif z.startswith("C"):
            p = Platno(w, h, MODRA)
            p.elipsa((0, 0), 0.99, BILA)
            p.elipsa((0, 0), 0.95, MODRA)
            if z == "C1":
                for i in range(3):
                    a0 = math.radians(90 + 120 * i)
                    oblouk = [(0.55 * math.cos(a), 0.55 * math.sin(a)) for a in np.linspace(a0, a0 + math.radians(72), 14)]
                    p.sipka(oblouk, 0.17, BILA, hlava=1.6)
            elif z == "C2a":
                p.sipka([(0, -0.65), (0, 0.3)], 0.2, BILA)
            elif z in ("C2b", "C2c"):
                s = 1 if z == "C2b" else -1
                p.sipka([(-0.2 * s, -0.65), (-0.2 * s, 0.2), (0.25 * s, 0.2)], 0.2, BILA)
            else:
                p.sipka([(0, -0.65), (0, 0.15), (0.4, 0.15)], 0.18, BILA)
                p.sipka([(0, 0.15), (-0.4, 0.15)], 0.18, BILA)
        else:
            p = Platno(w, h, CERVENA if not z.startswith("B20b") else BILA)
            if z == "B20b":
                p.elipsa((0, 0), 0.99, CERNA)
                p.elipsa((0, 0), 0.94, BILA)
                p.text((0, 0), kod.split("_")[1], 0.85, "#8a8a8a", 1.3)
                for d in (-0.22, -0.11, 0.0, 0.11, 0.22):
                    p.cara([(-0.62 + d, -0.62 - d), (0.62 + d, 0.62 - d)], 0.05, CERNA)
            else:
                p.elipsa((0, 0), 0.76, BILA)
                if z == "B20a":
                    p.text((0, 0), kod.split("_")[1], 0.85, CERNA, 1.2)
                else:
                    s = 1 if z == "B24a" else -1
                    p.sipka([(-0.22 * s, -0.5), (-0.22 * s, 0.12), (0.2 * s, 0.12)], 0.17, CERNA)
                    p.cara([(-0.55, 0.55), (0.55, -0.55)], 0.14, CERVENA)
    elif z == "P2":
        p = Platno(w, h, BILA)
        p.poly([(0.96, 0), (0, 0.96), (-0.96, 0), (0, -0.96)], CERNA)
        p.poly([(0.92, 0), (0, 0.92), (-0.92, 0), (0, -0.92)], BILA)
        p.poly([(0.68, 0), (0, 0.68), (-0.68, 0), (0, -0.68)], ZLUTA)
    elif z == "P4":
        p = Platno(w, h, CERVENA)
        p.poly([(0, -0.58), (0.69, 0.68), (-0.69, 0.68)], BILA)
    elif z == "P6":
        p = Platno(w, h, BILA)
        k = math.tan(math.pi / 8)
        p.poly([(0.93, 0.93 * k), (0.93 * k, 0.93), (-0.93 * k, 0.93), (-0.93, 0.93 * k), (-0.93, -0.93 * k),
                (-0.93 * k, -0.93), (0.93 * k, -0.93), (0.93, -0.93 * k)], CERVENA)
        p.text((0, 0), "STOP", 0.62, BILA, 1.6)
    elif z == "A7b":
        p = Platno(w, h, CERVENA)
        p.poly([(0, 0.6), (-0.7, -0.7), (0.7, -0.7)], BILA)
        p.poly([(-0.48, -0.48)] + [(x, -0.48 + 0.26 * math.cos(x / 0.36 * math.pi / 2) ** 2)
                                   for x in np.linspace(-0.36, 0.36, 20)] + [(0.48, -0.48), (0.48, -0.55), (-0.48, -0.55)], CERNA)
    elif z == "IP4b":
        p = Platno(w, h, MODRA)
        p.sipka([(0, -0.68), (0, 0.18)], 0.26, BILA)
    elif z == "IP6":
        p = Platno(w, h, MODRA)
        p.poly([(0, 0.82), (-0.86, -0.68), (0.86, -0.68)], BILA)
        for x in (-0.5, -0.25, 0.0, 0.25, 0.5):
            p.poly([(x - 0.07, -0.62), (x + 0.02, -0.62), (x + 0.1, -0.45), (x + 0.01, -0.45)], CERNA)
        chodec(p, 0.0, -0.02, 0.42, CERNA)
    elif z == "IP10a":
        p = Platno(w, h, MODRA)
        p.poly([(-0.18, -0.85), (0.18, -0.85), (0.18, 0.35), (-0.18, 0.35)], BILA)
        p.poly([(-0.55, 0.35), (0.55, 0.35), (0.55, 0.68), (-0.55, 0.68)], CERVENA)
    elif z in ("IZ4a", "IZ4b"):
        p = Platno(w, h, CERNA)
        p.poly([(-0.97, -0.94), (0.97, -0.94), (0.97, 0.94), (-0.97, 0.94)], BILA)
        p.text((0, 0), kod.split("_")[1].upper(), 0.95, CERNA, 1.7)
        if z == "IZ4b":
            p.cara([(-0.92, -0.85), (0.92, 0.85)], 0.14, CERVENA)
    elif z in ("IZ5a", "IZ5b"):
        p = Platno(w, h, BILA)
        p.poly([(-0.95, -0.93), (0.95, -0.93), (0.95, 0.93), (-0.95, 0.93)], MODRA)
        p.poly([(0.2, 0.25), (0.55, 0.72), (0.9, 0.25)], BILA)        # dům
        p.poly([(0.28, -0.05), (0.82, -0.05), (0.82, 0.3), (0.28, 0.3)], BILA)
        chodec(p, -0.55, 0.15, 0.52, BILA)                            # dospělý, dítě a míč
        chodec(p, -0.1, 0.0, 0.34, BILA)
        p.elipsa((0.1, -0.28), 0.07, BILA)
        auto_z_boku(p, 0.3, -0.55, 0.45, BILA, MODRA)
        if z == "IZ5b":
            p.cara([(-0.9, -0.85), (0.9, 0.85)], 0.12, CERVENA)
    else:                                                             # IZ8a / IZ8b
        konec = z == "IZ8b"
        p = Platno(w, h, CERNA)
        p.poly([(-0.95, -0.96), (0.95, -0.96), (0.95, 0.96), (-0.95, 0.96)], BILA)
        p.text((0, 0.66), "ZÓNA", 0.32, CERNA, 1.6)
        p.elipsa((0, -0.22), 0.74, "#9a9a9a" if konec else CERVENA)
        p.elipsa((0, -0.22), 0.57, BILA)
        p.text((0, -0.22), "30", 0.47, "#777777" if konec else CERNA, 1.0)
        if konec:
            for d in (-0.14, -0.05, 0.04, 0.13):
                p.cara([(-0.7 + d, -0.75 - d * 0.7), (0.7 + d, 0.35 - d * 0.7)], 0.045, CERNA)
    return p.hotovo()


def piktogram(barva, stoji):
    p = Platno(1, 1, "#050505")
    if stoji:
        p.elipsa((0, 0.66), 0.17, barva)
        p.cara([(0, 0.4), (0, -0.05)], 0.3, barva)
        for x in (-1, 1):
            p.cara([(0.1 * x, 0.38), (0.3 * x, -0.05)], 0.12, barva)
            p.cara([(0.09 * x, -0.05), (0.13 * x, -0.8)], 0.15, barva)
    else:
        chodec(p, 0.0, -0.02, 0.82, barva)
    return p.hotovo()


# ---------------------------------------------------------------- Blender
def blender():
    import bpy
    from mathutils import Matrix

    def lin(h):
        c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c]

    def material(jmeno, barva="#888888", drsnost=0.45, kov=0.0, textura=None, sviti=0.0):
        m = bpy.data.materials.get(jmeno)
        if m:
            return m
        m = bpy.data.materials.new(jmeno)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*lin(barva), 1)
        b.inputs["Roughness"].default_value = drsnost
        b.inputs["Metallic"].default_value = kov
        m.diffuse_color = (*lin(barva), 1)
        if textura:
            t = m.node_tree.nodes.new("ShaderNodeTexImage")
            t.image = bpy.data.images.load(str(textura))
            m.node_tree.links.new(t.outputs["Color"], b.inputs["Base Color"])
            if sviti:
                m.node_tree.links.new(t.outputs["Color"], b.inputs["Emission Color"])
                b.inputs["Emission Strength"].default_value = sviti
        elif sviti:
            b.inputs["Emission Color"].default_value = (*lin(barva), 1)
            b.inputs["Emission Strength"].default_value = sviti
        return m

    class Sit:
        def __init__(self):
            self.v, self.f, self.uv, self.m, self.mats = [], [], [], [], []

        def plocha(self, body, mat, uv=None):
            if mat not in self.mats:
                self.mats.append(mat)
            i = len(self.v)
            self.v += [tuple(c / 100 for c in p) for p in body]      # zadáno v cm
            self.f.append(list(range(i, i + len(body))))
            self.uv.append(uv or [(0, 0)] * len(body))
            self.m.append(self.mats.index(mat))

        def hranol(self, obr, x0, x1, mat, celo=None, uv=None):
            """Obrys v rovině (y, z) proti směru hodin při pohledu od +X, vytažený od x0 do x1."""
            n = len(obr)
            self.plocha([(x1, y, z) for y, z in obr], celo or mat, uv)
            self.plocha([(x0, y, z) for y, z in obr[::-1]], mat)
            for i in range(n):
                (y0, z0), (y1, z1) = obr[i], obr[(i + 1) % n]
                self.plocha([(x1, y0, z0), (x0, y0, z0), (x0, y1, z1), (x1, y1, z1)], mat)

        def valec(self, r, z0, z1, mat, n=12, x=0.0, y=0.0):
            a = np.linspace(0, 2 * math.pi, n, endpoint=False)
            kruh = [(x + r * math.cos(t), y + r * math.sin(t)) for t in a]
            for i in range(n):
                p, q = kruh[i], kruh[(i + 1) % n]
                self.plocha([(*p, z0), (*q, z0), (*q, z1), (*p, z1)], mat)
            self.plocha([(*p, z1) for p in kruh], mat)

        def objekt(self, jmeno):
            me = bpy.data.meshes.new(jmeno)
            me.from_pydata(self.v, [], self.f)
            for m in self.mats:
                me.materials.append(m)
            me.polygons.foreach_set("material_index", self.m)
            uv = me.uv_layers.new(name="UVMap")
            uv.data.foreach_set("uv", [c for f in self.uv for p in f for c in p])
            me.update()
            ob = bpy.data.objects.new(jmeno, me)
            bpy.context.scene.collection.objects.link(ob)
            return ob

    def uloz(ob, jmeno):
        sc = bpy.context.scene
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        sc.unit_settings.scale_length = 0.01
        ob.data.transform(Matrix.Scale(100, 4))     # FBX: 1 jednotka = 1 cm (UE)
        bpy.ops.export_scene.fbx(
            filepath=str(OUT / f"{jmeno}.fbx"), use_selection=True, object_types={"MESH"}, axis_forward="Y",
            axis_up="Z", global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
            mesh_smooth_type="FACE", use_mesh_modifiers=False, bake_anim=False, add_leaf_bones=False,
            path_mode="STRIP", embed_textures=False)
        sc.unit_settings.scale_length = 1.0
        ob.data.transform(Matrix.Scale(0.01, 4))    # glTF: metry
        bpy.ops.export_scene.gltf(filepath=str(OUT / "glb" / f"{jmeno}.glb"), export_format="GLB",
                                  use_selection=True, export_yup=True, export_animations=False)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    (OUT / "glb").mkdir(parents=True, exist_ok=True)
    (OUT / "textury").mkdir(parents=True, exist_ok=True)
    sloup = material("sloupek", "#9a9ea3", 0.4, 0.8)
    rub = material("znacka_rub", "#8d9196", 0.5, 0.6)
    cerny = material("semafor_telo", "#1c1f1d", 0.55)
    katalog = {"znacky": {}, "sloupek": {"fbx": "sloupek.fbx", "vyska_cm": 100, "prumer_cm": 6}}
    objekty = {}
    for kod, (w, h, tvar, nazev) in ZNACKY.items():
        tex = OUT / "textury" / f"{kod}.png"
        nakresli(kod).save(tex, optimize=True)
        s = Sit()
        obr = obrys(tvar, w, h)
        plocha = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(obr, obr[1:] + obr[:1]))
        if plocha < 0:
            obr = obr[::-1]
        s.hranol(obr, 3.0, 5.0, rub, celo=material(f"znacka_{kod}", "#ffffff", 0.35, 0.0, tex),
                 uv=[(y / w + 0.5, z / h + 0.5) for y, z in obr])
        ob = s.objekt(kod)
        uloz(ob, kod)
        objekty[kod] = ob
        katalog["znacky"][kod] = {"fbx": f"{kod}.fbx", "textura": f"textury/{kod}.png", "sirka_cm": w,
                                  "vyska_cm": h, "nazev": nazev}
    s = Sit()
    s.valec(3.0, 0, 100, sloup)
    objekty["sloupek"] = s.objekt("sloupek")
    uloz(objekty["sloupek"], "sloupek")

    def lampa(s, z, mat, r=10.5):
        a = np.linspace(0, 2 * math.pi, 20, endpoint=False)
        s.hranol([(r * math.cos(t), z + r * math.sin(t)) for t in a], 24.0, 25.5, cerny, celo=mat)
        for t0, t1 in zip(np.linspace(0.15, math.pi - 0.15, 9)[:-1], np.linspace(0.15, math.pi - 0.15, 9)[1:]):
            p = [(r + 1.5) * math.cos(t0), z + (r + 1.5) * math.sin(t0)]
            q = [(r + 1.5) * math.cos(t1), z + (r + 1.5) * math.sin(t1)]
            s.plocha([(24, *p), (37, *p), (37, *q), (24, *q)], cerny)          # stříška
            s.plocha([(24, *q), (37, *q), (37, *p), (24, *p)], cerny)

    def krabice(s, y0, y1, z0, z1, x0, x1, mat):
        s.hranol([(y0, z0), (y1, z0), (y1, z1), (y0, z1)], x0, x1, mat)

    s = Sit()
    s.valec(5.0, 0, 262, sloup)
    krabice(s, -16, 16, 258, 356, 2, 24, cerny)
    for z, jmeno, barva in ((337, "svetlo_cervene", "#4a0d0a"), (307, "svetlo_zlute", "#4a3606"),
                            (277, "svetlo_zelene", "#063a1c")):
        lampa(s, z, material(jmeno, barva, 0.2))
    objekty["semafor_auta"] = s.objekt("semafor_auta")
    uloz(objekty["semafor_auta"], "semafor_auta")
    s = Sit()
    s.valec(5.0, 0, 232, sloup)
    krabice(s, -16, 16, 228, 296, 2, 24, cerny)
    for z, jmeno, barva, stoji in ((278, "svetlo_chodec_stuj", "#ff2a1f", True),
                                   (246, "svetlo_chodec_volno", "#19e27a", False)):
        tex = OUT / "textury" / f"{jmeno}.png"
        piktogram(barva, stoji).save(tex, optimize=True)
        obr = [(-13, z - 13), (13, z - 13), (13, z + 13), (-13, z + 13)]
        s.hranol(obr, 24.0, 25.0, cerny, celo=material(jmeno, "#ffffff", 0.3, 0.0, tex),
                 uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
    objekty["semafor_chodci"] = s.objekt("semafor_chodci")
    uloz(objekty["semafor_chodci"], "semafor_chodci")
    katalog["semafory"] = {
        "semafor_auta": {"fbx": "semafor_auta.fbx", "vyska_cm": 356,
                         "svetla": {"svetlo_cervene": "#ff2a1f", "svetlo_zlute": "#ffb300", "svetlo_zelene": "#19e27a"}},
        "semafor_chodci": {"fbx": "semafor_chodci.fbx", "vyska_cm": 296,
                           "svetla": {"svetlo_chodec_stuj": "textury/svetlo_chodec_stuj.png",
                                      "svetlo_chodec_volno": "textury/svetlo_chodec_volno.png"}}}
    (OUT / "katalog.json").write_text(json.dumps(katalog, ensure_ascii=False, indent=1), encoding="utf-8")
    return objekty


def nahled(objekty, slozka):
    import bpy
    from mathutils import Vector

    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.65, 0.8, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.85
    s = bpy.data.lights.new("s", "SUN")
    s.energy = 2.0
    so = bpy.data.objects.new("s", s)
    so.rotation_euler = (math.radians(55), 0, math.radians(70))
    sc.collection.objects.link(so)
    vzorek = ["P2", "P4", "P6", "A7b", "B2", "B20a_30", "B20b_30", "B24a", "B24b", "C1", "C2a", "C2b",
              "C2c", "C2f", "IP4b", "IP6", "IP10a", "IZ4a_Brno", "IZ4b_Brno", "IZ5a", "IZ5b", "IZ8a", "IZ8b"]
    for o in objekty.values():
        o.hide_render = True
    for i, kod in enumerate(vzorek):
        o = objekty[kod]
        o.hide_render = False
        o.location = (0, (i % 8) * 1.2, 2.45 - (i // 8) * 1.2)
    for i, kod in enumerate(("semafor_auta", "semafor_chodci")):
        o = objekty[kod]
        o.hide_render = False
        o.location = (0, 10.0 + i * 0.9, -0.55)
    c = bpy.data.cameras.new("c")
    c.type = "ORTHO"
    c.ortho_scale = 12.6
    cam = bpy.data.objects.new("c", c)
    sc.collection.objects.link(cam)
    cil = Vector((0, 5.15, 1.45))
    cam.location = cil + Vector((10, 0, 0))
    cam.rotation_euler = (-Vector((10, 0, 0))).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = 1800, 640
    slozka.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(slozka / "znacky-semafory.jpg")
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 90
    bpy.ops.render.render(write_still=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--nahled", type=pathlib.Path)
    args = ap.parse_args()
    objekty = blender()
    if args.nahled:
        nahled(objekty, args.nahled)
    print(f"{len(ZNACKY)} značek, sloupek a 2 semafory -> {OUT}")


if __name__ == "__main__":
    main()
