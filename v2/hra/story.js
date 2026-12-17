/*
 * PŘÍBĚH – rozhovory, ze kterých se hráč učí.
 * Každý řádek: [kdo, text]. Tučně (<b>…</b>) = důležité pojmy, na které se pak ptají otázky.
 * Postavy jsou v SPEAKERS.
 */
const SPEAKERS = {
  ty:      { name: "Ty (technik)",        icon: "🧑‍🔧", color: "#f97316" },
  sefova:  { name: "Šéfová Marta (telefon)", icon: "👩‍💼", color: "#a78bfa" },
  bilkova: { name: "Paní Bílková",        icon: "👩‍💻", color: "#ec4899" },
  kos:     { name: "Pan ředitel Kos",     icon: "👨‍🏫", color: "#22c55e" },
  vlk:     { name: "Kurátor muzea Vlk",   icon: "🧔",   color: "#eab308" },
  stastna: { name: "Ing. Šťastná",        icon: "👩‍⚕️", color: "#f87171" },
  petr:    { name: "Admin Petr",          icon: "🧑‍💻", color: "#0ea5e9" },
  profesor:  { name: "Profesor Jiskra",     icon: "🧑‍🔬", color: "#c084fc" },
  ridic:     { name: "Pan Rychlík (taxikář)", icon: "🚕", color: "#f59e0b" },
  plechacek: { name: "Pan Plecháček",       icon: "♻️", color: "#2dd4bf" },
  marta:     { name: "Šéfová Marta",        icon: "👩‍💼", color: "#a78bfa" },
  viktor:    { name: "Viktor Zámek",        icon: "🧥", color: "#ef4444" }
};

const STORY = {
  intro: [
    ["sefova", "Dobré ráno! Dneska je toho hodně, máš v diáři pět zakázek po celém městě."],
    ["ty", "Dobré ráno, šéfová. O co jde?"],
    ["sefova", "Všechno se točí kolem <b>topologií sítí</b>. Topologie popisuje, <b>jak jsou zařízení (uzly) v síti propojena a jak spolu komunikují</b>."],
    ["ty", "Takže jestli jsou počítače zapojené do jednoho switche, do kruhu a tak dál?"],
    ["sefova", "Přesně. A pamatuj si dva pojmy: <b>fyzická topologie</b> = <b>jak jsou vedeny kabely</b>. <b>Logická topologie</b> = <b>jak data skutečně putují</b>."],
    ["sefova", "A pozor: ty dvě se <b>nemusí shodovat</b>. Fyzicky může síť vypadat jako hvězda, ale data můžou putovat jinak."],
    ["ty", "Jasně. Kam mám jet nejdřív?"],
    ["sefova", "Do účetní kanceláře Bílek, cíl máš na minimapě. A po cestě sbírej modré <b>manuály</b>, při opravě se hodí!"],
    ["sefova", "Všechno důležité si zapisuj do zápisníku, otevřeš ho klávesou <b>N</b>. Hodně štěstí!"]
  ],

  missions: [
    /* ---------- 1: HVĚZDA ---------- */
    {
      dialog: [
        ["bilkova", "Konečně! Kolegům internet jde, jen mně ne. Je to nějaké prokletí?"],
        ["bilkova", "Včera večer tu prý ještě byl nějaký kluk v černé kapuci, že „kontroluje kabely“. Od vás ne?"],
        ["ty", "Od nás ne… Zvláštní. Podíváme se na to."],
        ["ty", "Prokletí ne, spíš <b>hvězdicová topologie</b>. Všechny počítače tady jsou připojené k <b>centrálnímu prvku</b>, ke <b>switchi</b>."],
        ["bilkova", "A to je dobře, nebo špatně?"],
        ["ty", "Dobře! <b>Každé zařízení má svůj vlastní kabel</b> a data jdou <b>vždy přes centrální prvek</b>."],
        ["ty", "Takže když se poškodí jeden kabel, je <b>ovlivněno jen jedno zařízení</b>, a to je teď váš počítač. Ostatní jedou dál."],
        ["bilkova", "Aha! A co kdyby se rozbil ten switch?"],
        ["ty", "Pak by nejela celá kancelář. Centrální prvek je <b>jediný bod selhání</b>, anglicky <b>single point of failure</b>."],
        ["ty", "Další nevýhodou je <b>vyšší spotřeba kabelu</b>. Výhody ale převažují: <b>snadná diagnostika a rozšiřování</b> a <b>vysoká spolehlivost</b>."],
        ["bilkova", "Proto to asi mají všude, ne?"],
        ["ty", "Přesně. Hvězda je dnes <b>nejběžnější topologie v moderních LAN sítích</b>. Tak, jdu na to!"]
      ],
      notes: [
        "<b>Topologie</b> = jak jsou zařízení (uzly) propojena a jak komunikují.",
        "<b>Fyzická</b> topologie = vedení kabelů, <b>logická</b> = jak putují data. Nemusí se shodovat.",
        "<b>Hvězda</b>: všichni k centrálnímu prvku (switch/hub), každý vlastním kabelem, data jdou vždy přes střed.",
        "Hvězda + porucha 1 kabelu = vypadne <b>jen 1 zařízení</b>.",
        "Hvězda: centrální prvek = <b>single point of failure</b>; nevýhoda: <b>více kabelu</b>.",
        "Hvězda = <b>nejběžnější v LAN</b>, vysoká spolehlivost, snadná diagnostika i rozšiřování."
      ]
    },

    /* ---------- 2: SBĚRNICE ---------- */
    {
      dialog: [
        ["kos", "Po bouřce nejede celá učebna! Všech dvacet počítačů!"],
        ["ty", "Celá učebna najednou? Ukažte… No ne, vy tu máte ještě <b>sběrnicovou topologii</b>!"],
        ["kos", "Sběrnicovou? To je co?"],
        ["ty", "Všechna zařízení jsou připojena k <b>jedné společné kabeláži</b>, k <b>sběrnici</b>. Tady je to starý koaxiální kabel, síť <b>10Base2</b>, tzv. <b>tenký Ethernet</b>."],
        ["ty", "Data po kabelu putují <b>oběma směry</b> a každé zařízení <b>přijímá pouze data určená jemu</b>."],
        ["kos", "Kdysi nám tvrdili, že je to super řešení."],
        ["ty", "Bylo <b>jednoduché a levné</b> a stačilo <b>málo kabelu</b>. Jenže <b>při poruše kabelu padá celá síť</b>, a to se vám právě stalo."],
        ["ty", "Navíc se tu <b>obtížně hledají závady</b> a při větším provozu vznikají <b>kolize</b>. Řeší je metoda <b>CSMA/CD</b>."],
        ["kos", "Takže to dneska už nikdo nepoužívá?"],
        ["ty", "Dnes se sběrnice <b>téměř nepoužívá</b>, je to historie. Opravím to a doporučím vám přechod na hvězdu se switchem."]
      ],
      notes: [
        "<b>Sběrnice (bus)</b>: všichni na <b>jedné společné kabeláži</b>.",
        "Sběrnice: data jdou <b>oběma směry</b>, zařízení přijme jen data <b>určená jemu</b>.",
        "Sběrnice: výhody <b>jednoduchá, levná, málo kabelu</b>.",
        "Sběrnice: <b>porucha kabelu = padá celá síť</b>, obtížné hledání závad, <b>kolize → CSMA/CD</b>.",
        "Sběrnice: historicky <b>10Base2 (tenký Ethernet)</b>, dnes se <b>nepoužívá</b>; spolehlivost <b>nízká</b>."
      ]
    },

    /* ---------- 3: KRUH ---------- */
    {
      dialog: [
        ["vlk", "Vítejte v muzeu počítačů! Naše historická síť pro návštěvníky přestala fungovat."],
        ["ty", "To je přece <b>kruhová topologie</b>! Každé zařízení je propojené se <b>dvěma sousedními</b> a dohromady tvoří kruh."],
        ["vlk", "Ano, je to originální <b>Token Ring od IBM</b>. Vedle máme ještě <b>FDDI</b>."],
        ["ty", "V kruhu data putují <b>jedním směrem</b> a <b>postupně procházejí všemi uzly</b>, dokud nedorazí k cíli."],
        ["vlk", "A proč se to tak dělalo?"],
        ["ty", "Díky <b>token passing</b>: vysílá jen ten, kdo má token. Proto <b>nevznikají kolize</b> a zatížení je <b>rovnoměrné</b>."],
        ["vlk", "Tak proč je teď celá síť mrtvá?"],
        ["ty", "U <b>jednoduchého kruhu</b> stačí <b>porucha jednoho zařízení nebo kabelu</b> a <b>může padnout celá síť</b>. A diagnostika je složitější."],
        ["ty", "Odolnější je <b>dvojitý kruh</b>: když se jeden přeruší, data jdou druhým."],
        ["vlk", "Dnes se to asi moc nevidí, co?"],
        ["ty", "Dnes je kruh <b>okrajový</b>. Ale do muzea se hodí! Jdu najít ten vadný uzel."]
      ],
      notes: [
        "<b>Kruh (ring)</b>: každé zařízení je propojené se <b>dvěma sousedními</b>.",
        "Kruh: data jdou <b>jedním směrem</b> postupně přes všechny uzly.",
        "Kruh: <b>token passing</b> → <b>žádné kolize</b>, rovnoměrné zatížení.",
        "Kruh: porucha 1 zařízení/kabelu může shodit <b>celou síť</b> (jednoduchý kruh); odolnější je <b>dvojitý kruh</b>.",
        "Kruh: <b>Token Ring (IBM)</b>, <b>FDDI</b>, dnes <b>okrajové</b>."
      ]
    },

    /* ---------- 4: STROM + HYBRID ---------- */
    {
      dialog: [
        ["stastna", "Díky, že jste tu tak rychle. Celé druhé patro polikliniky je offline."],
        ["ty", "Jakou tu máte síť?"],
        ["stastna", "<b>Stromovou topologii</b>. Nahoře je <b>kořenový switch</b>, pod ním switche na patrech a k nim počítače."],
        ["ty", "Jasně, <b>hierarchické propojení</b>. Strom je vlastně <b>kombinace hvězdicové a sběrnicové topologie</b>."],
        ["stastna", "Takže je to taková <b>hybridní topologie</b>?"],
        ["ty", "Přesně! Hybridní topologie je <b>kombinace dvou nebo více základních topologií</b> a strom je typický příklad."],
        ["stastna", "Vybrali jsme ho, protože se <b>snadno rozšiřuje</b> a má <b>dobrou správu</b>. Je <b>vhodný pro velké sítě</b>."],
        ["ty", "To ano, proto se používá v <b>podnikových a campus sítích</b> i v <b>datacentrech</b>. Má ale háček."],
        ["stastna", "Jaký?"],
        ["ty", "<b>Kořenový switch je kritický bod</b>. Když vypadne, odpojí se všechno pod ním. A má <b>vyšší nároky na hardware</b>, takže i <b>vyšší cenu</b>."],
        ["stastna", "Tak to raději rychle opravte!"]
      ],
      notes: [
        "<b>Strom (tree)</b>: <b>hierarchické</b> propojení, kořenový uzel → switche → zařízení.",
        "Strom = <b>kombinace hvězdy a sběrnice</b> → je to příklad <b>hybridní</b> topologie.",
        "<b>Hybridní topologie</b> = kombinace <b>dvou nebo více</b> základních topologií.",
        "Strom: výhody <b>snadné rozšiřování, dobrá správa, velké sítě</b>.",
        "Strom: <b>kořenový switch = kritický bod</b>, vyšší nároky na hardware a vyšší cena.",
        "Strom: <b>podnikové a campus sítě, datacentra</b>; spolehlivost <b>vysoká</b>."
      ]
    },

    /* ---------- 5: MESH + SROVNÁNÍ ---------- */
    {
      dialog: [
        ["petr", "Ahoj! Tady nesmí vypadnout nic. Ani na vteřinu. Proto stavíme <b>mesh</b>."],
        ["petr", "Poslední dobou mi v logu blikají divná přihlášení. Asi nic… Hlavně ať páteř drží."],
        ["ty", "<b>Full mesh</b>, tedy <b>úplné propojení</b>, kde je <b>každé zařízení propojené s každým</b>?"],
        ["petr", "Mezi páteřními routery ano. Jinde stačí <b>partial mesh</b>, kde je zařízení propojené <b>jen s některými</b>."],
        ["ty", "Výhodou je <b>maximální spolehlivost a redundance</b>: <b>když vypadne linka, existuje alternativní cesta</b>."],
        ["petr", "A nevýhodou cena. Full mesh potřebuje <b>n·(n−1)/2</b> spojení."],
        ["ty", "Takže pro <b>4 zařízení 6 spojů</b>, pro <b>5 zařízení 10</b>. Proto je mesh <b>extrémně drahý</b>, spotřebuje <b>hodně kabelů</b> a má <b>složitou konfiguraci</b>."],
        ["petr", "Proto se používá jen tam, kde to stojí za to: <b>páteřní sítě, WAN a kritická infrastruktura</b>."],
        ["ty", "A doma? Tam mám <b>bezdrátovou mesh</b>. Zařízení se propojují bezdrátově a <b>každý uzel může být opakovačem</b>, třeba <b>WiFi Mesh</b> nebo <b>Zigbee</b>."],
        ["petr", "Přesně. Tak si to shrňme: <b>nejspolehlivější je mesh</b>, ale <b>nejdražší</b> a nejnáročnější na správu."],
        ["ty", "<b>Nejméně spolehlivá je sběrnice</b>. <b>Hvězda</b> je spolehlivá, levnější a snadno se spravuje, proto je <b>standard v LAN</b>."],
        ["petr", "A ještě něco o logické topologii: fyzicky hvězdicová síť může <b>logicky fungovat jako kruh</b>, třeba <b>Token Ring přes hub</b>."],
        ["ty", "Rozumím. Jdu propojit páteř!"]
      ],
      notes: [
        "<b>Full mesh</b> = každý s každým; <b>partial mesh</b> = jen s některými.",
        "Mesh: <b>maximální spolehlivost a redundance</b>, při výpadku linky je <b>alternativní cesta</b>.",
        "Full mesh: <b>n·(n−1)/2</b> spojů (4 → 6, 5 → 10, 6 → 15).",
        "Mesh: <b>extrémně drahý</b>, hodně kabelů, složitá konfigurace; použití: <b>páteř, WAN, kritická infrastruktura</b>.",
        "<b>Bezdrátová mesh</b>: každý uzel může být opakovačem (<b>WiFi Mesh, Zigbee</b>).",
        "Srovnání spolehlivosti: sběrnice <b>nízká</b> · kruh <b>střední</b> · hvězda a strom <b>vysoká</b> · mesh <b>maximální</b>.",
        "Logická ≠ fyzická: fyzická hvězda může logicky fungovat jako <b>kruh</b> (Token Ring přes hub)."
      ]
    },

    /* ---------- 6: DALŠÍ TOPOLOGIE (šílený profesor) ---------- */
    {
      dialog: [
        ["profesor", "Á, technik! Vstupte, ale nešlapejte na ty kabely, jsou to… <i>experimenty</i>."],
        ["ty", "Dobrý den, pane profesore. Co se tu stalo?"],
        ["ty", "Hledám Viktora Zámka. Prý byl váš student."],
        ["profesor", "Viktor? Můj nejlepší a nejtvrdohlavější student! Pořád tvrdil, že <b>sběrnice</b> stačí na všechno, protože je <b>levná</b>."],
        ["profesor", "Byl tu včera večer, prý mi „vylepšoval“ laboratoř. A od té doby nic nefunguje!"],
        ["profesor", "Moje laboratorní síť je <b>hybridní topologie</b>! To je <b>kombinace dvou nebo více základních topologií</b>."],
        ["ty", "Takže tu máte kousek hvězdy a kousek sběrnice?"],
        ["profesor", "Přesně! Mimochodem, i <b>stromová topologie je hybrid</b>: je to <b>kombinace hvězdy a sběrnice</b>. Hvězdy navěšené na páteř!"],
        ["ty", "A co ty krabičky na stropě?"],
        ["profesor", "To je <b>bezdrátová mesh</b>! Zařízení se <b>propojují bezdrátově</b> a tvoří <b>síťovou strukturu</b>."],
        ["profesor", "A nejlepší na tom je, že <b>každý uzel může být opakovačem</b>. Přepošle signál dál, i když je hlavní router daleko."],
        ["ty", "To znám. Doma máme <b>WiFi Mesh</b>, a chytré žárovky jedou přes <b>Zigbee</b>."],
        ["profesor", "Výborně, mladý muži! A teď otázka za milion: <b>musí se logická topologie shodovat s fyzickou</b>?"],
        ["ty", "<b>Nemusí.</b> Fyzická je <b>jak vedou kabely</b>, logická <b>jak data skutečně putují</b>."],
        ["profesor", "Bravo! Třeba <b>fyzicky hvězdicová síť</b> může <b>logicky fungovat jako kruh</b>, to je <b>Token Ring přes hub</b>. Kabely do hvězdy, data dokola!"],
        ["ty", "Tak jdu na to, než něco vybuchne. A kde je Viktor teď?"],
        ["profesor", "Kdysi dělal technika na <b>taxi dispečinku</b> u pana Rychlíka. Zkuste to tam. A nic nevybuchne! …Asi."]
      ],
      notes: [
        "<b>Hybridní topologie</b> = kombinace <b>dvou nebo více</b> základních topologií.",
        "<b>Stromová</b> topologie je hybrid <b>hvězdy a sběrnice</b>.",
        "<b>Bezdrátová mesh</b>: zařízení se propojují bezdrátově, <b>každý uzel může být opakovačem</b>.",
        "Příklady bezdrátové mesh: <b>WiFi Mesh</b>, <b>Zigbee</b>.",
        "Logická topologie se <b>nemusí shodovat</b> s fyzickou: fyzická hvězda → logicky <b>kruh</b> (Token Ring přes hub)."
      ]
    },

    /* ---------- 7: SROVNÁNÍ (naštvaný řidič) ---------- */
    {
      dialog: [
        ["ridic", "No KONEČNĚ! Troubím tu na vás hodinu! Dispečink nevidí ani jedno auto!"],
        ["ty", "Klid, pane Rychlík, hned to bude. Jakou tu máte síť?"],
        ["ridic", "Co já vím! Zapojoval to Viktor, co u mě kdysi dělal techniku. <b>Sběrnicí</b>, že prý je to <b>levné</b>!"],
        ["ridic", "A dneska ráno tu zase byl! S notebookem. Ptal se, kudy vede kabel… a pak to celé lehlo!"],
        ["ty", "Levné je. Sběrnice má <b>nízkou cenu</b> a <b>nízkou náročnost správy</b>. Ale taky <b>nízkou spolehlivost</b>, a dnes se <b>skoro nepoužívá</b>."],
        ["ridic", "Tak co mám mít? Řekněte mi to rovnou, nemám čas!"],
        ["ty", "<b>Hvězdu.</b> Má <b>vysokou spolehlivost</b>, <b>střední cenu</b> a <b>nízkou náročnost správy</b>. Je to <b>nejrozšířenější topologie v LAN</b>."],
        ["ridic", "A ten kruh, co má kamarád v autoservisu?"],
        ["ty", "<b>Kruh</b> má <b>střední spolehlivost</b>, <b>střední cenu</b> i <b>střední náročnost správy</b>. Dnes je to spíš <b>okrajové</b>."],
        ["ridic", "Hmpf. A ty velký firmy?"],
        ["ty", "Ty mají <b>strom</b>: <b>vysoká spolehlivost</b>, ale <b>vyšší cena</b> a <b>střední náročnost správy</b>. Používá se v <b>podnikových sítích a kampusech</b>."],
        ["ty", "A úplně nahoře je <b>mesh</b>: <b>maximální spolehlivost</b>, <b>velmi vysoká cena</b> a <b>vysoká náročnost správy</b>. To je pro <b>páteřní a kritické sítě a WAN</b>."],
        ["ridic", "Takže sběrnice a kruh jsou staré krámy?"],
        ["ty", "Dá se to tak říct. <b>Sběrnicová a kruhová topologie jsou dnes převážně historické.</b>"],
        ["ridic", "Tak mi tu udělejte tu hvězdu. A rychle, zákazníci čekají!"],
        ["ridic", "Jo, a ten Viktor? Jel jsem kolem nádraží a viděl jsem ho, jak tam leze do <b>rozvaděče</b>!"]
      ],
      notes: [
        "Sběrnice: spolehlivost <b>nízká</b>, cena <b>nízká</b>, správa <b>nízká</b>, dnes <b>téměř žádné použití</b>.",
        "Hvězda: spolehlivost <b>vysoká</b>, cena <b>střední</b>, správa <b>nízká</b>, <b>nejrozšířenější v LAN</b>.",
        "Kruh: spolehlivost <b>střední</b>, cena <b>střední</b>, správa <b>střední</b>, dnes <b>okrajové</b>.",
        "Strom: spolehlivost <b>vysoká</b>, cena <b>vyšší</b>, správa <b>střední</b>, <b>podnikové sítě, campus</b>.",
        "Mesh: spolehlivost <b>maximální</b>, cena <b>velmi vysoká</b>, správa <b>vysoká</b>, <b>páteřní, kritické, WAN</b>.",
        "Sběrnice a kruh jsou dnes <b>převážně historické</b>."
      ]
    },

    /* ---------- 8: VELKÉ FINÁLE – OPAKOVÁNÍ (sběrač plechovek) ---------- */
    {
      dialog: [
        ["plechacek", "Dobrý den, mladej! Sbírám tu plechovky dvacet let a tabule nikdy nezhasly. Až dneska."],
        ["ty", "Dobrý den. Vy jste to nahlásil? Nebyl tu kluk v černé kapuci?"],
        ["plechacek", "Byl. Seděl tamhle u rozvaděče s notebookem a mumlal něco o <b>jednom bodu selhání</b>. Pak tabule zhasly."],
        ["plechacek", "Jo. A víte, co vám řeknu? Kdysi jsem dělal na poště u počítačů. Tak si to s váma zopakuju, ať to nespletete."],
        ["plechacek", "<b>Topologie</b> určuje, <b>jak jsou zařízení v síti fyzicky nebo logicky propojena</b>. Fyzická = kabely, logická = cesta dat."],
        ["ty", "<b>Sběrnice</b>: všichni na <b>jedné společné kabeláži</b>, data jdou <b>oběma směry</b>. Když se kabel přeruší, padá <b>celá síť</b>."],
        ["plechacek", "<b>Kruh</b>: data jdou <b>jedním směrem</b> postupně přes všechny uzly. Vysílá jen ten, kdo má <b>token</b>, proto <b>žádné kolize</b>."],
        ["ty", "<b>Hvězda</b>: všichni přes <b>centrální switch</b>. Vadný kabel vyřadí <b>jen jedno zařízení</b>, vadný switch celou síť."],
        ["plechacek", "<b>Strom</b>: hvězdy pověšené na páteři, hierarchicky. Pro <b>velké podnikové sítě</b>."],
        ["ty", "A <b>mesh</b>: každý s každým, <b>n·(n−1)/2</b> spojů, <b>maximální spolehlivost</b>, ale <b>nejdražší</b>."],
        ["plechacek", "Dneska je <b>standardem v LAN hvězda</b>, <b>strom</b> pro firmy, <b>mesh</b> pro kritickou infrastrukturu. <b>Sběrnice a kruh</b> jsou <b>historie</b>, jako já."],
        ["ty", "Vy ještě nejste historie, pane Plecháček. Díky za opakování!"],
        ["plechacek", "Tak běžte. A kdybyste našel nějakou plechovku, víte, kde mě najdete. ♻️"]
      ],
      notes: [
        "<b>Shrnutí</b>: topologie určuje, jak jsou zařízení <b>fyzicky nebo logicky</b> propojena.",
        "<b>Hvězda</b> = dnešní <b>standard LAN</b> (spolehlivá, snadná správa).",
        "<b>Strom</b> = rozsáhlé <b>podnikové sítě</b>; <b>mesh</b> = <b>kritická infrastruktura a páteř</b>.",
        "<b>Sběrnice a kruh</b> jsou dnes převážně <b>historické</b>.",
        "Finále: otázky ze <b>všech</b> témat, a je jich <b>šest</b>!"
      ]
    }
  ]
};
