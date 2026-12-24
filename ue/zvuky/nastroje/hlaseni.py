"""Namluví hlášení MHD po částech (Piper, český hlas „jirka“).

Spuštění:  python hlaseni.py cesta/k/cs_CZ-jirka-medium.onnx [--jen-text]
Potřebuje:  pip install piper-tts onnx numpy scipy

Samotné krátké slovo syntéza komolí („Rybkova“ zní jako „ipková“), proto se název zastávky namluví
ve větě „Příští zastávka: …“ a úvod se podle časování hlásek odřízne.
Vstup: ../../dpmb/dpmb.json.  Výstup: ../hlaseni/**.wav a ../hlaseni.json.
"""
import json
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

import numpy as np
from scipy.signal import butter, resample_poly, sosfilt

sys.path.insert(0, str(Path(__file__).parent))
from spolecne import SR, uloz, orez, hlasitost  # noqa: E402

ZVUKY = Path(__file__).resolve().parent.parent
DPMB = ZVUKY.parent / "dpmb" / "dpmb.json"

# názvy, které by syntéza přečetla špatně: přesný název z dpmb.json -> čtený text
VYSLOVNOST = {
    "ARENA BRNO": "Aréna Brno",
    "U ARENY": "U Arény",
    "Airport Park": "Érport park",
    "Avion Shopping Park": "Avion šoping park",
    "CTPark Brno South": "Cé té park Brno saus",
    "Modřice, Decathlon": "Modřice, Dekatlon",
    "Modřice, XXXLutz": "Modřice, iks iks iks luc",
    "Náměstí 28. dubna": "Náměstí Dvacátého osmého dubna",
    "Náměstí 28. října": "Náměstí Dvacátého osmého října",
    "Náměstí Karla IV.": "Náměstí Karla Čtvrtého",
    "Výstaviště - 4. brána": "Výstaviště, čtvrtá brána",
    "Výstaviště - vstup G2": "Výstaviště, vstup gé dva",
    "Jarní ČD": "Jarní, České dráhy",
    "Černovická terasa I": "Černovická terasa jedna",
    "Černovická terasa II": "Černovická terasa dvě",
    "Zimní I": "Zimní jedna",
    "Zimní II": "Zimní dvě",
}
# zkratky, které se rozepisují kdekoli v názvu
ZKRATKY = [
    (r"\bZŠ\b", "Základní škola"),
    (r"\bÚAN\b", "Ústřední autobusové nádraží"),
    (r"\bNC\b", "Nákupní centrum"),
    (r"\bOC\b", "Obchodní centrum"),
    (r"\bČD\b", "Českých drah"),
    (r"\bsv\. Anny\b", "svaté Anny"),
]

SPOLECNE = {
    "pristi_zastavka": "Příští zastávka:",
    "konecna": "Konečná zastávka. Prosíme, vystupte.",
    "na_znameni": "Zastávka na znamení.",
    "dvere": "Ukončete, prosím, výstup a nástup, dveře se zavírají.",
    "prestup_vlak": "Přestup na vlak.",
    "revize": "Vážení cestující, připravte si prosím jízdenky ke kontrole.",
    "uvolnete": "Prosíme, uvolněte místo cestujícím, kteří to potřebují.",
}

JEDNOTKY = ["", "jedna", "dva", "tři", "čtyři", "pět", "šest", "sedm", "osm", "devět", "deset", "jedenáct", "dvanáct",
            "třináct", "čtrnáct", "patnáct", "šestnáct", "sedmnáct", "osmnáct", "devatenáct"]
DESITKY = ["", "", "dvacet", "třicet", "čtyřicet", "padesát", "šedesát", "sedmdesát", "osmdesát", "devadesát"]
PISMENA = {"E": "é", "N": "en", "š": "eš", "H": "há", "P": "pé", "X": "iks"}


def cislovka(n: int) -> str:
    return JEDNOTKY[n] if n < 20 else (DESITKY[n // 10] + " " + JEDNOTKY[n % 10]).strip()


def linka_text(cislo: str) -> str:
    m = re.fullmatch(r"(\D?)(\d+)", cislo)
    if not m:
        return cislo
    return f"{PISMENA.get(m[1], m[1])} {cislovka(int(m[2]))}".strip()


def cti(nazev: str) -> str:
    """Název zastávky tak, jak se má vyslovit."""
    cisty = nazev.replace("\xa0", " ")
    if cisty in VYSLOVNOST:
        return VYSLOVNOST[cisty]
    for vzor, nahrada in ZKRATKY:
        cisty = re.sub(vzor, nahrada, cisty)
    return cisty.replace(" - ", ", ")


def slug(text: str) -> str:
    bez = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", bez).strip("_")


def seznam():
    """Vrátí [(relativní cesta bez přípony, čtený text)] a katalog pro hru."""
    d = json.loads(DPMB.read_text(encoding="utf-8"))
    polozky, katalog = [], {"spolecne": {}, "linky": {}, "zastavky": {}, "smery": {}}
    pouzite = {}

    def pridej(oddil, klic, soubor, text):
        cesta = f"hlaseni/{oddil}/{soubor}"
        if pouzite.setdefault(cesta, text) != text:
            raise SystemExit(f"dvě různá hlášení pro {cesta}: {pouzite[cesta]!r} a {text!r}")
        if (cesta, text) not in polozky:
            polozky.append((cesta, text))
        katalog[oddil][klic] = cesta

    for klic, text in SPOLECNE.items():
        pridej("spolecne", klic, klic, text)
    for li in d["linky"]:
        c = li["cislo"]
        pridej("linky", c, slug(c), f"Linka číslo {linka_text(c)}.")
    for i in sorted({z for v in d["vzory"] for z in v["zastavky"]}):
        n = d["zastavky"][i]["nazev"]
        pridej("zastavky", n, slug(n), cti(n) + ".")
    for cil in sorted({v["cil"] for v in d["vzory"]}):
        pridej("smery", cil, slug(cil), f"Směr {cti(cil)}.")
    return polozky, katalog


def rozhlas(x: np.ndarray) -> np.ndarray:
    """Lehký zvuk palubního rozhlasu: pryč hluboké dunění a ostré výšky, trochu vyrovnat."""
    x = sosfilt(butter(2, [160, 7800], "bandpass", fs=SR, output="sos"), x)
    obalka = np.sqrt(sosfilt(butter(1, 12, fs=SR, output="sos"), x * x).clip(1e-6))
    return x * (obalka / 0.12) ** -0.25


NOSNA_VETA = "Příští zastávka:"


def model_s_casovanim(model: str) -> Path:
    """Kopie modelu s výstupem časování hlásek (jednorázová úprava přímo z balíku Piper)."""
    cil = ZVUKY / ".cache" / "hlas.onnx"
    if not cil.exists():
        cil.parent.mkdir(exist_ok=True)
        shutil.copy(model, cil)
        shutil.copy(model + ".json", str(cil) + ".json")
        subprocess.run([sys.executable, "-m", "piper_tts.patch_voice_with_alignment", str(cil)], check=True)
    return cil


def main():
    polozky, katalog = seznam()
    print("souborů:", len(polozky))
    if "--jen-text" in sys.argv:
        for c, t in polozky:
            print(c, "|", t)
        return
    from piper_tts import PiperVoice, SynthesisConfig

    hlas = PiperVoice.load(model_s_casovanim(sys.argv[1]))
    nastaveni = SynthesisConfig(length_scale=1.05, noise_scale=0.5, noise_w_scale=0.333)
    for n, (cesta, text) in enumerate(polozky, 1):
        cil = ZVUKY / f"{cesta}.wav"
        ve_vete = cesta.startswith("hlaseni/zastavky/")
        kusy = list(hlas.synthesize(f"{NOSNA_VETA} {text}" if ve_vete else text, syn_config=nastaveni,
                                    include_alignments=ve_vete))
        if kusy[0].sample_rate != SR:
            raise SystemExit("čekám hlas s 22050 Hz")
        x = np.concatenate([k.audio_float_array for k in kusy]).astype(np.float64)
        if ve_vete:
            pozice = 0
            for h in kusy[0].phoneme_alignments:
                pozice += h.num_samples
                if h.phoneme == ":":
                    break
            else:
                raise SystemExit(f"nenašel jsem konec úvodní věty: {text}")
            x = x[pozice:]
        x = orez(rozhlas(x), prah_db=-42, pred=0.02, po=0.08)
        # 16 kHz stačí (rozhlas končí pod 8 kHz) a soubory jsou o čtvrtinu menší
        x = resample_poly(hlasitost(x, -18.0, spicka_db=-1.5), 320, 441)
        uloz(cil, x, 16000)
        if n % 100 == 0:
            print(n, "/", len(polozky), flush=True)
    for oddil in katalog:
        katalog[oddil] = {k: v + ".wav" for k, v in katalog[oddil].items()}
    katalog["texty"] = {c + ".wav": t for c, t in polozky}
    (ZVUKY / "hlaseni.json").write_text(json.dumps(katalog, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
