# Učivo do hry (29 kapitol = 29 městských částí)

Jedna městská část = jedna kapitola = jedno téma 3. ročníku elektro oborů. Přehled všech 29 je v `osnova.yaml`.

| Složka | Co v ní je |
|---|---|
| `zdroj/NN-*.yaml` | texty kapitol, **tady se píše a opravuje** |
| `kapitoly/NN-*.json`, `index.json` | data pro hru, vyrábí je skript, ručně neupravovat |
| `nastroje/` | skripty |

## Stav kapitol

| Kapitoly | Napsáno | Výpočty (skript) | Otázky naslepo | Odborná korektura |
|---|---|---|---|---|
| 1 Slatina | převzato z webové hry (v2) | ano | ne | ne |
| 2 až 10 | ano | ano | ano, 270 z 270 | ano, připomínky zapracované |
| 11 až 14 | ano | ano | ano, 120 z 120 | **ne** |
| 15 až 29 | **ne**, jen osnova | | | |

„Otázky naslepo“: nezávislá kontrola odpověděla na všechny otázky bez klíče a výsledek se porovnal s klíčem.
Po těchto kontrolách se některé špatné možnosti přeformulovaly, nové znění už podruhé naslepo neprošlo.
V kapitolách 2 a 4 je správná odpověď pořád častěji nejdelší, než by odpovídalo náhodě.
Kontroly i korekturu dělala AI podle zdrojů uvedených u kapitol. Placené normy ČSN nebyly k dispozici v plném znění.
Před použitím ve výuce má texty přečíst učitel elektro předmětů. O vhodnosti pro výuku rozhoduje škola.

## Skripty

```
python3 ue/obsah/nastroje/sestav.py               # zdroj -> JSON a všechny kontroly
python3 ue/obsah/nastroje/sestav.py --kontrola    # jen kontrola, nic nezapíše
python3 ue/obsah/nastroje/naslepo.py vypis 11 14 SLOZKA   # otázky bez klíče
python3 ue/obsah/nastroje/naslepo.py porovnej SLOZKA      # porovná odpovedi-NN.txt s klíčem
```

## Poznámky pro hru

- `spravna` je vždy 0, možnosti míchá hra.
- Jediná značka v textech je `<b>…</b>`.
- `cas` u otázky je doporučený počet sekund.
- `kroky[].tema` prázdné znamená kterékoli téma z `mise.temata`.
- `id` kapitol, misí a otázek se nemění, texty se mohou po korektuře upravit.
- Úvod kapitoly 1 zmiňuje klávesu N, minimapu a modré příručky z webové hry.

## Pravidla pro texty

- Normy se uvádějí bez čísla edice, otázky se neptají na limity, které se často mění.
- Firmy a postavy jsou smyšlené, ulice skutečné.
- Špatné možnosti jsou uvěřitelné omyly podobné délky jako správná odpověď.
- Oslovení hráče je bez rodu.
- Omyl, který v rozhovoru řekne Viktor, musí někdo hned opravit.
