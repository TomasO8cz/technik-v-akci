"""OSM Brno-Slatina -> slatina-map.js pro Technik v akci v1 (three.js, bez Blenderu).

Měřítko: postavy ve v1 jsou ~3,8 jednotky vysoké, proto se mapa zvětšuje 1,5x
(silnice 6,5 m -> ~10 jednotek jako ve v1). Výřez: ±R metrů kolem středu.
Spuštění: python3 export_v1_map.py [výstupní.js]
"""
import json, math, sys, os

HERE = os.path.dirname(os.path.abspath(__file__))
LAT0, LON0 = 49.17725, 16.6825
KX = 111320 * math.cos(math.radians(LAT0)); KY = 110540
S = 1.5          # měřítko hry
R = 235          # výřez v metrech (±)

data = json.load(open(os.path.join(HERE, "data", "slatina.json")))["elements"]


OX, ON = 170, 80   # střed výřezu: 170 m na východ, 80 m na sever od středu v2 (centrum Slatiny u Jihomoravského nám.)


def P(q):  # -> herní (x, z); z roste na jih
    return (round(((q["lon"] - LON0) * KX - OX) * S, 1), round(-((q["lat"] - LAT0) * KY - ON) * S, 1))


LIM = R * S
inside = lambda p, m=0: abs(p[0]) <= LIM + m and abs(p[1]) <= LIM + m

ROAD_W = {"tertiary": 8.5, "secondary": 9, "residential": 6.5, "unclassified": 6, "living_street": 5.5, "service": 4.2}
PATH_W = {"footway": 2.2, "path": 1.8, "pedestrian": 4, "steps": 2, "cycleway": 2.2}
roads, paths, greens, pitches, parkings, blds, pois = [], [], [], [], [], [], []


def clip(pts):
    """Rozdělí lomenou čáru na úseky uvnitř výřezu."""
    out, cur = [], []
    for p in pts:
        if inside(p, 12):
            cur.append(p)
        else:
            if len(cur) > 1:
                out.append(cur)
            cur = []
    if len(cur) > 1:
        out.append(cur)
    return out


for e in data:
    t = e.get("tags", {})
    if e["type"] == "node":
        p = P(e)
        if inside(p) and t.get("name") and (t.get("amenity") or t.get("shop")):
            pois.append({"n": t["name"], "k": t.get("amenity") or t.get("shop"), "x": p[0], "z": p[1]})
        continue
    g = e.get("geometry")
    if not g:
        continue
    pts = [P(q) for q in g]
    closed = len(pts) > 3 and pts[0] == pts[-1]
    hw = t.get("highway")
    if hw in ROAD_W and not closed:
        for seg in clip(pts):
            roads.append({"n": t.get("name", ""), "t": hw, "w": round(ROAD_W[hw] * S, 1), "p": seg})
    elif hw in PATH_W and not closed:
        for seg in clip(pts):
            paths.append({"w": round(PATH_W[hw] * S, 1), "p": seg})
    elif "building" in t and closed:
        if not all(inside(p) for p in pts):
            continue
        kind = t["building"]
        lv = t.get("building:levels")
        try:
            levels = float(str(lv).split(";")[0]) if lv else None
        except ValueError:
            levels = None
        if levels is None:
            levels = {"house": 2, "detached": 2, "residential": 4, "apartments": 5, "garage": 1, "garages": 1,
                      "shed": 1, "warehouse": 2, "industrial": 2, "civic": 2, "commercial": 2}.get(kind, 2)
        h = levels * 3 + 0.5
        if kind in ("garage", "garages", "shed", "roof", "carport"):
            h = 2.6
        roof = "gable" if kind in ("house", "detached", "semidetached_house") and len(pts) <= 9 else "flat"
        blds.append({"p": pts[:-1], "h": round(h * S, 1), "k": kind, "r": roof})
    elif closed and all(inside(p, 40) for p in pts):
        if t.get("leisure") in ("park", "garden", "playground") or t.get("landuse") in ("grass", "recreation_ground", "village_green"):
            greens.append(pts[:-1])
        elif t.get("leisure") == "pitch":
            pitches.append(pts[:-1])
        elif t.get("amenity") == "parking":
            parkings.append(pts[:-1])
        if t.get("amenity") and t.get("name"):
            cx = sum(p[0] for p in pts) / len(pts); cz = sum(p[1] for p in pts) / len(pts)
            pois.append({"n": t["name"], "k": t["amenity"], "x": round(cx, 1), "z": round(cz, 1)})

out = {"lim": LIM, "scale": S, "roads": roads, "paths": paths, "greens": greens, "pitches": pitches,
       "parkings": parkings, "buildings": blds, "pois": pois,
       "credit": "Mapová data © přispěvatelé OpenStreetMap (ODbL 1.0)"}
dst = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out", "slatina-map.js")
with open(dst, "w", encoding="utf-8") as f:
    f.write("/* Brno-Slatina – mapová data © přispěvatelé OpenStreetMap, ODbL 1.0 (openstreetmap.org/copyright).\n"
            "   Vygenerováno skriptem export_v1_map.py, měřítko 1,5x. */\n")
    f.write("const SLATINA = " + json.dumps(out, ensure_ascii=False, separators=(",", ":")) + ";\n")
print(dst, os.path.getsize(dst) // 1024, "KB |", len(roads), "silnic,", len(paths), "chodníků,", len(blds), "budov,",
      len(greens), "parků,", len(pois), "míst")
