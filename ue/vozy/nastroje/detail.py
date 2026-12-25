"""python3 detail.py id... : rozložený model zblízka (karoserie, skla, interiér, křídla dveří) a společné díly (kola, podvozky).

Výstup: ../detail/*.fbx, ../dily/*.fbx a záznam "detail" v ../data/<id>.json. Polohy v katalogu jsou v souřadnicích Unrealu
(cm, X dopředu, Y doprava, Z nahoru, yaw po směru hodinových ručiček shora) vůči počátku článku."""
import sys, os, json, time, math, hashlib
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import postav
from postav import OUT, VOZY
from vozy_lib import Mesh, _road_wheel, _dvojkoli, _ram_podvozku
from interier import Interier
from interiery import INTERIERY
import mech as Me
from jizda import razeni

DET, DILY = os.path.join(OUT, "detail"), os.path.join(OUT, "dily")


def kolo(k):
    M = Mesh()
    if k["druh"] == "kolo":
        R, tw, twin, rim = k["klic"]
        _road_wheel(M, 0, k["strana"], .045, R, tw, twin, rim)
        n = f"kolo_{round(R * 1000)}{'_dvoj' if twin else ''}{'' if rim == 'kov' else '_' + rim}_{'L' if k['strana'] > 0 else 'P'}"
    else:
        R, mat, g = k["klic"]
        _dvojkoli(M, [0], R, mat, g)
        n = f"dvojkoli_{round(R * 1000)}{'' if mat == 'kov' else '_tmave'}"
    M.v = [(a, b, c - R) for a, b, c in M.v]
    return n, M


def podvozek(p):
    base, R, frame, g = p["klic"]
    M = Mesh()
    _ram_podvozku(M, 0, base, R, frame, g)
    return f"podvozek_{round(base * 100)}_{round(R * 1000)}", M


def zavesy(M, posledni, tram=True):
    """Pro každé křídlo osa otáčení a klíčové polohy otevírání (souřadnice modelu, y doleva)."""
    o = []
    for j, (sd, q, i) in enumerate(M.kridla):
        S = i["S"]
        z = (i["z0"] + i["z1"]) / 2
        h, v = S._inv_side(np.array([i["x0"], i["x1"]]), np.array([z, z]))
        (xa, ya, _), (xb, yb, _) = S.pos(h, v, sd)
        n, p, w = i["pocet"], i["poradi"], abs(xb - xa)
        sg = sd                                       # ven = sg * y
        druh = i["druh"]
        if not tram and druh == "posuvne":            # autobusy a trolejbusy: křídla se otáčejí dovnitř ke krajům
            druh = "dovnitr"
        if druh == "skladaci" and n < 3 or druh == "dovnitr" and n == 1:
            druh = "dovnitr"
        def bod(t, dx, dy, a):
            return dict(t=t, d=(dx, dy), a=a)
        if druh == "posuvne":
            piv = (xa, ya)
            sm = (-1 if p < n / 2 else 1) if n > 1 else (1 if posledni else -1)
            kl = [bod(0, 0, 0, 0), bod(.25, sm * .02, sg * .07, 0), bod(1, sm * (w - .03), sg * .07, 0)]
        elif druh == "dovnitr":
            vl = p == 0
            piv = (xa, ya - sg * .04) if vl else (xb, yb - sg * .04)
            kl = [bod(t, 0, 0, (-sg if vl else sg) * 86 * t) for t in (0, 1)]
        else:                                         # skládací dvojice
            par = (0, 1) if p < 2 and not (n == 3 and p == 2) else (n - 1, n - 2)
            vl = par[0] == 0
            if p == par[0]:
                piv = (xa, ya - sg * .02) if vl else (xb, yb - sg * .02)
                kl = [bod(t, 0, 0, (-sg if vl else sg) * 80 * t) for t in (0, 1)]
            else:
                piv = (xa, ya - sg * .02) if vl else (xb, yb - sg * .02)
                s = 1 if vl else -1
                kl = []
                for t in (0, .25, .5, .75, 1):
                    th = math.radians(80 * t)
                    kl.append(bod(t, s * w * (math.cos(th) - 1), -sg * w * math.sin(th), (sg if vl else -sg) * 80 * t))
            if n == 3 and p == 2:
                piv = (xb, yb - sg * .02)
                kl = [bod(t, 0, 0, sg * 86 * t) for t in (0, 1)]
        o.append((i, piv, kl))
    return o


def otoceni(xs):
    """Převod do otočeného článku: (x, y, úhel) kolem svislé osy v xs."""
    return (lambda x, y, a=0: (x, y, a)) if xs is None else (lambda x, y, a=0: (2 * xs - x, -y, a + 180))


def osy_kloubu(v, Is):
    """Kloub mezi článkem k a k + 1: osa uprostřed mezery, výška podlahy, parametry měchu. Zapíše je i do interiérů obou článků."""
    o = []
    for k, (a, b) in enumerate(zip(v.clanky[:-1], v.clanky[1:])):
        xo = (a.x0 + b.x1) / 2
        q = []
        for c, I, x in ((a, Is[k], a.x0), (b, Is[k + 1], b.x1)):
            M, xs = c.M.zdroj or (c.M, None)
            zd = x if xs is None else 2 * xs - x      # totéž místo ve zdrojové síti
            r = next(r for r in M.klouby if abs(r["xa"] - zd) < .03)
            q.append((I, zd, xo if xs is None else 2 * xs - xo, r, I.zf(zd), I.k.get("pruchod", .66), r["mat"]))
        zk = min(t[4] for t in q)
        tocna = 0 if q[0][4] <= q[1][4] else 1        # točna patří článku s nižší podlahou
        for j, (I, zd, xz, r, z, wo, _) in enumerate(q):
            I.osy[zd] = dict(x=xz, z=zk, tocna=j == tocna)
        r = q[0][3]
        wo = min(t[5] for t in q)
        ram = next((("bila", abs(t["xb"] - t["xa"])) for M in (a.M, b.M) for t in M.klouby if t["mat"] == "bila"), None)
        zs = min(min(t[4] + 2.08, t[0].z_strop - .04) for t in q)
        o.append(dict(k=k, x=xo, L=a.x0 - b.x1, w=r["w"], z0=r["z0"], z1=r["z1"], r=r["r"], mat=r["mat"], wo=wo, zp=zk - .01, zs=zs, zk=zk, ram=ram))
    return o


def rozloz(v):
    """Postaví interiéry a rozdělí vůz na díly: [(článek, díly, záznam)]."""
    sp = INTERIERY[v.id]
    kridla, out = {}, []
    Is = []
    for k, c in enumerate(v.clanky):
        M, xs = c.M.zdroj or (c.M, None)
        Is.append(Interier(M, sp[min(k, len(sp) - 1)], c.info))
    v.osy, v.interiery = osy_kloubu(v, Is), Is
    for k, c in enumerate(v.clanky):
        zdroj, xs = c.M.zdroj or (c.M, None)
        M = zdroj
        I = Is[k].postav()
        ot = otoceni(xs)
        def sit(f):
            K = M.cast(f)
            if xs is not None:
                K.v = [(2 * xs - x, -y, z) for x, y, z in K.v]
                K.n = [np.array((-n[0], -n[1], n[2])) for n in K.n]
            return K
        xc = (c.x0 + c.x1) / 2
        n = v.id if len(v.clanky) == 1 else f"{v.id}_{'abcdef'[k]}"
        d = dict(karoserie=(n + "_kar", sit(lambda t: t in ("kar", "+kar")), xc), skla=(n + "_sklo", sit(lambda t: t == "sklo"), xc),
                 interier=(n + "_int", sit(lambda t: t == "+int"), xc))
        ue = lambda x, y, z: [round((x - xc) * 100, 1), round(-y * 100, 1), round(z * 100, 1)]
        kola = []
        for q in M.kola:
            nm, K = kolo(q if xs is None else dict(q, strana=-q["strana"]))
            x, y, _ = ot(q["x"], q["y"])
            z = dict(dil=nm, sit=K, poloha_cm=ue(x, y, q["r"]), polomer_cm=round(q["r"] * 100, 1))
            if "podvozek" in q:
                z["podvozek"] = q["podvozek"]
            else:
                z["ridici"] = False
            kola.append(z)
        if v.typ != "tram" and k == 0 and kola:       # přední náprava silničních vozů zatáčí
            mx = max(z["poloha_cm"][0] for z in kola)
            for z in kola:
                z["ridici"] = abs(z["poloha_cm"][0] - mx) < 1
        podv = []
        for q in M.podvozky:
            nm, K = podvozek(q)
            podv.append(dict(dil=nm, sit=K, poloha_cm=ue(ot(q["x"], 0)[0], 0, 0)))
        dv = {}
        for j, (i, piv, kl) in enumerate(zavesy(M, k == len(v.clanky) - 1 and xs is None, v.typ == "tram")):
            K = sit(lambda t: t in (f"dv{j}", f"+dv{j}"))
            px, py, _ = ot(*piv)
            K.v = [(a - px, b - py, z) for a, b, z in K.v]
            otisk = hashlib.md5(json.dumps(sorted((*np.round(np.array(p) * 500).astype(int).tolist(), m) for p, m in zip(K.v[::3], K.m))).encode()).hexdigest()
            nm = kridla.setdefault(otisk, (f"{v.id}_dv{len(kridla) + 1}", K))[0]
            s = 1 if xs is None else -1
            st = i["strana"] if xs is None else "RL"["LR".index(i["strana"])] if False else {"L": "R", "R": "L"}[i["strana"]] if xs is not None else i["strana"]
            x0, x1 = sorted(ot(x, 0)[0] for x in i["dvere"])
            z = dv.setdefault((st, x0, x1), dict(strana=st, x_cm=[round((x0 - xc) * 100), round((x1 - xc) * 100)], prah_cm=round(i["z0"] * 100), kridla=[]))
            z["kridla"].append(dict(dil=nm, poloha_cm=ue(px, py, 0),
                                    otevreni=[dict(t=b["t"], posun_cm=[round(s * b["d"][0] * 100, 1), round(-s * b["d"][1] * 100, 1), 0], yaw=round(-b["a"], 1)) for b in kl]))
        sed = []
        for x, y, z, a in I.sed:
            X, Y, A = ot(x, y, a)
            sed.append([*[round(t) for t in ue(X, Y, z)], int(-A) % 360])
        zaznam = dict(kola=kola, podvozky=podv, dvere=sorted(dv.values(), key=lambda q: -q["x_cm"][0]),
                      podlaha_cm=sorted([sorted((round((ot(max(a, c0), 0)[0] - xc) * 100), round((ot(min(b, c1), 0)[0] - xc) * 100))) + [round(z * 100)] for c0, c1 in [(I.S.x0, I.S.x1)] for a, b, z in I.podl if b > c0 and a < c1]),
                      sedadla_cm=sed)
        if hasattr(I, "ridic"):
            X, Y, A = ot(I.ridic[0], I.ridic[1], I.ridic[3])
            zaznam["ridic_cm"] = [*[round(t) for t in ue(X, Y, I.ridic[2])], int(-A) % 360]
        out.append((c, d, zaznam))
    return out, kridla


def klouby(v, r):
    """Uloží měchy a vrátí záznam kloubů: osa v soustavě obou článků, pevné vzdálenosti, měch, průchod."""
    hot, o = {}, []
    for q in v.osy:
        k = q["k"]
        a, b = v.clanky[k], v.clanky[k + 1]
        par = tuple(round(q[t], 3) for t in ("L", "w", "z0", "z1", "r", "wo", "zp", "zs")) + (q["mat"], q["ram"])
        if par not in hot:
            nm = f"{v.id}_mech{len(hot) + 1}"
            M, U = Me.mech(q["L"], q["w"], q["z0"], q["z1"], q["r"], q["mat"], q["wo"] + .10, q["zp"], q["zs"], q["ram"])
            ob, ao = Me.objekt(M, U, nm)
            Me.uloz(ob, ao, os.path.join(DET, nm + ".fbx"))
            hot[par] = (nm, len(ob.data.polygons))
        xa, xb = (a.x0 + a.x1) / 2, (b.x0 + b.x1) / 2
        o.append(dict(clanky=[k, k + 1], osa_predni_cm=[round((q["x"] - xa) * 100, 1), 0, 0], osa_zadni_cm=[round((q["x"] - xb) * 100, 1), 0, 0],
                      roztec_pocatku_cm=round((xa - xb) * 100, 1), delka_mechu_cm=round(q["L"] * 100, 1),
                      mech=f"detail/{hot[par][0]}.fbx", trojuhelniku=hot[par][1], podlaha_cm=round(q["zk"] * 100), pruchod_cm=[round(2 * q["wo"] * 100), round((q["zs"] - q["zk"]) * 100)]))
    return o


def main():
    import export as E
    a = sys.argv[1:]
    ids = [x for x in a if not x.startswith("--")]
    os.makedirs(DET, exist_ok=True); os.makedirs(DILY, exist_ok=True)
    for i in ids:
        t = time.time()
        v = VOZY[i]()
        casti, kridla = rozloz(v)
        E.reset()
        pj = os.path.join(OUT, "data", i + ".json")
        r = json.load(open(pj))
        r.pop("klouby", None)
        for f in os.listdir(DET):
            if f.startswith(i + "_") and f.endswith(".fbx") and not any(o != i and o.startswith(i) and f.startswith(o + "_") for o in VOZY):
                os.remove(os.path.join(DET, f))
        hot, soucet = {}, []
        def uloz(slozka, nm, K, xc=0.0):
            if nm not in hot:
                ob = E.mesh_object(K, nm, xc)
                p = os.path.join(slozka, nm + ".fbx")
                if slozka == DET or not os.path.exists(p):      # společné díly se nepřepisují
                    E.save_fbx(ob, p)
                hot[nm] = ob
            return hot[nm]
        for nm, K in kridla.values():
            uloz(DET, nm, K)
        for cz, (c, d, z) in zip(r["clanky"], casti):
            det = {}
            tri = {}
            for key, (nm, K, xc) in d.items():
                if not K.f:
                    continue
                ob = uloz(DET, nm, K, xc)
                det[key] = f"detail/{nm}.fbx"; tri[key] = len(ob.data.polygons)
            for key in ("kola", "podvozky"):
                for q in z[key]:
                    uloz(DILY, q["dil"], q.pop("sit"))
                    q["fbx"] = f"dily/{q.pop('dil')}.fbx"
            for q in z["dvere"]:
                for w in q["kridla"]:
                    w["fbx"] = f"detail/{w.pop('dil')}.fbx"
            det.update(z)
            det["trojuhelniku"] = tri
            cz["detail"] = det
            soucet.append(tri)
        if v.osy:
            r["klouby"] = klouby(v, r)
        r["razeni"] = razeni(r)
        json.dump(r, open(pj, "w"), ensure_ascii=False, indent=1)
        print(i, soucet, "křídel", len(kridla), "sedadel", sum(len(z["sedadla_cm"]) for _, _, z in casti), f"{time.time() - t:.1f} s", flush=True)
    postav.katalog()


if __name__ == "__main__":
    main()
