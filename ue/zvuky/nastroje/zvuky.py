"""Vyrobí zvuky vozidel a města: část z volných nahrávek (CC0 / public domain), zbytek syntézou.

Spuštění:  python zvuky.py          (stáhne zdroje do ../.cache a zapíše ../vozidla, ../mesto, ../katalog.json)
Potřebuje: pip install numpy scipy  a ffmpeg v PATH.
"""
import json
import subprocess
import sys
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from spolecne import uloz, dozvuk, hlasitost, smycka, filtr  # noqa: E402

SR = 32000
ZVUKY = Path(__file__).resolve().parent.parent
CACHE = ZVUKY / ".cache"
RNG = np.random.default_rng(20261224)

OGA = "https://opengameart.org/sites/default/files/"
IA = "https://archive.org/download/"
ZDROJE = {
    "dest.ogg": OGA + "amb_rain_loop_1.ogg",
    "ptaci.wav": OGA + "park_ambience_birds.wav",
    "ulice.ogg": OGA + "gatve%20Varniu_2.ogg",
    "start.wav": OGA + "generic_car_startengine.wav",
    "sfx100.zip": OGA + "100-CC0-SFX_0.zip",
    "sfx100v2.zip": OGA + "sfx_100_v2.zip",
    "kroky.7z": OGA + "Fantozzi-footsteps.7z",
    "dvere_auta.wav": IA + "SSE_Library_VEHICLES/DOOR/VEHDoor_Car%20door%20movement_CS_USC.wav",
    "naraz_velky.wav": IA + "SSE_Library_VEHICLES/CAR/VEHCar-CRASH_Heavy%20automobile%20crash_CS_USC.wav",
    "naraz_kratky.wav": IA + "SSE_Library_VEHICLES/CAR/VEHCar-CRASH_Heavy%20short%20car%20crash_CS_USC.wav",
    "tramvaj.mp3": IA + "aporee_22487_26093/plate16.mp3",
    "autobus.mp3": IA + "aporee_19057_22102/onbus.mp3",
}


def stahni():
    CACHE.mkdir(exist_ok=True)
    for jmeno, url in ZDROJE.items():
        cil = CACHE / jmeno
        if not cil.exists():
            print("stahuji", jmeno)
            req = urllib.request.Request(url, headers={"User-Agent": "zvuky-build/1.0"})
            with urllib.request.urlopen(req, timeout=300) as r:
                cil.write_bytes(r.read())
    for z in ("sfx100", "sfx100v2"):
        if not (CACHE / z).is_dir():
            zipfile.ZipFile(CACHE / f"{z}.zip").extractall(CACHE / z)
    if not (CACHE / "kroky").is_dir():
        try:
            import py7zr

            with py7zr.SevenZipFile(CACHE / "kroky.7z") as a:
                a.extractall(CACHE / "kroky")
        except ImportError:
            subprocess.run(["7z", "x", "-y", f"-o{CACHE / 'kroky'}", str(CACHE / "kroky.7z")], check=True)


def nacti(cesta, od: float = 0.0, delka: float = None, stereo: bool = False) -> np.ndarray:
    cmd = ["ffmpeg", "-v", "quiet", "-ss", str(od)] + (["-t", str(delka)] if delka else [])
    cmd += ["-i", str(cesta), "-ac", "2" if stereo else "1", "-ar", str(SR), "-f", "f32le", "-"]
    x = np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, dtype=np.float32).astype(np.float64)
    return x.reshape(-1, 2) if stereo else x


def najdi(slozka: str, jmeno: str) -> Path:
    return next((CACHE / slozka).rglob(jmeno))


# ------------------------------------------------------------------ stavební kameny (vše periodické = smyčky bez lupnutí)

def t_osa(n):
    return np.arange(n) / SR


def sum_tvar(n, tvar):
    """Periodický šum: tvar(f) určuje spektrum."""
    f = np.fft.rfftfreq(n, 1 / SR)
    s = (RNG.standard_normal(len(f)) + 1j * RNG.standard_normal(len(f))) * tvar(f)
    s[0] = 0
    x = np.fft.irfft(s, n)
    return x / (np.abs(x).max() + 1e-12)


def pasmo(lo, hi, rad=4):
    return lambda f: 1 / np.sqrt(1 + (lo / np.maximum(f, 1)) ** (2 * rad)) / np.sqrt(1 + (f / hi) ** (2 * rad))


def kruhove(x, h):
    """Kruhová konvoluce: dozvuk přesahující konec smyčky pokračuje na začátku."""
    hh = np.zeros(len(x))
    for i in range(0, len(h), len(x)):
        kus = h[i:i + len(x)]
        hh[:len(kus)] += kus
    return np.fft.irfft(np.fft.rfft(x) * np.fft.rfft(hh), len(x))


def vloz(x, kus, t, zesileni=1.0, dokola=False):
    i = int(t * SR)
    if dokola:
        idx = (np.arange(len(kus)) + i) % len(x)
        np.add.at(x, idx, kus * zesileni)
    else:
        n = min(len(kus), len(x) - i)
        if n > 0:
            x[i:i + n] += kus[:n] * zesileni


def rezonance(f, tau, delka=None, faze=0.0):
    t = t_osa(int((delka or tau * 6) * SR))
    return np.sin(2 * np.pi * f * t + faze) * np.exp(-t / tau)


def ton(f, n, harmonicke=(1.0,)):
    """Tón s celým počtem period ve smyčce."""
    delka = n / SR
    f = max(1, round(f * delka)) / delka
    t = t_osa(n)
    return sum(a * np.sin(2 * np.pi * f * (k + 1) * t + 0.7 * k) for k, a in enumerate(harmonicke) if f * (k + 1) < SR / 2)


# ------------------------------------------------------------------ motory

def motor(otacky, valce=4, diesel=1.0, delka=4.0, hrubost=1.0):
    """Smyčka spalovacího motoru: zážehy -> rezonance výfuku, klepání dieselu, mechanický šum."""
    cyklus = 120.0 / otacky
    pocet = max(1, round(delka / cyklus))
    n = int(round(pocet * cyklus * SR))
    cyklus = n / SR / pocet
    impulsy = np.zeros(n)
    nerovnost = 1 + RNG.normal(0, 0.09, valce)
    for c in range(pocet):
        for k in range(valce):
            t = (c + k / valce) * cyklus + RNG.normal(0, 0.00025)
            p = (t * SR) % n
            i, r = int(p), p % 1
            a = nerovnost[k] * (1 + RNG.normal(0, 0.05))
            impulsy[i] += a * (1 - r)
            impulsy[(i + 1) % n] += a * r
    vyfuk = sum(a * rezonance(f, tau, 0.18)
                for f, tau, a in ((58, 0.035, 1.0), (97, 0.028, 0.9), (190, 0.014, 0.6), (330, 0.008, 0.45), (610, 0.004, 0.25)))
    zaklad = kruhove(impulsy, vyfuk)
    zaklad /= np.abs(zaklad).max()
    m = int(0.012 * SR)
    klep = filtr(RNG.standard_normal(m), "bandpass", [1100, 3600], sr=SR) * np.exp(-t_osa(m) / 0.0018)
    klepani = kruhove(impulsy, klep)
    klepani /= np.abs(klepani).max()
    obalka = kruhove(impulsy, np.exp(-t_osa(int(0.05 * SR)) / 0.012))
    obalka /= obalka.max()
    sani = sum_tvar(n, pasmo(250, 1800 + otacky * 0.6)) * (0.35 + 0.65 * obalka)
    zazehy = otacky / 60 * valce / 2
    huceni = ton(zazehy, n, (1.0, 0.5, 0.25, 0.12))
    k_ot = np.clip((otacky - 800) / 2700, 0, 1)
    x = (zaklad * 1.0 + klepani * diesel * (0.30 - 0.14 * k_ot) + sani * hrubost * (0.14 + 0.22 * k_ot)
         + huceni * (0.05 + 0.20 * k_ot))
    x = np.tanh(x / np.abs(x).max() * 1.6)
    return filtr(np.tile(x, 3), "bandpass", [32, 7000], sr=SR, nulova_faze=True)[n:2 * n]


def motor_start(volnobeh):
    start = nacti(CACHE / "start.wav")
    start = hlasitost(start, -20, sr=SR)
    ocas = np.tile(volnobeh, 2)[:int(1.6 * SR)]
    ocas = hlasitost(ocas, -21, sr=SR)
    n = int(0.45 * SR)
    x = np.zeros(len(start) + len(ocas) - n)
    x[:len(start)] += dozvuk(start, 0.01, 0.45, SR)
    ocas = dozvuk(ocas, 0.45, 0.01, SR)
    ocas *= 1 + 0.5 * np.exp(-t_osa(len(ocas)) / 0.5)  # po chytnutí motor krátce „zabere“
    x[len(start) - n:] += ocas
    return dozvuk(x, 0.005, 0.25, SR)


def motor_stop(volnobeh):
    n = int(1.1 * SR)
    rychlost = np.linspace(1.0, 0.25, n) ** 1.3
    poloha = np.cumsum(rychlost) % (len(volnobeh) - 1)
    x = np.interp(poloha, np.arange(len(volnobeh)), volnobeh)
    return dozvuk(x * np.linspace(1, 0.15, n), 0.005, 0.25, SR)


# ------------------------------------------------------------------ jízda, brzdy, klaksony

def valeni_pneu(delka=4.0):
    n = int(delka * SR)
    x = sum_tvar(n, pasmo(60, 420, 2)) * 1.0 + sum_tvar(n, pasmo(600, 1500, 2)) * 0.35 + sum_tvar(n, pasmo(2000, 6000, 2)) * 0.08
    return x * (1 + 0.08 * ton(3.0, n))


def valeni_koleje(delka=6.0):
    n = int(delka * SR)
    x = sum_tvar(n, pasmo(35, 180, 2)) * 1.0 + sum_tvar(n, pasmo(300, 1200, 2)) * 0.25 + sum_tvar(n, pasmo(2500, 5500)) * 0.05
    x /= np.abs(x).max()
    klap = rana_koleje()
    for t in (0.35, 1.85, 3.35, 4.85):
        for posun, a in ((0.0, 1.0), (0.16, 0.8), (0.62, 0.55), (0.78, 0.45)):
            vloz(x, klap, t + posun, 0.55 * a, dokola=True)
    return x


def rana_koleje():
    n = int(0.12 * SR)
    k = sum(a * np.pad(rezonance(f, tau), (0, n))[:n] for f, tau, a in ((92, 0.018, 1.0), (310, 0.012, 0.6), (1450, 0.006, 0.3), (2900, 0.004, 0.15)))
    k[:int(0.004 * SR)] += RNG.standard_normal(int(0.004 * SR)) * 0.4
    return dozvuk(k / np.abs(k).max(), 0.001, 0.02, SR)


def pisk_brzd(delka=1.3):
    n = int(delka * SR)
    t = t_osa(n)
    klouzani = 1 - 0.035 * t / delka
    kolisani = 1 + 0.45 * sum_tvar(n, pasmo(3, 25, 2))
    x = sum(a * np.sin(2 * np.pi * np.cumsum(f * klouzani) / SR) for f, a in ((2630, 1.0), (3170, 0.55), (5260, 0.2)))
    x = x * kolisani + sum_tvar(n, pasmo(2000, 6000)) * 0.35
    return dozvuk(x * np.minimum(1, 0.35 + t * 2), 0.08, 0.35, SR)


def smyk(delka=1.4):
    n = int(delka * SR)
    zmena = sum_tvar(n, pasmo(2, 14, 2))
    x = sum_tvar(n, pasmo(500, 2600)) * 0.7
    for f, a in ((870, 1.0), (1040, 0.7), (1760, 0.3)):
        x += a * 0.45 * np.sin(2 * np.pi * np.cumsum(f * (1 + 0.04 * zmena)) / SR)
    return dozvuk(x * (1 + 0.3 * zmena), 0.05, 0.4, SR)


def klakson(delka=1.0):
    n = int(delka * SR)
    x = sum(ton(f, n, [1 / (k ** 0.75) for k in range(1, 15)]) for f in (415, 494))
    x = np.tanh(x / np.abs(x).max() * 2.2)
    return filtr(np.tile(x, 3), "bandpass", [300, 5200], sr=SR, nulova_faze=True)[n:2 * n]


def pip(f, delka, tvrdost=1.5):
    t = t_osa(int(delka * SR))
    x = np.tanh(np.sin(2 * np.pi * f * t) * tvrdost) / np.tanh(tvrdost)
    return dozvuk(x, 0.006, 0.012, SR)


def couvani():
    x = np.zeros(int(1.0 * SR))
    vloz(x, pip(1250, 0.45), 0.02)
    return x


def blinkr():
    x = np.zeros(int(0.72 * SR))
    for t, f in ((0.01, 2100), (0.37, 1550)):
        k = rezonance(f, 0.004, 0.04) + 0.4 * RNG.standard_normal(int(0.04 * SR)) * np.exp(-t_osa(int(0.04 * SR)) / 0.0015)
        vloz(x, k, t)
    return x


def dvere_signal():
    x = np.zeros(int(1.5 * SR))
    for i in range(6):
        vloz(x, pip(2000, 0.12, 2.5), 0.01 + i * 0.24)
    return x


def zvonek():
    """Tramvajové „cink cink“."""
    n = int(1.6 * SR)
    uder = np.zeros(n)
    for f, a, tau in ((1046, 1.0, 0.45), (2103, 0.6, 0.30), (3128, 0.4, 0.20), (4362, 0.22, 0.12), (5680, 0.12, 0.08)):
        uder += a * np.pad(rezonance(f, tau, 1.6), (0, n))[:n]
    uder[:int(0.003 * SR)] += RNG.standard_normal(int(0.003 * SR)) * 1.2
    x = np.zeros(int(2.0 * SR))
    vloz(x, uder, 0.005, 0.85)
    vloz(x, uder, 0.33, 1.0)
    return dozvuk(x, 0.001, 0.2, SR)


def gong():
    """Znělka před hlášením."""
    x = np.zeros(int(1.3 * SR))
    for t, f in ((0.0, 880.0), (0.32, 659.3)):
        n = int(0.95 * SR)
        z = sum(a * np.pad(rezonance(f * h, tau, 0.95), (0, n))[:n] for h, a, tau in ((1, 1.0, 0.35), (2, 0.25, 0.2), (3, 0.08, 0.1)))
        vloz(x, dozvuk(z, 0.008, 0.1, SR), t)
    return x


def trakce(tony, delka=4.0, sum_podil=0.25):
    """Hvízdání elektrického pohonu při referenční rychlosti; hra mu mění výšku podle rychlosti."""
    n = int(delka * SR)
    chveni = ton(5.0, n)
    x = np.zeros(n)
    for f, a in tony:
        f = round(f * delka) / delka
        x += a * np.sin(2 * np.pi * f * t_osa(n) + 0.6 * np.sin(2 * np.pi * 5.0 * t_osa(n))) * (1 + 0.12 * chveni)
    x /= np.abs(x).max()
    return x + sum_tvar(n, pasmo(400, 3000, 2)) * sum_podil


def stani(brum, delka=4.0):
    """Stojící elektrické vozidlo: transformátor a ventilátory."""
    n = int(delka * SR)
    x = ton(brum, n, (1.0, 0.6, 0.15, 0.2)) * 0.25 + sum_tvar(n, pasmo(120, 900, 2)) * 0.8
    return x + sum_tvar(n, pasmo(2000, 4500)) * 0.05


def oblouk(delka=4.0):
    n = int(delka * SR)
    x = np.zeros(n)
    for f, a in ((3140, 1.0), (3950, 0.6), (6280, 0.2)):
        vlneni = np.clip(sum_tvar(n, pasmo(0.5, 6, 2)) * 1.6, -1, 1)
        x += a * ton(f, n) * (0.55 + 0.45 * vlneni)
    return x / np.abs(x).max() + sum_tvar(n, pasmo(1500, 5000)) * 0.15


def zrychleni(trakcni, valeni, delka, od, do, koncovy_vzduch=None):
    """Jednorázový rozjezd / brzdění složený ze smyček pohonu a valení."""
    n = int(delka * SR)
    v = np.linspace(od, do, n)
    pohon = np.interp(np.cumsum(0.25 + 1.05 * v) % (len(trakcni) - 1), np.arange(len(trakcni)), trakcni)
    jizda = np.resize(valeni, n)
    pohon /= np.abs(pohon).max()
    jizda = jizda / np.abs(jizda).max()
    x = pohon * np.clip(v * 3, 0, 1) * 0.55 + jizda * (0.05 + 0.95 * v) * 0.7
    if koncovy_vzduch is not None:
        vzduch = koncovy_vzduch / np.abs(koncovy_vzduch).max()
        vloz(x, vzduch, delka - len(vzduch) / SR, 0.35)
    return dozvuk(x, 0.2 if od < do else 0.05, 0.05 if od < do else 0.3, SR)


def vyboj_troleje():
    n = int(0.7 * SR)
    x = np.zeros(n)
    for _ in range(14):
        t = abs(RNG.normal(0, 0.16))
        m = int(RNG.uniform(0.003, 0.02) * SR)
        k = filtr(RNG.standard_normal(m), "highpass", 1800, sr=SR) * np.exp(-t_osa(m) / 0.004)
        vloz(x, k, t, RNG.uniform(0.3, 1.0))
    return dozvuk(x, 0.001, 0.1, SR)


def semafor(takt_hz, pocet):
    x = np.zeros(int(round(pocet / takt_hz * SR)))
    k = rezonance(1000, 0.008, 0.05) + 0.5 * rezonance(2300, 0.004, 0.05)
    k[:int(0.002 * SR)] += RNG.standard_normal(int(0.002 * SR)) * 0.6
    for i in range(pocet):
        vloz(x, k, i / takt_hz, dokola=True)
    return x


# ------------------------------------------------------------------ nahrávky

def smyc_nahravku(x, delka_prolnuti=0.5):
    return smycka(x, delka_prolnuti, SR)


def dvere_vozu(zavrit: bool, vzduch, rana):
    """Pneumatické dveře MHD: sykot, posuv křídel a doraz."""
    n = int(2.0 * SR)
    x = np.zeros(n)
    vz = vzduch / np.abs(vzduch).max()
    vloz(x, dozvuk(vz, 0.01, 0.2, SR), 0.0, 0.55)
    m = int(1.3 * SR)
    posuv = sum_tvar(m, pasmo(90, 1100, 2)) * np.sin(np.linspace(0, np.pi, m)) ** 0.5
    posuv += 0.25 * ton(180, m, (1, 0.5)) * np.sin(np.linspace(0, np.pi, m))
    vloz(x, posuv, 0.2, 0.3)
    r = rana / np.abs(rana).max()
    vloz(x, r, 1.45 if zavrit else 1.5, 0.8 if zavrit else 0.35)
    if zavrit:
        vloz(x, r, 1.49, 0.35)
    return dozvuk(x, 0.005, 0.1, SR)


def naraz_lehky():
    plech = nacti(najdi("sfx100", "metal_02.ogg"))
    rana = nacti(najdi("sfx100", "slam_01.ogg"))
    x = np.zeros(int(0.8 * SR))
    vloz(x, plech / np.abs(plech).max(), 0.0, 0.6)
    vloz(x, rana / np.abs(rana).max(), 0.005, 0.7)
    buch = rezonance(62, 0.07, 0.4)
    vloz(x, buch, 0.0, 1.0)
    return dozvuk(x, 0.001, 0.15, SR)


def prujezd(cesta, stred, pred=2.2, po=2.2):
    x = nacti(cesta, max(0, stred - pred), pred + po, stereo=True)
    return dozvuk(x, pred * 0.6, po * 0.6, SR)


# ------------------------------------------------------------------ sestavení

def main():
    stahni()
    katalog = {}

    def dej(klic, x, smyc=False, db=-20.0, spicka=-1.0, mix=1.0, popis="", zdroj="syntéza (CC0)"):
        x = x - x.mean(axis=0)
        x = hlasitost(x, db, spicka, SR)
        cesta = klic + ".wav"
        uloz(ZVUKY / cesta, x, SR)
        katalog[klic] = {"soubor": cesta, "smycka": smyc, "delka": round(len(x) / SR, 4), "hlasitost": mix,
                         "popis": popis, "zdroj": zdroj}

    tram, bus = CACHE / "tramvaj.mp3", CACHE / "autobus.mp3"
    ZDROJ_TRAM = "radio aporee, maciej janasik: tramvaj 16 v Poznani (public domain)"
    ZDROJ_BUS = "radio aporee, maciej janasik: jízda autobusem v Poznani (public domain)"
    ZDROJ_USC = "USC Optical Sound Effects Library, archive.org (CC0)"

    # --- servisní dodávka
    A = "vozidla/auto/"
    volnobeh = motor(820, diesel=1.0)
    dej(A + "motor_0820", volnobeh, True, -24, mix=0.7, popis="motor na volnoběh, 820 ot/min")
    for ot in (1500, 2300, 3200):
        dej(A + f"motor_{ot}", motor(ot, diesel=0.8), True, -22, mix=0.75, popis=f"motor {ot} ot/min")
    dej(A + "start", motor_start(volnobeh), False, -20, mix=0.8, popis="nastartování, končí ve volnoběhu",
        zdroj="OpenGameArt generic_car_startengine (CC0) + syntéza")
    dej(A + "vypnuti", motor_stop(volnobeh), False, -24, mix=0.7, popis="vypnutí motoru")
    dej(A + "valeni", valeni_pneu(), True, -24, mix=0.8, popis="pneumatiky a vítr; hlasitost a výšku řídit rychlostí")
    dej(A + "brzdy_pisk", pisk_brzd(), False, -22, mix=0.5, popis="pískot brzd při prudkém brzdění")
    dej(A + "smyk", smyk(), False, -19, mix=0.7, popis="smyk pneumatik")
    horn = klakson()
    dej(A + "klakson_smycka", horn, True, -14, mix=0.8, popis="držený klakson")
    dej(A + "klakson", dozvuk(horn[:int(0.45 * SR)], 0.012, 0.05, SR), False, -14, mix=0.8, popis="krátké zatroubení")
    dej(A + "couvani", couvani(), True, -20, mix=0.5, popis="pípání při couvání")
    dej(A + "blinkr", blinkr(), True, -26, mix=0.6, popis="blinkr")
    dvere = CACHE / "dvere_auta.wav"
    dej(A + "dvere_otevrit", dozvuk(nacti(dvere, 0.45, 0.7), 0.005, 0.2, SR), False, -20, mix=0.8,
        popis="otevření dveří auta", zdroj=ZDROJ_USC)
    dej(A + "dvere_zavrit", dozvuk(nacti(dvere, 2.2, 0.75), 0.005, 0.2, SR), False, -18, mix=0.9,
        popis="zabouchnutí dveří auta", zdroj=ZDROJ_USC)
    dej(A + "naraz_lehky", naraz_lehky(), False, -15, mix=0.8, popis="ťuknutí do překážky",
        zdroj="OpenGameArt 100 CC0 SFX (CC0) + syntéza")
    dej(A + "naraz_stredni", dozvuk(nacti(CACHE / "naraz_kratky.wav", 0.27, 1.9), 0.003, 0.5, SR), False, -14, mix=0.9,
        popis="náraz", zdroj=ZDROJ_USC)
    dej(A + "naraz_tezky", dozvuk(nacti(CACHE / "naraz_velky.wav", 0.35, 4.0), 0.003, 0.8, SR), False, -14, mix=1.0,
        popis="těžká havárie", zdroj=ZDROJ_USC)

    # --- tramvaj
    T = "vozidla/tramvaj/"
    koleje = valeni_koleje()
    pohon_t = trakce(((196, 0.7), (392, 1.0), (784, 0.45), (1176, 0.3), (2352, 0.12)))
    dej(T + "pohon", pohon_t, True, -26, mix=0.6, popis="hvízdání motorů; výšku řídit rychlostí (1.0 = 30 km/h)")
    dej(T + "valeni", koleje, True, -23, mix=0.8, popis="kola na kolejích se spárami; hlasitost podle rychlosti")
    dej(T + "stani", stani(100), True, -30, mix=0.6, popis="stojící tramvaj")
    dej(T + "oblouk", oblouk(), True, -24, mix=0.35, popis="kvílení v oblouku; hlasitost podle zakřivení a rychlosti")
    dej(T + "zvonek", zvonek(), False, -15, mix=0.8, popis="výstražný zvonek")
    dej(T + "jizda_nahravka", smyc_nahravku(nacti(tram, 5.0, 15.0)), True, -21, mix=0.8,
        popis="skutečná jízda tramvají (hodí se uvnitř vozu)", zdroj=ZDROJ_TRAM)
    dej(T + "rozjezd", dozvuk(nacti(tram, 118.0, 14.0), 0.4, 1.5, SR), False, -21, mix=0.9,
        popis="rozjezd ze zastávky (nahrávka)", zdroj=ZDROJ_TRAM)
    dej(T + "brzdeni", dozvuk(nacti(tram, 38.0, 14.0), 0.8, 1.0, SR), False, -21, mix=0.9,
        popis="příjezd a zastavení (nahrávka)", zdroj=ZDROJ_TRAM)

    vzduch_dlouhy = nacti(najdi("sfx100v2", "sfx100v2_air_01.ogg"))
    vzduch_kratky = nacti(najdi("sfx100v2", "sfx100v2_air_02.ogg"))
    doraz = nacti(najdi("sfx100", "door_close_01.ogg"))

    # --- společné dveře MHD
    M = "vozidla/mhd/"
    dej(M + "dvere_signal", dvere_signal(), False, -20, mix=0.6, popis="výstražné pípání před zavřením dveří")
    dej(M + "dvere_otevrit", dvere_vozu(False, vzduch_kratky, doraz), False, -20, mix=0.8, popis="otevření dveří",
        zdroj="OpenGameArt 100 CC0 SFX 1 a 2 (CC0) + syntéza")
    dej(M + "dvere_zavrit", dvere_vozu(True, vzduch_kratky, doraz), False, -19, mix=0.8, popis="zavření dveří",
        zdroj="OpenGameArt 100 CC0 SFX 1 a 2 (CC0) + syntéza")

    # --- trolejbus
    TB = "vozidla/trolejbus/"
    pneu = valeni_pneu()
    pohon_tb = trakce(((147, 0.8), (294, 0.5), (880, 1.0), (1320, 0.35), (1760, 0.2)), sum_podil=0.15)
    dej(TB + "pohon", pohon_tb, True, -26, mix=0.65, popis="hvízdání motoru; výšku řídit rychlostí (1.0 = 30 km/h)")
    dej(TB + "valeni", pneu, True, -25, mix=0.7, popis="pneumatiky")
    dej(TB + "stani", stani(150), True, -31, mix=0.6, popis="stojící trolejbus")
    dej(TB + "rozjezd", zrychleni(pohon_tb, pneu, 9.0, 0.0, 1.0), False, -22, mix=0.85, popis="rozjezd trolejbusu")
    dej(TB + "brzdeni", zrychleni(pohon_tb, pneu, 8.0, 1.0, 0.0, vzduch_kratky), False, -22, mix=0.85,
        popis="zastavení trolejbusu se vzduchovou brzdou")
    dej(TB + "jiskreni", vyboj_troleje(), False, -24, mix=0.4, popis="občasné jiskření sběračů na troleji")

    # --- autobus
    B = "vozidla/autobus/"
    bus_volno = motor(650, valce=6, diesel=0.7, hrubost=0.8)
    dej(B + "motor_0650", bus_volno, True, -23, mix=0.75, popis="vznětový motor na volnoběh (pro řízení)")
    for ot in (1200, 1800):
        dej(B + f"motor_{ot:04d}", motor(ot, valce=6, diesel=0.6, hrubost=0.8), True, -22, mix=0.8, popis=f"motor {ot} ot/min")
    dej(B + "valeni", pneu, True, -25, mix=0.7, popis="pneumatiky")
    dej(B + "stani_nahravka", smyc_nahravku(nacti(bus, 25.0, 12.0)), True, -27, mix=0.8,
        popis="stojící autobus (nahrávka)", zdroj=ZDROJ_BUS)
    dej(B + "jizda_nahravka", smyc_nahravku(nacti(bus, 186.0, 14.0)), True, -21, mix=0.8,
        popis="skutečná jízda autobusem (hodí se uvnitř vozu)", zdroj=ZDROJ_BUS)
    dej(B + "rozjezd", dozvuk(nacti(bus, 75.0, 13.0), 0.5, 1.5, SR), False, -21, mix=0.9,
        popis="rozjezd (nahrávka)", zdroj=ZDROJ_BUS)
    dej(B + "brzdeni", dozvuk(nacti(bus, 6.0, 14.0), 0.5, 1.5, SR), False, -21, mix=0.9,
        popis="zpomalení a zastavení (nahrávka)", zdroj=ZDROJ_BUS)
    dej(B + "vzduch_brzda", dozvuk(vzduch_dlouhy, 0.005, 0.3, SR), False, -24, mix=0.6, popis="vypuštění vzduchu z brzd",
        zdroj="OpenGameArt 100 CC0 SFX 2 (CC0)")

    # --- město
    S = "mesto/"
    dej(S + "ulice", smycka(nacti(CACHE / "ulice.ogg", 1.0, 56.0, stereo=True), 2.0, SR), True, -25, mix=0.6,
        popis="ruch rušné ulice s projíždějícími auty", zdroj="OpenGameArt High traffic road sounds (CC0)")
    n = int(20 * SR)
    hum = np.stack([sum_tvar(n, pasmo(30, 260, 2)) + 0.12 * sum_tvar(n, pasmo(300, 1200, 2)) for _ in range(2)], axis=1)
    dej(S + "mesto_vzdalene", hum, True, -30, mix=0.6, popis="vzdálený hukot města (parky, vedlejší ulice)")
    dej(S + "ptaci", smycka(nacti(CACHE / "ptaci.wav", 5.0, 42.0, stereo=True), 2.0, SR), True, -30, mix=0.6,
        popis="ptáci v parku", zdroj="OpenGameArt Park ambiences (CC0)")
    dej(S + "dest", smycka(nacti(CACHE / "dest.ogg", 10.0, 32.0, stereo=True), 2.0, SR), True, -24, mix=0.7,
        popis="déšť", zdroj="OpenGameArt AMB Rain Loop 1 (CC0)")
    hrom = nacti(najdi("sfx100v2", "sfx100v2_thunder_01.ogg"))
    dej(S + "hrom", dozvuk(hrom, 0.02, 0.5, SR), False, -16, mix=0.8, popis="zahřmění", zdroj="OpenGameArt 100 CC0 SFX 2 (CC0)")
    for i, (cesta, stred) in enumerate(((CACHE / "ulice.ogg", 17.2), (CACHE / "ulice.ogg", 30.0),
                                        (najdi("sfx100v2", "sfx100v2_loop_highway.ogg"), 3.0),
                                        (najdi("sfx100v2", "sfx100v2_loop_highway.ogg"), 11.0)), 1):
        dej(S + f"prujezd_{i}", prujezd(cesta, stred), False, -20, mix=0.7, popis="projíždějící auto",
            zdroj="OpenGameArt High traffic road sounds / 100 CC0 SFX 2 (CC0)")
    dej(S + "semafor_stuj", semafor(1.5, 3), True, -22, mix=0.5, popis="signál pro nevidomé: stůj (pomalé klepání)")
    dej(S + "semafor_volno", semafor(8.0, 8), True, -22, mix=0.5, popis="signál pro nevidomé: volno (rychlé klepání)")
    for i, jmeno in enumerate(("StoneL1", "StoneR1", "StoneL2", "StoneR2", "StoneL3", "StoneR3"), 1):
        k = nacti(najdi("kroky", f"Fantozzi-{jmeno}.ogg"))
        dej(S + f"krok_dlazba_{i}", dozvuk(k, 0.001, 0.05, SR), False, -21, mix=0.5, popis="krok po dlažbě",
            zdroj="Fantozzi's Footsteps, OpenGameArt (CC0)")
    for i, jmeno in enumerate(("SandL1", "SandR1", "SandL2", "SandR2", "SandL3", "SandR3"), 1):
        k = nacti(najdi("kroky", f"Fantozzi-{jmeno}.ogg"))
        dej(S + f"krok_sterk_{i}", dozvuk(k, 0.001, 0.05, SR), False, -23, mix=0.5, popis="krok po štěrku a trávě",
            zdroj="Fantozzi's Footsteps, OpenGameArt (CC0)")
    dej("hlaseni/gong", gong(), False, -20, mix=0.7, popis="znělka před hlášením")

    (ZVUKY / "katalog.json").write_text(json.dumps(katalog, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("zvuků:", len(katalog))


if __name__ == "__main__":
    main()
