"""python3 pohyb.py id... : data pro nastupování, chůzi uvnitř, sezení a převzetí řízení -> ../data/<id>_pohyb.json a ../pohyb.json.

Všechno je v soustavě Unrealu vůči počátku článku (cm, X dopředu, Y doprava, Z nahoru, yaw po směru hodin).
Součástí je zkouška chůzí: postava o poloměru R musí z každých dveří dojít ke každému sedadlu, ke kabině a všemi klouby."""
import sys, os, json, time, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from scipy import ndimage
import postav
from postav import OUT, VOZY
import detail as D

R, SCHOD, KROK = 20.0, 40.0, 2.5      # poloměr postavy uvnitř, nejvyšší schod, krok mřížky (cm)


def clanky(v):
    """Interiéry článků převedené do soustavy Unrealu."""
    casti, _ = D.rozloz(v)
    o = []
    for k, (c, _, z) in enumerate(casti):
        I = v.interiery[k]
        xs = (c.M.zdroj or (c.M, None))[1]
        ot = D.otoceni(xs)
        xc = (c.x0 + c.x1) / 2

        def ob(x0, x1, y0, y1):
            a, b = ot(x0, y0)[:2], ot(x1, y1)[:2]
            xx, yy = sorted((round((a[0] - xc) * 100, 1), round((b[0] - xc) * 100, 1))), sorted((round(-a[1] * 100, 1), round(-b[1] * 100, 1)))
            return [*xx, *yy]
        cm = lambda t: round(t * 100, 1)
        d = dict(podlaha_cm=[[*ob(*q[:4]), cm(q[4])] for q in I.poch],
                 prekazky=[dict(druh=q[6], box_cm=[*ob(*q[:4]), cm(q[4]), cm(q[5])]) for q in I.prek],
                 tyce_cm=[[round((ot(x, y)[0] - xc) * 100, 1), round(-ot(x, y)[1] * 100, 1)] for x, y in I.svisle])
        d["dvere"] = z["dvere"]
        d["sedadla"] = z["sedadla_cm"]
        if hasattr(I, "stani"):
            (x, y, h, a), zo = I.stani
            X, Y, A = ot(x, y, a)
            d["kabina"] = dict(konec="A" if k == 0 else "B", ridic_cm=z["ridic_cm"], stani_cm=[cm(X - xc), cm(-Y), cm(h), int(-A) % 360], zona_cm=ob(*zo))
        d["polosirka"] = I.S.w * 100
        d["mez"] = [(c.x0 - xc) * 100, (c.x1 - xc) * 100]
        o.append((c, d))
    return o


def zkouska(v, cl):
    """Mřížka přes celý (rovný) vůz: výška podlahy, překážky, zaplavení od dveří. Doplní přístupová místa, vrátí nálezy."""
    X0, X1 = v.clanky[-1].x0 * 100, v.clanky[0].x1 * 100
    nx, ny = int((X1 - X0) / KROK) + 1, int(320 / KROK) + 1
    gx, gy = X0 + np.arange(nx) * KROK, -160 + np.arange(ny) * KROK
    Z = np.full((nx, ny), np.nan)
    plno = np.zeros((nx, ny), bool)
    sl = lambda g, a, b: slice(int(np.searchsorted(g, a - .01)), int(np.searchsorted(g, b + .01)))
    osy = [q["x"] * 100 for q in v.osy]
    for k, (c, d) in enumerate(cl):
        xc = (c.x0 + c.x1) * 50
        lo, hi = osy[k] if k < len(osy) else X0, osy[k - 1] if k else X1
        for x0, x1, y0, y1, z in d["podlaha_cm"]:       # platí poslední obdélník
            Z[sl(gx, max(x0 + xc, lo), min(x1 + xc, hi)), sl(gy, y0, y1)] = z
    for k, (c, d) in enumerate(cl):
        xc = (c.x0 + c.x1) * 50
        for q in d["prekazky"]:
            x0, x1, y0, y1, z0, z1 = q["box_cm"]
            s = sl(gx, x0 + xc, x1 + xc), sl(gy, y0, y1)
            zz = np.nan_to_num(Z[s], nan=1e9)
            plno[s] |= (z1 > zz + 25) & (z0 < zz + 170)
        for x, y in d["tyce_cm"]:
            plno[sl(gx, x + xc - 1.7, x + xc + 1.7), sl(gy, y - 1.7, y + 1.7)] = True
    volno = ~plno & ~np.isnan(Z)
    # mimo vůz se nesmí, ale okraj dveří nevadí: vzdálenost se měří jen od překážek
    dist = ndimage.distance_transform_edt(~plno) * KROK
    volno &= dist >= R
    nalezy = []
    # schody: sousední buňky s rozdílem do SCHOD jsou spojené
    lab = np.zeros((nx, ny), int)
    uroven = np.unique(Z[volno])
    n = 0
    for u in uroven:
        L, m = ndimage.label(volno & (Z == u))
        lab[L > 0] = L[L > 0] + n
        n += m
    par = list(range(n + 1))

    def koren(i):
        while par[i] != i:
            par[i] = par[par[i]]; i = par[i]
        return i
    for a, b, za, zb in ((lab[1:], lab[:-1], Z[1:], Z[:-1]), (lab[:, 1:], lab[:, :-1], Z[:, 1:], Z[:, :-1])):
        ok = (a > 0) & (b > 0) & (a != b) & (np.abs(np.nan_to_num(za) - np.nan_to_num(zb)) <= SCHOD)
        for i, j in set(zip(a[ok].tolist(), b[ok].tolist())):
            par[koren(i)] = koren(j)
    kor = np.array([koren(i) for i in range(n + 1)])[lab]
    kor[lab == 0] = -1
    # každé dveře: místo venku, uvnitř a zda vedou do téhož prostoru
    hlavni = np.bincount(kor[kor > 0]).argmax()
    body = np.argwhere(kor == hlavni)
    P = np.c_[gx[body[:, 0]], gy[body[:, 1]]]
    PZ = Z[body[:, 0], body[:, 1]]

    def nejbliz(x, y, k, dy=1.0):
        q = np.hypot(P[:, 0] - x, (P[:, 1] - y) * dy)
        i = int(q.argmin())
        c = cl[k][0]
        return [round(P[i, 0] - (c.x0 + c.x1) * 50, 1), round(P[i, 1], 1), round(float(PZ[i]), 1)], float(np.hypot(*(P[i] - (x, y))))
    for k, (c, d) in enumerate(cl):
        xc = (c.x0 + c.x1) * 50
        for q in d["dvere"]:
            sg = 1 if q["strana"] == "R" else -1
            x = sum(q["x_cm"]) / 2
            w = d["polosirka"]
            q["venku_cm"] = [round(x, 1), round(sg * (w + 45), 1), 0]
            q["uvnitr_cm"], r = nejbliz(x + xc, sg * (w - 45), k)
            q["zavreno_box_cm"] = [q["x_cm"][0], q["x_cm"][1], *sorted((round(sg * (w - 6), 1), round(sg * (w + 5), 1))), q["prah_cm"], q["prah_cm"] + 200]
            # průchod dveřmi: v ose dveří se z venku dostanu na hlavní prostor
            i = int(np.argmin(np.abs(gx - x - xc)))
            jj = np.where(kor[max(i - 6, 0):i + 7] == hlavni)[1]
            dos = (gy[jj] * sg).max() if len(jj) else -999
            q["pruchozi"] = bool(dos > w - 32 and r < 45)
            if not q["pruchozi"]:
                nalezy.append(f"článek {k}: dveře {q['strana']} {q['x_cm']} nejsou průchozí (dosah {dos:.0f} z {w:.0f}, {r:.0f} cm)")
        S = [q["box_cm"] for q in d["prekazky"] if q["druh"] == "sedadlo"]
        for i, a in enumerate(S):
            for b in S[:i]:
                if min(a[1], b[1]) - max(a[0], b[0]) > 9 and min(a[3], b[3]) - max(a[2], b[2]) > 4:
                    nalezy.append(f"článek {k}: sedadla se kříží u x {a[0]:.0f}, y {a[2]:.0f}")
        pr = []
        for s in d["sedadla"]:
            m, r = nejbliz(s[0] + xc, s[1], k)
            if r > 130:
                nalezy.append(f"článek {k}: k sedadlu {s} je {r:.0f} cm")
            pr.append(m)
        d["sedadla_pristup_cm"] = pr
        if "kabina" in d:
            x, y, z, _ = d["kabina"]["stani_cm"]
            m, r = nejbliz(x + xc, y, k)
            if r > 30:
                nalezy.append(f"článek {k}: místo u kabiny je {r:.0f} cm od pochozí plochy")
            d["kabina"]["stani_cm"][:3] = m
            a, b, e, f = d["kabina"]["zona_cm"]
            if not (a <= m[0] <= b and e <= m[1] <= f):
                nalezy.append(f"článek {k}: místo u kabiny mimo zónu")
        if k + 1 < len(cl) and not ((np.abs(P[:, 0] - osy[k]) < 5)).any():
            nalezy.append(f"kloub {k}: neprůchozí")
    return nalezy, (gx, gy, Z, plno, kor == hlavni)


def zapis(v):
    cl = clanky(v)
    nalezy, mrizka = zkouska(v, cl)
    out = []
    for c, d in cl:
        o = dict(podlaha_cm=d["podlaha_cm"], prekazky=d["prekazky"], tyce_cm=d["tyce_cm"],
                 dvere=[{a: q[a] for a in ("strana", "x_cm", "prah_cm", "venku_cm", "uvnitr_cm", "zavreno_box_cm")} for q in d["dvere"]],
                 sedadla_cm=d["sedadla"], sedadla_pristup_cm=d["sedadla_pristup_cm"])
        if "kabina" in d:
            o["kabina"] = d["kabina"]
        out.append(o)
    json.dump(dict(id=v.id, clanky=out), open(os.path.join(OUT, "data", v.id + "_pohyb.json"), "w"), ensure_ascii=False)
    return nalezy, cl, mrizka


def spoj():
    r = {}
    for i in VOZY:
        p = os.path.join(OUT, "data", i + "_pohyb.json")
        if os.path.exists(p):
            r[i] = json.load(open(p))["clanky"]
    with open(os.path.join(OUT, "pohyb.json"), "w") as f:
        f.write("{\n" + ",\n".join(f'"{k}": {json.dumps(x, ensure_ascii=False)}' for k, x in r.items()) + "\n}\n")


if __name__ == "__main__":
    chyb = 0
    for i in [a for a in sys.argv[1:] if not a.startswith("--")]:
        t = time.time()
        n, cl, _ = zapis(VOZY[i]())
        chyb += len(n)
        print(f"{i:9} sedadel {sum(len(d['sedadla']) for _, d in cl):3d}  dveří {sum(len(d['dvere']) for _, d in cl):2d}  překážek {sum(len(d['prekazky']) for _, d in cl):3d}  {time.time() - t:4.0f} s  {'; '.join(n) if n else 'všude se dá dojít'}", flush=True)
    spoj()
    sys.exit(bool(chyb))
