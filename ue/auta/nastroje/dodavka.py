"""python3 dodavka.py [--nahled DIR]

Kabina servisní dodávky hráče pro pohled zevnitř. Sedí do procedurální karoserie z
ue/Source/TechnikVAkci/TVAPawns.cpp (ATVACar::BuildBody): stejný počátek (na zemi uprostřed), stejné profily
a stejná okna. Karoserie se zevnitř neukazuje (jednostranné plochy), proto stačí tenhle díl přidat.
Výstup: ue/auta/dodavka/dodavka_kabina.fbx (cm) a dodavka_kabina.json.
"""
import json
import math
import os
import sys

import numpy as np
import shapely

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = os.path.join(os.path.dirname(HERE), "dodavka")

import interier as I                                    # noqa: E402
from sit import Mesh, casti, poly, rect, trojuhelniky   # noqa: E402

ZF = 0.70           # podlaha kabiny
ZD = 1.28           # vrch palubní desky
XP = 0.10           # přepážka za sedadly
XC = 1.55           # pata desky u čelního skla
Y_RIDIC = 0.45
MERITKO_VOLANTU = 1.1
# boční okno karoserie (x, z) a horní hrana čelního skla, v metrech
OKNO = [(0.44, 1.38), (0.44, 2.02), (0.93, 2.02), (1.47, 1.38)]
BOK = [(XP, ZF), (1.60, ZF), (1.60, 1.27), (1.53, 1.325), (0.92, 2.028), (0.82, 2.08), (0.70, 2.12), (XP, 2.12)]
STROP = [(XP, 2.12), (0.70, 2.12), (0.82, 2.08), (0.92, 2.028)]


def pul(z):
    """Vnitřní poloviční šířka karoserie ve výšce z (nahoře se boky sbíhají)."""
    return 0.89 if z <= 1.32 else 0.89 - 0.11 * min((z - 1.32) / 0.84, 1.0)


def bocnice(M, g, strana, mat, odsazeni=0.0):
    """Plocha zadaná v rovině (x, z) promítnutá na vnitřní líc boku."""
    for dil in (shapely.intersection(g, rect(-1, 3, 0, 1.32)), shapely.intersection(g, rect(-1, 3, 1.32, 3))):
        for q in casti(dil):
            for t in trojuhelniky(q):
                b = [(x, strana * (pul(z) - odsazeni), z) for x, z in t]
                M.tri(b[0], b[1], b[2], mat, *[np.array((0.0, -strana, 0.0))] * 3)


def celni_x(z):
    return 0.92 + 0.66 * (2.08 - z) / 0.76


def kabina():
    M = Mesh()
    nahoru, dozadu = (0, 0, 1), (-1, 0, 0)
    w = pul(ZF)
    M.quad((XP, -w, ZF), (1.60, -w, ZF), (1.60, w, ZF), (XP, w, ZF), "interier", nahoru)
    for s in (1, -1):                                                   # podběhy předních kol
        M.box(1.08, 1.60, s * 0.60, s * w, ZF, 0.84, "plast", 0.03)
    # boky s okny, lemy oken, dveře
    for s in (1, -1):
        bocnice(M, poly(*BOK).difference(poly(*OKNO)), s, "interier")
        for a, b in zip(OKNO, OKNO[1:] + OKNO[:1]):
            M.tube([(a[0], s * (pul(a[1]) - 0.006), a[1]), (b[0], s * (pul(b[1]) - 0.006), b[1])], 0.014, "plast", 6)
        I.doplnky_dveri(M, 0.40, 1.50, s * 0.89, 1.38, s)
        M.tube([(0.40, s * 0.887, 0.72), (0.40, s * 0.887, 1.34)], 0.004, "tma", 4)        # spára dveří
    # přepážka
    obrys = poly((-pul(ZF), ZF), (pul(ZF), ZF), (pul(1.32), 1.32), (pul(2.12), 2.12), (-pul(2.12), 2.12), (-pul(1.32), 1.32))
    for t in trojuhelniky(obrys):
        M.tri(*[(XP, y, z) for y, z in t], "interier", *[np.array((1.0, 0.0, 0.0))] * 3)
    I.deska_x(M, rect(-0.55, 0.55, 1.45, 1.95, 0.06), XP, XP + 0.012, "plast")
    # strop
    for (x0, z0), (x1, z1) in zip(STROP[:-1], STROP[1:]):
        M.quad((x0, -pul(z0), z0), (x1, -pul(z1), z1), (x1, pul(z1), z1), (x0, pul(z0), z0), "strop", (0, 0, -1))
    M.box(0.55, 0.68, -0.09, 0.09, 2.085, 2.12, "svetlo_kryt", 0.015)
    # rám čelního skla: překlad nahoře, sloupky a žlab pod sklem
    z0, z1 = 1.373, 2.027
    x0, x1 = celni_x(z0) - 0.02, celni_x(z1) - 0.02
    M.quad((x1 - 0.015, -pul(2.07), 2.07), (x1, -pul(z1 - 0.01), z1 - 0.01), (x1, pul(z1 - 0.01), z1 - 0.01),
           (x1 - 0.015, pul(2.07), 2.07), "strop", dozadu)
    for s in (1, -1):
        M.quad((x0, s * (pul(z0) - 0.075), z0), (x0, s * pul(z0), z0), (x1, s * pul(z1), z1),
               (x1, s * (pul(z1) - 0.065), z1), "plast", (-0.75, 0, -0.66))
        M.quad((XC, s * w, 1.25), (XC + 0.05, s * w, ZD - 0.01), (x0, s * pul(z0), z0), (x0 - 0.04, s * pul(z0), z0),
               "plast", dozadu)
    M.quad((XC + 0.02, -w, 1.25), (x0 + 0.01, -pul(z0), z0), (x0 + 0.01, pul(z0), z0), (XC + 0.02, w, 1.25), "plast",
           (-0.75, 0, 0.66))
    M.quad((XC, -w, ZF), (XC, w, ZF), (XC, w, 0.96), (XC, -w, 0.96), "interier", dozadu)       # čelní stěna u nohou
    for y0, y1 in ((0.66, 0.14), (0.0, -0.52)):                                                # stěrače
        M.tube([(celni_x(1.39) + 0.015, y0, 1.39), (celni_x(1.45) + 0.015, y1, 1.45)], 0.010, "plast", 5)
    # deska, sedadla, ovládání
    tach, lic = I.palubka(M, XC, ZD, w - 0.01, ZF, y_ridic=Y_RIDIC)
    oko = np.array((0.55, Y_RIDIC, 1.78))
    xs = oko[0] - 0.09
    for y in (Y_RIDIC, -Y_RIDIC):
        I.sedadlo(M, xs, y, ZF, oko[2] - 0.78, oko[2] - 0.08, 0.52)
    I.konzola(M, 0.25, 1.10, ZF)
    I.pedaly(M, XC - 0.05, Y_RIDIC, ZF)
    vx = oko[0] + 0.45
    vz = oko[2] - (oko[2] - tach[2]) * (vx - oko[0]) / (tach[0] - oko[0]) - 0.12
    vol = np.array((vx, Y_RIDIC, min(max(vz, oko[2] - 0.52), oko[2] - 0.32)))
    I.ovladace_u_volantu(M, vol)
    I.zrcatko(M, 0.90, 1.97)
    return M, dict(oko=oko, volant=vol, rucicka=tach)


def cm(v):
    return dict(zip("xyz", (round(float(a) * 100, 1) for a in v)))


def cela(info, rychlost=0):
    """Kabina i s volantem a ručičkou (pro náhled)."""
    M, _ = kabina()
    M.add(I.natoceny(I.volant(0.185 * MERITKO_VOLANTU), info["volant"], I.SKLON_VOLANTU))
    uhel = I.UHLY[0] + (I.UHLY[1] - I.UHLY[0]) * rychlost / I.MAX_KMH
    M.add(I.natoceny(I.rucicka(uhel=uhel), info["rucicka"], I.SKLON_PRISTROJU))
    return M


def main():
    import export as E
    os.makedirs(OUT, exist_ok=True)
    M, info = kabina()
    E.reset()
    o = E.objekt(M, "dodavka_kabina", 100)
    tris = len(o.data.polygons)
    E.fbx(o, os.path.join(OUT, "dodavka_kabina.fbx"))
    oko = cm(info["oko"])
    x = dict(
        fbx="dodavka_kabina.fbx", volant_fbx="../volant.fbx", rucicka_fbx="../rucicka.fbx", trojuhelniku=tris,
        oko_cm=oko,
        volant={**cm(info["volant"]), "sklon": I.SKLON_VOLANTU, "meritko": MERITKO_VOLANTU},
        rucicka={**cm(info["rucicka"]), "sklon": I.SKLON_PRISTROJU, "uhel_0": I.UHLY[0], "uhel_max": I.UHLY[1],
                 "max_kmh": I.MAX_KMH},
        ue_kamera_od_korene_actoru_cm=dict(x=oko["x"], y=-oko["y"], z=round(oko["z"] - 95, 1)))
    with open(os.path.join(OUT, "dodavka_kabina.json"), "w", encoding="utf-8") as f:
        json.dump(x, f, ensure_ascii=False, indent=1)
    print("kabina dodávky", tris, "trojúhelníků")
    if "--nahled" in sys.argv:
        d = sys.argv[sys.argv.index("--nahled") + 1]
        os.makedirs(d, exist_ok=True)
        E.reset()
        E.studio(10, res=(960, 540))
        E.objekt(cela(info, 50), "nahled")
        L = E.bpy.data.lights.new("in", "AREA")
        L.energy, L.size = 6, 1.0
        lo = E.bpy.data.objects.new("in", L)
        lo.location = (0.75, 0, 2.05)
        E.bpy.context.scene.collection.objects.link(lo)
        for k in range(12):
            E.bpy.ops.mesh.primitive_cube_add(size=3, location=(10 + 3 * k, (-1) ** k * 7, 1.5))
        oko_m = tuple(info["oko"])
        E.zaber(os.path.join(d, "dodavka_ridic.jpg"), oko_m, (oko_m[0] + 3, oko_m[1] - 0.25, oko_m[2] - 0.65), lens=17)
        E.zaber(os.path.join(d, "dodavka_bok.jpg"), oko_m, (oko_m[0] + 1, oko_m[1] - 2.0, oko_m[2] - 0.6), lens=17)


if __name__ == "__main__":
    main()
