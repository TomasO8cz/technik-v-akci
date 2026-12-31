"""Namluvené repliky (ue/dabing) -> _build/hlasy.bin + hlasy.json a klíče "hlas" v učivu.

Nahrávky (repliky i karty výkladu, klíč karty je její id) se převádějí na Opus 12 kb/s ve WebM, aby jediný HTML
soubor nenarostl víc, než musí. Nahrávka se zapojí jen tehdy, když se její text od nahrání nezměnil.
"""
import json
import os
import re
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor

from spolecne import BUILD, VETVE, git, git_text

VETEV = "dabing"


def cisty(t):
    return " ".join(re.sub(r"<[^>]+>", "", t or "").split())


def mista(kapitola):
    """(sekce, index) -> (text, slovník, klíč v něm) pro všechny repliky kapitoly."""
    out = {}
    for sekce in ("uvod", "zaver"):
        for i, r in enumerate(kapitola.get(sekce) or []):
            out[sekce, i] = (r["text"], r, "hlas")
    for m in kapitola.get("mise") or []:
        mid = m["id"]
        out[mid + "-problem", 0] = (m.get("problem", ""), m, "hlasProblem")
        for i, r in enumerate(m.get("rozhovor") or []):
            out[mid + "-rozhovor", i] = (r["text"], r, "hlas")
        for i, s in enumerate(m.get("kroky") or []):
            out[mid + "-krok", i] = (f"{s['nazev']}. {s.get('hlaska', '')}", s, "hlas")
        h = m.get("dokonceno")
        if isinstance(h, str):
            out[mid + "-dokonceno", 0] = (h, m, "hlasDokonceno")
        else:
            for i, r in enumerate(h or []):
                out[mid + "-dokonceno", i] = (r["text"], r, "hlas")
    return out


def pripoj(kapitoly, minihry):
    """Doplní klíče nahrávek do kapitol a zapíše nahrávky. Volá se z build_data.obsah()."""
    cely = json.loads(git_text(VETEV, "ue/dabing/katalog.json"))
    katalog = cely["repliky"]
    podle = {k["id"]: mista(k) for k in kapitoly}
    karty = {c["id"]: c["text"] for k in kapitoly for c in k.get("vyklad") or []}
    mini = [minihry[h]["karta"] for h in ("pravidla", "multimetr", "vodice", "soucastky")] + [t["karta"] for t in minihry["topologie"].values()]
    karty.update({c["id"]: c["text"] for c in mini})
    platne, zmenene = [], []
    for z in katalog:
        text, obj, klic = podle.get(z["kapitola"], {}).get((z["sekce"], z["index"]), (None, None, None))
        if z["id"] in karty:                                # výklad: klíč nahrávky je id karty
            (platne if cisty(karty[z["id"]]) == cisty(z["text"]) else zmenene).append(z["id"])
            continue
        if text is None or cisty(text) != cisty(z["text"]):
            zmenene.append(z["id"])
            continue
        if not obj.get(klic):
            obj[klic] = z["id"]
            platne.append(z["id"])
    hotove = set(platne)
    for z in cely.get("karty", []):
        if z["id"] in karty and z["id"] not in hotove:
            (platne if cisty(karty[z["id"]]) == cisty(z["text"]) else zmenene).append(z["id"])
    bez = [i for i in karty if i not in set(platne)]
    print(f"karty výkladu: {len(karty)}, bez nahrávky {len(bez)} {bez[:8]}")
    cache = os.path.join(BUILD, "hlasy")
    os.makedirs(cache, exist_ok=True)

    def preved(i):
        cil = os.path.join(cache, i + ".webm")
        sha = git(["rev-parse", f"{VETVE[VETEV]}:ue/dabing/web/{i}.mp3"]).decode().strip()
        znamka = cil + ".sha"
        stav = sha + " 12k"
        if not (os.path.exists(cil) and os.path.exists(znamka) and open(znamka).read() == stav):
            with tempfile.NamedTemporaryFile(suffix=".mp3") as t:
                t.write(git(["cat-file", "blob", sha]))
                t.flush()
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", t.name, "-ac", "1", "-c:a", "libopus",
                                "-b:a", "12k", "-application", "voip", "-map_metadata", "-1", cil], check=True)
            open(znamka, "w").write(stav)
        return open(cil, "rb").read()

    with ThreadPoolExecutor(8) as pool:
        data = list(pool.map(preved, platne))
    idx, blob = {}, bytearray()
    for i, d in zip(platne, data):
        idx[i] = [len(blob), len(d)]
        blob.extend(d)
    open(os.path.join(BUILD, "hlasy.bin"), "wb").write(bytes(blob))
    json.dump(idx, open(os.path.join(BUILD, "hlasy.json"), "w"), separators=(",", ":"))
    print(f"hlasy.bin: {len(blob) / 1e6:.2f} MB, replik {len(platne)}, se změněným textem {len(zmenene)} {zmenene[:10]}")
