"""Robot VOLT-3: celý z vlastních dílů, každý díl patří jedné kosti společné kostry."""
from lib import *
from doplnky import Kit
import textury as T


def postav(S, master, bones, slot, TEX):
    T.write_palette(TEX); T.write_prints(TEX)
    k = Kit.__new__(Kit); k.bones, k.parts, k.prints, k.over = bones, [], [], []
    J = {b["name"]: Vector([r[3] for r in b["matrix"][:3]]) for b in master}; Lb = {b["name"]: b["length"] for b in master}
    D = {b["name"]: Vector([r[1] for r in b["matrix"][:3]]) for b in master}
    W, O, C, G, K = "robot_bila", "robot_oranz", "kloub", "guma", "cerna"

    def seg(a, b, prof, color, bone, n=24, ex=1., ey=1.):
        """Rotační díl mezi body a→b; prof = [(t, poloměr)], ex/ey zploštění."""
        ax = (b - a); q = Vector((0, 0, 1)).rotation_difference(ax.normalized()).to_matrix(); L = ax.length; rows = []
        for t, r in prof:
            rows.append([a + q @ Vector((math.cos(i / n * 2 * math.pi) * r * ex, math.sin(i / n * 2 * math.pi) * r * ey, t * L)) for i in range(n)])
        bm = bmesh.new(); V = [[bm.verts.new(p) for p in r] for r in rows]
        for j in range(len(V) - 1):
            for i in range(n): bm.faces.new((V[j][i], V[j][(i + 1) % n], V[j + 1][(i + 1) % n], V[j + 1][i]))
        bm.faces.new(V[0][::-1]); bm.faces.new(V[-1]); return k.add(bm, color, bone)

    def kapsle(t0, t1, r0, r1, e=.07):
        s = [(math.sin(x), 1 - math.cos(x)) for x in np.linspace(math.pi / 2, .25, 5)]
        lo = [(t0 + e * (1 - math.cos(math.pi / 2 - x)) * 0 + e * (1 - math.sin(math.pi / 2 - x * 0) + 0) * 0 + e * (1 - c), r0 * (.62 + .38 * c)) for x, c in zip(range(5), np.linspace(0, 1, 5))]
        hi = [(t1 - e * (1 - c), r1 * (.62 + .38 * c)) for c in np.linspace(1, 0, 5)]
        return lo + [((t0 + t1) / 2, (r0 + r1) / 2 * 1.04)] + hi

    # trup
    p = J["pelvis"]; hy = (J["thigh_l"].y + J["thigh_r"].y) / 2; hz = J["thigh_l"].z
    k.box((.23, .15, .12), (0, hy, hz + .03), C, "pelvis", .035, seg=4); k.box((.17, .03, .10), (0, hy - .083, hz + .03), W, "pelvis", .014, seg=3); k.box((.17, .03, .10), (0, hy + .083, hz + .03), W, "pelvis", .014, seg=3)
    k.box((.06, .012, .03), (0, hy - .102, hz + .04), O, "pelvis", .005)
    z0 = hz + .09; z1 = J["spine_03"].z + .02; cy = hy + .008
    for i in range(5):
        z = z0 + (z1 - z0) * (i + .5) / 5; b = "spine_01" if i < 2 else "spine_02"; r = .088 + .006 * i
        k.cyl(r, (z1 - z0) / 5 * .86, (0, cy, z), C if i % 2 else "antracit", b, seg=28, bevel=.006)
    ct = J["clavicle_l"].z; ch = ct - z1 + .06; cz = z1 + ch / 2 - .005; ry = cy - .01
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.)
    for v in bm.verts:
        up = v.co.z > 0; v.co = Vector((v.co.x * (.335 if up else .245), v.co.y * (.205 if up else .185), v.co.z * ch))
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=.05, segments=5, profile=.55, affect="EDGES"); bm.transform(Matrix.Translation((0, ry, cz))); k.add(bm, W, "spine_03")
    fy = ry - .1
    k.box((.19, .014, .035), (0, fy - .002, cz + ch * .30), O, "spine_03", .006); k.cyl(.047, .02, (0, fy - .001, cz + .012), "antracit", "spine_03", rot=Matrix.Rotation(math.pi / 2, 4, "X"), seg=32, bevel=.005)
    k.cyl(.036, .012, (0, fy - .008, cz + .012), "svit_tyrkys", "spine_03", rot=Matrix.Rotation(math.pi / 2, 4, "X"), seg=32, bevel=.003)
    for i in range(3): k.box((.09, .01, .007), (0, fy + .006, cz - ch * .24 - i * .015), "antracit", "spine_03", .002)
    k.box((.22, .08, .25), (0, ry + .125, cz + .01), "antracit", "spine_03", .025, seg=4); k.box((.15, .02, .12), (0, ry + .168, cz + .04), O, "spine_03", .008)
    for i in range(4): k.box((.13, .012, .008), (0, ry + .166, cz - .045 - i * .016), G, "spine_03", .002)
    for sx in (-1, 1): k.cyl(.016, .2, (sx * .085, ry + .165, cz + .02), "ocel", "spine_03", seg=16, bevel=.004)
    # krk a hlava
    seg(J["neck_01"] - Vector((0, 0, .05)), J["head"] + Vector((0, 0, .03)), [(0, .052), (.2, .052), (.22, .044), (.4, .044), (.42, .052), (.6, .052), (.62, .044), (.8, .044), (.82, .052), (1, .052)], C, "neck_01")
    h = J["head"] + Vector((0, .012, .092)); hl0 = len(k.parts); k.box((.185, .20, .215), h, W, "head", .07, seg=6, name="hlava")
    k.box((.150, .05, .098), h + Vector((0, -.083, .014)), "sklo", "head", .024, seg=4)
    for sx in (-1, 1):
        k.cyl(.0165, .008, h + Vector((sx * .034, -.108, .018)), "svit_tyrkys", "head", rot=Matrix.Rotation(math.pi / 2, 4, "X"), seg=24, bevel=.002)
        k.cyl(.037, .026, h + Vector((sx * .099, .008, .005)), O, "head", rot=Matrix.Rotation(math.pi / 2, 4, "Y"), seg=28, bevel=.006); k.cyl(.02, .034, h + Vector((sx * .099, .008, .005)), "antracit", "head", rot=Matrix.Rotation(math.pi / 2, 4, "Y"), seg=20, bevel=.004)
    for i in range(9): k.box((.0062, .006, .0055), h + Vector(((i - 4) * .0068, -.110, -.022 + .010 * ((i - 4) / 4) ** 2)), "svit_tyrkys", "head", .0015, Matrix.Rotation(-(i - 4) * .12, 4, "Y"))
    k.cyl(.004, .085, h + Vector((-.099, .008, .072)), "ocel", "head", seg=10, bevel=.001); k.sphere(.009, h + Vector((-.099, .008, .118)), "svit_cervena", "head")
    k.box((.03, .15, .018), h + Vector((0, .01, .106)), O, "head", .007, seg=3)
    for o in k.parts[hl0:]: o.data.transform(Matrix.Translation(h) @ Matrix.Scale(1.14, 4) @ Matrix.Translation(-h))      # větší hlava, milejší výraz
    # končetiny
    for s, sx in (("_l", 1), ("_r", -1)):
        a, e, w = J["upperarm" + s], J["lowerarm" + s], J["hand" + s]; hk = J["middle_01" + s]
        k.sphere(.062, a, C, "clavicle" + s, seg=24, rings=16); seg(J["clavicle" + s] + Vector((sx * .03, .02, -.01)), a, [(0, .04), (1, .035)], C, "clavicle" + s, n=16)
        o = (a - Vector((0, ry, a.z))).normalized(); k.sphere(.078, a + Vector((sx * .008, 0, .012)), W, "upperarm" + s, (1, 1, .92), seg=28, rings=18)
        seg(a, e, kapsle(.30, .86, .050, .045), W, "upperarm" + s); seg(a, e, [(.60, .0505), (.61, .052), (.68, .0515), (.69, .050)], O, "upperarm" + s); seg(a, e, [(.1, .03), (1., .03)], C, "upperarm" + s, n=16)
        ax = (e - a).cross(w - e).normalized(); rr = Vector((0, 0, 1)).rotation_difference(ax).to_matrix().to_4x4(); k.cyl(.042, .078, e, C, "lowerarm" + s, rot=rr, seg=26, bevel=.006); k.cyl(.026, .086, e, O, "lowerarm" + s, rot=rr, seg=22, bevel=.004)
        seg(e, w, kapsle(.17, .90, .048, .041), W, "lowerarm" + s); seg(e, w, [(.72, .045), (.73, .0475), (.80, .046), (.81, .044)], O, "lowerarm" + s); seg(e, w, [(0, .028), (1, .028)], C, "lowerarm" + s, n=16)
        # dlaň: osy podle prstů
        x = (J["index_01" + s] - J["pinky_01" + s]).normalized(); y = (hk - w).normalized(); z = x.cross(y).normalized(); x = y.cross(z); R = Matrix((x, y, z)).transposed().to_4x4(); m = (J["index_01" + s] + J["pinky_01" + s]) / 2
        pl = (m - w).length; k.box((.086, pl * .92, .034), w + (m - w) * .52, "antracit", "hand" + s, .012, R, seg=3); k.box((.066, pl * .6, .012), w + (m - w) * .52 + z * .019 * (1 if z.z > 0 else -1), W, "hand" + s, .005, R)
        for f in ("index", "middle", "ring", "pinky", "thumb"):
            r = .0115 if f != "thumb" else .013
            for i in (1, 2, 3):
                b = f"{f}_0{i}{s}"; q0 = J[b]; q1 = J[f"{f}_0{i+1}{s}"] if i < 3 else q0 + (q0 - J[f"{f}_02{s}"]).normalized() * Lb[b] * .85
                k.sphere(r * 1.02, q0, C, b, seg=12, rings=8); seg(q0, q1, [(.08, r * .8), (.18, r), (.8, r * .94), (.92, r * .75)], K if i < 3 else G, b, n=12)
        # nohy
        a, e, w = J["thigh" + s], J["calf" + s], J["foot" + s]; bl = J["ball" + s]
        k.sphere(.068, a, C, "thigh" + s, seg=24, rings=16); seg(a, e, kapsle(.13, .88, .083, .064, .05), W, "thigh" + s, n=28); seg(a, e, [(.70, .0700), (.705, .0725), (.755, .0715), (.76, .069)], O, "thigh" + s, n=28); seg(a, e, [(.1, .038), (1, .038)], C, "thigh" + s, n=16)
        k.cyl(.052, .108, e, C, "calf" + s, rot=Matrix.Rotation(math.pi / 2, 4, "Y"), seg=28, bevel=.007); k.cyl(.032, .116, e, O, "calf" + s, rot=Matrix.Rotation(math.pi / 2, 4, "Y"), seg=24, bevel=.004); k.box((.066, .03, .085), e + Vector((0, -.052, .002)), W, "calf" + s, .013, seg=3)
        seg(e, w, kapsle(.13, .87, .066, .053, .05), W, "calf" + s, n=28, ey=1.08); seg(e, w, [(0, .034), (1, .034)], C, "calf" + s, n=16); d = w - e; k.box((.04, .016, .15), e + d * .42 + Vector((0, -.068, 0)), "antracit", "calf" + s, .006, Vector((0, 0, -1)).rotation_difference(d.normalized()).to_matrix().to_4x4())
        k.sphere(.043, w, C, "foot" + s, seg=20, rings=12); hz_ = w.z + .012
        k.box((.104, .175, hz_ - .018), (w.x, w.y - .028, .018 + (hz_ - .018) / 2), W, "foot" + s, .026, seg=4); k.box((.108, .18, .02), (w.x, w.y - .028, .010), G, "foot" + s, .006)
        k.box((.100, .098, .048), (bl.x, bl.y - .036, .018 + .024), O, "ball" + s, .02, seg=4); k.box((.104, .102, .02), (bl.x, bl.y - .036, .010), G, "ball" + s, .006)
    for p in k.parts: p.data.materials.clear()
    slot(join(k.parts, "robot"), "M_Doplnky", "T_Doplnky_BC.png", None, .5, 0, None, "T_Doplnky_ORM.png", "T_Doplnky_E.png")
