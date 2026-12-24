# Auta do provozu

20 nejčastějších modelů osobních aut v Brně (a navíc Octavia Combi). Geometrie vzniká celá ve skriptech `nastroje/`, nejsou v ní žádné cizí modely, fotky ani loga automobilek. Jsou to zjednodušené modely: k poznání podle tvaru, ne přesné kopie.

![přehled](nahledy/prehled-aut.jpg)

## Které modely a proč

`zebricek.json`: počty osobních aut (kategorie M1 a M1G) registrovaných v Brně k 30. 6. 2026 podle statistiky registru silničních vozidel Ministerstva dopravy. Z pořadí jsou vyřazené Škoda 105/120 a Škoda 100 (v registru jich jsou tisíce, na silnici je člověk skoro nepotká). Generace každého modelu je vybraná odhadem podle toho, co se běžně potkává, registr ji v této statistice neuvádí.

## Soubory

| Soubor | Co to je |
|---|---|
| `<id>.fbx` | karoserie s interiérem a průhlednými skly, bez kol, 14–17 tisíc trojúhelníků s koly |
| `kolo_<poloměr mm>_<šířka mm>_<paprsky>.fbx` | kolo, počátek ve středu, osa otáčení Y, vnější strana +Y |
| `<id>_lod1.fbx`, `<id>_lod2.fbx` | zjednodušené verze s koly (asi 3400 a 850 trojúhelníků) |
| `glb/<id>.glb` | totéž pro HTML verzi: uzly `lod0` (karoserie a 4 kola), `lod1`, `lod2` |
| `katalog.json` | rozměry, umístění kol, místo řidiče, váhy výskytu a barvy |
| `materialy.json` | barvy a vlastnosti materiálů |

**Formát** je stejný jako u vozů MHD: binární FBX, 1 jednotka = 1 cm, Z nahoru, předek +X, počátek na zemi uprostřed délky. Import: Normal Import Method = Import Normals, Combine Meshes zapnuto, měřítko 1.0. glTF je v metrech, předek +X, nahoru +Y.

## Zapojení ve hře

- **Kola:** pro každou položku `kola` v katalogu vložit kolo na `x, y, z` (cm od počátku auta) a otočit o `otoceni_z` stupňů kolem Z. Za jízdy se točí kolem osy Y, přední (`ridi: true`) se natáčejí kolem Z.
- **Barva:** materiál `lak` se přebarvuje; `barvy` v katalogu mají váhu, s jakou je vybírat (váhy jsou odhad).
- **Sklo:** materiál `sklo` potřebuje průhledný materiál (`nepruhlednost` v `materialy.json`). Současný `M_Vuz` z `Tools/import_vehicles.py` průhlednost neumí, je potřeba druhý, průsvitný.
- **Výběr modelu:** náhodně podle `vaha` (počet v Brně).
- **Vzdálenost:** LOD0 zhruba do 25 m, LOD1 do 80 m, dál LOD2. Zaparkovaným autům stačí LOD1 a LOD2.
- **Parkování:** místa s natočením dodává vrstva `mobiliar` (`typ = parkovaci_misto`) z `ue/mapa`.

## Přestavba

```
pip install "bpy==5.1.0" "numpy<2" scipy shapely pillow
python3 nastroje/postav.py            # všechno; nebo jen vybraná id
python3 nastroje/postav.py --jen-nahled --nahled /tmp/n --zabery predek,bok,zadek golf
python3 nastroje/zkontroluj.py
python3 nastroje/zebricek.py "6. rm_zn_typ_dr_kat_2026_06.csv"
```
