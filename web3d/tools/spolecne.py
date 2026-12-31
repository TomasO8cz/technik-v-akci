"""Společné věci pro skripty webové 3D hry."""
import io
import os
import struct
import subprocess

KOREN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # web3d
REPO = os.path.dirname(KOREN)
RAW = os.path.join(KOREN, "_raw")
BUILD = os.path.join(KOREN, "_build")
E0, N0 = -598000.0, -1160000.0

# Data ostatních vláken: po sloučení do main/ue5 stačí soubory na disku, do té doby se čtou z větví.
VETVE = {
    "obsah": "origin/claude/project-thread-tmxhhi",
    "vozy": "origin/claude/project-thread-5ca824",
    "postavy": "origin/claude/project-thread-ff4htg",
    "zastavky": "origin/claude/project-thread-ta9c21",
    "dpmb": "origin/ue5",
    "dabing": "origin/claude/project-thread-275udi",
    "film": "origin/claude/project-thread-ff4htg",
}


def git(args):
    return subprocess.run(["git", "-C", REPO] + args, capture_output=True, check=True).stdout


def git_bytes(oblast, cesta):
    return git(["show", f"{VETVE[oblast]}:{cesta}"])


def git_text(oblast, cesta):
    return git_bytes(oblast, cesta).decode("utf-8-sig")


def git_ls(oblast, cesta):
    out = git(["ls-tree", "-r", "--name-only", VETVE[oblast], "--", cesta])
    return out.decode().split()


class Zapis:
    def __init__(self):
        self.b = io.BytesIO()

    def u8(self, v):
        self.b.write(struct.pack("<B", int(v)))

    def u16(self, v):
        self.b.write(struct.pack("<H", int(v)))

    def u32(self, v):
        self.b.write(struct.pack("<I", int(v)))

    def i32(self, v):
        self.b.write(struct.pack("<i", int(v)))

    def f32(self, v):
        self.b.write(struct.pack("<f", float(v)))

    def raw(self, b):
        self.b.write(b)

    def tell(self):
        return self.b.tell()

    def bytes(self):
        return self.b.getvalue()

    def var(self, v):
        """Kladné celé číslo jako LEB128."""
        v = int(v)
        while True:
            b = v & 0x7F
            v >>= 7
            if v:
                self.b.write(bytes([b | 0x80]))
            else:
                self.b.write(bytes([b]))
                return

    def svar(self, v):
        """Číslo se znaménkem (zigzag + LEB128)."""
        v = int(v)
        self.var(v * 2 if v >= 0 else -v * 2 - 1)

    def cara(self, q):
        """Lomená čára v celých číslech (n×k): počet, první bod a pak rozdíly."""
        self.var(len(q))
        prev = [0] * len(q[0]) if len(q) else []
        for row in q:
            for i, v in enumerate(row):
                self.svar(int(v) - prev[i])
                prev[i] = int(v)

    def text(self, s):
        b = s.encode("utf-8")[:255]
        self.u8(len(b))
        self.raw(b)
