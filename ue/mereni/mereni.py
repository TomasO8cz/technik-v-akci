"""python3 mereni.py out.png [vzorky sirka]: záběr měření zblízka (Ohmův zákon: napětí na rezistoru) v Blenderu (Cycles).

Ruce jsou z hotové postavy (postavy/postavy/SK_Energetik.fbx, rukavice) a pózu skládá postavy/zdroj/klip.py.
Zapojení: baterie 9 V -> rezistor 470 Ω na svorkovnici; multimetr paralelně k rezistoru, volič V⎓, černá v COM,
červená ve VΩ, červený hrot na svorce s plusem. Červený a černý vodič, žlutozelená se nepoužívá."""
import sys, os, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "postavy", "zdroj"))
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix
import klip as KL
sys.path.insert(0, HERE)
import rukavice as R

POSTAVA = os.path.join(HERE, "..", "postavy", "postavy", "SK_Energetik.fbx")
STUL = .90
PLUS, MINUS = Vector((-.032, -.40, STUL + .034)), Vector((.032, -.40, STUL + .034))   # plus je v obraze vpravo


def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return (*[x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c], 1)


def mat(n, barva, drsnost=.5, kov=0.0, sviti=0.0, pruhl=0.0):
    m = bpy.data.materials.get(n)
    if m:
        return m
    m = bpy.data.materials.new(n); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = lin(barva)
    b.inputs["Roughness"].default_value = drsnost
    b.inputs["Metallic"].default_value = kov
    b.inputs["Transmission Weight"].default_value = pruhl
    if sviti:
        b.inputs["Emission Color"].default_value = lin(barva); b.inputs["Emission Strength"].default_value = sviti
    return m


def hrubost(m, meritko, sila):
    """Jemná struktura povrchu (guma, látka, lak)."""
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord"); n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = meritko
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = sila; bump.inputs["Distance"].default_value = .002
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"]); nt.links.new(n.outputs["Fac"], bump.inputs["Height"]); nt.links.new(bump.outputs[0], b.inputs["Normal"])
    return m


def drevo(n, tmava, svetla):
    m = mat(n, svetla, .42)
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (2.0, 38.0, 20.0)
    no = nt.nodes.new("ShaderNodeTexNoise"); no.inputs["Scale"].default_value = 1.6; no.inputs["Detail"].default_value = 9; no.inputs["Distortion"].default_value = 1.1
    cr = nt.nodes.new("ShaderNodeValToRGB"); e = cr.color_ramp.elements
    e[0].position, e[0].color = .38, lin(tmava); e[1].position, e[1].color = .68, lin(svetla)
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = .5; bump.inputs["Distance"].default_value = .002
    nt.links.new(tc.outputs["Object"], mp.inputs[0]); nt.links.new(mp.outputs[0], no.inputs["Vector"])
    nt.links.new(no.outputs["Fac"], cr.inputs[0]); nt.links.new(cr.outputs[0], b.inputs["Base Color"])
    nt.links.new(no.outputs["Fac"], bump.inputs["Height"]); nt.links.new(bump.outputs[0], b.inputs["Normal"])
    return m


def obj(me, name, m, rodic=None):
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    if m:
        me.materials.append(m)
    if rodic:
        o.parent = rodic
    return o


def kvadr(stred, rozm, m, hrana=.003, rodic=None, rot=(0, 0, 0)):
    b = bmesh.new(); bmesh.ops.create_cube(b, size=1)
    bmesh.ops.scale(b, verts=b.verts, vec=rozm)
    if hrana:
        bmesh.ops.bevel(b, geom=b.edges[:], offset=min(hrana, min(rozm) * .49), segments=3, affect="EDGES", profile=.55)
    for f in b.faces:
        f.smooth = True
    me = bpy.data.meshes.new("k"); b.to_mesh(me); b.free()
    o = obj(me, "k", m, rodic); o.location = stred; o.rotation_euler = rot
    return o


def valec(a, b_, r, m, r2=None, seg=28, hrana=.0008, rodic=None):
    a, b_ = Vector(a), Vector(b_); d = b_ - a
    b = bmesh.new()
    bmesh.ops.create_cone(b, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=d.length)
    if hrana:
        bmesh.ops.bevel(b, geom=[e for e in b.edges if len(e.link_faces) == 2 and e.calc_face_angle() > 1], offset=hrana, segments=2, affect="EDGES")
    for f in b.faces:
        f.smooth = True
    me = bpy.data.meshes.new("v"); b.to_mesh(me); b.free()
    o = obj(me, "v", m, rodic); o.location = (a + b_) / 2; o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    return o


def kabel(body, r, m):
    cu = bpy.data.curves.new("c", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = r; cu.bevel_resolution = 4; cu.use_fill_caps = True
    s = cu.splines.new("BEZIER"); s.bezier_points.add(len(body) - 1)
    for p, q in zip(s.bezier_points, body):
        p.co = q; p.handle_left_type = p.handle_right_type = "AUTO"
    return obj(cu, "c", m)


def napis(text, poloha, vyska, m, rodic=None, rot=(0, 0, 0), zarovnat="CENTER", tucne=True):
    cu = bpy.data.curves.new("t", "FONT"); cu.body = text; cu.size = vyska; cu.align_x = zarovnat; cu.align_y = "CENTER"
    cu.offset = vyska * .012 if tucne else 0
    o = obj(cu, "t", m, rodic); o.location = poloha; o.rotation_euler = rot
    return o


# ---------------------------------------------------------------- multimetr (osy: x doprava, y nahoru po přístroji, z k divákovi)
def multimetr():
    g = bpy.data.objects.new("multimetr", None); bpy.context.scene.collection.objects.link(g)
    obal = hrubost(mat("obal", "#f2a900", .45), 500, .15); celo = hrubost(mat("celo", "#25272b", .42), 900, .1)
    seda = mat("tlac", "#777d86", .35); bila = mat("potisk", "#e8e8e8", .5); cerna = mat("cerna", "#0c0c0d", .35)
    kvadr((0, 0, 0), (.094, .186, .040), obal, .014, g)
    kvadr((0, 0, .0185), (.078, .168, .008), celo, .006, g)
    kvadr((0, .046, .0228), (.064, .046, .002), cerna, .003, g)
    kvadr((0, .046, .0240), (.056, .037, .0012), mat("lcd", "#a9c79a", .18, sviti=.55), .001, g)
    tm = mat("lcdtext", "#10180f", .6)
    napis("9.00", (-.003, .044, .0248), .0205, tm, g)
    napis("V", (.022, .040, .0248), .009, tm, g)
    napis("DC  AUTO", (-.011, .060, .0248), .0045, tm, g)
    # volič
    cx, cy = 0, -.022
    valec((cx, cy, .022), (cx, cy, .032), .0205, mat("volic", "#3a3d43", .35), hrana=.0015, rodic=g)
    u = math.radians(130)
    kvadr((cx, cy, .0345), (.009, .036, .006), seda, .002, g, (0, 0, u - math.pi / 2))
    kvadr((cx + .0125 * math.cos(u), cy + .0125 * math.sin(u), .0378), (.0022, .009, .001), bila, 0, g, (0, 0, u - math.pi / 2))
    for t, s in ((180, "OFF"), (130, "V⎓"), (90, "V~"), (50, "Ω"), (0, "A")):
        a = math.radians(t)
        napis(s, (cx + .0300 * math.cos(a), cy + .0285 * math.sin(a), .0229), .0068, mat("zl", "#ffcf3f", .5) if s == "V⎓" else bila, g)
    for x, s in ((-.022, "HOLD"), (0, "RANGE"), (.022, "Hz")):
        kvadr((x, .012, .0235), (.016, .008, .004), seda, .0018, g)
        napis(s, (x, .012, .0258), .0032, cerna, g)
    zd = {}
    for x, s, barva in ((-.024, "10A", "#8d1a14"), (0, "COM", "#141414"), (.024, "VΩ", "#c4201a")):
        valec((x, -.066, .021), (x, -.066, .0265), .0075, mat("zd" + s, barva, .35), hrana=.001, rodic=g)
        valec((x, -.066, .0262), (x, -.066, .027), .0032, cerna, hrana=0, rodic=g)
        napis(s, (x, -.0525, .023), .0055, bila, g)
        zd[s] = Vector((x, -.066, .027))
    return g, zd


def hrot(spicka, smer, barva, do):
    """Měřicí hrot se špičkou v bodě spicka, smer = osa od ruky ke špičce, kabel vede body do."""
    o = Vector(smer).normalized(); p = lambda d: Vector(spicka) - o * d
    kov = mat("kov", "#d8dbe0", .18, 1.0); b = hrubost(mat("hrot" + barva, barva, .32), 900, .08)
    valec(p(0), p(.004), .0001, kov, .0011, hrana=0)
    valec(p(.004), p(.022), .0011, kov, hrana=0)
    valec(p(.020), p(.048), .0026, b, .0042)
    valec(p(.047), p(.053), .0098, b, hrana=.0016)
    valec(p(.052), p(.128), .0062, b, .0068, hrana=.002)
    valec(p(.127), p(.150), .0052, b, .0032, hrana=.001)
    kabel([p(.148), p(.175), *do], .0028, mat("kabel" + barva, barva, .42))


def stul_a_obvod():
    d = drevo("stul", "#1b120c", "#4a3222")
    d.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .58
    for i in range(-4, 5):
        kvadr((0, -.45 + i * .132, STUL - .025), (1.7, .129, .05), d, .004)
    sv = mat("svorkovnice", "#2f6f4e", .45); kov = mat("kov", "#d8dbe0", .18, 1.0); mosaz = mat("mosaz", "#c9a24a", .3, 1.0)
    kvadr((0, -.40, STUL + .011), (.112, .040, .020), sv, .003)
    for p in (PLUS, MINUS):
        kvadr((p.x, p.y, STUL + .025), (.022, .024, .010), mat("plast", "#dcd8cc", .4), .002)
        valec((p.x, p.y, STUL + .029), (p.x, p.y, p.z), .0062, mosaz, hrana=.001)
        kvadr((p.x, p.y, p.z + .0001), (.010, .0016, .0004), mat("cerna", "#0c0c0d", .35), 0, rot=(0, 0, .5))
    # rezistor 470 ohmů: žlutá, fialová, hnědá, zlatá
    y, z = -.386, STUL + .036
    kabel([PLUS + Vector((.004, .004, -.001)), Vector((-.020, y, z)), Vector((-.011, y, z))], .0006, kov)
    kabel([Vector((.011, y, z)), Vector((.020, y, z)), MINUS + Vector((-.004, .004, -.001))], .0006, kov)
    valec((-.012, y, z), (.012, y, z), .0044, mat("telo", "#c9a878", .4), hrana=.0025)
    for x, c in ((.007, "#f2d000"), (.002, "#7a2fb0"), (-.003, "#6a3410"), (-.008, "#c8a24a")):
        valec((x - .0012, y, z), (x + .0012, y, z), .0047, mat("pr" + c, c, .35), hrana=0)
    # baterie 9 V s klipsem, plus vede červeným na svorku PLUS
    b = Vector((.055, -.545, STUL + .0135))
    kvadr(b, (.050, .046, .027), mat("baterie", "#23456e", .28, .5), .004)
    kvadr(b + Vector((0, .0232, 0)), (.040, .0006, .020), mat("stitek", "#e9e4d8", .5), 0)
    napis("9 V", b + Vector((0, .0238, 0)), .012, mat("cerna", "#0c0c0d", .35), rot=(math.pi / 2, 0, math.pi))
    kvadr(b + Vector((-.028, 0, 0)), (.008, .040, .022), mat("cerna", "#0c0c0d", .35), .002)
    for dy, c, cil, s in ((-.009, "#c01812", PLUS, -1), (.009, "#141414", MINUS, 1)):
        a = b + Vector((-.032, dy, .002))
        kabel([a, a + Vector((-.028, dy * 2, -.004)), Vector((cil.x + s * .050, -.462 + dy, STUL + .008)), Vector((cil.x + s * .030, cil.y - .006, STUL + .022)), Vector((cil.x + s * .006, cil.y - .004, STUL + .030))],
              .0022, mat("vodic" + c, c, .4))


def okoli():
    sc = bpy.context.scene
    kvadr((0, -1.35, 1.2), (3.2, .05, 1.6), drevo("stena", "#140b06", "#3a2415"), .004)
    # okno s večerní modří
    kvadr((.52, -1.31, 1.25), (.42, .02, .46), mat("nebe", "#3a63a8", .5, sviti=1.2), 0)
    ram = mat("ram", "#1b100a", .6)
    for x, z, w, h in ((.52, 1.49, .46, .035), (.52, 1.01, .46, .035), (.305, 1.25, .035, .5), (.735, 1.25, .035, .5), (.52, 1.25, .022, .46), (.52, 1.25, .42, .022)):
        kvadr((x, -1.29, z), (w, .03, h), ram, .004)
    # lampa
    x, y = .17, -.76
    cern = mat("lampa", "#141110", .35, .8)
    valec((x, y, STUL), (x, y, STUL + .035), .060, cern, .045, hrana=.006)
    valec((x, y, STUL + .035), (x, y, STUL + .145), .036, mat("sklo", "#ffb45a", .1, sviti=5.0), .030)
    for a in range(4):
        dx, dy = .046 * math.cos(a * math.pi / 2 + .6), .046 * math.sin(a * math.pi / 2 + .6)
        valec((x + dx, y + dy, STUL + .03), (x + dx * .75, y + dy * .75, STUL + .16), .0028, cern, hrana=0)
    valec((x, y, STUL + .145), (x, y, STUL + .185), .045, cern, .022, hrana=.004)
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.012, .016, .03, 1)

    def svetlo(typ, poloha, cil, barva, e, vel):
        L = bpy.data.lights.new("l", typ); L.energy = e; L.color = barva
        if typ == "AREA":
            L.size = vel
        else:
            L.shadow_soft_size = vel
        o = bpy.data.objects.new("l", L); sc.collection.objects.link(o); o.location = poloha
        o.rotation_euler = (Vector(cil) - Vector(poloha)).to_track_quat("-Z", "Y").to_euler()
    svetlo("POINT", (x, y + .06, STUL + .10), (0, 0, 0), (1.0, .55, .22), 6, .04)
    svetlo("AREA", (-.55, -.10, 1.55), (0, -.42, .93), (1.0, .74, .50), 5, .25)      # teplé hlavní
    svetlo("AREA", (.70, -.55, 1.40), (0, -.40, .95), (.40, .56, 1.0), 6.5, .30)       # chladné z okna
    svetlo("AREA", (-.30, -.85, 1.22), (-.03, -.38, .96), (1.0, .66, .36), 3.2, .18)      # obrysové zezadu
    svetlo("AREA", (.05, .10, 1.75), (0, -.45, .90), (.80, .86, 1.0), 1.6, .6)       # doplňkové od diváka


def main(out, vzorky=96, sirka=1600):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    stul_a_obvod()
    g, zd = multimetr()
    g.location = (-.150, -.585, STUL + .103)
    g.rotation_euler = (math.radians(58), 0, math.radians(180 - 11))
    bpy.context.view_layer.update()
    kvadr((-.150, -.632, STUL + .012), (.12, .08, .024), drevo('spalek', '#1c0f07', '#4a2a16'), .006)
    valec(Vector((-.150, -.632, STUL + .02)), Vector((-.150, -.607, STUL + .09)), .006, mat("cerna", "#0c0c0d", .35))
    do = lambda s: g.matrix_world @ (zd[s] + Vector((0, 0, .004)))
    n = (g.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized()
    for s, barva, kam, cil, strana in (("VΩ", "#c01812", (.60, -.46, -.65), PLUS, -1), ("COM", "#151515", (-.60, -.46, -.65), MINUS, 1)):
        z = do(s)
        valec(z - n * .004, z + n * .030, .0058, mat("kab" + barva, barva, .4), hrana=.002)
        stred = [Vector((-.23, -.28, STUL + .035)), Vector((-.25, -.48, STUL + .025))] if strana < 0 else [Vector((.19, -.27, STUL + .035)), Vector((.05, -.29, STUL + .022)), Vector((-.17, -.42, STUL + .025))]
        hrot(cil + Vector((0, 0, .001)), kam, barva, [*stred, z + n * .075 + Vector((0, 0, -.02)), z + n * .030])
        R.ruka(cil + Vector((0, 0, .001)), kam, strana < 0, (strana * .55, .80, .12), natoc=8, meritko=.9, sklon=24)
    okoli()
    cam = bpy.data.cameras.new("k"); o = bpy.data.objects.new("k", cam); sc.collection.objects.link(o)
    o.location = (-.012, .075, 1.455); cil = Vector((-.028, -.465, .965))
    o.rotation_euler = (cil - o.location).to_track_quat("-Z", "Y").to_euler()
    cam.lens = 45; cam.dof.use_dof = True; cam.dof.focus_distance = (Vector((0, -.42, .95)) - o.location).length; cam.dof.aperture_fstop = 2.8
    sc.camera = o
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = vzorky; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 5
    sc.render.resolution_x, sc.render.resolution_y = sirka, sirka * 9 // 16
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
    sc.render.filepath = out
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0], *[int(x) for x in a[1:]])
