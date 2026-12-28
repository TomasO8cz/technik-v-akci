"""Nářadí a věci do ruky k animacím. blender -b -P pomucky.py → ../rekvizity/SM_*.fbx (cm)
Každá věc je vymodelovaná v prostoru postavy tam, kde by v klidové póze byla v ruce. Připnutí: rodič = kost ruky, místní transformace = inverze klidové
transformace té kosti v prostoru postavy (v three.js skeleton.boneInverses). Pak sedí na všech postavách a ve všech animacích z VEC.
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
import bmesh
from klip import RUKA, VECI, lok, P0, IX, OSA_HROT, OSA_SROUB, OSA_BATERKA
BARVY = {"Cerna": ((.02, .02, .022), .55, 0), "Seda": ((.22, .23, .25), .5, 0), "Kov": ((.62, .64, .67), .28, 1), "Cervena": ((.62, .03, .03), .45, 0), "Zluta": ((.86, .55, .02), .45, 0), "Tyrkys": ((.0, .42, .46), .45, 0), "Bila": ((.85, .85, .83), .5, 0),
         "Displej": ((.38, .52, .34), .25, 0), "Obraz": ((.03, .16, .30), .15, 0), "Drevo": ((.30, .15, .06), .6, 0), "Med": ((.72, .30, .12), .35, 1), "Modra": ((.03, .12, .55), .45, 0), "Svetlo": ((1., .95, .75), .2, 0), "Hneda": ((.16, .06, .025), .45, 0), "Zelena": ((.02, .34, .07), .45, 0)}


RUCE = {}


class Vec:
    def __init__(self, jm, ruka=None):
        self.jm = jm; self.s = ruka; RUCE[jm] = ruka; self.bm = bmesh.new(); self.mats = []; self.o = P0[IX["hand" + ruka]] if ruka else np.zeros(3)

    def w(self, v): return Vector(self.o + (lok(self.s, v) if self.s else np.asarray(v, float)))
    def m(self, b):
        if b not in self.mats: self.mats.append(b)
        return self.mats.index(b)

    def valec(self, a, b, r, barva, r2=None, seg=14, hrana=0):
        """Válec nebo kužel mezi dvěma body; hrana = zkosení konců."""
        A, B = self.w(a), self.w(b); d = (B - A); L = d.length; d.normalize(); u = d.orthogonal().normalized(); v = d.cross(u); r2 = r if r2 is None else r2; k = self.m(barva); kr = [(0, r), (L, r2)] if not hrana else [(0, r - hrana), (hrana, r), (L - hrana, r2), (L, r2 - hrana)]
        R = [[self.bm.verts.new(A + d * z + (u * math.cos(t) + v * math.sin(t)) * q) for t in (2 * math.pi * i / seg for i in range(seg))] for z, q in kr]
        for x, y in zip(R, R[1:]):
            for i in range(seg): f = self.bm.faces.new((x[i], x[(i + 1) % seg], y[(i + 1) % seg], y[i])); f.material_index = k; f.smooth = True
        for x in (R[0][::-1], R[-1]): self.bm.faces.new(x).material_index = k
        return self

    def kvadr(self, stred, rozm, barva, osy=((1, 0, 0), (0, 1, 0), (0, 0, 1)), hrana=.003):
        """Kvádr se zkosenými hranami; rozměry podél os zadaných v souřadnicích ruky."""
        c = np.asarray(stred, float); E = [j_(o) for o in osy]; k = self.m(barva); b = bmesh.new(); bmesh.ops.create_cube(b, size=1)
        for v in b.verts: v.co = [v.co[i] * rozm[i] for i in range(3)]
        if hrana: bmesh.ops.bevel(b, geom=b.edges[:], offset=hrana, segments=2, affect="EDGES", profile=.6)
        mp = {v: self.bm.verts.new(self.w(c + E[0] * v.co[0] + E[1] * v.co[1] + E[2] * v.co[2])) for v in b.verts}
        for f in b.faces: q = self.bm.faces.new([mp[v] for v in f.verts]); q.material_index = k
        b.free(); return self

    def had(self, body, r, barva, seg=8):
        for a, b in zip(body, body[1:]): self.valec(a, b, r, barva, seg=seg)
        return self

    def hotovo(self):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces[:]); me = bpy.data.meshes.new("SM_" + self.jm); self.bm.to_mesh(me); self.bm.free()
        for b in self.mats:
            m = bpy.data.materials.get("M_" + b)
            if not m: c, r, k = BARVY[b]; m = material("M_" + b, color=c, rough=r); m.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = k; m.diffuse_color = (*c, 1)
            me.materials.append(m)
        o = bpy.data.objects.new("SM_" + self.jm, me); bpy.context.collection.objects.link(o); me.uv_layers.new(name="UV"); return o


def j_(v): v = np.asarray(v, float); return v / np.linalg.norm(v)
def osy(o): o = j_(o); u = j_(np.cross(o, (0, 0, 1) if abs(o[2]) < .9 else (1, 0, 0))); return o, u, np.cross(o, u)
def krivka(body, n=8):
    """Hladká křivka (Catmull-Rom) přes body."""
    p = [np.asarray(v, float) for v in body]; p = [2 * p[0] - p[1]] + p + [2 * p[-1] - p[-2]]; out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out + [p[-2]]


def hrot(jm, s, b):
    """Měřicí hrot zblízka: rukojeť s drážkami, zarážka prstů, izolovaný dřík, kovová špička a hladký kabel."""
    o = j_(OSA_HROT); g = np.array(VECI["hrot"]["bod"]); v = Vec(jm, s); at = lambda t: g + o * t
    v.valec(at(-.075), at(.014), .0058, b, .0066, seg=20, hrana=.002)
    for t in (-.047, -.038, -.029, -.020, -.011):
        v.valec(at(t), at(t + .0032), .0068, "Cerna", seg=20, hrana=.0008)
    v.valec(at(.0135), at(.0185), .0108, b, seg=24, hrana=.0014).valec(at(.018), at(.028), .0050, b, .0040, seg=18)
    v.valec(at(.027), at(.060), .0036, b, .0027, seg=16).valec(at(.059), at(.063), .0031, "Cerna", seg=16, hrana=.0006)
    v.valec(at(.062), at(.077), .0014, "Kov", seg=10).valec(at(.077), at(.083), .0014, "Kov", .0002, seg=10)
    v.valec(at(-.096), at(-.074), .0030, "Cerna", .0048, seg=16)
    for t in (-.090, -.084, -.078):
        v.valec(at(t), at(t + .0022), .0030 + (t + .096) * .085, "Cerna", seg=16, hrana=.0005)
    return v.had(krivka([at(-.094), at(-.112) + [-.008, -.008, -.018], at(-.13) + [-.03, -.02, -.07], at(-.12) + [-.06, -.02, -.15]]), .0024, b, 8)


def vodic(jm, s, b):
    o = j_(OSA_HROT); g = np.array(VECI["hrot"]["bod"]); return Vec(jm, s).had([g + o * .022, g - o * .02, g - o * .07 + [0, 0, -.006], g - o * .11 + [-.01, 0, -.035], g - o * .13 + [-.02, 0, -.09]], .0028, b, 8).valec(g + o * .022, g + o * .038, .0015, "Med", seg=8)
def multimetr():
    """Multimetr zblízka (bez značky): pouzdro, displej s číslicemi, volič se stupnicí, tlačítka a zdířky."""
    c = np.array(VECI["multimetr"]["bod"], float); v = Vec("Multimetr", "_l")
    d, p, q = RUKA["_l"]; vpravo = -np.sign(d @ np.cross(p, q))          # kudy je na čelním panelu „doprava“
    def k(x, y, z, sx, sy, sz, barva, hrana=.001): v.kvadr(c + [x, y, z], (sx, sy, sz), barva, hrana=hrana)
    k(0, 0, 0, .076, .030, .150, "Zluta", .009)
    for x in (-.0378, .0378):
        for z in np.linspace(-.04, .03, 6):
            k(x, 0, z, .003, .022, .006, "Cerna")
    k(0, .0135, 0, .064, .008, .136, "Cerna", .0035)
    k(0, .0178, .039, .056, .0022, .044, "Seda", .0008); k(0, .0190, .039, .049, .0016, .035, "Displej", .0005)
    # číslice 0.00 a jednotka, sedm segmentů
    def cislice(u, znak, h=.020, w=.0095, t=.0019):
        seg = {"a": (0, h / 2, w, t), "g": (0, 0, w, t), "d": (0, -h / 2, w, t), "f": (-w / 2, h / 4, t, h / 2), "b": (w / 2, h / 4, t, h / 2),
               "e": (-w / 2, -h / 4, t, h / 2), "c": (w / 2, -h / 4, t, h / 2)}
        for n in znak:
            du, dz, sx, sz = seg[n]; k(vpravo * (u + du), .0201, .037 + dz, sx, .0006, sz, "Cerna", 0)
    for u in (-.0145, .0005, .014):
        cislice(u, "abcdef")
    k(vpravo * -.0070, .0201, .0275, .0022, .0006, .0022, "Cerna", 0)
    # volič se stupnicí
    v.valec(c + [0, .0165, -.010], c + [0, .0200, -.010], .0205, "Cerna", seg=32, hrana=.0008)
    v.valec(c + [0, .0195, -.010], c + [0, .0265, -.010], .0168, "Seda", .0155, seg=32, hrana=.0016)
    k(0, .0272, -.010, .0062, .0028, .029, "Cerna", .0012); k(0, .0288, .0015, .0018, .0008, .0055, "Bila", 0)
    for i, a in enumerate(np.radians([-135, -90, -45, 0, 45, 90, 135])):
        k(vpravo * .0240 * math.sin(a), .0178, -.010 + .0240 * math.cos(a), .0034, .0008, .0034, "Zluta" if i == 2 else "Bila", 0)
    for u in (-.021, -.007, .007, .021):
        k(u, .0183, .0140, .0105, .0030, .0058, "Seda", .0012)
    for u, barva in ((-.020, "Cervena"), (0, "Seda"), (.020, "Cervena")):
        x = vpravo * u
        v.valec(c + [x, .0165, -.052], c + [x, .0212, -.052], .0068, barva, seg=20, hrana=.001)
        v.valec(c + [x, .0205, -.052], c + [x, .0214, -.052], .0031, "Cerna", seg=14)
        k(x, .0178, -.0405, .008, .0006, .0022, "Bila", 0)
    return v


def rozvadec():
    """Otevřená bytová rozvodnice na zeď. Počátek vzadu dole uprostřed, čelo k -Y (metry).
    Přívod zdola: L hnědá, N modrá, PE žlutozelená na svorkovnici PE. Hlavní vypínač -> proudový chránič -> hřebenová
    lišta a jističe; N za chráničem na svorkovnici N. Žlutozelená jen pro ochranný vodič. Bez nápisů a log."""
    v = Vec("Rozvadec")
    def k(x, y, z, sx, sy, sz, barva, hrana=.002): v.kvadr((x, y, z), (sx, sy, sz), barva, hrana=hrana)
    W, H, D = .40, .56, .11
    k(0, -.003, H / 2, W, .006, H, "Bila")
    for x in (-W / 2 + .006, W / 2 - .006):
        k(x, -D / 2, H / 2, .012, D, H, "Bila")
    for z in (.006, H - .006):
        k(0, -D / 2, z, W, D, .012, "Bila")
    # otevřená dvířka vlevo
    a = math.radians(112); e = np.array((math.cos(a), -math.sin(a), 0.0)); n = np.array((math.sin(a), math.cos(a), 0.0)); pant = np.array((-W / 2, -D, H / 2))
    v.kvadr(pant + e * W / 2, (W, .010, H), "Bila", (e, n, (0, 0, 1)), .003)
    v.kvadr(pant + e * (W - .035), (.022, .018, .060), "Seda", (e, n, (0, 0, 1)), .004)
    for z in (.385, .165, .105):
        k(0, -.012, z, .34, .012, .035 if z > .3 else .012, "Kov", .001)

    def modul(x, z, poly_, paka):
        w = .018 * poly_ - .0006
        k(x, -.042, z, w, .048, .086, "Bila", .002); k(x, -.072, z, w, .016, .046, "Bila", .0015)
        k(x, -.083, z + .004, w - .006, .009, .020, paka, .0015); k(x, -.0815, z - .014, .006, .002, .006, "Zelena" if paka == "Cerna" else "Seda", 0)
        for i in range(poly_):
            xx = x - .009 * (poly_ - 1) + .018 * i
            for zz in (z + .037, z - .037):
                v.valec((xx, -.064, zz), (xx, -.0675, zz), .0035, "Kov", seg=10); k(xx, -.0682, zz, .0048, .0008, .0009, "Cerna", 0)

    z = .385
    XS, XR = -.130, -.080                                                       # hlavní vypínač, chránič (L vlevo, N vpravo)
    modul(XS, z, 2, "Cervena"); modul(XR, z, 2, "Cerna")
    k(XR + .011, -.082, z + .030, .008, .006, .008, "Zluta", .001)               # testovací tlačítko chrániče
    jx = [-.035 + .0182 * i for i in range(6)]
    for x in jx:
        modul(x, z, 1, "Cerna")
    nz, pez = .165, .105
    k(-.07, -.028, nz, .150, .020, .016, "Modra"); k(.07, -.028, pez, .150, .020, .016, "Zelena")
    for x0, zz in ((-.07, nz), (.07, pez)):
        k(x0, -.040, zz, .140, .008, .009, "Med", .001)
        for i in range(8):
            v.valec((x0 - .06 + .017 * i, -.044, zz), (x0 - .06 + .017 * i, -.047, zz), .0032, "Kov", seg=8)

    def zaobli(body, r=.014):
        P = [np.array(b, float) for b in body]; out = [P[0]]
        for a, b, c in zip(P, P[1:], P[2:]):
            u, w_ = a - b, c - b; lu, lw = np.linalg.norm(u), np.linalg.norm(w_); rr = min(r, lu * .45, lw * .45)
            s0, s1 = b + u / lu * rr, b + w_ / lw * rr
            out += [(1 - t) ** 2 * s0 + 2 * (1 - t) * t * b + t * t * s1 for t in np.linspace(0, 1, 6)]
        return out + [P[-1]]

    def drat(barva, body, r=.0028):
        pts = zaobli(body)
        if barva != "PE":
            v.had(pts, r, barva, 7); return
        ujeto = 0.0                                                             # žlutozelená: střídání po 14 mm
        for a, b in zip(pts, pts[1:]):
            L = np.linalg.norm(b - a); kusu = max(1, int(L / .007) + 1)
            for i in range(kusu):
                p0, p1 = a + (b - a) * i / kusu, a + (b - a) * (i + 1) / kusu
                v.valec(p0, p1, r, "Zluta" if int((ujeto + L * (i + .5) / kusu) / .014) % 2 else "Zelena", seg=7)
            ujeto += L

    top, bot, Y = z + .037, z - .037, -.052
    # přívod zdola: L a N vlevo nahoru na hlavní vypínač, PE na svorkovnici PE
    drat("Hneda", [(-.170, Y, .012), (-.170, Y, .465), (XS - .009, Y, .465), (XS - .009, -.060, top)], .0034)
    drat("Modra", [(-.155, Y, .012), (-.155, Y, .452), (XS + .009, Y, .452), (XS + .009, -.060, top)], .0034)
    drat("PE", [(-.140, -.030, .012), (-.140, -.030, .075), (.02, -.030, .075), (.02, -.042, pez)], .0034)
    # vypínač -> chránič
    for dx, barva, hl in ((-.009, "Hneda", .0), (.009, "Modra", .014)):
        drat(barva, [(XS + dx, -.060, bot), (XS + dx, -.060, .325 - hl), (-.105 + dx, -.040, .325 - hl), (-.105 + dx, -.040, .470 - hl), (XR + dx, -.040, .470 - hl), (XR + dx, -.060, top)], .0032)
    # chránič -> hřebenová lišta (L) a svorkovnice N
    drat("Hneda", [(XR - .009, -.060, bot), (XR - .009, -.060, .318), (jx[0], -.060, .318), (jx[0], -.060, bot)], .0032)
    k((jx[0] + jx[-1]) / 2, -.062, bot - .006, jx[-1] - jx[0] + .010, .006, .007, "Med", .001)
    drat("Modra", [(XR + .009, -.060, bot), (XR + .009, -.050, .25), (-.130, -.050, .21), (-.130, -.046, nz)], .0032)
    # čtyři obvody (dva jističe jsou rezerva): L z jističe, N a PE ze svorkovnic, vývodkami dolů
    for i in range(4):
        xv = .075 + .030 * i; zh = .490 - .014 * i
        drat("Hneda", [(jx[i], -.060, top), (jx[i], -.050, zh), (xv + .008, -.050, zh), (xv + .008, -.040, .012)])
        drat("Modra", [(-.096 + .034 * i, -.046, nz), (-.096 + .034 * i, -.046, .200 + .012 * i), (xv, -.046, .200 + .012 * i), (xv, -.040, .012)])
        drat("PE", [(.044 + .017 * i, -.046, pez), (.044 + .017 * i, -.024, .070 - .008 * i), (xv - .008, -.024, .070 - .008 * i), (xv - .008, -.036, .012)])
        v.valec((xv, -.038, -.016), (xv, -.038, .014), .013, "Seda", seg=16, hrana=.002)
        v.valec((xv, -.038, -.050), (xv, -.038, -.014), .008, "Cerna", seg=12)
    v.valec((-.155, -.045, -.016), (-.155, -.045, .014), .019, "Seda", seg=18, hrana=.002)
    v.valec((-.155, -.045, -.060), (-.155, -.045, -.014), .012, "Cerna", seg=14)
    return v


def udelej():
    V = [hrot("Hrot_R", "_r", "Cervena"), hrot("Hrot_L", "_l", "Cerna"), vodic("Vodic_R", "_r", "Drevo"), vodic("Vodic_L", "_l", "Modra")]
    V.append(multimetr()); o = j_(OSA_SROUB); g = np.array(VECI["sroubovak"]["bod"]); V.append(Vec("Sroubovak", "_r").valec(g - o * .045, g + o * .050, .0145, "Tyrkys", .0135, hrana=.004, seg=8).valec(g + o * .046, g + o * .064, .0105, "Cerna", .007, hrana=.001).valec(g + o * .06, g + o * .195, .0032, "Kov", seg=8).valec(g + o * .195, g + o * .205, .0032, "Kov", .001, seg=8))
    g = np.array(VECI["kleste"]["bod"]); V.append(Vec("Kleste", "_r").valec(g + [-.013, .0, -.060], g + [-.006, 0, .062], .0075, "Cervena", hrana=.002).valec(g + [.016, .0, -.060], g + [.006, 0, .062], .0075, "Cervena", hrana=.002).valec(g + [0, -.007, .070], g + [0, .007, .070], .016, "Kov", hrana=.001).kvadr(g + [0, 0, .102], (.020, .010, .056), "Kov"))
    g = np.array(VECI["vrtacka"]["bod"]); z = g + [.03, 0, .083]; V.append(Vec("Vrtacka", "_r").valec(g + [-.004, 0, -.058], g + [.006, 0, .060], .0165, "Cerna", .018, hrana=.003).kvadr(g + [.010, 0, -.078], (.098, .062, .042), "Cerna", hrana=.006).kvadr(g + [.010, 0, -.054], (.080, .052, .012), "Tyrkys").valec(z + [-.082, 0, 0], z + [.060, 0, 0], .033, "Tyrkys", .031, hrana=.007, seg=18).valec(z + [.056, 0, 0], z + [.078, 0, 0], .027, "Cerna", .024).valec(z + [.076, 0, 0], z + [.118, 0, 0], .020, "Cerna", .013, hrana=.002).valec(z + [.116, 0, 0], z + [.205, 0, 0], .0035, "Kov", .003, seg=8).kvadr(g + [.026, 0, .030], (.012, .012, .026), "Cervena"))
    c = np.array(VECI["mobil"]["bod"]); V.append(Vec("Mobil", "_r").kvadr(c, (.072, .009, .152), "Cerna", hrana=.004).kvadr(c + [0, .0045, 0], (.066, .001, .144), "Obraz", hrana=0))
    c = np.array(VECI["tablet"]["bod"]); v = Vec("Tablet", "_l").kvadr(c, (.262, .012, .178), "Cerna", hrana=.005).kvadr(c + [0, .0063, 0], (.236, .0012, .154), "Obraz", hrana=0)
    for x0, y0, x1, y1 in ((-.09, .05, .09, .05), (-.09, .05, -.09, -.05), (-.09, -.05, .02, -.05), (.09, .05, .09, -.02), (-.03, .05, -.03, 0), (.03, .05, .03, -.05)): v.kvadr(c + [(x0 + x1) / 2, .0072, (y0 + y1) / 2], (abs(x1 - x0) + .003, .0008, abs(y1 - y0) + .003), "Bila", hrana=0)
    for x, y in ((-.03, 0), (.09, -.03), (.02, -.05)): v.kvadr(c + [x, .0076, y], (.018, .0008, .018), "Zluta", hrana=0)
    V.append(v); o = j_(OSA_BATERKA); g = np.array(VECI["baterka"]["bod"]); V.append(Vec("Baterka", "_r").valec(g - o * .075, g + o * .062, .0145, "Cerna", hrana=.003).valec(g + o * .060, g + o * .090, .016, "Cerna", .024).valec(g + o * .090, g + o * .108, .024, "Seda", hrana=.002).valec(g + o * .106, g + o * .1085, .0205, "Svetlo"))
    c = np.array(VECI["hrnek"]["bod"]); v = Vec("Hrnek", "_r").valec(c + [0, 0, -.052], c + [0, 0, .045], .036, "Tyrkys", .039, seg=22, hrana=.003).valec(c + [0, 0, .0452], c + [0, 0, .0456], .034, "Drevo", seg=22); V.append(v)
    g = np.array(VECI["hulka"]["bod"]); V.append(Vec("Hulka", "_r").valec(g + [0, 0, -.875], g + [0, 0, .035], .0095, "Drevo", .012).valec(g + [0, 0, .03], g + [0, 0, .065], .019, "Drevo", .016, hrana=.006).valec(g + [0, 0, -.90], g + [0, 0, -.87], .013, "Cerna"))
    g = np.array(VECI["kufrik"]["bod"]); c = g + [.185, 0, 0]; v = Vec("Kufrik", "_r").valec(g + [0, 0, -.062], g + [0, 0, .062], .012, "Cerna", hrana=.002).kvadr(c, (.235, .150, .400), "Tyrkys", hrana=.012).kvadr(c + [-.055, 0, 0], (.010, .154, .404), "Cerna")
    for z in (-.06, .06): v.valec(g + [0, 0, z], g + [.075, 0, z * 1.15], .009, "Cerna")
    for z in (-.12, .12): v.kvadr(c + [-.055, -.078, z], (.045, .008, .035), "Kov").kvadr(c + [-.055, .078, z], (.045, .008, .035), "Kov")
    V.append(v); o, a, b = osy(OSA_HROT); g = np.array(VECI["hrot"]["bod"]); V.append(Vec("Karta", "_r").kvadr(g + o * .022, (.054, .085, .0012), "Bila", (o, a, b), 0).kvadr(g + o * .034, (.012, .085, .0016), "Cervena", (o, a, b), 0))
    z = Vec("Zebrik"); y = -.37
    for x in (-.215, .215): z.kvadr((x, y, 1.90), (.026, .06, 3.80), "Kov", hrana=.004)
    for k in range(13): z.valec((-.21, y, .15 + .28 * k), (.21, y, .15 + .28 * k), .0145, "Kov", seg=10)
    V.append(z); V.append(rozvadec()); return [v.hotovo() for v in V]


if __name__ == "__main__":
    clean_scene(); D = os.path.join(OUT, "rekvizity"); os.makedirs(D, exist_ok=True); sc = bpy.context.scene; sc.unit_settings.system = "METRIC"; sc.unit_settings.scale_length = .01; tr = {}
    J = {"materialy": {"M_" + k: dict(barva=c, drsnost=r, kov=m) for k, (c, r, m) in BARVY.items()}, "modely": {}}
    for o in udelej():
        J["modely"][o.name] = dict(soubor=f"rekvizity/{o.name}.fbx", sloty=[m.name for m in o.data.materials], kost={"_r": "hand_r", "_l": "hand_l"}.get(RUCE[o.name[3:]]))
        o.data.transform(Matrix.Scale(100, 4)); tr[o.name] = sum(len(p.vertices) - 2 for p in o.data.polygons); export_fbx(os.path.join(D, o.name + ".fbx"), [o])
    json.dump(J, open(os.path.join(D, "rekvizity.json"), "w"), indent=1, ensure_ascii=False); print("HOTOVO", tr)
