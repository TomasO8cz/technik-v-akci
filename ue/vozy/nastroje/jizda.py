"""python3 jizda.py [id...]: vzorový výpočet polohy článků na trati jako pevného řetězu a jeho zkouška v zatáčkách.

Články se nikdy nekladou nezávisle podle ujeté dráhy. Vedoucí článek stojí na trati dvěma body, každý další začíná
přesně v ose kloubu předchozího a na trati se hledá jen jeho podvozek. Vzdálenosti os se proto nemohou změnit,
ani když má trasa nepřesně spočítanou délku. Postup pro každý vůz je v katalog.json v "razeni"."""
import json, math, os, sys
import numpy as np
OUT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROZVOR = 90.0          # polovina rozvoru podvozku: článek s jediným pevným podvozkem se řídí jeho nápravami


def razeni(r):
    """Pořadí a způsob pokládání článků: [{clanek, zpusob, ...}] podle opor (podvozky, nápravy)."""
    cl = r["clanky"]
    op = [sorted(c.get("podvozky_x_cm") or c.get("napravy_x_cm") or [], reverse=True) for c in cl]
    n = len(cl)
    if n == 1:
        return [dict(clanek=0, zpusob="na_trati", body_cm=[op[0][0], op[0][-1]])]
    dva = [k for k in range(n) if len(op[k]) == 2]
    v = dva[0] if dva else 0
    b = op[v] if dva else [op[v][0] + ROZVOR, op[v][0] - ROZVOR]
    o = [dict(clanek=v, zpusob="na_trati", body_cm=[float(x) for x in b])]
    for rada in (range(v + 1, n), range(v - 1, -1, -1)):
        d = 1 if rada.step > 0 else -1
        k = v + d
        while 0 <= k < n:
            if op[k]:
                o.append(dict(clanek=k, zpusob="za_kloub", soused=k - d, bod_cm=float(op[k][0])))
                k += d
            else:                                    # článek bez podvozku visí mezi dvěma sousedy
                m = k + d
                o.append(dict(clanek=m, zpusob="pres_clanek", pres=k, soused=k - d, body_cm=[op[m][0] + ROZVOR, op[m][0] - ROZVOR]))
                o.append(dict(clanek=k, zpusob="mezi_klouby", sousedi=[k - d, m]))
                k += 2 * d
    return o


class Trasa:
    """Lomená čára; At(s) jako ve hře. Len může být i nepřesné, na pevnost řetězu to nemá vliv."""
    def __init__(s, P, Len=None):
        s.P = np.asarray(P, float)
        s.L = np.r_[0, np.cumsum(np.hypot(*np.diff(s.P, axis=0).T))] if Len is None else np.asarray(Len, float)

    def at(s, x):
        i = int(np.clip(np.searchsorted(s.L, x, "right") - 1, 0, len(s.P) - 2))
        return s.P[i] + (s.P[i + 1] - s.P[i]) * (x - s.L[i]) / max(s.L[i + 1] - s.L[i], 1e-6)


def najdi(f, s, krok=60.0):
    """Kořen rostoucí funkce f(s) poblíž s: rozšířit meze, pak půlit."""
    a, b = s - krok, s + krok
    for _ in range(40):
        if f(a) > 0: a -= krok
        elif f(b) < 0: b += krok
        else: break
    for _ in range(40):
        m = (a + b) / 2
        if f(m) < 0: a = m
        else: b = m
    return (a + b) / 2


def poloz(r, T, celo):
    """Polohy článků (x, y, yaw ve stupních, Y doprava), když je čelo vozu na dráze celo (cm)."""
    cl, kl = r["clanky"], r.get("klouby", [])
    n = len(cl)
    stred = [0.0] * n                                # dráha středu článku na rovné trati
    s = celo
    for k, c in enumerate(cl):
        stred[k] = s - c["delka_cm"] / 2
        s -= c["delka_cm"] + c["mezera_cm"]
    osa = lambda k, m: kl[min(k, m)]["osa_predni_cm" if k < m else "osa_zadni_cm"][0]      # osa kloubu mezi k a m v souřadnicích článku k
    Q = [None] * n

    def z_bodu(A, xa, B, xb):
        """Článek, jehož body xa > xb leží v A a B."""
        e = (A - B) / np.hypot(*(A - B))
        return np.array([*(A - e * xa), math.degrees(math.atan2(e[1], e[0]))])

    def bod(k, x):
        a = math.radians(Q[k][2])
        return Q[k][:2] + x * np.array([math.cos(a), math.sin(a)])

    def na_trati(sA, xa, xb):
        A = T.at(sA)
        sB = -najdi(lambda q: np.hypot(*(A - T.at(-q))) - (xa - xb), -(sA - (xa - xb)))
        return z_bodu(A, xa, T.at(sB), xb)
    for q in r["razeni"]:
        k = q["clanek"]
        if q["zpusob"] == "na_trati":
            xa, xb = q["body_cm"]
            Q[k] = na_trati(stred[k] + xa, xa, xb)
        elif q["zpusob"] == "za_kloub":
            J, xj, x = bod(q["soused"], osa(q["soused"], k)), osa(k, q["soused"]), q["bod_cm"]
            sg = 1 if x > xj else -1                 # podvozek je před kloubem / za kloubem
            s = sg * najdi(lambda t: np.hypot(*(T.at(sg * t) - J)) - abs(x - xj), sg * (stred[k] + x))
            Q[k] = z_bodu(T.at(s), x, J, xj) if sg > 0 else z_bodu(J, xj, T.at(s), x)
        elif q["zpusob"] == "pres_clanek":
            m, p = q["soused"], q["pres"]
            J, L = bod(m, osa(m, p)), abs(osa(p, m) - osa(p, k))
            xa, xb = q["body_cm"]
            sg = 1 if k < m else -1

            def f(t):
                Q[k] = na_trati(sg * t, xa, xb)
                return np.hypot(*(bod(k, osa(k, p)) - J)) - L
            f(najdi(f, sg * (stred[k] + xa)))
        else:                                        # mezi_klouby
            a, b = sorted(q["sousedi"])
            Q[k] = z_bodu(bod(a, osa(a, k)), osa(k, a), bod(b, osa(b, k)), osa(k, b))
    return Q


def oblouk(R, uhel=90, sum_=0.0, seed=1):
    """Rovně 60 m, oblouk vpravo, protioblouk, rovně; body po 1 m. sum_ = náhodné posuny bodů (cm)."""
    p, a, P = np.zeros(2), 0.0, [np.zeros(2)]
    for d, k in ((6000, 0), (R * math.radians(uhel), 1 / R), (R * math.radians(uhel), -1 / R), (8000, 0)):
        n = max(1, round(d / 100))
        for _ in range(n):
            a += k * d / n / 2
            p = p + d / n * np.array([math.cos(a), math.sin(a)]); a += k * d / n / 2
            P.append(p)
    P = np.array(P)
    return P + np.random.default_rng(seed).normal(0, sum_, P.shape) if sum_ else P


def zkouska(r):
    """Projede zatáčkou i trasou s chybnou délkou; vrátí největší chybu vzdálenosti os, úhel kloubu a nejmenší mezeru měchu."""
    R = 1800 if r["typ"] == "tram" else 1250
    kl = r["klouby"]
    e, uhel, skok = 0, 0, 0
    P = oblouk(R)
    dobra = Trasa(P)
    spatna = Trasa(oblouk(R, sum_=8.0), dobra.L)     # posunuté body, ale původní délky: chyba, která ve hře roztahovala kloub
    for T in (dobra, spatna):
        minule = None
        for s in np.arange(4500, dobra.L[-1] - 200, 50):
            Q = poloz(r, T, s)
            u = []
            for q in kl:
                a, b = q["clanky"]
                f = lambda k, x: Q[k][:2] + x * np.array([math.cos(math.radians(Q[k][2])), math.sin(math.radians(Q[k][2]))])
                e = max(e, np.hypot(*(f(a, q["osa_predni_cm"][0]) - f(b, q["osa_zadni_cm"][0]))))
                u.append((Q[b][2] - Q[a][2] + 180) % 360 - 180)
            if T is dobra:
                uhel = max(uhel, max(map(abs, u)))
    m = min(q["delka_mechu_cm"] - 2 * 125 * math.tan(math.radians(uhel / 2)) for q in kl)
    return e, uhel, m, R


if __name__ == "__main__":
    ids = sys.argv[1:]
    chyb = 0
    for r in json.load(open(os.path.join(OUT, "katalog.json"))):
        if "klouby" in r and (not ids or r["id"] in ids):
            e, u, m, R = zkouska(r)
            ok = e < .01 and m > 5
            chyb += not ok
            print(f"{r['id']:9} {len(r['clanky'])} články, poloměr {R / 100:4.1f} m: rozchod os kloubu nejvýš {e:.4f} cm, úhel kloubu do {u:4.1f}°, měch na vnitřní straně aspoň {m:4.0f} cm  {'v pořádku' if ok else 'CHYBA'}")
    sys.exit(bool(chyb))
