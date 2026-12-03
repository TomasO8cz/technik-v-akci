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
  petr:    { name: "Admin Petr",          icon: "🧑‍💻", color: "#0ea5e9" }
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
    }
  ]
};
