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

## Technicky

- Binární FBX, 1 jednotka = 1 cm, Z nahoru, postava čelem k +Y (v Characteru yaw -90), počátek na zemi mezi chodidly.
- Kostra má názvy a hierarchii podle UE4 Mannequina (`root`, `pelvis`, `spine_01`…`foot_r`, `ball_r`, prsty), 53 kostí, bez IK kostí.
  Klidová póza je A-póza a je **stejná u všech postav**, takže každá animace sedí na každý skin bez retargetingu.
- Materiály nejsou ve FBX, jen pojmenované sloty; co do nich patří, říká `materialy` v katalogu.
- `alpha: "mask"` znamená maskovaný oboustranný materiál (vlasy, obočí, řasy).
- Nejvýš 4 kosti na vrchol.

## Jak to znovu vyrobit

Blender 4.2 LTS, rozšíření MPFB 2 a balíčky MakeHuman (system assets, shirts01, pants01, shoes01, hats01, hair01, glasses01, gloves01, suits01, suits02, skins02) rozbalené v uživatelských datech MPFB, do Pythonu Blenderu `pillow`.

```bash
blender -b -P zdroj/kostra.py                      # společná kostra (jen při změně, potom vše znovu)
UAL1=…/AL_Standard.fbx UAL2=…/UAL2_Standard.glb blender -b -P zdroj/animace.py
blender -b -P zdroj/sestav.py -- elektrikar        # model a textury
python3 zdroj/katalog.py
blender -b -P zdroj/over.py                        # kontrola zpětným importem
```

## Licence

| Co | Autor | Licence |
|---|---|---|
| těla, kůže, oblečení, vlasy | MakeHuman a jeho komunita, balíčky označené CC0 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| animace | Quaternius, Universal Animation Library 1 a 2 (Standard) | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| přilby, opasky, vesty, batohy a další doplňky | vlastní, vznikají skriptem | součást projektu |

CC0 nevyžaduje uvedení autora a dovoluje šíření ve hře. Assety od Epicu tu nejsou.
