#!/usr/bin/env python3
"""Modely vybavení zastávek: FBX, katalog.json, materialy.json a náhledy.

    pip install "bpy==5.1.0" "numpy<2" scipy shapely matplotlib pillow
    python3 modely.py [--nahled] [id…]

Geometrie se popisuje v místních souřadnicích Unrealu (metry): +X k hraně nástupiště,
+Y ve směru jízdy, Z nahoru, počátek na zemi. Stavební díly jsou z ue/vozy/nastroje.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(OUT, "..", "vozy", "nastroje"))
import vozy_lib as V  # noqa: E402
from vozy_lib import Mesh, ell, rect  # noqa: E402
from shapely.affinity import translate  # noqa: E402
from shapely.geometry import LineString, Polygon  # noqa: E402

# sRGB barva, drsnost, kov, svítivost, průhlednost (1 = neprůhledné)
MAT = {
    "antracit": ("#343a41", 0.45, 0.4, 0.0, 1.0),
    "seda_ocel": ("#8d9499", 0.40, 0.7, 0.0, 1.0),
    "sklo_ciry": ("#bcd0d6", 0.05, 0.0, 0.0, 0.22),
    "potisk": ("#e8eef0", 0.50, 0.0, 0.0, 1.0),
    "modra": ("#0b4ea2", 0.35, 0.0, 0.0, 1.0),
    "bila": ("#f2f2ee", 0.35, 0.0, 0.0, 1.0),
    "cerna": ("#141414", 0.40, 0.0, 0.0, 1.0),
    "cervena": ("#c4232a", 0.40, 0.0, 0.0, 1.0),
    "drevo": ("#8a5630", 0.70, 0.0, 0.0, 1.0),
    "rozchodnik": ("#77713a", 0.95, 0.0, 0.0, 1.0),
    "beton": ("#bcb8b0", 0.90, 0.0, 0.0, 1.0),
    "dlazba_cervena": ("#98493b", 0.90, 0.0, 0.0, 1.0),
    "dlazba_bila": ("#d9d6cc", 0.85, 0.0, 0.0, 1.0),
    "reklama": ("#f4ead2", 0.30, 0.0, 0.8, 1.0),
    "displej": ("#0c0f0d", 0.20, 0.0, 0.0, 1.0),
}
V.MATERIALY.clear()
V.MATERIALY.update({k: v[:4] for k, v in MAT.items()})


class Model:
    def __init__(s, id, nazev, **info):
        s.id, s.nazev, s.info = id, nazev, info
        s.M, s.texty = Mesh(), []

    def box(s, x0, x1, y0, y1, z0, z1, mat, c=0.0):
        s.M.box(x0, x1, y0, y1, z0, z1, mat, c)

    def tube(s, pts, r, mat, seg=8):
        s.M.tube(pts, r, mat, seg)

    def text(s, klic, x, y, z, nx, ny, sirka, vyska, barva="#ffffff", ukazka=""):
        """Místo, kam hra napíše text: střed, normála (odkud je čitelný), největší rozměr."""
        s.texty.append(dict(klic=klic, x=round(x * 100, 1), y=round(y * 100, 1), z=round(z * 100, 1),
                            nx=nx, ny=ny, sirka=round(sirka * 100), vyska=round(vyska * 100, 1),
                            barva=barva, _ukazka=ukazka))


# ---------------------------------------------------------------- označník
def piktogram(druh, zc):
    """Bílý symbol vozidla na modré značce, v rovině (x, z)."""
    if druh == "tram":
        body = rect(-.095, .095, zc - .10, zc + .09, .035)
        body = body.difference(rect(-.07, .07, zc - .01, zc + .06, .01))
        sber = LineString([(-.05, zc + .09), (0, zc + .135), (.05, zc + .09)]).buffer(.009)
        tyc = rect(-.08, .08, zc + .132, zc + .147)
        kola = [rect(-.075, -.035, zc - .125, zc - .10), rect(.035, .075, zc - .125, zc - .10)]
        g = body.union(sber).union(tyc)
        for k in kola:
            g = g.union(k)
    else:
        body = rect(-.125, .125, zc - .095, zc + .10, .035)
        body = body.difference(rect(-.10, .10, zc - .005, zc + .07, .012))
        g = body
        for k in (rect(-.11, -.065, zc - .125, zc - .095), rect(.065, .11, zc - .125, zc - .095)):
            g = g.union(k)
        if druh == "trolejbus":
            for a in ((-.04, zc + .10), (.04, zc + .10)):
                g = g.union(LineString([a, (a[0] + .09, zc + .17)]).buffer(.008))
    for x in (-.065, .065):
        g = g.difference(ell(x, zc - .05, .018))
    return g


def oznacnik(druh):
    m = Model("oznacnik_" + druh, "Označník " + {"tram": "tramvaje", "bus": "autobusu",
                                                "trolejbus": "trolejbusu"}[druh])
    m.tube([(0, 0, 0), (0, 0, 2.80)], .038, "seda_ocel", 12)
    m.box(-.06, .06, -.06, .06, 0, .03, "seda_ocel")
    # modrá značka s bílým rámečkem; visí stranou od sloupku (od vozovky), ať ji sloupek nezakrývá
    zc, sx = 2.55, -.31
    m.box(-.04, 0, -.012, .012, zc - .02, zc + .02, "seda_ocel")
    m.box(sx - .27, sx + .27, -.012, .012, zc - .27, zc + .27, "bila")
    m.box(sx - .255, sx + .255, -.018, .018, zc - .255, zc + .255, "modra")
    for sgn in (-1, 1):
        g = translate(piktogram(druh, zc - .005), sx, 0)
        m.M.disc_poly(g, sgn * .0195, sgn, "bila")
    # tabulka se jménem zastávky a čísly linek
    m.box(sx - .28, sx + .28, -.012, .012, 1.94, 2.27, "bila", .004)
    m.box(sx - .28, sx + .28, -.015, .015, 2.085, 2.175, "modra")
    for sgn in (-1, 1):
        m.text("nazev", sx, sgn * .017, 2.13, 0, sgn, .53, .065, "#ffffff", "Slatina, sídliště")
        m.text("linky", sx, sgn * .014, 2.01, 0, sgn, .53, .10, "#111111", "31  33  75")
    # schránka na jízdní řád čelem k čekajícím (od vozovky)
    m.box(-.125, -.035, -.21, .21, 1.02, 1.68, "modra", .012)
    m.box(-.132, -.124, -.18, .18, 1.07, 1.63, "bila")
    for i in range(14):
        m.box(-.1335, -.132, -.155, .155 - (i % 3) * .05, 1.55 - i * .032, 1.556 - i * .032, "cerna")
    return m


# ---------------------------------------------------------------- přístřešky
def lavice(m, x, y0, y1):
    """Lavička v přístřešku: prkna na ocelových nohách."""
    for i in range(4):
        m.box(x - .20 + i * .105, x - .11 + i * .105, y0, y1, .45, .49, "drevo", .006)
    n = max(2, int((y1 - y0) / 1.1) + 1)
    for i in range(n):
        y = y0 + .12 + (y1 - y0 - .24) * i / (n - 1)
        m.box(x - .18, x + .18, y - .025, y + .025, .41, .45, "antracit")
        m.box(x - .05, x + .03, y - .025, y + .025, 0, .42, "antracit")


def potisk_skla(m, x, y0, y1):
    """Svislé čárky na skle proti nárazům ptáků."""
    n = int((y1 - y0 - .16) / .12)
    for i in range(n + 1):
        y = y0 + .08 + i * .12
        d = .09 if i % 2 else 0.0
        m.box(x - .008, x + .008, y - .006, y + .006, .92 + d, 1.62 + d, "potisk")


def pole_zadni_steny(delka):
    n = max(2, round(delka / 1.5))
    return [-delka / 2 + delka * i / n for i in range(n + 1)]


def pristresek_mestsky(delka):
    """Antracitový přístřešek nové řady: skleněná zadní stěna, citylight na konci po směru jízdy."""
    m = Model(f"pristresek_mestsky_{int(delka * 10)}", f"Přístřešek městský {delka:g} m", delka_cm=int(delka * 100))
    ys = pole_zadni_steny(delka)
    a, b = -delka / 2, delka / 2
    for y in ys:
        m.box(-.76, -.68, y - .04, y + .04, 0, 2.42, "antracit", .008)
        m.M.slab(Polygon([(-.80, 2.36), (.72, 2.50), (.72, 2.57), (-.80, 2.43)]), y - .035, y + .035, "antracit")
    for y0, y1 in zip(ys, ys[1:]):
        m.box(-.725, -.715, y0 + .05, y1 - .05, .14, 2.28, "sklo_ciry")
        potisk_skla(m, -.72, y0 + .05, y1 - .05)
    # střecha
    m.M.slab(Polygon([(-.82, 2.43), (.76, 2.575), (.76, 2.59), (-.82, 2.445)]), a - .06, b + .06, "sklo_ciry")
    for x, z in ((-.82, 2.40), (.70, 2.54)):
        m.box(x, x + .08, a - .08, b + .08, z, z + .09, "antracit", .01)
    for y in (a - .08, b + .03):
        m.M.slab(Polygon([(-.82, 2.40), (.78, 2.545), (.78, 2.63), (-.82, 2.49)]), y, y + .05, "antracit")
    # přední sloupky
    for y in (a, b):
        m.box(.56, .63, y - .035, y + .035, 0, 2.50, "antracit", .008)
    # bok proti směru jízdy: čiré sklo; po směru: svítící reklamní vitrína
    m.box(-.68, .30, a - .005, a + .005, .14, 2.28, "sklo_ciry")
    m.box(-.72, .58, b - .09, b + .09, .05, 2.10, "antracit", .015)
    for y, sgn in ((b - .093, -1), (b + .093, 1)):
        m.box(-.64, .50, min(y, y - sgn * .004), max(y, y - sgn * .004), .30, 1.98, "reklama")
    # mapa sítě na zadní stěně a lavička
    y0 = ys[0] + .2
    m.box(-.712, -.700, y0, y0 + 1.0, 1.15, 1.85, "antracit")
    m.box(-.701, -.697, y0 + .04, y0 + .96, 1.19, 1.81, "bila")
    for i, (mat, z) in enumerate((("cervena", 1.32), ("modra", 1.48), ("rozchodnik", 1.62), ("cerna", 1.70))):
        m.box(-.698, -.696, y0 + .1 + i * .06, y0 + .9 - i * .09, z, z + .015, mat)
    lavice(m, -.40, a + .45, min(b - .35, a + .45 + max(1.6, delka - 2.4)))
    m.text("nazev_pristresek", .781, 0, 2.565, 1, 0, min(delka, 2.4), .065, "#ffffff", "Burianovo náměstí")
    return m


def pristresek_dpmb(delka):
    """Tmavošedý přístřešek s rovnou střechou, skleněnými boky s červenými pruhy a jménem na boku."""
    m = Model(f"pristresek_dpmb_{int(delka * 10)}", f"Přístřešek DPMB {delka:g} m", delka_cm=int(delka * 100))
    ys = pole_zadni_steny(delka)
    a, b = -delka / 2, delka / 2
    for y in ys:
        m.box(-.75, -.66, y - .045, y + .045, 0, 2.36, "antracit", .008)
    for y in (a, b):
        m.box(.55, .66, y - .05, y + .05, 0, 2.36, "antracit", .01)
        # bok: sklo, červené pruhy, deska se jménem
        m.box(-.66, .55, y - .005, y + .005, .12, 2.05, "sklo_ciry")
        for z in (.98, 1.42):
            m.box(-.66, .55, y - .008, y + .008, z, z + .045, "cervena")
        m.box(-.70, .62, y - .03, y + .03, 2.06, 2.36, "antracit", .008)
    for y0, y1 in zip(ys, ys[1:]):
        m.box(-.71, -.70, y0 + .05, y1 - .05, .12, 2.05, "sklo_ciry")
        potisk_skla(m, -.705, y0 + .05, y1 - .05)
        m.box(-.708, -.702, y0 + .05, y1 - .05, .98, 1.025, "cervena")
    m.box(-.82, .76, a - .09, b + .09, 2.36, 2.47, "antracit", .02)
    m.box(-.76, .70, a - .03, b + .03, 2.47, 2.485, "seda_ocel")
    lavice(m, -.38, a + .35, b - .35)
    for y, sgn in ((a - .032, -1), (b + .032, 1)):
        m.text("nazev_pristresek", -.04, y, 2.21, 0, sgn, 1.2, .12, "#ffffff", "Lesnická")
    return m


def pristresek_zeleny(delka=4.5):
    """Přístřešek se zelenou střechou: vysoké kovové rámy na koncích, na střeše rozchodníky."""
    m = Model("pristresek_zeleny_45", "Přístřešek se zelenou střechou", delka_cm=int(delka * 100))
    a, b = -delka / 2 + .35, delka / 2 - .35
    for y in (a, b):
        for x in (-.72, .66):
            m.box(x, x + .12, y - .07, y + .07, 0, 2.98, "seda_ocel", .012)
        m.box(-.72, .78, y - .07, y + .07, 2.86, 2.98, "seda_ocel", .012)
    m.box(-.95, .95, -delka / 2, delka / 2, 2.34, 2.52, "antracit", .025)
    m.box(-.88, .88, -delka / 2 + .08, delka / 2 - .08, 2.52, 2.56, "rozchodnik", .015)
    n = int(delka / .22)
    for i in range(n):
        for j in range(6):
            x = -.78 + j * .31 + (i % 2) * .08
            y = -delka / 2 + .17 + i * .215
            m.box(x - .07, x + .07, y - .065, y + .065, 2.55, 2.575 + ((i * 7 + j * 3) % 5) * .008,
                  "rozchodnik", .02)
    for y0, y1 in ((a + .08, 0 - .02), (.02, b - .08)):
        m.box(-.665, -.655, y0, y1, .12, 2.32, "sklo_ciry")
        potisk_skla(m, -.66, y0, y1)
    m.box(-.68, -.64, -.02, .02, 0, 2.34, "antracit")
    lavice(m, -.36, a + .3, b - .3)
    m.text("nazev_pristresek", .955, 0, 2.43, 1, 0, 2.2, .10, "#ffffff", "Anthropos")
    return m


# ---------------------------------------------------------------- drobný mobiliář
def lavicka():
    m = Model("lavicka", "Lavička", delka_cm=180)
    for i in range(4):
        m.box(-.17 + i * .11, -.08 + i * .11, -.90, .90, .43, .47, "drevo", .006)
    for i in range(3):
        x = -.21 - i * .025
        m.box(x - .02, x + .012, -.90, .90, .56 + i * .12, .65 + i * .12, "drevo", .005)
    for y in (-.72, .72):
        m.tube([(.17, y, 0), (.19, y, .40), (-.17, y, .43), (-.29, y, .90)], .028, "antracit")
        m.tube([(-.24, y, 0), (-.17, y, .43)], .028, "antracit")
    return m


def kos():
    m = Model("kos", "Odpadkový koš")
    m.tube([(0, 0, .06), (0, 0, .92)], .19, "antracit", 20)
    m.tube([(0, 0, 0), (0, 0, .07)], .11, "cerna", 12)
    m.tube([(0, 0, .92), (0, 0, .97)], .21, "seda_ocel", 20)
    m.tube([(0, 0, .97), (0, 0, 1.02)], .13, "antracit", 20)
    m.box(.17, .197, -.09, .09, .78, .86, "cerna")
    return m


def panel_odjezdu():
    m = Model("panel_odjezdu", "Elektronický panel odjezdů")
    m.tube([(0, 0, 0), (0, 0, 2.62)], .055, "seda_ocel", 12)
    m.box(-.60, .60, -.085, .085, 2.60, 3.05, "antracit", .02)
    for sgn, y in ((-1, -.087), (1, .087)):
        m.box(-.55, .55, min(y, y - sgn * .003), max(y, y - sgn * .003), 2.64, 3.01, "displej")
        m.text("odjezdy", 0, y + sgn * .002, 2.825, 0, sgn, 1.06, .085, "#ffb000",
               "31  Šlapanice      2 min\n33  Slatina         6 min\n75  Komárov       9 min")
    return m


def automat():
    m = Model("automat", "Automat na jízdenky")
    m.box(-.24, .14, -.34, .34, .02, 1.72, "seda_ocel", .025)
    m.box(-.25, .16, -.36, .36, 1.72, 1.86, "cervena", .03)
    m.box(.14, .147, -.26, .26, 1.18, 1.56, "displej")
    m.box(.14, .150, -.26, -.02, .90, 1.08, "antracit", .002)
    m.box(.14, .150, .03, .26, .90, 1.08, "antracit", .002)
    m.box(.14, .160, -.20, .20, .60, .72, "cerna", .003)
    m.text("automat", .162, 0, 1.65, 1, 0, .5, .09, "#111111", "JÍZDENKY")
    return m


def zabradli():
    """Díl zábradlí na ostrůvku, 2 m podél osy Y."""
    m = Model("zabradli", "Zábradlí", delka_cm=200)
    for y in (-.97, .97):
        m.tube([(0, y, 0), (0, y, 1.10)], .03, "seda_ocel")
    for z in (.18, .98, 1.10):
        m.tube([(0, -.97, z), (0, .97, z)], .022, "seda_ocel")
    n = 13
    for i in range(1, n):
        y = -.97 + 1.94 * i / n
        m.tube([(0, y, .18), (0, y, .98)], .009, "seda_ocel", 6)
    return m


def hrana(druh, vyska):
    """Metr nástupní hrany: obrubník lícuje s x = 0, za ním červený pás dlažby jako v Brně."""
    m = Model("hrana_" + druh, "Nástupní hrana " + ("tramvajová" if druh == "tram" else "autobusová"),
              delka_cm=100, vyska_cm=int(vyska * 100))
    m.box(-.25, 0, -.497, .497, 0, vyska + .005, "beton", .012)
    m.box(-.55, -.26, -.5, .5, 0, vyska, "dlazba_cervena")
    for i in range(5):
        for j in range(3):
            y = -.5 + i * .2 + (j % 2) * .1
            m.box(-.545 + j * .097, -.455 + j * .097, max(y + .004, -.498), min(y + .196, .498),
                  vyska, vyska + .003, "dlazba_cervena")
    return m


def varovny_pas(vyska=0.0):
    """Metr varovného pásu pro nevidomé (drážky), pokládá se na plochu nástupiště."""
    m = Model("varovny_pas", "Varovný pás", delka_cm=100)
    m.box(-.95, -.55, -.5, .5, 0, .004, "dlazba_bila")
    for i in range(6):
        x = -.93 + i * .068
        m.box(x, x + .03, -.497, .497, .004, .011, "dlazba_bila", .003)
    return m


DELKY = (3.0, 4.5, 6.0, 9.0, 12.0)
MODELY = {f"oznacnik_{d}": (lambda d=d: oznacnik(d)) for d in ("tram", "bus", "trolejbus")}
for _d in DELKY:
    MODELY[f"pristresek_mestsky_{int(_d * 10)}"] = lambda d=_d: pristresek_mestsky(d)
    MODELY[f"pristresek_dpmb_{int(_d * 10)}"] = lambda d=_d: pristresek_dpmb(d)
MODELY.update({
    "pristresek_zeleny_45": pristresek_zeleny, "lavicka": lavicka, "kos": kos, "panel_odjezdu": panel_odjezdu,
    "automat": automat, "zabradli": zabradli, "hrana_tram": lambda: hrana("tram", .20),
    "hrana_bus": lambda: hrana("bus", .16), "varovny_pas": varovny_pas,
})


def pro_blender(M):
    """Unreal má levotočivé souřadnice: při importu otočí Y, proto se tady zrcadlí."""
    out = Mesh()
    out.v = [(x, -y, z) for x, y, z in M.v]
    out.n = [(n[0], -n[1], n[2]) for n in M.n]
    out.f = [(a, c, b) for a, b, c in M.f]
    out.m = list(M.m)
    return out


def main():
    import export as E
    args = sys.argv[1:]
    ids = [a for a in args if not a.startswith("--")] or list(MODELY)
    os.makedirs(os.path.join(OUT, "modely"), exist_ok=True)
    katalog = {}
    path = os.path.join(OUT, "katalog.json")
    if os.path.exists(path):
        katalog = {k["id"]: k for k in json.load(open(path, encoding="utf-8"))}
    for i in ids:
        m = MODELY[i]()
        E.reset()
        ob = E.mesh_object(pro_blender(m.M), m.id, 0.0)
        E.save_fbx(ob, os.path.join(OUT, "modely", m.id + ".fbx"))
        xs, ys, zs = zip(*[v.co for v in ob.data.vertices])
        katalog[i] = dict(id=m.id, nazev=m.nazev, fbx=f"modely/{m.id}.fbx", **m.info,
                          rozmer_cm=[round(max(xs) - min(xs)), round(max(ys) - min(ys)), round(max(zs) - min(zs))],
                          trojuhelniku=len(ob.data.polygons),
                          texty=[{k: v for k, v in t.items() if not k.startswith("_")} for t in m.texty])
        print(m.id, katalog[i]["rozmer_cm"], katalog[i]["trojuhelniku"], flush=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("[\n" + ",\n".join(json.dumps(katalog[i], ensure_ascii=False) for i in MODELY if i in katalog) + "\n]\n")
    with open(os.path.join(OUT, "materialy.json"), "w", encoding="utf-8") as f:
        json.dump({k: dict(barva=a, drsnost=b, kov=c, svitivost=d, pruhlednost=e)
                   for k, (a, b, c, d, e) in MAT.items()}, f, ensure_ascii=False, indent=1)
    if "--nahled" in args:
        import nahled
        nahled.prehled()


if __name__ == "__main__":
    main()
