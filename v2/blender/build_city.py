"""Brno-Slatina z OpenStreetMap -> 3D město pro Technik v akci v2.

Spuštění:  venv/bin/python build_city.py
Výstup:    out/slatina.glb   (město, sloučené podle materiálu)
           out/slatina.json  (osy ulic s názvy, body zájmu, hranice – pro hru a minimapu)
           out/facade.png    (textura fasády s okny)
Data © OpenStreetMap contributors, ODbL 1.0.
"""
import json, math, random, os
import bpy, bmesh
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
random.seed(7)

LAT0, LON0 = 49.17725, 16.6825          # střed hrací plochy
KX = 111320 * math.cos(math.radians(LAT0))
KY = 110540
HALF = 330                                # hrací plocha ±330 m


def proj(lat, lon):
    return ((lon - LON0) * KX, (lat - LAT0) * KY)   # Blender: x = východ, y = sever


def inside(p, m=0):
    return abs(p[0]) < HALF + m and abs(p[1]) < HALF + m


# ---------------------------------------------------------------- textura fasády
def facade_texture(path):
    W = H = 256
    img = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(img)
    # jedna buňka = 3 m x 3 m (1 okno); textura má 2x2 buňky
    for cx in range(2):
        for cy in range(2):
            x0, y0 = cx * 128, cy * 128
            d.rectangle([x0 + 34, y0 + 30, x0 + 94, y0 + 92], fill=(70, 92, 120))      # sklo
            d.rectangle([x0 + 34, y0 + 30, x0 + 94, y0 + 40], fill=(120, 150, 180))    # odlesk
            d.line([x0 + 64, y0 + 30, x0 + 64, y0 + 92], fill=(235, 235, 235), width=4)  # rám
            d.rectangle([x0 + 30, y0 + 92, x0 + 98, y0 + 98], fill=(210, 210, 210))    # parapet
    img.save(path)


# ---------------------------------------------------------------- materiály
MATS = {}


def mat(name, rgb, tex=None, rough=0.9):
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*[c / 255 for c in rgb], 1)
    bsdf.inputs["Roughness"].default_value = rough
    if tex:
        im = bpy.data.images.load(tex)
        tn = m.node_tree.nodes.new("ShaderNodeTexImage")
        tn.image = im
        mix = m.node_tree.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        mix.inputs[6].default_value = (*[c / 255 for c in rgb], 1)
        m.node_tree.links.new(tn.outputs["Color"], mix.inputs[7])
        m.node_tree.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    MATS[name] = m
    return m


# ---------------------------------------------------------------- pomocné
class Batch:
    """Nasbírá geometrii jednoho materiálu do jednoho meshe (málo draw callů ve hře)."""
    def __init__(self, name, material):
        self.name, self.material = name, material
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")

    def poly(self, pts, z, uvscale=0.1):
        vs = [self.bm.verts.new((x, y, z)) for x, y in pts]
        try:
            f = self.bm.faces.new(vs)
        except ValueError:
            return None
        for l in f.loops:
            l[self.uv].uv = (l.vert.co.x * uvscale, l.vert.co.y * uvscale)
        return f

    def quad(self, a, b, c, d, uvs):
        vs = [self.bm.verts.new(p) for p in (a, b, c, d)]
        f = self.bm.faces.new(vs)
        for l, uv in zip(f.loops, uvs):
            l[self.uv].uv = uv
        return f

    def finish(self):
        bmesh.ops.triangulate(self.bm, faces=self.bm.faces[:])
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me); self.bm.free()
        ob = bpy.data.objects.new(self.name, me)
        ob.data.materials.append(self.material)
        bpy.context.collection.objects.link(ob)
        return ob


def area(pts):
    return 0.5 * sum(pts[i][0] * pts[i - 1][1] - pts[i - 1][0] * pts[i][1] for i in range(len(pts)))


def ccw(pts):
    return pts if area(pts) > 0 else pts[::-1]


# ---------------------------------------------------------------- scéna
bpy.ops.wm.read_factory_settings(use_empty=True)
facade = os.path.join(OUT, "facade.png")
facade_texture(facade)

data = json.load(open(os.path.join(HERE, "data", "slatina.json")))["elements"]

ROAD_W = {"primary": 10, "secondary": 9, "tertiary": 8.5, "residential": 6.5, "unclassified": 6,
          "living_street": 5.5, "service": 4.2, "pedestrian": 4, "footway": 2.2, "path": 1.8,
          "cycleway": 2.2, "steps": 2, "track": 3}
ROAD_Z = {"footway": 0.03, "path": 0.03, "steps": 0.03, "cycleway": 0.03, "pedestrian": 0.035, "track": 0.03,
          "service": 0.05, "living_street": 0.055}
DRIVABLE = {"primary", "secondary", "tertiary", "residential", "unclassified", "living_street", "service"}

b_ground = Batch("ground", mat("grass", (122, 170, 86)))
half = HALF + 40
b_ground.poly([(-half, -half), (half, -half), (half, half), (-half, half)], 0, 0.05)

b_asph = Batch("roads", mat("asphalt", (78, 82, 92), rough=0.95))
b_walk = Batch("paths", mat("pavement", (196, 190, 178)))
b_lines = Batch("roadlines", mat("roadline", (245, 245, 240)))
b_green = Batch("parks", mat("park", (98, 160, 70)))
b_pitch = Batch("pitch", mat("pitch", (60, 140, 80)))
b_park_lot = Batch("parking", mat("parking", (120, 124, 132)))
b_walls = {k: Batch("walls_" + k, mat("wall_" + k, c, facade)) for k, c in {
    "cream": (238, 224, 196), "white": (240, 240, 236), "peach": (240, 196, 160), "blue": (176, 200, 228),
    "green": (190, 220, 180), "yellow": (246, 222, 140), "grey": (190, 194, 200), "pink": (238, 190, 196)}.items()}
b_plain = Batch("walls_plain", mat("wall_plain", (200, 196, 188)))
b_roofs = Batch("roofs", mat("roof", (150, 80, 64)))
b_flat = Batch("roofs_flat", mat("roof_flat", (120, 120, 126)))

roads_out, pois, blds_out = [], [], []
bh_out, bk_out = [], []
walks_out = []   # pěšiny (jen pro umístění stromů)
WALL_KEYS = list(b_walls)


def ribbon(batch, pts, w, z):
    """Pás pevné šířky podél lomené čáry + kulaté spoje (bez děr na zatáčkách)."""
    r = w / 2
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        dx, dy = x2 - x1, y2 - y1
        L = math.hypot(dx, dy)
        if L < 0.01:
            continue
        nx, ny = -dy / L * r, dx / L * r
        batch.quad((x1 + nx, y1 + ny, z), (x1 - nx, y1 - ny, z), (x2 - nx, y2 - ny, z), (x2 + nx, y2 + ny, z),
                   [(0, 0), (1, 0), (1, L / 4), (0, L / 4)])
    for x, y in pts:
        n = 10
        batch.poly([(x + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n)) for i in range(n)], z - 0.002)


def dashed(batch, pts, z):
    """Přerušovaná středová čára (3 m čára, 4 m mezera)."""
    acc = 0
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        dx, dy = x2 - x1, y2 - y1
        L = math.hypot(dx, dy)
        if L < 0.01:
            continue
        ux, uy = dx / L, dy / L
        t = 0
        while t < L:
            ph = (acc + t) % 7
            if ph < 3:
                e = min(L, t + 3 - ph)
                a, b = (x1 + ux * t, y1 + uy * t), (x1 + ux * e, y1 + uy * e)
                nx, ny = -uy * 0.08, ux * 0.08
                batch.quad((a[0] + nx, a[1] + ny, z), (a[0] - nx, a[1] - ny, z), (b[0] - nx, b[1] - ny, z),
                           (b[0] + nx, b[1] + ny, z), [(0, 0), (1, 0), (1, 1), (0, 1)])
                t = e
            else:
                t += 7 - ph
        acc += L


def building(pts, tags):
    pts = ccw(pts)
    kind = tags.get("building")
    lv = tags.get("building:levels")
    try:
        levels = float(str(lv).split(";")[0]) if lv else None
    except ValueError:
        levels = None
    if levels is None:
        levels = {"house": 2, "detached": 2, "residential": 4, "apartments": 5, "garage": 1, "garages": 1,
                  "shed": 1, "warehouse": 2, "industrial": 2, "civic": 2, "commercial": 2}.get(kind, 2)
    h = tags.get("height")
    height = float(h.split()[0]) if h and h.replace(".", "", 1).split()[0].isdigit() else levels * 3 + 0.4
    small = kind in ("garage", "garages", "shed", "roof", "carport")
    if small:
        height = min(height, 2.8)
    wb = b_plain if small else b_walls[random.choice(WALL_KEYS)]
    # stěny – UV: u = metry podél obvodu / 3, v = výška / 3  => 1 okno na 3x3 m
    per = 0
    n = len(pts)
    for i in range(n):
        (x1, y1), (x2, y2) = pts[i], pts[(i + 1) % n]
        L = math.hypot(x2 - x1, y2 - y1)
        u0, u1 = per / 6, (per + L) / 6   # textura má 2 okna => /6
        wb.quad((x1, y1, 0), (x2, y2, 0), (x2, y2, height), (x1, y1, height),
                [(u0, 0), (u1, 0), (u1, height / 6), (u0, height / 6)])
        per += L
    # střecha: rodinné domy sedlová (jednoduchá valbová kopie obrysu), bytovky plochá s atikou
    if kind in ("house", "detached", "semidetached_house") and n <= 8:
        cx = sum(p[0] for p in pts) / n; cy = sum(p[1] for p in pts) / n
        top = height + 2.2
        apex = b_roofs.bm.verts.new((cx, cy, top))
        ring = [b_roofs.bm.verts.new((x + (x - cx) * 0.06, y + (y - cy) * 0.06, height)) for x, y in pts]
        for i in range(n):
            try:
                f = b_roofs.bm.faces.new([ring[i], ring[(i + 1) % n], apex])
                for l in f.loops:
                    l[b_roofs.uv].uv = (l.vert.co.x * 0.3, l.vert.co.y * 0.3)
            except ValueError:
                pass
    else:
        (b_plain if small else b_flat).poly(pts, height, 0.2)
    return height


for e in data:
    t = e.get("tags", {})
    if e["type"] == "node":
        p = proj(e["lat"], e["lon"])
        if inside(p) and t.get("name") and (t.get("amenity") or t.get("shop")):
            pois.append({"name": t["name"], "kind": t.get("amenity") or t.get("shop"), "x": round(p[0], 1), "z": round(-p[1], 1)})
        continue
    g = e.get("geometry")
    if not g:
        continue
    pts = [proj(q["lat"], q["lon"]) for q in g]
    if not any(inside(p) for p in pts):
        continue
    closed = len(pts) > 3 and pts[0] == pts[-1]
    if "building" in t and closed:
        if all(inside(p, 30) for p in pts):
            bh_out.append(round(building(pts[:-1], t), 1)); bk_out.append(t.get("building"))
            blds_out.append([[round(x, 1), round(-y, 1)] for x, y in pts[:-1]])
    elif "highway" in t and not closed:
        pts = [p for p in pts if inside(p, 25)]
        if len(pts) < 2:
            continue
        hw = t["highway"]
        w = ROAD_W.get(hw)
        if not w:
            continue
        if hw in DRIVABLE:
            ribbon(b_asph, pts, w, 0.06 if hw not in ROAD_Z else ROAD_Z[hw])
            if w >= 6:
                dashed(b_lines, pts, 0.075)
            roads_out.append({"name": t.get("name", ""), "type": hw, "w": w,
                              "pts": [[round(x, 1), round(-y, 1)] for x, y in pts]})
        else:
            ribbon(b_walk, pts, w, ROAD_Z.get(hw, 0.03))
            walks_out.append({"type": hw, "w": w, "pts": [[round(x, 1), round(-y, 1)] for x, y in pts]})
    elif closed and (t.get("leisure") in ("park", "garden", "playground") or t.get("landuse") in ("grass", "recreation_ground", "village_green")):
        b_green.poly(ccw(pts[:-1]), 0.012)
    elif closed and t.get("leisure") == "pitch":
        b_pitch.poly(ccw(pts[:-1]), 0.02)
    elif closed and t.get("amenity") == "parking":
        b_park_lot.poly(ccw(pts[:-1]), 0.025)
    elif closed and t.get("amenity") and t.get("name"):
        cx = sum(p[0] for p in pts) / len(pts); cy = sum(p[1] for p in pts) / len(pts)
        pois.append({"name": t["name"], "kind": t["amenity"], "x": round(cx, 1), "z": round(-cy, 1)})

for b in [b_ground, b_asph, b_walk, b_lines, b_green, b_pitch, b_park_lot, b_roofs, b_flat, b_plain, *b_walls.values()]:
    b.finish()

# ---------------------------------------------------------------- stromy (instancované, jen pár meshů)
# strom nesmí stát na silnici, chodníku (vč. místa pro zaparkovaná auta a chodce) ani u zdi
TREE_ROAD = {"primary", "secondary", "tertiary", "residential", "unclassified", "living_street", "service"}
tree_pos = []


def seg_dist(px, pz, ax, az, bx, bz):
    dx, dz = bx - ax, bz - az
    L2 = dx * dx + dz * dz or 1
    t = max(0, min(1, ((px - ax) * dx + (pz - az) * dz) / L2))
    return math.hypot(px - ax - dx * t, pz - az - dz * t)


def tree_ok(x, z):
    for r in roads_out + walks_out:
        clear = r["w"] / 2 + (3.4 if r["type"] in TREE_ROAD else 1.4)
        for (ax, az), (bx, bz) in zip(r["pts"], r["pts"][1:]):
            if seg_dist(x, z, ax, az, bx, bz) < clear:
                return False
    for poly in blds_out:
        if any(seg_dist(x, z, *poly[i - 1], *poly[i]) < 3.0 for i in range(len(poly))):
            return False
        c = False
        for i in range(len(poly)):
            (xi, zi), (xj, zj) = poly[i], poly[i - 1]
            if (zi > z) != (zj > z) and x < (xj - xi) * (z - zi) / (zj - zi) + xi:
                c = not c
        if c:
            return False
    return all(math.hypot(x - t[0], z - t[1]) > 3.2 for t in tree_pos)


tree_trunk = Batch("tree_trunks", mat("trunk", (110, 78, 50)))
tree_crown = Batch("tree_crowns", mat("leaves", (70, 140, 60)))
trees = 0
rng = random.Random(3)
for e in data:
    t = e.get("tags", {})
    g = e.get("geometry")
    if not g or not (t.get("leisure") == "park" or t.get("landuse") == "grass"):
        continue
    pts = [proj(q["lat"], q["lon"]) for q in g]
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    want, placed = int(min(25, abs(area(pts)) / 220)), 0
    for _ in range(want * 6):
        if placed >= want:
            break
        x = rng.uniform(min(xs), max(xs)); y = rng.uniform(min(ys), max(ys))
        if not inside((x, y)) or not tree_ok(x, -y):
            continue
        tree_pos.append([round(x, 1), round(-y, 1)])
        placed += 1
        h = rng.uniform(4, 7)
        tree_trunk.poly([(x - .2, y - .2), (x + .2, y - .2), (x + .2, y + .2), (x - .2, y + .2)], h * .45)
        for k in range(4):   # boky kmene
            a = [(x - .2, y - .2), (x + .2, y - .2), (x + .2, y + .2), (x - .2, y + .2)]
            p1, p2 = a[k], a[(k + 1) % 4]
            tree_trunk.quad((*p1, 0), (*p2, 0), (*p2, h * .45), (*p1, h * .45), [(0, 0), (1, 0), (1, 1), (0, 1)])
        # koruna = ikosféra
        tmp = bmesh.new()
        bmesh.ops.create_icosphere(tmp, subdivisions=1, radius=rng.uniform(1.8, 2.6))
        for v in tmp.verts:
            v.co.z *= 1.15
            v.co += type(v.co)((x, y, h * .45 + 1.7))
        vmap = {v: tree_crown.bm.verts.new(v.co) for v in tmp.verts}
        for f in tmp.faces:
            nf = tree_crown.bm.faces.new([vmap[v] for v in f.verts])
            for l in nf.loops:
                l[tree_crown.uv].uv = (0, 0)
        tmp.free()
        trees += 1
tree_trunk.finish(); tree_crown.finish()

# ploché stínování (low-poly vzhled)
for ob in bpy.context.scene.objects:
    if ob.type == "MESH":
        for p in ob.data.polygons:
            p.use_smooth = False

bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "slatina.glb"), export_format="GLB",
                          export_apply=True, export_yup=True, export_image_format="AUTO")
json.dump({"center": [LAT0, LON0], "half": HALF, "roads": roads_out, "pois": pois, "buildings": blds_out, "bh": bh_out, "bk": bk_out, "trees": tree_pos,
           "credit": "Data © OpenStreetMap contributors, ODbL 1.0"},
          open(os.path.join(OUT, "slatina.json"), "w"), ensure_ascii=False)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "slatina.blend"))
print("OK roads", len(roads_out), "pois", len(pois), "trees", trees,
      "glb", os.path.getsize(os.path.join(OUT, "slatina.glb")) // 1024, "KB")
