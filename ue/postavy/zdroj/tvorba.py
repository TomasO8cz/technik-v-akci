"""Vlastní animace složené v klip.py ze základních klipů (CC0) a cílů pro ruce a nohy.
Spuštění: python3 tvorba.py [jména…] → animace_data/*.npz; FBX potom udělá animace.py. Potřebuje jen numpy.
Souřadnice pomůcek (stěna, tyč, volant, žebřík) jsou v POMUCKY a jdou i do animace.json, aby je hra uměla postavit na správné místo.
"""
import sys
from klip import *
D_ = -1.                                                                       # dopředu = -Y
STENA = -.60; TYC = (-.27, -.33); PRICKA = .28; ZEBRIK = -.37                    # stěna před postavou, svislá tyč v MHD, rozteč a vzdálenost příček
VOLANT = dict(stred=(0, -.17, .93), r=.185, sklon=28); BUS = dict(stred=(0, -.17, .885), r=.225, sklon=62)
S = {}                                                                         # jméno: (funkce, smyčka, k čemu)


def kl(jm, delka, smycka, ucel):
    def d(f): S[jm] = (lambda: f(Cas(delka, smycka)), smycka, ucel); return f
    return d
def oba(f):
    for z, s in ((1., "_l"), (-1., "_r")): f(z, s)
def stoj(c, zaklad="Idle", klid=.75, cykly=None): return Klip(zaklad, c, cykly or max(1, round(c.d / 2.5))).zmraz(klid)
def hr(K, v, smer=False):
    """Bod (nebo směr) zadaný ve vzpřímeném postoji přenese do natočeného hrudníku."""
    D = K.D[:, IX["spine_03"]]; v = np.broadcast_to(np.asarray(v, float), (K.F, 3)); return np.einsum("fij,fj->fi", D, v) if smer else K.P[:, IX["spine_03"]] + np.einsum("fij,fj->fi", D, v - P0[IX["spine_03"]])
def dech(K, a=1.2, n=1): return K.trup(K.cas.s(n, 0, a), hlava=.8)


# ================================================================ práce elektrikáře
@kl("Measure", 4, True, "měření multimetrem: oba hroty na svorkách v rozvaděči, pohled na displej a zpět")
def _(c):
    K = stoj(c).trup(9, otoceni=c.s(1, 0, 2)); po = c.k((0, 0), (1.7, 0), (2.1, 1), (3.2, 1), (3.7, 0)); K.hlava(4 + 18 * po, otoceni=14 * po, uklon=3 * po)
    dx = c.k((0, 0), (.5, 0), (.75, .06), (1.6, .06), (3.3, .06), (3.7, 0)); dy = c.k((0, 0), (.5, 0), (.62, .05), (.75, 0), (3.35, 0), (3.52, .05), (3.7, 0)); m = c.sum(.002, 3)
    K.nastroj("_r", "hrot", c.v(-.05 + dx * .7, STENA + dy, 1.30 - dx * .5 + m), (.22, -1, -.12), (.35, -.1, 1), posun=.085); return K.nastroj("_l", "hrot", c.v(.05 + m, STENA, 1.27), (-.22, -1, -.12), (-.35, -.1, 1), posun=.085)

def _(c):
    K = stoj(c).trup(9, otoceni=c.s(1, 0, 2)); po = c.k((0, 0), (1.7, 0), (2.1, 1), (3.2, 1), (3.7, 0)); K.hlava(4 + 16 * po, otoceni=16 * po, uklon=3 * po)
    dx = c.k((0, 0), (.5, 0), (.75, .06), (1.6, .06), (3.3, .06), (3.7, 0)); dy = c.k((0, 0), (.5, 0), (.62, .05), (.75, 0), (3.35, 0), (3.52, .05), (3.7, 0)); m = c.sum(.003, 3)
    K.ruka("_r", c.v(-.07 + dx * .8, -.47 + dy, 1.27 - dx * .5 + m), (.28, -1, .18), (.55, .2, -.8), "spetka"); return K.ruka("_l", c.v(.09 + m, -.47, 1.25), (-.28, -1, .18), (-.55, .2, -.8), "spetka")

@kl("MeterHold", 4, True, "drží multimetr, otáčí voličem a čte hodnotu")
def _(c):
    K = dech(stoj(c)); K.hlava(20 + c.s(1, 1, 2), otoceni=6); a = c.k((0, 0), (.6, 0), (.9, 35), (1.3, 35), (1.6, 70), (3, 70), (3.6, 0)); od = c.k((0, 0), (2, 0), (2.5, 1), (3.1, 1), (3.6, 0)); n = j(np.array([-.12, .70, .66]))
    K.nastroj("_l", "multimetr", c.v(.05, -.34, 1.15), n, (.05, -.65, .75)); return K.nastroj("_r", "hrot", K.bod("_l", (.078, .050, -.005)) + c.v(-.13 * od, .05 * od, -.05 * od), -n + np.array([.25, 0, 0]), (.75, -.45, .25), kroutit=a - 35)

def _(c):
    K = dech(stoj(c)); K.hlava(20 + c.s(1, 1, 2), otoceni=6); a = c.k((0, 0), (.6, 0), (.9, 35), (1.3, 35), (1.6, 70), (3, 70), (3.6, 0)); od = c.k((0, 0), (2, 0), (2.5, 1), (3.1, 1), (3.6, 0))
    K.ruka("_l", c.v(.07, -.30, 1.13), (-.55, -.75, .30), (-.35, .30, .90), "telefon"); R = rotv([0, -.4, 1], a - 35); return K.ruka("_r", c.v(-.02 - .10 * od, -.28 + .03 * od, 1.205 - .06 * od), (.65, -.55, -.35), (.3, .2, -1), "spetka", zapesti=R)

@kl("Screw", 2.4, True, "šroubování šroubovákem do svorky nebo krabice před sebou")
def _(c):
    K = stoj(c).trup(10, otoceni=6 + c.s(3, 0, 1.2)); K.hlava(8, uklon=5); a = c.k(*[(i * .8 + t, v) for i in range(3) for t, v in ((0, -30), (.42, 60), (.52, 60), (.74, -30))]); zp = c.k(*[(i * .8 + t, v) for i in range(3) for t, v in ((0, 0), (.44, 0), (.6, .012), (.74, 0))])
    K.nastroj("_r", "sroubovak", c.v(.0, STENA + zp, 1.27), (.10, -1, .02), (.8, 0, -.6), kroutit=a, posun=.205, loket=(-.8, .35, -.75)); return K.nastroj("_l", "hrot", c.v(.05, STENA + .02, 1.25), (-.35, -1, -.1), (-.45, -.2, 1), posun=.02)

def _(c):
    K = stoj(c).trup(10, otoceni=6 + c.s(3, 0, 1.2)); K.hlava(8, uklon=5); a = c.k(*[(i * .8 + t, v) for i in range(3) for t, v in ((0, -25), (.42, 65), (.52, 65), (.74, -25))]); zp = c.k(*[(i * .8 + t, v) for i in range(3) for t, v in ((0, 0), (.44, 0), (.6, .012), (.74, 0))]); r = np.radians(a)
    K.ruka("_r", c.v(-.03, -.42 + zp, 1.22), (.12, -1, .05), c.v(np.cos(r), 0, -np.sin(r)), "drzi", (-.8, .35, -.75)); return K.ruka("_l", c.v(.09, -.46, 1.20), (-.45, -1, .25), (-.8, 0, -.45), "spetka")

@kl("Wire", 4, True, "zapojování: rovná vodiče, zastrkává je do svorek a zatáhne za ně")
def _(c):
    K = stoj(c).trup(9, otoceni=c.k((0, -3), (1, 3), (2, 4), (3, -3))); K.hlava(9, otoceni=c.k((0, 5), (1, -5), (2, -5), (3, 5)), uklon=c.s(1, 0, 3))
    x = c.k((0, -.11), (.5, -.03), (1.5, -.03), (2.1, -.11), (3.5, -.11)); y = c.k((0, .16), (.6, .02), (.8, .05), (1, 0), (1.35, .05), (1.55, 0), (2.1, .16)); z = c.k((0, 1.16), (.6, 1.30), (1.5, 1.30), (2.1, 1.16))
    K.nastroj("_r", "hrot", c.v(x, STENA + y, z), (.25, -1, -.08), (.4, -.1, 1), posun=.04); x = c.k((0, .05), (1.8, .10), (2.4, .03), (3.3, .03), (3.9, .05)); y = c.k((0, .14), (1.8, .14), (2.4, .03), (2.6, .06), (2.8, 0), (3.2, .03), (3.7, .14)); z = c.k((0, 1.17), (1.8, 1.19), (2.4, 1.38), (3.2, 1.38), (3.8, 1.17)); return K.nastroj("_l", "hrot", c.v(x, STENA + y, z), (-.25, -1, -.08), (-.4, -.1, 1), posun=.04)

def _(c):
    K = stoj(c).trup(9, otoceni=c.k((0, -3), (1, 3), (2, 4), (3, -3))); K.hlava(9, otoceni=c.k((0, 5), (1, -5), (2, -5), (3, 5)), uklon=c.s(1, 0, 3))
    x = c.k((0, -.13), (.5, -.04), (1.5, -.04), (2.1, -.13), (3.5, -.13)); y = c.k((0, -.36), (.6, -.49), (.8, -.46), (1, -.50), (1.35, -.46), (1.55, -.50), (2.1, -.36)); z = c.k((0, 1.12), (.6, 1.28), (1.5, 1.28), (2.1, 1.12))
    K.ruka("_r", c.v(x, y, z), (.35, -1, .25), (.6, .1, -.8), "spetka"); x = c.k((0, .05), (1.8, .10), (2.4, .03), (3.3, .03), (3.9, .05)); y = c.k((0, -.38), (1.8, -.38), (2.4, -.48), (2.6, -.45), (2.8, -.50), (3.2, -.47), (3.7, -.38)); z = c.k((0, 1.14), (1.8, 1.16), (2.4, 1.36), (3.2, 1.36), (3.8, 1.14)); return K.ruka("_l", c.v(x, y, z), (-.35, -1, .3), (-.6, .1, -.8), "spetka")

@kl("Crimp", 2.4, True, "krimpování a stříhání kabelu kleštěmi před sebou")
def _(c):
    K = dech(stoj(c)); K.trup(5); K.hlava(17, uklon=-4); w = c.k((0, 0), (.35, 1), (.75, 1), (1.05, 0), (1.35, 1), (1.7, 1), (2.05, 0)); K.trup(2.5 * w)
    K.nastroj("_r", "kleste", c.v(-.075, -.29 - .004 * w, 1.09), (.62, -.45, .64), (.3, -.75, -.6), [("tyc", .55 + .45 * w), ("hrnek", .45 * (1 - w))]); return K.nastroj("_l", "hrot", K.bod("_r", (.07, .034, .150)) + c.v(.03, 0, .012), (-.9, -.1, -.35), (-.35, -.8, .5))

def _(c):
    K = dech(stoj(c)); K.trup(5); K.hlava(17, uklon=-4); w = c.k((0, 0), (.35, 1), (.75, 1), (1.05, 0), (1.35, 1), (1.7, 1), (2.05, 0)); K.trup(2.5 * w)
    K.ruka("_r", c.v(-.055 - .006 * w, -.32, 1.12), (.55, -.62, .45), (.75, .35, -.3), [("tyc", .45 + .55 * w), ("volne", .55 * (1 - w))]); return K.ruka("_l", c.v(.085, -.33 + .01 * w, 1.155), (-.75, -.6, .1), (-.35, .35, -.85), "spetka")

@kl("Drill", 1.6, True, "vrtání vrtačkou do zdi oběma rukama")
def _(c):
    K = stoj(c, klid=.95); t = c.s(24, 0, .0016) + c.s(17, 1, .0012); tl = c.k((0, 0), (.8, 1)); K.panev((0, -.035, -.03)); K.trup(13 + 2 * tl, otoceni=10); K.hlava(4, otoceni=-6, uklon=-5)
    K.nastroj("_r", "vrtacka", c.v(-.07 + t, -.34 - .025 * tl, 1.22 + t), (.03, -1, 0), (1, 0, 0), loket=(-1, .5, -.45)); return K.ruka("_l", K.bod("_r", (.095, .012, .028)), (-.75, -.65, .15), (-.1, -.1, 1), "hrnek", (.9, .1, -.9))

def _(c):
    K = stoj(c, klid=.95); t = c.s(24, 0, .0016) + c.s(17, 1, .0012); tl = c.k((0, 0), (.8, 1)); K.panev((0, -.035, -.03)); K.trup(13 + 2 * tl, otoceni=10); K.hlava(-2, otoceni=-6)
    K.ruka("_r", c.v(-.06 + t, -.33 - .025 * tl, 1.27 + t), (.05, -1, .12), (1, .05, 0), "pest", (-1, .5, -.35)); return K.ruka("_l", c.v(.03 + t, -.47 - .025 * tl, 1.21 - t), (-.35, -.5, 1), (-.7, -.4, -.1), "drzi", (1, .1, -.8))

@kl("Breaker", 2, False, "zapnutí nebo vypnutí jističe v rozvaděči")
def _(c):
    K = stoj(c); w = c.k((0, 0), (.6, 1), (1.4, 1), (2, 0)); K.trup(7 * w, otoceni=9 * w); K.hlava(-3 * w, otoceni=-6 * w); z = c.k((0, 1.40), (.75, 1.40), (.95, 1.475), (1.15, 1.475), (1.6, 1.40)); y = c.k((0, -.42), (.6, -.44), (.75, -.485), (.95, -.485), (1.2, -.42)); return K.ruka("_r", c.v(-.08, y, z), (.12, -1, .25), (.25, .15, -1), "ukaz", w=w)

@kl("Typing", 3, True, "psaní na klávesnici nebo ovládání panelu vestoje")
def _(c):
    K = dech(stoj(c)); K.trup(6); K.hlava(12 + c.k((0, 0), (1, 0), (1.4, -9), (2.1, -9), (2.5, 0)))
    for z, s, q in ((1, "_l", 1), (-1, "_r", 5)): K.ruka(s, c.v(z * .10 + c.sum(.018, q, (2, 3, 5)), -.36 + c.sum(.012, q + 1, (3, 4, 7)), 1.075 + np.abs(c.sum(.022, q + 2, (7, 9, 11)))), (-.2 * z, -1, -.12), (0, -.1, -1), "psani")
    return K

@kl("Tablet", 4, True, "kontrola schématu na tabletu, občas ťukne")
def _(c):
    K = dech(stoj(c)); K.hlava(21 + c.s(1, 0, 2), otoceni=c.k((0, 4), (2, -3))); n = j(np.array([0, .66, .75])); K.nastroj("_l", "tablet", c.v(-.005, -.36, 1.13), n, (0, -.75, .66)); y = c.k((0, 1), (.5, 1), (.7, 0), (.85, 1), (1.3, 1), (1.45, 0), (1.6, 1), (2.4, 1), (2.6, 0), (3.1, 0), (3.3, 1)); p = c.k((0, 0), (2.6, -.02), (3.1, .05), (3.5, 0)); x = c.k((0, 0), (1, .03), (1.45, .05), (2.6, -.02))
    return K.nastroj("_r", "prst", K.bod("_l", (.185, .045, 0)) + np.c_[x, 0 * x, 0 * x] + n * (.006 + .035 * y)[:, None] + np.array([0, -.75, .66]) * p[:, None], (.35, -.75, -.62), (.3, .55, -.6))

def _(c):
    K = dech(stoj(c)); K.hlava(21 + c.s(1, 0, 2), otoceni=c.k((0, 4), (2, -3))); K.ruka("_l", c.v(.13, -.30, 1.10), (-.75, -.65, .1), (-.2, .25, 1), "deska"); y = c.k((0, 0), (.5, 0), (.7, 1), (.85, 0), (1.3, 0), (1.45, 1), (1.6, 0), (2.4, 0), (2.6, 1), (3.1, 1), (3.3, 0)); p = c.k((0, 0), (2.6, 0), (3.1, .07), (3.5, 0)); x = c.k((0, 0), (1, .03), (1.45, .05), (2.6, -.02)); return K.ruka("_r", c.v(-.05 + x, -.285 - p, 1.235 - .03 * y), (.45, -.75, -.42), (.3, .2, -1), "ukaz")

def klek(c, a=.0):
    """Klek na pravém koleni, levá noha pokrčená vpředu."""
    K = stoj(c, klid=.9); K.panev((0, .06, -.44), drz_nohy=False); nz = P0[IX["foot_l"]][2]; K.noha("_l", c.v(.13, -.27, nz), np.repeat(np.eye(3)[None], c.F, 0), (.25, -1, .2)); R = euler(np.full(c.F, 62.)); K.noha("_r", c.v(-.13, .47, .135), R, (-.12, -1, -.5)); K.D[:, IX["ball_r"]] = euler(np.full(c.F, 8.)); K.fk(); return K

@kl("RepairLoop", 4, True, "oprava zásuvky nebo krabice u podlahy vkleče, dokola")
def _(c):
    K = klek(c); K.trup(20, otoceni=c.s(1, 0, 3)); K.hlava(12, uklon=c.s(1, 1, 3)); a = c.k(*[(i * 1. + t, v) for i in range(4) for t, v in ((0, -20), (.5, 60), (.6, 60), (.9, -20))]); r = np.radians(a)
    K.nastroj("_r", "sroubovak", c.v(0, -.70, .52), (.08, -1, -.25), (.8, 0, -.6), kroutit=a, posun=.205); return K.nastroj("_l", "hrot", c.v(.05, -.68, .50), (-.35, -1, -.3), (-.45, -.4, 1), posun=.02)

@kl("LadderUp", 1.2, True, "lezení po žebříku nahoru, na místě; za jednu smyčku o 56 cm výš")
def _(c): return zebrik(c, 1)
@kl("LadderDown", 1.2, True, "lezení po žebříku dolů, na místě; za jednu smyčku o 56 cm níž")
def _(c): return zebrik(c, -1)

def zebrik(c, sm):
    """Příčky po PRICKA; střídá pravá ruka + levá noha a naopak. Držená příčka klesá stejnou rychlostí, jakou hra zvedá postavu."""
    K = stoj(c, klid=1); K.panev((.008, .05, -.03), drz_nohy=False); u = c.t / c.d; F = c.F; K.panev(c.v(c.s(1, 0, .018), 0, c.s(2, 0, .006)), drz_nohy=False); K.trup(5, uklon=c.s(1, 0, 3), otoceni=c.s(1, 0, 4)); K.hlava(-14 if sm > 0 else 12, otoceni=0 if sm > 0 else 14)
    def krok(faze):
        """Výška 0…2 příčky: drží (klesá) 62 % času, zbytek přehmat nahoru; zvednuti = odtažení od žebříku."""
        x = np.mod(u * sm + faze, 1); q = np.clip((x - .62) / .38, 0, 1); e = q ** 3 * (10 - 15 * q + 6 * q * q); return np.where(x < .62, 0, 2 * e) - 2 * x, np.where(x < .62, 0, np.sin(np.pi * q))
    for z, s, f in ((1., "_l", 0.), (-1., "_r", .5)):
        h, o = krok(f); K.ruka(s, c.v(z * .17, ZEBRIK + .05 * o, 1.62 + PRICKA * (h + .75) + .02 * o), (.0, -.55, 1), (0, -1, -.35), [("tyc", 1 - o * .7), ("rovne", o * .7)], (z * .9, .3, -.8)); h, o = krok(f + .5); K.noha(s, c.v(z * .115, ZEBRIK + .12 + .07 * o, .388 + PRICKA * (h + .55) + .03 * o), euler(np.full(F, 4.) - 14 * o), (z * .8, -1, .1))
    return K

@kl("LadderWork", 4, True, "práce na žebříku: levá drží, pravá šroubuje nad hlavou")
def _(c):
    K = stoj(c, klid=.95); K.panev((0, .06, .145), drz_nohy=False); K.trup(-2, otoceni=5 + c.s(1, 0, 2)); K.hlava(-22, otoceni=-6)
    oba(lambda z, s: K.noha(s, c.v(z * .12, ZEBRIK + .12, .262 + (PRICKA if z > 0 else 0)), np.repeat(np.eye(3)[None], c.F, 0), (z * .8, -1, .1))); r = np.radians(c.k(*[(i * 1. + t, v) for i in range(4) for t, v in ((0, -20), (.5, 65), (.6, 65), (.9, -20))]))
    K.ruka("_l", c.v(.17, ZEBRIK, 1.55), (-.1, -.55, 1), (0, -1, -.35), "tyc", (.9, .2, -.9)); return K.nastroj("_r", "sroubovak", c.v(-.10, -.42, 2.10), (.03, -.45, .89), (.85, -.3, -.3), kroutit=np.degrees(r), posun=.205, loket=(-1, -.1, -.6))

@kl("CablePull", 2, True, "tahání kabelu ručkováním")
def _(c):
    K = stoj(c, klid=.95); K.panev(c.v(0, .05 + c.s(2, 0, .015), -.05)); K.trup(8 + c.s(2, .5, 3), otoceni=c.s(1, 0, 10), hlava=.7)
    for z, s, f in ((1, "_l", 0.), (-1, "_r", .5)):
        x = np.mod(c.t / c.d + f, 1); q = np.where(x < .55, x / .55, 1 - (x - .55) / .45); e = q * q * (3 - 2 * q); o = np.where(x < .55, 0, np.sin(np.pi * (x - .55) / .45)); K.ruka(s, c.v(z * .035 + z * .05 * o, -.58 + .34 * e, 1.12 - .06 * e + .05 * o), (-.35 * z, -1, .1), (-.75 * z, .1, -.6), [("tyc", 1 - .6 * o), ("volne", .6 * o)], (z * 1, .4, -.6))
    return K

@kl("Shock", 2.4, False, "ucuknutí po ráně: odtáhne ruku a třepe s ní")
def _(c):
    K = stoj(c); w = c.k((0, 0), (.22, 1), (1.9, 1), (2.4, 0)); r = c.k((0, 0), (.22, 0), (.34, 1), (.9, .8), (2.4, 0)); K.trup(7 * w - 17 * r, otoceni=8 * w - 14 * r); K.hlava(12 * c.k((0, 0), (.6, 0), (1, 1), (1.9, 1), (2.4, 0)), otoceni=-12 * w); oba(lambda z, s: K.rameno(s, 14 * r))
    t = np.sin(c.t * 2 * math.pi * 5.5) * c.k((0, 0), (.7, 0), (.9, 1), (1.6, 1), (1.9, 0)); K.ruka("_r", c.v(c.k((0, -.10), (.22, -.10), (.36, -.24)), c.k((0, -.30), (.22, -.52), (.27, -.52), (.38, -.20)), c.k((0, 1.1), (.22, 1.25), (.36, 1.33), (.9, 1.22)) + .02 * t), (.15, -1, .5), (.5, .1, -.8), [("ukaz", 1 - r), ("roztazene", r)], w=w, zapesti=rotv([1, 0, 0], 32 * t)); return K.ruka("_l", c.v(.26, -.12, 1.12), (.1, -.8, .5), (-.3, -.8, -.3), "roztazene", w=r)


@kl("Flashlight", 5, True, "svítí baterkou a rozhlíží se po tmavé místnosti")
def _(c):
    K = dech(stoj(c)); o = c.k((0, -22), (1.6, 24), (2.6, 10), (3.6, -18), (4.4, -26)); v = c.k((0, 0), (1.6, .10), (2.6, -.14), (3.6, .04)); K.trup(4, otoceni=o * .4); K.hlava(4 - 40 * v, otoceni=o * .55); r = np.radians(o * 1.15); return K.nastroj("_r", "baterka", c.v(-.16 + .10 * np.sin(r), -.34, 1.26 + v * .4), c.v(np.sin(r), -np.cos(r), v * 1.4 - .06), (.75, .1, -.7), loket=(-.8, .3, -.9))

def _(c):
    K = dech(stoj(c)); o = c.k((0, -22), (1.6, 24), (2.6, 10), (3.6, -18), (4.4, -26)); v = c.k((0, 0), (1.6, .10), (2.6, -.14), (3.6, .04)); K.trup(4, otoceni=o * .4); K.hlava(4 - 40 * v, otoceni=o * .55); r = np.radians(o * 1.15); s = c.v(np.sin(r), -np.cos(r), v * 1.4); return K.ruka("_r", c.v(-.16 + .10 * np.sin(r), -.34, 1.28 + v * .5), s, j(np.cross(s, [0, 0, 1.])) * -1, "tyc", (-.8, .3, -.9))
@kl("Drink", 3.2, False, "napije se z hrnku")
def _(c):
    K = stoj(c); w = c.k((0, 0), (.6, 1), (2.6, 1), (3.2, 0)); n = c.k((0, 0), (.6, 0), (1.1, 1), (2, 1), (2.45, 0)); K.hlava(-13 * n); q = K.P[:, IX["head"]] + np.einsum("fij,j->fi", K.D[:, IX["head"]], np.array([0, -.150, -.022])); o = j(c.v(0, .75 * n, 1 - .25 * n)); m = q - o * .045 + c.v(0, -.034, 0)
    return K.nastroj("_r", "hrnek", m * n[:, None] + c.v(-.13, -.33, 1.17) * (1 - n[:, None]), o, (.9, -.45, 0), loket=(-.9, .1, -.9), w=w)

def _(c):
    K = stoj(c); w = c.k((0, 0), (.6, 1), (2.6, 1), (3.2, 0)); n = c.k((0, 0), (.6, 0), (1.1, 1), (2, 1), (2.45, 0)); K.hlava(-15 * n); q = K.P[:, IX["head"]] + np.einsum("fij,j->fi", K.D[:, IX["head"]], np.array([-.035, -.17, -.065])); return K.ruka("_r", q * n[:, None] + c.v(-.12, -.32, 1.18) * (1 - n[:, None]), c.v(.75, -.55 + .3 * n, .1 + .25 * n), c.v(.45, .8, -.1), "tyc", (-.9, -.1, -.8), w=w)


# ================================================================ jízda a MHD
def sed(c, klid=.9, zaklad="Drive"): return Klip(zaklad, c, max(1, round(c.d / 2.5))).zmraz(klid)
def volant(K, c, uhel, V, odkud=(105, 75), prsty="tyc"):
    """Ruce na věnci. Úhly od pravé strany řidiče proti směru hodin; uhel = natočení volantu (+ doleva)."""
    a = math.radians(V["sklon"]); n = np.array([0, math.sin(a), math.cos(a)]); up = np.array([0, -math.cos(a), math.sin(a)]) if V["sklon"] > 45 else np.array([0, -math.cos(a), math.sin(a)])
    n = np.array([0, math.cos(a), math.sin(a)]); up = np.array([0, -math.sin(a), math.cos(a)]); s0 = np.array(V["stred"])
    for z, s, f0 in ((1, "_l", 180 - 10), (-1, "_r", 10)):
        f = np.radians(f0 + uhel); rad = np.cos(f)[:, None] * np.array([-1., 0, 0]) + np.sin(f)[:, None] * up; tg = np.cross(n, rad); tg = tg * np.where((tg[:, 2:3] > 0) | (np.abs(tg[:, 2:3]) < 1e-9), 1, -1)
        K.ruka(s, s0 + rad * V["r"], -n * .85 - rad * .25 + up * .25, -rad * .8 - n * .35, prsty, (z * .9, .3, -1))
    return K

@kl("DriveLeft", 2, True, "řízení auta, volant doleva")
def _(c):
    K = sed(c); K.trup(2, uklon=-3 + c.s(1, 0, .6), otoceni=4); K.hlava(otoceni=16); return volant(K, c, 55 + c.s(1, 0, 3), VOLANT)
@kl("DriveRight", 2, True, "řízení auta, volant doprava")
def _(c):
    K = sed(c); K.trup(2, uklon=3 + c.s(1, 0, .6), otoceni=-4); K.hlava(otoceni=-16); return volant(K, c, -55 + c.s(1, 0, 3), VOLANT)
@kl("DriveBus", 4, True, "řízení autobusu a trolejbusu: velký ležatý volant, pohled do zrcátka")
def _(c):
    K = sed(c); K.trup(5 + c.s(4, 0, .5), uklon=c.s(1, 0, 1.2)); K.hlava(otoceni=c.k((0, 0), (1.6, 0), (2, 34), (2.6, 34), (3, 0)), predklon=c.s(4, 1, .8)); return volant(K, c, c.k((0, 0), (.6, 9), (1.5, -7), (2.6, 4), (3.4, -3)), BUS)
@kl("DriveTram", 4, True, "řízení šaliny: levá ruka na jízdní páce, pravá na pultu, občas do zrcátka")
def _(c):
    K = sed(c); K.trup(4 + c.s(4, 0, .5), uklon=c.s(2, 0, .8)); K.hlava(otoceni=c.k((0, 0), (1.9, 0), (2.3, -30), (2.9, -30), (3.3, 0)), predklon=c.s(4, 1, .8)); p = c.k((0, 0), (.7, 0), (1.2, .07), (3, .07), (3.5, 0))
    K.ruka("_l", c.v(.27, -.13 - p, .885), (-.1, -1, -.25), (-.15, -.1, -1), "drzi", (.8, .8, -.6)); b = c.k((0, 0), (1.3, 0), (1.5, 1), (1.7, 1), (1.9, 0)); return K.ruka("_r", c.v(-.24 + .02 * b, -.22 - .05 * b, .845 + .02 * b), (.12, -1, -.12), (0, -.05, -1), [("volne", 1 - b), ("ukaz", b)], (-.8, .8, -.6))
@kl("SitRide", 5, True, "sezení v MHD: tělo se houpe s vozem, kouká z okna")
def _(c):
    K = sed(c, .7, "Sit"); K.trup(c.sum(1.3, 1, (3, 5, 7)), uklon=c.sum(2.4, 2, (2, 3, 5)), otoceni=2, hlava=.5); K.hlava(otoceni=c.k((0, 38), (2.4, 38), (3, 8), (4, 8), (4.6, 38)), predklon=c.k((0, 0), (2.4, 0), (3, 6), (4, 6), (4.6, 0))); return K
@kl("SitPhone", 5, True, "sezení v MHD s mobilem v ruce")
def _(c):
    K = sed(c, .8, "Sit"); K.trup(6 + c.sum(1.2, 3, (3, 5, 7)), uklon=c.sum(2, 4, (2, 3, 5)), hlava=.6); K.hlava(24); n = hr(K, (.08, .62, .78), 1); K.nastroj("_r", "mobil", hr(K, (-.03, -.30, 1.17)), n, hr(K, (-.05, -.78, .62), 1)); p = c.k((0, 1), (.6, 1), (1, 0), (1.5, 1), (2.4, 1), (2.8, 0), (3.3, 1)); u = c.k((0, -.02), (1, -.02), (1.5, .03), (2.8, .03), (3.3, -.02)); return K.nastroj("_l", "prst", K.bod("_r", (.078, .032, .01)) + n * (.004 + .03 * p)[:, None] + hr(K, (0, -.78, .62), 1) * u[:, None], (-.45, -.55, -.7), (-.4, .5, -.6))

def _(c):
    K = sed(c, .8, "Sit"); K.trup(6 + c.sum(1.2, 3, (3, 5, 7)), uklon=c.sum(2, 4, (2, 3, 5)), hlava=.6); K.hlava(26); K.ruka("_r", hr(K, (-.06, -.27, 1.18)), (.35, -.65, .75), (.15, .75, .55), "telefon"); p = c.k((0, 0), (.6, 0), (1, 1), (1.5, 0), (2.4, 0), (2.8, 1), (3.3, 0)); return K.ruka("_l", hr(K, c.v(.045, -.275, 1.155 + .035 * p)), (-.5, -.6, .55), (-.3, -.75, -.3), "ukaz")

def tyc_drzi(K, c, vyska=1.42, w=1.): return K.ruka("_r", c.v(TYC[0], TYC[1], vyska), (.55, -.75, .22), (.72, .55, -.1), "tyc", (-.9, .1, -.9), w=w)
@kl("HoldPole", 4, True, "stání v MHD, pravou rukou se drží svislé tyče a houpe se s vozem")
def _(c):
    K = stoj(c, klid=.9); K.panev(c.v(c.sum(.022, 5, (1, 2, 3)), c.sum(.016, 6, (1, 2, 3)), -.012)); K.trup(c.sum(1.6, 7), uklon=c.sum(2.6, 8), otoceni=-6, hlava=.6); K.hlava(otoceni=c.k((0, 0), (1.5, 0), (2, 22), (3, 22), (3.5, 0))); return tyc_drzi(K, c)
@kl("HoldBar", 4, True, "stání v MHD, drží se madla nad hlavou")
def _(c):
    K = stoj(c, klid=.9); K.panev(c.v(c.sum(.022, 9, (1, 2, 3)), c.sum(.016, 10, (1, 2, 3)), -.012)); K.trup(c.sum(1.5, 11), uklon=2 + c.sum(2.6, 12), hlava=.6); K.rameno("_r", 14); return K.ruka("_r", c.v(-.20, -.20, 1.84), (0, -.45, 1), (0, -1, -.4), "tyc", (-1, -.35, -.3))
@kl("HoldBrake", 2, False, "vůz zabrzdí: postava u tyče se předkloní, udělá krok a srovná se")
def _(c):
    K = stoj(c, klid=.9); b = c.k((0, 0), (.32, 1), (.8, .55), (1.1, -.3), (1.6, 0)); k = c.k((0, 0), (.15, 0), (.42, 1), (1.05, 1), (1.4, 0)); zd = c.k((0, 0), (.15, 0), (.28, 1), (.42, 0), (1.05, 0), (1.22, 1), (1.4, 0)); K.panev(c.v(0, -.10 * b, -.012 - .035 * np.abs(b))); K.trup(15 * b, otoceni=-6 - 8 * b, hlava=.5)
    p = K.P[:, IX["foot_l"]].copy(); K.noha("_l", p + c.v(0, -.22 * k, .06 * zd), K.D[:, IX["foot_l"]].copy()); K.ruka("_l", c.v(.32, -.25, 1.18), (.2, -1, .3), (-.2, -.5, -.9), "roztazene", w=np.clip(b, 0, 1)); return tyc_drzi(K, c)
@kl("Validate", 2.2, False, "pípnutí karty na označovači ve voze nebo na zastávce")
def _(c):
    K = stoj(c); w = c.k((0, 0), (.6, 1), (1.4, 1), (2.2, 0)); K.trup(5 * w, otoceni=7 * w); K.hlava(9 * w); y = c.k((0, -.40), (.6, -.44), (.8, -.52), (1.1, -.52), (1.4, -.42)); return K.nastroj("_r", "hrot", c.v(-.12, y, 1.22), (.1, -1, -.1), (.4, 0, 1), w=w, posun=.045)

def _(c):
    K = stoj(c); w = c.k((0, 0), (.6, 1), (1.4, 1), (2.2, 0)); K.trup(5 * w, otoceni=7 * w); K.hlava(9 * w); y = c.k((0, -.34), (.6, -.38), (.8, -.46), (1.1, -.46), (1.4, -.36)); return K.ruka("_r", c.v(-.12, y, 1.17), (.3, -.55, .8), (.1, -1, -.3), "spetka", w=w)
@kl("Hail", 2.4, False, "mávnutí na přijíždějící spoj")
def _(c):
    K = stoj(c); w = c.k((0, 0), (.5, 1), (1.8, 1), (2.4, 0)); K.trup(3 * w, uklon=3 * w, otoceni=10 * w); K.hlava(-2 * w, otoceni=-28 * w); K.rameno("_r", 16 * w); t = np.sin(c.t * 2 * math.pi * 1.6) * w; return K.ruka("_r", c.v(-.40 + .05 * t, -.30, 1.70), (-.2, -.35, 1), (-.25, -1, -.2), "rovne", (-1, .2, -.4), w=w, zapesti=rotv([0, 1, 0], -12 * t), uchop=False)


# ---------------------------------------------------------------- cestující uvnitř vozu
SEDAK = .45; ZA = .27                                                          # výška sedáku a o kolik je jeho střed za chodidly
KROK = .40; SCHOD = (.28, .22)                                                 # délka úkroku; hloubka a výška schodu
def kroky(K, c, draha, zvedni=.05, sirka=1., prvni="_l", schod=0.):
    """Dva kroky za smyčku na místě: noha stojí na zemi, tělo jede rovnoměrně o draha (x, y). Vrátí K."""
    u = c.t / c.d; dr = np.r_[np.asarray(draha, float), schod]
    for s, a in (("_l", 0. if prvni == "_l" else .5), ("_r", .5 if prvni == "_l" else 0.)):
        f = np.clip(((u - a) % 1.) / .5, 0, 1); f = np.where((u - a) % 1. < .5, f, 1.); e = f ** 3 * (10 - 15 * f + 6 * f * f); st = np.floor(u - a + 1e-9) + 1 + 0. ; sv = (st - 1 + e) * 1.
        z = np.sin(np.pi * f) * zvedni * (f < 1); p = P0[IX["foot" + s]] * np.array([sirka, 1, 1]) + dr * (sv - u + (a - .25))[:, None]; p[:, 2] += z + (np.sin(np.pi * np.minimum(f * 1.15, 1)) * abs(schod) * .32 if schod else 0)
        K.noha(s, p, rotv([1, 0, 0], 16 * np.sin(np.pi * f) * (f < 1)))
    return K
@kl("RideWalk", 1.5, True, "chůze uličkou jedoucího vozu: nohy víc od sebe, tělo vyrovnává houpání, ruce hledají oporu")
def _(c):
    K = Klip("Walk", c); n = {s: (K.P[:, IX["foot" + s]].copy(), K.D[:, IX["foot" + s]].copy()) for s in ("_l", "_r")}; K.panev(c.v(c.s(1, .6, .014), 0, -.03), drz_nohy=False)
    for z, s in ((1, "_l"), (-1, "_r")): p, D = n[s]; K.noha(s, np.c_[p[:, 0] + z * .045, p[:, 1] * .86, p[:, 2]], D)
    K.trup(5 + c.s(2, 0, 1), uklon=c.s(1, 1.2, 4.5), hlava=.8); oba(lambda z, s: K.rameno(s, 5)); o = c.s(1, 0, .05)
    K.ruka("_l", hr(K, c.v(.40, -.24 - o, 1.12)), (.35, -1, .15), (0, -.1, -1), "volne", (.9, .5, -.6), w=.85, uchop=False); return K.ruka("_r", hr(K, c.v(-.40, -.24 + o, 1.16)), (-.35, -1, .25), (0, -.25, -1), "volne", (-.9, .5, -.6), w=.85, uchop=False)
@kl("HoldPoleL", 4, True, "stání v MHD, levou rukou se drží svislé tyče")
def _(c):
    K = stoj(c, klid=.9); K.panev(c.v(c.sum(.022, 25, (1, 2, 3)), c.sum(.016, 26, (1, 2, 3)), -.012)); K.trup(c.sum(1.6, 27), uklon=c.sum(2.6, 28), otoceni=6, hlava=.6); K.hlava(otoceni=c.k((0, 0), (.8, 0), (1.3, -24), (2.5, -24), (3, 0))); return K.ruka("_l", c.v(-TYC[0], TYC[1], 1.36), (-.55, -.75, .22), (-.72, .55, -.1), "tyc", (.9, .1, -.9))
@kl("HoldSeat", 4, True, "stání v uličce, pravou rukou se drží madla na opěradle sedadla")
def _(c):
    K = stoj(c, klid=.9); K.panev(c.v(-.02 + c.sum(.02, 35, (1, 2, 3)), c.sum(.016, 36, (1, 2, 3)), -.012)); K.trup(3 + c.sum(1.6, 37), uklon=-3 + c.sum(2.4, 38), hlava=.7); K.hlava(otoceni=c.k((0, 0), (1.8, 0), (2.3, 30), (3.2, 30), (3.7, 0))); return K.ruka("_r", c.v(-.33, -.20, 1.03), (-.35, -.75, -.55), (.1, -.45, -.9), "tyc", (-.7, .7, -.5))
def ukrok(c, z):
    K = stoj(c, klid=1.); K.panev(c.v(z * c.s(2, 0, .008), 0, -.035 + c.s(2, 1.2, .008)), drz_nohy=False); kroky(K, c, (z * KROK, 0), .055, 1.05, "_l" if z > 0 else "_r"); K.trup(6, uklon=z * c.s(1, 0, 2.5), hlava=.7); K.hlava(8, otoceni=z * 14)
    K.ruka("_l", c.v(.27, -.30, 1.05), (0, -1, -.1), (0, 0, -1), "volne", (.8, .5, -.7), w=.7); return K.ruka("_r", c.v(-.27, -.30, 1.05), (0, -1, -.1), (0, 0, -1), "volne", (-.8, .5, -.7), w=.7)
@kl("SideStepL", 1, True, "úkroky doleva mezi sedadly k místu u okna, na místě")
def _(c): return ukrok(c, 1)
@kl("SideStepR", 1, True, "úkroky doprava mezi sedadly k místu u okna, na místě")
def _(c): return ukrok(c, -1)
def otocka(c, z):
    K = stoj(c, klid=1.); u = c.t / c.d; K.panev((0, 0, -.02), drz_nohy=False)
    for s, a in (("_l", 0. if z > 0 else .5), ("_r", .5 if z > 0 else 0.)):
        f = np.clip((u - a) / .5, 0, 1); e = f ** 3 * (10 - 15 * f + 6 * f * f); R = euler(0, 0, z * 90 * (e - u) * (1. if a else 1.)); p = np.einsum("fij,j->fi", R, P0[IX["foot" + s]]); p[:, 2] += np.sin(np.pi * f) * .05; K.noha(s, p, R)
    K.trup(2, otoceni=z * 8 * np.sin(np.pi * u)); return K.hlava(otoceni=z * 16 * np.sin(np.pi * u))
@kl("TurnL", .9, True, "otočení na místě o 90° doleva, třeba zády k sedadlu")
def _(c): return otocka(c, 1)
@kl("TurnR", .9, True, "otočení na místě o 90° doprava, třeba zády k sedadlu")
def _(c): return otocka(c, -1)
def schody(c, z):
    h, v = SCHOD; K = Klip("Walk", c); K.zmraz(.9); K.panev((0, -.03 * z, -.075 if z > 0 else -.10), drz_nohy=False); K.pan[:, 0] *= .3; K.fk(); kroky(K, c, (0, -2 * h), .09, 1., "_l", 2 * v * z); K.trup(9 if z > 0 else 3, uklon=c.s(1, 0, 2.5), otoceni=c.s(1, 0, 3), hlava=.7); K.hlava(6 if z > 0 else 16)
    K.ruka("_r", c.v(-.36, -.24 + c.s(1, 0, .04), 1.10 + .08 * z), (-.1, -1, .3 * z), (0, -.2, -1), "tyc", (-.9, .5, -.6)); return K.ruka("_l", c.v(.27, .02 + c.s(1, 0, .10), .88), (.1, -.35, -1), (-1, 0, 0), "volne", (.6, 1, -.2), w=.8)
@kl("StairsUp", 1.3, True, "schody nahoru do vozu, pravá ruka na madle, na místě; za jednu smyčku dva schody")
def _(c): return schody(c, 1)
@kl("StairsDown", 1.3, True, "schody dolů z vozu, pravá ruka na madle, na místě; za jednu smyčku dva schody")
def _(c): return schody(c, -1)
@kl("SitDoze", 6, True, "cestující dřímá na sedadle, hlava mu padá a zase se narovná")
def _(c):
    K = sed(c, .9, "Sit"); K.trup(7 + c.s(2, 0, 1.2) + c.sum(.8, 41, (4, 6, 9)), uklon=5 + c.sum(1.6, 42, (3, 5, 7)), hlava=.2); K.hlava(c.k((0, 24), (2.6, 34), (3.0, 40), (3.25, 14), (3.9, 16), (5.4, 24)), uklon=c.k((0, 10), (2.6, 14), (3.25, 4), (5.4, 10))); K.ruka("_l", c.v(.07, .02, .74), (-.75, -.65, -.1), (0, .1, -1), "volne", (.9, .6, -.3), uchop=False); return K.ruka("_r", c.v(-.07, -.01, .775), (.75, -.65, -.1), (0, .1, -1), "volne", (-.9, .6, -.3), uchop=False)
def do_auta(c, w0):
    """Nasednutí zleva do sedadla řidiče: kořen je po celou dobu na místě řidiče, postava začíná vedle auta. w0 = čas 0…1 (1 = sedí)."""
    K = Klip("Idle", c).zmraz(1.); V = Klip("Drive", c).zmraz(1.); u = w0; g = lambda a, b: (lambda q: q ** 3 * (10 - 15 * q + 6 * q * q))(np.clip((u - a) / (b - a), 0, 1)); X = .74
    bok, dolu = g(.08, .62), g(.24, .80); A, B = K.pan.copy(), V.pan.copy(); st = {s: (K.P[:, IX["foot" + s]].copy(), V.P[:, IX["foot" + s]].copy(), K.D[:, IX["foot" + s]].copy(), V.D[:, IX["foot" + s]].copy()) for s in ("_l", "_r")}
    K.D = smes(K.D, V.D, np.repeat(g(.25, .85)[:, None], len(JM), 1)); K.pan = A * (1 - dolu)[:, None] + B * dolu[:, None]; K.pan[:, 0] = A[:, 0] * (1 - bok) + B[:, 0] * bok + X * (1 - bok); K.fk()
    sk = np.sin(np.pi * np.clip((u - .12) / .72, 0, 1)); K.trup(34 * sk, uklon=-14 * sk, hlava=.45)
    for s, a, b in (("_r", .05, .44), ("_l", .54, .90)):
        p0, p1, D0, D1 = st[s]; e = g(a, b); q = np.clip((u - a) / (b - a), 0, 1); p = p0 * (1 - e)[:, None] + p1 * e[:, None]; p[:, 0] += X * (1 - e); p[:, 2] += np.sin(np.pi * q) * .24; K.noha(s, p, smes(D0, D1, e))
    d = g(.0, .10) * (1 - g(.55, .72)); K.ruka("_l", c.v(.86, -.36, 1.12), (.1, -1, .1), (0, -.1, -1), "tyc", (.9, .5, -.5), w=d); r = g(.45, .75); m = V.P[:, IX["hand_r"]]; return K.ruka("_r", m, None, None, "tyc", (-.9, .4, -.8), w=r, uchop=False, H=V.D[:, IX["hand_r"]]).ruka("_l", V.P[:, IX["hand_l"]], None, None, "tyc", (.9, .4, -.8), w=g(.72, .96), uchop=False, H=V.D[:, IX["hand_l"]])
@kl("CarIn", 2, False, "nasednutí do auta zleva: levá ruka na dveřích, pravá noha dovnitř, navazuje na Idle vedle auta a Drive")
def _(c): return do_auta(c, c.t / c.d)
@kl("CarOut", 1.8, False, "vystoupení z auta doleva, navazuje na Drive a Idle vedle auta")
def _(c): return do_auta(c, 1 - c.t / c.d)


# ================================================================ lidé: rozhovor, radost, gesta
@kl("Wave", 2.4, False, "zamávání na pozdrav")
def _(c):
    K = stoj(c); w = c.k((0, 0), (.45, 1), (1.9, 1), (2.4, 0)); t = np.sin((c.t - .45) * 2 * math.pi * 1.9) * c.k((0, 0), (.4, 0), (.6, 1), (1.7, 1), (1.95, 0)); K.trup(uklon=3 * w); K.hlava(uklon=6 * w); return K.ruka("_r", c.v(-.36 - .045 * t, -.20, 1.50), c.v(-.12 - .35 * t, -.12, 1), (0, -1, 0), "rovne", (-.8, .1, -1), w=w, uchop=False)
@kl("Clap", 1.6, True, "potlesk")
def _(c):
    K = stoj(c); a = np.abs(np.cos(c.t / c.d * math.pi * 4)); K.trup(3 + 1.5 * a, hlava=1); K.hlava(-2 + c.s(4, 0, 1.5)); K.ruka("_l", c.v(.030 + .075 * a, -.34, 1.22), (-.45, -.8, .5), (-1, .3, .3), "rovne"); return K.ruka("_r", c.v(-.018 - .095 * a, -.345, 1.24), (.35, -.8, .65), (1, .2, -.35), "rovne")
@kl("ThumbsUp", 2, False, "palec nahoru")
def _(c):
    K = stoj(c); w = c.k((0, 0), (.4, 1), (1.45, 1), (2, 0)); d = c.k((0, 0), (.35, 0), (.5, 1), (.7, 0)); K.trup(3 * w, otoceni=8 * w); K.hlava(7 * d, uklon=5 * w, otoceni=-6 * w); return K.ruka("_r", c.v(-.17, -.42 - .03 * d, 1.26), (.35, -1, .1), (1, .3, 0), "palec", w=w)
@kl("Cheer", 2.6, False, "radost po splněné misi: výskok s rukama nahoru a vítězná pěst")
def _(c):
    K = stoj(c, klid=.95); d = c.k((0, 0), (.32, 1), (.5, 0), (.9, 0), (1.02, .7), (1.3, 0)); v = np.where((c.t > .47) & (c.t < .93), np.clip(1 - ((c.t - .70) / .23) ** 2, 0, 1), 0) * .20; f0 = {s: (K.P[:, IX["foot" + s]].copy(), K.D[:, IX["foot" + s]].copy()) for s in ("_l", "_r")}; K.panev(c.v(0, .05 * d, -.15 * d + v), drz_nohy=False); K.trup(20 * d - 6 * v * 5, hlava=.7)
    for s, (p, D) in f0.items(): K.noha(s, p + c.v(0, .05 * v, v * 1.02 + .02 * (v > 0)), rotv([1, 0, 0], 130 * v) @ D)
    w = c.k((0, 0), (.3, 1), (2.05, 1), (2.6, 0)); h = c.k((0, 0), (.3, 0), (.58, 1), (1.15, 1), (1.45, 0)); p = c.k((0, 0), (1.45, 0), (1.62, 1), (1.78, 0), (1.95, 1), (2.1, 0)); K.hlava(-14 * h); oba(lambda z, s: K.rameno(s, 18 * h))
    for z, s in ((1, "_l"), (-1, "_r")): K.ruka(s, c.v(z * (.24 + .12 * h), -.24 - .02 * h - .05 * p, 1.12 + .72 * h - .11 * p + .13 * (1 - h)) + c.v(0, 0, v), c.v(-.1 * z, -.35 - .3 * (1 - h), 1), (-z, -.35, 0), "pest", (z, .25, -.7), w=w)
    return K
@kl("FistPump", 1.8, False, "krátké vítězné gesto pěstí")
def _(c):
    K = stoj(c); w = c.k((0, 0), (.35, 1), (1.25, 1), (1.8, 0)); p = c.k((0, 0), (.4, 0), (.6, 1), (1.25, 1), (1.8, 0)); K.panev(c.v(0, 0, -.05 * p)); K.trup(10 * p, otoceni=14 * (w - p) - 10 * p, hlava=.6); K.ruka("_r", c.v(-.24, -.36 + .14 * p, 1.42 - .30 * p), (.15, -.6, .9), (.6, .9, .1), "pest", w=w); return K
@kl("Facepalm", 3, False, "plácnutí do čela, když se mise nepovede")
def _(c):
    K = stoj(c); w = c.k((0, 0), (.6, 1), (2.3, 1), (3, 0)); K.trup(9 * w, hlava=0); K.hlava(18 * w, otoceni=np.sin(c.t * 2 * math.pi * 1.1) * 9 * c.k((0, 0), (.9, 0), (1.2, 1), (2, 1), (2.3, 0))); H = K.D[:, IX["head"]]; q = lambda v: K.P[:, IX["head"]] + np.einsum("fij,j->fi", H, np.array(v)); s = lambda v: np.einsum("fij,j->fi", H, np.array(v, float)); return K.ruka("_r", q((-.015, -.175, .085)), s((.80, .10, .62)), s((.15, 1, -.1)), "volne", (-.7, -.5, -1), w=w)
@kl("Shrug", 1.8, False, "pokrčení rameny: nevím")
def _(c):
    K = stoj(c); w = c.k((0, 0), (.45, 1), (1.15, 1), (1.8, 0)); oba(lambda z, s: K.rameno(s, 20 * w)); K.trup(-2 * w); K.hlava(uklon=12 * w); oba(lambda z, s: K.ruka(s, c.v(z * .38, -.24, 1.15), (z * .75, -.7, .1), (z * .1, -.15, 1), "roztazene", (z * .6, .6, -1), w=w)); return K
@kl("Think", 4, True, "přemýšlení s rukou na bradě")
def _(c):
    K = dech(stoj(c)); K.hlava(6 + c.s(1, 0, 3), uklon=c.k((0, 4), (2, -4)), otoceni=c.k((0, -8), (2, 10))); q = lambda v: K.P[:, IX["head"]] + np.einsum("fij,j->fi", K.D[:, IX["head"]], np.array(v)); K.ruka("_l", c.v(-.09, -.22, 1.08), (-1, -.1, .05), (.05, .9, -.15), "volne", (.8, -.1, -1), uchop=False); return K.ruka("_r", q((.0, -.135, -.045)) + c.v(0, 0, c.s(2, 0, .004)), (.45, .10, .9), (.1, .85, .45), [("spetka", .7), ("volne", .3)], (-.35, -.6, -1))
@kl("Point", 2, False, "ukázání směru dopředu")
def _(c):
    K = stoj(c); w = c.k((0, 0), (.45, 1), (1.4, 1), (2, 0)); K.trup(4 * w, otoceni=16 * w); K.hlava(otoceni=-14 * w); K.rameno("_r", 4 * w, 10 * w); return K.ruka("_r", c.v(-.16, -.62, 1.42), (.02, -1, .06), (.5, 0, -1), "ukaz", (-.6, .2, -1), w=w)
@kl("Handshake", 2.6, False, "podání ruky zákazníkovi")
def _(c):
    K = stoj(c); w = c.k((0, 0), (.6, 1), (1.9, 1), (2.6, 0)); t = np.sin(c.t * 2 * math.pi * 2.2) * c.k((0, 0), (.6, 0), (.8, 1), (1.5, 1), (1.8, 0)); K.trup(7 * w, otoceni=12 * w, hlava=.6); K.hlava(4 * w + 2 * t, otoceni=-6 * w); return K.ruka("_r", c.v(-.07, -.46, 1.10 + .028 * t), (.12, -1, .12), (1, 0, .1), "drzi", w=w)
@kl("Listen", 4, True, "poslouchá a přikyvuje, ruce sepnuté před sebou")
def _(c):
    K = dech(stoj(c)); K.hlava(4 + c.k((0, 0), (.5, 0), (.7, 9), (.95, 0), (1.15, 7), (1.4, 0), (2.8, 0), (3, 8), (3.3, 0)), uklon=c.k((0, 3), (2, -4)), otoceni=c.s(1, 0, 4)); K.ruka("_l", c.v(.02, -.245, 1.00), (-.85, -.35, -.35), (-.1, .95, -.2), "volne", (.9, .4, -.6)); return K.ruka("_r", c.v(-.02, -.275, .985), (.85, -.35, -.35), (.1, .95, -.2), "drzi", (-.9, .4, -.6))
@kl("Explain", 4, True, "vysvětluje rukama, co je potřeba opravit")
def _(c):
    K = stoj(c); K.trup(3, otoceni=c.s(1, 0, 6), hlava=.6); K.hlava(c.s(3, 0, 3), uklon=c.s(1, 1, 4)); a = c.k((0, 0), (.6, 1), (1.2, .4), (1.7, 1), (2.5, 0)); b = c.k((0, .2), (1.9, .2), (2.5, 1), (3, .5), (3.4, 1), (3.9, .2))
    K.ruka("_r", c.v(-.16 - .12 * a, -.30 - .08 * a, 1.10 + .12 * a), c.v(.25 - .7 * a, -1, .2 + .2 * a), c.v(.75 - .5 * a, .2, .15 + .9 * a), "roztazene"); return K.ruka("_l", c.v(.16 + .10 * b, -.30 - .08 * b, 1.08 + .14 * b), c.v(-.25 + .6 * b, -1, .2 + .2 * b), c.v(-.75 + .5 * b, .2, .15 + .9 * b), "volne")
@kl("Complain", 3, True, "rozčilený zákazník: rozhazuje rukama")
def _(c):
    K = stoj(c); K.trup(9 + c.s(2, 0, 4), otoceni=c.s(1, 0, 9), hlava=.5); K.hlava(c.s(4, 0, 5), otoceni=c.s(2, 1, 7)); a, b = (np.abs(c.s(1.0, f, 1)) for f in (0, 1.2)); a, b = (.5 + .5 * c.s(2, f, 1) for f in (0, 1.4)); oba(lambda z, s: K.ruka(s, c.v(z * (.22 + .13 * (a if z > 0 else b)), -.33, 1.12 + .24 * (a if z > 0 else b)), (z * .35, -.8, .55), (-z * .3, .35, 1), "roztazene", (z, .3, -.8))); return K
@kl("HandsOnHips", 4, True, "čekání s rukama v bok")
def _(c):
    K = dech(stoj(c)); K.panev(c.v(c.k((0, .012), (2, -.012)), 0, -.003)); K.hlava(otoceni=c.k((0, 0), (1, 18), (2, 18), (2.6, -12), (3.5, -12))); oba(lambda z, s: K.ruka(s, K.P[:, IX["pelvis"]] + c.v(z * .195, -.015, .095), (-z * .55, -.8, -.35), (-z * .85, .35, -.05), "volne", (z, .55, -.1), uchop=False)); return K
@kl("Laugh", 2.4, True, "smích, chytá se za břicho")
def _(c):
    K = stoj(c); t = c.s(8, 0, 1); K.panev(c.v(0, 0, -.02 + .004 * t)); K.trup(9 + c.s(1, 0, 7) + 1.8 * t, hlava=.9); K.hlava(-8 + 2 * t); oba(lambda z, s: K.rameno(s, 5 + 3 * t)); K.ruka("_l", hr(K, (.03, -.20, 1.10)), hr(K, (-1, -.3, -.05), 1), hr(K, (0, 1, 0), 1), "volne"); return K.ruka("_r", hr(K, (-.05, -.21, 1.03)), hr(K, (1, -.3, -.05), 1), hr(K, (0, 1, 0), 1), "volne")
@kl("CheckWatch", 2.6, False, "podívá se na hodinky")
def _(c):
    K = stoj(c); w = c.k((0, 0), (.55, 1), (1.9, 1), (2.6, 0)); K.trup(3 * w); K.hlava(20 * w, otoceni=9 * w); K.ruka("_l", c.v(.10, -.30, 1.22), (-1, -.15, .05), (-.05, -.35, -1), "pest", (.9, -.2, -.7), w=w, uchop=False); p = c.k((0, 0), (.6, 0), (.9, 1), (1.4, 1), (1.7, 0)); return K.ruka("_r", c.v(-.02, -.27, 1.19), (.75, -.5, .1), (.15, .45, .6), "spetka", w=p)
@kl("Stretch", 3.4, False, "protáhnutí a zívnutí po dlouhé práci")
def _(c):
    K = stoj(c); w = c.k((0, 0), (.9, 1), (2.4, 1), (3.4, 0)); v = c.k((0, 0), (.9, .3), (1.5, 1), (2.3, 1), (2.9, 0)); K.trup(-9 * v, uklon=5 * np.sin(c.t * 2) * v); K.hlava(-15 * v); oba(lambda z, s: K.rameno(s, 20 * w)); oba(lambda z, s: K.ruka(s, c.v(z * (.30 - .02 * v), .0, 1.68 + .20 * v), (z * .2, .15, 1), (-z * .8, -.4, .1), "pest", (z, .2, -.1), w=w)); return K
@kl("Startled", 1.6, False, "leknutí, když vypadne jistič")
def _(c):
    K = stoj(c, klid=.95); r = c.k((0, 0), (.08, 0), (.27, 1), (.8, .75), (1.6, 0)); K.panev(c.v(0, .05 * r, -.045 * r)); K.trup(-9 * r, hlava=.4); K.hlava(5 * r, otoceni=-6 * r); oba(lambda z, s: K.rameno(s, 24 * r)); oba(lambda z, s: K.ruka(s, c.v(z * .24, -.33, 1.36), (z * .1, -.35, 1), (-z * .1, -1, .1), "roztazene", (z, .2, -.8), w=r)); return K
@kl("Bow", 2.6, False, "poklona")
def _(c):
    K = stoj(c); w = c.k((0, 0), (.85, 1), (1.5, 1), (2.6, 0)); K.panev(c.v(0, .10 * w, -.02 * w), euler(28 * w)); K.trup(30 * w, hlava=-.2); K.ruka("_r", hr(K, (-.02, -.20, 1.16)), hr(K, (1, -.3, .05), 1), hr(K, (0, 1, 0), 1), "rovne", w=w); return K.ruka("_l", hr(K, (.52, .16, 1.24)), hr(K, (1, .25, .1), 1), hr(K, (0, -1, .4), 1), "rovne", (.3, .8, -.6), w=w)
@kl("Salute", 2, False, "zasalutování")
def _(c):
    K = stoj(c); w = c.k((0, 0), (.4, 1), (1.4, 1), (2, 0)); K.trup(-3 * w); q = K.P[:, IX["head"]] + np.einsum("fij,j->fi", K.D[:, IX["head"]], np.array([-.095, -.115, .115])); s = j(np.array([.80, .12, .52])); return K.ruka("_r", q - s * .165, s, (.35, -.45, -.8), "rovne", (-1, -.1, -.45), w=w, uchop=False)
@kl("RobotDance", 4, True, "tanec robota, trhané pohyby")
def _(c):
    K = stoj(c, klid=1); P = 8; pz = [((.30, -.40, 1.20), (0, -1, 0), (-.26, -.12, .95), (0, -.2, -1), 22, 0), ((.30, -.40, 1.20), (0, -1, 0), (-.30, -.40, 1.20), (0, -1, 0), 0, 0), ((.42, -.12, 1.55), (0, 0, 1), (-.42, -.12, .98), (0, 0, -1), -20, 12), ((.42, -.12, .98), (0, 0, -1), (-.42, -.12, 1.55), (0, 0, 1), 20, -12),
          ((.26, -.12, .95), (0, -.2, -1), (-.30, -.40, 1.20), (0, -1, 0), -22, 0), ((.30, -.40, 1.20), (0, -1, 0), (-.30, -.40, 1.20), (0, -1, 0), 0, 0), ((.42, -.12, 1.55), (0, 0, 1), (-.42, -.12, 1.55), (0, 0, 1), 0, 14), ((.26, -.12, .95), (0, -.2, -1), (-.26, -.12, .95), (0, -.2, -1), 0, -14)]
    kf = lambda f: c.k(*[q for i in range(P) for q in ((i * .5 + .27, f(pz[i])), (i * .5 + .5, f(pz[i])))]); ot = kf(lambda q: q[4]); K.panev(c.v(kf(lambda q: q[4] * .0014), 0, -.03 - .02 * kf(lambda q: float(q[4] == 0))), euler(otoceni=ot * .35)); K.trup(kf(lambda q: 6. * (q[5] != 0)), uklon=kf(lambda q: q[5] * .5), otoceni=ot * .5); K.hlava(otoceni=kf(lambda q: -q[4] * 1.3), uklon=kf(lambda q: q[5]))
    for i, z, s in ((0, 1, "_l"), (2, -1, "_r")): K.ruka(s, kf(lambda q: q[i]), kf(lambda q: np.array(q[i + 1]) + [0, -.05, 0]), (-z, -.02, .02), "rovne", (z * .8, .5, -.8))
    return K
@kl("AirGuitar", 1.6, True, "kytara s multimetrem, taneček po misi")
def _(c):
    K = stoj(c, klid=.95); h = c.s(4, 0, 1); K.panev(c.v(c.s(1, 0, .03), 0, -.07 + .018 * h), euler(otoceni=c.s(1, 0, 6))); K.trup(-7 + 3 * h, uklon=-7, otoceni=c.s(1, .5, 6)); K.hlava(8 + 12 * h, uklon=8); b = c.s(8, 0, 1); pr = c.k((0, 0), (.4, .06), (.8, -.04), (1.2, .03)); K.ruka("_l", hr(K, c.v(.36 + pr, -.33, 1.27 + pr * .4)), (-.1, .25, 1), (-.75, .55, .1), "drzi", (.8, -.2, -1)); return K.ruka("_r", hr(K, c.v(-.09 + .015 * b, -.27, 1.04 + .055 * b)), (.85, -.25, -.40), (-.1, 1, -.1), "spetka", (-1, .3, .1))
@kl("Disco", 2, True, "disko: ruka střídavě nahoru a dolů, boky do rytmu")
def _(c):
    K = stoj(c, klid=.95); a = .5 - .5 * np.cos(c.t / c.d * 4 * math.pi); a = a * a * (3 - 2 * a); b = c.s(2, 1.57, 1); K.panev(c.v(-.045 * b, 0, -.045 + .02 * c.s(4, 0, 1)), euler(uklon=-4 * b, otoceni=8 * b)); K.trup(uklon=7 * b, otoceni=-13 * b, hlava=.6); K.hlava(-10 * a + 4, otoceni=-16 * a + 8)
    K.ruka("_r", c.v(-.36 * a + .20 * (1 - a), -.26, 1.80 * a + .92 * (1 - a) + .10 * np.sin(np.pi * a)), c.v(-.45 * a + .5 * (1 - a), -.3, 2 * a - 1), c.v(.6 * (2 * a - 1), -.6, .2), "ukaz", (-1, -.1, -.3)); return K.ruka("_l", K.P[:, IX["pelvis"]] + c.v(.195, -.015, .095), (-.55, -.8, -.35), (-.85, .35, -.05), "volne", (1, .55, -.1), uchop=False)
@kl("LookAround", 5, True, "rozhlíží se kolem sebe, hledá adresu")
def _(c):
    K = dech(stoj(c)); o = c.k((0, 0), (.5, 40), (1.7, 44), (2.4, -40), (3.8, -44), (4.5, 0)); K.trup(otoceni=o * .35); K.hlava(-3, otoceni=o * .8); w = c.k((0, 0), (2.4, 0), (2.9, 1), (3.9, 1), (4.5, 0)); q = K.P[:, IX["head"]] + np.einsum("fij,j->fi", K.D[:, IX["head"]], np.array([-.05, -.135, .125])); H = K.D[:, IX["head"]]; return K.ruka("_r", q, H @ np.array([.9, -.25, .1]), H @ np.array([0, .25, -1.]), "rovne", (-1, -.3, -.6), w=w)


# ================================================================ chodci
def chuze(c, cykly=1, zaklad="Walk"): return Klip(zaklad, c, cykly)
@kl("WalkPhone", 1.2, True, "chůze s očima v mobilu")
def _(c):
    K = chuze(c); K.trup(4); K.hlava(22); K.nastroj("_r", "mobil", hr(K, (-.05, -.31, 1.22)), hr(K, (.10, .75, .62), 1), hr(K, (-.05, -.62, .78), 1)); return K

def _(c):
    K = chuze(c); K.trup(4); K.hlava(24); K.ruka("_r", hr(K, (-.07, -.29, 1.20)), hr(K, (.35, -.65, .75), 1), hr(K, (.15, .75, .55), 1), "telefon"); return K
@kl("WalkOld", 1.7, True, "pomalá chůze staršího člověka s hůlkou v pravé ruce")
def _(c):
    K = chuze(c); m = K.P.mean(0)
    n = {s: (K.P[:, IX["foot" + s]].copy(), K.D[:, IX["foot" + s]].copy()) for s in ("_l", "_r")}; K.panev((0, .02, -.035), euler(6), drz_nohy=False)
    for s, (p, D) in n.items(): zz = P0[IX["foot" + s]][2]; p = np.c_[p[:, 0] * 1.25, p[:, 1] * .55, zz + np.maximum(p[:, 2] - zz, 0) * .45]; K.noha(s, p, smes(np.repeat(np.eye(3)[None], c.F, 0), D, .55))
    K.trup(20, uklon=c.s(1, 0, 2.5), hlava=.75); f = np.argmin(n["_l"][0][:, 1]) / (c.F - 1); x = np.cos((c.t / c.d - f) * 2 * math.pi); K.nastroj("_r", "hulka", c.v(-.27, -.20 - .13 * x, .90 + .03 * np.maximum(np.sin((c.t / c.d - f) * 2 * math.pi) * -1, 0)), c.v(.02, .10 + .16 * x, 1), (.3, -1, .1), loket=(-.8, .6, -.6)); return K
@kl("WalkHurry", .87, True, "spěchá na spoj: rychlá chůze, předklon, kouká na hodinky")
def _(c):
    K = chuze(c); K.trup(8, hlava=.8); K.ruka("_l", hr(K, c.v(.16, -.27, 1.14 + c.s(2, 0, .01))), hr(K, (-1, -.35, .1), 1), hr(K, (-.05, -.35, -1), 1), "pest", (.9, .2, -.7), uchop=False); return K
@kl("WalkBag", 1.2, True, "chůze s taškou nebo kufříkem s nářadím v pravé ruce")
def _(c):
    K = chuze(c); K.trup(uklon=5, hlava=.7); K.rameno("_r", -4); K.nastroj("_r", "kufrik", hr(K, c.v(-.285, -.03 + c.s(1, 0, .025), .865)), c.v(0, c.s(1, 1.5, .06), -1), (1, 0, 0), loket=(-.6, 1, -.2)); return K
@kl("WalkHappy", 1.2, True, "veselá pružná chůze po splněné misi")
def _(c):
    K = chuze(c); K.panev(c.v(0, 0, .0 + c.s(2, 0, .008)), drz_nohy=True); K.trup(-4 + c.s(2, 0, 2), otoceni=c.s(1, 0, 6), uklon=c.s(1, 1.5, 4), hlava=.4); K.hlava(-4, uklon=c.s(1, 0, 7)); return K
@kl("WalkTired", 1.6, True, "unavená chůze se svěšenými rameny")
def _(c):
    K = chuze(c); K.trup(14, uklon=c.s(1, 0, 4), hlava=.1); K.hlava(12, uklon=c.s(1, .6, 3)); oba(lambda z, s: K.rameno(s, -7, 9)); return K

def telefon():
    """Knihovní telefonování s mobilem opravdu u ucha."""
    d = np.load(os.path.join(HERE, "animace_data", "Phone.npz")); c = Cas((len(d["rot"]) - 1) / FPS, True); K = Klip("Phone", c); H = K.D[:, IX["head"]]; s = lambda v: H @ np.asarray(v, float)
    return K.nastroj("_r", "mobil", K.P[:, IX["head"]] + s((-.094, -.050, .022)), s((1, .12, .05)), s((0, .42, .9)), loket=(-.75, -.35, -1))
UPRAVY = {"Phone": telefon}

VEC = {  # co má postava v ruce: jméno: ((pomůcka, ruka), …); tvary dělá pomucky.py
    "Measure": (("Hrot_R", "r"), ("Hrot_L", "l")), "MeterHold": (("Multimetr", "l"),), "Screw": (("Sroubovak", "r"),), "RepairLoop": (("Sroubovak", "r"),), "LadderWork": (("Sroubovak", "r"),), "Wire": (("Vodic_R", "r"), ("Vodic_L", "l")), "Crimp": (("Kleste", "r"), ("Vodic_L", "l")),
    "Drill": (("Vrtacka", "r"),), "Tablet": (("Tablet", "l"),), "Flashlight": (("Baterka", "r"),), "Drink": (("Hrnek", "r"),), "SitPhone": (("Mobil", "r"),), "WalkPhone": (("Mobil", "r"),), "Validate": (("Karta", "r"),), "Phone": (("Mobil", "r"),), "WalkOld": (("Hulka", "r"),), "WalkBag": (("Kufrik", "r"),),
}
MISTO = {  # kde v okolí má něco stát; cm v souřadnicích UE (postava čelem k +Y, +X je její levá ruka), počátek mezi chodidly
    **{n: dict(stena_y=-STENA * 100) for n in ("Measure", "Screw", "Wire")}, "Drill": dict(stena_y=68), "Breaker": dict(jistic=[-8, 55, 144]), "RepairLoop": dict(krabice=[0, 70, 52]),
    **{n: dict(zebrik_y=-ZEBRIK * 100, prvni_pricka_z=15, roztec_pricek=PRICKA * 100, posun_za_smycku=PRICKA * 200 * (1 if n == "LadderUp" else -1 if n == "LadderDown" else 0)) for n in ("LadderUp", "LadderDown", "LadderWork")},
    "HoldPole": dict(tyc=[TYC[0] * 100, -TYC[1] * 100]), "HoldBrake": dict(tyc=[TYC[0] * 100, -TYC[1] * 100]), "HoldBar": dict(madlo=[-20, 20, 184]), "Validate": dict(oznacovac=[-12, 52, 122]),
    **{n: dict(volant_stred=[V["stred"][0] * 100, -V["stred"][1] * 100, V["stred"][2] * 100], volant_polomer=V["r"] * 100, sklon_od_svisle=V["sklon"]) for n, V in (("DriveLeft", VOLANT), ("DriveRight", VOLANT), ("DriveBus", BUS))}, "DriveTram": dict(paka=[27, 13, 88]),
    "HoldPoleL": dict(tyc=[-TYC[0] * 100, -TYC[1] * 100]), "HoldSeat": dict(madlo=[-33, 20, 103]), **{n: dict(posun_za_smycku=[z * KROK * 100, 0, 0]) for n, z in (("SideStepL", 1), ("SideStepR", -1))}, **{n: dict(otoceni_za_smycku=z * 90) for n, z in (("TurnL", 1), ("TurnR", -1))},
    **{n: dict(posun_za_smycku=[0, SCHOD[0] * 200, SCHOD[1] * 200 * z], schod=[SCHOD[0] * 100, SCHOD[1] * 100]) for n, z in (("StairsUp", 1), ("StairsDown", -1))}, "CarIn": dict(zacatek=[74, 0, 0]), "CarOut": dict(konec=[74, 0, 0]),
    **{n: dict(sedak_z=SEDAK * 100, stred_sedaku_y=-ZA * 100) for n in ("Sit", "SitDown", "StandUp", "SitRide", "SitPhone", "SitTalk", "SitDoze")},
}

if __name__ == "__main__":
    for n in sys.argv[1:] or S:
        K = S[n][0](); K.uloz(n); g = min(K.P[:, IX[b], 2].min() for b in ("ball_l", "ball_r", "foot_l", "foot_r")); print(n, K.F, f"nejníž {g*100:.1f} cm")
