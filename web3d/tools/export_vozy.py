#!/usr/bin/env python3
"""FBX modely (vozy DPMB, vybavení zastávek) -> surová data pro web (_build/modely_raw/*.npz + .json).

Potřebuje Blender jako modul:  pip install "bpy==5.1.0"
    python3 web3d/tools/export_vozy.py

Modely se jen čtou z větví ostatních vláken, neupravují se. Kola se poznají podle tvaru a vyjmou
(aby se mohla točit), dveře podle skel sahajících nízko k podlaze.
"""
import collections
import json
import os
import shutil
import subprocess
import sys
import tarfile
import io

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from spolecne import BUILD, REPO, VETVE, git  # noqa: E402

VYSTUP = os.path.join(BUILD, "modely_raw")
ZDROJ = os.path.join(BUILD, "modely_fbx")


def vybal(oblast, cesta):
    cil = os.path.join(ZDROJ, oblast)
    shutil.rmtree(cil, ignore_errors=True)
    os.makedirs(cil)
    b = git(["archive", VETVE[oblast], cesta])
    with tarfile.open(fileobj=io.BytesIO(b)) as t:
        t.extractall(cil, filter="data")
    return os.path.join(cil, cesta)


def nacti(fbx):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=fbx)
    bpy.context.view_layer.update()
    return [o for o in bpy.context.scene.objects if o.type == "MESH"]


def komponenty(me, M):
    """Souvislé části sítě (po svaření shodných vrcholů): [(indexy ploch, min, max)]."""
    P = np.array([tuple(M @ v.co) for v in me.vertices])
    _, inv = np.unique(np.round(P / 0.001).astype(np.int64), axis=0, return_inverse=True)
    inv = inv.ravel()
    rodic = np.arange(inv.max() + 1)

    def koren(i):
        while rodic[i] != i:
            rodic[i] = rodic[rodic[i]]
            i = rodic[i]
        return i

    for p in me.polygons:
        vs = [inv[i] for i in p.vertices]
        r = koren(vs[0])
        for v in vs[1:]:
            rv = koren(v)
            if rv != r:
                rodic[rv] = r
    plochy = collections.defaultdict(list)
    body = collections.defaultdict(list)
    for p in me.polygons:
        r = koren(inv[p.vertices[0]])
        plochy[r].append(p.index)
        body[r] += list(p.vertices)
    out = []
    for r, f in plochy.items():
        q = P[body[r]]
        out.append((f, q.min(0), q.max(0)))
    return out


def preved(objs, kola_ano, ohyb=False):
    """Vrátí {(část, materiál): (pozice, normály, indexy)}, seznam kol a dveří. ohyb: navíc váha měchu z UV "ohyb"."""
    vysl = collections.defaultdict(lambda: ([], [], [], {}, []))
    kola, sklo_nizko = [], []
    for o in objs:
        me, M = o.data, o.matrix_world
        N = M.to_3x3().inverted().transposed()
        me.calc_loop_triangles()
        cn = me.corner_normals
        cast_plochy = {}
        if kola_ano:
            for f, mn, mx in komponenty(me, M):
                sx, sy, sz = mx - mn
                cx, cy, cz = (mx + mn) / 2
                if 0.45 < sz < 1.3 and 0.45 < sx < 1.3 and abs(sx - sz) < 0.1 and cz < 0.8 and sy < 0.75 and len(f) > 60:
                    for i, k in enumerate(kola):
                        if abs(k[0] - cx) < 0.25 and abs(k[2] + cy) < 0.45:
                            idx = i
                            break
                    else:
                        idx = len(kola)
                        kola.append([float(cx), float(cz), float(-cy), float(sz / 2)])
                    for p in f:
                        cast_plochy[p] = idx + 1
        mats = [m.name.split(".")[0] if m else "seda" for m in me.materials] or ["seda"]
        P = [M @ v.co for v in me.vertices]
        for p in me.polygons:
            if mats[p.material_index] == "sklo":
                co = [P[i] for i in p.vertices]
                if min(c.z for c in co) < 1.0 and (all(c.y > 0.9 for c in co) or all(c.y < -0.9 for c in co)):
                    sklo_nizko.append((1 if co[0].y < 0 else -1, min(c.x for c in co), max(c.x for c in co),
                                       min(c.z for c in co), max(c.z for c in co), abs(co[0].y)))
        uvw = me.uv_layers["ohyb"].data if ohyb else None
        for lt in me.loop_triangles:
            cast = cast_plochy.get(lt.polygon_index, 0)
            mat = mats[lt.material_index]
            pos, nor, ind, mapa, vahy = vysl[(cast, mat)]
            for li, vi in zip(lt.loops, lt.vertices):
                v = P[vi]
                n = (N @ cn[li].vector).normalized()
                p3 = (v.x, v.z, -v.y)
                if cast:
                    k = kola[cast - 1]
                    p3 = (p3[0] - k[0], p3[1] - k[1], p3[2] - k[2])
                n3 = (n.x, n.z, -n.y)
                w = float(uvw[li].uv[0]) if ohyb else 0.0
                key = (round(p3[0] * 500), round(p3[1] * 500), round(p3[2] * 500),
                       round(n3[0] * 12), round(n3[1] * 12), round(n3[2] * 12), round(w * 200))
                j = mapa.get(key)
                if j is None:
                    j = mapa[key] = len(pos)
                    pos.append(p3)
                    nor.append(n3)
                    vahy.append(w)
                ind.append(j)
    # dveře: sloučit nízká skla vedle sebe
    dvere = []
    for side in (-1, 1):
        iv = sorted(s for s in sklo_nizko if s[0] == side)
        iv.sort(key=lambda s: s[1])
        m = []
        for _, a, b, z0, z1, y in iv:
            if m and a < m[-1][1] + 0.3:
                m[-1][1] = max(m[-1][1], b)
                m[-1][2] = min(m[-1][2], z0)
                m[-1][3] = max(m[-1][3], z1)
                m[-1][4] = max(m[-1][4], y)
            else:
                m.append([a, b, z0, z1, y])
        for a, b, z0, z1, y in m:
            if 0.35 < b - a < 2.6:
                dvere.append([round((a + b) / 2, 3), round(b - a + 0.1, 3), round(z0 - 0.06, 3), round(max(z1, 2.2), 3),
                              side, round(y, 3)])
    return vysl, kola, dvere


def uloz(jmeno, vysl, kola, dvere, extra, ohyb=False):
    casti, blob = [], io.BytesIO()
    for (cast, mat), (pos, nor, ind, _, vahy) in sorted(vysl.items()):
        casti.append({"kolo": cast, "mat": mat, "v": len(pos), "i": len(ind), "off": blob.tell(), "w": ohyb})
        blob.write(np.array(pos, np.float32).tobytes())
        blob.write(np.array(nor, np.float32).tobytes())
        blob.write(np.array(ind, np.uint32).tobytes())
        if ohyb:
            blob.write(np.array(vahy, np.float32).tobytes())
    open(os.path.join(VYSTUP, jmeno + ".bin"), "wb").write(blob.getvalue())
    json.dump({"casti": casti, "kola": kola, "dvere": dvere, **extra},
              open(os.path.join(VYSTUP, jmeno + ".json"), "w"), ensure_ascii=False)


def dily(slozka, katalog):
    """Díly vozů zblízka (karoserie, skla, interiér, kola, podvozky, křídla dveří, měchy): det_<jméno>."""
    hotove = set()

    def dil(cesta, ohyb=False):
        jmeno = "det_" + os.path.basename(cesta)[:-4]
        if jmeno not in hotove:
            vysl, _, _ = preved(nacti(os.path.join(slozka, cesta)), False, ohyb)
            uloz(jmeno, vysl, [], [], {}, ohyb)
            hotove.add(jmeno)

    for v in katalog:
        for cl in v["clanky"]:
            d = cl["detail"]
            for k in ("karoserie", "skla", "interier"):
                dil(d[k])
            for q in d.get("kola", []) + d.get("podvozky", []):
                dil(q["fbx"])
            for dv in d.get("dvere", []):
                for kr in dv["kridla"]:
                    dil(kr["fbx"])
        for kl in v.get("klouby", []):
            dil(kl["mech"], True)
    print("dílů zblízka", len(hotove))


def main():
    shutil.rmtree(VYSTUP, ignore_errors=True)
    os.makedirs(VYSTUP)
    # vozy
    slozka = vybal("vozy", "ue/vozy")
    katalog = json.load(open(os.path.join(slozka, "katalog.json"), encoding="utf-8"))
    for v in katalog:
        for i, cl in enumerate(v["clanky"]):
            objs = nacti(os.path.join(slozka, cl["fbx"]))
            vysl, kola, dvere = preved(objs, True)
            uloz(f"vuz_{v['id']}_{i}", vysl, kola, dvere, {})
            print(v["id"], i, "kol", len(kola), "dveří", len(dvere), flush=True)
    json.dump(katalog, open(os.path.join(VYSTUP, "vozy_katalog.json"), "w"), ensure_ascii=False)
    dily(slozka, katalog)
    for f in ("pohyb.json", "linky.json"):
        shutil.copy(os.path.join(slozka, f), os.path.join(VYSTUP, "vozy_" + f))
    shutil.copy(os.path.join(slozka, "materialy.json"), os.path.join(VYSTUP, "vozy_materialy.json"))
    # vybavení zastávek
    try:
        slozka = vybal("zastavky", "ue/zastavky")
        kat = json.load(open(os.path.join(slozka, "katalog.json"), encoding="utf-8"))
        shutil.copy(os.path.join(slozka, "katalog.json"), os.path.join(VYSTUP, "zast_katalog.json"))
        shutil.copy(os.path.join(slozka, "materialy.json"), os.path.join(VYSTUP, "zast_materialy.json"))
        for f in sorted(os.listdir(os.path.join(slozka, "modely"))):
            if f.endswith(".fbx"):
                vysl, _, _ = preved(nacti(os.path.join(slozka, "modely", f)), False)
                uloz("zast_" + f[:-4], vysl, [], [], {})
        print("vybavení zastávek hotovo", len(kat) if hasattr(kat, "__len__") else "")
    except (subprocess.CalledProcessError, FileNotFoundError) as e:
        print("vybavení zastávek chybí:", e)


if __name__ == "__main__":
    main()
