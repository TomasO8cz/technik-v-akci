"""Nákladní auta po vzoru Scania: tahač s návěsem, skříňové rozvážkové a sklápěč. Bez log a nápisů.

Stejné souřadnice jako auta: metry, x dopředu, y doleva, z nahoru, počátek na zemi uprostřed délky.
Tahač a návěs jsou samostatné sítě, ať se souprava ve hře láme v točnici.
"""
import math

import numpy as np

import interier as I
from karoserie import kolo
from sit import Mesh, elipsa, poly, rect

R_KOLA, R_NAVES = 0.507, 0.536          # 315/70 R22,5 a 385/65 R22,5
CEP = 1.15                               # výška točnice


# ---------------------------------------------------------------- kola
def kolo_nakladni(druh, lod=0):
    """'predni', 'zadni' (dvojmontáž) nebo 'naves'; střed v počátku, vnější strana +y."""
    if druh == "naves":
        return kolo(R_NAVES, 0.385, 10, lod)
    if druh == "predni":
        return kolo(R_KOLA, 0.315, 10, lod)
    M = Mesh()
    k = kolo(R_KOLA, 0.30, 10, lod)
    M.add(k, (0, 0.165, 0))
    M.add(kolo(R_KOLA, 0.30, 10, max(lod, 1)), (0, -0.165, 0))
    return M


NAZVY_KOL = {"predni": "kolo_507_315", "zadni": "kolo_507_dvoj", "naves": "kolo_536_385"}


def napravy(seznam):
    """[(x, druh, řídí)] -> kola se jmény L/P; x měřeno od zadku."""
    out = []
    for n, (x, druh, ridi) in enumerate(seznam):
        y = {"predni": 1.07, "zadni": 0.93, "naves": 1.04}[druh]
        for s, strana in ((1, "L"), (-1, "P")):
            out.append(dict(nazev=f"{strana}{n + 1}", druh=druh, x=x, y=s * y,
                            z=R_NAVES if druh == "naves" else R_KOLA, otoceno=s < 0, ridi=ridi))
    return out


# ---------------------------------------------------------------- pomocné díly
def valec_x(M, x0, x1, y, z, ry, rz, mat, seg=20, cela=True):
    """Ležatý (eliptický) válec podél x se zaoblenými čely."""
    a = np.linspace(0, 2 * math.pi, seg + 1)
    d = min(0.12, (x1 - x0) / 6)
    rezy = [(x0, 0.82), (x0 + d * 0.3, 0.93), (x0 + d, 1.0), (x1 - d, 1.0), (x1 - d * 0.3, 0.93), (x1, 0.82)]
    for (xa, fa), (xb, fb) in zip(rezy[:-1], rezy[1:]):
        for u0, u1 in zip(a[:-1], a[1:]):
            P = [(xa, y + ry * fa * math.cos(u0), z + rz * fa * math.sin(u0)),
                 (xb, y + ry * fb * math.cos(u0), z + rz * fb * math.sin(u0)),
                 (xb, y + ry * fb * math.cos(u1), z + rz * fb * math.sin(u1)),
                 (xa, y + ry * fa * math.cos(u1), z + rz * fa * math.sin(u1))]
            um = (u0 + u1) / 2
            M.quad(*P, mat, ((fa - fb) / max(xb - xa, 1e-3) * min(ry, rz), math.cos(um), math.sin(um)))
    if cela:
        for x, sg in ((x0, -1), (x1, 1)):
            c = (x, y, z)
            n = np.array((sg, 0.0, 0.0))
            for u0, u1 in zip(a[:-1], a[1:]):
                M.tri(c, (x, y + ry * .82 * math.cos(u0), z + rz * .82 * math.sin(u0)),
                      (x, y + ry * .82 * math.cos(u1), z + rz * .82 * math.sin(u1)), mat, n, n, n)


def blatnik(M, x, y, r, sirka, mat="plast", od=10, do=170):
    """Oblouk nad kolem."""
    uhly = np.linspace(math.radians(od), math.radians(do), 9)
    y0, y1 = y - sirka / 2, y + sirka / 2
    for u0, u1 in zip(uhly[:-1], uhly[1:]):
        for rr, sg in ((r + 0.035, 1), (r, -1)):
            P = [(x + rr * math.cos(u0), y0, R_KOLA + rr * math.sin(u0)),
                 (x + rr * math.cos(u1), y0, R_KOLA + rr * math.sin(u1)),
                 (x + rr * math.cos(u1), y1, R_KOLA + rr * math.sin(u1)),
                 (x + rr * math.cos(u0), y1, R_KOLA + rr * math.sin(u0))]
            M.quad(*P, mat, (sg * math.cos((u0 + u1) / 2), 0, sg * math.sin((u0 + u1) / 2)))
        for yy, sy in ((y0, -1), (y1, 1)):
            M.quad((x + r * math.cos(u0), yy, R_KOLA + r * math.sin(u0)),
                   (x + (r + .035) * math.cos(u0), yy, R_KOLA + (r + .035) * math.sin(u0)),
                   (x + (r + .035) * math.cos(u1), yy, R_KOLA + (r + .035) * math.sin(u1)),
                   (x + r * math.cos(u1), yy, R_KOLA + r * math.sin(u1)), mat, (0, sy, 0))


def zadni_svetla(M, x, z, w=1.05, lod=0):
    for s in (1, -1):
        M.box(x - 0.03, x + 0.03, s * w - 0.20, s * w + 0.20, z - 0.07, z + 0.07, "plast", 0.01)
        M.box(x - 0.045, x - 0.03, s * w - 0.17, s * w + 0.02, z - 0.05, z + 0.05, "svetlo_zadni")
        M.box(x - 0.045, x - 0.03, s * w + 0.04, s * w + 0.17, z - 0.05, z + 0.05, "blinkr")
    M.box(x - 0.045, x - 0.02, -0.26, 0.26, z - 0.06, z + 0.05, "spz")


def ram(M, x0, x1, z=0.78):
    for s in (1, -1):
        M.box(x0, x1, s * 0.50 - 0.05, s * 0.50 + 0.05, z, z + 0.26, "ocel", 0.015)
    for x in np.linspace(x0 + 0.2, x1 - 0.2, max(3, int((x1 - x0) / 1.4))):
        M.box(x - 0.05, x + 0.05, -0.46, 0.46, z + 0.05, z + 0.20, "ocel")


# ---------------------------------------------------------------- kabina
PROFIL = {  # (z, o kolik je čelo za nejpřednějším bodem); okna = (z dole, z nahoře)
    "R": dict(urovne=[(1.12, 0.0), (2.05, 0.02), (3.00, 0.13), (3.30, 0.24), (3.55, 0.42), (3.72, 0.75)],
              celni=(2.10, 2.98), bocni=(2.12, 2.90), delka=2.28, bok_okno=(0.34, 1.42), zf=1.45),
    "P": dict(urovne=[(1.12, 0.0), (1.90, 0.02), (2.75, 0.13), (2.98, 0.26), (3.10, 0.50)],
              celni=(1.95, 2.72), bocni=(1.97, 2.66), delka=1.96, bok_okno=(0.34, 1.40), zf=1.35),
}


def kabina(M, typ, xc_predek, lod=0):
    """Kabina s čelem v x = xc_predek. Vrátí údaje o místě řidiče (nebo None)."""
    P = PROFIL[typ]
    w, r = 1.24, 0.24
    zz = [u[0] for u in P["urovne"]]
    odsun = [u[1] for u in P["urovne"]]
    celo = lambda z: xc_predek - float(np.interp(z, zz, odsun))
    xb = xc_predek - P["delka"]
    (w0, w1), (b0, b1) = P["celni"], P["bocni"]
    d0, d1 = P["bok_okno"]
    urovne = sorted(set(zz + [w0 - 0.06, w0, w1, w1 + 0.06, b0, b1, P["zf"]]))
    yo = w - r                                                  # čelní sklo po rohy
    arc = 4 if lod == 0 else 2

    def prstenec(z):
        """[(bod, normála, úsek, poloha)] po obvodu; úsek: bok, roh, celo, zada."""
        xf = celo(z)
        out = []
        boky = [P["delka"], d1 + 0.06, d1, d0, d0 - 0.06, r]      # vzdálenosti od čela
        for d in boky:
            out.append(((xf - d if d < P["delka"] else xb, w), (0, 1, 0), "bok", d))
        for i in range(1, arc):
            a = math.pi / 2 * (1 - i / arc)
            out.append(((xf - r + r * math.cos(a), w - r + r * math.sin(a)), (math.cos(a), math.sin(a), 0), "roh", 0))
        for y in (yo, yo - 0.05, 0.03, -0.03, -(yo - 0.05), -yo):
            out.append(((xf, y), (1, 0, 0), "celo", y))
        for i in range(1, arc):
            a = -math.pi / 2 * i / arc
            out.append(((xf - r + r * math.cos(a), -(w - r) + r * math.sin(a)), (math.cos(a), math.sin(a), 0), "roh", 0))
        for d in boky[::-1]:
            out.append(((xf - d if d < P["delka"] else xb, -w), (0, -1, 0), "bok", d))
        out.append(((xb, -w + 0.01), (-1, 0, 0), "zada", 0))
        out.append(((xb, w - 0.01), (-1, 0, 0), "zada", 0))
        return out

    sklo = "sklo" if lod == 0 else "sklo_dalka"

    def material(a, b, z):
        """Materiál buňky mezi body prstence a, b ve výšce z."""
        usek = a[2] if a[2] == b[2] else "roh"
        if usek == "celo":
            y = (a[3] + b[3]) / 2
            if w0 < z < w1:
                return "plast" if abs(y) < 0.03 or abs(y) > yo - 0.05 else sklo
            return "plast" if w0 - 0.06 < z < w1 + 0.06 else "lak"
        if usek == "bok":
            d = (a[3] + b[3]) / 2
            if d0 < d < d1 and b0 < z < b1:
                return sklo
            if (d0 - 0.06 < d < d1 + 0.06) and b0 - 0.06 < z < b1 + 0.08:
                return "plast"
        if usek == "roh" and w0 - 0.06 < z < w1:
            return "plast"
        return "lak"

    rings = [prstenec(z) for z in urovne]
    for z0, z1, A, B in zip(urovne[:-1], urovne[1:], rings[:-1], rings[1:]):
        n = len(A)
        for i in range(n):
            j = (i + 1) % n
            mat = material(A[i], A[j], (z0 + z1) / 2)
            q = [(*A[i][0], z0), (*A[j][0], z0), (*B[j][0], z1), (*B[i][0], z1)]
            na, nb = np.array(A[i][1], float), np.array(A[j][1], float)
            M.tri(q[0], q[1], q[2], mat, na, nb, nb)
            M.tri(q[0], q[2], q[3], mat, na, nb, na)
            if lod == 0 and mat in ("lak", "plast") and z1 > P["zf"]:      # vnitřní obložení
                qi = [np.array(v) - np.array(m) * 0.035 for v, m in zip(q, (na, nb, nb, na))]
                vm = "strop" if z0 >= w1 else "interier"
                M.tri(qi[0], qi[2], qi[1], vm, -na, -nb, -nb)
                M.tri(qi[0], qi[3], qi[2], vm, -na, -na, -nb)
    # střecha a spodek
    for ring, z, smer, mat in ((rings[-1], urovne[-1], 1, "lak"), (rings[0], urovne[0], -1, "plast")):
        body = [np.array((*q[0], z)) for q in ring]
        stred = sum(body) / len(body)
        nrm = np.array((0.0, 0, smer))
        for i in range(len(body)):
            M.tri(stred, body[i], body[(i + 1) % len(body)], mat, nrm, nrm, nrm)
            if lod == 0 and smer > 0:
                d = np.array((0, 0, -0.035))
                M.tri(stred + d, body[(i + 1) % len(body)] + d, body[i] + d, "strop", -nrm, -nrm, -nrm)
    predek(M, celo, w, typ, lod)
    if lod:
        return None
    # interiér
    M.interier_od = len(M.f)                     # od této plochy jsou díly kabiny (zapect_kabiny.py)
    zf = P["zf"]
    vz = (0, 0, 1)
    M.quad((xb + 0.04, -w + 0.04, zf), (celo(zf) - 0.05, -w + 0.04, zf), (celo(zf) - 0.05, w - 0.04, zf),
           (xb + 0.04, w - 0.04, zf), "interier", vz)
    xs = celo(w0) - 0.05
    tach, lic = I.palubka(M, xs, w0 - 0.04, w - 0.12, zf, y_ridic=0.66)
    M.quad((xs - 0.21, -w + 0.12, w0 - 0.05), (xs + 0.04, -w + 0.12, w0 - 0.02), (xs + 0.04, w - 0.12, w0 - 0.02),
           (xs - 0.21, w - 0.12, w0 - 0.05), "plast", vz)
    oko = np.array((celo(w0) - 1.05, 0.66, w0 + 0.42))
    zs = oko[2] - 0.78
    x_sed = oko[0] - 0.09
    for y in (0.66, -0.66):
        I.sedadlo(M, x_sed, y, zf, zs, zs + 0.70, 0.52)
    M.box(xs - 0.75, lic + 0.1, -0.28, 0.28, zf, zf + 0.30, "interier", 0.06)     # kryt motoru
    I.pedaly(M, xs - 0.05, 0.66, zf)
    vx = oko[0] + 0.46
    vz_v = oko[2] - (oko[2] - tach[2]) * (vx - oko[0]) / (tach[0] - oko[0]) - 0.12
    vol = np.array((vx, 0.66, min(max(vz_v, oko[2] - 0.52), oko[2] - 0.32)))
    I.ovladace_u_volantu(M, vol)
    I.zrcatko(M, celo(w1) - 0.10, w1 - 0.06)
    return dict(oko=oko, volant=vol, rucicka=tach, meritko_volantu=1.25)


def predek(M, celo, w, typ, lod):
    """Maska, nárazník, světla, sluneční clona, zrcátka, stěrače, schůdky."""
    w0, w1 = PROFIL[typ]["celni"]
    x = celo(0.9)
    xb = celo(1.12) - PROFIL[typ]["delka"]
    # nárazník se schody pod dveřmi
    M.box(x - 0.55, x + 0.03, -w, w, 0.44, 1.12, "lak", 0.10)
    M.box(x + 0.02, x + 0.05, -0.72, 0.72, 0.52, 0.80, "plast", 0.01)
    for s in (1, -1):
        M.box(x + 0.02, x + 0.055, s * 0.98 - 0.19, s * 0.98 + 0.19, 0.62, 0.90, "plast", 0.012)
        M.box(x + 0.05, x + 0.065, s * 0.93 - 0.11, s * 0.93 + 0.11, 0.70, 0.86, "svetlo_kryt", 0.006)
        M.box(x + 0.06, x + 0.07, s * 0.90 - 0.04, s * 0.90 + 0.04, 0.74, 0.82, "svetlo_predni")
        M.box(x + 0.05, x + 0.065, s * 1.10 - 0.045, s * 1.10 + 0.045, 0.70, 0.86, "blinkr", 0.006)
        for z in (0.50, 0.82):
            M.box(x - 1.62 - 0.52, x - 1.62, s * 1.12 - 0.10, s * 1.12 + 0.10, z, z + 0.05, "hlinik")
        M.box(x - 2.16, x - 1.60, s * 1.02 - 0.10, s * 1.02 + 0.06, 0.46, 1.12, "plast", 0.04)
        blatnik(M, x - 1.02, s * 1.06, R_KOLA + 0.07, 0.36)
    M.box(celo(0.7) + 0.03, celo(0.7) + 0.045, -0.26, 0.26, 0.56, 0.68, "spz")
    # maska: tmavá deska s lamelami
    gx = celo(1.6)
    M.box(gx - 0.01, gx + 0.015, -0.93, 0.93, 1.16, w0 - 0.22, "tma", 0.02)
    lamel = 4 if typ == "R" else 3
    for i in range(lamel if lod == 0 else 2):
        z = 1.22 + i * (w0 - 1.50) / lamel
        g = celo(z)
        M.box(g, g + 0.04, -0.90, 0.90, z, z + 0.075, "plast", 0.015)
        if lod == 0:
            M.box(g + 0.035, g + 0.05, -0.88, 0.88, z + 0.055, z + 0.07, "chrom")
    # sluneční clona
    sx = celo(w1 + 0.08)
    M.slab(poly((sx - 0.05, w1 + 0.16), (sx + 0.20, w1 + 0.03), (sx + 0.20, w1 + 0.00), (sx - 0.05, w1 + 0.08)),
           -w + 0.10, w - 0.10, "plast")
    # zrcátka na ramenech
    for s in (1, -1):
        mx = celo(2.4) + 0.14
        M.tube([(celo(w1) - 0.25, s * w, w1 - 0.05), (mx, s * (w + 0.11), w1 - 0.15),
                (mx, s * (w + 0.15), w0 + 0.05), (celo(w0) - 0.25, s * w, w0 - 0.05)], 0.022, "plast", 6)
        M.box(mx - 0.06, mx + 0.07, s * (w + 0.17) - 0.10, s * (w + 0.17) + 0.10, w0 + 0.22, w1 - 0.22, "plast", 0.04)
        M.box(mx - 0.068, mx - 0.06, s * (w + 0.17) - 0.085, s * (w + 0.17) + 0.085, w0 + 0.25, w1 - 0.26, "chrom")
        M.box(mx - 0.04, mx + 0.05, s * (w + 0.17) - 0.09, s * (w + 0.17) + 0.09, w0 + 0.03, w0 + 0.18, "plast", 0.03)
    if lod:
        return
    for y0, y1 in ((0.95, 0.18), (0.05, -0.72)):               # stěrače
        M.tube([(celo(w0 + 0.03) + 0.025, y0, w0 + 0.03), (celo(w0 + 0.12) + 0.025, y1, w0 + 0.12)], 0.012, "plast", 5)
    d0, d1 = PROFIL[typ]["bok_okno"]
    for s in (1, -1):                                          # spáry dveří a kliky
        x0, x1 = celo(1.5) - d1 - 0.14, celo(1.5) - d0 + 0.14
        for xx in (x0, x1):
            M.box(xx - 0.006, xx + 0.006, s * w - 0.004, s * w + 0.006, 1.18, PROFIL[typ]["bocni"][1] + 0.12, "tma")
        M.box(x0 + 0.10, x0 + 0.26, s * w - 0.004, s * w + 0.025, 1.72, 1.78, "plast", 0.015)


def spojler(M, predek_x, lod=0):
    """Střešní deflektor vysoké kabiny tahače."""
    x0, x1 = predek_x - 2.28, predek_x - 1.00
    M.slab(poly((x0, 3.71), (x1, 3.71), (x1 - 0.12, 3.76), (x0 + 0.05, 3.99), (x0, 3.99)), -1.16, 1.16, "lak")


# ---------------------------------------------------------------- vozy
def tahac(lod=0):
    L = 5.95
    M = Mesh()
    xf, xr = L - 1.45, L - 1.45 - 3.70
    info = kabina(M, "R", L - 0.07, lod)
    spojler(M, L - 0.07, lod)
    ram(M, 0.05, L - 1.0)
    # točnice
    M.box(xr + 0.05, xr + 1.05, -0.48, 0.48, CEP - 0.11, CEP - 0.04, "ocel", 0.03)
    M.lathe([(0.0, -0.001), (0.06, 0.0)], "tma", 10, (xr + 0.55, 0, CEP))
    M.box(xr + 0.20, xr + 0.90, -0.30, 0.30, CEP - 0.20, CEP - 0.11, "ocel")
    # nádrže mezi nápravami
    valec_x(M, xr + 0.75, xf - 1.28, 0.92, 0.74, 0.30, 0.32, "hlinik", 20 if lod == 0 else 10)
    valec_x(M, xr + 0.75, xr + 1.45, -0.92, 0.74, 0.28, 0.28, "hlinik", 16 if lod == 0 else 8)
    M.box(xr + 1.55, xf - 1.30, -1.18, -0.66, 0.45, 1.02, "plast", 0.08)        # baterie a výfuk
    for s in (1, -1):
        blatnik(M, xr, s * 0.93, R_KOLA + 0.07, 0.66, od=20, do=160)
    zadni_svetla(M, 0.05, 0.72, 0.72, lod)
    return M, napravy([(xf, "predni", True), (xr, "zadni", False)]), info, dict(tocnice=(xr + 0.55, 0.0, CEP)), L


def _podvozek_navesu(M, L, nap, lod):
    for x in nap:
        for s in (1, -1):
            blatnik(M, x, s * 1.04, R_NAVES + 0.09, 0.42, od=30, do=150)
    ram(M, 0.15, L - 3.4, 0.86)
    xn = L - 3.6                                                # opěrné nohy
    for s in (1, -1):
        M.box(xn - 0.07, xn + 0.07, s * 0.86 - 0.07, s * 0.86 + 0.07, 0.30, 1.14, "ocel", 0.01)
        M.box(xn - 0.16, xn + 0.16, s * 0.86 - 0.13, s * 0.86 + 0.13, 0.27, 0.31, "ocel")
    for s in (1, -1):                                           # boční zábrany
        for z in (0.62, 0.90):
            M.box(nap[-1] + 0.85, xn - 0.4, s * 1.22 - 0.02, s * 1.22 + 0.02, z, z + 0.10, "hlinik")
        for x in np.linspace(nap[-1] + 0.95, xn - 0.5, 4):
            M.box(x - 0.03, x + 0.03, s * 1.18 - 0.03, s * 1.18 + 0.01, 0.62, 1.14, "ocel")
    M.box(0.0, 0.10, -1.18, 1.18, 0.48, 0.58, "ocel", 0.01)      # zadní nárazník
    for s in (1, -1):
        M.box(0.02, 0.10, s * 0.55 - 0.04, s * 0.55 + 0.04, 0.55, 0.95, "ocel")
    zadni_svetla(M, 0.04, 0.78, 0.95, lod)


def naves_plachta(lod=0):
    L, w = 13.6, 1.25
    M = Mesh()
    nap = [2.89, 4.20, 5.51]
    _podvozek_navesu(M, L, nap, lod)
    M.box(0.0, L, -w - 0.02, w + 0.02, 1.12, 1.30, "ocel", 0.02)
    M.box(0.06, L - 0.10, -w, w, 1.30, 3.92, "plachta", 0.02)
    M.box(0.02, L - 0.02, -w - 0.015, w + 0.015, 3.90, 4.00, "hlinik", 0.03)
    M.box(L - 0.12, L, -w - 0.01, w + 0.01, 1.30, 3.92, "hlinik", 0.02)     # čelo
    M.box(0.0, 0.08, -w - 0.01, w + 0.01, 1.30, 3.92, "hlinik", 0.01)       # zadní dveře
    M.box(-0.004, 0.002, -0.008, 0.008, 1.32, 3.90, "tma")
    for y in (-0.82, -0.30, 0.30, 0.82):
        M.tube([(-0.02, y, 1.34), (-0.02, y, 3.86)], 0.018, "chrom", 5)
    if lod < 2:
        for x in np.arange(0.75, L - 0.6, 0.62 if lod == 0 else 1.86):     # stahovací popruhy
            for s in (1, -1):
                M.box(x - 0.015, x + 0.015, s * w - 0.002, s * w + 0.008, 1.34, 3.88, "plast")
                M.box(x - 0.035, x + 0.035, s * w - 0.002, s * w + 0.028, 1.22, 1.34, "hlinik")
        for x in np.arange(0.5, L - 0.5, 1.2):                              # reflexní pruh
            for s in (1, -1):
                M.box(x, x + 0.6, s * (w + 0.02), s * (w + 0.028), 1.17, 1.22, "blinkr")
        M.box(-0.006, 0.0, -1.20, 1.20, 1.16, 1.24, "svetlo_zadni")
    return M, napravy([(x, "naves", False) for x in nap]), None, dict(cep=(L - 1.70, 0.0, CEP),
                                                                     osa_naprav=nap[1]), L


def naves_cisterna(lod=0):
    L = 12.4
    M = Mesh()
    nap = [1.90, 3.21, 4.52]
    _podvozek_navesu(M, L, nap, lod)
    M.box(0.1, L - 0.1, -0.85, 0.85, 1.10, 1.22, "ocel", 0.02)
    seg = {0: 32, 1: 16, 2: 8}[lod]
    valec_x(M, 0.45, L - 0.35, 0.0, 2.34, 1.24, 1.10, "hlinik", seg)
    for x in (1.4, 4.4, 7.4, 10.4):
        valec_x(M, x - 0.06, x + 0.06, 0.0, 2.34, 1.262, 1.122, "ocel", seg, cela=False)
        M.box(x - 0.25, x + 0.25, -0.75, 0.75, 1.18, 1.45, "ocel", 0.04)
    if lod < 2:
        M.box(1.0, L - 1.0, -0.28, 0.28, 3.43, 3.48, "ocel")                 # lávka a poklopy
        for x in (2.2, 4.8, 7.4, 10.0):
            M.box(x - 0.24, x + 0.24, -0.24, 0.24, 3.47, 3.56, "hlinik", 0.03)
        for z in np.arange(1.35, 3.4, 0.30):
            M.box(0.36, 0.40, 0.45, 0.80, z, z + 0.04, "hlinik")
        for y in (0.45, 0.80):
            M.tube([(0.38, y, 1.2), (0.38, y, 3.45)], 0.022, "hlinik", 6)
        M.box(0.40, 0.42, -0.62, -0.22, 1.72, 2.02, "blinkr")                  # výstražná tabule
        M.box(L - 0.30, L - 0.28, -0.20, 0.20, 1.55, 1.85, "blinkr")
    return M, napravy([(x, "naves", False) for x in nap]), None, dict(cep=(L - 1.55, 0.0, CEP),
                                                                     osa_naprav=nap[1]), L


def skrinovy(lod=0):
    L = 8.60
    M = Mesh()
    xf, xr = L - 1.45, L - 1.45 - 4.80
    info = kabina(M, "P", L - 0.07, lod)
    ram(M, 0.10, L - 1.0)
    x1, w = L - 2.20, 1.27
    M.box(0.02, x1, -w, w, 1.22, 1.34, "ocel", 0.02)
    M.box(0.02, x1, -w, w, 1.34, 3.55, "korba_skrin", 0.03)
    for s in (1, -1):
        for z in (1.34, 3.47):
            M.box(0.02, x1, s * w - 0.004, s * w + 0.012, z, z + 0.08, "hlinik")
        blatnik(M, xr, s * 0.93, R_KOLA + 0.07, 0.64, od=20, do=160)
        M.box(xr + 0.75, xf - 1.35, s * 1.20 - 0.02, s * 1.20 + 0.02, 0.62, 0.92, "hlinik")
    for x in (0.02, x1 - 0.09):
        for s in (1, -1):
            M.box(x, x + 0.09, s * w - 0.05, s * w + 0.014, 1.34, 3.55, "hlinik")
    M.box(0.0, 0.02, -0.006, 0.006, 1.36, 3.52, "tma")
    for y in (-0.62, 0.62):
        M.tube([(-0.015, y, 1.38), (-0.015, y, 3.45)], 0.018, "chrom", 5)
    M.box(0.0, 0.12, -1.18, 1.18, 0.55, 0.65, "ocel", 0.01)
    valec_x(M, xf - 2.55, xf - 1.45, 0.92, 0.72, 0.28, 0.28, "hlinik", 16 if lod == 0 else 8)
    zadni_svetla(M, 0.02, 0.88, 0.90, lod)
    return M, napravy([(xf, "predni", True), (xr, "zadni", False)]), info, {}, L


def sklapec(lod=0):
    L = 9.20
    M = Mesh()
    nap = [L - 1.45, L - 3.45, 3.05, 1.70]
    info = kabina(M, "P", L - 0.07, lod)
    ram(M, 0.20, L - 1.0, 0.86)
    x0, x1, w = 0.10, L - 2.25, 1.25
    # korba: dno, boky lehce rozevřené, čela; nahoře otevřená
    M.box(x0, x1, -w + 0.12, w - 0.12, 1.30, 1.45, "korba", 0.03)
    for s in (1, -1):
        dole, hore = s * (w - 0.14), s * w
        M.quad((x0, hore, 2.55), (x1, hore, 2.55), (x1, dole, 1.40), (x0, dole, 1.40), "korba", (0, s, -0.1))
        M.quad((x0, hore - s * 0.06, 2.55), (x1, hore - s * 0.06, 2.55), (x1, dole - s * 0.06, 1.45),
               (x0, dole - s * 0.06, 1.45), "korba", (0, -s, 0.1))
        M.box(x0, x1, hore - 0.07, hore + 0.03, 2.53, 2.62, "ocel", 0.015)
        for x in np.linspace(x0 + 0.15, x1 - 0.15, 6 if lod < 2 else 3):
            M.tube([(x, hore + s * 0.01, 2.52), (x, dole + s * 0.01, 1.42)], 0.035, "korba", 4)
    for x, z1, sg in ((x0, 2.55, -1), (x1, 2.95, 1)):
        for xx, n in ((x, sg), (x - sg * 0.07, -sg)):
            M.quad((xx, -w + 0.14, 1.40), (xx, w - 0.14, 1.40), (xx, w, z1), (xx, -w, z1), "korba", (n, 0, 0))
        M.box(x - 0.08, x + 0.02 if sg < 0 else x + 0.01, -w, w, z1 - 0.06, z1 + 0.03, "ocel", 0.015)
    M.quad((x0 + 0.08, -w + 0.19, 1.47), (x1 - 0.08, -w + 0.19, 1.47), (x1 - 0.08, w - 0.19, 1.47),
           (x0 + 0.08, w - 0.19, 1.47), "tma", (0, 0, 1))
    for x in nap[2:]:
        for s in (1, -1):
            blatnik(M, x, s * 0.93, R_KOLA + 0.07, 0.66, od=35, do=145)
    for s in (1, -1):
        blatnik(M, nap[1], s * 1.06, R_KOLA + 0.07, 0.36, od=20, do=160)
    valec_x(M, nap[2] + 0.75, nap[1] - 0.75, 0.90, 0.80, 0.30, 0.34, "hlinik", 16 if lod == 0 else 8)
    M.box(0.20, 0.32, -1.15, 1.15, 0.62, 0.74, "ocel", 0.01)
    zadni_svetla(M, 0.18, 0.92, 0.85, lod)
    return (M, napravy([(nap[0], "predni", True), (nap[1], "predni", True), (nap[2], "zadni", False),
                        (nap[3], "zadni", False)]), info, {}, L)


VOZY = {
    "tahac": ("Scania R 450, tahač", "tahac", tahac),
    "skrin": ("Scania P 280, skříňový rozvážkový", "skrinovy", skrinovy),
    "sklapec": ("Scania G 410, sklápěč 8×4", "sklapec", sklapec),
}
NAVESY = {
    "naves_plachta": ("Plachtový návěs 13,6 m", naves_plachta),
    "naves_cisterna": ("Cisternový návěs", naves_cisterna),
}


def postav(id, lod=0):
    """(síť, kola, kabina, body připojení) posunuté tak, aby počátek byl uprostřed délky na zemi."""
    fce = (VOZY[id][2] if id in VOZY else NAVESY[id][1])
    M, kola, info, body, L = fce(lod)
    posun = np.array((-L / 2, 0, 0))
    M.v = [v + posun for v in M.v]
    for k in kola:
        k["x"] -= L / 2
    if info:
        info = {n: (v + posun if isinstance(v, np.ndarray) else v) for n, v in info.items()}
    for n in ("tocnice", "cep"):
        if n in body:
            body[n] = (body[n][0] - L / 2, body[n][1], body[n][2])
    if "osa_naprav" in body:
        body["osa_naprav"] -= L / 2
    return M, kola, info, body


def pro_nahled(id):
    """Síť s kabinou a volantem pro náhled z místa řidiče."""
    M, _kola, info, _body = postav(id, 0)
    v = I.volant(0.185 * info["meritko_volantu"])
    M.add(I.natoceny(v, info["volant"], I.SKLON_VOLANTU + 6))
    return M, tuple(info["oko"])
