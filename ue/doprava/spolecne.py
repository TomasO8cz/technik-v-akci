"""Společné pro skripty dopravy: souřadnice podle ue/KONTRAKT.md, stahování a výřez OpenStreetMap."""
import json
import math
import os
import pathlib
import urllib.request

import numpy as np
from pyproj import Transformer

HERE = pathlib.Path(__file__).resolve().parent
UE = HERE.parent
CACHE = UE / "_raw" / "doprava"                 # stažená data, do gitu nepatří
E0, N0 = -598000.0, -1160000.0
PBF_URL = "https://download.bbbike.org/osm/bbbike/Brno/Brno.osm.pbf"
_TO_JTSK = Transformer.from_crs("EPSG:4326", "EPSG:5514", always_xy=True)


def stahni(url, jmeno):
    path = CACHE / jmeno
    if not path.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": "tva-mapdata/1.0"})
        with urllib.request.urlopen(req, timeout=600) as r:
            data = r.read()
        tmp = path.with_suffix(path.suffix + ".part")
        tmp.write_bytes(data)
        os.replace(tmp, path)
    return path


def pbf(cesta=None):
    return str(cesta or stahni(PBF_URL, "Brno.osm.pbf"))


def jtsk(lon, lat):
    return _TO_JTSK.transform(lon, lat)


def ue(e, n):
    """S-JTSK v metrech -> UE centimetry."""
    return int(round((e - E0) * 100)), int(round(-(n - N0) * 100))


def z_ue(x, y):
    """UE centimetry -> S-JTSK v metrech."""
    return x / 100 + E0, N0 - y / 100


def ue_body(xy):
    """Pole (N, 2) v metrech -> plochý seznam [x0, y0, x1, y1, ...] v UE cm."""
    xy = np.asarray(xy, float)
    x = np.rint((xy[:, 0] - E0) * 100).astype(int)
    y = np.rint(-(xy[:, 1] - N0) * 100).astype(int)
    return np.column_stack([x, y]).ravel().tolist()


def delka_lomene(xy):
    d = np.diff(np.asarray(xy, float), axis=0)
    return float(np.hypot(d[:, 0], d[:, 1]).sum())


def unit(v):
    v = np.asarray(v, float)
    n = math.hypot(v[0], v[1])
    return v / n if n > 1e-12 else np.array([1.0, 0.0])


class Prekazky:
    """Kde nesmí stát sloupek: na vozovce a v průjezdu šaliny. Vše ve stejných jednotkách (m nebo cm)."""

    def __init__(self, vozovky, polosirky, koleje, odstup_kraj, odstup_kolej):
        import shapely
        self.shapely = shapely
        self.vozovky = np.array(vozovky, dtype=object)
        self.polosirky = np.asarray(polosirky, float) + odstup_kraj
        self.sv = shapely.STRtree(self.vozovky)
        self.koleje = np.array(koleje, dtype=object)
        self.sk = shapely.STRtree(self.koleje) if len(koleje) else None
        self.odstup_kolej = odstup_kolej

    def volno(self, bod):
        p = self.shapely.points(float(bod[0]), float(bod[1]))
        j = self.sv.query(p, predicate="dwithin", distance=float(self.polosirky.max()))
        if len(j) and (self.shapely.distance(p, self.vozovky[j]) < self.polosirky[j]).any():
            return False
        return self.sk is None or not len(self.sk.query(p, predicate="dwithin", distance=self.odstup_kolej))


def uloz_json(path, data):
    """Zapíše JSON tak, aby každý prvek dlouhého seznamu byl na svém řádku (čitelný rozdíl v gitu)."""
    def kus(v):
        return json.dumps(v, ensure_ascii=False, separators=(",", ":"))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("{\n")
        for i, (k, v) in enumerate(data.items()):
            konec = ",\n" if i < len(data) - 1 else "\n"
            if isinstance(v, list) and len(v) > 8 and isinstance(v[0], (dict, list)):
                f.write(f"{kus(k)}:[\n" + ",\n".join(kus(x) for x in v) + "\n]" + konec)
            else:
                f.write(f"{kus(k)}:{kus(v)}{konec}")
        f.write("}\n")
