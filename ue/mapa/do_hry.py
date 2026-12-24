"""Pomůcka pro Tools/build_map.py: výšky silnic a kolejí a hotové modely mostů.

    from do_hry import Vysky, mosty
    vysky = Vysky(RAW / "vysky")
    z = vysky.z(way["id"], koleje=True, e=e, n=n)      # None = cesta vede po terénu
    for typ, troj in mosty(RAW / "mosty"):             # troj = pole (počet, 3, 3) v S-JTSK a Bpv
        ...
"""
import json

import numpy as np


class Vysky:
    def __init__(self, folder):
        self.ways = {}
        for path in sorted(folder.glob("*.geojson")):
            for f in json.loads(path.read_text(encoding="utf-8"))["features"]:
                p = f["properties"]
                key = (p["osm_id"], p["druh"] in ("zeleznice", "tram"))
                self.ways[key] = np.array(f["geometry"]["coordinates"])

    def z(self, osm_id, koleje, e, n):
        """Výšky v bodech (e, n) podle nejbližšího místa na ose cesty."""
        way = self.ways.get((int(osm_id), bool(koleje)))
        if way is None:
            return None
        e, n = np.atleast_1d(np.asarray(e, float)), np.atleast_1d(np.asarray(n, float))
        a, b = way[:-1], way[1:]
        d = b[:, :2] - a[:, :2]
        length2 = np.maximum((d ** 2).sum(1), 1e-9)
        out = np.empty(len(e))
        for i, (x, y) in enumerate(zip(e, n)):
            t = np.clip(((x - a[:, 0]) * d[:, 0] + (y - a[:, 1]) * d[:, 1]) / length2, 0, 1)
            k = np.argmin((a[:, 0] + t * d[:, 0] - x) ** 2 + (a[:, 1] + t * d[:, 1] - y) ** 2)
            out[i] = a[k, 2] + t[k] * (b[k, 2] - a[k, 2])
        return out


def mosty(folder):
    """(typ, trojúhelníky) všech mostů; typ je "mostovka" nebo "opera"."""
    for path in sorted(folder.glob("*.geojson")):
        for f in json.loads(path.read_text(encoding="utf-8"))["features"]:
            typ = f["properties"]["typ"]
            if typ != "zabradli":
                yield typ, np.array([ring[0][:3] for ring in f["geometry"]["coordinates"]])
