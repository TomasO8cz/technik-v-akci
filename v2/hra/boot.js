/* Načtení mapy Slatiny a modelů z Blenderu, pak start hry (game.js → TechnikBoot). */
(() => {
  const st = document.getElementById("load-status"), btn = document.getElementById("btn-start");
  const loader = new THREE.GLTFLoader();
  // jednosouborová verze vkládá modely jako data: URL do MODEL_DATA
  const url = (p) => (typeof MODEL_DATA !== "undefined" && MODEL_DATA[p]) || p;
  const glb = (p) => new Promise((ok, no) => loader.load(url(p), ok, undefined, no));
  const json = (p) => (typeof MODEL_DATA !== "undefined" && MODEL_DATA[p] && typeof MODEL_DATA[p] === "object")
    ? Promise.resolve(MODEL_DATA[p]) : fetch(url(p)).then((r) => r.json());
  const PEOPLE = ["technik", "person", "person_f", "petr", "profesor", "ridic", "plechacek"];
  let done = 0; const total = 4 + PEOPLE.length;
  const tick = (x) => { done++; st.textContent = `Načítám Slatinu… ${Math.round((done / total) * 100)} %`; return x; };
  Promise.all([
    json("models/slatina.json").then(tick), json("models/places.json").then(tick),
    glb("models/slatina.glb").then(tick), glb("models/car.glb").then(tick),
    ...PEOPLE.map((n) => glb(`models/people/${n}.glb`).then(tick))
  ]).then(([map, places, city, car, ...ppl]) => {
    const people = {}; PEOPLE.forEach((n, i) => (people[n] = ppl[i]));
    window.TechnikBoot({ map, places, city, car, people });
    st.textContent = `${map.buildings.length} budov · ${map.roads.length} ulic · skutečná Brno-Slatina`;
    btn.disabled = false; btn.textContent = "Vyrazit do Slatiny ▶";
  }).catch((e) => {
    console.error(e);
    st.textContent = "Nepovedlo se načíst modely (" + (e && e.message || e) + "). Spusť hru přes webový server, ne přímo ze souboru.";
  });
})();
