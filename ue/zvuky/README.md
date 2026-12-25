# Zvuky hry

Zvuky vozidel, města a hlášení zastávek pro Unreal i HTML verzi. **Ve hře zatím nejsou zapojené** – tahle složka
jsou jen soubory a popis, kdy co přehrát.

| Složka / soubor | Co v něm je |
|---|---|
| `vozidla/`, `mesto/` | WAV 32 kHz, 16 bit (mono; ruch ulice, ptáci, déšť a průjezdy stereo) |
| `katalog.json` | u každého zvuku soubor, jestli je to smyčka, délka, doporučená hlasitost (0–1), popis a zdroj |
| `hlaseni/` | WAV 16 kHz mono, hlášení po částech |
| `hlaseni.json` | název zastávky, linka, cíl → soubor; pod `texty` je, co který soubor říká |
| `web/` | totéž v MP3 s vlastním `katalog.json` a `hlaseni.json` pro HTML verzi |
| `nastroje/` | skripty, které všechno vyrobí znovu |
| [`ZDROJE.md`](ZDROJE.md) | zdroje a licence |

Soubory se smyčkou (`"smycka": true`) navazují konec na začátek; v UE jim nastavit *Looping*.
Hlasitost souborů je srovnaná po skupinách, pole `hlasitost` je doporučený násobič v mixu.

## Kdy co hrát

### Servisní dodávka (`vozidla/auto/`)
| Událost | Zvuk |
|---|---|
| nastoupení | `dvere_otevrit`, `dvere_zavrit`, `start` |
| běžící motor | `motor_0820`, `_1500`, `_2300`, `_3200`: prolínat dvě sousední podle otáček, výška = otáčky / číslo v názvu |
| jízda | `valeni`: hlasitost = min(1, km/h / 60), výška 0,7–1,3 |
| vystoupení | `vypnuti`, `dvere_otevrit`, `dvere_zavrit` |
| prudké brzdění / ruční brzda | `brzdy_pisk` / `smyk` |
| klakson | `klakson` (ťuknutí), `klakson_smycka` (držení) |
| couvání, blinkr | `couvani`, `blinkr` |
| náraz | do 15 km/h `naraz_lehky`, do 40 km/h `naraz_stredni`, výš `naraz_tezky` |

Otáčky jde odvodit z rychlosti bez skutečné převodovky, např. stupně po 0–20–40–60–90 km/h a v každém
`900 + (v - od) / (do - od) * 2200`.

### MHD
| Událost | Šalina (`tramvaj/`) | Trolejbus (`trolejbus/`) | Autobus (`autobus/`) |
|---|---|---|---|
| stojí | `stani` | `stani` | `motor_0650` nebo `stani_nahravka` |
| jede (řídí hráč) | `pohon` + `valeni` | `pohon` + `valeni` | `motor_1200`/`_1800` + `valeni` |
| rozjezd (cizí vůz) | `rozjezd` | `rozjezd` | `rozjezd` |
| zastavení (cizí vůz) | `brzdeni` | `brzdeni` | `brzdeni`, pak `vzduch_brzda` |
| cesta uvnitř vozu | `jizda_nahravka` | `pohon` + `valeni` | `jizda_nahravka` |
| navíc | `oblouk`, `zvonek` | `jiskreni` (náhodně, zřídka) | |

`pohon` je nahraný pro 30 km/h: výška = 0,3 + 0,7 · km/h / 30 (meze 0,3 až 2), hlasitost od nuly při stání.
Dveře všech vozů jsou v `vozidla/mhd/`: `dvere_otevrit`; před zavřením `dvere_signal`, potom `dvere_zavrit`.

### Město (`mesto/`)
| Kde / kdy | Zvuk |
|---|---|
| rušné ulice | `ulice` |
| parky a vedlejší ulice | `mesto_vzdalene` + `ptaci` |
| déšť | `dest`, občas `hrom` |
| auto projede kolem hráče | náhodně `prujezd_1` až `_4` |
| přechod se semaforem | `semafor_stuj` na červenou, `semafor_volno` na zelenou |
| chůze a běh | `krok_dlazba_1`–`6` (chodník, silnice), `krok_sterk_1`–`6` (tráva, štěrk); střídat náhodně |

Doporučený doslech: kroky 15 m, motory a valení 40 m, klakson a zvonek 100 m.

## Hlášení zastávek

Skládá se z částí s mezerou asi 0,15 s. Klíče v `hlaseni.json` jsou přesně názvy a čísla z `ue/dpmb/dpmb.json`
(i s nezlomitelnou mezerou), takže stačí hledat podle `zastavky[].nazev`, `linky[].cislo` a `vzory[].cil`.

| Chvíle | Co přehrát |
|---|---|
| nástup / otevření dveří ve výchozí zastávce | `gong`, `linky[číslo]`, `smery[cíl]` |
| po rozjezdu | `gong`, `spolecne.pristi_zastavka`, `zastavky[příští]` |
| příjezd do zastávky | `zastavky[název]` |
| příjezd na konečnou | `zastavky[název]`, `spolecne.konecna` |
| před zavřením dveří (nepovinné) | `spolecne.dvere` |

`gong` je `hlaseni/gong.wav` z `katalog.json`. Další věty v `spolecne`: `na_znameni`, `prestup_vlak`, `revize`,
`uvolnete`. Která zastávka je na znamení, data DPMB neříkají.

## HTML verze (`web/`)

Cesty v `web/katalog.json` a `web/hlaseni.json` jsou relativní k `web/`. U smyček je `smycka: [od, do]` v sekundách:

```js
src.loop = true; [src.loopStart, src.loopEnd] = z.smycka; src.start(0, src.loopStart);
```

## Výroba

```bash
pip install piper-tts numpy scipy py7zr     # a ffmpeg v PATH
python nastroje/zvuky.py                    # vozidla a město (zdroje stáhne do .cache/)
python nastroje/hlaseni.py cs_CZ-jirka-medium.onnx
python nastroje/web.py                      # MP3 pro web
```

Výslovnost zkratek a cizích názvů je v tabulkách na začátku `hlaseni.py`.

## Co ještě není ověřené

- Nikdo to neslyšel ve hře a syntetické zvuky (motory, klakson, zvonek, pohon, semafor) neprošly lidským poslechem.
- Tramvaj a autobus jsou nahrávky z Poznaně, ne z Brna.
- Rytmus signálů pro nevidomé (1,5 Hz a 8 Hz) není ověřený proti technickým podmínkám.
