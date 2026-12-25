"""Projede po hotové ploše (vozovka/) osy silnic i stopy kol a hledá díry, schody a hrboly.

  python -I mapa/kontrola_povrchu.py -298_-581 [další bloky] [--ulice "Otakara Ševčíka"]

díra   = pod kolem není žádná plocha
schod  = náhlý skok: změna na 0,5 m se od okolních liší o víc než 4 cm (samotné stoupání nevadí)
hrbol  = výška uprostřed 2 m úseku se od spojnice jeho konců liší o víc než 3 cm
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import shapely

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nacteni  # noqa: E402
from povrchy import VOZOVKY, highway, on_bridge, underground  # noqa: E402
from spolecne import RAW, block_box  # noqa: E402

STEP, TRACK = 0.5, 0.84


class Plocha:
    """Horní stěny trojúhelníků bloků s vyhledáním výšky pod bodem."""

    def __init__(self, names):
        tris = []
        for name in names:
            f = np.load(RAW / "vozovka" / f"{name}.npz")
            v = f["v"].astype(np.float64) + (*f["origin"], 0)
            wall = list(f["materialy"]).index("obrubnik")
            tris.append(v[f["t"][f["m"] != wall]])
        self.tris = np.concatenate(tris)
        self.tree = shapely.STRtree(shapely.polygons(self.tris[:, [0, 1, 2, 0], :2]))

    def z(self, pts):
        """Nejvyšší plocha pod body; NaN = díra."""
        p, t = self.tree.query(shapely.points(pts), predicate="intersects")
        a, b, c = self.tris[t, 0], self.tris[t, 1], self.tris[t, 2]
        det = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
        ok = np.abs(det) > 1e-12
        p, a, b, c, det = p[ok], a[ok], b[ok], c[ok], det[ok]
        x, y = pts[p, 0], pts[p, 1]
        u = ((b[:, 1] - c[:, 1]) * (x - c[:, 0]) + (c[:, 0] - b[:, 0]) * (y - c[:, 1])) / det
        v = ((c[:, 1] - a[:, 1]) * (x - c[:, 0]) + (a[:, 0] - c[:, 0]) * (y - c[:, 1])) / det
        h = u * a[:, 2] + v * b[:, 2] + (1 - u - v) * c[:, 2]
        out = np.full(len(pts), -np.inf)
        np.maximum.at(out, p, h)
        return np.where(np.isfinite(out), out, np.nan)


def roads(names, street=None):
    """Osy vozovek na zemi v daných blocích."""
    boxes = [block_box(tuple(int(v) for v in n.split("_")), -2) for n in names]
    area = shapely.union_all(boxes)
    layer = nacteni.osm("brno.osm.pbf", "lines", area.bounds, lambda t: "highway" in t)
    for g, t in layer.items(area):
        if (g.geom_type != "LineString" or highway(t) not in VOZOVKY or underground(t) or on_bridge(t)
                or highway(t) == "track" or (street and t.get("name") != street)):
            continue
        for part in getattr(g.intersection(area), "geoms", [g.intersection(area)]):
            if part.geom_type == "LineString" and part.length > 6:
                # rovnoměrně po STEP, ať jsou rozdíly sousedních bodů srovnatelné
                pts = shapely.line_interpolate_point(part, np.arange(0, part.length, STEP))
                yield t.get("name"), shapely.get_coordinates(pts)


def measure(plocha, lines):
    """Součty přes osu a obě stopy kol."""
    s = {"bodu": 0, "diry": 0, "schody": 0, "hrboly": 0, "kde": []}
    for name, xy in lines:
        d = np.gradient(xy, axis=0)
        d /= np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
        n = np.column_stack([-d[:, 1], d[:, 0]])
        for off in (0.0, -TRACK, TRACK):
            pts = xy + n * off
            z = plocha.z(pts)
            s["bodu"] += len(z)
            s["diry"] += int(np.isnan(z).sum())
            dz = np.diff(z)
            step = np.zeros(len(dz), bool)
            step[1:-1] = np.abs(dz[1:-1] - (dz[:-2] + dz[2:]) / 2) > 0.04
            s["schody"] += int(step.sum())
            bump = np.abs(z[2:-2] - (z[:-4] + z[4:]) / 2) > 0.03 if len(z) > 4 else np.zeros(0, bool)
            s["hrboly"] += int(bump.sum())
            for k in np.flatnonzero(step)[:2]:
                s["kde"].append((name, round(float(pts[k, 0]), 1), round(float(pts[k, 1]), 1),
                                 round(float(z[k + 1] - z[k]), 3)))
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bloky", nargs="+")
    ap.add_argument("--ulice")
    args = ap.parse_args()
    plocha = Plocha(args.bloky)
    s = measure(plocha, list(roads(args.bloky, args.ulice)))
    km = s["bodu"] * STEP / 3000
    print(f"{' '.join(args.bloky)} {args.ulice or ''}: {km:.1f} km os, díry {s['diry']}, schody {s['schody']}, "
          f"hrboly {s['hrboly']} z {s['bodu']} bodů")
    for row in s["kde"][:15]:
        print("  schod", row)


if __name__ == "__main__":
    main()
