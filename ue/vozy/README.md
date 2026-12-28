# Vozy DPMB pro UE

Vlastní modely podle skutečných brněnských vozů. Míry délky a šířky jsou z webu DPMB (Náš vozový park), ostatní rozměry a rozložení oken a dveří jsou odečtené z bočních nákresů DPMB a z fotek. Nákresy ani fotky nejsou součástí modelů, všechna geometrie vzniká ve skriptu `nastroje/`.

## Formát
- Binární FBX, 1 jednotka = 1 cm, Z nahoru, předek +X, počátek na zemi pod středem článku (u tramvají výška temene kolejnice; okolky kol sahají 3 cm pod ni).
- Každý článek je samostatný static mesh `<id>_a.fbx`, `_b`, `_c`… zepředu dozadu, jednočlánkové vozy `<id>.fbx`.
- Tohle je model z jednoho kusu do dálky. Zblízka se vůz skládá z dílů, viz Vůz zblízka.
- Kola, dveře a sběrače jsou v něm zapečené. Měchy: každý článek nese polovinu měchu až do osy kloubu a jeden z nich i válec uvnitř, takže se v zatáčce neotevře díra.
- Import: Normal Import Method = **Import Normals**, Combine Meshes vypnuto, měřítko 1.0, žádná rotace. Trojúhelníků do 60 tisíc na článek.
- Materiály jsou jen barvy a mají ve všech vozech stejné názvy, takže stačí jedna sada: `cervena, bila, cerna, tmavoseda, seda, svetleseda, sklo, podvozek, kov, mech, zluta, oranzova, svetla_predni, svetla_zadni, displej`, pro interiér navíc `int_stena, int_strop, int_podlaha, int_tmava, int_svetlo, sedak, sedak2, sedak3, sed_skorepina, tyc, obrazovka`. Hodnoty jsou v `materialy.json`.

## Vůz zblízka
Každý článek má v `katalog.json` záznam `detail`. Místo `<id>.fbx` se zobrazí tyto díly, všechny se připojí k počátku článku:

| Klíč | Co to je | Jak použít |
|---|---|---|
| `karoserie` | skříň bez kol, dveří a skel, s dírami v oknech | poloha 0, 0, 0 |
| `skla` | skla oken, jediný materiál `sklo` | poloha 0, 0, 0; průhledný **oboustranný** materiál |
| `interier` | obložení, podlaha, strop, schody, sedadla, tyče, kabina řidiče, podlaha v kloubu s točnou | poloha 0, 0, 0 |
| `kola[]` | `fbx, poloha_cm, polomer_cm`, u silničních `ridici`, u šalin `podvozek` (pořadí v `podvozky`) | počátek dílu je přesně v ose kola, točí se kolem osy Y |
| `podvozky[]` | `fbx, poloha_cm` (jen šaliny) | otáčí se kolem svislé osy ve své poloze |
| `dvere[]` | `strana` (L, R), `x_cm` od–do, `prah_cm`, `kridla[]` | viz níže |
| `podlaha_cm` | úseky `[x0, x1, výška]` | kde stojí hráč a cestující |
| `sedadla_cm` | `[x, y, výška sedáku, yaw]` | kam posadit cestující |
| `ridic_cm` | totéž pro řidiče, jen u článků s kabinou | |

Měch mezi články je samostatný díl, viz Kloub. Data pro nastupování a chůzi jsou v `pohyb.json`, viz Chůze uvnitř.

**Souřadnice v `detail` jsou přímo v soustavě Unrealu**: cm, X dopředu, Y **doprava**, Z nahoru, yaw ve stupních. Není potřeba nic převracet.

**Kola.** Při jízdě vpřed o dráhu `s` cm: `Pitch = -(s / polomer_cm) * 57.29578`. Pravidlo o dvojkolí: šalina má jeden díl na celou nápravu, autobus a trolejbus jeden díl na každou stranu. Skříň v zatáčce jede za podvozky, takže stačí podvozku a jeho dvojkolím (`podvozek` = index) nastavit yaw podle koleje a dvojkolí posunout po kružnici kolem středu podvozku. U silničních vozů se yaw mění kolům s `ridici: true`.

**Dveře.** Každé křídlo má `poloha_cm` (závěs) a klíče `otevreni`: `t` 0 zavřeno až 1 otevřeno, `posun_cm` se přičte k poloze, `yaw` je natočení. Mezi klíči stačí lineární interpolace, otevření trvá asi 1,5 s. Posuvné dveře nejdřív vyjedou ven a pak podél vozu, silniční vozy je otáčejí dovnitř, starší Tatry skládají po dvou.

**Materiály.** Slot `sklo` v `karoserie` mají jen zrcátka a světla a zůstává neprůhledný, stejně jako v modelu do dálky. Pro `skla` a křídla dveří (slot `sklo`) je potřeba druhá instance: Translucent, Two Sided, krytí asi 0,25, drsnost 0,05, barva `#1a1f22`. Ostatní materiály zůstávají neprůhledné a jednostranné. `int_svetlo` a `obrazovka` svítí samy, na osvětlení cestujících stačí jedno až dvě bodová světla bez stínů na článek.

**Výkon.** Zblízka má 12m vůz 50 až 70 tisíc trojúhelníků, interiér z toho 6 až 14 tisíc. Doporučení: pod 50 až 70 m díly, dál původní model z jednoho kusu. Interiér nevypínat dřív než ostatní díly, přes skla by bylo vidět skrz vůz. Na neprůhledné díly se hodí Nanite, na skla ne. Kola a podvozky ve složce `dily/` jsou společné pro víc typů, stejná křídla dveří jednoho vozu sdílejí jeden soubor.

Rozmístění sedadel a tyčí je zjednodušené podle typu (výšky podlah, počet sedadel vedle sebe, schody a sníženou podlahu mají podle skutečnosti), není to přesný zasedací plán. Rozvržení je v `nastroje/interiery.py`.

## Interiér se zapečeným světlem
**Stav 28. 12. 2026:** zapečeno všech 27 typů. Stanoviště řidiče je nové: světlý šikmý pult s tlačítky, obrazovky v rámečcích, u šalin ovladač jízdy, u autobusů a trolejbusů volant. Kolize, sedadla ani formát souborů se neměnily, `import_int.py` se spouští stejně. Večer přibyl běhoun v uličce, rámečky se schématem linky, větrací mřížky, soklové topení a teplejší zapečené slunce (materiály beze změny).

Sedadla mají zaoblené skořepiny a polstry, ohýbaná madla, závěsná poutka, patky tyčí a rámečky svítidel. Rozměry, sedadla a `pohyb.json` se nemění.

- `detail/evo2_?_int.fbx`: UV kanál 0 je dlaždice (1 UV = 1 m), kanál 1 atlas světla. Při importu **vypnout Generate Lightmap UVs**, jinak Unreal kanál 1 přepíše.
- `textury/<vůz>_<článek>_svetlo.png` (1024, sRGB): osvětlení od svítidel a oken bez barvy materiálu, hodnota 1.0 = 2× světlo.
- `textury/T_Latka_*`, `T_Podlaha_*`: detail a normály (DirectX). `materialy_int.json`: barvy a jak který slot svítí.
- Ve hře: emise = barva × detail × světlo × 2, k tomu asi 15 % barvy jako Base Color. Kov (tyče) nepoužívá atlas, jas jde z fresnelu, protože hra nemá odrazy.
- `import_int.py` to v editoru udělá sám (po `Tools/import_vehicles.py`). **V Unrealu nevyzkoušeno.** Jas ladit parametrem `SilaSvetla`, automatická expozice ho ovlivní.
- Pozor: když `import_vehicles.py` později znovu naimportuje změněný `_int.fbx`, vrátí ploché materiály; pak spustit znovu `import_int.py`.
- Rozpočet, příklad Drak (2 články): interiér 51 tisíc trojúhelníků (dřív 15), celý vůz zblízka asi 110 tisíc, navíc 2 textury 1024 (asi 1,4 MB v paměti s kompresí) a 4 sdílené 512. Nejvýš 30 tisíc trojúhelníků interiéru na článek.
- Přestavba: `detail.py evo2`, potom `zapect.py evo2` (na 4 jádrech asi 2 min), `textury.py`, náhled `nahled_int.py evo2 out.png`. `detail.py` atlas UV smaže, proto po něm vždy `zapect.py`.

## Linky a typy
`linky.json` říká pro každou linku ze hry (`linky["8"]`), které vozy na ní v Brně jezdí. `soupravy` je seznam `{"vozy": [id…], "vaha": n}`; dvě id znamenají spřaženou dvojici zepředu dozadu (mezera mezi skříněmi 120 cm). Vybírá se náhodně podle vah, u každé jízdy jednou.

- Zdroj je skutečná denní vypravenost vozů: `soupravy` středa 23. 12. 2026, `svatek` Štědrý den 24. 12. 2026 (hodí se i pro neděli). Odkazy jsou v souboru.
- `dolozeno: false` má 14 linek, které v těchto dnech v záznamech nejsou. Typ je u nich odhad a důvod je v `odhad`.
- **Linka 8** má `jen_obousmerne`: konečné Mifkova a Nemocnice Bohunice nemají smyčku. Jezdí na ní Škoda 45T, výjimečně KT8D5R.N2. KT8D5N na ni nesmí kvůli výsuvným dveřím.
- `rady_cisel`: evidenční čísla podle typu.

## Kloub
Kloubové vozy mají v katalogu `klouby[]` a všechny vozy `razeni[]`.

| Klíč | Co to je |
|---|---|
| `clanky` | indexy předního a zadního článku |
| `osa_predni_cm`, `osa_zadni_cm` | tentýž bod (osa kloubu) v souřadnicích předního a zadního článku |
| `roztec_pocatku_cm` | vzdálenost počátků obou článků na rovné trati |
| `delka_mechu_cm` | délka měchu v ose, stejná jako `mezera_cm` |
| `mech` | díl, který se ohýbá, počátek má v ose kloubu |
| `podlaha_cm`, `pruchod_cm` | výška podlahy v kloubu, šířka a výška průchodu |

**Pevné vzdálenosti.** Osa kloubu je pro oba články vždy stejné místo ve světě. Články se proto nesmí klást každý zvlášť podle ujeté dráhy, protože každá nepřesnost trasy pak kloub natáhne a zase stlačí. Správný postup je řetěz:
1. Vedoucí článek (`razeni[0]`, `na_trati`): přední bod `body_cm[0]` leží na trase podle ujeté dráhy, zadní bod se na trase najde půlením tak, aby vzdušná vzdálenost obou bodů byla přesně `body_cm[0] - body_cm[1]`.
2. `za_kloub`: osa kloubu je známá ze souseda. Na trase se hledá jen podvozek (`bod_cm`), a to ve vzdálenosti |`bod_cm` - osa| od osy kloubu. Osa a podvozek dají polohu i natočení článku.
3. `pres_clanek` a `mezi_klouby` (13T a Anitra, kde články bez podvozku visí mezi sousedy): článek s podvozkem se posune po trase tak, aby se mezi něj a souseda visící článek přesně vešel, a ten se pak položí mezi oba klouby.

Hotový vzor je funkce `poloz()` v `nastroje/jizda.py` (asi 60 řádků, dá se přepsat do C++ i JavaScriptu). `python3 nastroje/jizda.py` ji zkouší v oblouku o poloměru 18 m (šaliny) a 12,5 m (silniční vozy) i na trase s chybnými délkami: osy se nerozejdou, šaliny se v kloubu lámou nejvýš o 31°, silniční vozy o 45°.

**Měch.** Každý bod má váhu `u`: 0 u předního článku, 1 u zadního. Díl se připojí k přednímu článku do `osa_predni_cm` a ohýbá se podle natočení zadního článku vůči přednímu (`yaw`, na kopci i `pitch`). Oba konce tak pořád sedí na článcích, na vnější straně se vlny roztáhnou a na vnitřní stlačí. Jdou použít dvě cesty se stejným výsledkem:
- **Kosti.** FBX je skeletal mesh s kostmi `predni` a `zadni` (obě v ose kloubu). Otáčí se jen `zadni`: klidové natočení kosti v soustavě dílu × natočení zadního článku vůči přednímu. V Unrealu na to stačí `UPoseableMeshComponent`.
- **Posun bodů v materiálu nebo skriptu.** Váha `u` je i v druhé sadě UV (`ohyb`, souřadnice U). Bod v soustavě dílu se posune na `lerp(P, R * P, u)`, kde `R` je totéž natočení. Díl se pak může importovat jako static mesh a ohnout přes World Position Offset, v three.js ve vertex shaderu.

Model z jednoho kusu má měch dál zapečený ve dvou pevných polovinách a je jen do dálky.

## Chůze uvnitř
`pohyb.json` má pro každé id seznam článků (stejné pořadí jako `clanky`). Souřadnice jsou stejné jako v `detail`: vůči počátku článku, soustava Unrealu, cm.

| Klíč | Co to je |
|---|---|
| `podlaha_cm` | pochozí obdélníky `[x0, x1, y0, y1, z]` včetně schodů u dveří, mezischodů a podlahy v kloubu; **platí poslední obdélník, který bod obsahuje** |
| `prekazky` | kvádry `box_cm: [x0, x1, y0, y1, z0, z1]`, `druh`: `stena, mech, sedadlo, podbeh, zastena, kabina, pult` |
| `tyce_cm` | svislé tyče `[x, y]`, poloměr 1,7 cm |
| `dvere[]` | `strana, x_cm, prah_cm`, `venku_cm` (kde stojí hráč před dveřmi, z 0 je země), `uvnitr_cm` (kam se dostane), `zavreno_box_cm` (překážka, dokud nejsou dveře otevřené) |
| `sedadla_cm` | všechna sedadla `[x, y, výška sedáku, yaw]`, na všechna se dá sednout |
| `sedadla_pristup_cm` | ve stejném pořadí místo, odkud se na sedadlo sedá a kam se z něj vstává |
| `kabina` | jen u článků s řízením: `konec` (`A` vpředu, `B` vzadu), `ridic_cm` sedadlo řidiče, `stani_cm` místo a směr, kde hráč stojí, `zona_cm: [x0, x1, y0, y1]`, uvnitř které smí převzít řízení |

- **Pohyb.** Hráče uvnitř počítat v souřadnicích článku, ne ve světě, jinak se při jízdě třese a propadá. Postava má uvnitř poloměr 20 cm (ulička mezi dvojicemi sedadel má 50 cm), schod nejvýš 40 cm. Překáží jen kvádry, které zasahují výš než 25 cm nad podlahu pod hráčem.
- **Průchod kloubem.** Když hráč přejde za `osa_predni_cm` kloubu, převede se do dalšího článku: `P' = Rz(yaw předního - yaw zadního) * (P - osa_predni) + osa_zadni`. Stejně se převede i směr pohledu.
- **Převzetí řízení** nabídnout jen v `zona_cm`. Obousměrné vozy (45T, KT8D5R.N2, KT8D5N) mají kabinu v prvním i posledním článku. Z konce B se jede na druhou stranu: trasa se čte obráceně a článek `k` se položí jako článek `n-1-k` s yaw o 180° větším, vozy jsou podle středu souměrné.
- V Unrealu se z obdélníků a kvádrů dají za běhu udělat `UBoxComponent` připojené k článku, žádný kolizní mesh není potřeba.

Zkouška je součástí `nastroje/pohyb.py`: postava o poloměru 20 cm musí ze všech dveří dojít ke každému sedadlu, ke kabině a všemi klouby. Platí to pro všech 27 vozů.

## katalog.json
`id, typ (tram|trolejbus|bus), nazev, delka_cm, clanky[]`; článek (jeho `detail` popisuje část výš): `fbx, delka_cm` (skříň bez měchu), `mezera_cm` (mezera k dalšímu článku), navíc
- `podvozky_x_cm` / `napravy_x_cm`: osy podvozků nebo náprav od počátku článku. Jak podle nich vůz položit na trať, popisuje Kloub.
- `klouby`, `razeni`: viz Kloub.
- `displej_celo`, `displej_bok`: střed a rozměr displeje v souřadnicích prvního článku (pro text s číslem linky a cílem). Boční platí pro levou stranu, na pravé je `y` záporné.
- `obousmerna`: vůz má stanoviště na obou koncích a dveře po obou stranách.
- `delka_se_sprahly_cm`: délka přes spřáhla (jen tramvaje Tatra); hodí se jako rozestup při jízdě ve dvojici, T3 a T6A5 tak v Brně běžně jezdí.
- `pocet_2025`: kolik jich DPMB mělo na konci roku 2025 (výroční zpráva), hodí se jako váha pro náhodný výběr vozu.

## Hotové a zbývající typy
Hotových je 27 vozů (v závorce počet na konci roku 2025):
- tramvaje: 13T (49), EVO2 Drak (41), T3 (41), T6A5 (34), Vario LFR.E (32), Vario LF2R.E (32), KT8D5R.N2 (22), 45T (20), 03T Anitra (13), KT8D5N (7), K3R-N (4)
- trolejbusy: 32Tr (40), 27Tr (40), 31Tr (30), TNS 12 (12), 26Tr (10)
- autobusy: Urbanway 12 CNG (56) a nafta (15), NS 12 (51), NBG 12 (50), Urbanway 18 (44), Urbino 18 III (35) a IV (33), ICN 9,5 (20), Crossway LE (8), Citelis CNG (5), NS 18 (nastupuje od ledna 2027)

To je 744 z 755 běžných (nehistorických) vozů. Chybí jen kusy: Crossway LE Line (4), Crossway CNG (2), Citelis nafta (2), K2 (1), Dekstra (1), Isuzu Novo (1).

Délka K3R-N (28,25 m) je z Wikipedie, na webu DPMB není; měřítko sedí s rozvorem podvozku 1,9 m.

## Loga
Logo DPMB, znak města ani značky výrobců na vozech nejsou. Zůstávají jen evidenční čísla. DPMB logo sice nabízí ke stažení, ale bez podmínek užití, takže bez jeho souhlasu do hry nepatří.

## Přestavba
`pip install "bpy==5.1.0" "numpy<2" scipy shapely matplotlib`, pak `python3 nastroje/postav.py [--nahled] [id…]` (modely do dálky), `python3 nastroje/detail.py id…` (díly zblízka a měchy), `python3 nastroje/pohyb.py id…` (chůze uvnitř), `python3 nastroje/jizda.py` (zkouška kloubů) a `python3 nastroje/zkontroluj.py`.
