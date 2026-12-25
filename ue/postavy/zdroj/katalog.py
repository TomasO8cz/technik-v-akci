"""Sestaví ../katalog.json pro obchod (formát z ue/KONTRAKT.md + sloty materiálů) a ../npc.json s postavami příběhu, které se neprodávají."""
import json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.dirname(H); sys.path.insert(0, H); W = os.environ.get("POSTAVY_WORK", os.path.join(H, "_prace"))
import postavy
K, NPC = [], []
for pid, s in postavy.POSTAVY.items():
    p = os.path.join(W, pid + ".json")
    if not os.path.exists(p): continue
    m = json.load(open(p)); tx = sorted({"textury/" + x[k] for x in m["materialy"] for k in ("bc", "n", "orm", "e") if x[k]})
    n = f"nahledy/{pid}.png"
    (NPC if s.get("npc") else K).append(dict(id=pid, nazev=s["nazev"], popis=s.get("popis", ""), cena=s.get("cena", 0), vzacnost=s.get("vzacnost", "běžná"), mesh=f"postavy/{m['asset']}.fbx", textury=tx, animace_slozka="animace",
                  nahled=n if os.path.exists(os.path.join(OUT, n)) else None, mesh_vyska_cm=m["vyska_cm"], trojuhelniky=m["trojuhelniky"], materialy=m["materialy"]))
json.dump(K, open(os.path.join(OUT, "katalog.json"), "w"), indent=1, ensure_ascii=False); json.dump([{a: b for a, b in k.items() if a not in ("cena", "vzacnost")} for k in NPC], open(os.path.join(OUT, "npc.json"), "w"), indent=1, ensure_ascii=False); print("KATALOG", len(K), [(k["id"], k["cena"]) for k in K])
