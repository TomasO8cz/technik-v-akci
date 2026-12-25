# Dabing hry

Nahrávky ke všem replikám, které ve hře dosud hlas neměly: 2 218 souborů ve 29 kapitolách. Dřívějších 112 nahrávek 1. kapitoly (`v2/hra/voice`) zůstává beze změny.

K tomu je namluvených všech 627 karet výkladu (viz „Karty výkladu“).

| Cesta | Obsah |
|---|---|
| `master/<id>.mp3` | mp3 44,1 kHz mono 64 kb/s, stejný formát jako `v2/hra/voice`, hlasitost kolem -17 LUFS |
| `web/<id>.mp3` | menší verze pro web a HTML hru: mp3 22,05 kHz mono 32 kb/s |
| `katalog.json` | `repliky` a `karty`: id, kapitola, postava, hlas, text, namluvené znění a délka; přehled hlasů |
| `pripravit.py` | zapojí dabing do dat UE hry |
| `zdarma.py` | namluví texty zdarma na počítači (Supertonic 3, hlas F4) |

Id repliky: `06-uvod-0`, `06-zaver-1`, `06-m1-problem`, `06-m1-rozhovor-3`, `06-m1-krok-0`, `06-m1-dokonceno-0` (číslování od nuly, číslo na začátku je z id kapitoly, ne pořadí).

Texty jsou z `ue/obsah` (PR #1, commit `e412872`) a shodují se s větví `ue5` ve stavu `a79980c`. Čísla, jednotky a zkratky jsou v poli `mluveno` rozepsané slovy.

## Zapojení do UE

1. Po `Tools\sync_data.py` spustit ze složky `ue`: `.venv\Scripts\python dabing\pripravit.py`. Převede nahrávky na WAV do `Content\Data\voice` a doplní `hlas` k replikám v `Content\Data\obsah`. Učivo v `ue/obsah` nemění. `sync_data.py` složku `obsah` pokaždé přepíše, takže `pripravit.py` se musí pustit po každé synchronizaci. Nejjednodušší je přidat jeho volání na konec `sync_data.py`.
2. Zadání zakázek a kroky mají klíč nahrávky v kódu hry od commitu `a79980c`, v C++ už nic dodělávat netřeba.
3. WAV zabere v nainstalované hře přes půl gigabajtu (22,05 kHz, 16 bit). Menší kmitočet jde zadat přes `--rate`; úspornější by bylo naučit hru přehrávat komprimovaný zvuk.

`pripravit.py` je vyzkoušený na kopii dat (všech 2 330 replik má klíč i nahrávku), v běžící hře dabing zatím nikdo neslyšel.

## Karty výkladu

Klíč nahrávky je id karty (`06-va2`, `mini-pravidla`), čte se jen pole `text`. Texty jsou z `ue/obsah/dabing_vyklad.json` (PR #1, commit `07645a5`). Karty vypráví šéfová Marta, ale dvěma hlasy, protože kredity ElevenLabs nevystačily na všechny:

| Část | Hlas | Karet |
|---|---|---|
| minihry, kapitoly 1 až 6 (pořadí hraní) | Marta, ElevenLabs | 132 |
| kapitola 7 (Maloměřice), karty `11-va*` a `11-vb*` | Marta, ElevenLabs | 14 |
| kapitola 7, karty `11-vc*`, a kapitoly 8 až 29 | Supertonic 3, hlas F4 | 481 |

V katalogu mají karty druhým hlasem `"nahradit_martou": true`. Po obnově kreditů 14. 1. 2027 je jde namluvit Martou (asi 137 000 znaků, zhruba 70 000 kreditů, tarif má měsíčně 128 541).

`pripravit.py` převede karty na `Content\Data\voice\<id>.wav` spolu s replikami. Do JSON nic nedoplňuje, hra si nahrávku najde podle id karty. Kartu se změněným textem nepřevede a vypíše ji. Zobrazování a přehrávání karet musí umět sama hra.

Supertonic občas zopakuje kus věty nebo se zadrhne. Všech 627 karet se proto přepsalo zpátky na text (faster-whisper large-v3-turbo) a porovnalo se zněním; karty zdarma s nálezem jsou namluvené znovu. Drobnost, kterou přepis nezachytí, se ještě může někde najít, nahrávky nikdo celé neposlechl.

Supertonic se dá pustit znovu: `python zdarma.py --katalog` dorobí chybějící karty z katalogu a každou takto zkontroluje. Nainstaluje se `pip install supertonic==1.3.1 soundfile imageio-ffmpeg faster-whisper`.

## Když se změní text učiva

`pripravit.py` porovná texty s katalogem. Změněnou repliku do hry nezapojí a vypíše její id, takže stačí znovu namluvit jen ty vypsané.

## Co nadabované není

Otázky a možnosti v kvízu (hra je nepřehrává), příklady a vysvětlení po odpovědi, hlášky při chybě v minihrách, oznámení o odměně a hlášení zastávek (ta jsou v `ue/zvuky`).

## Hlasy

Hlasy replik jsou z knihovny ElevenLabs. Výjimkou je hráč: mluví hlasem „PTK“, klonem, který už byl v účtu a mluví hráče i v 1. kapitole. Nový hlas se neklonoval.

| Hlas | Postavy | Replik |
|---|---|---|
| PTK (klon v účtu) | Ty (technik) | 1046 |
| Alex | Viktor Zámek | 361 |
| Michaela | Šéfová Marta | 141 |
| Jana | Alena, Dana, Lucie | 48 |
| Jan | Pan Beneš, Pan Dvořák, Vašek, Zdeněk | 41 |
| Anna | Alena Malá, Ing. Soňa, Radka | 40 |
| Anet | Eliška, Jana, Mia, Tereza | 39 |
| Tomáš Nikl | Mistr Novotný, Pan Vrba, Profesor Brázda, Vodohospodář Ota | 36 |
| Katty | Bára, Klára, Nela | 34 |
| Katy | Alena, Ing. Hana, Ing. Věra, Kamila | 33 |
| Markéta | Hana, Lenka, Paní Jelínková, Zuzana | 32 |
| Jakub | Hasič Marek, Kapitán Rys, Ota | 31 |
| Eva | Inspektorka Nováková, Iva, Kapitánka Dana, Zdena | 28 |
| Hana | Iveta, Paní Hrubá, Paní Kučerová, Paní Růža | 27 |
| Honza Natural | Radek, Skladník Milan, Vojta | 26 |
| Honza Natural Warm | Igor, Pan Benda, Pan Horák, Pan ředitel Kos, Tonda | 25 |
| Mirek | Bohdan, Dr. Havel, Pavel | 25 |
| Martin | Filip, Matěj | 24 |
| Bedřich | Bohouš, Kurátor muzea Vlk, Mistr Kolář | 21 |
| Kuba | Honza, Milan, Ondra, Tonda | 21 |
| Laco | Luboš, Pan Rychlík (taxikář), Pekař Vojta | 19 |
| Kami | Míla | 18 |
| Daniel | Jirka, Kryštof, Tonda | 17 |
| Iveta | Paní Olga, Paní Rozálie, Vlasta | 16 |
| Kristýna | Ing. Šťastná, Jitka | 15 |
| Romáro | Děda Jarda, Pan Vávra | 14 |
| Honza Bílek | Lojza, Pan Svoboda, Profesor Jiskra | 12 |
| Petr Clear | Admin Petr, Technik distribuce | 10 |
| Petr Gentle | Pan Plecháček, Petr | 9 |
| Jiří | Pan Šidlo | 7 |
| Eliška | Paní Bílková | 2 |

## Práva

Nahrávky vznikly v placeném tarifu Creator (model Eleven v4). Podle [nápovědy ElevenLabs](https://elevenlabs.io/docs/help-center/legal/can-i-publish-the-content-i-generate-on-the-platform) placené tarify zahrnují komerční licenci a obsah vytvořený během předplatného jde používat i dál. Platí pro to [podmínky služby](https://elevenlabs.io/terms-of-use-eu) a zásady zakázaného použití.

Druhý hlas karet je [Supertonic 3](https://huggingface.co/Supertone/supertonic-3), přednastavený hlas F4, licence [OpenRAIL-M](https://huggingface.co/Supertone/supertonic-3/blob/main/LICENSE). Autor modelu si na nahrávky nečiní nárok, ale licence zakazuje mimo jiné vydávat strojový obsah bez přiznání, že je strojový. **Do titulků hry proto patří věta „Hlasy vytvořila umělá inteligence (ElevenLabs a Supertonic 3).“**
