# Dabing hry (ElevenLabs)

Nahrávky ke všem replikám, které ve hře dosud hlas neměly: 2 218 souborů ve 29 kapitolách. Dřívějších 112 nahrávek 1. kapitoly (`v2/hra/voice`) zůstává beze změny.

| Cesta | Obsah |
|---|---|
| `master/<id>.mp3` | mp3 44,1 kHz mono 64 kb/s, stejný formát jako `v2/hra/voice`, hlasitost kolem -17 LUFS |
| `web/<id>.mp3` | menší verze pro web a HTML hru: mp3 22,05 kHz mono 32 kb/s |
| `katalog.json` | ke každé replice id, kapitola, sekce, pořadí, postava, hlas, text, namluvené znění a délka; přehled hlasů |
| `pripravit.py` | zapojí dabing do dat UE hry |

Id repliky: `06-uvod-0`, `06-zaver-1`, `06-m1-problem`, `06-m1-rozhovor-3`, `06-m1-krok-0`, `06-m1-dokonceno-0` (číslování od nuly, číslo na začátku je z id kapitoly, ne pořadí).

Texty jsou z `ue/obsah` (PR #1, commit `e412872`) a shodují se s větví `ue5` ve stavu `a79980c`. Čísla, jednotky a zkratky jsou v poli `mluveno` rozepsané slovy.

## Zapojení do UE

1. Po `Tools\sync_data.py` spustit ze složky `ue`: `.venv\Scripts\python dabing\pripravit.py`. Převede nahrávky na WAV do `Content\Data\voice` a doplní `hlas` k replikám v `Content\Data\obsah`. Učivo v `ue/obsah` nemění. `sync_data.py` složku `obsah` pokaždé přepíše, takže `pripravit.py` se musí pustit po každé synchronizaci. Nejjednodušší je přidat jeho volání na konec `sync_data.py`.
2. Zadání zakázek a kroky mají klíč nahrávky v kódu hry od commitu `a79980c`, v C++ už nic dodělávat netřeba.
3. WAV zabere v nainstalované hře přes půl gigabajtu (22,05 kHz, 16 bit). Menší kmitočet jde zadat přes `--rate`; úspornější by bylo naučit hru přehrávat komprimovaný zvuk.

`pripravit.py` je vyzkoušený na kopii dat (všech 2 330 replik má klíč i nahrávku), v běžící hře dabing zatím nikdo neslyšel.

## Když se změní text učiva

`pripravit.py` porovná texty s katalogem. Změněnou repliku do hry nezapojí a vypíše její id, takže stačí znovu namluvit jen ty vypsané.

## Co nadabované není

Otázky a možnosti v kvízu (hra je nepřehrává), oznámení o odměně a hlášení zastávek (ta jsou v `ue/zvuky`).

## Hlasy

Hlasy jsou z knihovny ElevenLabs. Výjimkou je hráč: mluví hlasem „PTK“, klonem, který už byl v účtu a mluví hráče i v 1. kapitole. Nový hlas se neklonoval.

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
