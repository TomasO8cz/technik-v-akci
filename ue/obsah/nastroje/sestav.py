#!/usr/bin/env python3
"""Sestaví herní data kapitol: zdroj/NN-*.yaml -> kapitoly/NN-*.json + index.json a všechno zkontroluje.

    python3 ue/obsah/nastroje/sestav.py           # sestaví a zkontroluje
    python3 ue/obsah/nastroje/sestav.py --kontrola # jen zkontroluje, nic nezapisuje (vrátí 1, když JSON neodpovídá zdroji)

Potřebuje PyYAML. Pořadí kapitol určuje poradi.yaml, číslo v id s ním nesouvisí.
Kapitola 01-slatina se převádí z webové hry skriptem prevod_slatina.mjs, tady se jí jen doplní pořadí a doprava.
Městskou část, zastávku a spojení k misím počítá doprava.py do souboru doprava.json.
Kontroluje se: úplnost polí, duplicity, délky textů, značky <b>, mluvčí, dost otázek na téma,
správné odpovědi výpočtů (pole vyp) a každá rovnost s čísly v textech, např. „230 V / 46 Ω = 5 A“.
"""
import glob, json, math, os, re, sys
import yaml

KOREN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHYBY, VAROVANI = [], []
PORADI = yaml.safe_load(open(os.path.join(KOREN, "poradi.yaml"), encoding="utf-8"))
DOPRAVA = json.load(open(os.path.join(KOREN, "doprava.json"), encoding="utf-8")) if os.path.exists(os.path.join(KOREN, "doprava.json")) else {"mise": {}}


def poradi(kid):
    if kid not in PORADI:
        CHYBY.append(f"{kid}: chybí v poradi.yaml")
        return 0
    return PORADI.index(kid) + 1


def doplnit_dopravu(k):
    """Přidá k místu mise městskou část, zastávku a spojení z předchozí mise. Data počítá doprava.py."""
    for m in k["mise"]:
        misto = {c: v for c, v in m["misto"].items() if c in ("popis", "typ", "ulice", "lat", "lon")}
        d = DOPRAVA["mise"].get(m["id"])
        if not d or [misto.get("lat"), misto.get("lon")] != d["bod"]:
            VAROVANI.append(f"{m['id']}: místo se změnilo, spusť nastroje/doprava.py")
        else:
            misto.update({c: v for c, v in d.items() if c != "bod"})
        m["misto"] = misto

SPOLECNE = {  # postavy, které provázejí celou hru
    "ty": ("Ty (technik)", "technik", "#f97316"),
    "marta": ("Šéfová Marta", "vedoucí firmy", "#a78bfa"),
    "viktor": ("Viktor Zámek", "kolega na zkoušku", "#ef4444"),
}
MAX = {"rozhovor": 300, "otazka": 230, "moznost": 110, "vysvetleni": 420, "poznamka": 230}


# ------------------------------------------------------------------ kontrola rovností
PREDP = {"": 1, "p": 1e-12, "n": 1e-9, "µ": 1e-6, "μ": 1e-6, "m": 1e-3, "k": 1e3, "M": 1e6, "G": 1e9, "T": 1e12}
JEDN = {}
for z in ["V", "A", "W", "Ω", "F", "H", "Hz", "VA", "var", "S", "T", "C", "J", "N", "Wb", "lm", "cd", "lx", "Wp", "eV",
          "b/s", "B/s", "bit/s", "V/m", "A/m", "s", "Nm", "K", "g", "Pa", "V/K", "rad/s"]:
    for p, m in PREDP.items():
        JEDN[p + z] = m
JEDN.update({"m": 1, "cm": 1e-2, "mm": 1e-3, "km": 1e3, "µm": 1e-6, "μm": 1e-6, "nm": 1e-9, "m²": 1, "cm²": 1e-4, "mm²": 1e-6, "m³": 1,
             "Ω·mm²/m": 1e-6, "Ω·mm²·m⁻¹": 1e-6, "Ω·m": 1, "min": 60, "h": 3600, "Wh": 3600, "kWh": 3.6e6, "MWh": 3.6e9, "GWh": 3.6e12,
             "Ah": 3600, "mAh": 3.6, "%": 1e-2, "ot/min": 1, "min⁻¹": 1, "ot./min": 1, "1/s": 1, "m/s": 1, "km/s": 1e3, "m/s²": 1, "kWp": 1e3, "MWp": 1e6,
             "Kč": 1, "Kč/kWh": 1 / 3.6e6, "lm/W": 1, "W/m²": 1, "kW/m²": 1e3, "kWh/100 km": 36, "V/mm": 1e3, "kV/mm": 1e6, "A/mm²": 1e6, "°": 1, "°C": 1,
             "1/K": 1, "K⁻¹": 1, "krát": 1, "×": None, "kg": 1, "bitů": 1, "bity": 1, "bit": 1, "adres": 1, "Kb": 1024, "dB": 1,
             "vzorků/s": 1, "rad": 1, "kg/m³": 1, "J/(kg·K)": 1, "W/A": 1, "mV/K": 1e-3, "mV/°C": 1e-3, "Ω/km": 1e-3, "zařízení": 1, "spojů": 1, "spojení": 1, "článků": 1, "článek": 1, "panelů": 1})
_J = sorted((j for j, v in JEDN.items() if v is not None), key=len, reverse=True)
RE_J = re.compile(r"(?<![\w°])(" + "|".join(re.escape(j) for j in _J) + r")(?![\w/²³⁻·]|·[a-zΩ])")
HORNI = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")
RE_CISLO = re.compile(r"\d{1,3}(?:[  \u202f]\d{3})+(?:,\d+)?|\d+(?:,\d+)?")


def strana(s, vlevo=None):
    """Převede „230 V / 46 Ω“ na číslo v základních jednotkách. Vrátí (hodnota, tolerance) nebo None."""
    s = s.strip().strip("„“().,;: ")if s.count("(") != s.count(")") else s.strip().strip("„“.,;: ")
    if not s or not re.search(r"\d", s):
        return None
    tol = [0.0]
    jedine = len(RE_CISLO.findall(s)) == 1

    def cislo(m):
        t = re.sub(r"[  \u202f]", "", m.group(0)).replace(",", ".")
        if jedine:
            des = len(t.split(".")[1]) if "." in t else 0
            tol[0] = 0.51 * 10 ** (-des)
            if des == 0 and t.endswith("00") and len(t) > 2:  # 1 500, 27 700: zaokrouhleno na desítky
                tol[0] = 5.1
        return "(" + t + ")"

    x = s
    x = re.sub(r"(\d)\s*(?:°C)", r"\1 °C", x)
    mer = 1.0
    x = RE_J.sub(lambda m: "§" + m.group(1) + "§", x)
    x = RE_CISLO.sub(cislo, x)
    if jedine:
        mm = re.search(r"§([^§]+)§", x)
        if mm:
            mer = JEDN[mm.group(1)]
    x = re.sub(r"\)\s*§([^§]+)§", lambda m: f"*{JEDN[m.group(1)]!r})", x)
    x = re.sub(r"\)²\s*§([^§]+)§", lambda m: f")**2*{JEDN[m.group(1)]!r}", x)
    if "§" in x:
        return None
    x = re.sub(r"\)([⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+)", lambda m: ")**(" + m.group(1).translate(HORNI) + ")", x)
    x = x.replace("·", "*").replace("×", "*").replace(":", "/").replace("−", "-").replace("–", "-").replace("π", "(3.14159265)")
    x = re.sub(r"√\s*\(", "sqrt(", x)
    x = re.sub(r"cos\s*φ|sin\s*φ", "§", x)
    x = x.replace("[", "(").replace("]", ")")
    if not re.fullmatch(r"[\d.()+\-*/ e]*(?:sqrt\([\d.()+\-*/ e]*)*", x):
        return None
    x = re.sub(r"\)\s*\(", ")*(", x)
    try:
        v = eval(x, {"__builtins__": {}}, {"sqrt": math.sqrt})
    except Exception:
        return None
    return float(v), tol[0] * mer


def rovnosti(text, kde):
    """Najde řetězce rovností v textu a ověří ty, kde jsou na obou stranách jen čísla a jednotky."""
    n = 0
    t = re.sub(r"</?b>", "", text)
    t = re.sub(r"(?<=\d)\.(?=\s|$)", " ;", t)
    for veta in re.split(r"[;?!]|(?<!\d)\.\s|,\s|(?<=\S):\s|\s[–—-]\s(?=\D)|\btakže\b|\btedy\b|\bproto\b|\bje\b|\ba\b|\bza\b|\bzbývá\b|\bto\b", t):
        if "=" not in veta and "≈" not in veta and "≐" not in veta:
            continue
        casti = re.split(r"\s*([=≈≐])\s*", veta)
        for i in range(0, len(casti) - 2, 2):
            # z levé strany vezmi nejdelší koncovku, která jde spočítat, z pravé nejdelší začátek
            L = kraj(casti[i], zleva=False)
            P = kraj(casti[i + 2], zleva=True)
            if L is None or P is None:
                continue
            n += 1
            a, ta = L
            b, tb = P
            volne = 0.02 if casti[i + 1] in "≈≐" else 0.006
            if abs(a - b) > max(ta + tb, volne * max(abs(a), abs(b))) + 1e-15:
                CHYBY.append(f"{kde}: nesedí rovnost „{casti[i].strip()} {casti[i+1]} {casti[i+2].strip()}“ ({a:g} × {b:g})")
    return n


def kraj(s, zleva):
    slova = s.strip().split(" ")
    rozsah = range(len(slova), 0, -1) if zleva else range(0, len(slova))
    for k in rozsah:
        cast = " ".join(slova[:k] if zleva else slova[k:])
        if not re.search(r"\d", cast):
            break
        if re.match(r"^[·×/+*]", cast) or re.search(r"[·×/+*]$", cast.strip()):
            continue
        v = strana(cast)
        if v is not None:
            return v
        if not zleva and k + 1 < len(slova):
            continue
    return None


# ------------------------------------------------------------------ výpočtové otázky
FCE = {k: getattr(math, k) for k in ("sqrt", "pi", "sin", "cos", "tan", "acos", "asin", "atan", "log10", "log", "log2", "exp", "radians", "degrees", "ceil", "floor")}
FCE.update({"abs": abs, "round": round, "bin": bin, "hex": hex, "int": int, "str": str, "min": min, "max": max, "sum": sum, "format": format})


def cisla(t):
    t = re.sub(r"(?<![\w)])(?<!\d )−(?=\d)", "-", t.replace("-", "–"))  # záporné znaménko, ne odčítání
    return [re.sub(r"[  \u202f]", "", c).replace(",", ".") for c in re.findall(r"-?(?:" + RE_CISLO.pattern + ")", re.sub(r"</?b>", "", t))]


def bez_cisel(t):
    return re.sub(r"\s+", " ", RE_CISLO.sub("#", re.sub(r"</?b>", "", t))).strip().lower()


def sedi(vyraz, text, nejvic=None):
    """Odpovídá výsledek výrazu (nebo seznamu výrazů) číslům v textu odpovědi? nejvic = pevná relativní tolerance."""
    vyrazy = vyraz if isinstance(vyraz, list) else [vyraz]
    nums = cisla(text)
    for i, v in enumerate(vyrazy):
        h = eval(str(v), {"__builtins__": {}}, FCE)
        if isinstance(h, str):
            if h.upper() not in text.replace(" ", "").upper():
                return False, h
            continue
        if i >= len(nums):
            return False, h
        c = nums[i]
        des = len(c.split(".")[1]) if "." in c else 0
        cele = des == 0 and abs(h - round(h)) < 1e-9 and abs(h) < 5000  # celá čísla (adresy, bity) musí sedět přesně
        if nejvic is not None:
            mez = 1e-6 if cele else nejvic * abs(h)
        else:
            mez = 1e-6 if cele else min(max(0.51 * 10 ** (-des), 0.004 * abs(h)), 0.05 * abs(h) + 1e-12)
        if abs(float(c) - h) > mez:
            return False, h
    return True, None


# ------------------------------------------------------------------ sestavení
def rozhovor(seznam, postavy, kde):
    out = []
    for r in seznam or []:
        (kdo, text), = r.items()
        text = str(text).strip()
        if kdo not in postavy:
            CHYBY.append(f"{kde}: neznámý mluvčí „{kdo}“")
        text_ok(text, "rozhovor", kde)
        out.append({"kdo": kdo, "text": text})
    return out


def text_ok(t, druh, kde):
    cisty = re.sub(r"</?b>", "", t)
    if len(cisty) > MAX[druh]:
        VAROVANI.append(f"{kde}: {druh} má {len(cisty)} znaků (max. {MAX[druh]}): {cisty[:50]}…")
    if t.count("<b>") != t.count("</b>") or re.search(r"<(?!/?b>)[a-zA-Z/]", t):
        CHYBY.append(f"{kde}: špatné značky v „{t[:60]}“")
    if '"' in t or "..." in t or "  " in t or "—" in t:
        VAROVANI.append(f"{kde}: typografie (rovné uvozovky, tři tečky, dvojitá mezera nebo dlouhá pomlčka): {t[:60]}")
    if re.search(r"\d\.\d", cisty) and not re.search(r"\d+\.\d+\.\d+|\b\d+\.\s?\d+\.|10\.\d|v?\d\.\d", cisty):
        VAROVANI.append(f"{kde}: desetinná tečka? {cisty[:60]}")
    return rovnosti(t, kde)


def kapitola(cesta):
    z = yaml.safe_load(open(cesta, encoding="utf-8"))
    kid = os.path.basename(cesta)[:-5]
    postavy = dict(SPOLECNE)
    for k, v in (z.get("postavy") or {}).items():
        postavy[k] = tuple(v)
    pouzite = set()
    pocet_rovnic = 0
    k = {"id": kid, "poradi": poradi(kid), "mestska_cast": z["mestska_cast"], "nazev": z["nazev"], "tema": z["tema"],
         "popis": z["popis"], "obtiznost": z.get("obtiznost", 1), "rvp": z["rvp"], "cile": z["cile"], "postavy": [], "uvod": [], "mise": [], "zaver": [], "otazky": [], "zdroje": [{"nazev": a, "url": b} for a, b in z["zdroje"]]}
    k["uvod"] = rozhovor(z["uvod"], postavy, f"{kid} úvod")
    k["zaver"] = rozhovor(z["zaver"], postavy, f"{kid} závěr")
    temata = list(z["otazky"].keys())
    zkr = {t: chr(97 + i) for i, t in enumerate(temata)}
    for i, m in enumerate(z["mise"], 1):
        kde = f"{kid} mise {i}"
        tm = m["temata"] if isinstance(m["temata"], list) else [m["temata"]]
        for t in tm:
            if t not in temata:
                CHYBY.append(f"{kde}: téma „{t}“ nemá otázky")
        mm = {"id": f"{kid[:2]}-m{i}", "nazev": m["nazev"], "klient": m["klient"],
              "misto": {"popis": m["misto"][0], "typ": m["misto"][1], "ulice": m["misto"][2]},
              "problem": m["problem"], "temata": tm, "rozhovor": rozhovor(m["rozhovor"], postavy, kde),
              "poznamky": m["poznamky"], "kroky": [], "odmena": m["odmena"], "dokonceno": m["dokonceno"]}
        if len(m["misto"]) > 3:
            mm["misto"]["lat"], mm["misto"]["lon"] = m["misto"][3:5]
        for t in m["poznamky"]:
            pocet_rovnic += text_ok(t, "poznamka", kde + " poznámky")
        for j, kr in enumerate(m["kroky"]):
            tema = kr[2] if len(kr) > 2 else (tm[0] if len(tm) == 1 else tm[j % len(tm)])
            if tema not in tm:
                CHYBY.append(f"{kde}: krok má cizí téma {tema}")
            mm["kroky"].append({"nazev": kr[0], "hlaska": kr[1], "tema": tema})
        pocet_rovnic += sum(rovnosti(r["text"], kde) for r in mm["rozhovor"])
        for t in tm:
            potreba = sum(1 for kr in mm["kroky"] if kr["tema"] == t)
            if len(z["otazky"].get(t, [])) < potreba + 3:
                CHYBY.append(f"{kde}: málo otázek k tématu {t}")
        k["mise"].append(mm)
        pouzite |= {r["kdo"] for r in mm["rozhovor"]}
    pouzite |= {r["kdo"] for r in k["uvod"] + k["zaver"]}
    k["postavy"] = [{"klic": p, "jmeno": postavy[p][0], "role": postavy[p][1], "barva": postavy[p][2]} for p in postavy if p in pouzite]
    for p in (z.get("postavy") or {}):
        if p not in pouzite:
            VAROVANI.append(f"{kid}: postava {p} nic neříká")

    videno, delsi, vypoctu = set(), 0, 0
    for t, seznam in z["otazky"].items():
        for i, q in enumerate(seznam, 1):
            qid = f"{kid[:2]}-{zkr[t]}{i:02d}"
            moz = [str(q["s"])] + [str(x) for x in q["n"]]
            if len(moz) != 4:
                CHYBY.append(f"{qid}: má {len(moz)} možností místo 4")
            if len({re.sub(r"\s+", " ", m.lower()) for m in moz}) != len(moz):
                CHYBY.append(f"{qid}: stejné možnosti")
            if q["o"].lower() in videno:
                CHYBY.append(f"{qid}: stejná otázka už existuje")
            videno.add(q["o"].lower())
            pocet_rovnic += text_ok(q["o"], "otazka", qid) + text_ok(q["v"], "vysvetleni", qid)
            for m in moz:
                text_ok(m, "moznost", qid)
                if re.search(r"všechn[ay] (odpovědi|možnosti|uveden)|žádná z|obě (odpovědi|možnosti)", m.lower()):
                    CHYBY.append(f"{qid}: možnost závislá na pořadí: {m}")
            if len(moz[0]) > 1.25 * max(len(x) for x in moz[1:]) and len(moz[0]) > 12:
                delsi += 1
            vy = q.get("vyp")
            if vy is not None:
                vypoctu += 1
                ok, h = sedi(vy, moz[0])
                if not ok:
                    CHYBY.append(f"{qid}: výpočet dává {h}, odpověď je „{moz[0]}“")
                for x in moz[1:]:
                    try:
                        if bez_cisel(x) == bez_cisel(moz[0]) and sedi(vy, x, 0.01)[0]:
                            CHYBY.append(f"{qid}: i špatná možnost „{x}“ vychází správně")
                    except Exception:
                        pass
            o = {"id": qid, "tema": t, "text": q["o"], "moznosti": moz, "spravna": 0, "vysvetleni": q["v"], "obtiznost": q.get("d", 1),
                 "cas": q.get("cas", 90 if vy is not None else 60)}
            if vy is not None:
                o["vypocet"] = "; ".join(map(str, vy)) if isinstance(vy, list) else str(vy)
            if q.get("z"):
                o["zdroj"] = q["z"]
            k["otazky"].append(o)
    doplnit_dopravu(k)
    n = len(k["otazky"])
    if delsi > 0.3 * n:
        VAROVANI.append(f"{kid}: správná odpověď je nápadně nejdelší u {delsi} z {n} otázek")
    print(f"{kid}: {len(k['mise'])} misí, {n} otázek ({vypoctu} výpočtů), ověřeno {pocet_rovnic} rovností v textech, nápadně delších {delsi}")
    return k


def main():
    jen = "--kontrola" in sys.argv
    osnova = yaml.safe_load(open(os.path.join(KOREN, "osnova.yaml"), encoding="utf-8"))
    index = {"hra": "Technik v akci", "verze_formatu": 1, "kapitoly": []}
    zmeny = []
    hotove = {}
    for c in sorted(glob.glob(os.path.join(KOREN, "zdroj", "*.yaml"))):
        k = kapitola(c)
        hotove[k["id"]] = k
    sl = os.path.join(KOREN, "kapitoly", "01-slatina.json")
    if os.path.exists(sl):
        hotove["01-slatina"] = json.load(open(sl, encoding="utf-8"))
        hotove["01-slatina"]["poradi"] = poradi("01-slatina")
        doplnit_dopravu(hotove["01-slatina"])
    if len(set(PORADI)) != 29 or set(PORADI) != {r["id"] for r in osnova["kapitoly"]}:
        CHYBY.append("poradi.yaml neobsahuje přesně 29 kapitol z osnovy")
    for r in sorted(osnova["kapitoly"], key=lambda r: poradi(r["id"])):
        k = hotove.get(r["id"])
        if k and k["mestska_cast"] != r["mestska_cast"]:
            CHYBY.append(f"{r['id']}: jiná městská část než v osnově")
        index["kapitoly"].append({"id": k["id"] if k else r["id"], "poradi": poradi(r["id"]), "mestska_cast": r["mestska_cast"], "nazev": k["nazev"] if k else r["nazev"],
                                  "tema": k["tema"] if k else r["tema"], "blok": r["blok"], "popis": k["popis"] if k else r["popis"],
                                  "soubor": f"kapitoly/{k['id']}.json" if k else "", "stav": "hotova" if k else "osnova",
                                  "pocet_misi": len(k["mise"]) if k else 0, "pocet_otazek": len(k["otazky"]) if k else 0})
    if len(osnova["kapitoly"]) != 29 or len({r["mestska_cast"] for r in osnova["kapitoly"]}) != 29:
        CHYBY.append("osnova nemá 29 různých městských částí")
    vystup = {os.path.join(KOREN, "kapitoly", k["id"] + ".json"): k for k in hotove.values()}
    vystup[os.path.join(KOREN, "index.json")] = index
    for cesta, data in vystup.items():
        novy = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
        stary = open(cesta, encoding="utf-8").read() if os.path.exists(cesta) else ""
        if novy != stary:
            zmeny.append(os.path.relpath(cesta, KOREN))
            if not jen:
                open(cesta, "w", encoding="utf-8").write(novy)
    vsech = [o["text"].lower() for k in hotove.values() for o in k["otazky"]]
    print(f"celkem {len(hotove)} kapitol, {len(vsech)} otázek; změněno: {', '.join(zmeny) or 'nic'}")
    for v in VAROVANI:
        print("  pozor:", v)
    for c in CHYBY:
        print("  CHYBA:", c)
    sys.exit(1 if CHYBY or (jen and zmeny) else 0)


if __name__ == "__main__":
    main()
