# Vozy DPMB pro UE

Vlastní modely podle skutečných brněnských vozů. Míry délky a šířky jsou z webu DPMB (Náš vozový park), ostatní rozměry a rozložení oken a dveří jsou odečtené z bočních nákresů DPMB a z fotek. Nákresy ani fotky nejsou součástí modelů, všechna geometrie vzniká ve skriptu `nastroje/`.

## Formát
- Binární FBX, 1 jednotka = 1 cm, Z nahoru, předek +X, počátek na zemi pod středem článku (u tramvají výška temene kolejnice; okolky kol sahají 3 cm pod ni).
- Každý článek je samostatný static mesh `<id>_a.fbx`, `_b`, `_c`… zepředu dozadu, jednočlánkové vozy `<id>.fbx`.
- Kola, dveře a sběrače jsou zapečené. Měchy: každý článek nese polovinu měchu až do osy kloubu a jeden z nich i válec uvnitř, takže se v zatáčce neotevře díra.
- Import: Normal Import Method = **Import Normals**, Combine Meshes vypnuto, měřítko 1.0, žádná rotace. Trojúhelníků do 60 tisíc na článek.
- Materiály jsou jen barvy a mají ve všech vozech stejné názvy, takže stačí jedna sada: `cervena, bila, cerna, tmavoseda, seda, sklo, podvozek, kov, mech, zluta, oranzova, svetla_predni, svetla_zadni, displej`. Hodnoty jsou v `materialy.json`.

## katalog.json
`id, typ (tram|trolejbus|bus), nazev, delka_cm, clanky[]`; článek: `fbx, delka_cm` (skříň bez měchu), `mezera_cm` (mezera k dalšímu článku), navíc
- `podvozky_x_cm` / `napravy_x_cm`: osy podvozků nebo náprav od počátku článku. Když se článek posadí na trať těmito body, projíždí zatáčky věrně.
- `displej_celo`, `displej_bok`: střed a rozměr displeje v souřadnicích prvního článku (pro text s číslem linky a cílem). Boční platí pro levou stranu, na pravé je `y` záporné.
- `obousmerna`: vůz má stanoviště na obou koncích a dveře po obou stranách.
- `pocet_2025`: kolik jich DPMB mělo na konci roku 2025 (výroční zpráva), hodí se jako váha pro náhodný výběr vozu.

## Loga
Logo DPMB, znak města ani značky výrobců na vozech nejsou. Zůstávají jen evidenční čísla. DPMB logo sice nabízí ke stažení, ale bez podmínek užití, takže bez jeho souhlasu do hry nepatří.

## Přestavba
`pip install "bpy==5.1.0" "numpy<2" scipy shapely matplotlib`, pak `python3 nastroje/postav.py [--nahled] [id…]` a `python3 nastroje/zkontroluj.py`.
