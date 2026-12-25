"""Pomůcka pro Tools/build_map.py: souvislá plocha, tunely, síť pro chodce, výšky kolejí a mosty.

    from do_hry import Vysky, chodci, mosty, povrch, tunely
    for material, v, t in povrch(RAW / "vozovka"):    # souřadnice hry v metrech, pořadí indexů neměnit
        ...                                           # viditelná i kolizní plocha (silnice, chodníky, obrubníky)
    plochy, diry, svetla = tunely(RAW / "tunely")            # plochy jako z povrch(), diry {(i, j, k)}
    uzly, cesty = chodci(RAW / "chodci" / "chodci.bin")
    vysky = Vysky(RAW / "vysky")
    z = vysky.z(way["id"], koleje=True, e=e, n=n)      # None = cesta vede po terénu
    for typ, troj in mosty(RAW / "mosty"):             # troj = pole (počet, 3, 3) v S-JTSK a Bpv
        ...
"""
import json
import struct

import numpy as np

E0, N0 = -598000.0, -1160000.0
# barvy materiálů souvislé plochy a tunelů (stejné jako v kontrolním náhledu)
BARVY = {"vozovka": (86, 88, 92), "chodnik": (178, 172, 160), "koleje": (112, 104, 98), "parkoviste": (100, 104, 116),
         "sterk": (150, 138, 112), "asfalt_plocha": (94, 96, 100), "dlazba": (162, 142, 130), "beton": (150, 150, 146),
         "schody": (140, 130, 120), "obrubnik": (216, 216, 210), "kolejnice": (150, 146, 142),
         "stena": (176, 172, 164), "strop": (132, 130, 126), "portal": (160, 156, 148), "teren": (104, 122, 76)}


def povrch(folder):
    """(materiál, vrcholy (n, 3), trojúhelníky (m, 3)) souvislé plochy, po blocích a materiálech.

    Vrcholy jsou v metrech v souřadnicích hry (x = E - E0, y = N0 - N, z = Bpv). Pořadí indexů už
    odpovídá tomu, jak build_map.py otáčí plochy nahoru, takže orient_up není potřeba (svislé
    obrubníky a lemy by ho stejně neustály).
    """
    for path in sorted(folder.glob("*.npz")):
        f = np.load(path)
        v = _game(f["v"], f["origin"])
        for i, name in enumerate(f["materialy"]):
            faces = f["t"][f["m"] == i]
            if len(faces):
                used, inverse = np.unique(faces, return_inverse=True)
                yield str(name), v[used], inverse.reshape(-1, 3).astype(np.uint32)


class Povrch:
    """Výška souvislé plochy pod body v souřadnicích hry (pro koleje, zastávky a umisťování věcí).

        povrch_z = Povrch(RAW / "vozovka")
        z = povrch_z.z(x, y)        # pole výšek v metrech, NaN mimo plochu
    """

    def __init__(self, folder):
        self.folder, self.blocks = folder, {}

    def _block(self, key):
        if key not in self.blocks:
            import shapely
            path = self.folder / f"{key[0]}_{key[1]}.npz"
            self.blocks[key] = None
            if path.exists():
                f = np.load(path)
                wall = list(f["materialy"]).index("obrubnik")
                tri = _game(f["v"], f["origin"])[f["t"][f["m"] != wall]]
                self.blocks[key] = tri, shapely.STRtree(shapely.polygons(tri[:, [0, 1, 2, 0], :2]))
        return self.blocks[key]

    def z(self, x, y):
        import shapely
        x, y = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(y, float))
        out = np.full(len(x), -np.inf)
        keys = np.column_stack([np.floor((x + E0) / 2000), np.floor((N0 - y) / 2000)]).astype(int)
        for key in np.unique(keys, axis=0):
            found = self._block((int(key[0]), int(key[1])))
            if found is None:
                continue
            tri, tree = found
            ids = np.flatnonzero((keys == key).all(1))
            p, t = tree.query(shapely.points(x[ids], y[ids]), predicate="intersects")
            a, b, c = tri[t, 0], tri[t, 1], tri[t, 2]
            det = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
            ok = np.abs(det) > 1e-12
            p, a, b, c, det = p[ok], a[ok], b[ok], c[ok], det[ok]
            px, py = x[ids][p], y[ids][p]
            u = ((b[:, 1] - c[:, 1]) * (px - c[:, 0]) + (c[:, 0] - b[:, 0]) * (py - c[:, 1])) / det
            v = ((c[:, 1] - a[:, 1]) * (px - c[:, 0]) + (a[:, 0] - c[:, 0]) * (py - c[:, 1])) / det
            np.maximum.at(out, ids[p], u * a[:, 2] + v * b[:, 2] + (1 - u - v) * c[:, 2])
        return np.where(np.isfinite(out), out, np.nan)


def _game(v, origin):
    v = v.astype(np.float64) + (*origin, 0)
    v[:, 0] -= E0
    v[:, 1] = N0 - v[:, 1]
    return v


def tunely(folder):
    """(plochy, díry, světla) všech tunelů.

    plochy = [(materiál, vrcholy, trojúhelníky)] v souřadnicích hry, viditelné i kolizní, pořadí indexů
    neměnit; diry = {(i, j, k)} trojúhelníky terénu k vynechání: buňka i = floor(x / 4),
    j = floor(y / 4), k = 0 když fy > fx, jinak 1; svetla = [(x, y, z)].
    """
    f = np.load(folder / "tunely.npz")
    info = json.loads((folder / "tunely.json").read_text(encoding="utf-8"))
    v = _game(f["v"], f["origin"])
    meshes = []
    for i, name in enumerate(f["materialy"]):
        faces = f["t"][f["m"] == i]
        if len(faces):
            used, inverse = np.unique(faces, return_inverse=True)
            meshes.append((str(name), v[used], inverse.reshape(-1, 3).astype(np.uint32)))
    return meshes, {tuple(d) for d in info["diry"]}, [tuple(p) for p in info["svetla"]]


def chodci(path):
    """(uzly (n, 3) v souřadnicích hry, [(druh, indexy uzlů)]); druhy viz chodci.py."""
    b = path.read_bytes()
    assert b[:4] == b"TVAP"
    count = struct.unpack_from("<i", b, 8)[0]
    nodes = np.frombuffer(b, "<f4", count * 3, 12).reshape(-1, 3)
    at = 12 + count * 12
    ways = []
    for _ in range(struct.unpack_from("<i", b, at)[0]):
        if not ways:
            at += 4
        kind, n = struct.unpack_from("<Bi", b, at)
        ways.append((kind, np.frombuffer(b, "<i4", n, at + 5)))
        at += 5 + n * 4
    return nodes, ways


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
