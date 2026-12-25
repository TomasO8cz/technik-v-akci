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
| `vozovka/{blok}.npz` | **souvislá plocha** silnic, chodníků, parkovišť a kolejí v ulici jako trojúhelníky (vrcholy, indexy, materiál); obrubníky a lemy jsou její součást. Čte `do_hry.povrch` |
| `chodci/chodci.bin` | souvislá síť pro chodce (chodníky, přechody, schody, pěšiny, krajnice) s výškami; čte `do_hry.chodci`, délky a souvislost v `chodci_prehled.json` |
| `tunely/tunely.npz`, `.json` | tunely (vozovka nebo koleje, stěny, strop, portály, záplaty terénu), trojúhelníky terénu k vynechání (`diry`), světla; čte `do_hry.tunely` |
| `vysky/{blok}.geojson` | osy všech kolejí a cest u mostů, tunelů a zahloubených podjezdů s výškou v každém bodě (`osm_id`, `druh`, `most`, `tunel`) |
| `mosty/{blok}.geojson` | mostovky a opěry jako trojúhelníky, linie zábradlí, `volna_vyska` a co vede `pod` mostem |
| `mosty/prehled.csv`, `kontrola.csv` | seznam mostů; místa, kde se silnice a železnice kříží ve stejné výšce a nejsou to přejezdy |
| `mosty3d/{blok}.geojson` | 3D model mostů města (trojúhelníky `[E, N, výška]`) |
| `okoli/` | 6 km za hranicí města: terén 16 m, ortofoto 4 m, lesy, voda, zástavba, domy, silnice (`popis.json` popisuje dlaždice) |

## Mosty a podjezdy

Terén (DMT) je holá země bez mostů, takže kolej položená na terén spadne na mostě do ulice. `mosty.py` (běží i samostatně: `-I mapa\mosty.py --casti Brno-Židenice`, potřebuje `pip install scipy`) spočítá výšky z OSM (`bridge`, `tunnel`), terénu a modelu povrchu a postaví mostovky s opěrami. Kde výškový model pod mostem nechal násep, ulici zahloubí. Kontrolní 3D obrázek udělá `pohled.py`, s `--puvodni` ukáže stav bez mostů.

## Plynulá jízda

Samostatný pás pro každou cestu, každý s vlastní výškou z terénu, dělá schody, díry a přesahy v křižovatkách a auto se na nich seká. `vozovka.py` proto skládá **jednu plochu**: výšku všech bodů dává jedno hladké pole z vyhlazených profilů cest a kolejí, plocha je rozřezaná stejnou mřížkou 4 m jako terén a terén je 8 cm pod ní. Kontrola projede osy silnic i stopy kol a spočítá díry, skoky a hrboly:

```
.venv\Scripts\python.exe -I mapa\kontrola_povrchu.py -- -298_-581 --ulice "Otakara Ševčíka"
```

## Jak to zapojit do `build_map.py` a do hry

1. **Plocha** (nejdůležitější, proti sekání): všechny trojúhelníky z `do_hry.povrch(RAW / "vozovka")` přidat do dlaždic, viditelné i s kolizí. Vrcholy už jsou v souřadnicích hry a pořadí indexů se nemění (neprohánět `orient_up`). Barvy materiálů jsou v `do_hry.BARVY`. **Zrušit pásy silnic, chodníků a parkovišť po zemi** (smyčka přes silnice v `load_osm`) i **`flatten_roads`**: plocha a `dmt_upraveny` je nahrazují a obojí najednou by se pralo. Na mostech (`bridge`) pásy nechat s výškou z `Vysky`. Obrubníky z `linie/` se nestaví, jsou v ploše.
2. **Koleje**: na zemi brát výšku z plochy (`do_hry.Povrch(RAW / "vozovka").z(x, y)`, i pro `koleje_vysky.json`, po kterém jedou šaliny; mimo ulice z `Vysky`), na mostech a v tunelech z `Vysky`. Kreslit **bez zdvihu** (nejvýš 1 cm) a **bez kolize**, jinak je v každé ulici práh.
3. **Terén**: číst `dmt_upraveny/` místo `dmt/` (stejný formát; `0` = mimo data, vzít z `dmt/`). Trojúhelníky terénu z `tunely.json` → `diry` vynechat: buňka `i = floor(x / 4)`, `j = floor(y / 4)`, `k = 0` pro trojúhelník s `fy > fx` (stejné dělení jako `ATVACity::HeightAt`), jinak `1`.
4. **Tunely**: `plochy, diry, svetla = do_hry.tunely(RAW / "tunely")`; plochy přidat s kolizí (stejně jako bod 1) a rozsvítit světla. Souvislá plocha z bodu 1 je 9 m za každým portálem vyříznutá a vozovku tam tvoří jen podlaha tunelu, takže tunely se musí zapojit zároveň s ní. Ve hře pozor: `HeightAt` v tunelu vrací terén nad hlavou, takže záchrana „propadl pod mapu“ (`P.Z < Z - 250` v `TVAGame.cpp`) musí v tunelu mlčet a kamera za autem nesmí zůstat nad stropem.
5. **Mosty**: výšku brát z `do_hry.Vysky` a trojúhelníky z `do_hry.mosty` přidat jako betonové plochy s kolizí; dosavadní `rail_bridges`, `on_bridges` a `bridge_mesh` zrušit.
6. **Chodci**: NPC vést po síti z `do_hry.chodci(RAW / "chodci" / "chodci.bin")` (stejná stavba jako `roads.bin`, navíc výška) místo `OffRoad` (odstup od osy silnice) v `TVACrowd`. Nasazovat jen na největší souvislou část sítě; druhy 0–3 jsou chodníky, přechody, schody a pěšiny, druh 4 (krajnice) je jen tam, kde chodník není.
7. **Auta v provozu a umisťování věcí**: výšku brát paprskem na kolizní plochu, nebo `HeightAt` + 0,08 m (chodník + 0,18 m).
8. **Značení** (`znaceni/`) už leží 1,5 cm nad plochou, nic dalšího nepřidávat. **Stromy a mobiliář**: instancované meshe; výšky už sedí na ploše.
9. **Povrch, fasády, okolí**: `povrchy/{blok}.png` jako mapa materiálů mimo silnice, fasády podle `budovy.json`, hrubá krajina z `okoli/`.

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
- **Tunely** mají skutečnou polohu a délku, výšku podlahy dopočítanou mezi portály; šířka, výška tubusu a vzhled jsou odhad. Kde nad tunelem vede cesta a data by ji vedla tubusem (např. u portálu bohunického šalinového tunelu), je podlaha zahloubená (odhad). Kde model terénu leží v úrovni vozovky, je z tunelu krytá silnice (`typ` „galerie“: tunel Hlinky, Žabovřeský) nebo jen vozovka bez stěn (`prujezd`: krátké průjezdy pod domy a mosty). Kde vedle sebe vedou rampy v různé výšce, dělí je stěna (odhad). Ve dvou podzemních křižovatkách s rampami ve více patrech (kolem `[-599660, -1158170]` a `[-596410, -1158275]`) zůstávají u okrajů pruhů schody a kusy sousedních stěn; chce to projet ve hře. Podchody pro pěší se nestaví.
- **Chodci**: kde ulice nemá chodník ani na jedné straně, vede síť po krajnici; oddělené části města propojují krátké `spojky`.
- **Mosty** mají správnou polohu a výšku, tvar je zjednodušený: rovná mostovka, opěry podél spodní ulice a hranaté pilíře po zhruba 25 m. Skutečné tvary má jen část mostů ve 3D modelu města (`mosty3d/`).
- **`mosty/kontrola.csv`** vypisuje křížení ve stejné výšce, kde v OSM chybí most i přejezd (většinou vyšlapané pěšiny přes koleje).
- **Čáry mezi pruhy** jsou podle počtu pruhů v OSM, ne podle skutečného značení. Směrové šipky chybí.
- Zídky a ploty, které nejsou v OSM ani v pasportu zeleně, chybí. Přesnější by byla digitální technická mapa kraje, ta se ale stahuje jen po přihlášení přes NIA.
