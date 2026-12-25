"""Doplňky k postavám (přilba, opasek s nářadím, reflexní vesta, batoh, sluchátka…), vše vlastní geometrie."""
import math
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from lib import weights, set_weights, transfer_weights
from textury import palette_uv


class Kit:
    """Sbírá díly; každý má barvy z palety a váhu na jednu kost, nebo váhy převzaté z oblečení."""
    def __init__(self, bones, surf, body_all, skin):
        self.bones, self.surf, self.parts, self.skin = bones, surf, [], skin
        self.prints, self.over, self.over_obj = [], [], []
        self.W = weights(surf, bones)
        bm = bmesh.new(); bm.from_mesh(surf.data); bmesh.ops.triangulate(bm, faces=bm.faces)
        self.bvh = BVHTree.FromBMesh(bm); bm.free()
        self.co = np.array([v.co for v in surf.data.vertices])
        t = [bones.index(b) for b in ("pelvis", "spine_01", "spine_02", "spine_03", "clavicle_l", "clavicle_r")]
        self.torso = self.W[:, t].sum(1) > .6
        self.trup = self.torso | ((self.W[:, t + [bones.index("thigh_l"), bones.index("thigh_r")]].sum(1) > .6) & (self.co[:, 2] > .80))
        W = weights(body_all, bones); hc = np.array([v.co for v in body_all.data.vertices])
        self.head = hc[W[:, bones.index("head")] > .6]

    def lic(self, bm):
        """Otočí stěny lícem ven. Hry kreslí jen líc, obrácený díl by byl vidět zevnitř. Otevřené pásky se řídí nejbližším povrchem těla nebo oblečení."""
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); bm.normal_update(); zb = set(bm.faces)
        while zb:
            q = [zb.pop()]; ost = []
            while q:
                f = q.pop(); ost.append(f)
                for e in f.edges:
                    for g in e.link_faces:
                        if g in zb: zb.discard(g); q.append(g)
            if not any(len(e.link_faces) == 1 for f in ost for e in f.edges):
                m = ost[0].verts[0].co.copy(); ob = sum((f.verts[0].co - m).dot((f.verts[i].co - m).cross(f.verts[i + 1].co - m)) for f in ost for i in range(1, len(f.verts) - 1))
                if ob < 0: bmesh.ops.reverse_faces(bm, faces=ost)                  # recalc se u dílů s velkým víkem občas splete
                continue
            s = 0
            for f in ost:
                c = f.calc_center_median(); n = min((b.find_nearest(c) for b in (self.bvh, self._skin_bvh())), key=lambda t: t[3] if t[3] is not None else 9)[1]
                if n is not None: s += f.normal.dot(n) * f.calc_area()
            if s < 0: bmesh.ops.reverse_faces(bm, faces=ost)

    def add(self, bm, color, bone=None, name="dil", uvs=None):
        self.lic(bm); me = bpy.data.meshes.new(name); bm.normal_update(); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
        uv = me.uv_layers.new(name="UVMap")
        for p in me.polygons:
            c = color(p) if callable(color) else color
            u = palette_uv(c)
            for l in p.loop_indices:
                uv.data[l].uv = u
        if bone:
            for b in self.bones:
                o.vertex_groups.new(name=b)
            pairs = bone if isinstance(bone, (list, tuple)) else [(bone, 1.)]
            for b, w in pairs:
                o.vertex_groups[b].add(list(range(len(me.vertices))), w, "REPLACE")
        else:
            transfer_weights(self.surf, o, self.bones)
        self.parts.append(o); return o

    # ---- tvary
    def box(self, size, loc, color, bone, bevel=.006, rot=None, seg=2, name="dil"):
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.)
        bmesh.ops.scale(bm, vec=size, verts=bm.verts)
        if bevel:
            bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(bevel, min(size) * .45), segments=seg, profile=.6, affect="EDGES")
        M = Matrix.Translation(loc) @ (rot if rot is not None else Matrix())
        bm.transform(M); return self.add(bm, color, bone, name)

    def cyl(self, r, h, loc, color, bone, rot=None, r2=None, seg=16, bevel=.002, name="dil"):
        bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h)
        if bevel:
            e = [e for e in bm.edges if abs(abs(e.verts[0].co.z) - h / 2) < 1e-6 and abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-6]
            bmesh.ops.bevel(bm, geom=e, offset=bevel, segments=2, affect="EDGES", profile=.5)
        bm.transform(Matrix.Translation(loc) @ (rot if rot is not None else Matrix())); return self.add(bm, color, bone, name)

    def sphere(self, r, loc, color, bone, scale=(1, 1, 1), seg=20, rings=12, name="dil"):
        bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r)
        bmesh.ops.scale(bm, vec=scale, verts=bm.verts)
        bm.transform(Matrix.Translation(loc)); return self.add(bm, color, bone, name)

    def grid(self, P, color, bone=None, closed_u=False, thick=0., name="dil", flip=False):
        """Plocha z mřížky bodů P[v][u]; thick přidá tloušťku dovnitř."""
        bm = bmesh.new(); V = [[bm.verts.new(p) for p in row] for row in P]
        nu = len(P[0])
        for j in range(len(P) - 1):
            for i in range(nu if closed_u else nu - 1):
                f = (V[j][i], V[j][(i + 1) % nu], V[j + 1][(i + 1) % nu], V[j + 1][i])
                bm.faces.new(f[::-1] if flip else f)
        bm.normal_update()
        if thick:
            bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=thick)
        return self.add(bm, color, bone, name)

    # ---- povrch trupu
    def ring(self, z, n=48, band=.03, out=.004, smooth=3):
        """Obvod trupu ve výšce z: poloměr podle nejvzdálenějších vrcholů oblečení."""
        s = self.trup & (np.abs(self.co[:, 2] - z) < band); p = self.co[s]
        c = np.array([0., (p[:, 1].min() + p[:, 1].max()) / 2]); r = np.zeros(n)
        a = np.arctan2(p[:, 1] - c[1], p[:, 0]); d = np.hypot(p[:, 0], p[:, 1] - c[1])
        for i in range(n):
            t = i / n * 2 * math.pi; dd = np.abs((a - t + math.pi) % (2 * math.pi) - math.pi)
            q = dd < 2.2 * math.pi / n
            r[i] = d[q].max() if q.any() else 0
        bad = r == 0
        if bad.any():
            r[bad] = np.interp(np.nonzero(bad)[0], np.nonzero(~bad)[0], r[~bad])
        for _ in range(smooth):
            r = np.maximum(r, (np.roll(r, 1) + r + np.roll(r, -1)) / 3)
        t = np.arange(n) / n * 2 * math.pi; r = r + out
        return np.c_[np.cos(t) * r, np.sin(t) * r + c[1], np.full(n, z)]

    def hit(self, x, z, side=-1, out=.004):
        """Bod na povrchu oblečení: side -1 = hruď (dopředu, -Y), +1 = záda."""
        loc, nrm, _, _ = self.bvh.ray_cast(Vector((x, side * 1., z)), Vector((0, -side, 0)))
        if loc is None:
            return None
        return Vector((loc.x, loc.y + side * out, loc.z))

    def top(self, x, y, out=.004):
        loc, _, _, _ = self.bvh.ray_cast(Vector((x, y, 1.62)), Vector((0, 0, -1)))
        return None if loc is None else Vector((loc.x, loc.y, loc.z + out))

    def strap(self, pts, width, color, thick=.004, normal_from=None, name="popruh", bone=None):
        """Popruh podél bodů, šířka ve směru X (přes rameno) nebo podle normal_from."""
        P = []
        for p in pts:
            P.append([(p.x - width / 2, p.y, p.z), (p.x, p.y, p.z), (p.x + width / 2, p.y, p.z)])
        # přitáhnout okraje k povrchu
        Q = []
        for row in P:
            rr = []
            for q in row:
                loc, n, _, dist = self.bvh.find_nearest(Vector(q))
                rr.append(loc + n * thick * 1.6 if loc is not None else Vector(q))
            Q.append(rr)
        return self.grid(Q, color, bone, thick=-thick, name=name)

    def decal(self, key, x, z, w, side=-1, out=.0022):
        """Potisk z atlasu T_Potisky promítnutý na hruď (side=-1) nebo záda (+1); x, z = střed, w = šířka v metrech."""
        from textury import POTISKY
        from skorapka import Skorapka
        u0, v0, u1, v1 = POTISKY[key]; h = w * (v1 - v0) / (u1 - u0); zdroj = self.over_obj[-1] if self.over_obj else self.surf; bv = self.over[-1] if self.over_obj else self.bvh; m = .02

        def kde(P, n):                                          # jen vnější vrstva otočená k pohledu
            c = P.mean(1); ok = (n[:, 1] * side > .1) & (np.abs(c[:, 0] - x) < w / 2 + m) & (np.abs(c[:, 2] - z) < h / 2 + m)
            for i in np.nonzero(ok)[0]:
                q = bv.ray_cast(Vector((c[i, 0], side, c[i, 2])), Vector((0, -side, 0)))[0]; ok[i] = q is not None and abs(q.y - c[i, 1]) < .003
            return ok
        S = Skorapka.z_objektu(zdroj, self.bones, kde)
        for f in (lambda P: P[:, 0] - x + w / 2, lambda P: x + w / 2 - P[:, 0], lambda P: P[:, 2] - z + h / 2, lambda P: z + h / 2 - P[:, 2]): S.rozdel(f, True)
        V = S.V + S.N * out; s = (S.V[:, 0] - x) / w + .5; s = s if side < 0 else 1 - s; t = (S.V[:, 2] - z) / h + .5; U = np.c_[u0 + (u1 - u0) * s, v0 + (v1 - v0) * t]
        me = bpy.data.meshes.new("potisk"); me.from_pydata([tuple(v) for v in V], [], [tuple(int(i) for i in f) for f in S.F]); me.update(); o = bpy.data.objects.new("potisk", me); bpy.context.collection.objects.link(o)
        uv = me.uv_layers.new(name="UVMap")
        for p in me.polygons:
            for l in p.loop_indices: uv.data[l].uv = U[me.loops[l].vertex_index]
        set_weights(o, S.W, self.bones); self.prints.append(o); return o

    def cover(self, o):
        """Přidá díl (např. vestu) mezi povrchy, na které se promítají potisky a popruhy."""
        bm = bmesh.new(); bm.from_mesh(o.data); self.over.append(BVHTree.FromBMesh(bm)); self.over_obj.append(o); bm.free()

    # ---- hotové doplňky
    def helmet(self, color="zluta", stripe=None, lift=.0, lamp=False, ears=False):
        h = self.head; top = h[:, 2].max(); zb = top - .066 + lift
        s = h[h[:, 2] > zb - .02]; cx = 0.; cy = (s[:, 1].min() + s[:, 1].max()) / 2
        rx = (s[:, 0].max() - s[:, 0].min()) / 2 + .013; ry = (s[:, 1].max() - s[:, 1].min()) / 2 + .013; H = top - zb + .024
        n = 48; rows = []
        for j in range(13):
            f = j / 12 * math.pi / 2; k = math.cos(f) ** .78; zz = zb + H * math.sin(f) ** .92
            row = []
            for i in range(n):
                t = i / n * 2 * math.pi
                ridge = 0.007 * math.exp(-(math.cos(t) * k * rx / .028) ** 2) * (1 if f > .25 else f / .25) * (1 - .0 * f)
                row.append((math.cos(t) * rx * k, cy + math.sin(t) * ry * k, zz + ridge * math.sin(f) ** .5))
            rows.append(row)
        self.grid(rows, color, "head", closed_u=True, thick=-.004, name="prilba")
        # krempa: dopředu delší kšilt
        br = []
        for j, (o, dz) in enumerate(((-.004, .004), (.006, .001), (.012, -.004), (.014, -.008))):
            row = []
            for i in range(n):
                t = i / n * 2 * math.pi; fr = max(0, -math.sin(t)) ** 3
                e = o * (1 + 1.7 * fr) if o > 0 else o
                row.append((math.cos(t) * (rx + e), cy + math.sin(t) * (ry + e), zb + dz - .006 * fr * max(j - 1, 0) / 2))
            br.append(row)
        self.grid(br, color, "head", closed_u=True, thick=.0035, name="krempa", flip=False)
        if stripe:
            sr = [[(p[0] * 1.012, cy + (p[1] - cy) * 1.012, p[2]) for p in rows[j]] for j in (2, 3)]
            self.grid(sr, stripe, "head", closed_u=True, name="pruh")
        # podbradní pásek
        zc = h[:, 2].min(); pts = []
        jaw = h[(h[:, 2] < zb - .05)]
        for i in range(17):
            a = i / 16 * math.pi; x = math.cos(a) * (rx - .012); z = zb - math.sin(a) ** .55 * (zb - (top - .232)); y = cy - .01 - .055 * math.sin(a)
            pts.append(Vector((x, y, z)))
        skinb = self._skin_bvh(); P = []
        for p in pts:
            loc, nn, _, _ = skinb.find_nearest(p); q = loc + nn * .004
            P.append([(q.x, q.y - .006, q.z), (q.x, q.y + .006, q.z)])
        self.grid(P, "cerna", "head", thick=-.002, name="pasek")
        if lamp:
            fr = min(p[1] for p in rows[2]); zz = rows[3][0][2]
            self.box((.05, .026, .034), (0, fr - .012, zz), "cerna", "head", .008); self.cyl(.0135, .012, (0, fr - .028, zz), "svit_zluta", "head", rot=Matrix.Rotation(math.pi / 2, 4, "X"))
            self.grid([[(p[0] * 1.02, cy + (p[1] - cy) * 1.02, p[2]) for p in rows[2]], [(p[0] * 1.022, cy + (p[1] - cy) * 1.022, p[2]) for p in rows[3]]], "cerna", "head", closed_u=True)
        if ears:
            for sx in (-1, 1):
                self.sphere(.036, (sx * (rx + .006), cy + .006, zb - .045), "cervena" if ears is True else ears, "head", (.6, 1, 1.25))
                self.box((.008, .016, .08), (sx * (rx + .012), cy + .006, zb + .005), "antracit", "head", .003)
        self.helmet_z = zb
        return zb

    def _skin_bvh(self):
        bm = bmesh.new(); bm.from_mesh(self.skin.data); b = BVHTree.FromBMesh(bm); bm.free(); return b

    def headset(self, color="cerna", accent="tyrkys", mic=True):
        h = self.head; top = h[:, 2].max(); ez = top - .118; s = h[np.abs(h[:, 2] - ez) < .02]
        rx = s[:, 0].max() + .010; cy = (s[:, 1].min() + s[:, 1].max()) / 2 + .012
        P = []; R = top - ez + .022
        for i in range(25):
            a = i / 24 * math.pi; x = math.cos(a) * (rx + .012); z = ez + math.sin(a) ** .8 * R
            P.append([(x, cy - .012, z), (x, cy + .012, z)])
        self.grid(P, color, "head", thick=.006, name="oblouk")
        for sx in (-1, 1):
            r = Matrix.Rotation(math.pi / 2, 4, "Y")
            self.cyl(.036, .026, (sx * (rx + .012), cy, ez), color, "head", rot=r, bevel=.008, seg=24)
            self.cyl(.026, .006, (sx * (rx + .027), cy, ez), accent, "head", rot=r, bevel=.002, seg=24)
        if mic:
            a = Vector((rx + .014, cy - .03, ez - .012)); b = Vector((.035, h[:, 1].min() - .012, top - .195))
            P = []
            for i in range(9):
                t = i / 8; p = a.lerp(b, t); p.x += math.sin(t * math.pi) * .022
                P.append([(p.x, p.y, p.z + .0025), (p.x + .003, p.y - .003, p.z), (p.x, p.y, p.z - .0025)])
            self.grid(P, color, "head", thick=.002); self.sphere(.009, b, "guma", "head", (1.3, 1, 1))

    def cap(self, color="modra", visor=None, backwards=False, badge=None, band=None):
        h = self.head; top = h[:, 2].max(); zb = top - .078; s = h[h[:, 2] > zb - .015]
        cy = (s[:, 1].min() + s[:, 1].max()) / 2; rx = (s[:, 0].max() - s[:, 0].min()) / 2 + .012; ry = (s[:, 1].max() - s[:, 1].min()) / 2 + .012; H = top - zb + .018
        n = 40; rows = [[(math.cos(i / n * 2 * math.pi) * rx * math.cos(f) ** .72, cy + math.sin(i / n * 2 * math.pi) * ry * math.cos(f) ** .72, zb + H * math.sin(f)) for i in range(n)]
                        for f in [j / 10 * math.pi / 2 for j in range(11)]]
        self.grid(rows, color, "head", closed_u=True, thick=-.003, name="ksiltovka"); self.sphere(.008, (0, cy, zb + H), color, "head", (1, 1, .6))
        sd = 1 if backwards else -1; V = []
        for j in range(6):
            row = []
            for i in range(17):
                a = math.radians(-62 + 124 * i / 16); e = j / 5 * .068 * math.cos(a) ** .6
                row.append((math.sin(a) * (rx - .001), cy + sd * (math.cos(a) * (ry - .001) + e), zb + .006 - .020 * (j / 5) ** 1.5 - .012 * (math.sin(a) ** 2)))
            V.append(row)
        self.grid(V, visor or color, "head", thick=.003, name="ksilt", flip=not backwards)
        if band: self.grid([[(p[0] * 1.012, cy + (p[1] - cy) * 1.012, zb + z) for p in rows[0]] for z in (.012, .017)], band, "head", closed_u=True, name="pasek")
        if badge: self.cyl(.013, .006, (0, cy - ry * .965, zb + .040), badge, "head", rot=Matrix.Rotation(math.radians(76), 4, "X"), seg=8, bevel=.002)
        self.helmet_z = zb

    def belt(self, z, color="kuze", h=.042, tools=True, pouch="kuze_tmava", side=1, out=.006, buckle=None):
        lo = self.ring(z - h / 2, out=out); hi = self.ring(z + h / 2, out=out); r = np.maximum(np.hypot(lo[:, 0], lo[:, 1]), np.hypot(hi[:, 0], hi[:, 1]))
        self.grid([[tuple(p) for p in lo], [tuple((np.array(p) + np.array(q)) / 2 + [0, 0, 0]) for p, q in zip(lo, hi)], [tuple(p) for p in hi]], color, "pelvis", closed_u=True, thick=-.005, name="opasek")
        mid = (lo + hi) / 2; n = len(mid)
        fr = mid[int(n * .75)]
        if buckle: self.cyl(.034, .012, (fr[0], fr[1] - .006, z), "antracit", "pelvis", rot=Matrix.Rotation(math.pi / 2, 4, "X"), seg=6, bevel=.003); self.cyl(.026, .006, (fr[0], fr[1] - .012, z), "mosaz", "pelvis", rot=Matrix.Rotation(math.pi / 2, 4, "X"), seg=6, bevel=.002)
        else: self.box((.05, .010, .046), (fr[0], fr[1] - .004, z), "ocel", "pelvis", .003); self.box((.032, .012, .026), (fr[0], fr[1] - .006, z), color, "pelvis", .002)

        def at(deg):
            i = int((deg % 360) / 360 * n) % n; p = mid[i]; a = math.atan2(p[1] - mid[:, 1].mean(), p[0]); return Vector(p), Matrix.Rotation(a - math.pi / 2, 4, "Z")
        if tools:
            s = side
            p, R = at(180 if s > 0 else 0)                                    # kapsa s nářadím na boku
            hip = [("pelvis", .8), ("thigh_r" if s > 0 else "thigh_l", .2)]
            o = R @ Vector((0, .026, 0)); self.box((.13, .045, .17), p + o + Vector((0, 0, -.085)), pouch, hip, .012, R); self.box((.12, .012, .05), p + R @ Vector((0, .050, 0)) + Vector((0, 0, -.045)), color, hip, .005, R)
            for k, (c, ln) in enumerate((("cervena", .075), ("zluta", .085), ("modra", .07), ("oranzova", .08))):   # šroubováky
                q = p + R @ Vector((-.045 + k * .03, .026, 0)) + Vector((0, 0, .008 + ln / 2)); self.cyl(.0095, ln, q, c, hip, r2=.0078, seg=10, bevel=.002); self.cyl(.0102, .012, q + Vector((0, 0, -ln * .2)), "cerna", hip, seg=10, bevel=.001)
            p, R = at(0 if s > 0 else 180); hip = [("pelvis", .8), ("thigh_l" if s > 0 else "thigh_r", .2)]    # multimetr
            o = R @ Vector((0, .024, 0)); c0 = p + o + Vector((0, 0, -.075))
            self.box((.082, .036, .150), c0, "zluta", hip, .010, R); self.box((.070, .008, .134), c0 + R @ Vector((0, .017, 0)), "antracit", hip, .006, R)
            self.box((.056, .006, .034), c0 + R @ Vector((0, .0215, 0)) + Vector((0, 0, .040)), "displej", hip, .002, R)
            self.cyl(.018, .008, c0 + R @ Vector((0, .023, 0)) + Vector((0, 0, -.010)), "cerna", hip, rot=R @ Matrix.Rotation(math.pi / 2, 4, "X"), seg=18); self.box((.004, .004, .026), c0 + R @ Vector((0, .028, 0)) + Vector((0, 0, -.010)), "bila", hip, .001, R)
            for kx, c in ((-.02, "cervena"), (.02, "cerna")):
                self.cyl(.005, .008, c0 + R @ Vector((kx, .023, 0)) + Vector((0, 0, -.052)), c, hip, rot=R @ Matrix.Rotation(math.pi / 2, 4, "X"), seg=10, bevel=.001)
            p, R = at(212 if s > 0 else -32)                                   # kleště v pouzdru
            hip = [("pelvis", 1.)]; q = p + R @ Vector((0, .016, 0)); self.box((.055, .026, .10), q + Vector((0, 0, -.05)), pouch, hip, .008, R)
            for kx in (-.011, .011):
                self.box((.013, .014, .085), q + R @ Vector((kx, 0, 0)) + Vector((0, 0, .035)), "cervena", hip, .006, R @ Matrix.Rotation(kx * 9, 4, "Y"))
            p, R = at(120 if s > 0 else 60); q = p + R @ Vector((0, .022, 0)); self.cyl(.032, .024, q + Vector((0, 0, -.035)), "cerna", [("pelvis", 1.)], rot=R @ Matrix.Rotation(math.pi / 2, 4, "X"), seg=24, bevel=.003)
            self.cyl(.013, .026, q + Vector((0, 0, -.035)), "seda", [("pelvis", 1.)], rot=R @ Matrix.Rotation(math.pi / 2, 4, "X"), seg=16, bevel=.001)

    def backpack(self, color="antracit", accent="tyrkys", size=(.30, .15, .42), z=1.26):
        """z = střed batohu."""
        ys = [self.hit(x, zz, 1, 0) for x in (-.1, 0, .1) for zz in (z - .12, z, z + .12)]; y = max(p.y for p in ys if p) + .004
        w, d, h = size; b = [("spine_03", .75), ("spine_02", .25)]
        self.box((w, d, h), (0, y + d / 2, z), color, b, .045, seg=4, name="batoh"); self.box((w * .78, .05, h * .42), (0, y + d + .008, z - h * .2), color, b, .02, seg=3)
        self.box((w * .80, .008, .010), (0, y + d + .030, z - h * .035), accent, b, .003); self.box((w * .5, .02, .012), (0, y + d * .55, z + h / 2 + .012), color, b, .005)
        self.box((w * .7, .006, .012), (0, y + d + .002, z + h * .28), accent, b, .002)
        for sx in (-1, 1):
            self.box((.03, d * .7, h * .5), (sx * (w / 2 + .010), y + d * .5, z - h * .15), "cerna", b, .012)
            pts = []; x = sx * .105
            for zz in np.linspace(z - h * .38, z + .13, 9):
                p = self.hit(x + sx * .03 * max(0, (z - zz) / h), zz, -1, .004)
                if p: pts.append(p)
            pf = pts[-1]; pb = self.hit(x, z + h * .30, 1, .004)
            for t in np.linspace(.12, .88, 8):
                yy = pf.y + (pb.y - pf.y) * t; q = self.top(x, yy, .004)
                if q: pts.append(q)
            pts.append(pb)
            self.strap(pts, .045, "cerna", .006); 
            if len(pts) > 4:
                q = pts[4]; self.box((.05, .012, .018), (q.x, q.y - .006, q.z), accent, b, .003)

    def lanyard(self, color="tyrkys", z_card=1.18, card="bila"):
        for sx in (-1, 1):
            pts = [self.hit(sx * (.012 + .058 * t ** .8), z_card + .05 + (1.475 - z_card - .05) * t, -1, .003) for t in np.linspace(0, 1, 12)]
            self.strap([p for p in pts if p], .012, color, .002)
        p = self.hit(0, z_card, -1, .006); b = [("spine_02", .5), ("spine_03", .5)]
        self.box((.060, .005, .088), (0, p.y - .002, z_card), card, b, .002, seg=1); self.box((.050, .002, .016), (0, p.y - .005, z_card + .028), color, b, 0)
        self.box((.022, .002, .028), (-.013, p.y - .005, z_card - .004), "seda", b, 0); self.box((.018, .008, .012), (0, p.y - .002, z_card + .050), "ocel", b, .002)
        for k in range(3):
            self.box((.020, .002, .0035), (.013, p.y - .005, z_card + .006 - k * .010), "antracit", b, 0)

    def santa(self, color="cervena", fur="bila"):
        """Vánoční čepice: huňatý lem, ohnutý kužel a bambule."""
        h = self.head; top = h[:, 2].max(); zb = top - .072; s = h[h[:, 2] > zb - .015]; cy = (s[:, 1].min() + s[:, 1].max()) / 2 + .004; rx = (s[:, 0].max() - s[:, 0].min()) / 2 + .012; ry = (s[:, 1].max() - s[:, 1].min()) / 2 + .012
        rng = np.random.default_rng(3); n = 44; P = []
        for j in range(12):                                            # lem = nerovný prstenec
            a = j / 12 * 2 * math.pi; row = []
            for i in range(n):
                t = i / n * 2 * math.pi; b = .017 + .0022 * rng.random(); e = b * math.cos(a) * .75; row.append((math.cos(t) * (rx + e), cy + math.sin(t) * (ry + e), zb + .012 + b * 1.15 * math.sin(a) + .010 * math.sin(t)))
            P.append(row)
        P.append(P[0]); self.grid(P, fur, "head", closed_u=True, name="lem", flip=True)
        C = [Vector((0, cy, zb + .01)), Vector((0, cy + .004, zb + .075)), Vector((-.012, cy + .018, zb + .125)), Vector((-.045, cy + .040, zb + .158)), Vector((-.092, cy + .062, zb + .150)), Vector((-.128, cy + .075, zb + .108)), Vector((-.142, cy + .080, zb + .055))]
        R = [1.0, .93, .74, .53, .36, .23, .13]; rows = []; m = 24
        def cr(a, t):
            i = min(int(t * (len(a) - 1)), len(a) - 2); u = t * (len(a) - 1) - i; p = [a[max(i - 1, 0)], a[i], a[i + 1], a[min(i + 2, len(a) - 1)]]
            return (p[1] * 2 + (p[2] - p[0]) * u + (p[0] * 2 - p[1] * 5 + p[2] * 4 - p[3]) * u ** 2 + (p[1] * 3 - p[0] - p[2] * 3 + p[3]) * u ** 3) * .5
        for j in range(m + 1):
            t = j / m; c = cr(C, t); dd = (cr(C, min(t + .02, 1)) - cr(C, max(t - .02, 0))).normalized(); q = Vector((0, 0, 1)).rotation_difference(dd).to_matrix(); r = cr(R, t); w = 1 + .025 * math.sin(j * 1.9)
            rows.append([c + q @ Vector((math.cos(i / n * 2 * math.pi) * rx * r * w, math.sin(i / n * 2 * math.pi) * ry * r * w, 0)) for i in range(n)])
        self.grid(rows, color, "head", closed_u=True, name="cepice")
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=3, radius=.030)
        for v in bm.verts: v.co *= 1 + .07 * (rng.random() - .5)
        bm.transform(Matrix.Translation(C[-1] + Vector((-.003, .002, -.020)))); self.add(bm, fur, "head", "bambule"); self.helmet_z = zb
