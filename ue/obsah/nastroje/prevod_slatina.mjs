// Převede kapitolu Slatina (topologie sítí) z webové hry v2/hra do formátu ue/obsah.
// Webovou hru nemění. Odborné opravy otázek, poznámek a kroků jsou v opravy_slatina.json (namluvené repliky zůstávají, aby seděl dabing).
// Úvod a závěr mají navíc nenamluvené repliky: kapitola se hraje jako vzpomínka na to, jak se k firmě dostal Viktor.
// Zakázky mimo Slatinu mají v MISTA skutečná místa v Brně. Pořadí a dopravu doplní sestav.py, spusť ho hned potom.
//   node ue/obsah/nastroje/prevod_slatina.mjs
import fs from "node:fs";
import path from "node:path";
import url from "node:url";
const T = path.dirname(url.fileURLToPath(import.meta.url)), R = path.resolve(T, "../../..");
const cti = (f) => fs.readFileSync(path.join(R, "v2/hra", f), "utf8");
const { QUESTIONS } = new Function(cti("questions.js") + ";return {QUESTIONS}")();
const { SPEAKERS, STORY } = new Function(cti("story.js") + ";return {SPEAKERS,STORY}")();
const VOICES = new Function(cti("voices.js") + ";return VOICES")();
const g = cti("game.js");
const zac = g.indexOf("const MISSIONS = ["), kon = g.indexOf("\n  ];", zac) + 5;
const MISSIONS = new Function(g.slice(zac, kon) + ";return MISSIONS")();
const mapa = JSON.parse(cti("models/slatina.json")), P = JSON.parse(cti("models/places.json"));
const [LAT0, LON0] = mapa.center, KY = 110540, KX = 111320 * Math.cos(LAT0 * Math.PI / 180);
const KEYS = ["ucetni", "skola", "muzeum", "klinika", "netcore", "univerzita", "taxi", "nadrazi"];
const role = { ty: "technik", sefova: "vedoucí firmy", bilkova: "účetní", kos: "ředitel školy", vlk: "kurátor muzea", stastna: "vedoucí polikliniky", petr: "správce sítě", profesor: "vysokoškolský učitel", ridic: "taxikář", plechacek: "sběrač plechovek", marta: "vedoucí firmy", viktor: "bývalý technik" };
const radky = (l, klic) => l.map(([kdo, text], i) => { const r = { kdo, text: text.replace(/<\/?i>/g, "") }; if (VOICES[`${klic}-${i}`]) r.hlas = `${klic}-${i}`; return r; });
const vypocty = { "Kolik spojení potřebuje full mesh pro 4 zařízení?": "4*3/2", "Kolik spojení potřebuje full mesh pro 5 zařízení?": "5*4/2" };
const temata = [...new Set(QUESTIONS.map((q) => q.t))], cis = {};
const MISTA = {
  muzeum: { ulice: "Purkyňova", lat: 49.2278, lon: 16.5815 },
  univerzita: { ulice: "Kotlářská", lat: 49.2046, lon: 16.5977 },
  taxi: { ulice: "Zvonařka", lat: 49.18735, lon: 16.61985 },
  nadrazi: { ulice: "Nádražní", lat: 49.1909, lon: 16.6127 },
};
const RAMEC = [
  { kdo: "marta", text: "K e-shopu SidiVoltu vede jediná cesta, přes <b>počítačové sítě</b>. Začneme jejich <b>topologií</b>, a to na případu, který oba znáte." },
  { kdo: "viktor", text: "Ale ne. Slatinu ne. Tehdy jsem ještě stál na té druhé straně." },
  { kdo: "marta", text: "Právě proto. Připomeňte si, jak jsme Viktora potkali. Bylo ráno, telefon nepřestával zvonit a já volala do dílny…" },
];
const kap = {
  id: "01-slatina", poradi: 0, mestska_cast: "Brno-Slatina", nazev: "Síť ve Slatině", tema: "Topologie počítačových sítí",
  popis: "Hvězda, sběrnice, kruh, strom a mesh: jak jsou sítě zapojené, co je položí a co je zachrání.", obtiznost: 1,
  rvp: ["18-20-M/01 Informační technologie, okruh Počítačové sítě: Topologie sítí", "26-41-M/01 Elektrotechnika, okruh Elektrotechnika: Principy přenosu informace"],
  cile: ["rozlišit fyzickou a logickou topologii", "popsat hvězdu, sběrnici, kruh, strom a mesh a jejich výhody a nevýhody", "určit, co se stane při poruše kabelu nebo centrálního prvku", "spočítat počet spojů ve full mesh", "vybrat vhodnou topologii pro zadanou situaci"],
  postavy: Object.entries(SPEAKERS).map(([klic, s]) => ({ klic, jmeno: s.name, role: role[klic], barva: s.color })),
  uvod: [...RAMEC, ...radky(STORY.intro, "intro")],
  mise: MISSIONS.map((M, i) => ({
    id: `01-m${i + 1}`, nazev: M.name, klient: M.client,
    misto: { popis: M.client, typ: P[KEYS[i]].kind, ulice: P[KEYS[i]].street, lat: +(LAT0 - P[KEYS[i]].door[1] / KY).toFixed(6), lon: +(LON0 + P[KEYS[i]].door[0] / KX).toFixed(6), ...MISTA[KEYS[i]] },
    problem: M.issue.replace(/[„“]/g, ""), temata: M.topics, rozhovor: radky(STORY.missions[i].dialog, `m${i}`), poznamky: STORY.missions[i].notes,
    kroky: M.steps.map((s) => ({ nazev: s.text, hlaska: s.say, tema: M.topics.length === 1 ? M.topics[0] : "", soucastka: s.part })),
    odmena: M.pay, dokonceno: i === 4 ? "Páteř je redundantní, ale v logu je podpis v.zamek. Čekají tě bonusové zakázky." : i === 7 ? "Tabule zase svítí a Viktor dostal druhou šanci." : "Spokojený zákazník.", bonus: i > 4,
  })),
  zaver: [
    { kdo: "marta", text: "Tak takhle to tehdy bylo. Viktor pochopil, že stačí <b>jeden bod selhání</b> a všechno padne." },
    { kdo: "viktor", text: "A nastoupil jsem na zkoušku. Pod dohledem a bez sběrnic. To pořád platí!" },
    { kdo: "marta", text: "Platí. A teď zpátky do dneška: na Černovické terase zhasínají kamery a na krabici od kabelu je žlutý blesk. Jeďte tam." },
  ],
  otazky: QUESTIONS.map((q) => { const t = temata.indexOf(q.t); cis[t] = (cis[t] || 0) + 1;
    const o = { id: `01-${String.fromCharCode(97 + t)}${String(cis[t]).padStart(2, "0")}`, tema: q.t, text: q.q, moznosti: q.a, spravna: 0, vysvetleni: q.e, obtiznost: 1, cas: 60 };
    if (vypocty[q.q]) o.vypocet = vypocty[q.q]; return o; }),
  zdroje: [{ nazev: "Učební text „Topologie počítačových sítí“ použitý ve webové hře (v2/hra)", url: "" }],
};
const opravy = JSON.parse(fs.readFileSync(path.join(T, "opravy_slatina.json"), "utf8"));
for (const [id, zmeny] of Object.entries(opravy)) {
  const seznam = id.includes("-m") ? kap.mise : kap.otazky, i = seznam.findIndex((x) => x.id === id);
  if (i < 0) throw new Error("opravy_slatina.json: neznámé id " + id);
  const { rozhovor, ...zbytek } = seznam[i];
  let t = JSON.stringify(zbytek);
  for (const [z, na] of zmeny) {
    const hledat = z.startsWith('"') ? z : JSON.stringify(z).slice(1, -1), nove = z.startsWith('"') ? na : JSON.stringify(na).slice(1, -1);
    if (!t.includes(hledat)) throw new Error(`opravy_slatina.json ${id}: nenalezeno „${z}“`);
    t = t.replace(hledat, () => nove);
  }
  const nova = JSON.parse(t);
  seznam[i] = rozhovor ? Object.fromEntries(Object.keys(seznam[i]).map((k) => [k, k === "rozhovor" ? rozhovor : nova[k]])) : nova;
}
fs.writeFileSync(path.join(T, "../kapitoly/01-slatina.json"), JSON.stringify(kap, null, 1) + "\n");
console.log(`01-slatina: ${kap.mise.length} misí, ${kap.otazky.length} otázek`, kap.mise.map((m) => `${m.misto.ulice} ${m.misto.lat},${m.misto.lon}`));
