"""Nářadí a věci do ruky k animacím. blender -b -P pomucky.py → ../rekvizity/SM_*.fbx (cm)
Každá věc je vymodelovaná v prostoru postavy tam, kde by v klidové póze byla v ruce. Připnutí: rodič = kost ruky, místní transformace = inverze klidové
transformace té kosti v prostoru postavy (v three.js skeleton.boneInverses). Pak sedí na všech postavách a ve všech animacích z VEC.
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
import bmesh
from klip import RUKA, VECI, lok, P0, IX, OSA_HROT, OSA_SROUB, OSA_BATERKA
BARVY = {"Cerna": ((.02, .02, .022), .55, 0), "Seda": ((.22, .23, .25), .5, 0), "Kov": ((.62, .64, .67), .28, 1), "Cervena": ((.62, .03, .03), .45, 0), "Zluta": ((.86, .55, .02), .45, 0), "Tyrkys": ((.0, .42, .46), .45, 0), "Bila": ((.85, .85, .83), .5, 0),
         "Displej": ((.38, .52, .34), .25, 0), "Obraz": ((.03, .16, .30), .15, 0), "Drevo": ((.30, .15, .06), .6, 0), "Med": ((.72, .30, .12), .35, 1), "Modra": ((.03, .12, .55), .45, 0), "Svetlo": ((1., .95, .75), .2, 0)}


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
def hrot(jm, s, b):
    o = j_(OSA_HROT); g = np.array(VECI["hrot"]["bod"]); v = Vec(jm, s); return v.valec(g - o * .075, g + o * .022, .0055, b, hrana=.001).valec(g + o * .016, g + o * .020, .0085, b).valec(g + o * .022, g + o * .055, .0035, b).valec(g + o * .055, g + o * .083, .0013, "Kov", .0005, seg=8).had([g - o * .075, g - o * .11 + [-.01, -.01, -.02], g - o * .13 + [-.03, -.02, -.07], g - o * .12 + [-.06, -.02, -.15]], .0024, b, 6)
def vodic(jm, s, b):
    o = j_(OSA_HROT); g = np.array(VECI["hrot"]["bod"]); return Vec(jm, s).had([g + o * .022, g - o * .02, g - o * .07 + [0, 0, -.006], g - o * .11 + [-.01, 0, -.035], g - o * .13 + [-.02, 0, -.09]], .0028, b, 8).valec(g + o * .022, g + o * .038, .0015, "Med", seg=8)
def udelej():
    V = [hrot("Hrot_R", "_r", "Cervena"), hrot("Hrot_L", "_l", "Cerna"), vodic("Vodic_R", "_r", "Drevo"), vodic("Vodic_L", "_l", "Modra")]
    c = np.array(VECI["multimetr"]["bod"]); v = Vec("Multimetr", "_l").kvadr(c, (.076, .030, .150), "Zluta", hrana=.007).kvadr(c + [0, .0135, 0], (.062, .008, .134), "Cerna").kvadr(c + [0, .018, .040], (.050, .003, .036), "Displej", hrana=.001).valec(c + [0, .015, -.008], c + [0, .023, -.008], .017, "Seda", hrana=.002).kvadr(c + [0, .024, -.008], (.005, .003, .026), "Bila", hrana=0)
    for x in (-.018, 0, .018): v.valec(c + [x, .014, -.052], c + [x, .020, -.052], .0055, "Cervena" if x else "Seda", seg=10)
    V.append(v); o = j_(OSA_SROUB); g = np.array(VECI["sroubovak"]["bod"]); V.append(Vec("Sroubovak", "_r").valec(g - o * .045, g + o * .050, .0145, "Tyrkys", .0135, hrana=.004, seg=8).valec(g + o * .046, g + o * .064, .0105, "Cerna", .007, hrana=.001).valec(g + o * .06, g + o * .195, .0032, "Kov", seg=8).valec(g + o * .195, g + o * .205, .0032, "Kov", .001, seg=8))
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
    V.append(z); return [v.hotovo() for v in V]


if __name__ == "__main__":
    clean_scene(); D = os.path.join(OUT, "rekvizity"); os.makedirs(D, exist_ok=True); sc = bpy.context.scene; sc.unit_settings.system = "METRIC"; sc.unit_settings.scale_length = .01; tr = {}
    J = {"materialy": {"M_" + k: dict(barva=c, drsnost=r, kov=m) for k, (c, r, m) in BARVY.items()}, "modely": {}}
    for o in udelej():
        J["modely"][o.name] = dict(soubor=f"rekvizity/{o.name}.fbx", sloty=[m.name for m in o.data.materials], kost={"_r": "hand_r", "_l": "hand_l"}.get(RUCE[o.name[3:]]))
        o.data.transform(Matrix.Scale(100, 4)); tr[o.name] = sum(len(p.vertices) - 2 for p in o.data.polygons); export_fbx(os.path.join(D, o.name + ".fbx"), [o])
    json.dump(J, open(os.path.join(D, "rekvizity.json"), "w"), indent=1, ensure_ascii=False); print("HOTOVO", tr)
