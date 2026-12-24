# Zastávky MHD

Kde v Brně zastávky opravdu stojí, jak vypadají a čím jsou vybavené. Složka obsahuje data pro všech 1404 stanovišť z `ue/dpmb/dpmb.json` a 22 modelů.

![Tramvajové nástupiště složené z modelů](nahledy/nastupiste.jpg)
![Všechny modely](nahledy/modely.jpg)

## Soubory

| Soubor | Obsah |
|---|---|
| `zastavky.geojson` | 1404 bodů, jeden na stanoviště (označník), v pořadí `zastavky[]` z dpmb.json |
| `nastupiste.geojson` | 1382 nástupišť: hrana (`LineString`) a plocha (`Polygon`) |
| `mobiliar.geojson` | 5625 kusů: označníky, přístřešky, lavičky, koše, panely, automaty, zábradlí |
| `katalog.json`, `materialy.json`, `modely/` | modely FBX, místa pro nápisy, materiály |
| `rucne.json` | ruční opravy se zdrojem, klíč je `stop_id` z GTFS |

## Souřadnice a natočení

- GeoJSON je v S-JTSK (EPSG:5514). Do Unrealu `X = (E + 598000) * 100`, `Y = -(N + 1160000) * 100`.
- Body jsou jen 2D. Výšku bere hra z terénu. Co stojí na nástupišti, leží o `vyska_m` výš než vozovka.
- Model má počátek na zemi, **+X k vozovce, +Y ve směru jízdy**. `yaw_ue` je natočení osy +X v Unrealu ve stupních.
- `smer_ue` u stanoviště je směr jízdy (yaw), `celo_vozidla` je bod [E, N], kam má vozidlo dojet čelem.

## Vlastnosti

**zastavky**: `zastavka` (index v dpmb.json), `stop_id`, `nazev`, `mc`, `druhy`, `linky`, `odjezdu_vsedni`, `typ` (`chodnik`, `ostruvek`, `z_vozovky` = nastupuje se přes jízdní pruh), `smer_ue`, `celo_vozidla`, `pristresek`, `osm`, `odhad`.

**nastupiste**: `prvek` (`hrana` nebo `plocha`), `zastavky` (indexy, které nástupiště sdílejí), `vyska_m` (0,20 tramvaj, 0,16 autobus), u hrany `delka_m` a `varovny_pas`, u plochy `sirka_m` a `povrch`.

**mobiliar**: `model` (id v katalog.json), `zastavka`, `yaw_ue`, `zdroj` (`osm`, `brno`, `rucne`, `odhad`), `odhad`.

## Skládání v Unrealu

1. FBX importovat stejně jako vozy (`Tools/import_vehicles.py`: spojit sítě, převzít normály, materiály podle jména slotu z `materialy.json`).
2. `sklo_ciry` potřebuje průhledný materiál (`pruhlednost` 0,22), `reklama` svítí.
3. Body z `mobiliar.geojson` rozmístit jako instance, nejlépe HISM po modelech.
4. Hrana: podél `LineString` klást po metru `hrana_tram` (výška 0,20 m) nebo `hrana_bus` (0,16 m). Linie vede ve směru jízdy, +Y modelu po ní, +X k vozovce (vlevo od směru linie), počátek na úrovni vozovky.
5. Kde je `varovny_pas`, položit na stejná místa `varovny_pas` o `vyska_m` výš.
6. Plochu nástupiště vytáhnout z `Polygon` do výšky `vyska_m`.
7. Nápisy (`texty` v katalogu) píše hra: `klic` je `nazev`, `linky`, `nazev_pristresek`, `odjezdy` nebo `automat`; `x`, `y`, `z` je střed v cm v souřadnicích modelu, `nx`, `ny` normála, `sirka` a `vyska` největší rozměr.

## Jak jsou data přesná

- Označník: 1133 z 1404 má v OpenStreetMap vlastní uzel, u ostatních je poloha podle jízdního řádu a osy koleje nebo silnice (`odhad: poloha`).
- Přístřešek: 694 stanovišť ho má. Z 689 přístřešků je 681 z polohy v OSM, 6 odhad, 2 ruční.
- Nástupiště: skutečný obrys z OSM má 330. Jinde je šířka (1275 hran) a délka (1058 hran) odhad.
- Výšky hran jsou všude odhad.
- Typ přístřešku: v Brně-středu a Žabovřeskách nový antracitový (`mestsky`), jinde `dpmb`. Rozdělení podle městských částí je odhad, fotky jednotlivých zastávek nemáme. Zelené střechy jsou podle článku v `rucne.json`.
- Na leteckých snímcích zkontrolované jen vzorky (Slatina, Hlavní nádraží, Česká, Mendlovo náměstí a další).
- Známá chyba: u stanoviště 896 (Osová, autobus) zasahuje hrana do tramvajové koleje.
- Tvary vozovek a chodníků v mapě se mohou od těchto hran o kousek lišit, protože vznikají z jiných vrstev.

## Znovu sestavit

```
python stahni.py              # zdroje do .cache/ (--refresh stáhne znovu)
python sestav.py              # tři GeoJSON
python zkontroluj.py          # kontrola dat a modelů
pip install "bpy==5.1.0" "numpy<2" scipy shapely matplotlib pillow
python nastroje/modely.py --nahled
python nastroje/nahled_orto.py out.jpg 263 556   # zastávky na leteckém snímku
```

## Zdroje a licence

Data zastávek jsou pod **ODbL 1.0**. Hra má v titulcích uvést:

- © přispěvatelé OpenStreetMap (ODbL)
- KORDIS JMK, GTFS (CC BY 4.0)
- statutární město Brno, data.brno.cz (CC BY 4.0)
- ČÚZK, ortofoto (CC BY 4.0), jen pro kontrolu

Modely jsou vlastní, podle veřejných fotografií zastávek. Fotky v repu nejsou a loga DPMB modely nemají. Google Street View ani Mapy.com použité nejsou.
