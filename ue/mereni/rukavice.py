"""Pracovní rukavice zblízka se špetkovým úchopem měřicího hrotu (Blender jako modul bpy).

Ruka se staví z vlastní kostry prstů kolem osy hrotu, takže úchop sedí: ukazovák shora, palec ze strany, prostředník zespodu.
ruka(spicka, smer, prava, predlokti) vrátí seznam objektů; spicka = hrot kovové špičky, smer = od ruky ke špičce (metry)."""
import math
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

# klouby v souřadnicích hrotu: x ke špičce, y ven od palce, z nahoru; počátek v místě úchopu (68 mm za špičkou)
ZAPESTI = (-.160, .046, .004)
PRSTY = dict(  # kořen, cíl bříška, délky článků, poloměry (kořen -> špička), kam se ohýbá kloub
    ukazovak=((-.072, .024, .032), (.000, .000, .0165), (.044, .028, .023), (.0135, .0118, .0105, .0098), (0, .2, 1)),
    prostrednik=((-.080, .045, .020), (-.004, .006, -.0170), (.048, .031, .023), (.0137, .0118, .0106, .0098), (.2, .9, .4)),
    prstenik=((-.090, .063, .002), (-.040, .024, -.036), (.043, .029, .022), (.0128, .0112, .0100, .0093), (.3, 1, .1)),
    malik=((-.104, .075, -.018), (-.064, .036, -.045), (.034, .023, .020), (.0118, .0103, .0093, .0088), (.3, 1, -.1)),
    palec=((-.112, .000, -.012), (-.008, -.0165, -.001), (.046, .036, .028), (.0185, .0145, .0124, .0110), (-.1, -1, .1)),
)


def mat(n, barva, drsnost, hrube=0, sila=0.0, kov=0.0, skvrny=0.0):
    m = bpy.data.materials.get(n)
    if m:
        return m
    m = bpy.data.materials.new(n); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    lin = [((int(barva[i:i + 2], 16) / 255 + .055) / 1.055) ** 2.4 for i in (1, 3, 5)]
    b.inputs["Base Color"].default_value = (*lin, 1); b.inputs["Roughness"].default_value = drsnost
    b.inputs["Metallic"].default_value = kov
    b.inputs["Specular IOR Level"].default_value = .3
    tc = nt.nodes.new("ShaderNodeTexCoord")
    if hrube:                                    # vazba látky nebo zrno kůže
        v = nt.nodes.new("ShaderNodeTexVoronoi"); v.inputs["Scale"].default_value = hrube
        bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = sila; bump.inputs["Distance"].default_value = .0008
        nt.links.new(tc.outputs["Object"], v.inputs["Vector"]); nt.links.new(v.outputs["Distance"], bump.inputs["Height"])
        nt.links.new(bump.outputs[0], b.inputs["Normal"])
        if n == "r_latka":
            wv = nt.nodes.new("ShaderNodeTexWave"); wv.inputs["Scale"].default_value = 105; wv.inputs["Distortion"].default_value = 1.5
            wv.bands_direction = "DIAGONAL"
            b2 = nt.nodes.new("ShaderNodeBump"); b2.inputs["Strength"].default_value = .8; b2.inputs["Distance"].default_value = .0006
            nt.links.new(tc.outputs["Object"], wv.inputs["Vector"]); nt.links.new(wv.outputs["Fac"], b2.inputs["Height"])
            nt.links.new(bump.outputs[0], b2.inputs["Normal"]); nt.links.new(b2.outputs[0], b.inputs["Normal"])
    if skvrny:                                   # obnošení: nerovnoměrný odstín
        no = nt.nodes.new("ShaderNodeTexNoise"); no.inputs["Scale"].default_value = 55; no.inputs["Detail"].default_value = 8
        cr = nt.nodes.new("ShaderNodeValToRGB"); e = cr.color_ramp.elements
        e[0].position, e[0].color = .32, (*[c * (1 - skvrny) for c in lin], 1)
        e[1].position, e[1].color = .72, (*[min(c * (1 + 1.6 * skvrny), 1) for c in lin], 1)
        nt.links.new(tc.outputs["Object"], no.inputs["Vector"]); nt.links.new(no.outputs["Fac"], cr.inputs[0])
        nt.links.new(cr.outputs[0], b.inputs["Base Color"])
    return m


def fabrik(koren, cil, delky, ohyb):
    """Kloubový řetěz od kořene k cíli, vyklenutý směrem `ohyb`."""
    koren, cil, o = np.array(koren, float), np.array(cil, float), np.array(ohyb, float)
    o /= np.linalg.norm(o)
    L = sum(delky)
    P = [koren]
    s = 0
    for d in delky:
        s += d
        t = s / L
        P.append(koren + (cil - koren) * t + o * math.sin(math.pi * min(t, .97)) * .03)
    for _ in range(60):
        P[-1] = cil.copy()
        for i in range(len(delky) - 1, -1, -1):
            v = P[i] - P[i + 1]; P[i] = P[i + 1] + v / np.linalg.norm(v) * delky[i]
        P[0] = koren.copy()
        for i, d in enumerate(delky):
            v = P[i + 1] - P[i]; P[i + 1] = P[i] + v / np.linalg.norm(v) * d
    return P


def kapsle(bm, a, b, ra, rb, seg=20):
    a, b = Vector(a), Vector(b)
    for c, r in ((a, ra), (b, rb)):
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r, matrix=Matrix.Translation(c))
    d = b - a
    if d.length > 1e-5:
        M = Matrix.Translation((a + b) / 2) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=ra, radius2=rb, depth=d.length, matrix=M)


def objekt(bm, n, m):
    me = bpy.data.meshes.new(n); bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new(n, me); bpy.context.scene.collection.objects.link(o)
    me.materials.append(m)
    return o


def pouzij(o, *mody):
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
    for typ, kw in mody:
        md = o.modifiers.new("m", typ)
        for k, v in kw.items():
            setattr(md, k, v)
        bpy.ops.object.modifier_apply(modifier=md.name)


def krivka(body, r, m, n="c"):
    cu = bpy.data.curves.new(n, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = r; cu.bevel_resolution = 2; cu.use_fill_caps = True
    s = cu.splines.new("POLY"); s.points.add(len(body) - 1)
    for p, q in zip(s.points, body):
        p.co = (*q, 1)
    o = bpy.data.objects.new(n, cu); bpy.context.scene.collection.objects.link(o); cu.materials.append(m)
    return o


def zaplata(glove, bvh, test, tl, m, n):
    """Našitý díl: plochy rukavice splňující test(bod, normála) vystoupí o `tl`."""
    bm = bmesh.new(); bm.from_mesh(glove.data); bm.normal_update()
    pryc = [f for f in bm.faces if not test(f.calc_center_median(), f.normal)]
    bmesh.ops.delete(bm, geom=pryc, context="FACES")
    if not bm.faces:
        bm.free(); return None
    for _ in range(6):                           # vyhladit zubatý okraj
        kraj = [v for v in bm.verts if v.is_boundary]
        nove = {}
        for v in kraj:
            s = [e.other_vert(v).co for e in v.link_edges if e.is_boundary]
            if len(s) == 2:
                nove[v] = v.co * .5 + (s[0] + s[1]) * .25
        for v, c in nove.items():
            v.co = c
    for v in bm.verts:                           # zpět na povrch, ať díl nikde neodstává
        q, no, _, _ = bvh.find_nearest(v.co)
        v.co = q + no * .0001
    bm.normal_update()
    nit = mat("r_nit", "#6c675e", .7)                     # prošití těsně uvnitř okraje dílu
    for e in [e for e in bm.edges if e.is_boundary][::2]:
        a, b = (v.co + v.normal * (tl + .0002) for v in e.verts)
        f = e.link_faces[0].calc_center_median() + e.link_faces[0].normal * (tl + .0002)
        d = f - (a + b) / 2
        if d.length > 1e-5:
            d = d.normalized() * .0016
            krivka([a + d, a.lerp(b, .7) + d], .00028, nit, "steh")
    o = objekt(bm, n, m)
    pouzij(o, ("SOLIDIFY", dict(thickness=tl, offset=1.0)), ("BEVEL", dict(width=tl * .45, segments=2, limit_method="ANGLE")))
    return o


def steh(bvh, body, r, m, nad=.0006):
    """Přerušované prošití přitisknuté k povrchu rukavice."""
    jemne = []
    for a, b in zip(body, body[1:]):
        for t in np.linspace(0, 1, max(2, int((b - a).length / .0012)), endpoint=False):
            p = a.lerp(b, t)
            q, no, _, _ = bvh.find_nearest(p)
            jemne.append(q + no * nad)
    for i in range(0, len(jemne) - 3, 4):
        krivka(jemne[i:i + 3], r, m, "steh")


def ruka(spicka, smer, prava, predlokti, natoc=0.0, meritko=1.0, sklon=0.0):
    pred = set(bpy.data.objects)
    X = Vector(smer).normalized()
    Z = Vector((0, 0, 1)); Z = (Z - X * Z.dot(X)).normalized()
    Y = Z.cross(X)
    zrc = -1.0 if prava else 1.0
    G = Vector(spicka) - X * .068
    a = math.radians(natoc)                                            # natočení ruky kolem hrotu (hřbet od diváka)
    Y, Z = Y * math.cos(a) - Z * zrc * math.sin(a), Z * math.cos(a) + Y * zrc * math.sin(a)
    b = math.radians(sklon)                                            # zápěstí níž než osa: zadní část hrotu vede nad rukou

    def W(p):
        x, y, z = (float(c) for c in p)
        x, z = x * math.cos(b) - z * math.sin(b), z * math.cos(b) + x * math.sin(b)
        return G + (X * x + Y * y * zrc + Z * z) * meritko
    zap = W(ZAPESTI)
    ret = {n: [W(q) for q in fabrik(k, c, d, o)] for n, (k, c, d, r, o) in PRSTY.items()}
    latka = mat("r_latka", "#44423f", .82, 900, .6, skvrny=.34)
    kuze = mat("r_kuze", "#34302d", .44, 520, .7, skvrny=.55)
    guma = mat("r_guma", "#2b2c30", .42, 500, .2)
    nit = mat("r_nit", "#6c675e", .7)
    oranz = mat("r_oranz", "#c65a17", .6, 1500, .4)
    bunda = mat("r_bunda", "#1a2334", .8, 700, .4, skvrny=.25)

    bm = bmesh.new()
    for n, P in ret.items():
        r = PRSTY[n][3]
        for i in range(3):
            kapsle(bm, P[i], P[i + 1], r[i], r[i + 1])
    koreny = [ret[n][0] for n in ("ukazovak", "prostrednik", "prstenik", "malik")]
    for k, rr in zip(koreny, (.0150, .0155, .0145, .0132)):
        kapsle(bm, zap, k, .025, rr)
    for a, b in zip(koreny, koreny[1:]):
        kapsle(bm, a, b, .0145, .0140)
        kapsle(bm, a.lerp(zap, .45), b.lerp(zap, .45), .019, .019)
    kapsle(bm, zap, ret["palec"][0], .027, .019)
    kapsle(bm, ret["palec"][1], koreny[0], .0115, .0115)              # blána mezi palcem a ukazovákem
    kapsle(bm, ret["palec"][0], koreny[0].lerp(zap, .4), .017, .015)
    smer_p = Vector(predlokti).normalized()
    kapsle(bm, zap, zap + smer_p * .035, .031, .030)
    g = objekt(bm, "rukavice", latka)
    pouzij(g, ("REMESH", dict(mode="VOXEL", voxel_size=.0017)), ("SMOOTH", dict(factor=.6, iterations=6)))
    bvh = BVHTree.FromPolygons([v.co.copy() for v in g.data.vertices], [list(p.vertices) for p in g.data.polygons])
    stred_dlane = (zap + sum(koreny, Vector()) / 4) / 2

    # hřbet ruky (od dlaně ven) = normála roviny dlaně
    n_hrbet = (koreny[0] - zap).cross(koreny[3] - zap).normalized()
    if n_hrbet.dot(ret["ukazovak"][1] - ret["ukazovak"][3]) < 0 and n_hrbet.dot(Z) < 0:
        n_hrbet = -n_hrbet
    if n_hrbet.dot(Z) < 0:
        n_hrbet = -n_hrbet

    def u_useku(p, a, b):
        d = b - a
        t = max(0, min(1, (p - a).dot(d) / d.length_squared))
        return (p - a - d * t).length, t

    def spicky(p, no):
        return any(u_useku(p, P[2].lerp(P[3], .15), P[3] + (P[3] - P[2]) * .6)[0] < PRSTY[n][3][3] * 1.12 for n, P in ret.items())

    def dlan(p, no):
        return no.dot(n_hrbet) < -.45 and (p - stred_dlane).length < .042

    def klouby(p, no):
        return no.dot(n_hrbet) > .35 and any((p - k).length < .0155 for k in koreny)

    def clanky(p, no):
        return no.dot(n_hrbet) > .5 and any(u_useku(p, ret[n][1], ret[n][2])[0] < .016 and .18 < u_useku(p, ret[n][1], ret[n][2])[1] < .82
                                             for n in ("ukazovak", "prostrednik", "prstenik", "malik"))
    def hrbet(p, no):
        return no.dot(n_hrbet) > .55 and (p - zap.lerp(sum(koreny, Vector()) / 4, .50)).length < .030 * meritko
    zaplata(g, bvh, hrbet, .0014, kuze, "hrbet")
    zaplata(g, bvh, spicky, .0009, kuze, "spicky")
    zaplata(g, bvh, dlan, .0011, kuze, "dlan")
    zaplata(g, bvh, klouby, .0021, guma, "klouby")
    zaplata(g, bvh, clanky, .0016, guma, "clanky")
    # prošití po bocích prstů
    for n, P in ret.items():
        r = PRSTY[n][3]
        osa = (P[3] - P[0]).normalized()
        bok = osa.cross(n_hrbet).normalized()
        for s in (-1, 1):
            steh(bvh, [P[i] + bok * s * r[i] * 1.02 + n_hrbet * r[i] * .25 for i in range(4)], .00035, nit)
    for off in (-.012, .010):
        steh(bvh, [zap.lerp(k, .35) + n_hrbet * .03 + Z * off * .2 for k in koreny], .00035, nit)

    # manžeta, pásek se suchým zipem a rukáv
    def prstenec(t0, t1, r0, r1, m, n, sq=.82, zvln=0.0):
        a = smer_p.orthogonal().normalized(); b = smer_p.cross(a)
        if abs(b.dot(n_hrbet)) < abs(a.dot(n_hrbet)):
            a, b = b, -a
        bm = bmesh.new(); seg, rad = 72, 24 if zvln else 6
        V = []
        rnd = np.random.default_rng(3)
        f1, f2 = rnd.uniform(0, 6.3, 2)
        for i in range(rad + 1):
            t = i / rad; s = t0 + (t1 - t0) * t; r = r0 + (r1 - r0) * t
            rada = []
            for j in range(seg):
                u = 2 * math.pi * j / seg
                k = 1 + zvln * (math.sin(t * 17 + 2 * math.sin(u + f1)) * .6 + math.sin(t * 31 + u * 3 + f2) * .4)
                rada.append(bm.verts.new(zap + smer_p * s + (a * math.cos(u) + b * math.sin(u) * sq) * r * k))
            V.append(rada)
        for i in range(rad):
            for j in range(seg):
                bm.faces.new((V[i][j], V[i][(j + 1) % seg], V[i + 1][(j + 1) % seg], V[i + 1][j]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        o = objekt(bm, n, m)
        pouzij(o, ("SOLIDIFY", dict(thickness=.0022, offset=0.0)), ("BEVEL", dict(width=.0009, segments=2, limit_method="ANGLE")))
        return o, a, b
    prstenec(.008, .068, .0325, .0335, latka, "manzeta")
    _, a, b = prstenec(.026, .052, .0352, .0356, kuze, "pasek")
    vrch = b if b.dot(n_hrbet) > 0 else -b
    for s, m, n in ((.039, oranz, "poutko"),):
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
        M = Matrix.Translation(zap + smer_p * s + vrch * .0312) @ Matrix((smer_p, vrch.cross(smer_p), vrch)).transposed().to_4x4() @ Matrix.Diagonal((.016, .022, .004, 1))
        bm.transform(M)
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=.0016, segments=3, affect="EDGES")
        objekt(bm, n, m)
    for s in (.0285, .0495, .010, .064):
        rr = .0368 if .02 < s < .06 else .0338
        kruh = [zap + smer_p * s + (a * math.cos(u) + b * math.sin(u) * .82) * rr for u in np.linspace(0, 2 * math.pi, 180)]
        for i in range(0, 176, 4):
            krivka(kruh[i:i + 3], .00035, nit, "steh")
    prstenec(.058, .34, .037, .054, bunda, "rukav", .9, .055)
    prstenec(.056, .074, .0385, .0395, bunda, "lem", .84)
    return [o for o in bpy.data.objects if o not in pred]
