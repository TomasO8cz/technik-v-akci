"""python3 postav.py [--nahled] [--cisty] id... : postaví vozy, uloží FBX, náhledy a záznam do katalogu."""
import sys, os, json, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tramvaje
try:
    import silnicni
except ImportError:
    silnicni = None
OUT = os.path.dirname(HERE)
VOZY = dict(getattr(tramvaje, "VOZY", {"45t": tramvaje.t45}))
if silnicni:
    VOZY.update(silnicni.VOZY)


def main():
    import export as E
    a = sys.argv[1:]
    nahled = "--nahled" in a
    tmp = os.environ.get("NAHLEDY", os.path.join(OUT, "nahledy"))
    ids = [x for x in a if not x.startswith("--")] or list(VOZY)
    for i in ids:
        t = time.time()
        v = VOZY[i]()
        E.reset()
        cl = []
        obs = []
        for k, c in enumerate(v.clanky):
            n = v.id if len(v.clanky) == 1 else f"{v.id}_{'abcdef'[k]}"
            xc = (c.x0 + c.x1) / 2
            ob = E.mesh_object(c.M, n, xc)
            E.save_fbx(ob, os.path.join(OUT, n + ".fbx"))
            d = dict(fbx=n + ".fbx", delka_cm=round((c.x1 - c.x0) * 100), mezera_cm=0)
            if k + 1 < len(v.clanky):
                d["mezera_cm"] = round((c.x0 - v.clanky[k + 1].x1) * 100)
            for key in ("podvozky", "napravy"):
                if key in c.info:
                    d[key + "_x_cm"] = [round((x - xc) * 100) for x in c.info[key]]
            d["trojuhelniku"] = len(ob.data.polygons)
            cl.append(d)
            obs.append((ob, xc))
        xf = (v.clanky[0].x0 + v.clanky[0].x1) / 2
        r = dict(id=v.id, typ=v.typ, nazev=v.nazev, delka_cm=round((v.clanky[0].x1 - v.clanky[-1].x0) * 100), clanky=cl)
        for key, val in v.info.items():
            if key.startswith("displej"):
                x, y, z, w, h = val
                r[key] = dict(x=round((x - xf) * 100), y=round(y * 100), z=round(z * 100), sirka=round(w * 100), vyska=round(h * 100))
            else:
                r[key] = val
        os.makedirs(os.path.join(OUT, "data"), exist_ok=True)
        json.dump(r, open(os.path.join(OUT, "data", v.id + ".json"), "w"), ensure_ascii=False, indent=1)
        print(v.id, "trojúhelníky", [c["trojuhelniku"] for c in cl], "materiály", [len(o.data.materials) for o, _ in obs], f"{time.time() - t:.1f} s", flush=True)
        if nahled:
            os.makedirs(tmp, exist_ok=True)
            for ob, xc in obs:
                ob.location.x = xc * 100
            x1, x0 = v.clanky[0].x1 * 100, v.clanky[-1].x0 * 100
            E.studio(int(os.environ.get("VZORKY", 16)))
            m = (x0 + x1) / 2
            LL = x1 - x0
            for name in os.environ.get("ZABERY", "bok,celo,zad").split(","):
                p = os.path.join(tmp, f"{v.id}.jpg" if name == "cely" else f"{v.id}_{name}.png")
                if name == "bok":
                    E.shot(p, (m, -3000, 260), (m, 0, 260), ortho=LL * 1.03, res=(1900, int(1900 * 620 / (LL * 1.03))))
                elif name == "celo":
                    E.shot(p, (x1 + 620, -620, 300), (x1 - 260, 0, 175), lens=38, res=(1300, 800))
                elif name == "zad":
                    E.shot(p, (x0 - 620, 620, 340), (x0 + 260, 0, 175), lens=38, res=(1300, 800))
                elif name == "cely":
                    E.shot(p, (x1 + 700 + LL * .12, -900 - LL * .25, 420), (m + LL * .13, 0, 150), lens=36, res=(1600, 800))
                elif name == "nahore":
                    E.shot(p, (x1 + 300, -900, 1100), (x1 - LL * .3, 0, 250), lens=32, res=(1300, 800))



def katalog():
    """Složí katalog.json z data/*.json v pevném pořadí."""
    r = []
    for i in VOZY:
        p = os.path.join(OUT, "data", i + ".json")
        if os.path.exists(p):
            r.append(json.load(open(p)))
    with open(os.path.join(OUT, "katalog.json"), "w") as f:
        f.write("[\n" + ",\n".join(json.dumps(x, ensure_ascii=False) for x in r) + "\n]\n")
    from vozy_lib import MATERIALY
    json.dump({k: dict(barva=a, drsnost=b, kov=c, svitivost=d) for k, (a, b, c, d) in MATERIALY.items()},
              open(os.path.join(OUT, "materialy.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
    katalog()
