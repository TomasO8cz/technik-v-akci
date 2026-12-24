"""Náhledy modelů (nahledy/*.jpg): řada modelů a ukázkové nástupiště. Volá se z modely.py --nahled."""
import math
import os

import bpy

import export as E
import modely as P
from vozy_lib import Mesh

OUT = os.path.join(P.OUT, "nahledy")


def vloz(model, x, y, z=0.0, yaw=0.0, texty=None):
    """Postaví model do scény (místní souřadnice Unrealu v metrech, yaw ve stupních)."""
    ob = E.mesh_object(P.pro_blender(model.M), model.id, 0.0)
    a = math.radians(yaw)
    ob.location = (x * 100, -y * 100, z * 100)
    ob.rotation_euler = (0, 0, -a)
    for t in model.texty:
        obsah = (texty or {}).get(t["klic"], t["_ukazka"])
        napis(obsah, t, x, y, z, a)


def napis(obsah, t, x, y, z, a):
    cu = bpy.data.curves.new("t", "FONT")
    cu.body = obsah
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    radku = obsah.count("\n") + 1
    cu.size = min(t["vyska"], t["sirka"] / max(len(r) for r in obsah.split("\n")) * 1.8)
    ob = bpy.data.objects.new("t", cu)
    bpy.context.scene.collection.objects.link(ob)
    lx, ly = t["x"] / 100, t["y"] / 100
    wx, wy = x + lx * math.cos(a) - ly * math.sin(a), y + lx * math.sin(a) + ly * math.cos(a)
    nx = t["nx"] * math.cos(a) - t["ny"] * math.sin(a)
    ny = t["nx"] * math.sin(a) + t["ny"] * math.cos(a)
    ob.location = ((wx + nx * .004) * 100, -(wy + ny * .004) * 100, z * 100 + t["z"] + (cu.size * .4 if radku > 1 else 0))
    # písmo leží v rovině XY čelem k +Z; postavit a otočit čelem po normále (v Blenderu je y opačně)
    ob.rotation_euler = (math.radians(90), 0, math.atan2(nx, ny))
    mat = bpy.data.materials.new("txt")
    mat.use_nodes = True
    b = mat.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*E.lin(t["barva"]), 1)
    b.inputs["Emission Color"].default_value = (*E.lin(t["barva"]), 1)
    b.inputs["Emission Strength"].default_value = .25
    cu.materials.append(mat)


def pruhledne():
    for name, v in P.MAT.items():
        m = bpy.data.materials.get(name)
        if m and v[4] < 1:
            m.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = v[4]


def scena():
    E.reset()
    E.studio(int(os.environ.get("VZORKY", 32)))
    bpy.context.scene.cycles.transparent_max_bounces = 12


def deska(x0, x1, y0, y1, z, mat):
    m = P.Model("deska", "")
    m.box(x0, x1, y0, y1, z - .02, z, mat)
    vloz(m, 0, 0)


def nastupiste():
    """Tramvajové nástupiště, jak ho hra poskládá z jednotlivých dílů."""
    scena()
    deska(-5.2, -.55, -13, 13, .20, "beton")
    deska(0, 4.2, -13, 13, .005, "antracit")
    for x in (.53, 1.97):
        deska(x, x + .08, -13, 13, .03, "seda_ocel")
    for i in range(26):
        vloz(P.hrana("tram", .20), 0, -12.5 + i)
        vloz(P.varovny_pas(), 0, -12.5 + i, .20)
    jmeno = {"nazev": "Mendlovo náměstí", "nazev_pristresek": "Mendlovo náměstí", "linky": "5  6  12"}
    vloz(P.oznacnik("tram"), -.42, 8.6, .20, texty=jmeno)
    vloz(P.pristresek_mestsky(6.0), -2.9, 2.6, .20, texty=jmeno)
    vloz(P.kos(), -1.7, 7.0, .20)
    vloz(P.panel_odjezdu(), -1.3, 5.9, .20)
    vloz(P.automat(), -3.4, -2.2, .20)
    vloz(P.lavicka(), -3.2, -5.4, .20)
    for i in range(12):
        vloz(P.zabradli(), -4.9, -11 + 2 * i, .20)
    pruhledne()
    E.shot(os.path.join(OUT, "nastupiste.jpg"), (1050, -1500, 470), (-220, -120, 120), lens=40, res=(1600, 900))


def rada():
    """Všechny druhy modelů ve dvou řadách: vzadu přístřešky, vpředu drobnosti."""
    scena()
    vloz(P.pristresek_mestsky(4.5), -5.0, -6.2)
    vloz(P.pristresek_dpmb(4.5), -5.0, 0.0)
    vloz(P.pristresek_zeleny(), -5.0, 6.2)
    for i, d in enumerate(("tram", "bus", "trolejbus")):
        vloz(P.oznacnik(d), 1.0, -5.8 + i * 1.1, yaw=-90)
    vloz(P.panel_odjezdu(), 1.0, -2.0, yaw=-90)
    vloz(P.automat(), 1.0, -.4)
    vloz(P.kos(), 1.0, .7)
    vloz(P.lavicka(), 1.0, 2.3)
    vloz(P.zabradli(), 1.0, 4.6)
    for i in range(2):
        vloz(P.hrana("tram", .20), 1.0, 6.4 + i)
    pruhledne()
    E.shot(os.path.join(OUT, "modely.jpg"), (1900, 0, 800), (-200, 0, 100), lens=45, res=(2000, 1000))


def prehled():
    os.makedirs(OUT, exist_ok=True)
    nastupiste()
    rada()
