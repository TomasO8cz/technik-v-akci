#!/usr/bin/env python3
"""Kontrola otázek naslepo: vypíše otázky bez správných odpovědí a pak porovná odpovědi řešitele s klíčem.

    python3 naslepo.py vypis 02 05 slozka/     # otázky kapitol 02 až 05 do slozka/otazky-02.txt …
    python3 naslepo.py vypis 02 05 slozka/ vyklad   # to samé i s kartami výkladu, které hráč před otázkou uvidí
    python3 naslepo.py porovnej slozka/        # přečte slozka/odpovedi-02.txt … (řádky „02-a01 B“) a vypíše neshody

S výkladem píše řešitel za písmeno ještě „ano“, „zcasti“ nebo „ne“ podle toho, jestli odpověď plyne z karet,
a za svislítko důvod: „02-a01 B zcasti | na kartě chybí, co je RJ45“. Porovnání vypíše všechno, co není „ano“.

Pořadí možností se míchá podle čísla otázky, takže je pokaždé stejné a řešitel ho nezná.
"""
import glob, json, os, random, re, sys

KOREN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def nacti():
    for c in sorted(glob.glob(os.path.join(KOREN, "kapitoly", "*.json"))):
        yield os.path.basename(c)[:2], json.load(open(c, encoding="utf-8"))


def zamichej(q):
    poradi = list(range(4))
    random.Random("naslepo-" + q["id"]).shuffle(poradi)
    return poradi


def vypis(od, do, slozka, vyklad=None):
    os.makedirs(slozka, exist_ok=True)
    for cis, k in nacti():
        if not od <= cis <= do:
            continue
        radky = [f"# Kapitola {cis}: {k['tema']}", ""]
        if vyklad:
            radky += ["## Karty výkladu", ""]
            for x in k["vyklad"]:
                radky.append(f"{x['id']} {x['nazev']}: {x['text']}" + (f" Příklad: {x['priklad']}" if x.get("priklad") else ""))
            radky += ["", "## Otázky", ""]
        for q in k["otazky"]:
            radky.append(f"{q['id']}  [{q['tema']}] {q['text']}" + (f"  (hráč viděl karty {', '.join(q['vyklad'])})" if vyklad else ""))
            radky += [f"   {'ABCD'[i]}) {q['moznosti'][p]}" for i, p in enumerate(zamichej(q))]
            radky.append("")
        open(os.path.join(slozka, f"otazky-{cis}.txt"), "w", encoding="utf-8").write("\n".join(radky))


def porovnej(slozka):
    spravne = celkem = 0
    for cis, k in nacti():
        c = os.path.join(slozka, f"odpovedi-{cis}.txt")
        if not os.path.exists(c):
            continue
        text = open(c, encoding="utf-8").read()
        odp = dict(re.findall(r"^\s*(\S+)\s+([A-D?])\b", text, re.M))
        for i, jak, duvod in re.findall(r"^\s*(\S+)\s+[A-D?]\s+(zcasti|ne)\b\s*\|?\s*(.*)$", text, re.M):
            print(f"{i}: z karet plyne {jak}: {duvod}")
        for q in k["otazky"]:
            celkem += 1
            o = odp.get(q["id"])
            klic = "ABCD"[zamichej(q).index(q["spravna"])]
            if o == klic:
                spravne += 1
            else:
                vybral = q["moznosti"][zamichej(q)["ABCD".index(o)]] if o in tuple("ABCD") else "bez odpovědi"
                print(f"{q['id']}: {q['text']}\n   klíč: {q['moznosti'][q['spravna']]}\n   řešitel: {vybral}")
    print(f"shoda {spravne} z {celkem}")


if __name__ == "__main__":
    if sys.argv[1:2] == ["vypis"]:
        vypis(*sys.argv[2:6])
    elif sys.argv[1:2] == ["porovnej"]:
        porovnej(sys.argv[2])
    else:
        sys.exit(__doc__)
