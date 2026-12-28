# Auta do provozu

20 nejčastějších modelů osobních aut v Brně (a navíc Octavia Combi). Geometrie vzniká celá ve skriptech `nastroje/`, nejsou v ní žádné cizí modely, fotky ani loga automobilek. Jsou to zjednodušené modely: k poznání podle tvaru, ne přesné kopie.

![přehled](nahledy/prehled-aut.jpg)

## Které modely a proč

`zebricek.json`: počty osobních aut (kategorie M1 a M1G) registrovaných v Brně k 30. 6. 2026 podle statistiky registru silničních vozidel Ministerstva dopravy. Z pořadí jsou vyřazené Škoda 105/120 a Škoda 100 (v registru jich jsou tisíce, na silnici je člověk skoro nepotká). Generace každého modelu je vybraná odhadem podle toho, co se běžně potkává, registr ji v této statistice neuvádí.

## Soubory

| Soubor | Co to je |
|---|---|
| `<id>.fbx` | karoserie s kabinou a průhlednými skly, bez kol, volantu a ručičky; 16–22 tisíc trojúhelníků s koly |
| `kolo_<poloměr mm>_<šířka mm>_<paprsky>.fbx` | kolo, počátek ve středu, osa otáčení Y, vnější strana +Y |
| `volant.fbx`, `rucicka.fbx` | volant a ručička tachometru (společné všem), počátek v ose otáčení, osa je vlastní X |
| `<id>_lod1.fbx`, `<id>_lod2.fbx` | zjednodušené verze s koly (asi 3400 a 850 trojúhelníků) |
| `glb/<id>.glb` | totéž pro HTML verzi: uzel `lod0` (`karoserie`, `interier`, `volant`, `rucicka`, 4 kola), `lod1`, `lod2` |
| `katalog.json` | rozměry, umístění kol, místo řidiče (`kabina`), váhy výskytu a barvy |
| `materialy.json` | barvy a vlastnosti materiálů |

**Formát** je stejný jako u vozů MHD: binární FBX, 1 jednotka = 1 cm, Z nahoru, předek +X, počátek na zemi uprostřed délky.
Souřadnice v katalogu jsou jako v modelu (y kladně **doleva**); v Unrealu po importu FBX je to −y. Import: Normal Import Method = Import Normals, Combine Meshes zapnuto, měřítko 1.0. glTF je v metrech, předek +X, nahoru +Y.

## Zapojení ve hře

- **Kola:** pro každou položku `kola` v katalogu vložit kolo na `x, y, z` (cm od počátku auta) a otočit o `otoceni_z` stupňů kolem Z. Za jízdy se točí kolem osy Y, přední (`ridi: true`) se natáčejí kolem Z.
- **Pohled zevnitř:** kamera na `kabina.oko_cm`, FOV kolem 80°. Volant vložit na `kabina.volant` se sklonem
  `sklon` (vrch věnce od řidiče; v UE `FRotator(Pitch=-sklon, Yaw=0, Roll=úhel)`) a otáčet kolem jeho vlastní
  osy X, kladně = doprava. Ručičku stejně na `kabina.rucicka`; úhel = `uhel_0 + (uhel_max - uhel_0) · km/h / max_kmh`.
  V HTML nastavit uzlu sklon z modelu a pak `rotateX(úhel)`. Jednostranné materiály stačí, sklo zevnitř není vidět.
- **Zjednodušování v HTML:** uzly `interier`, `volant` a `rucicka` neprořezávat, drobné díly by zmizely.
- **Barva:** materiál `lak` se přebarvuje; `barvy` v katalogu mají váhu, s jakou je vybírat (váhy jsou odhad).
- **Sklo:** materiál `sklo` potřebuje průhledný materiál (`nepruhlednost` v `materialy.json`). Současný `M_Vuz` z `Tools/import_vehicles.py` průhlednost neumí, je potřeba druhý, průsvitný. `obrazovka` má lehce svítit.
- **Výběr modelu:** náhodně podle `vaha` (počet v Brně).
- **Vzdálenost:** LOD0 zhruba do 25 m, LOD1 do 80 m, dál LOD2. Zaparkovaným autům stačí LOD1 a LOD2.
- **Parkování:** místa s natočením dodává vrstva `mobiliar` (`typ = parkovaci_misto`) z `ue/mapa`.

## Nákladní auta (`nakladni/`)

Tahač, skříňový a sklápěcí vůz ve stylu Scania (bez log) a dva návěsy (plachtový a cisternový). Formát je stejný
jako u osobních aut; vlastní katalog je `nakladni/kamiony.json`.

| Soubor | Co to je |
|---|---|
| `<id>.fbx` | vůz s kabinou bez kol (návěs je bez kol taky) |
| `<id>_lod1.fbx`, `<id>_lod2.fbx` | zjednodušené verze s koly |
| `kolo_507_315.fbx`, `kolo_507_dvoj.fbx`, `kolo_536_385.fbx` | přední kolo, zadní dvojmontáž, kolo návěsu |
| `glb/<id>.glb` | totéž pro HTML (`lod0`: `karoserie`, `kolo_…`, u tahačů a sólo vozů i `volant`, `rucicka`) |

- **Návěs:** jeho `cep_cm` se klade na `tocnice_cm` tahače. Za jízdy se čep hýbe s tahačem a zadek návěsu ho
  následuje: směr návěsu je od středu náprav (`cep_k_naprave_cm` za čepem) k čepu; každý krok posunout střed
  náprav po této přímce tak, aby vzdálenost od čepu zůstala stejná. Tahač bez návěsu je taky v pořádku.
- **Kde jezdí:** podíl nákladních na každém úseku je v `ue/doprava/sit.json` (pole `nakladni`, v procentech).
  Kamion je širší a delší než auto, v obytných ulicích ho negenerovat. Váhy typů v katalogu jsou odhad.
- **Barvy:** `lak` podle `barvy`, plachta návěsu (materiál `plachta`) podle `plachty`.
- **Pohled zevnitř:** `kabina` jako u aut; volant je `volant.fbx` zvětšený o `meritko`, se sklonem `sklon` z katalogu.

## Kabina servisní dodávky (`dodavka/`)

Dodávka hráče v UE je procedurální karoserie v `ATVACar::BuildBody` bez interiéru. `dodavka/dodavka_kabina.fbx`
do ní zevnitř sedí (stejný počátek a okna): stačí ji přidat jako StaticMesh pod komponentu `Body` s nulovým
posunem, na `volant` a `rucicka` z `dodavka_kabina.json` vložit `volant.fbx` (měřítko `meritko`) a `rucicka.fbx`
a přidat kameru na `ue_kamera_od_korene_actoru_cm` (relativně ke `Box`, FOV 80–90). Procedurální karoserie
zůstane viditelná, zevnitř se její jednostranné plochy neukazují; kdyby byl materiál oboustranný, v pohledu
zevnitř ji skrýt. V HTML je dodávka hráče model `transporter`, ten kabinu už má.

### Hráčova dodávka zblízka se zapečeným světlem

Hráč jezdí modelem `transporter`, proto se přestavuje jeho kabina (ne nouzová `dodavka_kabina.fbx`).

- `dodavka/transporter_kabina_hd.fbx`: kabina se sraženými hranami (asi 28 tisíc ploch, UV1 = atlas `textury/dodavka_svetlo.png`) a s vybavením elektrikáře: kufr, multimetr se sondami, přilba, svinuté kabely, zakázkový list, šroubováky, mapa na obrazovce a tlačítka.
- `dodavka/transporter_bez_kabiny.fbx`: stejná karoserie bez vnitřku.
- Import: po `vozy/import_int.py` spustit v editoru `import_dodavka.py` (**v Unrealu nevyzkoušeno**).
- Ve hře: v `ATVACar::BuildModel` použít pro hráče `SM_transporter_bez_kabiny` místo `SM_transporter` a k `Body` přidat `SM_transporter_kabina_hd` (poloha i rotace nulové). Provoz dál jezdí s `SM_transporter`.

Přestavět: `python3 nastroje/zapect.py [--nahled out.png]`. Chybí ruce řidiče na volantu.

## Přestavba

```
pip install "bpy==5.1.0" "numpy<2" scipy shapely pillow
python3 nastroje/postav.py            # všechno; nebo jen vybraná id
python3 nastroje/postav.py --jen-nahled --nahled /tmp/n --zabery predek,bok,zadek golf
python3 nastroje/postav_nakladni.py   # kamiony a návěsy
python3 nastroje/dodavka.py           # kabina dodávky
python3 nastroje/zkontroluj.py
python3 nastroje/zebricek.py "6. rm_zn_typ_dr_kat_2026_06.csv"
```

## Kabiny ostatních aut a kamionů se zapečeným světlem (`kabiny_hd/`)

Vnitřek 20 osobních aut a 3 kamionů se zapečeným světlem (512 px na vůz, 5 až 9 tisíc trojúhelníků), vhodný pro pohled zevnitř. Modely v provozu se nemění a hráč dnes tyto vozy zevnitř nevidí (jezdí dodávkou), takže **není potřeba je importovat, dokud hra nějaký takový pohled nemá**; zbytečně by zabíraly paměť.

- Výroba: `python3 nastroje/zapect_kabiny.py [id…]`, textury `textury/kabina_<id>.png`, materiály `dodavka/materialy_int.json`.
- Import (nevyzkoušený): `import_kabiny.py` po `vozy/import_int.py`. Vznikne `/Game/Auta/Kabiny/SM_<id>_kabina_hd` se stejným počátkem jako auto; volant a ručička zůstávají stávající.
