#!/usr/bin/env python3
"""Vlastní schémata a grafy k tématům zápisníku (matplotlib). Klíč: (číslo kapitoly z id, pořadí tématu od 0)."""
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Polygon, Rectangle, Arc

M, S, C, Z, O, K = "#1F4E79", "#EEF4FA", "#C0392B", "#2E8B57", "#E67E22", "#222222"
F = {}


def obrazek(klic, popisek, vyska=5.0, osy=False):
    def d(fce):
        F[klic] = (popisek, vyska, osy, fce)
        return fce
    return d


def T(a, x, y, t, s=10, c=K, b=False, ha="center", va="center", **k):
    a.text(x, y, t, fontsize=s, color=c, fontweight="bold" if b else "normal", ha=ha, va=va, **k)


def box(a, x, y, w, h, t="", c=M, f=S, s=10, tc=K, b=False):
    a.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0,rounding_size=0.18", ec=c, fc=f, lw=1.6, zorder=2))
    T(a, x, y, t, s, tc, b, zorder=4)


def cara(a, *p, c=K, w=1.6, ls="-"):
    a.plot([q[0] for q in p], [q[1] for q in p], color=c, lw=w, ls=ls, solid_capstyle="round", zorder=1)


def sipka(a, p, q, c=K, w=1.6, t="", tc=None, dy=0.3, s=9, oba=False):
    a.annotate("", xy=q, xytext=p, arrowprops=dict(arrowstyle="<|-|>" if oba else "-|>", color=c, lw=w, mutation_scale=13, shrinkA=0, shrinkB=0), zorder=3)
    if t:
        T(a, (p[0] + q[0]) / 2, (p[1] + q[1]) / 2 + dy, t, s, tc or c)


def bod(a, x, y, t="", c=M, r=0.18, dy=-0.45, s=9):
    a.add_patch(Circle((x, y), r, fc=c, ec=c, zorder=3))
    if t:
        T(a, x, y + dy, t, s)


def krok(a, texty, y, x0=0.3, x1=15.7, h=1.3, s=9.5, barvy=None):
    """Řada rámečků spojených šipkami."""
    n = len(texty)
    g = 0.55
    w = (x1 - x0 - g * (n - 1)) / n
    for i, t in enumerate(texty):
        x = x0 + i * (w + g) + w / 2
        box(a, x, y, w, h, t, barvy[i] if barvy else M, s=s)
        if i < n - 1:
            sipka(a, (x + w / 2 + 0.05, y), (x + w / 2 + g - 0.05, y))


def tabulka(a, radky, x, y, sirky, h=0.62, s=9.5, hlava=True, barvy=None):
    for i, r in enumerate(radky):
        px = x
        for j, (t, w) in enumerate(zip(r, sirky)):
            fc = "#DCE8F3" if hlava and i == 0 else (barvy(i, j) if barvy else "white")
            a.add_patch(Rectangle((px, y - (i + 1) * h), w, h, ec="#8FA3B8", fc=fc, lw=1))
            T(a, px + w / 2, y - (i + .5) * h, t, s, b=hlava and i == 0)
            px += w


# ---- elektrotechnické značky
def rez(a, x, y, t="", w=1.4, h=0.55, svisle=False, c=K, pod=False):
    if svisle:
        w, h = h, w
    a.add_patch(Rectangle((x - w / 2, y - h / 2), w, h, ec=c, fc="white", lw=1.6, zorder=2))
    if t:
        T(a, x + (w / 2 + 0.15 if svisle else 0), y + (0 if svisle else (-h / 2 - 0.3 if pod else h / 2 + 0.3)), t, 10, c, ha="left" if svisle else "center")


def zdroj(a, x, y, t="", st=False):
    if st:
        a.add_patch(Circle((x, y), 0.45, ec=K, fc="white", lw=1.6, zorder=2))
        T(a, x, y, "~", 14, zorder=4)
    else:  # značka článku: dlouhá čárka je plus
        a.add_patch(Rectangle((x - .3, y - .13), .6, .26, fc="white", ec="none", zorder=2))
        cara(a, (x - .42, y + .13), (x + .42, y + .13), w=1.6)
        cara(a, (x - .2, y - .13), (x + .2, y - .13), w=4)
        T(a, x + .55, y + .3, "+", 10, zorder=4)
    if t:
        T(a, x - 0.65, y, t, 10, ha="right")


def mer(a, x, y, z, c=M):
    a.add_patch(Circle((x, y), 0.42, ec=c, fc="white", lw=1.6, zorder=3))
    T(a, x, y, z, 11, c, True, zorder=4)


def zar(a, x, y, t=""):
    a.add_patch(Circle((x, y), 0.4, ec=K, fc="#FFF6CC", lw=1.6, zorder=2))
    for d in (1, -1):
        cara(a, (x - .28, y - .28 * d), (x + .28, y + .28 * d))
    if t:
        T(a, x, y + 0.7, t, 10)


def kond(a, x, y, t="", c=K):
    a.add_patch(Rectangle((x - .14, y - .4), .28, .8, fc="white", ec="none", zorder=2))
    for d in (-.14, .14):
        cara(a, (x + d, y - .45), (x + d, y + .45), c=c, w=2.4)
    if t:
        T(a, x, y + .8, t, 10, c)


def civka(a, x, y, t="", n=4, c=K):
    a.add_patch(Rectangle((x - n * .2, y - .05), n * .4, .1, fc="white", ec="none", zorder=2))
    for i in range(n):
        a.add_patch(Arc((x - n * .2 + .2 + i * .4, y), .4, .55, theta1=0, theta2=180, color=c, lw=1.8, zorder=3))
    if t:
        T(a, x, y + .65, t, 10, c)


def dioda(a, x, y, uhel=0, t="", c=K, led=False, dy=0.65):
    u = math.radians(uhel)
    r = lambda p, q: (x + p * math.cos(u) - q * math.sin(u), y + p * math.sin(u) + q * math.cos(u))
    a.add_patch(Polygon([r(-.3, .33), r(-.3, -.33), r(.3, 0)], closed=True, ec=c, fc="white", lw=1.6, zorder=3))
    cara(a, r(.3, .35), r(.3, -.35), c=c, w=2.2)
    if led:
        for d in (0, .3):
            sipka(a, r(-.1 + d, .45), r(.25 + d, .85), c=O, w=1)
    if t:
        T(a, x, y + dy, t, 10, c)


def zem(a, x, y):
    cara(a, (x, y), (x, y - .3))
    for i, w in enumerate((.45, .3, .14)):
        cara(a, (x - w, y - .3 - i * .17), (x + w, y - .3 - i * .17))


def spinac(a, x, y, t="", sepnuty=False):
    a.add_patch(Rectangle((x - .5, y - .08), 1, .16, fc="white", ec="none", zorder=2))
    for d in (-.5, .5):
        a.add_patch(Circle((x + d, y), .09, fc=K, zorder=3))
    cara(a, (x - .5, y), (x + .42, y + (.05 if sepnuty else .48)), w=1.8)
    if t:
        T(a, x, y - .45, t, 10)


def smycka(a, x0, y0, x1, y1):
    cara(a, (x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0))


def graf(a, x, y, xl="", yl="", t=""):
    a.set_xlabel(xl, fontsize=9)
    a.set_ylabel(yl, fontsize=9)
    a.set_title(t, fontsize=10, color=M, fontweight="bold")
    a.tick_params(labelsize=8)
    a.grid(alpha=.35)
    for s in ("top", "right"):
        a.spines[s].set_visible(False)


L = lambda n, f=50: [f * i / n for i in range(n + 1)]

from obrazky_kapitoly import registruj  # noqa: E402
registruj(globals())


def nakresli(klic, cesta):
    popisek, vyska, osy, fce = F[klic]
    plt.rcParams.update({"font.family": "DejaVu Sans", "axes.unicode_minus": True})
    if osy:
        fig = plt.figure(figsize=(16 / 2.54, vyska / 2.54), layout="constrained")
        fce(fig)
    else:
        fig = plt.figure(figsize=(16 / 2.54, vyska / 2.54))
        a = fig.add_axes([0, 0, 1, 1])
        a.set_xlim(0, 16)
        a.set_ylim(0, vyska)
        a.set_aspect("equal")
        a.axis("off")
        fce(a)
    os.makedirs(os.path.dirname(cesta), exist_ok=True)
    fig.savefig(cesta, dpi=200, metadata={"Software": None})
    plt.close(fig)
    return popisek, vyska
