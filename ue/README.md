# Technik v akci – verze pro Unreal Engine 5.1

Výuková hra z elektra a počítačových sítí pro 3. ročník SŠ. Hraje se v modelu Brna 1:1, každá městská část je jedna kapitola (29 kapitol, 120 zakázek, 925 otázek). Kapitola 1 (Slatina) jsou topologie počítačových sítí. V MHD jezdí 27 typů brněnských šalin, trolejbusů a autobusů podle skutečných jízdních řádů.

Učivo připravila umělá inteligence a **před použitím ve výuce ho musí zkontrolovat učitel**. Balicí skript k tomu do složky hry vyrobí přehled `Pro učitele.html` se všemi otázkami, správnými odpověďmi, vysvětleními a zdroji.

## Ovládání

| Klávesa | Akce |
|---|---|
| W A S D / šipky | pohyb, řízení auta |
| Shift | běh |
| myš, kolečko | rozhlížení, přiblížení |
| E | promluvit, nastoupit, vystoupit |
| V | přivolat auto |
| F | převzít řízení šaliny, trolejbusu nebo autobusu, znovu F předat |
| A / D | při řízení šaliny přehazuje výhybku před vozem |
| R | po špatné výhybce vrátí stojící šalinu před ni |
| G | zatancovat |
| B | klakson (v dodávce) |
| M | mapa Brna: kliknutím cíl (zakázka, zastávka, parkoviště), trasa se ukáže na mapě i na minimapě |
| N | zápisník |
| H / F1 | nápověda |
| Esc / P | pauza |
| Mezerník / Enter | pokračovat |
| 1–4 | odpověď v otázce |

## Sestavení od nuly

Potřebuje UE 5.1, Visual Studio s C++ a Python 3.11 ve `.venv` (numpy, pillow, shapely, pyproj, pyogrio, mapbox_earcut, imageio_ffmpeg). Cesta k enginu je ve skriptech `T:\Epic Games\UE_5.1`.

1. `Tools\download_data.py` a `Tools\build_map.py` – stáhne podklady a postaví mapu do `Content\Data\map`.
2. `Tools\sync_data.py` – zkopíruje učivo, jízdní řády, katalogy, dabing a videa.
3. `Tools\build.ps1` – přeloží kód.
4. V editoru (`-run=pythonscript`) spustit `Tools\make_assets.py`, `postavy\import_ue.py`, `Tools\import_vehicles.py` a `Tools\fix_assets.py`.
5. `Tools\package.ps1` – zabalí hru, nainstaluje ji a udělá zástupce na ploše.

## Automatická zkouška

`UnrealEditor.exe TechnikVAkci.uproject -game -TVAAutotest -windowed -resx=1600 -resy=900 -nosound`

Projde menu, obchod, dvě zakázky, mapu, auto i MHD, uloží snímky do `Saved\Autotest` a skončí. Používá vlastní uloženou pozici, hráčovu nepřepíše.

## Kontrolní režimy

`TechnikVAkci.exe -TVACheck=vozy|fps|zvuk|ovladani|texty|auto` zapíše výsledek do `Saved\Kontrola` a skončí: snímky všech modelů MHD, snímkovou frekvenci na čtyřech místech, špičky zvuku (z reproduktorů je test potichu), průchod klávesnicí a myší, nejdelší otázku a repliku každé kapitoly nebo snímky servisní dodávky. Na nainstalované hře 24. 12. 2026 (RTX 4060, 2560×1440) vyšlo 91–100 FPS.

## Výsledky pro učitele

Menu → Výsledky → Exportovat (CSV). Soubor jde do `Dokumenty\TechnikVAkci`. Když Windows zápis do Dokumentů blokuje (řízený přístup ke složkám), uloží se do složky uložených her a hra cestu ukáže.

## Co není hotové

- Hra není schválená pro školy a učivo neprošlo posouzením učitele.
- Jízdní řád se bere podle dne v týdnu (ve svátky nedělní), zvláštní prázdninové a vánoční režimy se nerozlišují.
- Budovy mají zjednodušené fasády (okna, dveře a římsy se kreslí výpočtem, nejsou podle fotek).
- V ulicích nejsou chodci ani jiná auta než MHD a dodávka hráče.
- Dabing mají jen rozhovory 1. kapitoly, ostatní kapitoly jsou jen s textem.

Zdroje a licence: [ZDROJE.md](ZDROJE.md).
