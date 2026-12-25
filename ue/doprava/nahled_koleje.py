"""Obrázek tramvajové sítě (celá, nebo výřez) pro kontrolu: směry, výhybky, křížení a zastávky.

    python nahled_koleje.py koleje.png                        # celé Brno
    python nahled_koleje.py cesko.png --zastavka Česká --polomer 150
"""
import argparse
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from spolecne import HERE, UE


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("vystup")
    ap.add_argument("--zastavka")
    ap.add_argument("--xy", type=float, nargs=2, help="střed v UE metrech")
    ap.add_argument("--polomer", type=float, default=150)
    a = ap.parse_args()
    d = json.loads((HERE / "koleje.json").read_text(encoding="utf-8"))
    dpmb = json.loads((UE / "dpmb" / "dpmb.json").read_text(encoding="utf-8"))
    stred = np.array(a.xy) if a.xy else None
    if a.zastavka:
        z = [x for x in dpmb["zastavky"] if x["nazev"] == a.zastavka]
        stred = np.mean([[x["x"], x["y"]] for x in z], axis=0) / 100
    fig, ax = plt.subplots(figsize=(14, 14) if stred is not None else (16, 16), dpi=110)
    barvy = {"trat": "#222222", "vozovna": "#999999", "manipulacni": "#aa7700", "odstavna": "#aa7700",
             "spojka": "#aa7700"}
    for i, k in enumerate(d["koleje"]):
        b = np.array(k["body"], float).reshape(-1, 2) / 100
        if stred is not None and not (np.abs(b - stred).max(axis=1) < a.polomer * 1.2).any():
            continue
        ax.plot(b[:, 0], b[:, 1], "-", color=barvy[k["druh"]] if k.get("linky") or k["druh"] != "trat" else "#3366cc",
                lw=1.1)
        if stred is None:
            continue
        seg = np.hypot(*np.diff(b, axis=0).T)
        s = np.concatenate([[0], np.cumsum(seg)])
        m = np.array([np.interp(s[-1] / 2, s, b[:, 0]), np.interp(s[-1] / 2, s, b[:, 1])])
        n = np.array([np.interp(s[-1] / 2 + 1, s, b[:, 0]), np.interp(s[-1] / 2 + 1, s, b[:, 1])])
        if np.abs(m - stred).max() < a.polomer:
            if k["smer"]:
                ax.annotate("", xy=n, xytext=m, arrowprops={"arrowstyle": "->", "color": "#228822", "lw": 1.4})
            ax.text(*m, str(i), fontsize=6, color="#555555")
        for z_ in k.get("zastavky", []):
            x = s[-1] - z_["s"] / 100 if z_["obracene"] else z_["s"] / 100
            p = [np.interp(x, s, b[:, 0]), np.interp(x, s, b[:, 1])]
            if np.abs(np.array(p) - stred).max() < a.polomer:
                ax.plot(*p, "s", color="#1188ee", ms=5)
                ax.text(p[0], p[1], " " + dpmb["zastavky"][z_["zastavka"]]["nazev"], fontsize=7, color="#1188ee")
    for v in d["vyhybky"]:
        p = np.array([v["x"], v["y"]]) / 100
        if stred is None:
            ax.plot(*p, "o", color="#dd3333", ms=1.6)
        elif np.abs(p - stred).max() < a.polomer:
            ax.plot(*p, "o", color="#dd3333", ms=5)
            ax.text(*p, " " + "/".join(f"{m['smer'][:3]}{'*' if j == v['vychozi'] else ''}→{m['kolej']}"
                                       for j, m in enumerate(v["moznosti"])), fontsize=6, color="#dd3333")
    if stred is not None:
        ax.set_xlim(stred[0] - a.polomer, stred[0] + a.polomer)
        ax.set_ylim(stred[1] + a.polomer, stred[1] - a.polomer)
    else:
        ax.invert_yaxis()
    ax.set_aspect("equal")
    ax.set_title("sever nahoře, jednotky metry hry")
    fig.tight_layout()
    fig.savefig(a.vystup)


if __name__ == "__main__":
    main()
