#!/usr/bin/env python3
"""Zvuky a hlášení z vlákna zvuků (ue/zvuky/web) -> _build/zvuky.bin.

Formát: u32 délka hlavičky, JSON {sfx: {klic: [off, len, hlasitost, smycka]},
hlaseni: {spolecne|linky|zastavky|smery: {nazev: [off, len]}}}, data (MP3).
Hlášení se překódují na 24 kb/s, aby hra zbytečně nenarostla.
"""
import concurrent.futures
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from spolecne import BUILD, git  # noqa: E402

V = "origin/claude/project-thread-sf76mt:ue/zvuky/web/"
VYNECHAT = {"mesto/dest", "mesto/hrom", "vozidla/trolejbus/jiskreni"}


def cti(p):
    return git(["show", V + p])


def prekoduj(data):
    return subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "mp3", "-i", "pipe:0", "-ac", "1", "-ar", "16000",
                           "-b:a", "24k", "-f", "mp3", "pipe:1"], input=data, capture_output=True, check=True).stdout


blob = bytearray()


def pridej(data):
    off = len(blob)
    blob.extend(data)
    return [off, len(data)]


kat = json.loads(cti("katalog.json"))
sfx = {}
for k, v in kat.items():
    if k in VYNECHAT or k == "hlaseni/gong":
        continue
    sfx[k.replace("vozidla/", "")] = pridej(cti(v["soubor"])) + [v.get("hlasitost", 1), v.get("smycka")]
hl = json.loads(cti("hlaseni.json"))
ukoly = [(sk, n, p) for sk, d in hl.items() for n, p in d.items()]
ukoly.append(("spolecne", "gong", "hlaseni/gong.mp3"))
with concurrent.futures.ThreadPoolExecutor(8) as ex:
    hotove = list(ex.map(lambda u: (u[0], u[1], prekoduj(cti(u[2]))), ukoly))
hlaseni = {}
for sk, n, data in hotove:
    hlaseni.setdefault(sk, {})[n] = pridej(data)
h = json.dumps({"sfx": sfx, "hlaseni": hlaseni}, ensure_ascii=False, separators=(",", ":")).encode()
vse = len(h).to_bytes(4, "little") + h + bytes(blob)
open(os.path.join(BUILD, "zvuky.bin"), "wb").write(vse)
print(f"zvuky.bin: {len(vse) / 1e6:.2f} MB, zvuků {len(sfx)}, hlášení {len(hotove)}")
