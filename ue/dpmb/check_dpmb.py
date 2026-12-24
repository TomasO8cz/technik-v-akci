"""Kontrola tras: vede některý úsek skrz budovu nebo vzdušnou čarou?

Obrysy budov (data.brno.cz, „Stavební objekty“, CC BY) slouží i při hledání trasy, aby cizí geometrie
nevedla skrz domy. Do výstupu pro hru se neukládají. Zprávu zapíše build_dpmb.py --validate.
"""
import collections
import json
import math
import os

from build_dpmb import Metric, in_ring, resample, rings_of


class Buildings:
    CELL = 50.0

    def __init__(self, feats):
        self.grid = collections.defaultdict(list)
        for f in feats:
            g = f.get("geometry")
            if not g:
                continue
            for poly in rings_of(g):
                rings = [[Metric.m(*c[:2]) for c in ring] for ring in poly]
                xs, ys = [p[0] for p in rings[0]], [p[1] for p in rings[0]]
                item = (min(xs), min(ys), max(xs), max(ys), rings)
                for i in range(int(item[0] // self.CELL), int(item[2] // self.CELL) + 1):
                    for j in range(int(item[1] // self.CELL), int(item[3] // self.CELL) + 1):
                        self.grid[(i, j)].append(item)

    def inside(self, p):
        for x0, y0, x1, y1, rings in self.grid.get((int(p[0] // self.CELL), int(p[1] // self.CELL)), ()):
            if x0 <= p[0] <= x1 and y0 <= p[1] <= y1 and in_ring(p[0], p[1], rings[0]) \
                    and not any(in_ring(p[0], p[1], h) for h in rings[1:]):
                return True
        return False


def runs_inside(path, buildings, step=1.0):
    """Souvislé úseky trasy uvnitř budov: [(začátek v m, délka v m, bod uprostřed)]."""
    pts = resample(path, step)
    out, start, s, prev, run = [], None, 0.0, pts[0], []
    for p in pts:
        s += math.hypot(p[0] - prev[0], p[1] - prev[1])
        prev = p
        if buildings.inside(p):
            if start is None:
                start, run = s, []
            run.append((s, p))
        elif start is not None:
            out.append((start, run[-1][0] - start + step, run[len(run) // 2][1]))
            start = None
    if start is not None:
        out.append((start, run[-1][0] - start + step, run[len(run) // 2][1]))
    return out


def validate(args, patterns, building_features, min_run=6.0):
    b = Buildings(building_features)
    spots = {}
    total, inside = 0.0, 0.0
    for p in patterns:
        total += p["lengthM"]
        for start, length, mid in runs_inside(p["_path"], b):
            if length < min_run:
                continue
            inside += length
            key = (round(mid[0] / 25), round(mid[1] / 25))
            lat, lon = Metric.ll(*mid)
            spot = spots.setdefault(key, {"lat": round(lat, 6), "lon": round(lon, 6), "maxMeters": 0,
                                          "patterns": []})
            spot["maxMeters"] = max(spot["maxMeters"], round(length))
            spot["patterns"].append(p["id"])
    report = {
        "patterns": len(patterns),
        "totalKm": round(total / 1000, 1),
        "insideBuildingsKm": round(inside / 1000, 2),
        "straightLineLegs": sum(1 for p in patterns for i in p["issues"] if i["type"] == "straightLine"),
        "buildingSpots": sorted(spots.values(), key=lambda s: -s["maxMeters"]),
    }
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "kontrola.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    print(f"kontrola: {report['totalKm']} km tras, {report['insideBuildingsKm']} km uvnitř obrysů budov, "
          f"{len(spots)} míst, {report['straightLineLegs']} úseků vzdušnou čarou")
    return report
