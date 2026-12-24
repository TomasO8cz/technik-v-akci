"""Tramvajová síť Brna: souvislé osy kolejí se směrem jízdy, výhybky, křížení a trasy linek po kolejích.

    python koleje.py                       # stáhne výřez OSM do ue/_raw/doprava/ a zapíše koleje.json
    python koleje.py --pbf Brno.osm.pbf    # s už staženým výřezem

Koleje jsou z OpenStreetMap (railway=tram), trasy se přikládají podle zastávek z ue/dpmb/dpmb.json
a ze stanovišť ue/zastavky/zastavky.geojson (dokud tam není, čtou se z větve s PR #9).
"""
import argparse
import collections
import heapq
import json
import math
import statistics
import subprocess
import time

import numpy as np
import osmium
import shapely
from shapely.geometry import LineString, Point

from spolecne import HERE, UE, jtsk, pbf, ue, ue_body, unit, uloz_json, z_ue

ZASTAVKY_VETEV = "origin/claude/project-thread-ta9c21:ue/zastavky/zastavky.geojson"
V_VYCHOZI, V_VOZOVNA, V_VYHYBKA = 50, 10, 15


def cross(a, b):
    return float(a[0] * b[1] - a[1] * b[0])


# ---------------------------------------------------------------- OpenStreetMap
def nacti_osm(cesta):
    ways, xy, ntags, rels = {}, {}, {}, []
    for o in osmium.FileProcessor(cesta).with_locations():
        if o.is_node():
            if "railway" in o.tags:
                ntags[o.id] = dict(o.tags)
        elif o.is_way():
            if o.tags.get("railway") == "tram":
                refs = []
                for n in o.nodes:
                    if not n.location.valid():
                        continue
                    refs.append(n.ref)
                    xy[n.ref] = (n.location.lon, n.location.lat)
                if len(refs) > 1:
                    ways[o.id] = (dict(o.tags), refs)
        elif o.is_relation():
            if o.tags.get("type") == "route" and o.tags.get("route") == "tram":
                rels.append((o.id, dict(o.tags), [m.ref for m in o.members if m.type == "w"]))
    ids = list(xy)
    e, n = jtsk([xy[i][0] for i in ids], [xy[i][1] for i in ids])
    pos = {i: np.array([a, b]) for i, a, b in zip(ids, e, n)}
    return ways, pos, ntags, rels


def smery_z_linek(ways, rels):
    """Pro každou cestu OSM množina směrů (+1 po pořadí uzlů, -1 proti), kterými ji projíždějí linky."""
    smery, linky = collections.defaultdict(set), collections.defaultdict(set)
    for _rid, tags, members in rels:
        m = [w for w in members if w in ways]
        for i, w in enumerate(m):
            refs = ways[w][1]
            first, last = refs[0], refs[-1]
            linky[w].add(tags.get("ref", ""))
            d = 0
            for j, sign in ((i - 1, 1), (i + 1, -1)):          # předchozí navazuje na začátek, další na konec
                if not 0 <= j < len(m) or m[j] == w:
                    continue
                other = set(ways[m[j]][1])
                if first in other and last not in other:
                    d = sign
                elif last in other and first not in other:
                    d = -sign
                if d:
                    break
            if d:
                smery[w].add(d)
    return smery, linky


def atributy(tags, smery):
    pref, one = tags.get("railway:preferred_direction"), tags.get("oneway")
    tag = 1 if pref == "forward" or one == "yes" else -1 if pref == "backward" or one == "-1" else 0 if pref == "both" else None
    if len(smery) == 1:
        d = next(iter(smery))
        smer = d if tag in (None, d) else 0
    elif len(smery) == 2:
        smer = 0
    else:
        smer = tag or 0
    service = tags.get("service")
    druh = {"yard": "vozovna", "siding": "odstavna", "spur": "manipulacni", "crossover": "spojka"}.get(service, "trat")
    try:
        v = int(tags["maxspeed"])
    except (KeyError, ValueError):
        v = None
    return smer, (druh, tags.get("tunnel") == "yes", tags.get("bridge") not in (None, "no"), tags.get("layer", "0"), v)


# ---------------------------------------------------------------- graf kolejí
def postav_graf(ways, pos, ntags, smery):
    stupen = collections.Counter()
    for _w, (_t, refs) in ways.items():
        for i, n in enumerate(refs):
            stupen[n] += 1 if i in (0, len(refs) - 1) else 2
    lom = {n for n, d in stupen.items() if d != 2 or ntags.get(n, {}).get("railway") in ("railway_crossing", "buffer_stop")}

    useky = {}
    for w, (tags, refs) in ways.items():
        smer, attr = atributy(tags, smery.get(w, set()))
        if smer == -1:
            refs, smer = refs[::-1], 1
        start = 0
        for i in range(1, len(refs)):
            if refs[i] in lom or i == len(refs) - 1:
                useky[len(useky)] = {"n": refs[start:i + 1], "smer": smer, "attr": attr, "ways": {w}}
                start = i

    konce = collections.defaultdict(set)
    for k, u in useky.items():
        konce[u["n"][0]].add(k)
        konce[u["n"][-1]].add(k)
    for node in list(konce):
        if node in lom or len(konce[node]) != 2:
            continue
        a, b = sorted(konce[node])
        A, B = useky[a], useky[b]
        if (A["smer"], A["attr"]) != (B["smer"], B["attr"]):
            continue
        na, nb = A["n"], B["n"]
        if na[-1] != node:
            na = na[::-1]
            if A["smer"]:
                A, B, a, b = B, A, b, a
                na, nb = A["n"], B["n"]
                if na[-1] != node:
                    continue
        if nb[0] != node:
            if B["smer"]:
                continue
            nb = nb[::-1]
        if na[0] == nb[-1]:                                   # uzavřený kruh necháme ve dvou částech
            continue
        A["n"] = na + nb[1:]
        A["ways"] |= B["ways"]
        konce[B["n"][0]].discard(b)
        konce[B["n"][-1]].discard(b)
        konce[A["n"][0]].add(a)
        konce[A["n"][-1]].add(a)
        konce[node] = set()
        del useky[b]
    return [useky[k] for k in sorted(useky)]


def smer_od_konce(body, konec, vzdalenost=4.0):
    """Jednotkový vektor od uzlu do úseku (konec 0 = začátek lomené čáry, 1 = její konec)."""
    b = body if konec == 0 else body[::-1]
    ujeto = 0.0
    for i in range(1, len(b)):
        d = math.dist(b[i - 1], b[i])
        if ujeto + d >= vzdalenost:
            return unit(b[i - 1] + (b[i] - b[i - 1]) * ((vzdalenost - ujeto) / d) - b[0])
        ujeto += d
    return unit(b[-1] - b[0])


def osy_uzlu(useky, pos, ntags):
    """V každém uzlu společná tečna, aby koleje navazovaly hladce. Vrací (uzly, konce), kde
    konce[(usek, konec)] = (skupina, strana, tecna_od_uzlu)."""
    u_uzlu = collections.defaultdict(list)
    for k, u in enumerate(useky):
        u_uzlu[u["n"][0]].append((k, 0))
        u_uzlu[u["n"][-1]].append((k, 1))
    uzly, konce = {}, {}
    for node, inc in u_uzlu.items():
        out = [smer_od_konce(np.array([pos[n] for n in useky[k]["n"]]), c) for k, c in inc]
        tag = ntags.get(node, {}).get("railway")
        typ = "konec" if len(inc) == 1 else "spoj" if len(inc) == 2 else "vyhybka"
        skupiny = []                                          # (indexy do inc, osa)
        if len(inc) == 2:
            skupiny = [([0, 1], unit(out[1] - out[0]))]
        elif len(inc) == 3:
            pary = [(float(np.dot(out[i], out[j])), i, j) for i, j in ((0, 1), (0, 2), (1, 2))]
            _, i, j = max(pary)
            kmen = 3 - i - j
            rovna = max((i, j), key=lambda x: float(np.dot(-out[kmen], out[x])))
            skupiny = [([0, 1, 2], unit(out[rovna] - out[kmen]))]
        elif len(inc) == 4:
            pary = min((((0, 1), (2, 3)), ((0, 2), (1, 3)), ((0, 3), (1, 2))),
                       key=lambda p: sum(float(np.dot(out[i], out[j])) for i, j in p))
            primo = all(np.dot(out[i], out[j]) < -0.97 for i, j in pary)
            if tag == "railway_crossing" or primo:
                typ = "krizeni"
                skupiny = [([i, j], unit(out[j] - out[i])) for i, j in pary]
        if not skupiny and len(inc) > 1:                      # dvojitá výhybka: jedna osa pro všechny větve
            m = sum(np.outer(o, o) for o in out)
            skupiny = [(list(range(len(inc))), np.linalg.eigh(m)[1][:, -1])]
        uzly[node] = {"typ": typ, "tag": tag}
        if len(inc) == 1:
            konce[inc[0]] = (0, 1, None)
        for g, (idx, osa) in enumerate(skupiny):
            for i in idx:
                strana = 1 if np.dot(out[i], osa) >= 0 else -1
                konce[inc[i]] = (g, strana, osa * strana)
    return uzly, konce


def vyhlad(P, t0, t1):
    """Hladká křivka lomenými body P; t0 a t1 jsou tečny ve směru jízdy na začátku a konci."""
    cisty = [P[0]]
    for i in range(1, len(P)):
        blizko_konce = i < len(P) - 1 and min(math.dist(P[i], P[0]), math.dist(P[i], P[-1])) < 1.5
        if math.dist(P[i], cisty[-1]) > 0.3 and not blizko_konce:
            cisty.append(P[i])
    if len(cisty) < 2:
        cisty = [P[0], P[-1]]
    body = [cisty[0]]                                         # dlouhé rovinky nesmí rozhodovat o tvaru oblouku
    for a, b in zip(cisty, cisty[1:]):
        L = math.dist(a, b)
        if L > 16:
            u = (b - a) / L
            body += [a + u * 7, b - u * 7]
        body.append(b)
    n = len(body)
    m = [None] * n
    for i in range(1, n - 1):
        d1, d2 = body[i] - body[i - 1], body[i + 1] - body[i]
        l1, l2 = np.linalg.norm(d1), np.linalg.norm(d2)
        m[i] = unit(d1 / l1 * l2 + d2 / l2 * l1)
    for i, t, j in ((0, t0, 1), (n - 1, t1, n - 2)):
        if t is not None:
            m[i] = t
        else:
            chord = unit(body[max(i, j)] - body[min(i, j)])
            other = m[j] if m[j] is not None else chord
            m[i] = unit(2 * np.dot(other, chord) * chord - other)     # oblouk pokračuje stejně
    husto = [body[0]]
    for i in range(n - 1):
        p, q = body[i], body[i + 1]
        L = math.dist(p, q)
        k = max(2, int(L / 0.25) + 1)
        s = np.linspace(0, 1, k + 1)[1:, None]
        h = ((2 * s**3 - 3 * s**2 + 1) * p + (s**3 - 2 * s**2 + s) * m[i] * L
             + (-2 * s**3 + 3 * s**2) * q + (s**3 - s**2) * m[i + 1] * L)
        husto += list(h)
    d = np.diff(np.array(husto), axis=0)
    hdg = np.unwrap(np.arctan2(d[:, 1], d[:, 0]))
    ven, posledni_h, ujeto = [husto[0]], hdg[0], 0.0
    for i in range(1, len(husto) - 1):
        ujeto += float(np.hypot(*d[i - 1]))
        if abs(hdg[i] - posledni_h) > math.radians(1.5) or ujeto > 8.0:
            ven.append(husto[i])
            posledni_h, ujeto = hdg[i], 0.0
    ven.append(husto[-1])
    if len(ven) > 2 and math.dist(ven[-1], ven[-2]) < 0.15:
        del ven[-2]
    return np.array(ven)


def polomer_min(body, okno=6.0):
    """Nejmenší poloměr oblouku v metrech (změna směru na okně délky `okno`), None pro přímou."""
    d = np.diff(body, axis=0)
    L = np.hypot(d[:, 0], d[:, 1])
    hdg = np.unwrap(np.arctan2(d[:, 1], d[:, 0]))
    s = np.concatenate([[0], np.cumsum(L)])
    mid = (s[:-1] + s[1:]) / 2
    if len(mid) < 2 or mid[-1] - mid[0] < 1:
        return None
    nejvic = 0.0
    for a in np.arange(mid[0], max(mid[0], mid[-1] - okno) + 1e-6, 1.0):
        b = min(a + okno, mid[-1])
        if b - a > 2:
            nejvic = max(nejvic, abs(np.interp(b, mid, hdg) - np.interp(a, mid, hdg)) / (b - a))
    return 1.0 / nejvic if nejvic > 1.0 / 500 else None


# ---------------------------------------------------------------- síť se směry
class Sit:
    """Stav = (úsek, obraceně). obraceně=0 jede od a k b."""

    def __init__(self, useky, body, konce):
        self.useky, self.body = useky, body
        self.delka = [float(np.hypot(*np.diff(b, axis=0).T).sum()) for b in body]
        self.linie = [LineString(b) for b in body]
        self.strom = shapely.STRtree(self.linie)
        vyjezdy = collections.defaultdict(list)               # uzel -> [(stav odjíždějící z uzlu, konec)]
        for k, u in enumerate(useky):
            vyjezdy[u["n"][0]].append(((k, 0), 0))
            vyjezdy[u["n"][-1]].append(((k, 1), 1))
        self.dal, self.dal_vse = {}, {}
        for k, u in enumerate(useky):
            for r in (0, 1):
                konec = 1 - r                                  # na kterém konci úseku stav končí
                node = u["n"][-1] if konec == 1 else u["n"][0]
                g, strana, _ = konce[(k, konec)]
                kandidati = []
                for stav, c2 in vyjezdy[node]:
                    if (stav[0], c2) == (k, konec):
                        continue
                    g2, strana2, _ = konce[(stav[0], c2)]
                    if g2 == g and strana2 != strana:
                        kandidati.append(stav)
                self.dal_vse[(k, r)] = kandidati
                self.dal[(k, r)] = [s for s in kandidati if self.smi(s)]

    def smi(self, stav):
        return stav[1] == 0 or self.useky[stav[0]]["smer"] == 0

    def tecna(self, stav, s):
        k, r = stav
        L = self.delka[k]
        x = L - s if r else s
        a, b = self.linie[k].interpolate(max(x - 1.0, 0)), self.linie[k].interpolate(min(x + 1.0, L))
        t = unit((b.x - a.x, b.y - a.y))
        return -t if r else t

    def cesta(self, od, s_od, cile, vaha, omez, proti=False):
        """Dijkstra z místa (od, s_od) do míst cile = [(stav, t)]; vrací {index: (cena, [stavy])}."""
        def dalsi(st):
            if not proti:
                return ((n, 1.0) for n in self.dal[st])
            return ((n, 1.0 if self.smi(n) else 8.0) for n in self.dal_vse[st])

        hotovo, vysledek = set(), {}
        podle_stavu = collections.defaultdict(list)
        for i, (st, t) in enumerate(cile):
            podle_stavu[st].append((i, t))
            if st == od and t >= s_od - 0.5:
                vysledek[i] = ((t - s_od) * vaha(od[0]), [od])
        w0 = vaha(od[0])
        halda = []
        for n, m in dalsi(od):
            heapq.heappush(halda, ((self.delka[od[0]] - s_od) * w0, n[0], n[1], [od, n], m))
        while halda and len(vysledek) < len(cile):
            c, k, r, cesta, m = heapq.heappop(halda)
            if (k, r) in hotovo or c > omez:
                continue
            hotovo.add((k, r))
            w = vaha(k) * m
            for i, t in podle_stavu.get((k, r), ()):
                cena = c + t * w
                if i not in vysledek or cena < vysledek[i][0]:
                    vysledek[i] = (cena, cesta)
            for n, m2 in dalsi((k, r)):
                if n not in hotovo:
                    heapq.heappush(halda, (c + self.delka[k] * w, n[0], n[1], cesta + [n], m2))
        return vysledek


# ---------------------------------------------------------------- zastávky a trasy
def nacti_stanoviste(dpmb):
    """index zastávky -> (bod čela vozu v S-JTSK, směr jízdy nebo None)"""
    text = None
    path = UE / "zastavky" / "zastavky.geojson"
    if path.exists():
        text = path.read_text(encoding="utf-8")
    else:
        r = subprocess.run(["git", "show", ZASTAVKY_VETEV], capture_output=True, cwd=HERE)
        if r.returncode == 0:
            text = r.stdout.decode("utf-8")
    out = {}
    if text:
        for f in json.loads(text)["features"]:
            p = f["properties"]
            bod = p.get("celo_vozidla") or f["geometry"]["coordinates"]
            smer = None
            if p.get("smer_ue") is not None:
                a = math.radians(p["smer_ue"])
                smer = np.array([math.cos(a), -math.sin(a)])
            out[p["zastavka"]] = (np.array(bod[:2], float), smer)
    else:
        print("! ue/zastavky/zastavky.geojson není k dispozici, zastávky se berou z dpmb.json bez směru")
    for i, z in enumerate(dpmb["zastavky"]):
        out.setdefault(i, (np.array(z_ue(z["x"], z["y"])), None))
    return out


def kandidati(sit, bod, smer, dosah):
    p = Point(bod)
    out = []
    for k in sit.strom.query(p, predicate="dwithin", distance=dosah):
        k = int(k)
        s = sit.linie[k].project(p)
        d = sit.linie[k].distance(p)
        for r in (0, 1):
            st = (k, r)
            if not sit.smi(st):
                continue
            sr = sit.delka[k] - s if r else s
            if smer is not None and np.dot(sit.tecna(st, sr), smer) < 0.5:
                continue
            out.append((st, sr, d))
    out.sort(key=lambda x: x[2])
    return out[:6]


def trasy_linek(sit, dpmb, stanoviste, linky_useku):
    tram = {i for i, l in enumerate(dpmb["linky"]) if l["typ"] == "tram"}
    jizd = collections.Counter(v for den in dpmb["jizdy"].values() for v, _s in den)
    skupiny = collections.defaultdict(list)
    for i, v in enumerate(dpmb["vzory"]):
        if v["linka"] in tram:
            skupiny[(tuple(v["zastavky"]), v["trasa"])].append(i)
    vzorky = [shapely.points(np.array([np.array(l.interpolate(s).coords[0]) for s in np.arange(0, l.length + 9.9, 10.0)]))
              for l in sit.linie]
    osy = {}
    trasy, vzory, problemy, rozdily = [], [], [], []
    for (zast, t_idx), ids in sorted(skupiny.items(), key=lambda kv: kv[1][0]):
        cislo = dpmb["linky"][dpmb["vzory"][ids[0]]["linka"]]["cislo"]
        if t_idx not in osy:
            b = np.array(dpmb["trasy"][t_idx]["body"], float).reshape(-1, 2)
            osa = LineString(np.column_stack(z_ue(b[:, 0], b[:, 1])))
            shapely.prepare(osa)
            osy[t_idx] = (osa, {})
        osa, cache = osy[t_idx]

        def vaha(k, osa=osa, cache=cache, cislo=cislo):
            w = cache.get((k, cislo))
            if w is None:
                d = float(np.mean(shapely.distance(vzorky[k], osa)))
                w = 1.0 + min(5.0, max(0.0, d - 10.0) / 5.0)
                if sit.useky[k]["attr"][0] == "vozovna":
                    w += 1.0
                if cislo in linky_useku[k]:
                    w *= 0.85
                cache[(k, cislo)] = w
            return w

        vrstvy = []
        for z in zast:
            bod, smer = stanoviste[z]
            c = kandidati(sit, bod, smer, 25) or kandidati(sit, bod, None, 25) or kandidati(sit, bod, None, 90)
            if not c:
                problemy.append(f"linka {cislo}: u zastávky {dpmb['zastavky'][z]['nazev']} není kolej")
                break
            vrstvy.append(c)
        if len(vrstvy) != len(zast):
            continue

        def cena_mista(c, cislo=cislo):                       # raději kolej, po které linka jezdí i podle OSM
            return 3 * c[2] + (0 if cislo in linky_useku[c[0][0]] else 60)

        ceny = [cena_mista(c) for c in vrstvy[0]]
        zpet = []
        for j in range(1, len(vrstvy)):
            primo = math.dist(stanoviste[zast[j - 1]][0], stanoviste[zast[j]][0])
            omez = primo * 6 + 3000
            nove = [(math.inf, None, None, False)] * len(vrstvy[j])
            cile = [(c[0], c[1]) for c in vrstvy[j]]
            for proti in (False, True):
                for a, ca in enumerate(vrstvy[j - 1]):
                    if not math.isfinite(ceny[a]):
                        continue
                    for b, (cena, cesta) in sit.cesta(ca[0], ca[1], cile, vaha, omez * (8 if proti else 1), proti).items():
                        celkem = ceny[a] + cena + cena_mista(vrstvy[j][b])
                        if celkem < nove[b][0]:
                            nove[b] = (celkem, a, cesta, proti)
                if any(math.isfinite(n[0]) for n in nove):
                    break
            if not any(math.isfinite(n[0]) for n in nove):
                problemy.append(f"linka {cislo}: nenavazuje {dpmb['zastavky'][zast[j - 1]]['nazev']} -> "
                                f"{dpmb['zastavky'][zast[j]]['nazev']}")
                break
            ceny = [n[0] for n in nove]
            zpet.append(nove)
        if len(zpet) != len(vrstvy) - 1:
            continue

        b = int(np.argmin(ceny))
        volby, useky_cest, proti_smeru = [b], [], []
        for j in range(len(zpet) - 1, -1, -1):
            _, a, cesta, proti = zpet[j][b]
            useky_cest.append(cesta)
            if proti:
                proti_smeru.append(f"{dpmb['zastavky'][zast[j]]['nazev']} -> {dpmb['zastavky'][zast[j + 1]]['nazev']}")
            b = a
            volby.append(b)
        volby.reverse()
        useky_cest.reverse()
        for x in proti_smeru:
            problemy.append(f"linka {cislo}: proti směru koleje {x}")

        prvni = vrstvy[0][volby[0]]
        stavy = [prvni[0]]
        zacatek = prvni[1]
        pred = [0.0]                                          # délka trasy před i-tým stavem
        s_zast = [0.0]
        for j, cesta in enumerate(useky_cest):
            for st in cesta[1:]:
                pred.append(pred[-1] + sit.delka[stavy[-1][0]])
                stavy.append(st)
            t = vrstvy[j + 1][volby[j + 1]][1]
            s_zast.append(max(s_zast[-1], pred[-1] + t - zacatek))
        dp = dpmb["vzory"][ids[0]]["vzdalenost"]
        if dp and dp[-1] > 0:
            rozdily.append((s_zast[-1] / (dp[-1] / 100) - 1, cislo, dpmb["vzory"][ids[0]]["cil"]))
        for v in ids:
            vzory.append({"vzor": v, "trasa": len(trasy)})
        trasy.append({"linka": cislo, "cil": dpmb["vzory"][ids[0]]["cil"], "jizd": sum(jizd[v] for v in ids),
                      "stavy": stavy, "zacatek": zacatek, "s_zast": s_zast, "zastavky": list(zast),
                      "mista": [vrstvy[j][volby[j]] for j in range(len(zast))]})
    vzory.sort(key=lambda v: v["vzor"])
    return trasy, vzory, problemy, rozdily


# ---------------------------------------------------------------- výhybky a výstup
def bod_za(sit, stav, ujet):
    """Bod `ujet` metrů od začátku stavu; krátký úsek se protáhne do pokračování."""
    for _ in range(8):
        k, r = stav
        if sit.delka[k] >= ujet or not sit.dal[stav]:
            s = min(ujet, sit.delka[k])
            p = sit.linie[k].interpolate(sit.delka[k] - s if r else s)
            return np.array([p.x, p.y])
        ujet -= sit.delka[k]
        stav = sit.dal[stav][0]
    p = sit.linie[stav[0]].interpolate(0)
    return np.array([p.x, p.y])


def popis_vetvi(sit, z, vetve):
    """Seřadí větve zleva doprava a pojmenuje je."""
    h = sit.tecna(z, sit.delka[z[0]])
    uzel = sit.body[z[0]][0 if z[1] else -1]
    bok = []
    for v in vetve:
        for d in (15.0, 25.0, 40.0):
            x = cross(h, bod_za(sit, v, d) - uzel)
            if abs(x) > 0.3:
                break
        bok.append((x, v))
    bok.sort(key=lambda t: -t[0])
    if len(bok) == 2:
        (xl, l), (xp, p) = bok
        if abs(xl) < 0.4 <= abs(xp):
            return [(l, "rovne"), (p, "vpravo")]
        if abs(xp) < 0.4 <= abs(xl):
            return [(l, "vlevo"), (p, "rovne")]
        return [(l, "vlevo"), (p, "vpravo")]
    stred = min(range(len(bok)), key=lambda i: abs(bok[i][0]))
    return [(v, "rovne" if i == stred else "vlevo" if i < stred else "vpravo") for i, (_x, v) in enumerate(bok)]


def mestske_casti():
    d = json.loads((UE / "dpmb" / "mestske_casti.json").read_text(encoding="utf-8"))
    out = []
    for c in d["casti"]:
        for p in c["polygony"]:
            ring = p if isinstance(p[0], (int, float)) else p[0]
            xy = np.array(ring, float).reshape(-1, 2)
            out.append((c["nazev"], shapely.Polygon(xy)))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pbf")
    args = ap.parse_args()
    zacatek_behu = time.time()
    ways, pos, ntags, rels = nacti_osm(pbf(args.pbf))
    smery, linky_cest = smery_z_linek(ways, rels)
    useky = postav_graf(ways, pos, ntags, smery)
    uzly, konce = osy_uzlu(useky, pos, ntags)
    body = []
    for k, u in enumerate(useky):
        P = np.array([pos[n] for n in u["n"]])
        t0 = konce[(k, 0)][2]
        t1 = konce[(k, 1)][2]
        body.append(vyhlad(P, t0, None if t1 is None else -t1))
    sit = Sit(useky, body, konce)
    linky_useku = [set().union(*[linky_cest.get(w, set()) for w in u["ways"]]) for u in useky]
    print(f"{len(ways)} cest OSM -> {len(useky)} úseků, {sum(sit.delka) / 1000:.1f} km, {len(rels)} relací linek")

    dpmb = json.loads((UE / "dpmb" / "dpmb.json").read_text(encoding="utf-8"))
    trasy, vzory, problemy, rozdily = trasy_linek(sit, dpmb, nacti_stanoviste(dpmb), linky_useku)

    # co po kolejích opravdu jezdí
    jizd_prechodu, linky_tras, zast_useku = collections.Counter(), collections.defaultdict(set), collections.defaultdict(collections.Counter)
    for t in trasy:
        for a, b in zip(t["stavy"], t["stavy"][1:]):
            jizd_prechodu[(a, b)] += t["jizd"] + 1
        for k, _r in t["stavy"]:
            linky_tras[k].add(t["linka"])
        for z, (st, s, _d) in zip(t["zastavky"], t["mista"]):
            zast_useku[st[0]][(z, st[1], int(round(s * 100)))] += t["jizd"] + 1

    ids = list(uzly)
    cislo_uzlu = {n: i for i, n in enumerate(ids)}
    casti = mestske_casti()
    strom_mc = shapely.STRtree([p for _n, p in casti])
    koleje = []
    for k, u in enumerate(useky):
        druh, tunel, most, vrstva, v = u["attr"]
        uebody = ue_body(body[k])
        stred = sit.linie[k].interpolate(0.5, normalized=True)
        mc = strom_mc.query(Point(*ue(stred.x, stred.y)), predicate="intersects")
        kolej = {"a": cislo_uzlu[u["n"][0]], "b": cislo_uzlu[u["n"][-1]], "smer": u["smer"], "druh": druh,
                 "delka": int(round(sit.delka[k] * 100)), "v": v or (V_VOZOVNA if druh == "vozovna" else V_VYCHOZI),
                 "body": uebody,
                 "dal_b": [list(s) for s in sit.dal[(k, 0)]],
                 "dal_a": [list(s) for s in sit.dal[(k, 1)]] if u["smer"] == 0 else []}
        r = polomer_min(body[k])
        if r:
            kolej["polomer_min"] = int(round(r * 100))
        if tunel:
            kolej["tunel"] = True
        if most:
            kolej["most"] = True
        if vrstva != "0":
            kolej["vrstva"] = int(vrstva) if vrstva.lstrip("-").isdigit() else 0
        if len(mc):
            kolej["mc"] = casti[int(mc[0])][0]
        if linky_tras.get(k):
            kolej["linky"] = sorted(linky_tras[k], key=lambda x: (len(x), x))
        if zast_useku.get(k):
            nej = {}
            for (z, r_, s), n in zast_useku[k].items():
                if (z, r_) not in nej or n > nej[(z, r_)][1]:
                    nej[(z, r_)] = (s, n)
            kolej["zastavky"] = [{"zastavka": z, "obracene": r_, "s": s} for (z, r_), (s, _n) in sorted(nej.items())]
        koleje.append(kolej)

    vyhybky = []
    for z, vetve in sit.dal.items():
        if len(vetve) < 2 or not sit.smi(z):
            continue
        node = useky[z[0]]["n"][0 if z[1] else -1]
        if uzly[node]["typ"] == "krizeni":
            continue
        uzly[node]["typ"] = "vyhybka"
        popsane = popis_vetvi(sit, z, vetve)
        moznosti = [{"kolej": v[0], "obracene": v[1], "smer": smer, "jizd": jizd_prechodu.get((z, v), 0)}
                    for v, smer in popsane]
        nej = max(range(len(moznosti)), key=lambda i: (moznosti[i]["jizd"], moznosti[i]["smer"] == "rovne"))
        x, y = ue(*pos[node])
        vyh = {"uzel": cislo_uzlu[node], "x": x, "y": y, "z": {"kolej": z[0], "obracene": z[1]},
               "moznosti": moznosti, "vychozi": nej, "v": V_VYHYBKA}
        if ntags.get(node, {}).get("ref"):
            vyh["cislo"] = ntags[node]["ref"]
        vyhybky.append(vyh)
    for v in vyhybky:
        for m in v["moznosti"]:
            del m["jizd"]

    uzly_ven = []
    for n in ids:
        x, y = ue(*pos[n])
        uzly_ven.append({"x": x, "y": y, "typ": uzly[n]["typ"]})
    krizeni = [{"uzel": i, "x": u["x"], "y": u["y"]} for i, u in enumerate(uzly_ven) if u["typ"] == "krizeni"]
    trasy_ven = [{"linka": t["linka"], "cil": t["cil"], "zacatek": int(round(t["zacatek"] * 100)),
                  "koleje": [list(s) for s in t["stavy"]], "zastavky": t["zastavky"],
                  "s": [int(round(s * 100)) for s in t["s_zast"]]} for t in trasy]

    uloz_json(HERE / "koleje.json", {
        "zdroj": "© přispěvatelé OpenStreetMap (ODbL); zastávky ue/zastavky (ODbL), jízdní řády KORDIS JMK (CC BY 4.0)",
        "licence": "ODbL 1.0 (koleje); trasy sestavené s pomocí ue/dpmb/dpmb.json (CC BY-SA 4.0)",
        "stazeno": time.strftime("%Y-%m-%d"),
        "uzly": uzly_ven, "koleje": koleje, "vyhybky": vyhybky, "krizeni": krizeni,
        "trasy": trasy_ven, "vzory": vzory})

    print(f"uzlů {len(uzly_ven)}, výhybek proti hrotu {len(vyhybky)}, křížení {len(krizeni)}, "
          f"tras {len(trasy_ven)} pro {len(vzory)} vzorů jízd")
    if rozdily:
        r = [x[0] for x in rozdily]
        print(f"délka tras proti dpmb.json: medián {statistics.median(r) * 100:+.1f} %, "
              f"od {min(r) * 100:+.1f} % do {max(r) * 100:+.1f} %")
        for x in sorted(rozdily, key=lambda x: -abs(x[0]))[:5]:
            print(f"   {x[0] * 100:+.1f} %  linka {x[1]} -> {x[2]}")
    uniq = collections.Counter(problemy)
    print(f"potíží {len(uniq)}")
    for p, n in uniq.most_common(40):
        print(f"   {n}x {p}")
    print(f"hotovo za {time.time() - zacatek_behu:.0f} s")


if __name__ == "__main__":
    main()
