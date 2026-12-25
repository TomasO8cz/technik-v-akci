# Filmové scény

Krátké scény s postavami ze hry. **Úvod k načítání**: žák se za 54 sekund dozví, kdo je, co ve hře dělá a co se naučí (Tomáš ho schválil 25. 12.). **Úvody kapitol**: asi půl minuty před každou kapitolou, s hlasy z hotového dabingu. **Finále**: závěrečný film po poslední kapitole.

| Cesta | Obsah |
|---|---|
| `uvod/uvod.mp4` | celá scéna pro UE: 1280 × 720, 24 snímků/s, H.264 + AAC, s hlasem, 20 MB |
| `uvod/uvod_smycka.mp4` | čekací smyčka 9 s bez zvuku: noční Brno, sněží, občas projede šalina |
| `uvod/uvod.json`, `uvod/uvod.vtt` | titulky s časy (`od`, `do` v sekundách), v JSON i začátky namluvených vět |
| `uvod/uvod.jpg` | obrázek, než se video rozběhne |
| `uvod/hlas/` | deset vět šéfové Marty zvlášť a jejich texty |
| `uvod/scena.json` | střihový plán: záběry, prolnutí, hlasitosti, kde začíná která věta |
| `web/` | totéž pro HTML hru v 854 × 480: scéna 4 MB, smyčka 0,5 MB, a přehrávač `uvod.js` |
| `kapitoly/<id kapitoly>.mp4` | úvody kapitol pro UE: 1280 × 720, s hlasy; vedle `.json` a `.vtt` titulky, `.jpg` obrázek |
| `web/kapitoly/` | totéž pro HTML hru v 640 × 360, asi 1,1 MB na film, dohromady 34 MB |
| `kapitoly/finale.mp4`, `web/kapitoly/finale.*` | finále, stejné formáty jako úvody |
| `klienti.json` | kdo je který zákazník: kapitola, klíč postavy, model z `ue/postavy` a barvy |
| `zdroj/kapitoly/` | scénáře, zadání záběrů a sestřih úvodů kapitol |
| `zdroj/sestrih.py` | sestřih z původních záběrů |
| `zdroj/zadani.json` | zadání, podle kterých záběry vznikly |

V obraze není žádný text ani logo. Titulky kreslí hra, takže jdou opravit bez nového videa. Verze bez hlasu a původní záběry jsou v souborech projektu ve složce `film`.

## Jak se to má chovat

1. Scéna běží, jakmile se začne načítat, a přes ni je vidět průběh načítání.
2. **Přeskočit** jde kdykoli. Když ještě není načteno, scéna přejde do smyčky. Když už načteno je, hra začne.
3. Scéna dohraje dřív, než je hra načtená: navazuje smyčka. První snímek smyčky je přesně další snímek po konci scény, takže střih není vidět, a smyčka stejně plynule navazuje sama na sebe.
4. Hra se načte dřív, než scéna dohraje: tlačítko se změní na **Hrát**, scéna běží dál a na jejím konci hra začne sama.
5. Hrát nejde dřív, než je opravdu načteno všechno.
6. Kdo scénu jednou viděl, dostane příště rovnou smyčku. Celá scéna patří i do menu.

## Úvody kapitol

Hotové jsou všechny: 29 úvodů a finále, dohromady 15 minut. **Židenice** (kapitola 1, 42 s) se pouští po scéně k načítání, až když hráč kapitolu začne. Nahrazují celý její rozhovor; druhá replika (`06-uvod-1`, představení Viktora) ve filmu záměrně není, totéž už řekla Marta při načítání. **Chybějící film není chyba**: hra v tom případě přehraje rozhovor.

1. Film **nahrazuje úvodní rozhovor kapitoly** (`uvod` v `ue/obsah/kapitoly/<id>.json`). Hlasy v něm jsou nahrávky právě z tohoto rozhovoru, proto ho hra po filmu ani po přeskočení znovu nepouští.
2. Výjimka je **Slatina**: film používá jen první tři repliky, `01-uvod-0` až `01-uvod-2`. Zbytek původních nahrávek pokračuje po filmu jako dosud.
3. Přeskočit jde kdykoli. Film nemá průběh načítání ani smyčku, po konci kapitola pokračuje.
4. Titulky (`titulky` v JSON) mají u každé věty jméno mluvčího (`jmeno`). Kreslí je hra, v obraze nejsou. Pole `hlas` říká, které nahrávky z dabingu ve filmu zní.
5. **Zákazník ve hře má vypadat jako ve filmu.** `klienti.json` říká, který model a barvy použít: `clovek` je id z `ue/postavy` a `barvy` jsou v pořadí vlasy, vrch, spodek, doplněk.
6. **Finále** (`finale`) se pouští po splnění poslední mise v Brně-středu a nahrazuje závěrečný rozhovor `zaver` v `29-brno-stred.json`. Zapojuje se stejně jako úvod kapitoly, jen s `id: 'finale'`. Závěry ostatních kapitol zůstávají rozhovorem.

## HTML hra

```js
import { spustUvod } from './uvod.js';
const u = spustUvod({ cesta: 'film/', scena: 'uvod', onKonec: () => hra.start() });
u.prubeh(0.4, 'mapa');   // 0 až 1, volat během načítání
u.nacteno();             // všechno je připravené
u.chyba('Hru se nepodařilo spustit.');
```

`uvod.js` nemá závislosti a dělá všechno z předchozího seznamu, i titulky, klávesy Esc, Enter a mezerník a tlačítko zvuku. Do složky `cesta` patří `uvod.mp4`, `uvod_smycka.mp4`, `uvod.json` a `uvod.jpg`. Prohlížeč pustí zvuk jen po kliknutí; bez něj se scéna rozjede ztlumená a nabídne **Zapnout zvuk**. Nejlepší je proto spouštět načítání tlačítkem v menu. Když video nejde přehrát, zůstane obrázek a průběh a hra se normálně načte. `vzdy: true` přehraje scénu i tomu, kdo ji už viděl (tlačítko v menu).

Úvod kapitoly:

```js
import { spustKapitolu } from './uvod.js';
spustKapitolu({ cesta: 'film/kapitoly/', id: '05-bosonohy', nazev: 'Kapitola 2 · Bosonohy', onKonec: () => mise.start() });
```

`onKonec` přijde právě jednou: po dohrání, po přeskočení i tehdy, když film chybí nebo nejde přehrát. Hra v jednom HTML souboru předá místo `cesta` vložená data: `zdroje: { film, obrazek, titulky }`, u úvodu navíc `smycka`.

Vyzkoušeno v Chromiu: přeskočení, čekání ve smyčce, načtení během scény, načtení ve smyčce, konec scény bez načtení a šířka telefonu; u kapitol titulky se jménem, konec, přeskočení a chybějící film. V Safari a na skutečném telefonu ne.

## UE hra

Soubory `uvod.mp4` a `uvod_smycka.mp4` patří do `Content/Movies`, tam se do sestavené hry přibalí samy. Dvě cesty, podle toho, co při načítání běží:

- **Načítá se až po otevření mapy** (postupné stavění města, mise a modely): celoobrazovkový widget se dvěma `MediaPlayer` (scéna, smyčka s `Looping`). Smyčku otevřít předem (`OpenSource`, `PlayOnOpen` vypnuté) a pustit v `OnEndReached` scény nebo po přeskočení. Titulky kreslit z `uvod.json` podle `GetTime`. Vstup hráče a simulaci povolit až po načtení.
- **Blokující načítání mapy**: modul `MoviePlayer`, `FLoadingScreenAttributes` s `MoviePaths` = `uvod`, `uvod_smycka` a `PlaybackType = MT_LoadingLoop`, který přehraje seznam a poslední video opakuje, dokud se načítá. Titulky tu musí být ve `WidgetLoadingScreen`.

V UE to zatím nikdo nezkoušel, zapojení dělá UE vlákno.

## Nová scéna nebo jiný text

Záběry jsou z Higgsfieldu (Muse Video 2.0, 720p). Postavy drží podobu díky obrázkům z našich modelů, které se k zadání přidají: Marta, Viktor, kapitán Rys (`Muz04` s barvami `4a2f1e:d2691e:3b4252:84cc16`), šalina, její interiér, vidlice a schéma. V zadání musí být výslovně, co má být vypnuté a jak vypadá schematická značka, jinak model kreslí nesmysly (americká vidlice, svítící topidlo bez proudu).

```
python3 zdroj/sestrih.py uvod/scena.json <složka se záběry> <výstup>
```

Úvody kapitol se skládají jinak, popis je na začátku skriptů v `zdroj/kapitoly/`: `scenare.py` říká, která replika z dabingu zazní v kterém záběru, `davka.py` z toho udělá zadání pro Higgsfield, `sestrih.py` spojí záběry s hlasy a `export.py` vyrobí obě velikosti a titulky. Nic se nenamlouvá znovu. V `opravy.json` jsou ruční zásahy do střihu. `blik.py` kontroluje, že obraz nikde neblikne víc než třikrát za sekundu (kvůli fotosenzitivní epilepsii); všech 30 filmů má nejvýš 2 záblesky za sekundu.

**Pozor na kredity.** Muse Video 2.0 je zdarma jen do denního přídělu, který patří k nákupu tarifu. Po jeho vyčerpání se bez varování účtuje 1 kredit za sekundu videa. Posílat proto malé dávky a po každé přečíst historii kreditů. Denní příděl byl v prosinci 2026 asi 318 sekund. Utraceno: úvod k načítání 0, úvody kapitol a finále 552.

Hlas úvodu k načítání je Michaela z ElevenLabs, stejný jako u Marty v dabingu. Po změně věty nahradit mp3 a časy slov v `uvod/hlas/hlas.json` a znovu sestříhat.

## Práva

- **Obraz**: Higgsfield si na výstupy nedělá nárok, jejich použití neomezuje a dovoluje je předávat dál, uvedení autora nechce ([nápověda](https://higgsfield.ai/creator-hub/help-center/account/who-owns-my-generations-and-can-i-use-them-commercially), [podmínky](https://higgsfield.ai/terms-of-use-agreement) z 16. 12. 2026, body 4.4 a 5.5). Nesmí se vydávat za dílo člověka.
- **Označení**: původní záběry nesou značku původu C2PA. Střihem se z nového souboru ztratí, proto mají hotová videa údaj o původu v metadatech a **do titulků hry patří věta**: „Filmové scény a hlasy vytvořila umělá inteligence (Higgsfield, ElevenLabs, Supertonic).“ Supertonic namlouvá karty výkladu a jeho licence (OpenRAIL-M) přiznání umělého hlasu vyžaduje. Původní záběry se značkami zůstávají v souborech projektu.
- **Hlas**: ElevenLabs, placený tarif, stejně jako dabing v `ue/dabing`.
- Všechny postavy jsou smyšlené, z našich vlastních modelů. Šalina je bez log a nápisů.
