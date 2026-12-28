"""Interiér vozů: obložení, podlaha, strop, dveřní schody, sedadla, tyče, kabina řidiče, průchody kloubů.

Vše se odvozuje z pláště vozu (okna, dveře, podběhy, klouby), typ jen upřesňuje slovník z interiery.py:
podlaha   [(x0, x1, z)]: výška podlahy po úsecích
kabina    x příčky za řidičem (vpředu), kabina_z = druhá kabina na zádi
sed       {"L": 1|2, "R": 1|2}: kolik sedadel vedle sebe, roztec, otoc = úseky, kde se sedí proti směru
strop     výška stropu, okno = horní hrana obložení (jinak podle oken)
"""
from vozy_lib import *
from vozy_lib import _road_wheel, _dvojkoli, _ram_podvozku

T = .055                    # tloušťka stěny


def deska_x(M, p, xa, xb, mat, mat2=None):
    """Deska kolmá k ose vozu: polygon (y, z) i s otvory, tloušťka xa..xb."""
    for q in polygony(p):
        q = shapely.geometry.polygon.orient(q, 1)
        for t in shapely.constrained_delaunay_triangles(q).geoms:
            t = np.array(shapely.geometry.polygon.orient(t, 1).exterior.coords)[:3]
            M.tri(*[(xb, *a) for a in t], mat)
            M.tri(*[(xa, *a) for a in t[::-1]], mat2 or mat)
        for r in (q.exterior, *q.interiors):
            c = list(r.coords)
            for a, b in zip(c[:-1], c[1:]):
                M.quad((xa, *a), (xa, *b), (xb, *b), (xb, *a), mat)


def deska_y(M, p, ya, yb, mat, mat2=None):
    """Deska rovnoběžná s osou vozu: polygon (x, z) i s otvory, tloušťka ya..yb; mat = líc na straně ya."""
    for q in polygony(p):
        q = shapely.geometry.polygon.orient(q, 1)
        for t in shapely.constrained_delaunay_triangles(q).geoms:
            t = np.array(shapely.geometry.polygon.orient(t, 1).exterior.coords)[:3]
            M.tri(*[(a, ya, b) for a, b in t], mat)
            M.tri(*[(a, yb, b) for a, b in t[::-1]], mat2 or mat)
        for r in (q.exterior, *q.interiors):
            c = list(r.coords)
            for (a, b), (e, f) in zip(c[:-1], c[1:]):
                M.quad((a, ya, b), (a, yb, b), (e, yb, f), (e, ya, f), mat)


def rez(S, z0, z1, ins=T):
    """Vnitřní průřez vozu (y, z) mezi výškami, mimo zaoblená čela."""
    z = np.unique(np.r_[z0, S.sz[(S.sz > z0) & (S.sz < z1)], z1])
    y = np.maximum(S.w - np.interp(z, S.sz, S.si) - ins, .1)
    return Polygon(np.r_[np.c_[y, z], np.c_[-y[::-1], z[::-1]]]).buffer(0)


def skrin(M, a, b, y0, y1, z0, z1, sg, mat):
    """Skříň u stěny bez plochy obrácené ke stěně a k podlaze (podběhem by byla vidět zvenku)."""
    n = len(M.f)
    M.box(a, b, y0, y1, z0, z1, mat, .03)
    yo = y1 if sg > 0 else y0
    keep = [i for i in range(n, len(M.f)) if not all(abs(M.v[j][1] - yo) < .031 for j in M.f[i]) and not all(M.v[j][2] < z0 + .031 for j in M.f[i])]
    for q in (M.f, M.m, M.t):
        q[n:] = [q[i] for i in keep]


def vyhladit(M, f0, uhel=55):
    """Zprůměruje normály plošek od f0 v bodech, kde spolu svírají méně než uhel stupňů."""
    body = {}
    fn = {}
    for i in range(f0, len(M.f)):
        a, b, c = (np.asarray(M.v[j], float) for j in M.f[i])
        n = np.cross(b - a, c - a)                  # délka = 2x plocha, slouží jako váha
        fn[i] = (n, n / max(np.linalg.norm(n), 1e-12))
        for j in M.f[i]:
            body.setdefault(tuple(np.round(M.v[j], 4)), []).append(i)
    mez = math.cos(math.radians(uhel))
    for i in range(f0, len(M.f)):
        for j in M.f[i]:
            s = sum(fn[k][0] for k in body[tuple(np.round(M.v[j], 4))] if fn[k][1] @ fn[i][1] > mez)
            M.n[j] = s / max(np.linalg.norm(s), 1e-12)


class Interier:
    def __init__(s, M, k, clanek):
        s.M, s.k = M, k
        s.S = S = M.plaste[0]
        s.sed = []                                   # místa k sezení: x, y, z, natočení (stupně, 0 = po směru)
        s.info = clanek
        s.osy = {}                                   # osy kloubů: {x čela článku: x osy, z podlahy, točna}, doplní detail.py
        s.poch, s.prek, s.svisle = [], [], []        # pro chůzi: (x0, x1, y0, y1, z), (x0, x1, y0, y1, z0, z1, druh), svislé tyče (x, y)
        # rovná část karoserie (mimo zaoblená čela)
        r = S.px[S.py >= .97 * S.w]
        s.r0, s.r1 = (S.x0 if "r" not in S.cab else float(r.min())), (S.x1 if "f" not in S.cab else float(r.max()))
        s.predni, s.zadni = "f" in S.cab, "r" in S.cab
        s.podl = k["podlaha"]
        s.kp = k.get("kabina") if s.predni else None
        s.kz = k.get("kabina_z") if s.zadni else None
        s.kl = k.get("kabina_l", s.kp) if s.predni else None      # u starších šalin začíná kabina vlevo dřív než vpravo u dveří
        s.ysp = k.get("kabina_y", -.45)
        s.dv = {}
        for sd, q, i in M.kridla:
            s.dv.setdefault((i["strana"], i["dvere"]), i)
        zok = [0]
        for sd in (1, -1):
            for p in polygony(S.sklo[sd]):
                b = p.bounds
                xm = float(np.interp((b[0] + b[2]) / 2, S.h, S.px))
                if s.r0 < xm < s.r1 and b[2] - b[0] > .3:
                    zok.append(float(np.interp(b[3], S.sv, S.sz)))
        zok += [i["z1"] for i in s.dv.values()]
        s.z_okno = k.get("okno", min(max(zok) + .04, S.ze + .05, float(S.sz[-1]) - .20))
        s.z_strop = k.get("strop", min(float(S.sz[-1]) - .10, max(z for _, _, z in s.podl) + 2.32, s.z_okno + .28))
        s.z_strop = max(s.z_strop, s.z_okno + .05)
        s.zmin = min(z for _, _, z in s.podl)
        # nástavby na střeše zapuštěné pod rovinu stropu: strop sníží
        T3 = np.array(M.v).reshape(-1, 3, 3)[np.array([t in ("kar", "+kar") for t in M.t])]
        q = T3[(np.abs(T3[..., 1]).min(1) < S.w - .30) & (T3[..., 2].min(1) > s.z_okno - .02) & (T3[..., 2].min(1) < s.z_strop + .01)
               & (T3[..., 0].min(1) > s.r0 + .1) & (T3[..., 0].max(1) < (s.kp or s.r1) - .1)]
        if len(q):
            s.z_strop = max(s.z_okno + .05, float(q[..., 2].min()) - .02)

    def zf(s, x):
        for a, b, z in s.podl:
            if a <= x <= b:
                return z
        return s.podl[0][2] if x < s.podl[0][0] else s.podl[-1][2]

    def kabina(s, x):
        return (s.kp is not None and x > s.kp) or (s.kz is not None and x < s.kz)

    # --- obložení, podlaha, strop ---
    def obklad(s):
        S, M = s.S, s.M
        va, vb = float(S._v_side(s.zmin - .02)), float(S._v_side(s.z_okno))

        def mat(x, y, z):
            return "int_tmava" if s.kabina(x) else "int_stena"
        for sd in (1, -1):
            g = box(0, va, S.U, vb)
            for key, on in (("f", s.predni), ("r", s.zadni)):
                if not on:
                    continue
                a, b = (0, S.hf) if key == "f" else (S.hr, S.U)
                q = [p.bounds[3] for p in polygony(S.sklo[sd].intersection(box(a, 0, b, 99)))]
                if q and max(q) > vb:
                    lim = s.kp if key == "f" and s.kp else s.kz if key == "r" and s.kz else None
                    if lim is not None:
                        h = float(np.interp(-lim, -S.px, S.h)) if key == "f" else float(np.interp(-lim, -S.px, S.h))
                        a, b = (0, h) if key == "f" else (h, S.U)
                    vc = min(max(q) + .04, S.V - .01)
                    g = g.union(box(a, va, b, vc))
                    P = S.pos(np.array([a if key == "f" else b]), np.array([vc]))[0]
                    setattr(s, "zc_" + key, float(P[2]))
            for k, q, i in S.kridla:
                if k == sd:
                    g = g.difference(q)
            if not S.diry[sd].is_empty:
                g = g.difference(S.diry[sd])
            S.vnitrek(M, sd, g, S.sklo[sd], T, mat)

    def podlaha(s):
        S, M = s.S, s.M
        s.jamy = jamy = s.schody()
        for a, b, z in s.podl:
            p = S.pudorys(z, T - .01).intersection(box(a, -3, b, 3))
            for j in jamy:
                p = p.difference(j)
            M.flat(p, z, True, "int_podlaha")
            if b > S.x0 and a < S.x1:
                s.poch.append((max(a, S.x0), min(b, S.x1), T - S.w, S.w - T, z))
        s.poch += s.stupne
        for (a, b, z), (c, d, y) in zip(s.podl[:-1], s.podl[1:]):
            if abs(z - y) < .01:
                continue
            w = S.w - T
            u, v = min(z, y), max(z, y)
            q = [(b, -w, u), (b, w, u), (b, w, v), (b, -w, v)]
            M.quad(*(q if y < z else q[::-1]), "int_podlaha")
            h = .02
            M.box(b - (.05 if y < z else 0), b + (0 if y < z else .05), -w, w, v, v + .004, "zluta")

    def schody(s):
        """Schody u dveří vysokopodlažních vozů: [(hloubka, výška)] od dveří dovnitř."""
        S, M, o = s.S, s.M, []
        s.stupne = []
        for (on, (x0, x1)), i in s.dv.items():
            st = s.k.get("schody")
            zp = s.zf((x0 + x1) / 2)
            sg = 1 if on == "L" else -1
            if not st or zp < .60:                   # nízká podlaha: jen čelo prahu, ať není vidět pod podlahu
                y = sg * (S.w - .045)
                q = [(x0, y, i["z0"] - .03), (x1, y, i["z0"] - .03), (x1, y, zp + .001), (x0, y, zp + .001)]
                M.quad(*(q if sg < 0 else q[::-1]), "int_podlaha")
                s.stupne.append((x0, x1, *sorted((sg * (S.w - T - .01), sg * (S.w + .02))), zp))
                continue
            y = S.w - .05
            hl = sum(h for h, _ in st)
            a, b = x0 + .02, x1 - .02
            o.append(box(a, min(sg * y, sg * (y - hl)), b, max(sg * y, sg * (y - hl))))
            for (h, z), zz in zip(st, [z for _, z in st[1:]] + [zp]):
                y0, y1 = sorted((sg * y, sg * (y - h)))
                M.flat(box(a, y0, b, y1), z, True, "int_podlaha")
                s.stupne.append((a, b, *(sorted((sg * (S.w + .02), sg * (y - h))) if z == st[0][1] else (y0, y1)), z))
                yy = sg * (y - h)
                q = [(a, yy, z), (b, yy, z), (b, yy, zz), (a, yy, zz)]
                M.quad(*(q if sg < 0 else q[::-1]), "int_podlaha")
                M.box(a, b, min(yy, yy - sg * .035), max(yy, yy - sg * .035), zz, zz + .004, "zluta")
                for xx, d in ((a, 1), (b, -1)):
                    q = [(xx, y0, z), (xx, y1, z), (xx, y1, zp), (xx, y0, zp)]
                    M.quad(*(q if d > 0 else q[::-1]), "int_stena")
                y -= h
        return o

    def vnitrni(s, on):
        """Kam až od osy vozu sahají sedadla na dané straně."""
        return s.S.w - T - .035 - .455 * s.k.get("sed", {}).get(on, 2) - .02

    def podbehy(s):
        S, M = s.S, s.M
        s.boxy, s.uzke = [], (0, 0)
        for p in M.podbehy:
            x, r, sg = p["x"], p["r"], p["strana"]
            z = p["zc"] + r + .05
            a, b = x - r - .05, x + r + .05
            on = "L" if sg > 0 else "R"
            uzky = s.k.get("typ_kabiny") == "bus" and s.kp is not None and sg < 0 and x > s.kp - 1.8
            y0, y1 = sorted((sg * (S.w - .04), sg * min(p["w"] - p["hloubka"] - .03, S.w - .60 if uzky else s.vnitrni(on))))
            if uzky:                                 # vpravo u kabiny jen jedno sedadlo, ať se dá projít k předním dveřím
                s.uzke = (a, b)
            f = s.zf(x)
            if z > f + .03:
                skrin(M, a, b, y0, y1, f - .01, z, sg, "int_stena")
                s.boxy.append((on, a, b, z)); s.prek.append((a, b, y0, y1, f, z, "podbeh"))
        for p in M.podvozky:                         # nízkopodlažní šaliny: skříně nad koly podvozků
            base, R = p["klic"][:2]
            f = s.zf(p["x"])
            z = max(2 * R + .06, s.k.get("skrin_z", 0))
            a, b = max(p["x"] - base / 2 - R - .06, S.x0 + .12), min(p["x"] + base / 2 + R + .06, S.x1 - .12)
            if z > f + .03 and b - a > .5:
                for on, sg in (("L", 1), ("R", -1)):
                    y0, y1 = sorted((sg * (S.w - .05), sg * min(.58, s.vnitrni(on))))
                    skrin(M, a, b, y0, y1, f - .01, z, sg, "int_stena")
                    s.boxy.append((on, a, b, z)); s.prek.append((a, b, y0, y1, f, z, "podbeh"))
        for on, a, b, d, z in s.k.get("boxy", ()):    # skříně navíc (motor, výzbroj): strana, x0, x1, hloubka, výška
            sg = 1 if on == "L" else -1
            y0, y1 = sorted((sg * (S.w - .05), sg * (S.w - .05 - d)))
            skrin(M, a, b, y0, y1, s.zf((a + b) / 2) - .01, z, sg, "int_stena")
            s.boxy.append((on, a, b, z)); s.prek.append((a, b, y0, y1, s.zf((a + b) / 2), z, "podbeh"))

    def strop(s):
        S, M = s.S, s.M
        a = s.kz if s.kz is not None else s.r0 if s.zadni else S.x0
        b = s.kp if s.kp is not None else s.r1 if s.predni else S.x1
        s.xa, s.xb = a, b
        w = S.w - float(np.interp(s.z_okno, S.sz, S.si)) - T
        zc, zo = s.z_strop, s.z_okno
        h = zc - zo
        c = [(w, zo), (w - .10, zo + .35 * h), (w - .34, zo + .92 * h), (w - .50, zc)]
        prof = c + [(-y, z) for y, z in c[::-1]]
        for (y0, z0), (y1, z1) in zip(prof[:-1], prof[1:]):
            M.quad((a, y0, z0), (b, y0, z0), (b, y1, z1), (a, y1, z1), "int_strop")
        s.prof = prof
        # světelné pásy a madla pod stropem
        n = max(1, round((b - a - .4) / 1.5))
        d = (b - a - .3) / n
        for i in range(n):
            u = a + .15 + i * d
            for sg in (1, -1):
                y0, y1 = sorted((sg * (w - .52), sg * (w - .66)))
                M.box(u + .06, u + d - .06, y0, y1, zc - .02, zc + .01, "int_svetlo")
                if s.k.get("jemne", True):              # rámeček svítidla
                    for p0, p1, r0, r1 in ((u + .045, u + d - .045, y0 - .016, y0), (u + .045, u + d - .045, y1, y1 + .016),
                                           (u + .045, u + .06, y0, y1), (u + d - .06, u + d - .045, y0, y1)):
                        M.box(p0, p1, r0, r1, zc - .028, zc + .005, "kov", .004)
        p = Polygon(prof + [(-w, zo - .001), (w, zo - .001)]).buffer(0)
        for key, x, dr, on in (("f", b, -1, s.predni), ("r", a, 1, s.zadni)):
            if not on:
                continue
            kab = s.kp if key == "f" else s.kz
            z = getattr(s, "zc_" + key, None) if kab is not None else None
            zz = z or zo
            q = S.pudorys(min(zz, float(S.sz[-1]) - .02), T - .01).intersection(box(x, -3, 99, 3) if key == "f" else box(-99, -3, x, 3))
            M.flat(q, zz, False, "int_tmava" if kab is not None else "int_strop")
            if kab is None:
                for t in shapely.constrained_delaunay_triangles(p).geoms:
                    t = np.array(shapely.geometry.polygon.orient(t, 1).exterior.coords)[:3]
                    M.tri(*[(x, *q) for q in (t if dr > 0 else t[::-1])], "int_strop")

    # --- klouby ---
    def pruchody(s):
        S, M = s.S, s.M
        wo = s.k.get("pruchod", .66)
        for _, x, d, mat in M.capy:
            z = s.zf(x)
            zo = min(z + 2.08, s.z_strop - .04)
            otvor = rnd(box(-wo, z - .3, wo, zo), .10).union(box(-wo, z - .3, wo, z + .5)).intersection(box(-9, z, 9, 9))
            r = np.c_[S.w - S.si, S.sz]
            cele = Polygon(np.r_[r, np.c_[-r[::-1, 0], r[::-1, 1]]]).buffer(0)
            with M.skup("+kar"):
                p = cele.difference(otvor)
                for t in shapely.constrained_delaunay_triangles(p).geoms:
                    t = np.array(shapely.geometry.polygon.orient(t, 1).exterior.coords)[:3]
                    M.tri(*[(x, *q) for q in (t if d > 0 else t[::-1])], mat)
            u, v = sorted((x - d * .005, x - d * .07))
            p = rez(S, z, s.z_okno + .02).union(Polygon(s.prof + [(-1.0, s.z_okno), (1.0, s.z_okno)]).buffer(0)).difference(otvor)
            deska_x(M, p, u, v, "int_stena")
            for sg in (1, -1):
                s.prek.append((u, v, *sorted((sg * wo, sg * S.w)), z, z + 2.0, "stena"))
        for x, o in s.osy.items():                   # podlaha v kloubu: pás článku až k ose, v ose točna
            z, zk, xo, wi = s.zf(x), o["z"], o["x"], wo + .10
            d = 1 if xo > x else -1
            xe = x - d * .02
            q = [(xe, -wi, z), (xo, -wi, zk), (xo, wi, zk), (xe, wi, z)]
            M.quad(*(q if d > 0 else q[::-1]), "int_podlaha")
            n = max(1, round((z - zk) / .03))        # pro chůzi: rampa po schůdcích
            for i in range(n):
                a, b = sorted((xe + (xo - xe) * i / n, xe + (xo - xe) * (i + 1) / n))
                s.poch.append((a, b, -wi, wi, z + (zk - z) * (i + .5) / n))
            for sg in (1, -1):
                s.prek.append((min(x, xo), max(x, xo), *sorted((sg * wi, sg * (wi + .10))), zk, zk + 2.0, "mech"))
            if o["tocna"]:
                k = [(xo + wi * math.cos(t), wi * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 28, endpoint=False)]
                M.flat(Polygon(k), zk + .008, True, "kov")
                M.flat(Polygon([(xo + (wi - .03) * (px - xo) / wi, (wi - .03) * py / wi) for px, py in k]), zk + .011, True, "int_podlaha")

    # --- sedadla ---
    def sedadlo(s, x, y, z, yaw, mat, zz=.45, sirka=.44, madlo=0):
        """Sedadlo; x, y střed sedáku, z podlaha, yaw 0 / 180 / ±90."""
        M = s.M
        c, q = round(math.cos(math.radians(yaw))), round(math.sin(math.radians(yaw)))
        i0 = len(M.v)
        w = sirka / 2 - .005
        sm = s.k.get("skorepina", "sed_skorepina")
        if s.k.get("jemne", True):
            s._sedadlo_jemne(x, y, z, c, q, w, zz, mat, sm, madlo)
            s.sed.append((x, y, z + zz, yaw))
            s._prekazka(x, y, z, c, q, zz, sirka)
            return
        sk = poly((.21, zz - .03), (.20, zz - .075), (-.17, zz - .085), (-.235, zz - .02), (-.325, zz + .52), (-.30, zz + .56), (-.265, zz + .53), (-.19, zz + .02), (-.15, zz - .01))
        M.slab(sk, -w, w, sm)
        M.slab(poly((.215, zz - .025), (.21, zz + .015), (-.14, zz + .02), (-.15, zz - .015)), -w + .02, w - .02, mat)
        M.slab(poly((-.185, zz + .04), (-.262, zz + .50), (-.235, zz + .50), (-.155, zz + .05)), -w + .025, w - .025, mat)
        if madlo:
            for u, v in ((-w + .02, -w + .05), (w - .05, w - .02)):
                M.box(-.325, -.30, u, v, zz + .50, zz + .60, s.k.get("tyc", "tyc"))
            M.box(-.33, -.295, -w + .02, w - .02, zz + .59, zz + .62, s.k.get("tyc", "tyc"))
        M.box(-.14, .10, -.05, .05, 0, zz - .07, "int_tmava")
        for j in range(i0, len(M.v)):
            a, b, h = M.v[j]
            M.v[j] = (x + a * c - b * q, y + a * q + b * c, z + h)
            n = M.n[j]
            M.n[j] = np.array((n[0] * c - n[1] * q, n[0] * q + n[1] * c, n[2]))
        s.sed.append((x, y, z + zz, yaw))
        s._prekazka(x, y, z, c, q, zz, sirka)

    def _prekazka(s, x, y, z, c, q, zz, sirka):
        q = [(x + a * c - b * q, y + a * q + b * c) for a, b in ((-.32, -sirka / 2), (.21, sirka / 2))]
        s.prek.append((*sorted((q[0][0], q[1][0])), *sorted((q[0][1], q[1][1])), z, z + zz + .58, "sedadlo"))

    def _sedadlo_jemne(s, x, y, z, c, q, w, zz, mat, sm, madlo):
        """Sedadlo zblízka: zaoblená skořepina, polstry s oblými hranami a okrajem skořepiny kolem, ohýbané madlo. Rozměry jako základní."""
        M = s.M
        i0, f0 = len(M.v), len(M.f)
        obl = lambda p, r: p.buffer(-r, quad_segs=2).buffer(r, quad_segs=2)
        sk = poly((.21, zz - .03), (.19, zz - .075), (.02, zz - .09), (-.17, zz - .085), (-.235, zz - .02), (-.285, zz + .25), (-.325, zz + .50), (-.315, zz + .555),
                  (-.285, zz + .57), (-.262, zz + .53), (-.228, zz + .28), (-.19, zz + .03), (-.15, zz - .01), (.0, zz - .022), (.19, zz - .012))
        M.slab(sk, -w, w, sm, .014)
        M.slab(obl(poly((.217, zz - .02), (.212, zz + .012), (.15, zz + .028), (-.07, zz + .012), (-.14, zz + .025), (-.15, zz - .02)), .012), -w + .028, w - .028, mat, .016)
        M.slab(obl(poly((-.18, zz + .045), (-.214, zz + .24), (-.256, zz + .49), (-.228, zz + .50), (-.196, zz + .42), (-.175, zz + .26), (-.148, zz + .10), (-.145, zz + .05)), .012),
               -w + .034, w - .034, mat, .016)
        if madlo:
            t = s.k.get("tyc", "tyc")
            u = w - .05
            M.tube([(-.30, -u, zz + .52), (-.318, -u, zz + .59), (-.322, -u + .025, zz + .617), (-.323, -u + .06, zz + .622), (-.323, u - .06, zz + .622),
                    (-.322, u - .025, zz + .617), (-.318, u, zz + .59), (-.30, u, zz + .52)], .013, t, 8, cap=False)
        M.box(-.14, .10, -.05, .05, zz - .13, zz - .07, "int_tmava", .012)
        M.box(-.08, .04, -.035, .035, 0, zz - .12, "int_tmava", .012)
        M.box(-.11, .07, -.075, .075, 0, .012, "kov", .004)
        vyhladit(M, f0)
        for j in range(i0, len(M.v)):
            a, b, h = M.v[j]
            M.v[j] = (x + a * c - b * q, y + a * q + b * c, z + h)
            n = M.n[j]
            M.n[j] = np.array((n[0] * c - n[1] * q, n[0] * q + n[1] * c, n[2]))

    def volno(s, on):
        """Volné úseky u stěny: mezi dveřmi, skříněmi, klouby a příčkami."""
        xb = s.kl if on == "L" and s.kl is not None else s.xb
        a, b = s.xa + (.10 if s.zadni else .25), xb - (.10 if s.predni and s.kp is None else .25 if s.kp is None else .35)
        ob = [(x0 - .16, x1 + .16) for (o, (x0, x1)) in s.dv if o == on]
        ob += [(u, v) for o, u, v, _ in s.boxy if o == on]
        ob += [tuple(q) for q in s.k.get("stani", {}).get(on, ())]
        r = [(a, b)]
        for u, v in ob:
            r = [q for (c, d) in r for q in ((c, min(d, u)), (max(c, v), d)) if q[1] - q[0] > .02]
        out = []
        for c, d in r:                               # rozdělit podle výšky podlahy
            for u, v, z in s.podl:
                p, q = max(c, u), min(d, v)
                if q - p > .5:
                    out.append((p, q, z))
        return out

    def sedadla(s):
        k, S = s.k, s.S
        mat = k.get("sedak", "sedak")
        w = S.w - T - .035
        rozt = k.get("roztec", .76)
        s.uvnitr = []                                # vnitřní okraje sedadel pro tyče
        for on in "LR":
            sg = 1 if on == "L" else -1
            n = k.get("sed", {}).get(on, 2)
            if not n:
                continue
            mista = []
            for a, b, z in s.volno(on):
                m = int((b - a + .06) / rozt)
                if m < 1:
                    continue
                d = (b - a) / m
                for i in range(m):
                    mista.append((a + d * (i + .5) + .05, z, .45))
            for o, a, b, z in s.boxy:                # na podbězích proti sobě
                if o == on and z - s.zf((a + b) / 2) < .75 and k.get("na_podbezich", True) and not s.kabina((a + b) / 2):
                    m = max(1, int((b - a + .1) / .76))
                    d = (b - a) / m
                    if m == 1 and b - a > 1.0:
                        q = max(.18, min(.27, (b - a - .66) / 2))      # opěradla zády k sobě se nesmí křížit
                        for x, y in ((a + q, 180), (b - q, 0)):
                            mista.append((x, z, .30, y))
                    else:
                        for i in range(m):
                            mista.append((a + d * (i + .5) + (.05 if i >= m / 2 else -.05), z, .30, 0 if i >= m / 2 else 180))
            for q in mista:
                x, z, zz = q[:3]
                yaw = q[3] if len(q) > 3 else 180 if any(u <= x <= v for u, v in k.get("otoc", ())) else 0
                m = 1 if on == "R" and s.uzke[0] < x < s.uzke[1] else n
                for j in range(m):
                    s.sedadlo(x, sg * (w - .22 - .455 * j), z, yaw, mat, zz, madlo=1)
                s.uvnitr.append((on, x - (.31 if yaw == 0 else -.31), sg * (w - .455 * m + .0), z))
        for x, y, yaw in k.get("navic", ()):
            s.sedadlo(x, y, s.zf(x), yaw, mat)

    # --- tyče ---
    def tyce(s):
        M, S, k = s.M, s.S, s.k
        mat = k.get("tyc", "tyc")
        w = S.w - T
        zs = s.z_strop
        yb = w - .58
        for sg in (1, -1):
            a, b = s.xa + .15, (s.kl if sg > 0 and s.kl is not None else s.xb) - .15
            zt = max(zs - .22, s.zmin + 1.9)
            M.tube([(a, sg * yb, zt), (b, sg * yb, zt)], .016, mat, 6)
            n = max(1, int((b - a) / 1.7))
            for i in range(n + 1):
                x = a + (b - a) * i / n
                M.tube([(x, sg * yb, zt), (x, sg * yb, zs)], .012, mat, 5, cap=False)
        svis = []
        for (on, (x0, x1)), i in s.dv.items():
            sg = 1 if on == "L" else -1
            if s.kabina((x0 + x1) / 2):
                continue
            for x in (x0 - .07, x1 + .07):
                if s.xa + .05 < x < s.xb - .05:
                    svis.append((x, sg * (w - .46)))
                    # zástěna u dveří
                    z = s.zf(x)
                    y0, y1 = sorted((sg * (w - .02), sg * (w - .44)))
                    M.box(x - .012, x + .012, y0, y1, z + .12, z + .95, "int_stena")
                    s.prek.append((x - .015, x + .015, y0, y1, z, z + .98, "zastena"))
                    M.box(x - .015, x + .015, y0, y1, z + .95, z + .98, mat)
            if x1 - x0 > 1.1 and s.zf((x0 + x1) / 2) < .6:
                svis.append(((x0 + x1) / 2, sg * (w - .75)))
        last = {}
        for on, x, y, z in s.uvnitr:
            if last.get(on, -9) + 1.3 < x and all(abs(x - u) + abs(y - v) > .5 for u, v in svis):
                svis.append((x, y)); last[on] = x
        for x, y in svis:
            M.tube([(x, y, s.zf(x)), (x, y, zs - .0)], .017, mat, 12 if k.get("jemne", True) else 7, cap=False)
            s.svisle.append((x, y))
            if k.get("jemne", True):                       # patky tyče
                z = s.zf(x)
                M.tube([(x, y, z), (x, y, z + .018)], .034, "int_tmava", 12)
                M.tube([(x, y, zs - .025), (x, y, zs)], .030, "int_tmava", 12)
        if k.get("jemne", True):                           # závěsná madla na podélných tyčích
            for sg in (1, -1):
                for x in np.arange(s.xa + .55, s.xb - .5, .62):
                    if any(abs(x - u) < .12 and sg * v > 0 for u, v in svis):
                        continue
                    y, zt = sg * yb, max(zs - .22, s.zmin + 1.9)
                    M.box(x - .018, x + .018, y - .006, y + .006, zt - .13, zt + .018, "int_tmava", .003)
                    M.tube([(x + .055 * math.sin(t), y, zt - .172 - .045 * math.cos(t)) for t in np.linspace(0, 2 * math.pi, 13)], .011, "cerna", 6, cap=False)
        # označovač jízdenek u dveří
        for (on, (x0, x1)), i in s.dv.items():
            sg = 1 if on == "L" else -1
            x = x1 + .07
            if x < s.xb - .05 and not s.kabina(x):
                z = s.zf(x) + 1.05
                y = sg * (w - .46)
                M.box(x - .06, x + .06, y - .05, y + .05, z, z + .24, "zluta", .015)
                M.box(x - .035, x + .035, y - sg * .055, y - sg * .049, z + .13, z + .20, "displej")
            x = x0 - .07                             # tlačítko STOP na druhé tyči
            if x > s.xa + .05 and not s.kabina(x):
                z, y = s.zf(x) + 1.15, sg * (w - .46)
                M.box(x - .028, x + .028, y - .035, y + .035, z, z + .11, "int_tmava", .008)
                yy = y - sg * .036
                q = [(x - .016, yy, z + .03), (x + .016, yy, z + .03), (x + .016, yy, z + .08), (x - .016, yy, z + .08)]
                M.quad(*(q if sg > 0 else q[::-1]), "svetla_zadni")
        # informační obrazovky pod stropem
        for x in ([s.xb - .10] if s.predni else []) + ([(s.xa + s.xb) / 2] if s.xb - s.xa > 6 else []):
            M.box(x - .03, x + .03, -.33, .33, zs - .32, zs - .02, "int_tmava", .01)
            M.box(x - .036, x - .03, -.30, .30, zs - .29, zs - .05, "obrazovka")

    # --- kabina řidiče ---
    def kabiny(s):
        for key, x in (("f", s.kp), ("r", s.kz)):
            if x is None:
                continue
            S, M = s.S, s.M
            d = 1 if key == "f" else -1              # směr jízdy z této kabiny
            typ = s.k.get("typ_kabiny", "tram")
            xe = (S.x1 if key == "f" else S.x0)
            z = s.zf(x + d * .3)
            zc = getattr(s, "zc_" + key, s.z_okno)
            # příčka
            p = rez(S, z, s.z_okno).union(Polygon(s.prof + [(-1.0, s.z_okno - .001), (1.0, s.z_okno - .001)]).buffer(0))
            if typ == "bus":                         # řidič vlevo, vpravo volný průchod
                p = p.intersection(box(.06, 0, 9, 9))
                otvor = rnd(box(.15, z + 1.15, 1.02, min(z + 1.95, s.z_strop - .15)), .05)
            else:
                otvor = rnd(box(-.98, z + 1.05, -.42, z + 1.92), .05).union(rnd(box(-.30, z + 1.05, .30, z + 1.92), .05)).union(rnd(box(.42, z + 1.05, .98, z + 1.92), .05))
            a, b = sorted((x, x + d * .04))
            zh = z + 2.0
            kl = s.kl if key == "f" and s.kl is not None and s.kl < s.kp else None
            if kl is not None:                       # kabina do L: přepážka vlevo, podélná stěna, zástěna u dveří
                cele = p
                p = cele.intersection(box(-9, 0, s.ysp, z + .95))
                otvor = Polygon()
                lev = cele.intersection(box(s.ysp, 0, 9, 9)).difference(rnd(box(s.ysp + .12, z + 1.0, .98, z + 1.85), .05))
                deska_x(M, lev, kl, kl + .04, "int_tmava", "int_stena")
                s.prek += [(a, b, -S.w, s.ysp, z, z + .95, "zastena"), (kl, kl + .04, s.ysp, S.w, z, zh, "kabina"), (kl, x + .04, s.ysp - .04, s.ysp, z, zh, "kabina")]
                deska_y(M, box(kl, z, x + .04, s.z_strop).difference(rnd(box(kl + .12, z + 1.0, x - .10, z + 1.85), .05)), s.ysp - .04, s.ysp, "int_stena", "int_tmava")
            deska_x(M, p.difference(otvor), a, b, *(("int_tmava", "int_stena") if d > 0 else ("int_stena", "int_tmava")))
            if kl is None:
                s.prek.append((a, b, .06 if typ == "bus" else -S.w, S.w, z, zh, "kabina"))
            if typ == "bus":                         # dvířka kabiny
                a, b = sorted((x + d * .04, x + d * .95))
                s.prek.append((a, b, .04, .08, z, z + 1.05, "kabina"))
                M.box(a, b, .04, .08, z + .05, z + 1.05, "int_tmava", .01)
            # pult podle čelního skla
            q = [c.bounds[1] for sd in (1, -1) for c in polygony(S.sklo[sd].intersection(box(0, 0, S.hf, 99) if key == "f" else box(S.hr, 0, S.U, 99))) if c.area > .05]
            zp = float(np.interp(min(q), S.cab[key]["v"], S.cab[key]["z"])) if q else z + .85
            zp = min(max(zp - .02, z + .70), z + 1.02)
            nos = S.pudorys(zp, T)
            xn = nos.bounds[2] if d > 0 else nos.bounds[0]
            hl = s.k.get("pult", .62)
            yo = (-9 if typ == "tram" else .04, 9)
            pl = nos.intersection(box(*sorted((xn - d * hl, xn + d)), 0, 0) if False else box(min(xn - d * hl, xn + d), yo[0], max(xn - d * hl, xn + d), yo[1]))
            pm = s.k.get("pult_mat", "int_tmava")
            M.flat(pl, zp, True, pm)
            if not pl.is_empty:
                bb = pl.bounds
                xk = xn - d * hl
                g = LineString([(xk, -9), (xk, 9)]).intersection(nos)
                ya, yb = max(g.bounds[1], yo[0]), g.bounds[3]
                q = [(xk, ya, z), (xk, yb, z), (xk, yb, zp), (xk, ya, zp)]
                M.quad(*(q if d < 0 else q[::-1]), pm)
                s.prek.append((min(xk, xn), max(xk, xn), ya, yb, z, zp, "pult"))
                if typ == "bus":
                    q = [(min(xk, xn), ya, z), (max(xk, xn), ya, z), (max(xk, xn), ya, zp), (min(xk, xn), ya, zp)]
                    M.quad(*q, "int_tmava")
            ys = .58 if typ == "bus" else s.k.get("ridic_y", 0.0)
            xk = xn - d * hl
            P = lambda *c: poly(*[(xk + d * a, h) for a, h in c])
            s.pristroje(xk, d, ys, zp, typ, nos, ya if not pl.is_empty else -1.0, yb if not pl.is_empty else 1.0)
            xs = xk - d * s.k.get("ridic_x", .42)    # střed sedáku řidiče
            zz = min(.50, zp - z - .28)
            s.sedadlo(xs, ys, z, 0 if d > 0 else 180, "int_tmava", zz, .50)
            s.ridic = s.sed.pop()
            s.stani = s.misto_u_kabiny(d, x, kl, typ)
            M.box(xs - d * .27 - .04, xs - d * .27 + .04, ys - .13, ys + .13, z + zz + .55, z + zz + .78, "int_tmava", .02)

    def pristroje(s, xk, d, ys, zp, typ, nos, ymin, ymax):
        """Stanoviště řidiče podle úvodního filmu: světlý šikmý pult s tlačítky po stranách, obrazovky v rámečcích,
        ovladač jízdy (šalina) nebo volant (autobus, trolejbus). xk = hrana pultu u řidiče, d = směr jízdy."""
        M = s.M
        P = lambda *c: poly(*[(xk + d * a, h) for a, h in c])
        bus = typ == "bus"
        sire = .52 if bus else .84
        y0, y1 = max(ys - sire, ymin + .10), min(ys + sire, ymax - .10)
        M.slab(P((-.02, zp - .02), (-.02, zp + .012), (.0, zp + .022), (.23, zp + .09), (.25, zp + .075), (.25, zp - .02)),
               y0, y1, "svetleseda", .008)
        M.tube([(xk - d * .025, y0, zp + .008), (xk - d * .025, y1, zp + .008)], .016, "kov", 8)
        sklon = .068 / .23
        n = np.array((-d * sklon, 0, 1.0)); n /= np.linalg.norm(n)

        def na(a, y, h=0.0):                        # bod na šikmé ploše (a od hrany, h nad plochou)
            return np.array((xk + d * a, y, zp + .022 + a * sklon)) + n * h

        def tlacitko(a, y, mat, r=.015, v=.014):
            M.tube([na(a, y, -.002), na(a, y, .004)], r * 1.4, "cerna", 12)
            M.tube([na(a, y, .004), na(a, y, v)], r, mat, 12)

        def ctverec(a, y, sa, sy, mat, h):          # plochá destička v rovině pultu
            q = [na(a - sa, y - sy, h), na(a - sa, y + sy, h), na(a + sa, y + sy, h), na(a + sa, y - sy, h)]
            M.quad(*(q if d < 0 else q[::-1]), mat)
        # jen materiály mimo atlas (svítící a kovové): drobné plošky by se v atlasu nezapekly
        barvy = ("svetla_zadni", "zluta", "int_svetlo", "obrazovka", "kov", "oranzova", "int_svetlo", "displej",
                 "svetla_zadni", "kov")
        for strana in (-1, 1):                      # tři řady tlačítek na každém křídle
            for r, a in enumerate((.055, .11, .165)):
                for i in range(3 if bus else 6):
                    y = ys + strana * (.40 + i * .065)
                    if y0 + .03 < y < y1 - .03 and not (bus and r == 0 and i == 0):
                        tlacitko(a, y, barvy[(i * 3 + r * 4 + (strana > 0) * 5) % len(barvy)])
            ya_, yb_ = sorted((ys + strana * .37, ys + strana * (sire - .03)))
            ya_, yb_ = max(ya_, y0 + .02), min(yb_, y1 - .02)
            if yb_ - ya_ > .08:                     # tmavé linky mezi skupinami
                ctverec(.205, (ya_ + yb_) / 2, .004, (yb_ - ya_) / 2, "tmavoseda", .002)
        # kryt obrazovek s rámečky a jednoduchým obsahem (bez textu)
        M.slab(P((.085, zp + .03), (.13, zp + .19), (.20, zp + .21), (.26, zp + .08)), ys - .34, ys + .34, "svetleseda", .012)
        nq = np.array((-d * .160, 0, .045)); nq /= np.linalg.norm(nq)

        def obr(y, v, h=0.0):                       # bod na čele krytu (v = 0 dole, 1 nahoře)
            return np.array((xk + d * (.085 + .045 * v), y, zp + .03 + .16 * v)) + nq * h

        def dil(ya_, yb_, v0, v1, mat, h):
            q = [obr(ya_, v0, h), obr(yb_, v0, h), obr(yb_, v1, h), obr(ya_, v1, h)]
            M.quad(*(q if d < 0 else q[::-1]), mat)
        for stred, sirka in ((ys - .165, .135), (ys + .165, .135)):
            dil(stred - sirka - .012, stred + sirka + .012, .14, .93, "cerna", .014)
            dil(stred - sirka, stred + sirka, .19, .88, "obrazovka", .016)
            dil(stred - sirka + .012, stred + sirka - .012, .80, .84, "int_svetlo", .018)
            for i in range(4):
                dil(stred - sirka + .03 + i * .065, stred - sirka + .07 + i * .065, .24, .30 + .11 * ((i * 2 + 1) % 4),
                    "int_svetlo" if i % 2 else "bila", .018)
        if bus:
            R, cx, cz = .22, xk - d * .12, zp + .04
            r = [(cx + d * R * math.cos(t) * .92, ys + R * math.sin(t), cz + R * math.cos(t) * .38)
                 for t in np.linspace(0, 2 * math.pi, 29)]
            M.tube(r, .018, "cerna", 8, cap=False)
            M.tube([(cx, ys, cz), (cx + d * .10, ys, cz - .25)], .03, "cerna", 8)
            M.tube([(cx, ys, cz - .012), (cx, ys, cz + .018)], .055, "cerna", 14)
            for t in (1.57, -1.57, 3.14):
                M.tube([(cx, ys, cz), (cx + d * R * math.cos(t) * .92, ys + R * math.sin(t), cz + R * math.cos(t) * .38)],
                       .012, "cerna", 6, cap=False)
            return
        # nouzové tlačítko a ovladač jízdy vlevo
        tlacitko(.07, ys - .31, "svetla_zadni", .026, .032)
        yj = min(ys + .46, y1 - .08)
        M.box(xk - d * .07 - .06, xk - d * .07 + .06, yj - .055, yj + .055, zp - .03, zp + .03, "tmavoseda", .015)
        M.tube([(xk - d * .07, yj, zp + .02), (xk - d * .10, yj, zp + .13)], .016, "kov", 8)
        M.box(xk - d * .105 - .032, xk - d * .105 + .032, yj - .045, yj + .045, zp + .115, zp + .165, "cerna", .02)

    def misto_u_kabiny(s, d, x, kl, typ):
        """Kde stojí hráč, který chce převzít řízení: (x, y, z, natočení) a zóna (x0, x1, y0, y1)."""
        w = s.S.w - T
        if typ == "bus":                             # vedle řidiče u předních dveří
            return (x + d * .55, -d * .62, s.zf(x + d * .55), 0 if d > 0 else 180), (*sorted((x - d * .55, x + d * 1.15)), *sorted((-d * w, d * .04)))
        a = kl if kl is not None else x
        return (a - d * .35, 0.0, s.zf(a - d * .35), 0 if d > 0 else 180), (*sorted((a - d * 1.2, x)), -w, w)

    # --- drobnosti jako v úvodním filmu: běhoun v uličce, soklové topení, rámečky s linkou, větrací mřížky ---
    def detaily(s):
        S, M = s.S, s.M
        w = S.w - T
        for a, b, z in s.podl:
            p = S.pudorys(z, T + .02).intersection(box(max(a, s.xa) + .05, -.24, min(b, s.xb) - .05, .24))
            for j in s.jamy:
                p = p.difference(j.buffer(.02))
            for q in polygony(p):
                if q.area > .05:
                    M.flat(q, z + .003, True, "int_tmava")
        for on, sg in (("L", 1), ("R", -1)):
            for a, b, z in s.volno(on):
                y0, y1 = sorted((sg * (w - .002), sg * (w - .055)))
                M.box(a, b, y0, y1, z + .02, z + .17, "seda", .012)
                r0, r1 = sorted((sg * (w - .055), sg * (w - .058)))
                for h in (.06, .11):
                    M.box(a + .04, b - .04, r0, r1, z + h, z + h + .018, "int_tmava")
        # rámečky na šikmé ploše nad okny: schéma linky (bez nápisů a log)
        (y0, z0), (y1, z1) = s.prof[0], s.prof[1]
        u = np.array([y1 - y0, z1 - z0]); u /= np.linalg.norm(u)
        n = np.array([-u[1], u[0]])                      # do vozu
        if n[0] > 0:
            n = -n
        kus = max(1, int((s.xb - s.xa - .8) / 1.6))
        for i in range(kus):
            x = s.xa + .4 + (s.xb - s.xa - .8) * (i + .5) / kus
            for sg in (1, -1):
                def plat(xa, xb, t0, t1, h, mat):
                    q = []
                    for xx, t in ((xa, t0), (xb, t0), (xb, t1), (xa, t1)):
                        v = np.array([y0, z0]) + (np.array([y1, z1]) - (y0, z0)) * t + n * h
                        q.append((xx, sg * v[0], v[1]))
                    M.quad(*(q if sg > 0 else q[::-1]), mat)
                plat(x - .42, x + .42, .16, .86, .004, "kov")
                plat(x - .40, x + .40, .22, .80, .006, "bila")
                plat(x - .34, x + .34, .47, .55, .008, "oranzova")
                for k in range(6):
                    xk = x - .32 + .128 * k
                    plat(xk - .014, xk + .014, .43, .59, .010, "svetla_zadni" if k == i % 6 else "cerna")
        # větrací mřížky uprostřed stropu
        x = s.xa + 1.4
        while x < s.xb - 1.0:
            M.box(x - .30, x + .30, -.17, .17, s.z_strop - .012, s.z_strop + .005, "svetleseda", .004)
            for k in range(5):
                y = -.12 + .06 * k
                M.box(x - .26, x + .26, y - .012, y + .012, s.z_strop - .016, s.z_strop - .011, "kov")
            x += 2.7

    def steny(s):
        """Kolize bočních stěn (bez dveří) a zaoblených čel."""
        S = s.S
        zd, zh = s.zmin, s.z_okno + .1
        for sg, on in ((1, "L"), (-1, "R")):
            y = sorted((sg * (S.w - T), sg * (S.w + .05)))
            a = S.x0
            for x0, x1 in sorted(d for o, d in s.dv if o == on) + [(S.x1, None)]:
                if x0 > a + .02:
                    s.prek.append((a, x0, *y, zd, zh, "stena"))
                a = x1 or a
        nos = S.pudorys(s.zmin + 1.0, T)
        ys = np.linspace(-S.w + T, S.w - T, 11)
        for on, k, d in ((s.predni, 2, 1), (s.zadni, 0, -1)):
            if on:
                for y0, y1 in zip(ys[:-1], ys[1:]):
                    q = nos.intersection(LineString([(-99, (y0 + y1) / 2), (99, (y0 + y1) / 2)]))
                    if not q.is_empty:
                        e = q.bounds[k]
                        s.prek.append((*sorted((e, e + d * .30)), y0, y1, zd, zh, "stena"))

    def postav(s):
        with s.M.skup("+int"):
            s.obklad()
            s.podbehy()
            s.strop()
            s.podlaha()
            s.pruchody()
            s.sedadla()
            s.tyce()
            s.detaily()
            s.kabiny()
        s.steny()
        return s
