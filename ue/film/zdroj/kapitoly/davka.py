"""python3 davka.py <jméno dávky> <kapitola[:díl]>…  -> davky/<jméno>.json s polem requests"""
import json, os, sys
from zadani import *
os.makedirs(D + "/davky", exist_ok=True); r, m = [], []
for a in sys.argv[2:]:
    k, _, j = a.partition(":")
    for n, d in enumerate(dily(k)):
        if j and int(j) != n: continue
        z = zadani(k, d); m.append([k, n, d])
        r.append({"index": len(r), "params": dict(model="muse_video_2_0", aspect_ratio="16:9", use_unlim=False, **z)})
json.dump({"requests": r, "mapa": m}, open(f"{D}/davky/{sys.argv[1]}.json", "w"), ensure_ascii=False, indent=0)
print(len(r), [(x[0], x[1], y["params"]["duration"]) for x, y in zip(m, r)])
