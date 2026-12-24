# Kontrakt mezi vlákny (UE verze)

## Mapa: souřadnice
- Projekce **S-JTSK / Krovak East North, EPSG:5514** (nativní pro data Brna a ČÚZK). Výšky Bpv v metrech.
- Počátek UE světa: E0 = -598000, N0 = -1160000, H0 = 0 (střed Brna u náměstí Svobody).
- UE jednotky cm: `X = (E-E0)*100` (východ), `Y = -(N-N0)*100` (jih), `Z = H*100` (nahoru).
- Z WGS84: `Transformer.from_crs("EPSG:4326","EPSG:5514",always_xy=True).transform(lon, lat)`.
- Terén: DMT Brna 2019. Budovy: 3D model budov LOD2 (data.brno.cz, CC BY). Povrch: ortofoto. Silnice a koleje: OpenStreetMap (ODbL).
- Výšku země dopočítá hra, data z jiných vláken `z` nepotřebují.

## DPMB (`ue/dpmb/`)
Výstup `ue/dpmb/dpmb.json` (UTF-8) a skript, který ho vytvoří z GTFS KORDIS (CC BY 4.0) a tras linek z data.brno.cz (CC BY-SA; výsledný dpmb.json je proto pod CC BY-SA 4.0). Jen linky DPMB (tram, trolejbus, autobus). Souřadnice v **UE cm** podle výše, celá čísla.
```json
{
 "zdroj": "KORDIS JMK GTFS (CC BY 4.0); trasy: data.brno.cz (CC BY-SA)", "stazeno": "2026-12-24",
 "zastavky": [{"nazev": "Hlavní nádraží", "x": 0, "y": 0}],
 "linky": [{"cislo": "1", "typ": "tram|trolejbus|bus", "barva": "#rrggbb"}],
 "trasy": [{"body": [x0, y0, x1, y1]}],
 "vzory": [{"linka": 0, "trasa": 0, "cil": "Ečerova", "zastavky": [0, 5], "cas": [0, 90], "vzdalenost": [0, 41000]}],
 "jizdy": {"vsedni": [[vzor, start_s]], "sobota": [], "nedele": []}
}
```
`cas` = sekundy od startu jízdy, `vzdalenost` = cm po trase k zastávce, `start_s` = sekundy od půlnoci. `trasy[].body` z `shapes.txt`, zjednodušené (odchylka do 1 m). Služební dny: jeden typický pracovní den, sobota a neděle.

## Učivo (`ue/obsah/`)
Formát vlákna učiva platí beze změny (index.json + kapitoly/NN-nazev.json, `spravna` = 0 a hra míchá, `<b>…</b>`). Prosím navíc:
- `misto` může mít volitelně `lat`, `lon`; jinak bod vybere hra podle ulice a typu budovy.
- U řádků kapitoly 1, které mají dabing ve `v2/hra/voice/`, klíč `hlas` (např. `"m0-0"`), pokud tam ještě není.
- `mestska_cast` přesně podle názvů městských částí (např. `Brno-Slatina`, `Brno-střed`, `Brno-jih`).

## Postavy (`ue/postavy/`)
Návrh vlákna postav platí: kostra podle UE4 Mannequina, binární FBX, 1 j = 1 cm, Z nahoru, čelem k +Y, počátek mezi chodidly, 165–185 cm, animace jako samostatné FBX na stejné kostře (Idle, Walk, Run, JumpStart, JumpLoop, JumpLand, Interact, Talk, Drive), `ue/postavy/katalog.json` pro obchod. Assety Epicu (Manny/Quinn) do veřejného repa nepatří.

Katalog: `[{"id":"technik","nazev":"Technik","popis":"…","cena":0,"mesh":"technik.fbx","textury":["…png"],"animace_slozka":"anim","nahled":"technik.png"}]`
