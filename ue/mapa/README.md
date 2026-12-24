# Podklady mapy: ulice, zeleň, mobiliář, budovy a okolí

Doplňuje `Tools/download_data.py` a `Tools/build_map.py` o věci, které v mapě chyběly. Skripty všechno stáhnou z otevřených zdrojů a zpracují do `ue/_raw/`; do gitu se data nedávají.

## Spuštění

Stačí knihovny, které projekt už má (`numpy`, `pillow`, `shapely`, `pyproj`, `pyogrio`, `requests`, `mapbox_earcut`), a navíc `scipy` (`pip install scipy`).

```
.venv\Scripts\python.exe -I mapa\stahnout.py                        # celé Brno i okolí (několik GB)
.venv\Scripts\python.exe -I mapa\zpracovat.py                       # vyrobí vrstvy

.venv\Scripts\python.exe -I mapa\stahnout.py --casti Brno-Slatina   # jen ukázka
.venv\Scripts\python.exe -I mapa\zpracovat.py --casti Brno-Slatina
.venv\Scripts\python.exe -I mapa\nahled.py --vyrez -593000 -1163150 220 -- -297_-582   # kontrolní obrázek
```

Souřadnice jsou S-JTSK (EPSG:5514) v metrech, výšky Bpv. Bloky 2 × 2 km mají jméno `{E//2000}_{N//2000}`. Do souřadnic hry: `x = E - E0`, `y = N0 - N` (viz `KONTRAKT.md`).

## Co vznikne

| Složka v `_raw/` | Obsah |
|---|---|
| `povrchy/{blok}.geojson` | plochy, které se nepřekrývají, atribut `typ` (tráva, keře, živý plot, záhon, dlažba, beton, mlat, písek, chodník, vozovka, parkoviště, koleje, schody, voda, …) |
| `povrchy/{blok}.png` | totéž jako rastr 4000 × 4000 (0,5 m), hodnota = pořadí v `povrchy/tridy.json`, řádek 0 je sever |
| `znaceni/{blok}.geojson` | zebry, čáry mezi pruhy a stopčáry jako plošky s výškou |
| `linie/{blok}.geojson` | `obrubnik`, `obrubnik_snizeny`, `prechod`, `plot`, `zed`, `operna_zed`, `zidka`, `hradba`, `protihlukova_stena`, `zivy_plot`, `svodidlo`, `zabradli`, `kolej_tram`, `kolej_zeleznice`, `trolej_tram`, `trolej_trolejbus`, `prevesny_drat`, `most`, `tunel`, `vodni_tok`; body `[E, N, výška]` |
| `stromy/{blok}.geojson` | strom/keř/pařez s `vyska`, `koruna` (průměr), `list`, `druh`, `les` |
| `mobiliar/{blok}.geojson` | lampy s výškou a natočením, trakční stožáry, lavičky, koše, kontejnery s barvou, sušáky, klepadla, stojany na kola, sloupky, závory, hroby, herní prvky, parkovací místa s natočením a další |
| `budovy_info/budovy.json`, `.csv` | podle `RUIAN_IBO`: podlaží, rok, konstrukce, účel, styl, tvar a barva střechy, barva a materiál fasády, obchody v přízemí |
| `dmt_upraveny/{blok}.tif` | stejný formát jako `_raw/dmt`, ale v pruhu kolejí a silnic srovnaný na niveletu, takže šalina nezajede do svahu |
| `parkoviste/parkoviste.geojson`, `P.png` | parkoviště celého Brna pro mapu ve hře: střed, `vjezd`, `nazev`, `druh` (`povrchove`, `parkovaci_dum`, `podzemni`, `p_r`), `mist` (s `mist_odhad`), `pristup`; bez stání u ulic a bez soukromých |
| `obchody/{blok}.geojson`, `obchody.csv` | obchody, restaurace, služby: `typ`, `nazev`, `elektro` (druh prodejny), `otevreno`, `budova` (RUIAN_IBO), bod na fasádě, `uhel` ven do ulice, `sirka` výlohy, `misto` (`fasada`, `uvnitr`, `volne`), `v_centru` |
| `obchody/styly.json`, `textury/` | vlastní návrh výloh a vývěsních štítů podle typu (bez cizích log), název dokreslí hra |
| `vysky/{blok}.geojson` | osy všech kolejí a cest u mostů, tunelů a zahloubených podjezdů s výškou v každém bodě (`osm_id`, `druh`, `most`, `tunel`) |
| `mosty/{blok}.geojson` | mostovky a opěry jako trojúhelníky, linie zábradlí, `volna_vyska` a co vede `pod` mostem |
| `mosty/prehled.csv`, `kontrola.csv` | seznam mostů; místa, kde se silnice a železnice kříží ve stejné výšce a nejsou to přejezdy |
| `mosty3d/{blok}.geojson` | 3D model mostů města (trojúhelníky `[E, N, výška]`) |
| `okoli/` | 6 km za hranicí města: terén 16 m, ortofoto 4 m, lesy, voda, zástavba, domy, silnice (`popis.json` popisuje dlaždice) |

## Mosty a podjezdy

Terén (DMT) je holá země bez mostů, takže kolej položená na terén spadne na mostě do ulice. `mosty.py` (běží i samostatně: `-I mapa\mosty.py --casti Brno-Židenice`, potřebuje `pip install scipy`) spočítá výšky z OSM (`bridge`, `tunnel`), terénu a modelu povrchu a postaví mostovky s opěrami. Kde výškový model pod mostem nechal násep, ulici zahloubí. Kontrolní 3D obrázek udělá `pohled.py`, s `--puvodni` ukáže stav bez mostů.

## Jak to zapojit do `build_map.py`

0. **Mosty** (nejdůležitější): výšku silnic a kolejí brát z `do_hry.Vysky` místo `terrain.at` (podle `id` cesty z OSM; když vrátí `None`, platí terén) a zrušit dosavadní výpočet `deck` (`rail_bridges`, `on_bridges`, `bridge_mesh`): výšky z modelu povrchu sedí i na dlouhých viaduktech a platí i pro silniční mosty a tunely. Trojúhelníky z `do_hry.mosty` přidat do dlaždic jako betonové plochy (s kolizí). Značení a troleje už výšky mostů mají.

1. **Terén**: číst `dmt_upraveny/` místo `dmt/`. Formát i uzly jsou stejné. Kde je `0` (mimo data), hra to už dnes bere jako díru; lepší je vzít hodnotu z `dmt/`.
2. **Povrch**: `povrchy/{blok}.png` použít jako mapu materiálů terénu (tráva, dlažba, asfalt…) a ortofoto jen jako barevný nádech. Pásy silnic z OSM pak nejsou potřeba.
3. **Obrubníky, ploty, zdi**: z linií vytáhnout stěnu výšky `vyska` nad body. Obrubník 0,12 m, u přechodu snížený.
4. **Stromy a mobiliář**: instancované meshe (HISM) s dohledem zhruba 150 m pro drobnosti a 500 m pro stromy a lampy. Kvůli snímkům za sekundu kreslit `sloup`, `hrob`, `susak`, `parkovaci_misto` jen zblízka.
5. **Fasády**: barvu a materiál brát z `budovy.json` podle čísla budovy, které už `build_map.py` čte (`RUIAN_IBO`), a podle `styl` volit rozvržení oken (panelák, činžák, funkcionalismus, rodinný dům, hala…). `prizemi` = výlohy.
6. **Okolí**: hrubá síť terénu s ortofotem za hranicí města, lesy jako koruny nebo zvýšená plocha, domy vytažené na `vyska`.

## Zdroje a licence

Patří do `ZDROJE.md` a do menu „Zdroje a licence“ ve hře.

| Co | Zdroj | Licence |
|---|---|---|
| Plochy zeleně, technické prvky, stromy a keře, lampy, mobiliář, koše, kontejnery, hroby, průzkum budov, DMT, digitální model povrchu, 3D mosty | Statutární město Brno, data.brno.cz | CC BY 4.0, upraveno |
| Chodníky, přechody, úseky placeného stání | data.brno.cz | CC BY-SA 4.0; odvozené vrstvy `povrchy`, `linie`, `znaceni` a `mobiliar` jsou proto pod CC BY-SA 4.0 |
| Registr budov a parcel (RÚIAN), ortofoto, DMR 5G | ČÚZK | CC BY 4.0, upraveno |
| Parkovací domy (obsazenost), průzkum maloobchodu 2021 | data.brno.cz | CC BY, upraveno |
| Obchody, restaurace a parkoviště (`obchody/`, `parkoviste/`) | OpenStreetMap a data.brno.cz | ODbL |
| Silnice, koleje, ploty, voda, okolí | přispěvatelé OpenStreetMap (výřezy BBBike a openstreetmap.fr) | ODbL |

Adresy jednotlivých sad jsou v `zdroje.py`. Data Googlu se nepoužívají. Z hry hrejbrno.cz není převzatý žádný kód ani modely.

## Co je odhad a co chybí

- **Barva a materiál fasády** nejsou v žádných otevřených datech. Jsou odhadnuté podle roku, konstrukce a účelu (pole `odhad`), skutečné jsou jen tam, kde je zná OpenStreetMap.
- **Ploty u zahrad** (`plot` s `odhad: true`) jsou dopočítané z hranic parcel podél ulic.
- **Stromy mimo městskou zeleň** (`zdroj: dmp`) jsou rozpoznané z výškového modelu. Poloha a výška sedí, druh se neví.
- **Koleje a troleje** vycházejí z OSM; výška trolejí je jednotná.
- **Mosty** mají správnou polohu a výšku, tvar je zjednodušený: rovná mostovka, opěry podél spodní ulice a hranaté pilíře po zhruba 25 m. Skutečné tvary má jen část mostů ve 3D modelu města (`mosty3d/`).
- **`mosty/kontrola.csv`** vypisuje křížení ve stejné výšce, kde v OSM chybí most i přejezd (většinou vyšlapané pěšiny přes koleje).
- **Čáry mezi pruhy** jsou podle počtu pruhů v OSM, ne podle skutečného značení. Směrové šipky chybí.
- Zídky a ploty, které nejsou v OSM ani v pasportu zeleně, chybí. Přesnější by byla digitální technická mapa kraje, ta se ale stahuje jen po přihlášení přes NIA.
