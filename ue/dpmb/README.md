# DPMB pro hru (Unreal Engine)

Skutečné linky, zastávky, trasy a jízdní řády brněnské MHD ve formátu z [`ue/KONTRAKT.md`](../KONTRAKT.md).

| Soubor | Co v něm je |
|---|---|
| `dpmb.json` | 71 linek (11 tramvajových, 14 trolejbusových, 46 autobusových), 1404 zastávek, 523 tras, jízdy pro všední den, sobotu a neděli |
| `mestske_casti.json` | 29 městských částí (polygony v UE cm) a linky, které jimi jedou – pro kapitoly |
| `build_dpmb.py` | stáhne data a oba soubory vyrobí |
| `check_dpmb.py` | hlídá, aby trasy nevedly skrz budovy |

```bash
python build_dpmb.py              # stáhne do .cache/ (asi 80 MB) a sestaví, asi 3 minuty
python build_dpmb.py --refresh    # s čerstvými daty
python build_dpmb.py --validate   # navíc zapíše kontrola.json
```

Stačí Python 3.9+ bez dalších knihoven.

## Formát

Přesně podle kontraktu: souřadnice S-JTSK v UE cm (`X = (E+598000)·100`, `Y = -(N+1160000)·100`),
`cas` v sekundách od startu jízdy, `vzdalenost` v cm po trase, `jizdy` jako `[vzor, start_s]` seřazené podle startu.

Navíc (loader to může ignorovat):

| Pole | Význam |
|---|---|
| `dny` | data, podle kterých se vybral všední den, sobota a neděle |
| `zastavky[].mc` | městská část, `null` za hranicí Brna |
| `linky[].nocni` | noční linka |
| `trasy[].skryte` | úseky `[od_cm, do_cm]` v tunelu (teď jen E56), vozidlo tam schovat |

## Co musí udělat hra

- **Trasa je osa ulice nebo trati**, oba směry po stejné čáře. Vozidlo posunout doprava po směru jízdy:
  autobus a trolejbus asi 175 cm, tramvaj asi 160 cm.
- **Výška** v datech není. Dopočítat paprskem na terén; na mostech a v podjezdech paprsek omezit, aby netrefil horní úroveň.
- **Silnice ve hře jsou z OpenStreetMap, trasy z dat města**, takže se mohou o pár metrů lišit.
- Jízdní řád má celé minuty; zastávky se stejnou minutou jsou rozpočítané podle vzdálenosti.
- Zdroj dat musí být ve hře vidět (viz Licence).

## Jak trasy vznikají

Jízdní řád GTFS neobsahuje tvary tras (`shapes.txt` chybí). Skript proto pro každou variantu linky hledá cestu
mezi sousedními zastávkami: nejraději po trase té linky z dat města, jinak po trase jiné linky, po ulici
a jako poslední možnost po celkové síti IDS JMK. Tramvaje jedou jen po kolejových trasách.

## Známé nedostatky

Stav z dat stažených 24. 12. 2026:

- **4 úseky vzdušnou čarou**, všechny na lince 48 v obci Prace, mimo Brno.
- **Průchod obrysem budovy** na 18 místech, dohromady 2,2 km ze 5485 km všech variant tras.
  Nejdelší jsou tunely E56. Kratší místa (do 55 m) jsou hlavně u linek 73 a 75 na Černovické terase,
  64 u Zvonařky, 69 u univerzitního kampusu a š86 u nádraží. Geometrie tam pochází z dat města.
- **4 nápadné zajížďky**: linka 41 u OC Kaskády a linka 78 v Modřicích (tam mimo Brno), v datech tam nejspíš chybí spojka.
- Několik zastávek leží dál od trasy (nejvíc 121 m, OC Kaskády).
- Jen typický všední den, sobota a neděle; historická tramvaj H4 v nich nejede. Výluky a svátky se neřeší.
- Na telefonu ani ve hře v Unrealu to zatím nikdo nezkoušel.

## Licence a uvedení zdroje

Text do hry:

> Jízdní řády: KORDIS JMK (CC BY 4.0). Trasy linek, ulice a městské části:
> statutární město Brno, data.brno.cz (CC BY-SA a CC BY 4.0). Upraveno.

| Zdroj | Licence uvedená u zdroje |
|---|---|
| [GTFS IDS JMK](https://data.brno.cz/datasets/379d2e9a7907460c8ca7fda1f3e84328/about) (KORDIS) | CC BY 4.0 |
| `transit_routes` (trasy linek) | CC BY-SA, bez čísla verze |
| uliční síť, městské části, úseková síť MHD, síť IDS JMK, obrysy budov | CC BY |

Protože trasy vycházejí z vrstvy s podmínkou „zachovejte licenci“ (SA), jsou `dpmb.json` a `mestske_casti.json`
pod **CC BY-SA 4.0**. Vrstva uliční úseky (CC BY-NC, jen nekomerčně) se nepoužívá.
