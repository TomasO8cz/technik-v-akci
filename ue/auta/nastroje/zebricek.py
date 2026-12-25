"""Žebříček nejčastějších modelů osobních aut v Brně z agregované statistiky registru vozidel.

Vstup: CSV "6. rm_zn_typ_dr_kat_RRRR_MM.csv" (UTF-16) z archivu 6-rm_zn_typ_dr_kat_*.zip,
https://md.gov.cz/Statistiky -> Registr silničních vozidel -> Statistika I. pol. 2026 (k 30. 6. 2026).
Web ministerstva blokuje automatické stahování, archiv je potřeba stáhnout prohlížečem.

    python zebricek.py cesta/k/souboru.csv
"""
import collections, csv, json, os, re, sys, unicodedata

BRNO = "3730"          # registrační místo Brno (Magistrát města Brna)
# Modely, jejichž výroba skončila před rokem 1991. V registru jich pořád tisíce jsou,
# ale na silnici je člověk skoro nepotká, proto se do provozu hry neberou.
VETERANI = {"Škoda 105/120", "Škoda 100"}

R=[('SKODA',r'OCTAVIA','Škoda Octavia'),('SKODA',r'FABIA','Škoda Fabia'),('SKODA',r'SUPERB','Škoda Superb'),('SKODA',r'KODIAQ','Škoda Kodiaq'),('SKODA',r'KAROQ','Škoda Karoq'),('SKODA',r'KAMIQ','Škoda Kamiq'),('SKODA',r'SCALA','Škoda Scala'),('SKODA',r'RAPID','Škoda Rapid'),('SKODA',r'YETI','Škoda Yeti'),('SKODA',r'FELICIA','Škoda Felicia'),('SKODA',r'ROOMSTER','Škoda Roomster'),('SKODA',r'CITIGO','Škoda Citigo'),('SKODA',r'\b(105|120|125|130|135|136)\b','Škoda 105/120'),('SKODA',r'\b(100|110)\b','Škoda 100'),
('VW',r'GOLF','Volkswagen Golf'),('VW',r'PASSAT','Volkswagen Passat'),('VW',r'POLO','Volkswagen Polo'),('VW',r'TOURAN','Volkswagen Touran'),('VW',r'TIGUAN','Volkswagen Tiguan'),('VW',r'SHARAN','Volkswagen Sharan'),('VW',r'CADDY','Volkswagen Caddy'),('VW',r'TRANSPORTER|MULTIVAN|CARAVELLE|CALIFORNIA','Volkswagen Transporter'),
('FORD',r'FOCUS','Ford Focus'),('FORD',r'MONDEO','Ford Mondeo'),('FORD',r'FIESTA','Ford Fiesta'),('FORD',r'S-MAX','Ford S-Max'),('FORD',r'GALAXY','Ford Galaxy'),('FORD',r'KUGA','Ford Kuga'),('FORD',r'FUSION','Ford Fusion'),
('HYUNDAI',r'I ?30','Hyundai i30'),('HYUNDAI',r'I ?20','Hyundai i20'),('HYUNDAI',r'IX ?20','Hyundai ix20'),('HYUNDAI',r'TUCSON','Hyundai Tucson'),
('KIA',r'CEE.{0,2}D','Kia Ceed'),('KIA',r'SPORTAGE','Kia Sportage'),('KIA',r'RIO','Kia Rio'),
('RENAULT',r'SCENIC','Renault Scénic'),('RENAULT',r'MEGANE','Renault Mégane'),('RENAULT',r'CLIO','Renault Clio'),('RENAULT',r'THALIA','Renault Thalia'),('RENAULT',r'LAGUNA','Renault Laguna'),('RENAULT',r'KANGOO','Renault Kangoo'),
('TOYOTA',r'YARIS','Toyota Yaris'),('TOYOTA',r'COROLLA','Toyota Corolla'),('TOYOTA',r'AURIS','Toyota Auris'),('TOYOTA',r'RAV','Toyota RAV4'),
('OPEL',r'ASTRA','Opel Astra'),('OPEL',r'CORSA','Opel Corsa'),('OPEL',r'ZAFIRA','Opel Zafira'),('OPEL',r'VECTRA','Opel Vectra'),('OPEL',r'MERIVA','Opel Meriva'),('OPEL',r'INSIGNIA','Opel Insignia'),
('PEUGEOT',r'\b206','Peugeot 206'),('PEUGEOT',r'\b207','Peugeot 207'),('PEUGEOT',r'\b208','Peugeot 208'),('PEUGEOT',r'\b307','Peugeot 307'),('PEUGEOT',r'\b308','Peugeot 308'),('PEUGEOT',r'PARTNER','Peugeot Partner'),('PEUGEOT',r'3008','Peugeot 3008'),
('CITROEN',r'BERLINGO','Citroën Berlingo'),('CITROEN',r'\bC3\b','Citroën C3'),('CITROEN',r'\bC4\b','Citroën C4'),('CITROEN',r'\bC5\b','Citroën C5'),
('DACIA',r'DUSTER','Dacia Duster'),('DACIA',r'SANDERO','Dacia Sandero'),('DACIA',r'LOGAN','Dacia Logan'),('DACIA',r'DOKKER','Dacia Dokker'),
('AUDI',r'\bA3\b','Audi A3'),('AUDI',r'\bA4\b','Audi A4'),('AUDI',r'\bA6\b','Audi A6'),('AUDI',r'\bQ5\b','Audi Q5'),('AUDI',r'\bA5\b','Audi A5'),('AUDI',r'\bQ3\b','Audi Q3'),('AUDI',r'\bQ7\b','Audi Q7'),
('BMW',r'^(3\d\d)','BMW řada 3'),('BMW',r'^(5\d\d)','BMW řada 5'),('BMW',r'^(1\d\d)','BMW řada 1'),('BMW',r'X3','BMW X3'),('BMW',r'X5','BMW X5'),('BMW',r'X1','BMW X1'),
('MERCEDES-BENZ',r'^C ?\d{2,3}|^C\b|C-KLASSE|C ?TRIDA','Mercedes-Benz třída C'),('MERCEDES-BENZ',r'^E ?\d{2,3}|^E\b','Mercedes-Benz třída E'),('MERCEDES-BENZ',r'VITO|VIANO|V ?\d{3}|^V\b','Mercedes-Benz Vito/V'),('MERCEDES-BENZ',r'^GLC','Mercedes-Benz GLC'),
('FIAT',r'PUNTO','Fiat Punto'),('FIAT',r'DUCATO','Fiat Ducato'),('VOLVO',r'V70|XC70','Volvo V70'),('VOLVO',r'XC60','Volvo XC60'),('VOLVO',r'XC90','Volvo XC90'),('VOLVO',r'V40|S40|V50','Volvo S40/V50'),
('MAZDA',r'^6\b','Mazda 6'),('MAZDA',r'^3\b','Mazda 3'),('MAZDA',r'CX-5','Mazda CX-5'),('SEAT',r'LEON','Seat Leon'),('SEAT',r'IBIZA','Seat Ibiza'),('SEAT',r'ALHAMBRA','Seat Alhambra'),('HONDA',r'CIVIC','Honda Civic'),('HONDA',r'CR-V','Honda CR-V'),('NISSAN',r'QASHQAI','Nissan Qashqai'),('SUZUKI',r'SWIFT','Suzuki Swift'),('SUZUKI',r'VITARA','Suzuki Vitara')]


def plain(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().upper()


def model(znacka, typ):
    z, t = plain(znacka), plain(typ)
    for p in (z, "VOLKSWAGEN", "MERCEDES-BENZ", "MERCEDES", "SKODA"):
        if t.startswith(p + " "):
            t = t[len(p) + 1:]
    t = t.strip()
    for b, rx, n in R:
        if b == z and re.search(rx, t):
            return n
    return None


def nacti(cesta):
    with open(cesta, encoding="utf-16") as f:
        r = csv.reader(f, delimiter="|")
        h = next(r)
        if len(h) == 1:
            h = h[0].split("|")
        for row in r:
            if len(row) == 1:
                row = row[0].split("|")
            if len(row) == len(h):
                yield dict(zip(h, row))


def main():
    brno, cr = collections.Counter(), collections.Counter()
    brno_celkem = cr_celkem = 0
    mista = None
    for x in nacti(sys.argv[1]):
        if x["kat"] not in ("M1", "M1G"):      # osobní auta včetně terénních
            continue
        mista = mista or [k for k in x if k not in ("typ", "znacka", "druh", "kat", "0")]
        b = int(x[BRNO])
        c = sum(int(x[k]) for k in mista)
        brno_celkem += b
        cr_celkem += c
        m = model(x["znacka"], x["typ"])
        if m:
            brno[m] += b
            cr[m] += c
    top = [(m, n) for m, n in brno.most_common() if m not in VETERANI][:20]
    poradi_cr = [m for m, _ in cr.most_common() if m not in VETERANI]
    out = dict(
        zdroj="Ministerstvo dopravy ČR, statistika registru silničních vozidel k 30. 6. 2026, kategorie M1 a M1G",
        oblast="registrační místo Brno",
        aut_celkem_brno=brno_celkem,
        aut_celkem_cr=cr_celkem,
        vyrazene_veterany={m: brno[m] for m in sorted(VETERANI)},
        modely=[dict(poradi=i, model=m, pocet_brno=n, pocet_cr=cr[m], poradi_cr=poradi_cr.index(m) + 1)
                for i, (m, n) in enumerate(top, 1)],
    )
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "zebricek.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    for m in out["modely"]:
        print(f'{m["poradi"]:2d} {m["model"]:24} {m["pocet_brno"]:6d}  (ČR {m["poradi_cr"]}.)')


if __name__ == "__main__":
    main()
