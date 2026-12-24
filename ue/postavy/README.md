# Postavy do obchodu (UE 5.1)

Hratelné skiny do obchodu. Nákup je za herní měnu (Kč z odměn za mise), ne za skutečné peníze.
Všechny postavy jsou smyšlené a nevznikly podle skutečných lidí.

| Cesta | Co tam je |
|---|---|
| `katalog.json` | seznam pro obchod: id, název, popis, cena, mesh, textury, náhled, sloty materiálů |
| `postavy/SK_*.fbx` | modely (Skeletal Mesh), každý na stejné kostře |
| `animace/A_*.fbx`, `animace/animace.json` | animace na stejné kostře, 30 fps, na místě (bez root motion); v JSON délka a jestli se má opakovat |
| `textury/` | `_BC` barva (u vlasů a obočí s průhledností), `_N` normály v DirectX směru pro UE, `_ORM` AO/drsnost/kov, `_E` svícení |
| `nahledy/` | obrázky do obchodu |
| `import_ue.py` | import všeho do `/Game/Postavy` včetně materiálů (UE Python) |
| `zdroj/` | skripty pro Blender, kterými to celé vzniklo |

## Seznam

| | Postava | Cena | Vzácnost | Trojúhelníky |
|---|---|---|---|---|
| <img src="nahledy/technik.png" width="90"> | Technik Kuba | zdarma | běžná | 30 853 |
| <img src="nahledy/technicka.png" width="90"> | Technička Eliška | zdarma | běžná | 28 731 |
| <img src="nahledy/elektrikar.png" width="90"> | Elektrikář Ondra | 5 000 Kč | běžná | 36 656 |
| <img src="nahledy/sitar.png" width="90"> | Síťař Marek | 8 000 Kč | běžná | 30 416 |
| <img src="nahledy/makerka.png" width="90"> | Makerka Nela | 10 000 Kč | běžná | 34 427 |
| <img src="nahledy/revizni.png" width="90"> | Revizní technička Jana | 15 000 Kč | běžná | 35 943 |
| <img src="nahledy/solar.png" width="90"> | Montér solárů Dan | 18 000 Kč | běžná | 43 765 |
| <img src="nahledy/ucitel.png" width="90"> | Učitel Karel | 20 000 Kč | běžná | 31 480 |
| <img src="nahledy/vanocni.png" width="90"> | Vánoční směna Matěj | 24 120 Kč | vzácná | 33 963 |
| <img src="nahledy/ridicka.png" width="90"> | Řidička šaliny Lenka | 25 000 Kč | běžná | 34 640 |
| <img src="nahledy/energetik.png" width="90"> | Energetik Standa | 35 000 Kč | vzácná | 37 440 |
| <img src="nahledy/volt.png" width="90"> | Kapitán Volt | 60 000 Kč | epická | 38 030 |
| <img src="nahledy/budoucnost.png" width="90"> | Technička 2099 | 80 000 Kč | epická | 49 898 |
| <img src="nahledy/robot.png" width="90"> | Robot VOLT-3 | 120 000 Kč | legendární | 35 048 |

Ceny vychází z odměn za mise (zhruba 1 500 až 12 000 Kč za misi).

## Technicky

- Binární FBX, 1 jednotka = 1 cm, Z nahoru, postava čelem k +Y (v Characteru yaw -90), počátek na zemi mezi chodidly.
- Kostra má názvy a hierarchii podle UE4 Mannequina (`root`, `pelvis`, `spine_01`…`foot_r`, `ball_r`, prsty), 53 kostí, bez IK kostí.
  Klidová póza je A-póza a je **stejná u všech postav**, takže každá animace sedí na každý skin bez retargetingu.
- Materiály nejsou ve FBX, jen pojmenované sloty; co do nich patří, říká `materialy` v katalogu.
- `alpha: "mask"` znamená maskovaný oboustranný materiál (vlasy, obočí, řasy).
- Nejvýš 4 kosti na vrchol.

## Jak to znovu vyrobit

Blender 4.2 LTS, rozšíření MPFB 2 a balíčky MakeHuman (system assets, shirts01, pants01, shoes01, hair01, glasses01, gloves01, suits01, suits02, skins02) rozbalené v uživatelských datech MPFB, do Pythonu Blenderu `pillow`.

```bash
blender -b -P zdroj/kostra.py                      # společná kostra (jen při změně, potom vše znovu)
UAL1=…/AL_Standard.fbx UAL2=…/UAL2_Standard.glb blender -b -P zdroj/animace.py
blender -b -P zdroj/sestav.py -- elektrikar        # model a textury (id z postavy.py, může jich být víc)
blender -b -P zdroj/nahled.py -- elektrikar nahledy/elektrikar.png front 768 1024 32 - alfa   # obrázek do obchodu
blender -b -P zdroj/katalog.py
blender -b -P zdroj/over.py                        # kontrola zpětným importem
```

## Licence

| Co | Autor | Licence |
|---|---|---|
| těla, kůže, oblečení, vlasy | MakeHuman a jeho komunita, balíčky označené CC0 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| animace | Quaternius, Universal Animation Library 1 a 2 (Standard) | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| robot, přilby, opasky, vesty, brnění, batohy, potisky a další doplňky | vlastní, vznikají skriptem (`robot.py`, `doplnky.py`, `skorapka.py`) | součást projektu |

CC0 nevyžaduje uvedení autora a dovoluje šíření ve hře. Assety od Epicu tu nejsou.
