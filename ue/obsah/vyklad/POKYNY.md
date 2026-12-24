# Výklad před otázkou a vysvětlení po ní

Zadání: **každá otázka, kterou hra položí, musí být předem vysvětlená. Po špatné odpovědi se důkladně vysvětlí, co je správně a proč.**
Pro každou kapitolu je tu jeden soubor `NN-id.yaml`. Vzorem je `06-zidenice.yaml`.

```yaml
karty:
  va1:                       # v + písmeno tématu (a = první téma v otázkách) + číslo
    nazev: "Ohmův zákon"     # do 45 znaků
    text: "…"                # výklad, který před otázkou řekne šéfová Marta, 2 až 5 vět, do 400 znaků
    priklad: "…"             # nepovinný, do 240 znaků, s JINÝMI čísly než v otázkách
otazky:
  a01:                       # id otázky bez čísla kapitoly
    karty: [va2, va3]        # 1 až 3 karty, které hráč musí znát, aby uměl odpovědět
    proc: "…"                # důkladné vysvětlení správné odpovědi, 90 až 460 znaků
    postup: ["…", "…"]       # u výpočtů povinný, 2 až 5 kroků po nejvýš 150 znacích
    omyly: ["…", "…", "…"]   # proč neplatí jednotlivé špatné možnosti, ve stejném pořadí jako v n:, do 200 znaků
```

## Karty (výklad před otázkou)

- Hra ukáže kartu těsně před otázkou, která ji potřebuje. **Kdo si přečte karty otázky a přemýšlí, musí umět odpovědět**, i když o tématu nikdy neslyšel. Každý pojem, vzorec, hodnota, zkratka nebo fakt, na který se otázka ptá, musí na kartě být.
- Karta učí pravidlo a důvod, neprozrazuje větu z odpovědi. U výpočtů je vzorec, význam písmen, převod jednotek a příklad s jinými čísly.
- 4 až 7 karet na téma. Jedna karta = jedna myšlenka. Když ji potřebuje víc otázek, je to dobře. Karty řaď tak, jak se látka učí.
- Text čte nahlas hlas Marty: krátké mluvené věty, žádné závorky v závorkách, žádné odrážky. Důležité pojmy v `<b>…</b>`.
- Marta mluví k technikovi (hráči) tykáním. Karta nesmí navazovat na jinou kartu slovy „jak jsme si řekli“.

## Vysvětlení po odpovědi

- `proc`: první věta řekne celou správnou odpověď vlastní větou. Potom proč to tak je, z jakého principu to plyne, případně k čemu je to v praxi. Ne jen vzorec. Hráč už viděl kartu, tak ji neopisuj, vysvětluj na téhle otázce.
- `postup`: co známe, vzorec, dosazení s jednotkami, výsledek. Poslední krok obsahuje výsledek přesně tak, jak je ve správné možnosti.
- `omyly`: ke každé špatné možnosti konkrétně, proč neplatí, u čísel jakou chybou vyjde, u pojmů co to je doopravdy. Nesmí tvrdit nic nepravdivého o jevu, který popisuje. Ověř dopočítáním, že udávaná chyba k tomu číslu opravdu vede. Když k němu nevede žádný rozumný postup, řekni, o kolik je vedle a proč to nemůže být.
- Vychází se z pole `v` u otázky ve `zdroj/`, nic užitečného z něj se nesmí ztratit.

## Jazyk

- Správná a přirozená čeština pro patnácti až osmnáctileté. Krátké věty, žádná úřední řeč.
- **Bez rodu hráče:** ne „zapomněl jsi“, ale „když zapomeneš“. Neodkazovat na pořadí možností, hra je míchá.
- Typografie: „české uvozovky“, desetinná čárka, mezera po tisících (2 300), znak minus −, násobení ·, žádné tři tečky, žádná dlouhá pomlčka, rozsahy slovy (5 až 10).
- Každá rovnost v textu se počítá skriptem. „0,75 = 75 %“ je v pořádku, „0,75 · 100 = 75 %“ hlásí chybu. Mezivýsledky zaokrouhlené piš jako „asi“.
- Normy bez čísla edice. Bezpečnostní rady musí být opatrné: pracuje se na vypnutém a ověřeném zařízení a zapojuje jen člověk s kvalifikací.
- V kapitole se nesmí objevit rozpor s rozhovory a poznámkami kapitoly ve `zdroj/`.

## Kontrola

`python3 ue/obsah/nastroje/sestav.py --jen 06` vypíše nálezy jedné kapitoly. Nesmí zůstat žádná CHYBA a upozornění jen tam, kde je důvod.
