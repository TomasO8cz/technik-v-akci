"""Obrázek výřezu silniční sítě: pruhy se směrem, stopčáry, řízení křižovatek, semafory a značky.

    python nahled_silnice.py krizovatka.png --zastavka Slatina --polomer 80
    python nahled_silnice.py krizovatka.png --xy 1234 5678         # střed v UE metrech
"""
import argparse
import json
import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import shapely
from shapely.geometry import LineString

from spolecne import HERE, UE

BARVY = {"hlavni": "#228822", "dej": "#ee8800", "stop": "#dd2222", "zprava": "#8833cc", "semafor": "#dd2222",
         "volno": "#999999"}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("vystup")
    ap.add_argument("--zastavka")
    ap.add_argument("--xy", type=float, nargs=2)
    ap.add_argument("--polomer", type=float, default=80)
    a = ap.parse_args()
    d = json.loads((HERE / "sit.json").read_text(encoding="utf-8"))
    sem = json.loads((HERE / "semafory.json").read_text(encoding="utf-8"))
    cesta_znacek = HERE / "znacky.json"
    znacky = json.loads(cesta_znacek.read_text(encoding="utf-8"))["sloupky"] if cesta_znacek.exists() else []
    stred = np.array(a.xy) if a.xy else None
    if a.zastavka:
        dpmb = json.loads((UE / "dpmb" / "dpmb.json").read_text(encoding="utf-8"))
        z = [x for x in dpmb["zastavky"] if x["nazev"] == a.zastavka]
        stred = np.mean([[x["x"], x["y"]] for x in z], axis=0) / 100
    R = a.polomer
    fig, ax = plt.subplots(figsize=(13, 13), dpi=120)

    def blizko(p, rez=1.2):
        return np.abs(np.asarray(p) - stred).max() < R * rez

    vybrane = [u for u in d["useky"]
               if (np.abs(np.array(u["body"], float).reshape(-1, 2) / 100 - stred).max(axis=1) < R * 1.3).any()]
    for u in vybrane:
        line = LineString(np.array(u["body"], float).reshape(-1, 2) / 100)
        plocha = line.buffer(u["sirka"] / 200, cap_style="flat")
        for p in getattr(plocha, "geoms", [plocha]):
            ax.fill(*p.exterior.xy, color="#dddddd", zorder=1)
    for u in vybrane:
        line = LineString(np.array(u["body"], float).reshape(-1, 2) / 100)
        w, n = u["sirka"] / 100, u["vpred"] + u["vzad"]
        for r, klic, pocet in ((0, "rizeni_b", u["vpred"]), (1, "rizeni_a", u["vzad"])):
            if klic not in u:
                continue
            smer = shapely.reverse(line) if r else line
            for i in range(pocet):
                o = 0.0 if u.get("uzka") else w / 2 - (i + 0.5) * w / n
                pruh = shapely.offset_curve(smer, -o, join_style="mitre") if o else smer   # kladný posun = vpravo
                if pruh.is_empty or pruh.geom_type != "LineString":
                    continue
                ax.plot(*pruh.xy, color="#3366cc", lw=0.7, zorder=2)
                for s in np.arange(min(8, pruh.length / 2), pruh.length, 25):
                    p, q = pruh.interpolate(s), pruh.interpolate(s + 1.5)
                    ax.annotate("", xy=(q.x, q.y), xytext=(p.x, p.y),
                                arrowprops={"arrowstyle": "->", "color": "#3366cc", "lw": 0.9}, zorder=3)
            z = u[klic]
            if z["typ"] != "volno" and smer.length > z["stop"] / 100:
                p = smer.interpolate(smer.length - z["stop"] / 100)
                q = smer.interpolate(max(0, smer.length - z["stop"] / 100 - 1))
                h = np.array([p.x - q.x, p.y - q.y])
                h /= np.linalg.norm(h) or 1
                vpravo = np.array([-h[1], h[0]])               # v UE souřadnicích (y na jih)
                od = np.array([p.x, p.y]) + vpravo * (0 if u.get("jen_vpred") else 0)
                do = od + vpravo * w / 2
                if u["vzad"] == 0 or u["vpred"] == 0:
                    od = od - vpravo * w / 2
                if blizko(od):
                    ax.plot([od[0], do[0]], [od[1], do[1]], color=BARVY[z["typ"]], lw=2.2, zorder=4)
    for k in sem["krizovatky"]:
        for h in k["navestidla"]:
            p = np.array([h["x"], h["y"]]) / 100
            if not blizko(p, 1.0):
                continue
            a_ = math.radians(h["yaw"])
            barva = "#000000" if h["model"] == "semafor_auta" else "#0099aa"
            ax.plot(*p, "o", color=barva, ms=4, zorder=5)
            ax.plot([p[0], p[0] + 1.8 * math.cos(a_)], [p[1], p[1] + 1.8 * math.sin(a_)], color=barva, lw=1.4, zorder=5)
            ax.text(*p, f" {h['skupina']}", fontsize=6, color=barva, zorder=6)
    for s in znacky:
        p = np.array([s["x"], s["y"]]) / 100
        if not blizko(p, 1.0):
            continue
        a_ = math.radians(s["yaw"])
        ax.plot(*p, "D", color="#dd2222", ms=4, zorder=5)
        ax.plot([p[0], p[0] + 1.8 * math.cos(a_)], [p[1], p[1] + 1.8 * math.sin(a_)], color="#dd2222", lw=1.2, zorder=5)
        ax.text(*p, " " + "+".join(x["kod"] for x in s["desky"]), fontsize=6.5, color="#aa0000", zorder=6)
    ax.set_xlim(stred[0] - R, stred[0] + R)
    ax.set_ylim(stred[1] + R, stred[1] - R)
    ax.set_aspect("equal")
    ax.set_title("sever nahoře; stopčáry: červená semafor/stop, oranžová dej přednost, zelená hlavní, fialová zprava")
    fig.tight_layout()
    fig.savefig(a.vystup)


if __name__ == "__main__":
    main()
