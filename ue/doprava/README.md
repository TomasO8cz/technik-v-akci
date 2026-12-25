# Doprava

Data pro provoz ve hře. Souřadnice jsou v UE cm podle [`ue/KONTRAKT.md`](../KONTRAKT.md), výšku dopočítá hra.
Natočení `yaw` je v stupních Unrealu (0 = +X, kladně k +Y).

## Tramvajové koleje: `koleje.json`

Celá brněnská síť včetně Modřic: 176 km os kolejí, 255 výhybek proti hrotu, 110 křížení, smyčky a vozovny.
Ke všem 195 tramvajovým vzorům jízd z `ue/dpmb/dpmb.json` je trasa po konkrétních kolejích.

| Klíč | Obsah |
|---|---|
| `uzly` | `x`, `y`, `typ`: `vyhybka`, `krizeni`, `konec` (zarážka), `spoj` |
| `koleje` | úseky mezi uzly, viz níž |
| `vyhybky` | výhybky, kde se dá volit směr |
| `krizeni` | místa, kde se koleje jen kříží |
| `trasy` | trasy linek po kolejích |
| `vzory` | `{vzor, trasa}`: vzor z `dpmb.json` → index v `trasy` |

### Kolej

`body` je plochý seznam `[x0, y0, x1, y1, …]` od uzlu `a` k uzlu `b`. Je to osa koleje (rozchod 1435 mm),
už vyhlazená: mezi sousedními body se směr mění o pár stupňů a na sousední úseky navazuje bez zlomu,
takže stačí lineární interpolace.

- `smer`: 1 = jezdí se jen od `a` k `b` (brněnské trati mají koleje v obou směrech zvlášť, jezdí se vpravo),
  0 = oběma směry.
- **Stav jízdy** je `(kolej, obracene, s)`; `obracene` 1 znamená od `b` k `a`, `s` je vzdálenost v cm od místa,
  kde se na úsek vjelo.
- `dal_b` / `dal_a`: kam se dá pokračovat z konce `b` (jízda dopředu) / z konce `a` (jízda obráceně),
  jako `[kolej, obracene]`. Prázdné = konec koleje.
- `druh`: `trat`, `vozovna`, `odstavna`, `manipulacni`, `spojka`.
- `v` km/h, `delka` cm, `polomer_min` cm (nejtěsnější oblouk), `tunel`, `most`, `vrstva`, `mc`.
- `linky`: které linky tudy jedou. `zastavky`: `{zastavka, obracene, s}`, kde má v tom směru zastavit čelo vozu
  (`zastavka` je index v `dpmb.json`).

### Výhybky a řízení šaliny

Záznam výhybky: `z` = `{kolej, obracene}`, po které se k ní přijíždí; `moznosti` seřazené zleva doprava
(`kolej`, `obracene`, `smer`: `vlevo` / `rovne` / `vpravo`); `vychozi` = index nejčastěji používané větve;
`cislo` = číslo výhybky z OSM; `v` = 15 km/h přes hrot.

- Hráč místo zatáčení volí větev před výhybkou. Po najetí prvního podvozku na uzel se volba zamkne.
- Vůz si musí pamatovat projeté úseky, aby zadní články jely po stejné větvi jako první.
- Automatická šalina volbu nepotřebuje: další úsek má ve své trase.
- Výhybka se hledá podle dvojice `z`; u úseku se dvěma a více položkami v `dal_*` záznam vždy je.

### Trasy

`{linka, cil, zacatek, koleje, zastavky, s}`: `koleje` je seznam `[kolej, obracene]` po sobě, `zacatek` je
vzdálenost první zastávky od začátku prvního úseku, `s` jsou vzdálenosti zastávek v cm od té první.
Nahrazují pro šaliny pole `trasy` a `vzdalenost` z `dpmb.json`; délky se liší o jednotky procent.

### Zapojení do hry

- Šaliny vést přesně po ose koleje, **bez posunu 160 cm doprava**, který `TVATransit` dnes používá.
  Každý podvozek umístit zvlášť podle své vzdálenosti na trase.
- Kolejnice kreslit ze stejných `body`. Surová čára z OSM se v obloucích liší až o desítky centimetrů.
- Rychlost v oblouku: přibližně `v [m/s] = sqrt(0,65 · polomer_min [m])`.

### Jak přesná data jsou

- Poloha kolejí je z OpenStreetMap. Výhybky a jejich čísla také.
- Směr jízdy je ze značek v OSM a z pořadí, v jakém úseky projíždějí linky. Koleje bez linky a bez značky
  (hlavně vozovny) jsou obousměrné.
- Vyhlazení oblouků a rychlosti (50 km/h na trati, 10 ve vozovně, 15 přes hrot) jsou odhad, pokud je OSM neuvádí.
- Zatím nevyzkoušeno v Unrealu ani v prohlížeči.

## Silniční síť: `sit.json`

Všechny ulice sjízdné autem v Brně a 1,5 km za hranicí: 1 880 km, 21 tisíc úseků, z toho na 504 km je
intenzita dopravy z měření BKOM. Síť je orientovaný graf, dá se po ní hledat trasa (navigace) i řídit provoz.
Vodorovné značení tu není, to patří k mapě (`ue/mapa`); šířka silnice se počítá stejně jako tam.

`uzly` = seznam `[x, y]`. Úsek:

| Klíč | Obsah |
|---|---|
| `a`, `b` | indexy uzlů; `body` je osa silnice od `a` k `b` jako `[x0, y0, …]` (surová čára z OSM jako v mapě) |
| `sirka` | šířka vozovky v cm |
| `vpred`, `vzad` | počet pruhů od `a` k `b` a zpět (`vzad` 0 = jednosměrka), `uzka` = oba směry v jedné stopě |
| `trida`, `nazev`, `mc` | třída silnice, ulice, městská část |
| `limit`, `limit_zpet` | povolená rychlost v km/h po směru `a`→`b`; `limit_zpet` jen když je zpět jiná. To se ukazuje řidiči |
| `limit_znacka`, `obec` | `limit_znacka` = rychlost je v datech OSM (značka), jinak zákonný limit; `obec` = úsek bereme jako v obci |
| `v` | rychlost, kterou jezdí provoz a počítá navigace (většinou `limit`, na účelových cestách a neoznačených nájezdech míň) |
| `voz24`, `nakladni` | vozidel za 24 h v obou směrech a podíl nákladních v %, `voz24_odhad` = neměřeno |
| `dal_b`, `dal_a` | kam se pokračuje z konce: `[usek, obracene, "rovne"/"vlevo"/"vpravo"/"otocit", [[z pruhu, do pruhu]]]` |
| `rizeni_b`, `rizeni_a` | křižovatka na konci: `typ` `hlavni`, `dej`, `stop`, `zprava`, `semafor`, `volno`; `stop` = o kolik cm před koncem osy zastavit |
| `prechody`, `prahy` | vzdálenosti v cm od `a`: přechody pro chodce a zpomalovací prahy |
| `tunel`, `most`, `rampa`, `kruhac`, `zona30`, `jen_cil` | příznaky; `jen_cil` = vjezd jen k cíli |
| `sit` | 1 dopředu, 2 zpět, 3 obojí: směry, které leží v hlavní souvislé síti (jen tam vypouštět auta) |

**Povolená rychlost.** Kde OSM rychlost má (56 % délky sítě), platí ta. Jinde zákon: v obci 50, mimo obec 90,
silnice pro motorová vozidla 80 / 110, dálnice 130, obytná zóna 20. Hranice obcí v datech nejsou, takže
`obec` je odhad podle zástavby (zastavěné plochy a domy v OSM).

**Jednosměrky.** `vzad` 0 = smí se jen od `a` k `b`. Na tom musí stát navigace, provoz i místo, kde se objeví
auto hráče: pruh v `sit.json`, nikdy čára z mapy bez směru.

**Pruhy.** Pruh 0 je nejvíc vpravo. Jeho osa leží od osy silnice doprava po směru jízdy o
`sirka/2 − (i + 0,5) · sirka/(vpred + vzad)`; u `uzka` je to 0. „Doprava“ pro směr `(dx, dy)` v Unrealu je `(−dy, dx)`.

**Jízda.** Auto jede po pruhu do vzdálenosti `stop` před koncem, podle `rizeni` počká, a obloukem (Bézier)
přejede na začátek cílového pruhu z `dal_*`. Odbočující vlevo dává přednost protijedoucím.

**Hustota.** Počet aut na kilometr jednoho směru: `voz24 · denni_prubeh_procenta[hodina] / 100 / 2 / v`
(u jednosměrky nedělit dvěma). `denni_prubeh_procenta` je odhad typického pracovního dne.

**Navigace.** A* nad `dal_*` s cenou `delka / v` a přirážkou za odbočení; úseky `jen_cil` zdražit.
Ukázka je ve funkci `trasa` v `zkontroluj_silnice.py`.

## Semafory: `semafory.json`

185 řízených míst. `krizovatky[]`: `x`, `y`, `cyklus` (s), `posun` (s), `skupiny`, `navestidla`.

- Skupina `{id, typ: auta/chodci, zelena: [od, do]}` v sekundách cyklu; čas skupiny je `(t + posun) mod cyklus`.
  Po zelené pro auta `zluta_s` (3 s) žlutá, před zelenou `cervenozluta_s` (2 s) červená se žlutou.
- Návěstidlo `{x, y, yaw, model, skupina}`: model `semafor_auta` nebo `semafor_chodci`, `yaw` je směr,
  kam svítí. U aut i `usek` a `obracene`, pro který přijíždějící proud platí.
- Úsek na křižovatku odkazuje v `rizeni_*`: `{typ: "semafor", krizovatka, skupina, stop}`.

Polohy semaforů jsou z OpenStreetMap. **Fázové plány jsou odhad**: dva směry střídavě, zelená podle intenzity,
chodci souběžně s kolmým směrem, bez samostatných šipek a bez preference MHD. Asi 3 % návěstidel stojí
v těsných místech krajem ve vozovce nebo v průjezdu šaliny, protože jinde v okolí nebylo místo.

## Svislé značky: `znacky.json`

9 700 sloupků a 10 800 desek. `sloupky[]`: `x`, `y` (pata sloupku), `yaw`, `desky`, `zdroj`.

- `yaw` je směr, kam se dívá líc značky (stejně jako +X modelu).
- `desky`: `{kod, z}` shora dolů, `kod` = český kód značky (`P2`, `B20a_30`, `IZ4a_Brno` …), `z` = výška
  středu desky nad zemí v cm.
- `zdroj`: `osm` = značka je v datech (jen začátek a konec Brna); `osm_omezeni` = v datech je pravidlo
  (jednosměrka, zóna, rychlost, zákaz odbočení), poloha sloupku je odvozená; `odhad` = odvozeno z toho,
  jak by to na takové ulici mělo být (přednosti, přechody, slepé ulice, prahy).

**Které značky skutečně stojí a kde, z otevřených dat zjistit nejde.** Rozmístění je odvozené z pravidel,
od skutečnosti se bude lišit a část značek (parkování, zákazy zastavení, tabule, dodatkové tabulky) chybí.

## Modely značek a semaforů: `modely/`

FBX (1 jednotka = 1 cm, Z nahoru), totéž v `modely/glb/` pro HTML verzi (metry), grafika v `modely/textury/`,
přehled v `modely/katalog.json`. Grafika je vlastní zjednodušená kresba podle českých vzorů.

- **Deska** (`<kod>.fbx`): líc k +X, počátek uprostřed desky, zadní strana 3 cm před osou sloupku (počátek
  stačí dát na osu sloupku do výšky `z`). Materiály `znacka_<kod>` (textura `textury/<kod>.png`) a
  `znacka_rub`.
- **Sloupek** (`sloupek.fbx`): 100 cm vysoký, průměr 6 cm, počátek dole. Měřítko Z = (výška horní desky
  + polovina její výšky z `katalog.json`) / 100.
- **Semafory** `semafor_auta.fbx` (356 cm) a `semafor_chodci.fbx` (296 cm) i se sloupem, počátek dole,
  světla k +X. Sloty `svetlo_cervene`, `svetlo_zlute`, `svetlo_zelene`, `svetlo_chodec_stuj`,
  `svetlo_chodec_volno`: vypnuté = ztlumit, zapnuté = svítivý materiál (barvy v `katalog.json`).

Do hry je vhodné dávat značky jako instance (jedna na kód), je jich přes deset tisíc.

## Sestavení a kontrola

```
pip install osmium shapely pyproj numpy matplotlib pillow bpy==5.1.0
python koleje.py                 # výřez OSM stáhne do ue/_raw/doprava/
python silnice.py                # sit.json a semafory.json
python znacky.py                 # znacky.json (po silnice.py)
python modely.py --nahled nahledy
python zkontroluj_koleje.py      # návaznost, lomy, výhybky, trasy
python zkontroluj_silnice.py     # pruhy, souvislost, hledání tras, fáze semaforů
python zkontroluj_znacky.py      # modely ke všem značkám, rozměry FBX, sloupky mimo vozovku
python nahled_koleje.py ceska.png --zastavka Česká --polomer 200
python nahled_silnice.py krizovatka.png --xy 2614 1030 --polomer 60
```

## Zdroje a licence

Do titulků hry patří:

- © přispěvatelé OpenStreetMap (ODbL), výřez BBBike
- BKOM, intenzita dopravy 2024, data.brno.cz (CC BY 4.0)
- KORDIS JMK, jízdní řády GTFS (CC BY 4.0)
- statutární město Brno, data.brno.cz (CC BY 4.0, CC BY-SA)

`koleje.json`, `sit.json`, `semafory.json` a `znacky.json` jsou pod ODbL 1.0. Trasy vznikly s pomocí `ue/dpmb/dpmb.json` (CC BY-SA 4.0).
