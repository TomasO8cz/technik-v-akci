"""Cut scény Technik v akci v2: POPLACH (po 5. misi) a FINÁLE (po 8. misi).

Spuštění (z blender/):
  venv/bin/python story/render_story.py alarm                 celý render -> out/story/alarm/####.png
  venv/bin/python story/render_story.py finale
  venv/bin/python story/render_story.py alarm preview 3 5     prostřední snímek záběrů 3 a 5 -> out/story/prev/
Render se dá přerušit a pustit znovu: hotové snímky přeskočí.
Časování záběrů (SHOTS) čte i story/post_story.py, takže dabing a titulky sedí na střih.
"""
import bpy, math, json, os, sys, random
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "out")
TEX = os.path.join(HERE, "tex")
RES = (960, 540)
SAMPLES = 4
sys.path.insert(0, HERE)
from shots import SHOTS, FPS, frames

NAME = sys.argv[1] if len(sys.argv) > 1 else "alarm"
PREVIEW = [int(a) for a in sys.argv[3:]] if len(sys.argv) > 2 and sys.argv[2] == "preview" else None
RANGES = frames(NAME)
random.seed(7)

bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, "slatina.blend"))
sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE"
sc.render.resolution_x, sc.render.resolution_y = RES
sc.render.fps = FPS
sc.frame_start, sc.frame_end = 1, RANGES[-1][1]
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Punchy"
sc.eevee.taa_render_samples = SAMPLES
sc.eevee.use_shadows = True
CITY = list(sc.collection.all_objects) if hasattr(sc.collection, "all_objects") else list(bpy.data.objects)

# ---------------------------------------------------------------- pomocné funkce
def G(x, z, y=0.0):
    """souřadnice hry (x vpravo, z na jih) -> Blender (x, -z, výška)"""
    return Vector((x, -z, y))


def yaw_to(dx, dz):
    """otočení postavy (kouká do -Y) směrem (dx, dz) v souřadnicích hry"""
    return math.atan2(dx, dz)


def mat(name, col, em=None, strength=0.0, rough=0.6, metal=0.0, alpha=None):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if em:
        b.inputs["Emission Color"].default_value = (*em, 1)
        b.inputs["Emission Strength"].default_value = strength
    if alpha is not None:
        b.inputs["Alpha"].default_value = alpha
        try:
            m.surface_render_method = "BLENDED"
        except Exception:
            m.blend_method = "BLEND"
    return m


def img_mat(name, path, strength=2.5):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(path)
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(t.outputs["Color"], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = strength
    b.inputs["Roughness"].default_value = 0.3
    return m


def box(name, size, loc, m, rot=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.active_object; o.name = name
    o.scale = size; o.rotation_euler.z = rot
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(m)
    return o


def plane(name, w, h, loc, m, rot_z=0.0):
    """svislá plocha w×h, lícem do -Y (otočená o rot_z)"""
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc)
    o = bpy.context.active_object; o.name = name
    o.scale = (w, h, 1); o.rotation_euler = (math.pi / 2, 0, rot_z)
    o.data.materials.append(m)
    return o


def light(name, kind, loc, energy, col=(1, 1, 1), size=None):
    L = bpy.data.lights.new(name, kind); L.energy = energy; L.color = col
    if size is not None:
        if kind == "AREA":
            L.size = size
        else:
            L.shadow_soft_size = size
    o = bpy.data.objects.new(name, L); o.location = loc; sc.collection.objects.link(o)
    return o


def append(blend, names):
    with bpy.data.libraries.load(os.path.join(OUT, blend)) as (src, dst):
        dst.objects = [n for n in src.objects if n in names or any(n.startswith(p) for p in names)]
    for o in dst.objects:
        sc.collection.objects.link(o)
    return dst.objects


def key(o, path, f, val=None, data=None, interp=None):
    tgt = data if data is not None else o
    if val is not None:
        setattr(tgt, path, val)
    tgt.keyframe_insert(path, frame=f)
    if interp:
        ad = tgt.animation_data
        for fc in fcurves_of(ad.action) if ad and ad.action else []:
            if fc.data_path == path:
                for kp in fc.keyframe_points:
                    if abs(kp.co.x - f) < 0.01:
                        kp.interpolation = interp


def fcurves_of(action):
    """fcurves akce (Blender 5 má vrstvené akce, starší přímo action.fcurves)"""
    if hasattr(action, "fcurves") and len(getattr(action, "fcurves", [])):
        return list(action.fcurves)
    out = []
    for layer in getattr(action, "layers", []):
        for strip in layer.strips:
            for bag in getattr(strip, "channelbags", []):
                out.extend(bag.fcurves)
    return out


def node_key(socket, f, val):
    socket.default_value = val
    socket.keyframe_insert("default_value", frame=f)


# ---------------------------------------------------------------- svět: obloha, slunce, okolní zem
w = bpy.data.worlds.new("sky"); sc.world = w; w.use_nodes = True
nt = w.node_tree
sky = nt.nodes.new("ShaderNodeTexSky")
try:
    sky.sky_type = "NISHITA"; sky.sun_elevation = math.radians(14 if NAME == "alarm" else 7); sky.sun_rotation = math.radians(250)
except Exception:
    pass
nt.links.new(sky.outputs["Color"], nt.nodes["Background"].inputs["Color"])
BG = nt.nodes["Background"].inputs["Strength"]; BG.default_value = 0.3
sun = light("sun", "SUN", (0, 0, 50), 6.0 if NAME == "alarm" else 5.5, (1.0, 0.82, 0.62) if NAME == "alarm" else (1.0, 0.7, 0.45))
sun.data.angle = math.radians(2)
sun.rotation_euler = (math.radians(70 if NAME == "alarm" else 80), 0, math.radians(250 - 180))
bpy.ops.mesh.primitive_plane_add(size=4000, location=(0, 0, -0.05))
far = bpy.context.active_object; far.data.materials.append(mat("far_ground", (0.19, 0.33, 0.12), rough=1))

# ---------------------------------------------------------------- místa na mapě
PL = json.load(open(os.path.join(OUT, "places.json"))) if os.path.exists(os.path.join(OUT, "places.json")) \
    else json.load(open(os.path.join(HERE, "..", "..", "hra", "models", "places.json")))
def place(k):
    p = PL[k]; return p["door"][0], p["door"][1], p["nx"], p["nz"]

# ---------------------------------------------------------------- postavy a auto
CH = {}
for n in ["technik", "petr", "viktor", "marta", "plechacek"]:
    append(f"people/{n}.blend", [n, n + "_mesh"])
    rig = bpy.data.objects[n]; mesh = bpy.data.objects[n + "_mesh"]
    CH[n] = dict(rig=rig, mesh=mesh, segs=[])
    rig.location = (0, 0, -500)


def show(n, f, vis):
    for o in (CH[n]["rig"], CH[n]["mesh"]):
        o.hide_render = not vis; o.keyframe_insert("hide_render", frame=f)


def put(n, f, pos, face, f_end=None):
    """postava stojí v pos (Vector) a kouká směrem face=(dx, dz) ve hře"""
    r = CH[n]["rig"]; r.location = pos; r.rotation_euler = (0, 0, yaw_to(*face))
    r.keyframe_insert("location", frame=f); r.keyframe_insert("rotation_euler", frame=f)
    if f_end:
        r.keyframe_insert("location", frame=f_end); r.keyframe_insert("rotation_euler", frame=f_end)


def walk(n, f0, f1, a, b, act="Walk"):
    """chůze z a do b (Vector) mezi snímky f0 a f1, rovnoměrně"""
    r = CH[n]["rig"]; d = b - a
    r.rotation_euler = (0, 0, yaw_to(d.x, -d.y))
    r.keyframe_insert("rotation_euler", frame=f0)
    key(r, "location", f0, a.copy(), interp="LINEAR")
    key(r, "location", f1, b.copy(), interp="LINEAR")
    anim(n, f0, f1, act)


def anim(n, f0, f1, act):
    CH[n]["segs"].append((f0, f1, act))


append("car.blend", ["car", "wheel_"])
car = bpy.data.objects["car"]; wheels = [o for o in bpy.data.objects if o.name.startswith("wheel_")]
for s in car.material_slots:
    if s.material and s.material.name.startswith("paint"):
        s.material = mat("paint_marta", (0.34, 0.16, 0.75), rough=0.25, metal=0.4)
car.location = (0, 0, -500)

# ---------------------------------------------------------------- kamera
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.clip_start = 0.1; cam.data.clip_end = 3000
tgt = bpy.data.objects.new("tgt", None); sc.collection.objects.link(tgt)
tc = cam.constraints.new("TRACK_TO"); tc.target = tgt; tc.track_axis = "TRACK_NEGATIVE_Z"; tc.up_axis = "UP_Y"


def camkeys(s, pts):
    """pts = [(t v s, pozice kamery, cíl, ohnisko)]; t=None znamená konec záběru"""
    f0, f1 = s
    for t, c, g, lens in pts:
        f = f1 if t is None else f0 + round(t * FPS)
        cam.location = c; cam.keyframe_insert("location", frame=f)
        tgt.location = g; tgt.keyframe_insert("location", frame=f)
        cam.data.lens = lens; cam.data.keyframe_insert("lens", frame=f)


HEAD = Vector((0, 0, 1.55))

# ---------------------------------------------------------------- interiér NetCore (dispečink) a datacentrum
# stojí stranou mapy (x = 3000 m), uzavřené místnosti se stropem
RA = Vector((3000, 3000, 0)); RB = Vector((3040, 3000, 0))
m_floor = mat("floor", (0.12, 0.14, 0.18), rough=0.45)
m_wall = mat("wall", (0.72, 0.74, 0.78), rough=0.8)
m_ceil = mat("ceil", (0.55, 0.56, 0.6), rough=0.9)
m_desk = mat("desk", (0.85, 0.85, 0.82), rough=0.4)
m_dark = mat("dark", (0.05, 0.06, 0.08), rough=0.35, metal=0.3)
m_rack = mat("rack", (0.08, 0.09, 0.11), rough=0.4, metal=0.5)
m_led = mat("led", (0.1, 1, 0.3), em=(0.2, 1, 0.4), strength=6)
m_ledr = mat("led_r", (1, 0.1, 0.1), em=(1, 0.15, 0.1), strength=6)
m_mon = mat("monitor", (0.1, 0.3, 0.6), em=(0.25, 0.55, 1.0), strength=2.2)
m_red = mat("beacon", (1, 0.1, 0.05), em=(1, 0.08, 0.03), strength=0)
m_coax = mat("coax", (0.05, 0.05, 0.05), rough=0.5)
m_crate = mat("crate", (0.55, 0.38, 0.2), rough=0.9)
m_spark = mat("spark", (1, 0.6, 0.2), em=(1, 0.65, 0.25), strength=60)


def room(C, wx, wy, h=3.2, door_gap=None):
    box("floor", (wx, wy, 0.1), C + Vector((0, 0, -0.05)), m_floor)
    box("ceil", (wx, wy, 0.1), C + Vector((0, 0, h + 0.05)), m_ceil)
    box("wall_n", (wx, 0.2, h), C + Vector((0, wy / 2, h / 2)), m_wall)
    box("wall_e", (0.2, wy, h), C + Vector((wx / 2, 0, h / 2)), m_wall)
    box("wall_w", (0.2, wy, h), C + Vector((-wx / 2, 0, h / 2)), m_wall)
    if door_gap:  # jižní stěna s otvorem dveří uprostřed
        side = (wx - door_gap) / 2
        box("wall_s1", (side, 0.2, h), C + Vector((-wx / 2 + side / 2, -wy / 2, h / 2)), m_wall)
        box("wall_s2", (side, 0.2, h), C + Vector((wx / 2 - side / 2, -wy / 2, h / 2)), m_wall)
        box("wall_s3", (door_gap, 0.2, h - 2.2), C + Vector((0, -wy / 2, 2.2 + (h - 2.2) / 2)), m_wall)
        box("hall", (door_gap + 2, 0.2, h), C + Vector((0, -wy / 2 - 3, h / 2)), m_wall)
    else:
        box("wall_s", (wx, 0.2, h), C + Vector((0, -wy / 2, h / 2)), m_wall)


def rack(C, rot=0.0, leds=True):
    o = box("rack", (0.65, 1.0, 2.0), C + Vector((0, 0, 1.0)), m_rack, rot)
    if leds:
        fx, fy = math.cos(rot), math.sin(rot)  # přední strana ve směru +X otočená o rot
        for i in range(7):
            z = 0.35 + i * 0.24
            for j in range(3):
                off = (j - 1) * 0.25
                p = C + Vector((fx * 0.33 - fy * off, fy * 0.33 + fx * off, z))
                box("led", (0.02, 0.05, 0.02), p, m_led if random.random() > 0.12 else m_ledr, rot)
    return o


# dispečink: velká obrazovka na severní stěně, stoly s monitory, racky u východní stěny
room(RA, 10, 8)
SCR_A = plane("screen_alert", 4.2, 2.1, RA + Vector((0, 3.88, 1.85)), img_mat("scr_alert", os.path.join(TEX, "alert.png"), 3.0), 0)
SCR_L = plane("screen_log", 4.2, 2.1, RA + Vector((0, 3.87, 1.85)), img_mat("scr_log", os.path.join(TEX, "log.png"), 3.0), 0)
box("screen_frame", (4.4, 0.08, 2.3), RA + Vector((0, 3.93, 1.85)), m_dark)
for dx in (-2.6, 0, 2.6):
    box("desk", (2.2, 0.8, 0.06), RA + Vector((dx, 1.3, 0.75)), m_desk)
    for lx in (-0.9, 0.9):
        box("leg", (0.05, 0.7, 0.72), RA + Vector((dx + lx, 1.3, 0.36)), m_dark)
    for mx in (-0.45, 0.45):
        box("mon", (0.6, 0.04, 0.38), RA + Vector((dx + mx, 1.55, 1.08)), m_dark)
        plane("mon_scr", 0.56, 0.34, RA + Vector((dx + mx, 1.525, 1.08)), m_mon, 0)
        box("mon_stand", (0.06, 0.06, 0.2), RA + Vector((dx + mx, 1.6, 0.86)), m_dark)
for i in range(4):
    rack(RA + Vector((4.5, -2.6 + i * 1.1, 0)), math.pi)
BEACON = box("beacon", (0.25, 0.25, 0.18), RA + Vector((0, 0, 3.08)), m_red)
L_RED = light("alarm_red", "POINT", RA + Vector((0, 0, 2.8)), 0, (1, 0.12, 0.08), 0.2)
L_A1 = light("room_a1", "AREA", RA + Vector((-2, -0.5, 3.1)), 160, (0.95, 0.97, 1.0), 3.0)
L_A2 = light("room_a2", "AREA", RA + Vector((2, -0.5, 3.1)), 160, (0.95, 0.97, 1.0), 3.0)
L_SCR = light("screen_glow", "AREA", RA + Vector((0, 3.4, 1.9)), 120, (1, 0.3, 0.25), 3.5)
L_SCR.rotation_euler = (math.radians(90), 0, 0)
L_FILL = light("room_fill", "POINT", RA + Vector((0, -3.0, 2.2)), 60, (0.9, 0.95, 1.0), 1.0)

# datacentrum (flashback): dvě řady racků, uličkou vede koax kabel
room(RB, 8, 10, door_gap=1.4)
for i in range(5):
    rack(RB + Vector((-1.6, -2.6 + i * 1.05, 0)), 0.0)
    rack(RB + Vector((1.6, -2.6 + i * 1.05, 0)), math.pi)
COAX = []
pts = [(-1.2, 0.55), (-0.9, 0.9), (-0.4, 1.6), (0.0, 2.6), (0.0, 4.3)]
for (ax, ay), (bx, by) in zip(pts, pts[1:]):
    a = RB + Vector((ax, ay, 0.04)); b = RB + Vector((bx, by, 0.04)); d = b - a
    bpy.ops.mesh.primitive_cylinder_add(radius=0.025, depth=d.length, location=(a + b) / 2)
    c = bpy.context.active_object; c.data.materials.append(m_coax)
    c.rotation_euler = d.to_track_quat("Z", "Y").to_euler(); COAX.append(c)
L_B1 = light("dc_1", "AREA", RB + Vector((0, -1.5, 3.1)), 420, (1.0, 0.9, 0.75), 3.0)
L_B2 = light("dc_2", "AREA", RB + Vector((0, 2.0, 3.1)), 420, (1.0, 0.9, 0.75), 3.0)
L_B3 = light("dc_fill", "POINT", RB + Vector((0.5, -3.5, 1.8)), 120, (0.85, 0.9, 1.0), 1.0)
L_FLASH = light("spark_flash", "POINT", RB + Vector((-1.15, 0.7, 0.3)), 0, (1, 0.7, 0.35), 0.05)
CRATE = box("crate", (0.55, 0.4, 0.35), Vector((0, 0, -500)), m_crate)
SPARK_O = RB + Vector((-1.15, 0.7, 0.25))
SPARKS = []
for i in range(18):
    bpy.ops.mesh.primitive_ico_sphere_add(radius=0.018, subdivisions=1, location=(0, 0, -500))
    s = bpy.context.active_object; s.data.materials.append(m_spark); SPARKS.append(s)

# ---------------------------------------------------------------- venkovní rekvizity
def beam(name, k):
    x, z, nx, nz = place(k)
    bpy.ops.mesh.primitive_cylinder_add(radius=4.5, depth=220, location=G(x + nx * 4, z + nz * 4, 110))
    o = bpy.context.active_object; o.name = name
    o.data.materials.append(mat("beam_" + k, (1, 0.05, 0.03), em=(1, 0.04, 0.02), strength=5, alpha=0.8))
    o.hide_render = True
    return o

BEAMS = [beam("beam_uni", "univerzita"), beam("beam_taxi", "taxi"), beam("beam_sta", "nadrazi")]

ND = place("netcore")
NX, NZ, NNX, NNZ = ND
NT = (-NNZ, NNX)  # tečna k fasádě
EXT_BEACON = box("ext_beacon", (0.7, 0.7, 0.45), G(NX + NNX * 0.3, NZ + NNZ * 0.3, 4.6), mat("ext_beacon_m", (1, 0.1, 0.05), em=(1, 0.1, 0.04), strength=0))
L_EXT = light("ext_red", "POINT", G(NX + NNX * 1.2, NZ + NNZ * 1.2, 4.4), 0, (1, 0.1, 0.06), 0.3)
SIGN = plane("netcore_sign", 6.0, 1.2, G(NX + NNX * 0.12 + NT[0] * 5, NZ + NNZ * 0.12 + NT[1] * 5, 4.4),
             img_mat("sign_m", os.path.join(TEX, "netcore.png"), 1.6), math.atan2(NNX, NNZ))

# tabule u nádraží (jako ve hře: dveře + n*2.2 ± t*4.2, výška 2.6)
SX, SZ, SNX, SNZ = place("nadrazi")
ST = (-SNZ, SNX)
BOARDS = []
for i, sd in enumerate((-1, 1)):
    bx, bz = SX + SNX * 2.2 + ST[0] * sd * 4.2, SZ + SNZ * 2.2 + ST[1] * sd * 4.2
    rot = math.atan2(SNX, SNZ)  # lícem ven (směr n)
    fr = box("board_frame", (3.2, 0.2, 1.6), G(bx, bz, 2.6), mat("bframe", (0.12, 0.16, 0.22)), 0)
    fr.rotation_euler.z = rot
    for o in (-1.3, 1.3):
        box("board_leg", (0.14, 0.14, 1.8), G(bx + ST[0] * o, bz + ST[1] * o, 0.9), mat("bleg", (0.29, 0.33, 0.39)))
    off = plane("board_off", 2.9, 1.35, G(bx + SNX * 0.11, bz + SNZ * 0.11, 2.6), img_mat("b_off%d" % i, os.path.join(TEX, "board_off.png"), 0.3), rot)
    on = plane("board_on", 2.9, 1.35, G(bx + SNX * 0.12, bz + SNZ * 0.12, 2.6), img_mat("b_on%d" % i, os.path.join(TEX, "board%d.png" % i), 2.2), rot)
    BOARDS.append((off, on))

# ---------------------------------------------------------------- záběry
S = RANGES
T = lambda i, t: S[i][0] + round(t * FPS)  # snímek v čase t záběru i
for n in CH:
    show(n, 1, False)


def interior(i, on):
    """záběr i je uvnitř: tlumená obloha, slunce pryč"""
    f = S[i][0]
    node_key(BG, f, 0.02 if on else 0.3)
    sun.data.energy = 0 if on else (6.0 if NAME == "alarm" else 5.5); sun.data.keyframe_insert("energy", frame=f)


def alarm_pulse(i, lamp=L_RED, mesh_mat=m_red, peak=900, hz=1.4):
    """červený maják bliká po celou dobu záběru i"""
    f0, f1 = S[i]; per = FPS / hz; f = f0
    em = mesh_mat.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    while f <= f1:
        for df, k in ((0, 1.0), (per * 0.45, 0.08)):
            ff = round(f + df)
            if ff <= f1:
                lamp.data.energy = peak * k; lamp.data.keyframe_insert("energy", frame=ff)
                node_key(em, ff, 25 * k)
        f += per
    lamp.data.energy = 0; lamp.data.keyframe_insert("energy", frame=f1 + 1)
    node_key(em, f1 + 1, 0)


def screen(i, which, blink=0.0):
    """která obrazovka v dispečinku svítí; blink = frekvence blikání poplachu"""
    f0, f1 = S[i]
    SCR_A.hide_render = which != "alert"; SCR_A.keyframe_insert("hide_render", frame=f0)
    SCR_L.hide_render = which != "log"; SCR_L.keyframe_insert("hide_render", frame=f0)
    o = SCR_A if which == "alert" else SCR_L
    em = o.data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    if blink:
        f, per = f0, FPS / blink
        while f <= f1:
            node_key(em, round(f), 3.2); node_key(em, round(f + per * 0.5), 1.0); f += per
    else:
        node_key(em, f0, 3.0)


def lights_room(f, a=160, b=420):
    for L, e in ((L_A1, a), (L_A2, a), (L_B1, b), (L_B2, b)):
        L.data.energy = e; L.data.keyframe_insert("energy", frame=f)


def sparks(f0):
    for s in SPARKS:
        v = Vector((random.uniform(0.2, 1.6), random.uniform(-1.2, 1.2), random.uniform(0.8, 2.6)))
        life = random.randint(10, 20)
        s.location = SPARK_O; s.keyframe_insert("location", frame=f0 - 1)
        s.hide_render = True; s.keyframe_insert("hide_render", frame=f0 - 1)
        s.hide_render = False; s.keyframe_insert("hide_render", frame=f0)
        for k in range(0, life + 1, 2):
            t = k / FPS
            s.location = SPARK_O + Vector((v.x * t, v.y * t, v.z * t - 4.9 * t * t))
            s.location.z = max(s.location.z, RB.z + 0.02)
            key(s, "location", f0 + k, interp="LINEAR")
        s.hide_render = True; s.keyframe_insert("hide_render", frame=f0 + life + 1)
    for df, e in ((-1, 0), (0, 3000), (2, 800), (4, 2400), (8, 300), (16, 0)):
        L_FLASH.data.energy = e; L_FLASH.data.keyframe_insert("energy", frame=f0 + df)


if NAME == "alarm":
    # postavení v dispečinku (Blender souřadnice, vnitřek je mimo mapu)
    PE = RA + Vector((-1.0, 0.65, 0))       # Petr u stolu, kouká na obrazovku (+Y)
    PY = RA + Vector((1.1, -0.2, 0))        # technik
    to_scr = (0, -1)                         # směr +Y v Blenderu = -z ve hře
    for i in range(len(S)):
        interior(i, i not in (0, 4, 13))
    for o in (SCR_A, SCR_L):
        o.hide_render = True; o.keyframe_insert("hide_render", frame=1)
    for B in BEAMS:
        B.hide_render = True; B.keyframe_insert("hide_render", frame=1)

    # 0: venku před NetCore, červený maják na fasádě, jízdeřáb nahoru
    s = S[0]
    D = G(NX, NZ, 0); n3 = G(NNX, NNZ, 0); t3 = G(*NT, 0)
    alarm_pulse(0, L_EXT, EXT_BEACON.data.materials[0], peak=9000, hz=1.2)
    camkeys(s, [(0, D + n3 * 22 + t3 * 10 + Vector((0, 0, 1.6)), D + Vector((0, 0, 3.5)), 24),
                (None, D + n3 * 16 + t3 * 6 + Vector((0, 0, 9)), D + Vector((0, 0, 4.2)), 28)])

    # 1: Petr u stolu píše, pak se otočí a mluví
    s = S[1]; screen(1, "alert", blink=1.5); alarm_pulse(1); lights_room(s[0], 60)
    show("petr", s[0], True); show("technik", s[0], True)
    put("petr", s[0], PE, (0, -1)); anim("petr", s[0], T(1, 1.2), "Type")
    put("petr", T(1, 1.3), PE, (0.7, 0.6)); anim("petr", T(1, 1.3), s[1], "Talk")
    put("technik", s[0], PY, (-0.3, -1)); anim("technik", s[0], s[1], "Idle")
    camkeys(s, [(0, PE + Vector((-1.7, -2.3, 1.55)), PE + HEAD + Vector((0, 0.3, -0.1)), 35),
                (None, PE + Vector((-1.3, -1.8, 1.6)), PE + HEAD, 40)])

    # 2: široký záběr zezadu, oba hledí na blikající obrazovku
    s = S[2]; screen(2, "alert", blink=3); alarm_pulse(2)
    put("petr", s[0], PE + Vector((0.2, 0.4, 0)), to_scr); anim("petr", s[0], s[1], "Talk")
    put("technik", s[0], PY + Vector((-0.4, 0.5, 0)), (-0.2, -1)); anim("technik", s[0], s[1], "Idle")
    camkeys(s, [(0, RA + Vector((0.3, -3.6, 2.4)), RA + Vector((0, 3.8, 1.8)), 24),
                (None, RA + Vector((0.2, -2.4, 2.1)), RA + Vector((0, 3.8, 1.9)), 26)])

    # 3: technik zblízka
    s = S[3]; screen(3, "alert", blink=1.5); alarm_pulse(3)
    PY3 = PY + Vector((-0.4, 0.5, 0))
    put("technik", s[0], PY3, (-0.8, 0.5)); anim("technik", s[0], s[1], "Talk")
    camkeys(s, [(0, PY3 + Vector((-1.6, -1.2, 1.6)), PY3 + HEAD, 45), (None, PY3 + Vector((-1.4, -1.0, 1.6)), PY3 + HEAD, 50)])

    # 4: letecký pohled nad městem, rozsvítí se tři červené paprsky (univerzita, taxi, nádraží)
    s = S[4]
    for k, B in enumerate(BEAMS):
        B.hide_render = True; B.keyframe_insert("hide_render", frame=s[0])
        B.hide_render = False; B.keyframe_insert("hide_render", frame=T(4, 0.8 + k * 1.6))
    camkeys(s, [(0, G(NX - 40, NZ - 60, 90), G(NX + 90, NZ + 60, 0), 24),
                (None, G(-260, 430, 270), G(90, 30, 0), 22)])

    # 5: obrazovka s logem „v.zamek“, pomalé přiblížení
    s = S[5]; screen(5, "log", blink=1.2); alarm_pulse(5, peak=500)
    for B in BEAMS:
        B.hide_render = True; B.keyframe_insert("hide_render", frame=s[0])
    camkeys(s, [(0, RA + Vector((0, 0.2, 1.9)), RA + Vector((0, 3.9, 1.85)), 30),
                (None, RA + Vector((-0.4, 2.0, 1.9)), RA + Vector((-0.6, 3.9, 1.85)), 36)])

    # 6: technik: „Kdo je Viktor Zámek?“
    s = S[6]; screen(6, "log"); alarm_pulse(6, peak=500)
    put("technik", s[0], PY3, (-1, 0.1)); anim("technik", s[0], s[1], "Talk")
    put("petr", s[0], PE + Vector((0.2, 0.4, 0)), (1, 0.4)); anim("petr", s[0], s[1], "Idle")
    camkeys(s, [(0, PY3 + Vector((-2.0, -1.3, 1.65)), PY3 + HEAD, 40), (None, PY3 + Vector((-1.8, -1.1, 1.65)), PY3 + HEAD, 44)])

    # 7–10: FLASHBACK v datacentru
    VK = RB + Vector((-0.75, 0.75, 0))      # Viktor u racku (kouká do -X)
    s = S[7]
    show("technik", s[0], False)
    show("viktor", s[0], True)
    put("viktor", s[0], VK, (-1, 0)); anim("viktor", s[0], S[8][1], "Crouch")
    put("petr", s[0], Vector((0, 0, -500)), (0, 1))
    lights_room(s[0])
    camkeys(s, [(0, RB + Vector((0.4, -4.6, 2.6)), RB + Vector((0, 1.5, 1.0)), 22), (None, RB + Vector((0.3, -3.9, 2.3)), RB + Vector((0, 1.5, 1.0)), 24)])

    s = S[8]
    camkeys(s, [(0, VK + Vector((1.4, -3.3, 1.9)), VK + Vector((-0.3, 0.2, 0.8)), 26), (None, VK + Vector((1.3, -2.6, 1.7)), VK + Vector((-0.3, 0.2, 0.8)), 28)])

    s = S[9]
    sparks(T(9, 1.0))
    lights_room(T(9, 1.0) - 1); lights_room(T(9, 1.0) + 1, 160, 30)
    put("viktor", s[0], VK, (-1, 0)); anim("viktor", s[0], T(9, 2.0), "Crouch")
    put("viktor", T(9, 2.1), VK, (0.6, 0.8)); anim("viktor", T(9, 2.1), s[1], "Idle")
    show("petr", s[0], True)
    PD0, PD1 = RB + Vector((0, -5.5, 0)), RB + Vector((0.1, -0.9, 0))
    put("petr", s[0], PD0, (0, -1))
    walk("petr", T(9, 2.5), T(9, 2.5) + round(4.6 / 1.4 * FPS), PD0, PD1)
    put("petr", T(9, 2.5) + round(4.6 / 1.4 * FPS) + 1, PD1, (-0.7, -1)); anim("petr", T(9, 2.5) + round(4.6 / 1.4 * FPS) + 1, s[1], "Talk")
    anim("petr", s[0], T(9, 2.5) - 1, "Idle")
    camkeys(s, [(0, RB + Vector((0.7, -3.0, 1.8)), VK + Vector((0, 0, 0.6)), 26), (None, RB + Vector((1.0, -2.6, 1.8)), RB + Vector((-0.3, -0.1, 1.3)), 26)])

    # 10: Viktor odchází s krabicí
    s = S[10]
    lights_room(s[0], 160, 300)
    V0, V1 = VK + Vector((0.4, -0.3, 0)), RB + Vector((0, -8.0, 0))
    walk("viktor", s[0], s[1], V0, V1, "Carry")
    d = (V1 - V0).normalized()
    CRATE.rotation_euler.z = math.atan2(d.y, d.x)
    key(CRATE, "location", s[0] - 1, Vector((0, 0, -500)))
    key(CRATE, "location", s[0], V0 + d * 0.38 + Vector((0, 0, 1.0)), interp="LINEAR")
    key(CRATE, "location", s[1], V1 + d * 0.38 + Vector((0, 0, 1.0)), interp="LINEAR")
    key(CRATE, "location", s[1] + 1, Vector((0, 0, -500)))
    put("petr", s[0], PD1 + Vector((0.5, 0, 0)), (0.3, 1)); anim("petr", s[0], s[1], "Idle")
    camkeys(s, [(0, RB + Vector((-0.3, 1.8, 1.7)), V0 + Vector((0, 0, 1.4)), 30), (None, RB + Vector((-0.1, -1.0, 1.7)), V1 + Vector((0, 0, 1.4)), 30)])

    # 11: zpátky v přítomnosti: Petr mluví k technikovi
    s = S[11]; screen(11, "alert", blink=1); alarm_pulse(11, peak=600); lights_room(s[0], 70)
    show("viktor", s[0], False); show("technik", s[0], True)
    P11, Y11 = RA + Vector((-0.6, 0.1, 0)), RA + Vector((0.6, -0.5, 0))
    put("petr", s[0], P11, (1.2, 0.6)); anim("petr", s[0], s[1], "Talk")
    put("technik", s[0], Y11, (-1.2, -0.6)); anim("technik", s[0], s[1], "Idle")
    camkeys(s, [(0, Y11 + Vector((1.45, 0.1, 1.72)), P11 + HEAD, 36), (None, Y11 + Vector((1.25, 0.05, 1.72)), P11 + HEAD, 40)])

    # 12: volá šéfová – technik s telefonem
    s = S[12]; screen(12, "alert"); alarm_pulse(12, peak=400)
    put("technik", s[0], Y11, (0.6, 0.9)); anim("technik", s[0], s[1], "Phone")
    put("petr", s[0], P11, (1.2, 0.6)); anim("petr", s[0], s[1], "Idle")
    camkeys(s, [(0, Y11 + Vector((1.5, -1.6, 1.6)), Y11 + HEAD, 40), (None, Y11 + Vector((1.2, -1.3, 1.6)), Y11 + HEAD, 46)])

    # 13: venku – kamera vyjede nad NetCore, v dálce svítí paprsky
    s = S[13]
    show("technik", s[0], False); show("petr", s[0], False)
    for B in BEAMS:
        B.hide_render = False; B.keyframe_insert("hide_render", frame=s[0])
    alarm_pulse(13, L_EXT, EXT_BEACON.data.materials[0], peak=9000, hz=1.2)
    camkeys(s, [(0, D + n3 * 14 + t3 * 4 + Vector((0, 0, 6)), D + Vector((0, 0, 4)), 26),
                (None, D + n3 * 60 + t3 * 25 + Vector((0, 0, 70)), G(60, 40, 0), 22)])

else:  # ------------------------------------------------------------------ FINÁLE u nádraží
    def SP(a, b, y=0.0):  # bod u nádraží: a metrů od dveří ven (n), b metrů podél fasády (t)
        return G(SX + SNX * a + ST[0] * b, SZ + SNZ * a + ST[1] * b, y)
    toB = (-SNX, -SNZ)                      # kouká k tabulím (zpět k budově)
    PY, PL_, VK = SP(4.4, -0.6), SP(4.3, 2.0), SP(4.0, -4.6)
    for i in range(len(S)):
        interior(i, False)
    for off, on in BOARDS:
        off.hide_render = False; off.keyframe_insert("hide_render", frame=1)
        on.hide_render = True; on.keyframe_insert("hide_render", frame=1)
    show("technik", 1, True); show("plechacek", 1, True)

    def face_pt(a, b):  # směr z bodu a na bod b ve hře
        return (b.x - a.x, -(b.y - a.y))

    # 0: tabule se rozsvítí jedna po druhé
    s = S[0]
    put("technik", s[0], PY, toB); anim("technik", s[0], s[1], "Idle")
    put("plechacek", s[0], PL_, toB); anim("plechacek", s[0], T(0, 2.6), "Idle"); anim("plechacek", T(0, 2.6) + 1, s[1], "Cheer")
    for k, (off, on) in enumerate(BOARDS):
        f = T(0, 1.0 + k * 1.2)
        on.hide_render = False; on.keyframe_insert("hide_render", frame=f)
        off.hide_render = True; off.keyframe_insert("hide_render", frame=f)
    camkeys(s, [(0, SP(11, 0.5, 1.7), SP(2.2, 0, 2.4), 24), (None, SP(8.5, 0.6, 2.2), SP(2.2, 0, 2.6), 26)])

    # 1: přichází Viktor
    s = S[1]; show("viktor", s[0], True)
    V0 = SP(4.2, -14)
    walk("viktor", s[0], T(1, 3.6), V0, VK)
    put("viktor", T(1, 3.6) + 1, VK, face_pt(VK, PY)); anim("viktor", T(1, 3.6) + 1, s[1], "Talk")
    put("technik", s[0], PY, face_pt(PY, VK)); anim("technik", s[0], s[1], "Idle")
    put("plechacek", s[0], PL_, face_pt(PL_, VK)); anim("plechacek", s[0], s[1], "Idle")
    camkeys(s, [(0, SP(7.5, 1.5, 1.7), V0 + Vector((0, 0, 1.4)), 30), (None, SP(7.0, 0.5, 1.7), VK + Vector((0, 0, 1.45)), 34)])

    def over(i, who, other, lens=42, a=1.0):
        """přes rameno: kamera za `other`, míří na `who`"""
        s = S[i]; d = (who - other).normalized(); side = Vector((-d.y, d.x, 0))
        c0 = other - d * 1.6 + side * 0.95 + Vector((0, 0, 1.7))
        camkeys(s, [(0, c0, who + HEAD, lens), (None, c0 + d * 0.25 * a, who + HEAD, lens + 4)])

    s = S[2]; put("technik", s[0], PY, face_pt(PY, VK)); anim("technik", s[0], s[1], "Talk")
    put("viktor", s[0], VK, face_pt(VK, PY)); anim("viktor", s[0], s[1], "Idle"); over(2, PY, VK)
    s = S[3]; anim("viktor", s[0], s[1], "Talk"); anim("technik", s[0], s[1], "Idle"); over(3, VK, PY)
    s = S[4]; anim("technik", s[0], s[1], "Talk"); anim("viktor", s[0], s[1], "Idle"); over(4, PY, VK, 38)
    s = S[5]; put("plechacek", s[0], PL_, face_pt(PL_, VK)); anim("plechacek", s[0], s[1], "Talk")
    anim("technik", s[0], s[1], "Idle")
    camkeys(s, [(0, PL_ + Vector((0, 0, 0)) + (VK - PL_).normalized() * 2.2 + Vector((0.6, 0.6, 1.6)), PL_ + HEAD, 40),
                (None, PL_ + (VK - PL_).normalized() * 1.9 + Vector((0.5, 0.5, 1.6)), PL_ + HEAD, 44)])

    # 6: přijíždí auto šéfové Marty, vystoupí a jde k nim
    s = S[6]
    lane = 8.8 - 1.7                            # vzdálenost pruhu od dveří
    C0, C1 = SP(lane, -40, 0), SP(lane, 2.5, 0)
    d = (C1 - C0).normalized()
    car.rotation_euler = (0, 0, math.atan2(d.y, d.x) - math.pi / 2)
    key(car, "location", s[0] - 1, Vector((0, 0, -500)))
    key(car, "location", s[0], C0)
    key(car, "location", T(6, 3.5), C1)
    key(car, "rotation_euler", s[0])
    for wh in wheels:
        wh.rotation_euler.x = 0; key(wh, "rotation_euler", s[0])
        wh.rotation_euler.x = -42.5 / 0.33; key(wh, "rotation_euler", T(6, 3.5))
    M1 = SP(4.6, -2.4)
    side = (SP(0, 0) - C1); side.z = 0; side.normalize()
    M0 = C1 + side * 1.5
    show("marta", s[0], False); show("marta", T(6, 4.0), True)
    put("marta", s[0], M0, face_pt(M0, M1))
    walk("marta", T(6, 4.0), T(6, 4.0) + round((M1 - M0).length / 1.4 * FPS), M0, M1)
    fM = T(6, 4.0) + round((M1 - M0).length / 1.4 * FPS) + 1
    put("marta", fM, M1, face_pt(M1, VK)); anim("marta", fM, s[1], "Talk")
    anim("marta", s[0], T(6, 4.0) - 1, "Idle")
    for n, p in (("technik", PY), ("viktor", VK), ("plechacek", PL_)):
        put(n, s[0], p, face_pt(p, C1)); anim(n, s[0], s[1], "Idle")
    camkeys(s, [(0, SP(5.2, 8, 1.4), C0 + Vector((0, 0, 0.8)), 28),
                (3.5, SP(5.4, 6.5, 1.6), C1 + Vector((0, 0, 0.9)), 30),
                (None, SP(6.8, 3.0, 1.7), (M1 + VK) / 2 + Vector((0, 0, 1.4)), 30)])

    # 7: Marta nabízí práci
    s = S[7]
    put("marta", s[0], M1, face_pt(M1, VK)); anim("marta", s[0], s[1], "Talk")
    for n, p in (("technik", PY), ("plechacek", PL_)):
        put(n, s[0], p, face_pt(p, M1)); anim(n, s[0], s[1], "Idle")
    put("viktor", s[0], VK, face_pt(VK, M1)); anim("viktor", s[0], s[1], "Idle")
    over(7, M1, VK, 40)

    # 8: Viktor souhlasí
    s = S[8]; anim("viktor", s[0], T(8, 3.4), "Talk"); anim("viktor", T(8, 3.4) + 1, s[1], "Cheer")
    anim("marta", s[0], s[1], "Idle"); anim("technik", s[0], s[1], "Idle")
    over(8, VK, M1, 40)

    # 9: pan Plecháček jde sbírat plechovky, kamera vyjede nad nádraží
    s = S[9]
    P9 = PL_ + (SP(4.4, 12) - PL_) * 0.5
    walk("plechacek", s[0], s[1], PL_, SP(4.4, 9))
    for n in ("technik", "viktor", "marta"):
        anim(n, s[0], s[1], "Idle")
    camkeys(s, [(0, SP(9, 3, 2.2), SP(3, 1, 1.6), 26), (None, SP(70, 25, 55), SP(0, 0, 0), 24)])

# ---------------------------------------------------------------- NLA: akce postav podle segmentů
for n, c in CH.items():
    rig = c["rig"]; ad = rig.animation_data or rig.animation_data_create()
    acts = {t.name: t.strips[0].action for t in ad.nla_tracks if t.strips}
    for t in list(ad.nla_tracks):
        ad.nla_tracks.remove(t)
    segs = sorted(c["segs"])
    # mezery doplní Idle
    full, cur = [], 1
    for f0, f1, a in segs:
        if f0 > cur:
            full.append((cur, f0 - 1, "Idle"))
        if f1 >= f0 and f0 >= cur:
            full.append((f0, f1, a)); cur = f1 + 1
    if cur <= sc.frame_end:
        full.append((cur, sc.frame_end, "Idle"))
    tracks = [ad.nla_tracks.new(), ad.nla_tracks.new()]
    tracks[0].name, tracks[1].name = "story_a", "story_b"
    for k, (f0, f1, a) in enumerate(full):
        act = acts[a]; a0, a1 = act.frame_range
        L = max(1.0, a1 - a0)
        st = tracks[k % 2].strips.new(a, int(f0), act)
        st.action_frame_start, st.action_frame_end = a0, a1
        st.repeat = max(0.05, (f1 + 1 - f0) / L)
        st.extrapolation = "NOTHING" if k > 0 else "HOLD"
        st.blend_type = "REPLACE"

# ---------------------------------------------------------------- střih: žádná interpolace přes hranici záběru
starts = {a for a, b in RANGES}
def holders():
    for ob in bpy.data.objects:
        yield ob; yield ob.data
    for m in bpy.data.materials:
        yield m.node_tree
    yield w.node_tree
for h in holders():
    ad = getattr(h, "animation_data", None) if h is not None else None
    if ad and ad.action:
        for fc in fcurves_of(ad.action):
            kps = sorted(fc.keyframe_points, key=lambda k: k.co.x)
            for a, b in zip(kps, kps[1:]):
                if any(a.co.x < st <= b.co.x for st in starts):
                    a.interpolation = "CONSTANT"

# ---------------------------------------------------------------- render
sc.render.image_settings.file_format = "PNG"
sc.render.use_overwrite = False
sc.render.use_placeholder = True
if PREVIEW is not None:
    os.makedirs(os.path.join(OUT, "story", "prev"), exist_ok=True)
    for i in PREVIEW:
        a, b = RANGES[i]
        for f in (a + 2, (a + b) // 2, b - 2):
            sc.frame_set(f); sc.render.filepath = os.path.join(OUT, "story", "prev", f"{NAME}_{i:02d}_{f:04d}.png")
            sc.render.use_overwrite = True
            bpy.ops.render.render(write_still=True)
            print("PREVIEW", i, f, "cam", tuple(round(v, 1) for v in cam.matrix_world.translation), "tgt", tuple(round(v, 1) for v in tgt.matrix_world.translation),
                  {n: tuple(round(v, 1) for v in c["rig"].matrix_world.translation) for n, c in CH.items() if not c["mesh"].hide_render}, flush=True)
else:
    os.makedirs(os.path.join(OUT, "story", NAME), exist_ok=True)
    sc.render.filepath = os.path.join(OUT, "story", NAME, "")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "story", NAME + ".blend"))
    bpy.ops.render.render(animation=True)
    print("DONE", NAME, flush=True)
