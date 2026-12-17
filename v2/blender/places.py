"""Místa zakázek ve Slatině: budova, vchod, značka mise (u silnice), orientace.

Spuštění:  python3 places.py      (čte out/slatina.json, píše out/places.json)
Souřadnice jsou herní (three.js): x = východ, z = jih.
"""
import json, math, os

HERE = os.path.dirname(os.path.abspath(__file__))
M = json.load(open(os.path.join(HERE, "out", "slatina.json")))
B, BH, BK = M["buildings"], M["bh"], M["bk"]

# (klíč, kotva x/z, povolené typy budov, min. plocha m2)
WANT = [
    ("ucetni",   (178, -58),  None, 120),
    ("skola",    (206, -264), None, 300),
    ("muzeum",   (232, -25),  None, 120),
    ("klinika",  (260, -188), None, 250),
    ("netcore",  (-172, -40), ("warehouse", "industrial", "commercial", "yes"), 400),
    ("univerzita", (-79, 247), None, 250),
    ("taxi",     (64, -110),  ("warehouse", "industrial", "commercial", "yes", "garage", "service"), 150),
    ("nadrazi",  (290, 60),   ("civic", "commercial", "yes", "apartments", "retail", "warehouse"), 200),
]


def area(p):
    return abs(sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p)))) / 2


def cen(p):
    return (sum(q[0] for q in p) / len(p), sum(q[1] for q in p) / len(p))


def in_poly(x, z, p):
    c = False
    j = len(p) - 1
    for i in range(len(p)):
        xi, zi = p[i]; xj, zj = p[j]
        if (zi > z) != (zj > z) and x < (xj - xi) * (z - zi) / (zj - zi) + xi:
            c = not c
        j = i
    return c


def blocked(x, z, r=0.6):
    for p in B:
        for dx, dz in ((0, 0), (r, 0), (-r, 0), (0, r), (0, -r)):
            if in_poly(x + dx, z + dz, p):
                return True
    return False


def seg_closest(px, pz, a, b):
    dx, dz = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dz * dz or 1
    t = max(0, min(1, ((px - a[0]) * dx + (pz - a[1]) * dz) / L2))
    return a[0] + dx * t, a[1] + dz * t


def nearest_road(x, z, skip=("footway", "path", "service", "track", "pedestrian", "steps", "cycleway")):
    best = (1e9, None, None)
    for r in M["roads"]:
        if r["type"] in skip:
            continue
        for i in range(len(r["pts"]) - 1):
            q = seg_closest(x, z, r["pts"][i], r["pts"][i + 1])
            d = math.hypot(q[0] - x, q[1] - z)
            if d < best[0]:
                best = (d, q, r)
    return best


used = set()
out = {}
for key, (ax, az), kinds, amin in WANT:
    cands = []
    for i, p in enumerate(B):
        if i in used or area(p) < amin or (kinds and BK[i] not in kinds):
            continue
        c = cen(p)
        if abs(c[0]) > M["half"] - 25 or abs(c[1]) > M["half"] - 25:
            continue
        d = math.hypot(c[0] - ax, c[1] - az)
        rd = nearest_road(*c)[0]
        cands.append((d + rd * 1.5, i))
    cands.sort()
    ok = None
    for _, i in cands[:12]:
        p = B[i]
        c = cen(p)
        rd, rq, road = nearest_road(*c)
        # hrana budovy nejblíž silnici = fasáda se vchodem
        best = None
        for k in range(len(p)):
            a, b = p[k], p[(k + 1) % len(p)]
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            if L < 4:
                continue
            q = seg_closest(rq[0], rq[1], a, b)
            d = math.hypot(q[0] - rq[0], q[1] - rq[1])
            if best is None or d < best[0]:
                best = (d, a, b, L)
        if not best:
            continue
        _, a, b, L = best
        mx, mz = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        tx, tz = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        nx, nz = -tz, tx                       # normála – ven z budovy?
        if in_poly(mx + nx * 0.5, mz + nz * 0.5, p):
            nx, nz = -nx, -nz
        dist = min(7.0, max(5.5, best[0] * 0.6))
        px, pz = mx + nx * dist, mz + nz * dist
        if blocked(px, pz, 1.0):
            continue
        ok = dict(bidx=i, h=BH[i], kind=BK[i], door=[round(mx, 2), round(mz, 2)], x=round(px, 2), z=round(pz, 2),
                  nx=round(nx, 4), nz=round(nz, 4), face=round(L, 1), street=road["name"],
                  # yaw: natočení „k budově“ (three.js rotation.y, dopředu = +z)
                  yaw=round(math.atan2(-nx, -nz), 4))
        break
    assert ok, key
    used.add(ok["bidx"])
    out[key] = ok
    print(f"{key:11s} budova {ok['bidx']:3d} {ok['kind']:12s} h={ok['h']:5.1f}  značka ({ok['x']:7.1f},{ok['z']:7.1f})  fasáda {ok['face']} m  {ok['street']}")

json.dump(out, open(os.path.join(HERE, "out", "places.json"), "w"), ensure_ascii=False, indent=1)
