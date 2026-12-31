# Úspěchy a hodnosti (`uspechy.json`)

Data jsou společná pro HTML i UE verzi. Hra v nich nic nepočítá „natvrdo“:
úspěch se odemkne, jakmile `metrika >= cil`.

Pole úspěchu: `id` (neměnit, je v uloženém postupu), `kategorie`, `nazev`, `popis`, `metrika`,
`cil`, `odmena` (herní Kč), `body` (do hodnosti), volitelně `parametr` a `skin` (odemkne se zdarma,
id z `ue/postavy/katalog.json`). Hodnost je poslední položka `hodnosti` s `od <= součet bodů`.

| metrika | co počítá |
|---|---|
| `mise` | dokončené mise |
| `kapitoly` | kapitoly se všemi misemi a složenou zkouškou |
| `blok` | 1, když jsou hotové všechny kapitoly bloku `parametr` (pole `blok` v učivu) |
| `zkousky_plny_pocet` | kapitoly s nejlepší zkouškou 10/10 |
| `spravne`, `nej_serie` | správné odpovědi celkem a nejdelší série |
| `opravene` | otázky, které jednou nevyšly a později ano |
| `karty` | zobrazené karty výkladu |
| `km_auto`, `km_pesky`, `km_cestujici` | ujeté a uražené kilometry (přesuny z mapy se nepočítají) |
| `nej_bez_nehody_km` | nejdelší úsek řízení (dodávka i MHD) bez nárazu |
| `km_v_limitu` | km dodávkou nejvýš 3 km/h nad povolenou rychlostí |
| `zastavky_rizeni`, `nej_serie_nacas` | zastávky obsloužené jako řidič a nejdelší série načas (do 90 s) |
| `typy_rizene` | kolik z tram / trolejbus / bus hráč obsloužil |
| `linky` | různé linky, na kterých hráč jel |
| `casti` | městské části, kde hráč urazil aspoň 100 m |
| `zastavky_navstivene` | různé zastávky, k nimž se dostal na 30 m |
| `hodiny` | aktivní herní čas (skryté okno a nečinnost nad 3 minuty se nepočítá) |
| `nej_dny_v_rade` | nejdelší řada dní po sobě, kdy se hrálo |
| `skiny_koupene` | vlastněné skiny bez dvou výchozích |
| `vydelano` | všechny vydělané peníze včetně odměn |

Ze starého uložení se dopočítá, co v něm je: mise, zkoušky (jen nejlepší výsledek), odpovědi, karty,
skiny a odhad výdělku (zůstatek + ceny skinů). Čas a kilometry se měří až od nové verze.
