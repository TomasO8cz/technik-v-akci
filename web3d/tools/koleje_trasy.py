"""Trasy tramvají po kolejích přepočítané podle tvaru linky z jízdního řádu.

Některé trasy z koleje.json vedou jinudy než linka (objížďka přes jinou ulici, smyčka navíc).
Pro ty se cesta grafem kolejí hledá znovu: zastávku po zastávce, se co nejmenší odchylkou od tvaru.
"""
import heapq
import math

import numpy as np

MEZ = 14.0   # trasa, která se od tvaru linky vzdálí víc, se přepočítá [m]


def husto(p, krok=4.0):
    out = [p[0]]
    for a, b in zip(p[:-1], p[1:]):
        n = max(1, int(math.ceil(math.dist(a, b) / krok)))
        out += [a + (b - a) * (i / n) for i in range(1, n + 1)]
    return np.array(out)


def delky(p):
    return np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])


def vzdal(body, linie):
    a, e = linie[:-1], np.diff(linie, axis=0)
    l2 = np.maximum((e ** 2).sum(1), 1e-9)
    q = body[:, None, :] - a[None, :, :]
    u = np.clip((q * e[None]).sum(2) / l2, 0, 1)
    return np.sqrt(((q - e[None] * u[:, :, None]) ** 2).sum(2)).min(1)


class Sit:
    def __init__(self, hrany):
        self.g, self.L, self.dal = {}, {}, {}
        self.pred = {}
        for k, h in enumerate(hrany):
            p = np.cumsum(np.array(h[5], float).reshape(-1, 3), axis=0)[:, :2] / 10
            for o in (0, 1):
                if o and h[0] == 1:
                    continue
                e = 2 * k + o
                q = husto(p[::-1] if o else p)
                self.g[e], self.L[e] = q, delky(q)
                self.dal[e] = h[3] if o else h[4]
        for e, ds in self.dal.items():
            for f in ds:
                self.pred.setdefault(f, []).append(e)
        self.ids = np.concatenate([[e] * len(q) for e, q in self.g.items()])
        self.body = np.concatenate(list(self.g.values()))

    def cesta_bodu(self, edges):
        return np.concatenate([self.g[e] for e in edges])

    def kandidati(self, bod, smer):
        """Místa na kolejích do 14 m od bodu se stejným směrem jízdy: [(hrana, s)]."""
        blizko = np.unique(self.ids[((self.body - bod) ** 2).sum(1) < 14 ** 2])
        out = []
        for e in blizko:
            q = self.g[int(e)]
            d = ((q - bod) ** 2).sum(1)
            i = int(np.argmin(d))
            v = q[min(i + 2, len(q) - 1)] - q[max(i - 2, 0)]
            if float(v @ smer) > 0.75 * (np.linalg.norm(v) or 1):
                out.append((int(e), float(self.L[int(e)][i]), math.sqrt(d[i])))
        return out


def usek(shape, s, a, b):
    m = (s >= a - 80) & (s <= b + 80)
    return shape[m]


def najdi(sit, shape, zast):
    """Vrací (hrany, zacatek, s_zastavek) nebo None."""
    shape = husto(shape, 12.0)
    ss = delky(shape)
    proj, od = [], 0
    for z in zast:
        m = (ss >= od) & (ss <= od + 2500)
        d = ((shape - z) ** 2).sum(1)
        d[~m] = np.inf
        i = int(np.argmin(d))
        proj.append(i)
        od = ss[i]
    cile = []
    for i in proj:
        a, b = shape[max(i - 2, 0)], shape[min(i + 2, len(shape) - 1)]
        smer = (b - a) / (np.linalg.norm(b - a) or 1)
        k = sit.kandidati(shape[i], smer)
        if not k:
            return None
        cile.append(k)
    # stav: (hrana, s) u zastávky -> (cena, hrany, vzdálenost zastávek od začátku první hrany)
    stavy = {(e, s): (d * 3, [e], [s]) for e, s, d in cile[0]}
    for n in range(1, len(zast)):
        kus = usek(shape, ss, ss[proj[n - 1]], ss[proj[n]])
        ceny = {}

        def cena(e):
            if e not in ceny:
                q = sit.g[e]
                d = vzdal(q, kus)
                w = 1 + (np.maximum(d - 3, 0) / 4) ** 2
                ceny[e] = np.concatenate([[0], np.cumsum(np.diff(sit.L[e]) * (w[:-1] + w[1:]) / 2)])
            return ceny[e]

        def cena_v(e, s):
            return float(np.interp(s, sit.L[e], cena(e)))

        na_hrane = {}
        for e, s, d in cile[n]:
            na_hrane.setdefault(e, []).append((s, d))
        nove, halda, videno, citac = {}, [], set(), 0

        def zapis(e, s, c, hrany, vzd):
            if (e, s) not in nove or c < nove[(e, s)][0]:
                nove[(e, s)] = (c, hrany, vzd)

        for (e, s), (c, hrany, vzd) in stavy.items():
            pred_hranou = vzd[-1] - s       # vzdálenost začátku poslední hrany
            for t, d in na_hrane.get(e, []):
                if t >= s - 1:
                    zapis(e, t, c + cena_v(e, t) - cena_v(e, s) + d * 3, hrany, vzd + [pred_hranou + t])
            zbytek = c + float(cena(e)[-1]) - cena_v(e, s)
            za = pred_hranou + float(sit.L[e][-1])
            for f in sit.dal[e]:
                if f in sit.g:
                    citac += 1
                    heapq.heappush(halda, (zbytek, citac, f, hrany + [f], vzd, za))
        while halda:
            c, _, f, hrany, vzd, za = heapq.heappop(halda)
            if nove and c > min(v[0] for v in nove.values()) + 600:
                break
            if f in videno:
                continue
            videno.add(f)
            for t, d in na_hrane.get(f, []):
                zapis(f, t, c + cena_v(f, t) + d * 3, hrany, vzd + [za + t])
            if float(vzdal(sit.g[f][::4], kus).min()) > 120:
                continue
            dal_c = c + float(cena(f)[-1])
            for g in sit.dal[f]:
                if g in sit.g and g not in videno:
                    citac += 1
                    heapq.heappush(halda, (dal_c, citac, g, hrany + [g], vzd, za + float(sit.L[f][-1])))
        if not nove:
            return None
        stavy = nove
    c, hrany, vzd = min(stavy.values(), key=lambda v: v[0])
    # před první zastávkou musí být místo na celou soupravu
    while vzd[0] < 45 and sit.pred.get(hrany[0]):
        p = min(sit.pred[hrany[0]], key=lambda e: float(vzdal(sit.g[e][::3], shape).mean()))
        hrany = [p] + hrany
        vzd = [v + float(sit.L[p][-1]) for v in vzd]
    return hrany, vzd[0], [v - vzd[0] for v in vzd]


def odchylka(sit, hrany, zacatek, s, shape):
    """Největší vzdálenost mezi kolejemi a tvarem linky (oběma směry) mezi první a poslední zastávkou."""
    p = sit.cesta_bodu(hrany)
    l = delky(p)
    p = p[(l >= zacatek) & (l <= zacatek + s[-1])]
    if len(p) < 2:
        return 1e9
    t = husto(shape)
    mez = [int(np.argmin(((t - p[i]) ** 2).sum(1))) for i in (0, -1)]
    a, b = min(mez), max(mez)
    return max(float(vzdal(p, shape).max()), float(vzdal(t[a:b + 1], p).max()) if b > a else 0)


def oprav(kol, vzory, data):
    """Přepočítá trasy vzorů (rec[6]) s velkou odchylkou; upraví kol['trasy'] i rec[5]."""
    sit = Sit(kol["h"])
    zast = [np.array([z["x"], z["y"]], float) / 100 for z in data["zastavky"]]
    nove, opraveno, horsi = {}, 0, []
    for rec in vzory:
        if len(rec) <= 6:
            continue
        shape = np.array(data["trasy"][rec[1]]["body"], float).reshape(-1, 2) / 100
        klic = (rec[1], rec[6], tuple(rec[3]))
        if klic not in nove:
            t0, hrany, s, _ = kol["trasy"][rec[6]]
            pred = odchylka(sit, hrany, t0, s, shape)
            vysl = None
            if pred > MEZ:
                r = najdi(sit, shape, [zast[z] for z in rec[3]])
                if r:
                    po = odchylka(sit, r[0], r[1], r[2], shape)
                    if po < pred - 4:
                        kol["trasy"].append([round(r[1], 1), r[0], [round(x, 1) for x in r[2]], None])
                        vysl = len(kol["trasy"]) - 1
                        opraveno += 1
                    pred = min(pred, po)
                if pred > MEZ:
                    horsi.append((data["linky"][rec[0]]["cislo"], round(pred)))
            nove[klic] = vysl
        if nove[klic] is not None:
            t0, _, s, _ = kol["trasy"][nove[klic]]
            rec[6] = nove[klic]
            rec[5] = [round(t0 + x, 1) for x in s]
    print(f"trasy po kolejích přepočítané: {opraveno}, pořád dál než {MEZ} m: {len(horsi)} {sorted(set(horsi))}")
