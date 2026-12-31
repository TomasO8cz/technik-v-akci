#!/usr/bin/env python3
"""Silniční síť s pruhy a semafory z vlákna dopravy -> _build/sit.bin (gzip JSON, decimetry)."""
import gzip
import json
import os

from spolecne import BUILD, git

VETEV = "origin/claude/project-thread-1xmxfo"
TYPY = {"hlavni": 1, "dej": 2, "stop": 3, "zprava": 4, "semafor": 5, "volno": 0}


def delta_cm(body):
    out, px, pz = [], 0, 0
    for i in range(0, len(body), 2):
        x, z = round(body[i] / 10), round(body[i + 1] / 10)
        out += [x - px, z - pz]
        px, pz = x, z
    return out


def main():
    s = json.loads(git(["show", VETEV + ":ue/doprava/sit.json"]))
    sem = json.loads(git(["show", VETEV + ":ue/doprava/semafory.json"]))

    def riz(r):
        if not r:
            return 0
        t = TYPY.get(r.get("typ"), 0)
        return [t, round(r.get("stop", 0) / 10), r.get("krizovatka", -1), r.get("skupina", -1)]

    useky = []
    for u in s["useky"]:
        useky.append([u["a"], u["b"], u.get("v", 50), round(u.get("sirka", 600) / 10), u.get("vpred", 1), u.get("vzad", 0),
                      delta_cm(u["body"]),
                      [d[0] * 2 + d[1] for d in u.get("dal_a", [])], [d[0] * 2 + d[1] for d in u.get("dal_b", [])],
                      riz(u.get("rizeni_a")), riz(u.get("rizeni_b")), u.get("voz24", 0) // 100,
                      # příznaky: 1 tunel, 2 most, 4 jen k cíli, 8 souvislá síť vpřed, 16 vzad
                      (1 if u.get("tunel") else 0) | (2 if u.get("most") else 0) | (4 if u.get("jen_cil") else 0) | ((u.get("sit", 0) & 3) << 3),
                      # povolená rychlost pro hráče ve směru a->b a zpátky
                      u.get("limit", u.get("v", 50)), u.get("limit_zpet", u.get("limit", u.get("v", 50))),
                      round(u.get("nakladni", 0))])
    kriz = []
    for k in sem["krizovatky"]:
        kriz.append([k["cyklus"], k["posun"],
                     [[1 if g["typ"] == "chodci" else 0, g["zelena"][0], g["zelena"][1]] for g in k["skupiny"]],
                     [[round(n["x"] / 10), round(n["y"] / 10), round(n["yaw"]), 1 if "chodci" in n["model"] else 0,
                       n["skupina"], n.get("usek", -1), n.get("obracene", 0)] for n in k["navestidla"]]])
    out = {"zdroj": s["zdroj"], "prubeh": s["denni_prubeh_procenta"], "zluta": sem.get("zluta_s", 3),
           "cz": sem.get("cervenozluta_s", 2), "useky": useky, "krizovatky": kriz}
    z = gzip.compress(json.dumps(out, separators=(",", ":"), ensure_ascii=False).encode(), 9, mtime=0)
    open(os.path.join(BUILD, "sit.bin"), "wb").write(z)
    print(f"sit.bin {len(z) / 1e6:.2f} MB, {len(useky)} úseků, {len(kriz)} křižovatek se semafory")


if __name__ == "__main__":
    main()
