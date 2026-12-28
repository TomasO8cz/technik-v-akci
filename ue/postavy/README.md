# Postavy do obchodu (UE 5.1)

Hratelné skiny do obchodu. Nákup je za herní měnu (Kč z odměn za mise), ne za skutečné peníze.
Všechny postavy jsou smyšlené a nevznikly podle skutečných lidí.

| Cesta | Co tam je |
|---|---|
| `katalog.json` | seznam pro obchod: id, název, popis, cena, mesh, textury, náhled, sloty materiálů |
| `postavy/SK_*.fbx` | modely (Skeletal Mesh), každý na stejné kostře |
| `animace/A_*.fbx`, `animace/animace.json` | animace na stejné kostře, 30 fps, na místě (bez root motion); v JSON délka, smyčka, k čemu je, co má postava v ruce a kde má stát okolí |
| `rekvizity/SM_*.fbx`, `rekvizity/rekvizity.json` | nářadí a věci do ruky, žebřík; v JSON materiály a ke které kosti patří |
| `textury/` | `_BC` barva (u vlasů a obočí s průhledností), `_N` normály v DirectX směru pro UE, `_ORM` AO/drsnost/kov, `_E` svícení |
| `nahledy/` | obrázky do obchodu |
| `gltf/` | totéž pro HTML verzi: `SK_X.glb` (hráč), `SK_X_dav.glb` (chodci v dálce, třetina trojúhelníků, textury 512), `animace.glb`, `rekvizity.glb` |
| `import_ue.py` | import všeho do `/Game/Postavy` včetně materiálů (UE Python); s parametrem `animace` jen animace a nářadí |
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

## Animace

Jméno je bez předpony `A_`. ↻ = smyčka, jinak se přehraje jednou a skončí v postoji, ze kterého jde plynule do `Idle` (nebo `Sit` u `SitDown`).

**Základ a pohyb**

| Animace | s | K čemu | V ruce |
|---|---|---|---|
| `Idle` ↻ | 2,5 | klid ve stoje |  |
| `Walk` ↻ | 1,3 | chůze |  |
| `Run` ↻ | 0,9 | běh |  |
| `Sprint` ↻ | 0,7 | sprint |  |
| `JumpStart`  | 1,3 | odraz |  |
| `JumpLoop` ↻ | 2,5 | let vzduchem |  |
| `JumpLand`  | 1,3 | dopad |  |
| `Interact`  | 2,0 | stisk tlačítka, použití věci |  |
| `PickUp`  | 0,8 | zvednutí věci ze stolu |  |
| `Carry` ↻ | 2,0 | nesení krabice |  |

**Práce elektrikáře**

| Animace | s | K čemu | V ruce |
|---|---|---|---|
| `Measure` ↻ | 4,0 | měření multimetrem: oba hroty na svorkách v rozvaděči, pohled na displej a zpět | `SM_Hrot_R` P, `SM_Hrot_L` L |
| `MeterHold` ↻ | 4,0 | drží multimetr, otáčí voličem a čte hodnotu | `SM_Multimetr` L |
| `Screw` ↻ | 2,4 | šroubování šroubovákem do svorky nebo krabice před sebou | `SM_Sroubovak` P |
| `Wire` ↻ | 4,0 | zapojování: rovná vodiče, zastrkává je do svorek a zatáhne za ně | `SM_Vodic_R` P, `SM_Vodic_L` L |
| `Crimp` ↻ | 2,4 | krimpování a stříhání kabelu kleštěmi před sebou | `SM_Kleste` P, `SM_Vodic_L` L |
| `Drill` ↻ | 1,6 | vrtání vrtačkou do zdi oběma rukama | `SM_Vrtacka` P |
| `Breaker`  | 2,0 | zapnutí nebo vypnutí jističe v rozvaděči |  |
| `Typing` ↻ | 3,0 | psaní na klávesnici nebo ovládání panelu vestoje |  |
| `Tablet` ↻ | 4,0 | kontrola schématu na tabletu, občas ťukne | `SM_Tablet` L |
| `Repair`  | 5,2 | klekne, opraví a vstane |  |
| `RepairLoop` ↻ | 4,0 | oprava zásuvky nebo krabice u podlahy vkleče, dokola | `SM_Sroubovak` P |
| `LadderUp` ↻ | 1,2 | lezení po žebříku nahoru, na místě; za jednu smyčku o 56 cm výš |  |
| `LadderDown` ↻ | 1,2 | lezení po žebříku dolů, na místě; za jednu smyčku o 56 cm níž |  |
| `LadderWork` ↻ | 4,0 | práce na žebříku: levá drží, pravá šroubuje nad hlavou | `SM_Sroubovak` P |
| `CablePull` ↻ | 2,0 | tahání kabelu ručkováním |  |
| `Flashlight` ↻ | 5,0 | svítí baterkou a rozhlíží se po tmavé místnosti | `SM_Baterka` P |
| `OpenToolbox`  | 1,4 | sehne se a otevře bednu s nářadím |  |
| `Push` ↻ | 2,7 | tlačení těžké věci nebo zaseklého vozíku |  |
| `Shock`  | 2,4 | ucuknutí po ráně: odtáhne ruku a třepe s ní |  |
| `Startled`  | 1,6 | leknutí, když vypadne jistič |  |

**Auto, MHD a zastávka**

| Animace | s | K čemu | V ruce |
|---|---|---|---|
| `Drive` ↻ | 1,7 | řízení auta rovně |  |
| `DriveLeft` ↻ | 2,0 | řízení auta, volant doleva |  |
| `DriveRight` ↻ | 2,0 | řízení auta, volant doprava |  |
| `DriveBus` ↻ | 4,0 | řízení autobusu a trolejbusu: velký ležatý volant, pohled do zrcátka |  |
| `DriveTram` ↻ | 4,0 | řízení šaliny: levá ruka na jízdní páce, pravá na pultu, občas do zrcátka |  |
| `Sit` ↻ | 1,7 | sezení |  |
| `SitDown`  | 1,3 | sednutí ze stoje, navazuje na Idle a Sit |  |
| `StandUp`  | 1,0 | vstávání, navazuje na Sit a Idle |  |
| `SitRide` ↻ | 5,0 | sezení v MHD: tělo se houpe s vozem, kouká z okna |  |
| `SitPhone` ↻ | 5,0 | sezení v MHD s mobilem v ruce | `SM_Mobil` P |
| `SitTalk` ↻ | 2,9 | rozhovor vsedě |  |
| `HoldPole` ↻ | 4,0 | stání v MHD, pravou rukou se drží svislé tyče a houpe se s vozem |  |
| `HoldBar` ↻ | 4,0 | stání v MHD, drží se madla nad hlavou |  |
| `HoldBrake`  | 2,0 | vůz zabrzdí: postava u tyče se předkloní, udělá krok a srovná se |  |
| `Validate`  | 2,2 | pípnutí karty na označovači ve voze nebo na zastávce | `SM_Karta` P |
| `Hail`  | 2,4 | mávnutí na přijíždějící spoj |  |
| `LeanRail` ↻ | 2,5 | opření o zábradlí, čekání na mostě nebo na zastávce |  |
| `CheckWatch`  | 2,6 | podívá se na hodinky |  |

**Rozhovor se zákazníkem**

| Animace | s | K čemu | V ruce |
|---|---|---|---|
| `Talk` ↻ | 2,9 | rozhovor |  |
| `Explain` ↻ | 4,0 | vysvětluje rukama, co je potřeba opravit |  |
| `Listen` ↻ | 4,0 | poslouchá a přikyvuje, ruce sepnuté před sebou |  |
| `Yes`  | 2,5 | souhlas |  |
| `No` ↻ | 2,5 | nesouhlas |  |
| `Handshake`  | 2,6 | podání ruky zákazníkovi |  |
| `Point`  | 2,0 | ukázání směru dopředu |  |
| `Complain` ↻ | 3,0 | rozčilený zákazník: rozhazuje rukama |  |
| `Think` ↻ | 4,0 | přemýšlení s rukou na bradě |  |
| `Shrug`  | 1,8 | pokrčení rameny: nevím |  |
| `Wait` ↻ | 2,5 | čekání se založenýma rukama |  |
| `HandsOnHips` ↻ | 4,0 | čekání s rukama v bok |  |
| `Phone` ↻ | 2,9 | telefonování ve stoje | `SM_Mobil` P |

**Radost a legrace**

| Animace | s | K čemu | V ruce |
|---|---|---|---|
| `Cheer`  | 2,6 | radost po splněné misi: výskok s rukama nahoru a vítězná pěst |  |
| `FistPump`  | 1,8 | krátké vítězné gesto pěstí |  |
| `ThumbsUp`  | 2,0 | palec nahoru |  |
| `Clap` ↻ | 1,6 | potlesk |  |
| `Wave`  | 2,4 | zamávání na pozdrav |  |
| `Laugh` ↻ | 2,4 | smích, chytá se za břicho |  |
| `Facepalm`  | 3,0 | plácnutí do čela, když se mise nepovede |  |
| `Bow`  | 2,6 | poklona |  |
| `Salute`  | 2,0 | zasalutování |  |
| `Stretch`  | 3,4 | protáhnutí a zívnutí po dlouhé práci |  |
| `Drink`  | 3,2 | napije se z hrnku | `SM_Hrnek` P |
| `LookAround` ↻ | 5,0 | rozhlíží se kolem sebe, hledá adresu |  |
| `Dance` ↻ | 1,0 | tanec |  |
| `RobotDance` ↻ | 4,0 | tanec robota, trhané pohyby |  |
| `AirGuitar` ↻ | 1,6 | kytara s multimetrem, taneček po misi |  |
| `Disco` ↻ | 2,0 | disko: ruka střídavě nahoru a dolů, boky do rytmu |  |

**Chodci**

| Animace | s | K čemu | V ruce |
|---|---|---|---|
| `WalkFormal` ↻ | 1,3 | klidná vzpřímená chůze, chodci v obleku |  |
| `WalkPhone` ↻ | 1,2 | chůze s očima v mobilu | `SM_Mobil` P |
| `WalkOld` ↻ | 1,7 | pomalá chůze staršího člověka s hůlkou v pravé ruce | `SM_Hulka` P |
| `WalkHurry` ↻ | 0,9 | spěchá na spoj: rychlá chůze, předklon, kouká na hodinky |  |
| `WalkBag` ↻ | 1,2 | chůze s taškou nebo kufříkem s nářadím v pravé ruce | `SM_Kufrik` P |
| `WalkHappy` ↻ | 1,2 | veselá pružná chůze po splněné misi |  |
| `WalkTired` ↻ | 1,6 | unavená chůze se svěšenými rameny |  |

### Věci v ruce

`SM_Multimetr`, `SM_Hrot_L` a `SM_Hrot_R` jsou podrobnější (pro pohled zblízka, 2,5 až 4 tisíce trojúhelníků), jména, umístění i kosti zůstaly. Nově `SM_Rozvadec`: otevřená rozvodnice 40×56×11 cm (asi 15 tisíc trojúhelníků), počátek vzadu dole uprostřed, čelo ve stejném směru jako postava, nepřipíná se na kost. Do scény ji zatím nic neumisťuje.

`rekvizity/SM_*.fbx` jsou vymodelované v prostoru postavy přesně tam, kde by v klidové póze byly v ruce. Není potřeba nic ručně posouvat: rodič je kost
z `v_ruce` a místní transformace je inverze klidové transformace té kosti v prostoru postavy. Platí pro všechny skiny.

```cpp
const FReferenceSkeleton& RS = Mesh->SkeletalMesh->GetRefSkeleton();
const FTransform Klid = FAnimationRuntime::GetComponentSpaceTransformRefPose(RS, RS.FindBoneIndex(TEXT("hand_r")));   // Animation/AnimationRuntime (modul Engine)
Vec->AttachToComponent(Mesh, FAttachmentTransformRules::KeepRelativeTransform, TEXT("hand_r"));
Vec->SetRelativeTransform(Klid.Inverse());
```

V three.js: `vec.applyMatrix4(skeleton.boneInverses[skeleton.bones.indexOf(kost)]); kost.add(vec)`.

### Kde má co stát

`okoli_cm` v `animace.json` říká, kam vůči postavě patří stěna, tyč, volant nebo žebřík (cm, postava čelem k +Y, +X je její levá ruka, počátek mezi chodidly).
`SM_Zebrik` se nepřipíná k ruce, stojí ve světě: na začátku smyčky `LadderUp` je první příčka 15 cm nad počátkem postavy a další po 28 cm.
Hra postavu během jedné smyčky (1,2 s) plynule zvedne o 56 cm, u `LadderDown` sníží. `LadderWork` stojí na stejných příčkách, takže se dá přepnout bez skoku.

## glTF pro HTML verzi

Metry, Y nahoru, postava čelem k +Z. Vyzkoušeno s three.js r128 a `GLTFLoader` z `v2/hra/lib`, nepotřebuje žádný dekodér. Animace jsou jen kostra
(84 klipů, 1,8 MB) a hrají na libovolné postavě, protože se kosti jmenují stejně.

```js
const animace = {}; (await nacti("gltf/animace.glb")).animations.forEach(k => animace[k.name] = k);
const postava = (await nacti("gltf/SK_Technik.glb")).scene, mix = new THREE.AnimationMixer(postava);
postava.traverse(o => { if (o.isMesh) o.frustumCulled = false; });
mix.clipAction(animace.Measure).play();                       // plynulý přechod: nova.reset().fadeIn(.2).play(); stara.fadeOut(.2)
// věc do ruky podle v_ruce v animace.json
const kost = sk.bones.findIndex(b => b.name === "hand_r"), vec = rekvizity.getObjectByName("SM_Sroubovak").clone();
vec.matrixAutoUpdate = false; vec.matrix.copy(sk.boneInverses[kost]); sk.bones[kost].add(vec);      // sk = SkinnedMesh.skeleton
```

Víc stejných postav najednou: `SkeletonUtils.clone`. Vlasy a obočí mají `alphaMode: MASK`, s vyhlazováním jim pomůže `material.alphaToCoverage = true`.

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
UAL1=…/AL_Standard.fbx UAL2=…/UAL2_Standard.glb blender -b -P zdroj/animace.py   # vše, nebo -- Wave Cheer jen vybrané
blender -b -P zdroj/pomucky.py                     # nářadí do rukou
blender -b -P zdroj/sestav.py -- elektrikar        # model a textury (id z postavy.py, může jich být víc)
blender -b -P zdroj/nahled.py -- elektrikar nahledy/elektrikar.png front 768 1024 32 - alfa   # obrázek do obchodu
blender -b -P zdroj/katalog.py
blender -b -P zdroj/arch.py -- energetik arch.png Measure:-35:1.3 LadderUp:-140   # kontrolní arch animací
blender -b -P zdroj/over.py                        # kontrola zpětným importem
GLTFPACK=…/gltfpack blender -b -P zdroj/gltf.py    # glTF pro HTML verzi (npm gltfpack)
```

## Licence

| Co | Autor | Licence |
|---|---|---|
| těla, kůže, oblečení, vlasy | MakeHuman a jeho komunita, balíčky označené CC0 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| základ animací | Quaternius, Universal Animation Library 1 a 2 (Standard) | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| robot, přilby, opasky, vesty, brnění, batohy, potisky a další doplňky | vlastní, vznikají skriptem (`robot.py`, `doplnky.py`, `skorapka.py`) | součást projektu |

Novější pohyby (`zdroj/tvorba.py`) jsou vlastní: skládají se z klipů Quaternius a z cílů pro ruce a nohy. Klipy z knihovny Meshy (přes Higgsfield) tu nejsou, její [podmínky](https://help.meshy.ai/en/articles/900000394-animation-library-motion-and-ai-identifiers-what-your-license-covers) nedovolují použít je na jiných postavách ani zveřejnit samostatně.

CC0 nevyžaduje uvedení autora a dovoluje šíření ve hře. Assety od Epicu tu nejsou.
