# Technik v akci – verze 2 (Brno-Slatina)

Celá hra na skutečné mapě Brna-Slatiny (OpenStreetMap), s modely z Blenderu a dabingem z ElevenLabs.
Verze 1 (vymyšlené město) je v kořeni repozitáře a hraje se na GitHub Pages.

## Složky

| Složka | Co v ní je |
|---|---|
| `hra/` | samotná hra (HTML, JS, modely `.glb`, dabing `voice/`). Spuštění: `cd hra && python3 -m http.server 8000` |
| `hra/music/` | písnička do rádia – **jen lokálně**, do gitu nejde (autorská práva) |
| `blender/` | skripty, které z OSM dat a Pythonu vyrábějí mapu, auto, postavy a cut scény |
| `blender/story/` | cut scény: textury obrazovek, render, střih |
| `tools/` | sestavení jednosouborového HTML a APK, automatické testy (`qa/`) |
| `android/` | Capacitor projekt pro APK (`cz.technikvakci.v2`, název „Technik v akci“) |
| `dist/` | hotové výstupy (lokálně, do gitu nejde) |

## Sestavení

```bash
tools/build_html.sh   # dist/technik-v-akci-v2.html (s písničkou) + -public.html (bez)
tools/build_apk.sh    # dist/technik-v-akci-v2.apk
```

Testy (Playwright): `node tools/qa/qa.js http://localhost:8000/` – kontrola mapy, provozu, chodců;
`node tools/qa/qacar.js http://localhost:8000/` – rozjezd a nárazy auta.

## Blender

Python 3.11 + `pip install bpy` (venv v `blender/venv`, výstupy v `blender/out`).

| Skript | Výstup |
|---|---|
| `build_city.py` | `slatina.glb` + `slatina.json` (ulice, budovy, stromy mimo silnice) |
| `build_assets.py` | auto `car.glb` |
| `build_people.py` | postavy `people/*.glb` (animace Walk, Run, Talk, Phone, Carry…) |
| `places.py` | `places.json` – místa zakázek |
| `story/make_tex.py` | textury obrazovek, odjezdových tabulí a nápisu NETCORE |
| `story/shots.py` | časování záběrů, repliky a mluvčí (sdílí render i střih) |
| `story/render_story.py` | cut scény Poplach a Finále → snímky PNG (EEVEE, 960×540, 24 fps) |
| `story/post_story.py` | snímky + dabing + zvuky + titulky → `hra/video/alarm.mp4`, `finale.mp4` |
| `story/render_all.sh` | obojí za sebou (asi 3 hodiny, dá se přerušit a pustit znovu) |

## Licence dat

Mapová data © přispěvatelé OpenStreetMap, ODbL 1.0. Uvedení zdroje je ve hře vlevo dole a musí tam zůstat.
