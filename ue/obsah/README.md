# Učivo do hry (29 kapitol = 29 městských částí)

Jedna městská část = jedna kapitola = jedno téma 3. ročníku elektro oborů. Přehled všech 29 je v `osnova.yaml`,
pořadí v `poradi.yaml`.

| Složka | Co v ní je |
|---|---|
| `zdroj/NN-*.yaml` | příběh, mise, otázky a možnosti, **tady se píše a opravuje** |
| `vyklad/NN-*.yaml` | výklad před otázkami a vysvětlení po odpovědi, **tady se píše a opravuje**, pravidla v `vyklad/POKYNY.md` |
| `vyklad/minihry.yaml` | totéž pro minihry |
| `poradi.yaml` | pořadí kapitol ve hře |
| `mista.yaml` | u které budovy, zastávky nebo cesty mise začíná, **místa se mění tady** |
| `mista.json`, `mista_okoli.json` | přesné body misí a výřez města kolem nich pro kontrolu, vyrábí `mista.py` |
| `doprava.json` | městská část, zastávka a spojení MHD ke každé misi, vyrábí `doprava.py` |
| `kapitoly/NN-*.json`, `index.json`, `minihry.json` | data pro hru, vyrábí je skript, ručně neupravovat |
| `dabing_vyklad.json` | karty výkladu k namluvení v pořadí, v jakém je hráč potká |
| `zapisnik/NN-*.json`, `.pdf`, `.docx`, `index.json` | studijní zápis ke každé kapitole, vyrábí `zapisnik.py`; ručně se píše jen `doplnky.yaml` |
| `nastroje/` | skripty |

## Pořadí kapitol

Kapitoly jdou zhruba tak, jak se elektro postupně učí:

1. **Základy elektrotechniky** (1 až 8): Ohmův zákon, bezpečnost práce, Kirchhoffovy zákony, kondenzátory, akumulátory, indukce, střídavý proud, tři fáze
2. **Elektronika a řízení** (9 až 13): měření, diody a zdroje, tranzistory, číslicová technika, mikrokontroléry
3. **Počítačové sítě** (14 až 17): topologie, kabeláž, IP adresy, Wi-Fi a bezpečnost. Jsou po číslicové technice, protože adresy a masky potřebují dvojkovou soustavu.
4. **Instalace a ochrany** (18 až 22) a **stroje a energetika** (23 až 28)
5. **Velké finále** (29)

**Číslo na začátku id není pořadí.** `06-zidenice` je první kapitola, `01-slatina` čtrnáctá. Id kapitol, misí a otázek se nemění,
aby seděly uložené postupy, namluvené repliky a data hry. Platí jen pole `poradi` (v `index.json` i v kapitole), `index.json` je podle něj seřazený.

Kapitola Slatina se hraje jako vzpomínka na to, jak se k firmě dostal Viktor. Namluvené repliky zůstaly beze změny,
nové jsou jen tři nenamluvené repliky na začátku úvodu a tři na konci.

## Místa misí

**Každá mise začíná na místě pro pěší:** na chodníku, dlažbě, nástupišti nebo pěší cestě u své budovy, nikdy ve vozovce, na kolejích ani uvnitř domu.
Místo se nepíše ručně. V `mista.yaml` je budova (číslo z OpenStreetMap), případně zastávka, a `mista.py` k ní najde nejbližší vhodný bod:

- aspoň 0,6 m od vozovky (a polních cest), 1,2 m od kolejí a 1,3 m od budov, mimo parkoviště, vodu, keře a schody
- budovy se berou z OpenStreetMap i z 3D modelu města, který vykresluje hra v Unrealu
- nejkratší cesta k budově bez přecházení silnice
- mise u zastávky stojí na skutečném nástupišti z `ue/zastavky`

`sestav.py` pak při každém sestavení ověří všech 120 misí proti uloženému okolí (`mista_okoli.json`) a špatné místo odmítne.
Místa byla zkontrolována i na leteckých snímcích ČÚZK. Neověřilo se tak jen obchodní centrum v Ivanovicích (27), na snímku ještě nestojí.
Devět misí je v terénu, kde žádný chodník není: u pily v Ořešíně a solárního parku v Tuřanech se stojí na kraji účelové cesty (`povrch` je `kraj_cesty`), v kempu u přehrady na jeho ploše.

**Pro hry:** bod je hotový, neposouvat ho ke středu ulice ani na nejbližší silnici. Od zdi je aspoň 1,3 m, od vozovky aspoň 0,6 m.

Mise nemusí být ve své městské části. Mimo ni vede 16 misí ve 13 kapitolách, třeba hlavní nádraží, náměstí Svobody, Špilberk,
technické muzeum nebo točna trolejbusů v Kohoutovicích. `sestav.py` doplní ke každému místu:

| Pole v `misto` | Význam |
|---|---|
| `ulice`, `lat`, `lon` | přesné místo, kde mise začíná (WGS 84, do S-JTSK převádět jako ostatní mapu) |
| `povrch` | na čem hráč stojí: `chodnik`, `dlazba`, `nastupiste`, `kraj_cesty`… |
| `mestska_cast` | kde mise doopravdy je |
| `zastavka` | nejbližší zastávka: `nazev`, `metru` pěšky, denní `linky` |
| `cesta` | orientační spojení z předchozí mise: `minut` a `useky` (`linka`, `typ`, `z`, `do`, `minut`). Chybí u první mise, u míst do 1 km a tam, kam je rychlejší dojít nebo dojet autem. |

Zdroj míst: © přispěvatelé OpenStreetMap (ODbL), statutární město Brno, data.brno.cz (chodníky CC BY-SA 4.0, zeleň a technické prvky CC BY 4.0). Soubory `mista*.json` jsou odvozená data.
Zdroj dat o dopravě: KORDIS JMK (CC BY 4.0) a statutární město Brno, data.brno.cz (CC BY-SA, CC BY 4.0), odvozená data jsou pod CC BY-SA 4.0.

## Výklad před otázkou a vysvětlení po ní

**Hra nesmí položit otázku, kterou hráči předem nevysvětlila. Po špatné odpovědi důkladně řekne, co je správně a proč.**
Data to mají u každé z 925 otázek:

```json
"vyklad": [
  { "id": "06-va2", "tema": "…", "nazev": "Ohmův zákon", "kdo": "marta", "text": "…", "priklad": "…" }
],
"otazky": [
  { "id": "06-a01", "text": "…", "moznosti": ["…", "…", "…", "…"], "spravna": 0,
    "vyklad": ["06-va2", "06-va3"],
    "vysvetleni": "…",
    "postup": ["…", "…", "…"],
    "omyly": ["", "…", "…", "…"] }
]
```

| Pole | Význam |
|---|---|
| kapitola `vyklad` | karty výkladu. `priklad` je nepovinný a čte se jen očima. |
| otázka `vyklad` | id karet (1 až 3), které hráč musí vidět před otázkou. Karta může patřit k jinému tématu, hledat v celé kapitole. |
| `vysvetleni` | správná odpověď a proč platí |
| `postup` | kroky výpočtu, jen u početních a některých dalších otázek |
| `omyly` | proč neplatí jednotlivé možnosti, stejné pořadí jako `moznosti`, u správné je prázdný text. Při míchání možností míchat spolu s nimi. |

Jak to má hra ukázat:

1. Těsně před otázkou ukáže ty karty z `vyklad`, které hráč ještě neviděl, jako rozhovor s Martou. Přečtené karty si pamatuje v uloženém postupu.
2. Před zkouškou nebo opakováním nejdřív ukáže všechny neviděné karty k otázkám, které v ní budou.
3. Po špatné odpovědi ukáže zvolenou možnost s textem z `omyly`, správnou možnost, `vysvetleni`, očíslovaný `postup` a tlačítko, které znovu otevře karty. Hráč pokračuje sám tlačítkem, nic nemizí samo.
4. Po správné odpovědi stačí `vysvetleni`.
5. Přečtené karty zůstanou v zápisníku.
6. Texty jsou delší než dřív, okno se musí umět posouvat.

`minihry.json` má stejné karty a texty k chybám pro minihry: `pravidla`, `multimetr`, `vodice` a `soucastky` mají `karta` a `chyby` (klíč je hodnota, kterou hráč spletl), `topologie` má `karta` a `chyba` pro každý z pěti tvarů.

Klíč nahrávky je id karty. Namlouvá se jen `text`, ne příklad ani vysvětlení po odpovědi. Kde nahrávka chybí, hra ukáže jen text.

`sestav.py` hlídá, že každá otázka má kartu, vysvětlení, rozbor všech tří omylů a u výpočtů postup, který končí správným výsledkem.

## Zápisník jako materiál k výuce

Ke každé kapitole je v `zapisnik/` hotový studijní zápis, který dává smysl i bez hry. PDF, Word (většinou 8 stran A4, s obrázkem ke každému tématu) a JSON mají stejný obsah, jen řešení otázek k opakování je pouze v JSON. Strany se nečíslují.
Zápis neobsahuje příběh ani odkazy na zdroje, ty zůstávají v `kapitoly/`.

| Pole v `zapisnik/NN-*.json` | Obsah |
|---|---|
| `id`, `poradi`, `nazev`, `mestska_cast`, `cile` | nadpis a co hráč po kapitole umí |
| `temata[]` | `nazev`, `obrazek` (`soubor` v `obrazky/`, `popisek`, `vyska` při šířce 16) a `vyklad[]` (`id` karty, `nazev`, `text`, nepovinný `priklad`) |
| `vzorce[]` | `nazev`, `vzorec`, `veliciny[]` (`znacka`, `nazev`, `jednotka`) |
| `priklady[]` | `zadani`, `postup[]`, `vysledek`, `vysvetleni` |
| `bezpecnost[]`, `shrnuti[]` | krátké body |
| `otazky[]` | `text`, `moznosti[4]` už zamíchané, `spravna` (index), `vysvetleni` |
| `pdf`, `docx` | názvy hotových souborů ve stejné složce |

Co má udělat hra:

1. Zápisník ukáže kapitoly podle `index.json` a obsah v pořadí tabulky. Jediná značka je `<b>`, `X_L` znamená X s dolním indexem L.
2. Během kapitoly jsou vidět jen karty, které už hráč četl. Po dokončení kapitoly celý zápis.
3. Po dokončení kapitoly nabídne tlačítka „Uložit PDF“ a „Uložit Word“. Hra jen zkopíruje nebo stáhne hotový soubor, nic negeneruje.
4. HTML hra má PDF a DOCX stahovat až po kliknutí, ne při načítání.
5. Řešení otázek v zápisníku ani v exportu neukazovat, v datech zůstává pro učitele (`spravna`, `vysvetleni`). Vysvětlení po odpovědi ve hře tím dotčené není. Odkazy na zdroje v zápisníku neukazovat.

Po změně učiva pustit `sestav.py` a potom `zapisnik.py`. Obrázky jsou vlastní schémata a grafy z `nastroje/obrazky*.py` (potřebují matplotlib), `zapisnik.py` je kreslí sám.

## Stav kapitol

Stav k 25. 12. 2026: všech 29 kapitol, 120 misí, 925 otázek s výkladem a vysvětlením.

| Id kapitol | Výpočty (skript) | Otázky naslepo (24. 12.) | Otázky naslepo jen podle karet (25. 12.) | Odborná korektura |
|---|---|---|---|---|
| 01 Slatina (z webové hry v2, opravená) | ano | 67 z 67 | 66 z 67 | ano, připomínky zapracované |
| 02 až 10 | ano | 270 z 270 | 270 z 270 | ano, připomínky zapracované |
| 11 až 14 | ano | 120 ze 120 | 120 ze 120 | ano, připomínky zapracované |
| 15 až 18 | ano | 120 ze 120 | 120 ze 120 | ano, připomínky zapracované |
| 19 až 22 | ano | 119 ze 120 | 120 ze 120 | ano, připomínky zapracované |
| 23 až 26 | ano | 119 ze 120 | 120 ze 120 | ano, připomínky zapracované |
| 27 až 29 | ano | 108 ze 108 | 108 ze 108 | ano, připomínky zapracované |

„Otázky naslepo“: nezávislá kontrola odpověděla na všechny otázky bez klíče a výsledek se porovnal s klíčem.
Podruhé měla k ruce karty výkladu a u každé otázky posoudila, jestli odpověď plyne z karet i pro toho, kdo o tématu nikdy neslyšel.
U čtyř otázek (14-a06, 15-b05, 20-c10, 24-a05) karta nestačila úplně, doplnila se. U 01-h06 se řešitel spletl a karta se upřesnila.
Kapitola 14 se podle karet řešila dvakrát, první řešitel měl 9 chyb i v příkladech přímo podle karty, druhý žádnou.
Neshody z 24. 12. se prověřily: u 20-b03 se přeformulovala matoucí možnost, u 23-c03 se spletl řešitel (desetkrát vyšší napětí znamená stokrát menší ztráty).

Co kontroly nepokrývají:

- Po kontrolách se část možností, otázek, rozhovorů a karet přeformulovala, nové znění už podruhé naslepo neprošlo (kromě pěti otázek výše).
- Kontroly i korekturu dělala AI podle zdrojů uvedených u kapitol. Placené normy ČSN nebyly k dispozici v plném znění.
- Namluvené rozhovory kapitoly Slatina jsou společné s webovou hrou a mají pár známých nepřesností. Oprava znamená nahrát hlasy znovu.
- V kapitolách 02, 04, 15 a 18 je správná odpověď častěji nejdelší, než by odpovídalo náhodě.
- Barvy nemocničních zásuvek v kapitole 28 vycházejí ze starší normy ČSN 33 2140.

Před použitím ve výuce má texty přečíst učitel elektro předmětů. O vhodnosti pro výuku rozhoduje škola.

## Skripty

```
python3 ue/obsah/nastroje/sestav.py               # zdroj -> JSON a všechny kontroly
python3 ue/obsah/nastroje/sestav.py --kontrola    # jen kontrola, nic nezapíše
python3 ue/obsah/nastroje/zapisnik.py             # studijní zápisy: JSON, PDF, Word (po sestav.py)
python3 ue/obsah/nastroje/sestav.py --jen 06      # vypíše nálezy jedné kapitoly
node ue/obsah/nastroje/prevod_slatina.mjs        # znovu převede Slatinu z webové hry, potom spusť sestav.py
python3 ue/obsah/nastroje/mista.py               # po změně mista.yaml: najde body na chodníku (potřebuje podklady mapy, viz začátek skriptu)
python3 ue/obsah/nastroje/doprava.py             # po změně míst misí: zastávky a spojení z ue/dpmb, potom spusť sestav.py
python3 ue/obsah/nastroje/naslepo.py vypis 11 14 SLOZKA   # otázky bez klíče
python3 ue/obsah/nastroje/naslepo.py vypis 11 14 SLOZKA vyklad   # otázky bez klíče i s kartami výkladu
python3 ue/obsah/nastroje/naslepo.py porovnej SLOZKA      # porovná odpovedi-NN.txt s klíčem a vypíše, kde karty nestačily
```

Po změně místa jde pořadí `mista.py`, `sestav.py`, `doprava.py`, `sestav.py`.

## Poznámky pro hru

- `spravna` je vždy 0, možnosti míchá hra.
- Jediná značka v textech je `<b>…</b>`.
- `cas` u otázky je doporučený počet sekund.
- `kroky[].tema` prázdné znamená kterékoli téma z `mise.temata`.
- `id` kapitol, misí a otázek se nemění, texty se mohou po korektuře upravit.
- Úvod kapitoly Slatina zmiňuje klávesu N, minimapu a modré příručky z webové hry.

## Pravidla pro texty

- Normy se uvádějí bez čísla edice, otázky se neptají na limity, které se často mění.
- Firmy a postavy jsou smyšlené, ulice skutečné.
- Špatné možnosti jsou uvěřitelné omyly podobné délky jako správná odpověď.
- Oslovení hráče je bez rodu.
- Omyl, který v rozhovoru řekne Viktor, musí někdo hned opravit.
