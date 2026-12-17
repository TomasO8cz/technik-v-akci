/* =====================================================================
 *  TECHNIK V AKCI – 3D edukativní hra o síťových topologiích
 *  three.js r128 (lib/three.min.js), otázky v questions.js
 * ===================================================================== */
window.TechnikBoot = (ASSETS) => {
  "use strict";

  /* ================= NASTAVENÍ ================= */
  const TIME_PER_Q = 60;
  const LIVES_PER_MISSION = 3;
  const START_HELPS = 1;
  const BEST_KEY = "technik-topologie-3d-best";
  const WALK = 3.8, SPRINT = 7.5, JUMP = 5.2, GRAVITY = 16;  // metry (mapa je ve skutečném měřítku)

  const MISSIONS = [
    {
      name: "Kabel pod stolem", block: [-30, -30], color: 0x60a5fa, speaker: "bilkova", topics: ["Základy", "Hvězda"],
      client: "Účetní kancelář Bílek", issue: "„Ráno mi nejde internet, kolegům ano.“", pay: 1500,
      npc: { shirt: 0xec4899, hair: 0x3f2a1d },
      steps: [
        { part: "kabel",   text: "Zkontrolovat patch kabel",  say: "Nejdřív kabel. Je vůbec zapojený?" },
        { part: "sitovka", text: "Otestovat síťovou kartu",   say: "Kabel vypadá OK, mrknu na síťovku." },
        { part: "switch",  text: "Ověřit port na switchi",    say: "Ještě port na switchi v rozvaděči…" },
        { part: "mb",      text: "Restart a test připojení",  say: "Restart a jdeme testovat." }
      ]
    },
    {
      name: "Bouřka ve škole", block: [90, -30], color: 0xfbbf24, speaker: "kos", topics: ["Sběrnice"],
      client: "ZŠ Komenského – učebna IT", issue: "„Po bouřce nejede celá učebna!“", pay: 2500,
      npc: { shirt: 0x22c55e, hair: 0x9ca3af },
      steps: [
        { part: "kabel",   text: "Najít přerušení sběrnice", say: "Kde je ten přerušený koax?" },
        { part: "zdroj",   text: "Zkontrolovat zdroj PC",    say: "Přepětí mohlo odrovnat i zdroj." },
        { part: "sitovka", text: "Ověřit síťové karty",      say: "Teď síťovky v počítačích." },
        { part: "switch",  text: "Zapojit nový switch",      say: "A rovnou přechod na hvězdu!" }
      ]
    },
    {
      name: "Kruh v muzeu", block: [30, 90], color: 0xa78bfa, speaker: "vlk", topics: ["Kruh"],
      client: "Muzeum počítačů", issue: "„Historická síť Token Ring přestala fungovat.“", pay: 3500,
      npc: { shirt: 0x78350f, hair: 0x9ca3af },
      steps: [
        { part: "ventilator", text: "Vyčistit starý počítač",   say: "Tady je prachu jak v jeskyni!" },
        { part: "sitovka",    text: "Najít vadný uzel v kruhu", say: "Který uzel přerušil kruh?" },
        { part: "kabel",      text: "Opravit spoj k sousedovi", say: "Spoj mezi sousedy je přerušený." },
        { part: "mb",         text: "Ověřit oběh tokenu",       say: "Token zase obíhá?" }
      ]
    },
    {
      name: "Výpadky na klinice", block: [-90, 30], color: 0xf87171, speaker: "stastna", topics: ["Strom"],
      client: "Poliklinika Jih", issue: "„Celé druhé patro je offline.“", pay: 5000,
      npc: { shirt: 0xffffff, hair: 0x1f2937 },
      steps: [
        { part: "switch",  text: "Zkontrolovat kořenový switch", say: "Nejdřív kořen stromu." },
        { part: "kabel",   text: "Propojit switch na patře",     say: "Uplink do druhého patra je vadný." },
        { part: "sitovka", text: "Aktualizovat ovladače NIC",  say: "Ovladače síťovky jsou z doby kamenné." },
        { part: "disk",    text: "Zkontrolovat disk",          say: "A pro jistotu kontrola disku." }
      ]
    },
    {
      name: "Páteř datacentra", block: [90, 90], color: 0x34d399, speaker: "petr", topics: ["Mesh"],
      client: "Datové centrum NetCore", issue: "„Potřebujeme redundantní síť, nic nesmí vypadnout.“", pay: 9000,
      npc: { shirt: 0x0ea5e9, hair: 0x111111 },
      steps: [
        { part: "switch", text: "Navrhnout zapojení páteře", say: "Páteř musí mít záložní cesty." },
        { part: "kabel",  text: "Natáhnout záložní trasy",   say: "Táhnu druhou trasu kabelů." },
        { part: "disk",   text: "Nastavit RAID",             say: "Data zrcadlíme na dva disky." },
        { part: "ram",    text: "Rozšířit paměť serveru",    say: "Server dostane víc RAM." }
      ]
    },
    {
      name: "Šílený profesor", block: [-30, 90], color: 0xc084fc, speaker: "profesor", topics: ["Další"],
      client: "Univerzita – katedra fyziky", issue: "„Moje laboratorní síť je hybrid, a teď se hybridně rozbila!“", pay: 6000,
      npc: { shirt: 0x5b4636, hair: 0xeeeeee, look: "prof" },
      steps: [
        { part: "switch",  text: "Najít, kde se potkává hvězda a sběrnice", say: "Tady se hvězda napojuje na starou sběrnici." },
        { part: "kabel",   text: "Vyměnit páteřní kabel hybridu",           say: "Páteřní kabel je přepálený." },
        { part: "sitovka", text: "Spárovat bezdrátové mesh uzly",           say: "Mesh uzly se zase vidí navzájem." },
        { part: "mb",      text: "Ověřit logický tok dat",                  say: "Data teď putují tak, jak mají." }
      ]
    },
    {
      name: "Naštvaný řidič", block: [30, -90], color: 0xf59e0b, speaker: "ridic", topics: ["Srovnání"],
      client: "Taxi Rychlík – dispečink", issue: "„Dispečink nevidí auta a já tu troubím už hodinu!“", pay: 7000,
      npc: { shirt: 0x93c5fd, hair: 0xb8b8b8, look: "driver" },
      steps: [
        { part: "zdroj",   text: "Zkontrolovat záložní zdroj",   say: "Záložní zdroj pípá, baterka je mrtvá." },
        { part: "switch",  text: "Vyměnit přetížený switch",      say: "Starý switch už to nedával." },
        { part: "kabel",   text: "Přepojit kabely do hvězdy",     say: "Každý počítač svůj kabel, jako v učebnici." },
        { part: "disk",    text: "Obnovit databázi jízd",         say: "Databáze jízd je zpátky." }
      ]
    },
    {
      name: "Velké finále", block: [-90, -90], color: 0x2dd4bf, speaker: "plechacek", topics: ["Základy", "Hvězda", "Sběrnice", "Kruh", "Strom", "Mesh", "Další", "Srovnání"],
      client: "Hlavní nádraží – tabule", issue: "„Zhasly všechny odjezdové tabule. Pan Plecháček to viděl jako první.“", pay: 12000,
      npc: { shirt: 0x6b6b4e, hair: 0xa3a3a3, look: "collector" },
      steps: [
        { part: "zdroj",      text: "Nahodit napájení tabulí",       say: "Nejdřív proud, jinak se nic nerozsvítí." },
        { part: "switch",     text: "Zkontrolovat switch v rozvaděči", say: "Rozvaděč je plný holubího peří…" },
        { part: "kabel",      text: "Vyměnit kabel k nástupišti 3",  say: "Tenhle kabel někdo přejel vozíkem." },
        { part: "ventilator", text: "Vyčistit ventilátor serveru",   say: "Ventilátor je ucpaný prachem." },
        { part: "sitovka",    text: "Ověřit síťovku řídicího PC",    say: "Síťovka v řídicím PC je v pořádku." },
        { part: "mb",         text: "Spustit tabule a test",         say: "Rozsvěcujeme tabule!" }
      ]
    }
  ];

  const MAIN_MISSIONS = 5; // šéfová mluví o pěti zakázkách; zbytek se odemkne jako bonus po zvratu
  const missionLabel = (i) => (i < MAIN_MISSIONS ? `Mise ${i + 1}` : `Bonus ${i - MAIN_MISSIONS + 1}`);
  const PRAISE = ["Přesně tak!", "Bingo!", "Jako profík!", "Výborně!", "Šéf bude koukat!", "Paráda!"];
  const OOPS = ["Au, to jiskřilo…", "Tohle nebylo ono.", "Zákazník se mračí…", "Ups!", "To chce manuál…"];

  /* ================= POMOCNÉ ================= */
  const $ = (id) => document.getElementById(id);
  // dotykové zařízení (iPhone, iPad, Android) → dotykové ovládání a nižší náročnost
  const IS_TOUCH = (window.matchMedia && matchMedia("(pointer: coarse)").matches) || (navigator.maxTouchPoints > 1 && "ontouchstart" in window);
  if (IS_TOUCH) document.documentElement.classList.add("touch");
  const touch = { mx: 0, my: 0 }; // virtuální joystick, −1…1
  const rand = (a, b) => a + Math.random() * (b - a);
  const pick = (arr) => arr[Math.floor(Math.random() * arr.length)];
  const shuffle = (arr) => {
    const a = arr.slice();
    for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; }
    return a;
  };
  const fmtKc = (n) => n.toLocaleString("cs-CZ") + " Kč";
  const store = {
    get() { try { return JSON.parse(localStorage.getItem(BEST_KEY)) || null; } catch { return null; } },
    set(v) { try { localStorage.setItem(BEST_KEY, JSON.stringify(v)); } catch { /* nevadí */ } }
  };

  /* ================= ZVUK =================
   * Vše generované přes Web Audio API (žádné zvukové soubory):
   * hudba, ruch města, ptáci, kroky, motory, klaksony a efekty.
   */
  /* ---------- RÁDIO: hudba na pozadí z music.js (jedna písnička ve smyčce) ---------- */
  const radio = {
    tracks: (typeof MUSIC !== "undefined" ? MUSIC : []).map((t) => ({ ...t })),
    i: 0, el: null, errors: 0,
    get on() { return this.tracks.length > 0; },
    src(t) {
      const d = !t.url && typeof MUSIC_DATA !== "undefined" && MUSIC_DATA[t.file];
      if (d) { // verze v jednom HTML souboru: base64 → Blob (úspornější než obří data: URL)
        const bin = atob(d.slice(d.indexOf(",") + 1)), u = new Uint8Array(bin.length);
        for (let k = 0; k < bin.length; k++) u[k] = bin.charCodeAt(k);
        t.url = URL.createObjectURL(new Blob([u], { type: "audio/mpeg" }));
      }
      return t.url || t.file;
    },
    ensure() {
      if (this.el) return true;
      if (!this.on) return false;
      const el = this.el = new Audio(); el.preload = "auto"; el.volume = 0; el.loop = this.tracks.length === 1;
      el.addEventListener("ended", () => this.next(false));
      el.addEventListener("playing", () => { this.errors = 0; });
      el.addEventListener("error", () => { if (++this.errors < this.tracks.length) this.next(false); });
      el.src = this.src(this.tracks[this.i]);
      return true;
    },
    title() { return this.on ? this.tracks[this.i].title : "bez hudby"; },
    showNow() { const n = document.getElementById("radio-now"); if (n) n.textContent = "📻 " + this.title(); },
    play(i, show = true) {
      if (!this.on) return;
      this.i = (i + this.tracks.length) % this.tracks.length;
      if (this.el) { this.el.src = this.src(this.tracks[this.i]); this.kick(); }
      this.showNow(); if (show) toast("📻 " + this.title());
    },
    next(show = true) { this.play(this.i + 1, show); },
    wanted() { return this.on && audio.level === 0 && G.mode !== "pause" && (G.started || G.mode === "end"); },
    kick() { if (this.ensure() && this.wanted() && this.el.paused) this.el.play().catch(() => {}); },
    update() {
      if (!this.ensure()) return;
      const want = this.wanted();
      if (want && this.el.paused) this.kick();
      else if (!want && !this.el.paused) this.el.pause();
      const voice = VO.cur || VO.el;
      const vol = !want || CS.video ? 0 : voice || G.mode === "cutscene" ? 0.12 : G.mode === "dialog" ? 0.22
        : G.mode === "repair" || G.mode === "notes" || G.mode === "result" ? 0.3 : 0.65;
      // plynulé ztlumení (na iPhonu hlasitost řídí tlačítka telefonu)
      const v = this.el.volume + (vol - this.el.volume) * 0.12;
      this.el.volume = Math.max(0, Math.min(1, Math.abs(v - vol) < 0.01 ? vol : v));
    },
  };
  // mobilní prohlížeče pustí přehrávání jen po dotyku / kliknutí
  ["pointerdown", "keydown", "touchend"].forEach((ev) => window.addEventListener(ev, () => radio.kick(), true));

  const AUDIO_KEY = "technik-topologie-audio";
  const audio = {
    ctx: null, master: null, sfx: null, music: null, amb: null, noise: null,
    level: (() => { try { return +(localStorage.getItem(AUDIO_KEY) ?? 0) || 0; } catch { return 0; } })(), // 0 vše, 1 bez hudby, 2 ticho
    init() {
      if (this.ctx) { if (this.ctx.state === "suspended") this.ctx.resume(); return true; }
      try {
        const ctx = this.ctx = new (window.AudioContext || window.webkitAudioContext)();
        this.master = ctx.createGain(); this.master.connect(ctx.destination);
        this.sfx = ctx.createGain(); this.sfx.connect(this.master);
        this.amb = ctx.createGain(); this.amb.gain.value = 0; this.amb.connect(this.master);
        // bílý šum (bicí, kroky, ruch města)
        const buf = ctx.createBuffer(1, ctx.sampleRate, ctx.sampleRate), d = buf.getChannelData(0);
        for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
        this.noise = buf;
        // ruch města: šum přes dolní propust
        const src = ctx.createBufferSource(); src.buffer = buf; src.loop = true;
        const lp = ctx.createBiquadFilter(); lp.type = "lowpass"; lp.frequency.value = 260;
        const g = ctx.createGain(); g.gain.value = 0.22;
        src.connect(lp).connect(g).connect(this.amb); src.start();
        // provoz – sdílený hukot motorů okolních aut
        this.traffic = ctx.createOscillator(); this.traffic.type = "sawtooth"; this.traffic.frequency.value = 55;
        const tl = ctx.createBiquadFilter(); tl.type = "lowpass"; tl.frequency.value = 220;
        this.trafficGain = ctx.createGain(); this.trafficGain.gain.value = 0;
        this.traffic.connect(tl).connect(this.trafficGain).connect(this.sfx); this.traffic.start();
        this.applyLevel();
        return true;
      } catch { this.ctx = null; return false; }
    },
    applyLevel() {
      if (this.ctx) {
        const t = this.ctx.currentTime;
        this.master.gain.setTargetAtTime(this.level === 2 ? 0 : 0.9, t, 0.05);
      }
      const b = document.getElementById("btn-audio");
      if (b) { b.textContent = ["🔊", "🎵✕", "🔇"][this.level]; b.title = ["Zvuk: vše zapnuto (M)", "Zvuk: bez hudby (M)", "Zvuk: vypnuto (M)"][this.level]; }
    },
    cycle() {
      this.level = (this.level + 1) % 3;
      try { localStorage.setItem(AUDIO_KEY, String(this.level)); } catch { /* nevadí */ }
      this.init(); this.applyLevel();
      toast(["🔊 Zvuk i hudba zapnuty", "🎵 Hudba vypnuta, efekty běží", "🔇 Zvuk vypnut"][this.level]);
    },
    setAmbient(v) { if (this.ctx) this.amb.gain.setTargetAtTime(v, this.ctx.currentTime, 0.4); },

    /* ---------- nástroje ---------- */
    tone(freq, t, dur, type, vol, dest, attack = 0.005) {
      const c = this.ctx, o = c.createOscillator(), g = c.createGain();
      o.type = type; o.frequency.setValueAtTime(freq, t);
      g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(vol, t + attack);
      g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
      o.connect(g).connect(dest); o.start(t); o.stop(t + dur + 0.05);
      return o;
    },
    noiseHit(t, dur, vol, type, freq, dest, q = 1) {
      const c = this.ctx, src = c.createBufferSource(), f = c.createBiquadFilter(), g = c.createGain();
      src.buffer = this.noise; f.type = type; f.frequency.value = freq; f.Q.value = q;
      g.gain.setValueAtTime(vol, t); g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
      src.connect(f).connect(g).connect(dest); src.start(t, Math.random() * 0.5); src.stop(t + dur + 0.02);
    },

  };

  const sound = {
    get ctx() { return audio.ctx; },
    beep(freq, dur = 0.12, type = "square", delay = 0, vol = 0.05) {
      if (!audio.init()) return;
      try { audio.tone(freq, audio.ctx.currentTime + delay, dur, type, vol, audio.sfx); } catch { /* bez zvuku */ }
    },
    ok() { this.beep(660, .1); this.beep(880, .15, "square", .1); },
    bad() { this.beep(200, .25, "sawtooth"); this.beep(140, .3, "sawtooth", .15); },
    win() { [523, 659, 784, 1046].forEach((f, i) => this.beep(f, .2, "triangle", i * .12, .08)); },
    pickup() { [880, 1175, 1568].forEach((f, i) => this.beep(f, .08, "triangle", i * .06, .06)); },
    tick() { this.beep(1200, .03, "sine", 0, .03); },
    jump() { this.beep(320, .12, "triangle", 0, .04); },
    step(loud) {
      if (!audio.ctx) return;
      try { audio.noiseHit(audio.ctx.currentTime, 0.06, loud ? 0.22 : 0.15, "bandpass", 500 + Math.random() * 300, audio.sfx, 1.2); } catch { /* nic */ }
    },
    // klakson: dva tóny (dvojzvuk), drží celou dobu a na konci krátce dozní
    horn(vol = 0.05, dur = 1.5) {
      if (vol < 0.004 || !audio.init()) return;
      try {
        const c = audio.ctx, t = c.currentTime, f = c.createBiquadFilter(), g = c.createGain();
        f.type = "lowpass"; f.frequency.value = 2200;
        g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(vol, t + 0.03);
        g.gain.setValueAtTime(vol, t + dur - 0.1); g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
        f.connect(g).connect(audio.sfx);
        [415, 523].forEach((fr, i) => {
          const o = c.createOscillator(); o.type = i ? "square" : "sawtooth";
          o.frequency.setValueAtTime(fr, t); o.detune.value = i ? 6 : -6;
          o.connect(f); o.start(t); o.stop(t + dur + 0.05);
        });
      } catch { /* bez zvuku */ }
    },
    bird() {
      if (!audio.ctx) return;
      const c = audio.ctx, t0 = c.currentTime, n = 2 + Math.floor(Math.random() * 4), base = 2200 + Math.random() * 1600;
      for (let i = 0; i < n; i++) {
        const t = t0 + i * 0.13, o = c.createOscillator(), g = c.createGain();
        o.type = "sine"; o.frequency.setValueAtTime(base, t); o.frequency.exponentialRampToValueAtTime(base * 1.5, t + 0.07);
        g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(0.03, t + 0.01); g.gain.exponentialRampToValueAtTime(0.0001, t + 0.09);
        o.connect(g).connect(audio.amb); o.start(t); o.stop(t + 0.1);
      }
    },
    hey() { this.beep(700, .09, "triangle", 0, .05); this.beep(560, .14, "triangle", .09, .05); }
  };

  /* =====================================================================
   *  3D SCÉNA – Brno-Slatina (mapa z OpenStreetMap, modely z Blenderu)
   * ===================================================================== */
  const canvas = $("world");
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, IS_TOUCH ? 1.5 : 2));
  renderer.setSize(window.innerWidth, window.innerHeight);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.outputEncoding = THREE.sRGBEncoding;

  const scene = new THREE.Scene();
  const SKY = 0x9cc7f0;
  scene.fog = new THREE.Fog(SKY, 140, 520);
  {
    const c = document.createElement("canvas"); c.width = 2; c.height = 256;
    const g = c.getContext("2d"), gr = g.createLinearGradient(0, 0, 0, 256);
    gr.addColorStop(0, "#3b82f6"); gr.addColorStop(0.55, "#9cc7f0"); gr.addColorStop(1, "#e0f2ff");
    g.fillStyle = gr; g.fillRect(0, 0, 2, 256);
    const tex = new THREE.CanvasTexture(c); tex.encoding = THREE.sRGBEncoding;
    scene.add(new THREE.Mesh(new THREE.SphereGeometry(1200, 24, 12),
      new THREE.MeshBasicMaterial({ map: tex, side: THREE.BackSide, fog: false, depthWrite: false })));
  }
  const camera = new THREE.PerspectiveCamera(62, window.innerWidth / window.innerHeight, 0.1, 2000);

  scene.add(new THREE.HemisphereLight(0xdbeafe, 0x4b6638, 0.5));
  const sun = new THREE.DirectionalLight(0xfff3dd, 0.8);
  sun.castShadow = true;
  sun.shadow.mapSize.set(IS_TOUCH ? 1024 : 2048, IS_TOUCH ? 1024 : 2048);
  Object.assign(sun.shadow.camera, { left: -55, right: 55, top: 55, bottom: -55, near: 1, far: 300 });
  sun.shadow.bias = -0.0008;
  scene.add(sun, sun.target);

  // kreslený (toon) vzhled
  const gradientMap = (() => {
    const d = new Uint8Array([95, 95, 95, 175, 175, 175, 235, 235, 235]);
    const t = new THREE.DataTexture(d, 3, 1, THREE.RGBFormat);
    t.minFilter = t.magFilter = THREE.NearestFilter; t.needsUpdate = true;
    return t;
  })();
  const matCache = new Map();
  const toon = (color, extra = {}) => {
    const key = color + JSON.stringify(extra);
    if (!extra.map && matCache.has(key)) return matCache.get(key);
    const m = new THREE.MeshToonMaterial(Object.assign({ color, gradientMap }, extra));
    if (!extra.map) matCache.set(key, m);
    return m;
  };
  const box = (w, h, d, color, x = 0, y = 0, z = 0, shadow = true) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), typeof color === "number" ? toon(color) : color);
    m.position.set(x, y, z);
    m.castShadow = shadow; m.receiveShadow = true;
    return m;
  };
  // materiály z GLB (Blender) → toon; recolor = { názevMateriálu: barva }
  function toonify(root, { shadows = true, recolor = null } = {}) {
    root.traverse((o) => {
      if (!o.isMesh) return;
      const m = o.material;
      if (m.map) m.map.encoding = THREE.sRGBEncoding;
      const col = recolor && recolor[m.name] != null ? new THREE.Color(recolor[m.name]) : m.color;
      const t = new THREE.MeshToonMaterial({ color: col, map: m.map || null, gradientMap, skinning: !!o.isSkinnedMesh,
        emissive: m.emissive || new THREE.Color(0), name: m.name });
      o.material = t; o.castShadow = shadows; o.receiveShadow = true;
    });
  }

  const colliders = [];   // {x1,x2,z1,z2} – auta, zákazníci, tabule
  const camBlockers = []; // meshe, kterými kamera neprojde
  const addCollider = (x, z, w, d) => colliders.push({ x1: x - w / 2, x2: x + w / 2, z1: z - d / 2, z2: z + d / 2 });
  function shade(hex, f) { const c = new THREE.Color(hex); c.multiplyScalar(f); return c.getHex(); }

  /* ---------- město ---------- */
  const MAP = ASSETS.map, PLACES = ASSETS.places, HALF = MAP.half;
  {
    const LIM = HALF + 12, inn = ([x, z]) => Math.abs(x) <= LIM && Math.abs(z) <= LIM;
    MAP.roads = MAP.roads.flatMap((r) => {
      const runs = []; let cur = [];
      r.pts.forEach((p) => { if (inn(p)) cur.push(p); else { if (cur.length > 1) runs.push(cur); cur = []; } });
      if (cur.length > 1) runs.push(cur);
      return runs.map((pts) => ({ ...r, pts }));
    });
  }
  {
    const city = ASSETS.city.scene;
    toonify(city);
    city.traverse((o) => {
      if (!o.isMesh) return;
      if (/^(ground|roads|paths|roadlines|parks|pitch|parking)/.test(o.name)) o.castShadow = false;
      if (/^(walls|roofs)/.test(o.name)) { camBlockers.push(o); o.material.side = THREE.DoubleSide; }
    });
    scene.add(city);
    // okolí za hranou mapy (pole) – ať svět nekončí do prázdna
    const far = new THREE.Mesh(new THREE.PlaneGeometry(4000, 4000), toon(0x5d8a3f));
    far.rotation.x = -Math.PI / 2; far.position.y = -0.06; far.receiveShadow = true; scene.add(far);
    // vzdálené kopce
    for (let i = 0; i < 30; i++) {
      const a = (i / 30) * Math.PI * 2, r = rand(620, 760);
      const hill = new THREE.Mesh(new THREE.ConeGeometry(rand(60, 120), rand(50, 110), 7), toon(pick([0x4d7c3a, 0x5b8c45, 0x3f6d32])));
      hill.position.set(Math.cos(a) * r, 0, Math.sin(a) * r); scene.add(hill);
    }
    // živý plot na hraně hrací plochy
    const hedge = toon(0x2f6b2a), H = HALF + 18;
    [[0, -H, H * 2, 2], [0, H, H * 2, 2], [-H, 0, 2, H * 2], [H, 0, 2, H * 2]].forEach(([x, z, w, d]) => {
      const m = box(w, 1.6, d, hedge, x, 0.8, z, false); scene.add(m);
    });
  }

  /* ---------- kolize s budovami (polygony z OSM, mřížka 20 m) ---------- */
  const grid = new Map();
  MAP.buildings.forEach((poly, i) => {
    let x0 = 1e9, x1 = -1e9, z0 = 1e9, z1 = -1e9;
    poly.forEach(([x, z]) => { x0 = Math.min(x0, x); x1 = Math.max(x1, x); z0 = Math.min(z0, z); z1 = Math.max(z1, z); });
    for (let gx = Math.floor(x0 / 20); gx <= Math.floor(x1 / 20); gx++)
      for (let gz = Math.floor(z0 / 20); gz <= Math.floor(z1 / 20); gz++) {
        const k = gx + "," + gz; if (!grid.has(k)) grid.set(k, []); grid.get(k).push(i);
      }
  });
  function inPoly(x, z, p) {
    let c = false;
    for (let i = 0, j = p.length - 1; i < p.length; j = i++) {
      const xi = p[i][0], zi = p[i][1], xj = p[j][0], zj = p[j][1];
      if ((zi > z) !== (zj > z) && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi) c = !c;
    }
    return c;
  }
  // stromy (kmeny) z mapy – [x, z] v herních souřadnicích
  const PED_OFF = 2.1;   // chodník: osa chodce od kraje silnice
  const tgrid = new Map();
  (MAP.trees || []).forEach((t) => {
    const k = Math.floor(t[0] / 20) + "," + Math.floor(t[1] / 20);
    if (!tgrid.has(k)) tgrid.set(k, []); tgrid.get(k).push(t);
  });
  function treeAt(x, z, r = 0) {
    const gx = Math.floor(x / 20), gz = Math.floor(z / 20);
    for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) {
      const l = tgrid.get(gx + i + "," + (gz + j));
      if (l) for (const t of l) if (Math.hypot(t[0] - x, t[1] - z) < r + 0.45) return true;
    }
    return false;
  }
  // je bod (s poloměrem r) uvnitř budovy, v kmeni stromu nebo mimo mapu?
  function solid(x, z, r = 0.4) {
    if (Math.abs(x) > HALF + 17 || Math.abs(z) > HALF + 17) return true;
    if (tgrid.size && treeAt(x, z, r)) return true;
    const ids = grid.get(Math.floor(x / 20) + "," + Math.floor(z / 20));
    if (!ids) return false;
    for (const i of ids) {
      const p = MAP.buildings[i];
      if (inPoly(x, z, p) || inPoly(x + r, z, p) || inPoly(x - r, z, p) || inPoly(x, z + r, p) || inPoly(x, z - r, p)) return true;
    }
    return false;
  }

  /* ---------- ulice (graf pro provoz a chodce) ---------- */
  const DRIVE = new Set(["primary", "secondary", "tertiary", "unclassified", "residential", "living_street", "service"]);
  const WALKONLY = new Set(["footway", "path", "pedestrian", "steps", "cycleway", "track"]);
  function nearestRoad(x, z, filter) {
    let best = { d: 1e9 };
    for (const r of MAP.roads) {
      if (filter && !filter(r)) continue;
      for (let i = 0; i < r.pts.length - 1; i++) {
        const [ax, az] = r.pts[i], [bx, bz] = r.pts[i + 1];
        const dx = bx - ax, dz = bz - az, L2 = dx * dx + dz * dz || 1;
        const t = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / L2));
        const px = ax + dx * t, pz = az + dz * t, d = Math.hypot(x - px, z - pz);
        if (d < best.d) best = { d, x: px, z: pz, name: r.name, w: r.w, type: r.type, rot: Math.atan2(dx, dz) };
      }
    }
    return best;
  }
  // graf: uzly = křižovatky a konce, hrany = úseky polylinie mezi nimi
  function buildGraph(filter) {
    const key = (p) => p[0].toFixed(1) + "," + p[1].toFixed(1);
    const roads = MAP.roads.filter(filter), count = new Map();
    roads.forEach((r) => r.pts.forEach((p, i) => { const k = key(p); count.set(k, (count.get(k) || 0) + (i === 0 || i === r.pts.length - 1 ? 2 : 1)); }));
    const nodes = new Map(), edges = [];
    const node = (p) => { const k = key(p); if (!nodes.has(k)) nodes.set(k, { k, x: p[0], z: p[1], out: [] }); return nodes.get(k); };
    roads.forEach((r) => {
      let cur = [r.pts[0]];
      for (let i = 1; i < r.pts.length; i++) {
        cur.push(r.pts[i]);
        if (i === r.pts.length - 1 || count.get(key(r.pts[i])) > 1) {
          const a = node(cur[0]), b = node(cur[cur.length - 1]);
          const seg = []; let L = 0;
          for (let j = 0; j < cur.length - 1; j++) {
            const l = Math.hypot(cur[j + 1][0] - cur[j][0], cur[j + 1][1] - cur[j][1]);
            seg.push({ s: L, l, ax: cur[j][0], az: cur[j][1], dx: (cur[j + 1][0] - cur[j][0]) / (l || 1), dz: (cur[j + 1][1] - cur[j][1]) / (l || 1) });
            L += l;
          }
          if (L > 2 && a !== b) { const e = { a, b, seg, L, w: r.w, type: r.type, name: r.name }; edges.push(e); a.out.push(e); b.out.push(e); }
          cur = [r.pts[i]];
        }
      }
    });
    // největší souvislá komponenta
    let bestComp = null;
    const seen = new Set();
    for (const n of nodes.values()) {
      if (seen.has(n)) continue;
      const comp = [], st = [n]; seen.add(n);
      while (st.length) { const m = st.pop(); comp.push(m); m.out.forEach((e) => { const o = e.a === m ? e.b : e.a; if (!seen.has(o)) { seen.add(o); st.push(o); } }); }
      if (!bestComp || comp.length > bestComp.length) bestComp = comp;
    }
    const inComp = new Set(bestComp);
    return { edges: edges.filter((e) => inComp.has(e.a)), all: edges };
  }
  // bod na hraně: s = vzdálenost od uzlu a (dir 1) nebo od b (dir −1); vrací pozici a směr pohybu
  function edgePoint(e, s, dir) {
    const u = dir > 0 ? s : e.L - s;
    let sg = e.seg[0];
    for (const q of e.seg) { if (u >= q.s) sg = q; else break; }
    const t = Math.max(0, Math.min(sg.l, u - sg.s));
    return { x: sg.ax + sg.dx * t, z: sg.az + sg.dz * t, fx: sg.dx * dir, fz: sg.dz * dir };
  }
  const ROADG = buildGraph((r) => DRIVE.has(r.type) && r.w >= 4.5);
  const WALKG = buildGraph((r) => DRIVE.has(r.type) || WALKONLY.has(r.type));

  /* ---------- auta (dají se řídit!) ---------- */
  const cars = [];
  const CAR_W = 1.95, CAR_L = 4.25;
  function carBounds(x, z, rot) {
    const s = Math.abs(Math.sin(rot)), c = Math.abs(Math.cos(rot));
    const hw = (CAR_W / 2) * c + (CAR_L / 2) * s, hd = (CAR_W / 2) * s + (CAR_L / 2) * c;
    // AABB jen pro rychlé vyřazení; skutečný tvar auta je natočený obdélník (obb)
    return { x1: x - hw, x2: x + hw, z1: z - hd, z2: z + hd, obb: { x, z, rot, hw: CAR_W / 2, hl: CAR_L / 2 } };
  }
  const obbOf = (k) => k.obb || { x: (k.x1 + k.x2) / 2, z: (k.z1 + k.z2) / 2, rot: 0, hw: (k.x2 - k.x1) / 2, hl: (k.z2 - k.z1) / 2 };
  // test oddělující osou (SAT) pro dva natočené obdélníky
  function obbHit(A, B) {
    const ax = [Math.cos(A.rot), -Math.sin(A.rot)], af = [Math.sin(A.rot), Math.cos(A.rot)];
    const bx = [Math.cos(B.rot), -Math.sin(B.rot)], bf = [Math.sin(B.rot), Math.cos(B.rot)];
    const dx = B.x - A.x, dz = B.z - A.z;
    for (const u of [ax, af, bx, bf]) {
      const ra = A.hw * Math.abs(ax[0] * u[0] + ax[1] * u[1]) + A.hl * Math.abs(af[0] * u[0] + af[1] * u[1]);
      const rb = B.hw * Math.abs(bx[0] * u[0] + bx[1] * u[1]) + B.hl * Math.abs(bf[0] * u[0] + bf[1] * u[1]);
      if (Math.abs(dx * u[0] + dz * u[1]) >= ra + rb) return false;
    }
    return true;
  }
  const overlaps = (a, b) => a.x1 < b.x2 && a.x2 > b.x1 && a.z1 < b.z2 && a.z2 > b.z1 && (!a.obb && !b.obb || obbHit(obbOf(a), obbOf(b)));
  // narazí auto (střed + 4 rohy + čelo) do budovy?
  function carSolid(x, z, rot) {
    const fx = Math.sin(rot), fz = Math.cos(rot), rx = fz, rz = -fx, hl = CAR_L / 2 - 0.15, hw = CAR_W / 2 - 0.1;
    return solid(x, z, 0.3) || solid(x + fx * hl + rx * hw, z + fz * hl + rz * hw, 0) || solid(x + fx * hl - rx * hw, z + fz * hl - rz * hw, 0)
      || solid(x - fx * hl + rx * hw, z - fz * hl + rz * hw, 0) || solid(x - fx * hl - rx * hw, z - fz * hl - rz * hw, 0);
  }
  const CAR_COLORS = [0xef4444, 0x3b82f6, 0xf59e0b, 0x10b981, 0xec4899, 0xf5f5f5, 0x8b5cf6, 0x06b6d4, 0xf97316, 0x84cc16, 0x334155, 0x9ca3af];
  function carMesh(color) {
    const g = ASSETS.car.scene.clone(true);
    toonify(g, { recolor: { paint: color ?? pick(CAR_COLORS) } });
    const body = g.getObjectByName("car") || g;
    const wheels = ["wheel_FL", "wheel_FR", "wheel_RL", "wheel_RR"].map((n) => g.getObjectByName(n)).filter(Boolean);
    g.rotation.y = Math.PI; // model má předek (světla) na -z, hra jezdí dopředu po +z
    const wrap = new THREE.Group(); wrap.add(g);
    return { g: wrap, body, wheels, bodyY: body.position.y };
  }
  function car(x, z, rotY, color) {
    const bounds = carBounds(x, z, rotY);
    if (colliders.some((c) => overlaps(c, bounds)) || carSolid(x, z, rotY)) return null; // místo je obsazené
    const m = carMesh(color);
    m.g.position.set(x, 0, z); m.g.rotation.y = rotY; scene.add(m.g);
    const c = { g: m.g, body: m.body, bodyY: m.bodyY, wheels: m.wheels, x, z, rot: rotY, speed: 0, steer: 0, col: bounds };
    colliders.push(bounds);
    cars.push(c);
    return c;
  }

  function makeSign(text, color, w = 5.2) {
    const c = document.createElement("canvas"); c.width = 512; c.height = 96;
    const g = c.getContext("2d");
    g.fillStyle = "#" + new THREE.Color(color).getHexString(); g.fillRect(0, 0, 512, 96);
    g.fillStyle = "#ffffff"; g.fillRect(8, 8, 496, 80);
    g.fillStyle = "#1f2937"; g.font = "bold 40px Arial Black, Arial, sans-serif";
    g.textAlign = "center"; g.textBaseline = "middle";
    let fs = 40; while (g.measureText(text).width > 470 && fs > 18) { fs -= 2; g.font = `bold ${fs}px Arial Black, Arial, sans-serif`; }
    g.fillText(text, 256, 50);
    const t = new THREE.CanvasTexture(c); t.encoding = THREE.sRGBEncoding;
    return new THREE.Mesh(new THREE.PlaneGeometry(w, w * 96 / 512), new THREE.MeshBasicMaterial({ map: t }));
  }

  /* ---------- mraky ---------- */
  const clouds = [];
  for (let i = 0; i < 18; i++) {
    const g = new THREE.Group();
    for (let k = 0; k < 5; k++) {
      const s = new THREE.Mesh(new THREE.IcosahedronGeometry(rand(6, 12), 1), new THREE.MeshLambertMaterial({ color: 0xffffff, flatShading: true }));
      s.position.set(k * 9 - 18, rand(-2, 2), rand(-4, 4)); g.add(s);
    }
    g.position.set(rand(-600, 600), rand(110, 160), rand(-600, 600));
    scene.add(g); clouds.push(g);
  }

  /* =====================================================================
   *  POSTAVY – modely z Blenderu (kostra + animace Idle/Walk/Run/Talk/Phone…)
   * ===================================================================== */
  const CHAR_SHADOW = !IS_TOUCH;
  function makeChar(kind = "person", recolor = null, shadows = CHAR_SHADOW) {
    const src = ASSETS.people[kind] || ASSETS.people.person;
    const root = THREE.SkeletonUtils.clone(src.scene);
    toonify(root, { shadows, recolor });
    root.traverse((o) => { if (o.isMesh) o.frustumCulled = false; });
    const mixer = new THREE.AnimationMixer(root), acts = {};
    src.animations.forEach((a) => (acts[a.name] = mixer.clipAction(a)));
    scene.add(root);
    const ch = { root, mixer, acts, cur: null, hold: null, phase: 0 };
    setAnim(ch, "Idle", 0);
    ch.mixer.update(Math.random() * 2);
    return ch;
  }
  function setAnim(ch, name, fade = 0.2) {
    if (ch.cur === name || !ch.acts[name]) return;
    const next = ch.acts[name]; next.reset().play();
    if (ch.cur && fade) ch.acts[ch.cur].crossFadeTo(next, fade, false); else if (ch.cur) ch.acts[ch.cur].stop();
    ch.cur = name;
  }
  // rychlost v m/s → animace; ch.hold = vynucená animace (telefon, mluvení…)
  function animateChar(ch, speed, dt, airborne) {
    if (!ch) return;
    if (airborne) setAnim(ch, "Run", 0.1);
    else if (speed > 5.5) setAnim(ch, "Run");
    else if (speed > 0.3) setAnim(ch, "Walk");
    else setAnim(ch, ch.hold || "Idle");
    const a = ch.acts[ch.cur];
    if (a) a.timeScale = ch.cur === "Walk" ? Math.max(0.6, speed / 3.6) : ch.cur === "Run" ? (airborne ? 0.2 : Math.max(0.8, speed / 7.5)) : 1;
    ch.phase += dt * Math.max(speed, 0) * 1.7;
    ch.mixer.update(dt);
  }
  const player = makeChar("technik", null, true);

  // zákazníci: vzhled podle postavy z příběhu
  const NPC_LOOK = {
    bilkova: ["person_f", { shirt: 0xec4899, hair: 0x3f2a1d, pants: 0x374151 }],
    kos: ["person", { shirt: 0x22c55e, hair: 0x9ca3af, pants: 0x374151 }],
    vlk: ["person", { shirt: 0x78350f, hair: 0x9ca3af, pants: 0x374151 }],
    stastna: ["person_f", { shirt: 0xf8fafc, hair: 0x1f2937, pants: 0xe5e7eb }],
    petr: ["petr"], profesor: ["profesor"], ridic: ["ridic"], plechacek: ["plechacek"]
  };
  const PLACE_KEYS = ["ucetni", "skola", "muzeum", "klinika", "netcore", "univerzita", "taxi", "nadrazi"];
  MISSIONS.forEach((M, i) => {
    const P = PLACES[PLACE_KEYS[i]];
    M.place = P;
    // značka před vchodem: co nejdál (max 7 m), ale nikdy na silnici
    for (const d of [7, 6, 5, 4.2, 3.5, 2.8]) {
      const x = P.door[0] + P.nx * d, z = P.door[1] + P.nz * d, r = nearestRoad(x, z, (q) => DRIVE.has(q.type));
      if (r.d > r.w / 2 + 1.4 && !solid(x, z, 1)) { P.x = x; P.z = z; break; }
      if (d === 2.8) { P.x = P.door[0] + P.nx * 2.8; P.z = P.door[1] + P.nz * 2.8; }
    }
    M.pos = new THREE.Vector3(P.x, 0, P.z);
    const nx = P.nx, nz = P.nz, tx = -nz, tz = nx;        // n = ven z budovy, t = podél fasády
    // dveře, markýza a cedule na fasádě
    const face = Math.atan2(nx, nz), dx = P.door[0], dz = P.door[1];
    const door = box(1.7, 2.4, 0.25, 0x1f2937, dx + nx * 0.1, 1.2, dz + nz * 0.1, false); door.rotation.y = face; scene.add(door);
    const glassM = box(1.3, 1.9, 0.05, 0x93c5fd, dx + nx * 0.25, 1.15, dz + nz * 0.25, false); glassM.rotation.y = face; scene.add(glassM);
    const aw = box(3.6, 0.22, 1.5, shade(M.color, 0.8), dx + nx * 0.75, 2.75, dz + nz * 0.75); aw.rotation.y = face; scene.add(aw);
    camBlockers.push(door, aw);
    const sign = makeSign(M.client, M.color, Math.min(7.5, Math.max(4.5, P.face * 0.6)));
    sign.position.set(dx + nx * 0.22, Math.min(P.h - 0.5, 3.7), dz + nz * 0.22); sign.rotation.y = face; scene.add(sign);
    // zákazník stojí vedle vchodu
    const [kind, rec] = NPC_LOOK[M.speaker] || ["person", { shirt: M.npc.shirt, hair: M.npc.hair }];
    const npc = makeChar(kind, rec || null);
    const px = P.door[0] + nx * 1.6 + tx * 2.2, pz = P.door[1] + nz * 1.6 + tz * 2.2;   // zákazník u vchodu, kousek stranou
    npc.root.position.set(px, 0, pz);
    npc.root.rotation.y = Math.atan2(nx, nz);
    M.npcChar = npc;
    // vykřičník
    const ex = new THREE.Group();
    ex.add(box(0.2, 0.62, 0.2, 0xfacc15, 0, 0.28, 0, false), box(0.2, 0.2, 0.2, 0xfacc15, 0, -0.24, 0, false));
    ex.position.set(0, 2.45, 0); npc.root.add(ex);
    M.exMark = ex;
    addCollider(px, pz, 0.7, 0.7);
  });

  /* ---------- cílová značka ---------- */
  const marker = new THREE.Group();
  {
    const ring = new THREE.Mesh(new THREE.TorusGeometry(1.4, 0.1, 8, 40), new THREE.MeshBasicMaterial({ color: 0xfacc15 }));
    ring.rotation.x = Math.PI / 2; ring.position.y = 0.15; marker.add(ring);
    const disc = new THREE.Mesh(new THREE.CircleGeometry(1.4, 40), new THREE.MeshBasicMaterial({ color: 0xfacc15, transparent: true, opacity: 0.25, depthWrite: false }));
    disc.rotation.x = -Math.PI / 2; disc.position.y = 0.12; marker.add(disc);
    const beam = new THREE.Mesh(new THREE.CylinderGeometry(0.9, 0.9, 160, 20, 1, true),
      new THREE.MeshBasicMaterial({ color: 0xfde047, transparent: true, opacity: 0.22, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, fog: false }));
    beam.position.y = 80; marker.add(beam); marker.userData.beam = beam;
    const wrench = new THREE.Group();
    wrench.add(box(0.2, 0.9, 0.12, 0xfacc15, 0, 0, 0, false));
    wrench.add(box(0.5, 0.2, 0.12, 0xfacc15, 0, 0.48, 0, false));
    wrench.position.y = 1.7; marker.add(wrench); marker.userData.wrench = wrench;
    scene.add(marker);
  }

  /* ---------- start: náměstí uprostřed Slatiny ---------- */
  const START = (() => {
    const r = nearestRoad(0, 0, (q) => DRIVE.has(q.type) && q.w >= 5);
    const nx = Math.cos(r.rot), nz = -Math.sin(r.rot);   // kolmo k silnici
    for (const side of [1, -1]) for (const off of [r.w / 2 + 1.6, r.w / 2 + 3, r.w / 2 + 0.8]) {
      const x = r.x + nx * off * side, z = r.z + nz * off * side;
      if (!solid(x, z, 0.6)) return { x, z, road: r, side };
    }
    return { x: r.x, z: r.z, road: r, side: 1 };
  })();
  // auta u startu, ať hned nějaké najdeš
  {
    const r = START.road, nx = Math.cos(r.rot), nz = -Math.sin(r.rot), fx = Math.sin(r.rot), fz = Math.cos(r.rot);
    const off = (r.w / 2 + 0.6) * START.side;
    const heading = r.rot + (START.side > 0 ? Math.PI : 0);   // n míří vlevo od směru silnice → tam se jede opačně
    car(r.x + nx * off + fx * 4, r.z + nz * off + fz * 4, heading, 0xef4444)
      || car(r.x + nx * off - fx * 6, r.z + nz * off - fz * 6, heading, 0xef4444);
  }
  /* =====================================================================
   *  PROVOZ – auta jezdí po skutečných ulicích Slatiny (vpravo), odbočují na křižovatkách
   * ===================================================================== */
  const traffic = [];
  function nextEdge(e, dir) {
    const end = dir > 0 ? e.b : e.a;
    const opts = end.out.filter((o) => o !== e && ROADG.edges.includes(o));
    if (!opts.length) return { e, dir: -dir };                       // slepá ulice → otočka
    // rovně (nejmenší změna směru) jezdí častěji
    const p = edgePoint(e, e.L - 0.01, dir);
    const scored = opts.map((o) => {
      const d = o.a === end ? 1 : -1, q = edgePoint(o, 0.5, d);
      return { e: o, dir: d, dot: p.fx * q.fx + p.fz * q.fz };
    }).sort((a, b) => b.dot - a.dot);
    return Math.random() < 0.55 ? scored[0] : pick(scored);
  }
  // pravý pruh: vzdálenost od osy; v úzkých ulicích (domy těsně u silnice) se auto přimkne blíž ke středu
  function laneOf(e, dir = 1) {
    e.lane = e.lane || {};
    if (e.lane[dir] == null) {
      const base = Math.min(2.2, Math.max(1.3, e.w / 4));
      let best = -1;
      for (let L = base; L >= -0.01 && best < 0; L -= 0.2) {
        let ok = true;
        for (let s = 3; s < e.L - 3 && ok; s += 1.5) {
          const q = edgePoint(e, s, dir);
          if (carSolid(q.x - q.fz * L, q.z + q.fx * L, Math.atan2(q.fx, q.fz))) ok = false;
        }
        if (ok) best = Math.max(0, L);
      }
      e.lane[dir] = best;
    }
    return Math.max(0, e.lane[dir]);
  }
  // úseky, kudy auto vůbec neprojede (domy v cestě), z provozu vyřadíme
  ROADG.edges = ROADG.edges.filter((e) => e.lane == null && laneOf(e, 1) >= 0 && e.lane[1] >= 0 && laneOf(e, -1) >= 0 && e.lane[-1] >= 0);
  // zaparkovaná auta podél ulic (v obytných ulicích u kraje) – nesmí zasahovat do žádného jízdního pruhu
  {
    const laneGrid = new Map();
    for (const e of ROADG.edges) for (const dir of [1, -1]) for (let s = 0; s <= e.L; s += 1.5) {
      const q = edgePoint(e, Math.min(s, e.L), dir), L = laneOf(e, dir), x = q.x - q.fz * L, z = q.z + q.fx * L;
      const k = Math.floor(x / 10) + "," + Math.floor(z / 10);
      if (!laneGrid.has(k)) laneGrid.set(k, []); laneGrid.get(k).push(carBounds(x, z, Math.atan2(q.fx, q.fz)));
    }
    const laneHit = (bb) => {
      const gx = Math.floor((bb.x1 + bb.x2) / 20), gz = Math.floor((bb.z1 + bb.z2) / 20);
      for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) {
        const l = laneGrid.get(gx + i + "," + (gz + j)); if (l && l.some((k) => overlaps(k, bb))) return true;
      }
      return false;
    };
    const parkable = ROADG.all.filter((e) => e.L > 18 && (e.type === "residential" || e.type === "living_street" || e.type === "service"));
    let made = 0;
    for (let tries = 0; tries < 400 && made < (IS_TOUCH ? 22 : 34); tries++) {
      const e = pick(parkable), s = rand(9, e.L - 9), side = Math.random() < 0.5 ? 1 : -1;   // ne u křižovatky
      const p = edgePoint(e, s, 1), rx = -p.fz, rz = p.fx;          // r = vpravo od směru hrany
      const off = (e.w / 2 + 0.6) * side, po = (e.w / 2 + PED_OFF) * side;
      // vedle musí zůstat volný chodník (jinak by chodci procházeli autem)
      if ([-3.4, -1.7, 0, 1.7, 3.4].some((a) => solid(p.x + rx * po + p.fx * a, p.z + rz * po + p.fz * a, 0.6)) || treeAt(p.x + rx * off, p.z + rz * off, 2.6)) continue;
      // auto nesmí zasahovat do jiné silnice (zatáčky, souběžné ulice)
      const cx = p.x + rx * off, cz = p.z + rz * off;
      if ([[0, 0], [p.fx * 2, p.fz * 2], [-p.fx * 2, -p.fz * 2]].some(([ax, az]) => {
        const n = nearestRoad(cx + ax, cz + az, (q) => DRIVE.has(q.type)); return n.d < n.w / 2 - 0.1 && n.d < e.w / 2;
      })) continue;
      const rot = Math.atan2(p.fx, p.fz) + (side > 0 ? 0 : Math.PI);
      if (laneHit(carBounds(cx, cz, rot))) continue;
      if (car(cx, cz, rot)) made++;
    }
  }

  function spawnTraffic(n) {
    const colors = [0xef4444, 0x3b82f6, 0xf59e0b, 0x10b981, 0xec4899, 0xffffff, 0x8b5cf6, 0x06b6d4, 0xf97316, 0x84cc16];
    const big = ROADG.edges.filter((e) => e.L > 25);
    for (let k = 0; k < n; k++) {
      const e = pick(big), m = carMesh(colors[k % colors.length]);
      scene.add(m.g);
      const c = { ...m, e, dir: Math.random() < 0.5 ? 1 : -1, s: rand(3, e.L - 3), speed: 0, max: rand(8, 12.5),
        x: 0, z: 0, rot: 0, ox: 0, oz: 0, blocked: 0, ghost: 0, honked: 0, col: { x1: 0, x2: 0, z1: 0, z2: 0 } };
      c.nx = nextEdge(c.e, c.dir);
      const p = edgePoint(c.e, c.s, c.dir), L = laneOf(c.e, c.dir);
      c.ox = -p.fz * L; c.oz = p.fx * L;   // pravý jízdní pruh
      c.x = p.x + c.ox; c.z = p.z + c.oz; c.rot = Math.atan2(p.fx, p.fz);
      colliders.push(c.col);
      traffic.push(c);
    }
  }
  function updateTraffic(dt) {
    for (const c of traffic) {
      const p = edgePoint(c.e, c.s, c.dir);
      let minAhead = 99, playerAhead = false;
      const check = (x, z, isPlayer) => {
        const dx = x - c.x, dz = z - c.z;
        const along = dx * p.fx + dz * p.fz, lat = Math.abs(dx * p.fz - dz * p.fx);
        if (along > 0.5 && along < 10 && lat < 1.5 && along < minAhead) { minAhead = along; playerAhead = isPlayer; }
      };
      // auto hráče a hráč: vždy překážka, i když se auto právě „protahuje“ zácpou
      const pc = G.car;
      if (pc) {
        const dx = pc.x - c.x, dz = pc.z - c.z, along = dx * p.fx + dz * p.fz, lat = Math.abs(dx * p.fz - dz * p.fx);
        if (along > -1 && along < 10 && lat < 2.6 && along < minAhead) { minAhead = Math.max(0, along); playerAhead = true; }
      }
      if (c.ghost <= 0) {
        for (const o of traffic) if (o !== c) {
          check(o.x, o.z, false);
          // křížící auto na křižovatce: bod 4 m před námi je obsazený
          const ax = c.x + p.fx * 4, az = c.z + p.fz * 4, d = Math.hypot(o.x - ax, o.z - az);
          // přednost zprava: dáme přednost autu, které je napravo od nás
          const rel = (o.x - c.x) * -p.fz + (o.z - c.z) * p.fx;
          if (d < 2.6 && (o.x - c.x) * p.fx + (o.z - c.z) * p.fz > 0.5 && rel > 0) minAhead = Math.min(minAhead, 4.5);
        }
        for (const o of cars) if (o !== G.car) check(o.x, o.z, false);
        for (const pd of peds) check(pd.ch.root.position.x, pd.ch.root.position.z, false);
        if (!G.car && G.mode !== "title") check(G.pos.x, G.pos.z, true);
      } else c.ghost -= dt;
      // zpomal před křižovatkou, když odbočuje
      const q = edgePoint(c.nx.e, 0.5, c.nx.dir), turning = p.fx * q.fx + p.fz * q.fz < 0.8;
      let target = c.max;
      if (turning && c.e.L - c.s < 10) target = 4.5;
      if (minAhead < 10) target = Math.min(target, minAhead < 5 ? 0 : c.max * (minAhead - 5) / 5);
      c.speed += Math.max(-18 * dt, Math.min(5 * dt, target - c.speed));
      if (c.speed < 0) c.speed = 0;
      if (minAhead < 10 && c.speed < 0.3) {
        c.blocked += dt;
        if (playerAhead && c.blocked > 1.5 && elapsed - c.honked > 3.5) {
          c.honked = elapsed;
          const d = Math.hypot(G.pos.x - c.x, G.pos.z - c.z);
          sound.horn(0.06 * Math.max(0, 1 - d / 45), 1.1);
        }
        if (!playerAhead && c.blocked > 4) { c.ghost = 2.5; c.blocked = 0; }
      } else c.blocked = 0;

      c.s += c.speed * dt;
      if (c.s >= c.e.L) {
        c.s -= c.e.L; c.e = c.nx.e; c.dir = c.nx.dir;
        c.nx = nextEdge(c.e, c.dir);
      }
      const np = edgePoint(c.e, c.s, c.dir), L = laneOf(c.e, c.dir);
      c.ox += (-np.fz * L - c.ox) * Math.min(1, dt * 3);
      c.oz += (np.fx * L - c.oz) * Math.min(1, dt * 3);
      c.x = np.x + c.ox; c.z = np.z + c.oz;
      let dr = Math.atan2(np.fx, np.fz) - c.rot;
      while (dr > Math.PI) dr -= Math.PI * 2;
      while (dr < -Math.PI) dr += Math.PI * 2;
      c.rot += dr * Math.min(1, dt * 5);
      c.g.position.set(c.x, 0, c.z);
      c.g.rotation.y = c.rot;
      c.wheels.forEach((w) => { w.rotation.x -= (c.speed * dt) / 0.33; });
      Object.assign(c.col, carBounds(c.x, c.z, c.rot));
    }
  }

  /* =====================================================================
   *  CHODCI – chodí po chodnících a říkají zajímavosti o topologiích
   * ===================================================================== */
  const PED_LINES = [
    "Doma mám WiFi Mesh. Každý uzel funguje jako opakovač!",
    "V práci máme hvězdu. Když vypadne switch, nejede nikdo…",
    "Full mesh pro 5 počítačů? To je n·(n−1)/2, tedy 10 spojů!",
    "Token Ring je kruh. Vysílá jen ten, kdo má token, takže žádné kolize.",
    "Sběrnice? Jeden kabel pro všechny. Přeruší se a padá celá síť.",
    "Strom je vlastně kombinace hvězdy a sběrnice.",
    "Logická topologie nemusí odpovídat fyzické, to mě překvapilo.",
    "U nás ve firmě je strom. Kořenový switch hlídáme jako oko v hlavě.",
    "Mesh je nejspolehlivější, ale taky nejdražší.",
    "Dvojitý kruh je odolnější, data jedou druhým kruhem.",
    "Ve hvězdě má každý počítač svůj vlastní kabel.",
    "Sběrnice se dnes už skoro nepoužívá. Dřív to byl 10Base2.",
    "Ve sběrnici řeší kolize metoda CSMA/CD.",
    "V kruhu jdou data jedním směrem přes všechny uzly.",
    "Partial mesh = propojení jen s některými, ne se všemi.",
    "Fyzická topologie = kabely. Logická = cesta dat. Pamatuj!",
    "Páteřní sítě a WAN? Tam se hodí mesh.",
    "Hybridní topologie je kombinace dvou a více topologií.",
    "Slatina má i letiště hned za rohem. Tam mají sítě jak hrom!",
    "Po Tuřance jezdí trolejbus. Taky má svou síť – trolejovou."
  ];
  const peds = [];
  function pedOffset(e) { return WALKONLY.has(e.type) ? 0 : e.w / 2 + PED_OFF; }
  function pedPos(p) {
    const q = edgePoint(p.e, p.s, p.dir);
    let o = 0;
    const prof = pedProfile(p.e, p.side * p.dir);
    if (prof) {
      // plynule mezi body profilu (úzký chodník u domu → blíž k silnici)
      const u = (p.dir > 0 ? p.s : p.e.L - p.s) / 1.5, i = Math.max(0, Math.min(prof.length - 2, Math.floor(u))), t = Math.max(0, Math.min(1, u - i));
      o = (p.e.w / 2 + prof[i] + (prof[i + 1] - prof[i]) * t) * p.side;
    } else if (!WALKONLY.has(p.e.type)) o = (p.e.w / 2 + PED_OFF) * p.side;
    return { x: q.x + q.fz * o, z: q.z - q.fx * o, rot: Math.atan2(q.fx, q.fz) };
  }
  const PED_OFFS = [PED_OFF, 1.5, 0.9, 0.4];
  const roadGrid = new Map();
  MAP.roads.forEach((r) => {
    if (!DRIVE.has(r.type)) return;
    for (let i = 0; i < r.pts.length - 1; i++) {
      const [ax, az] = r.pts[i], [bx, bz] = r.pts[i + 1], m = r.w / 2 + 2;
      for (let gx = Math.floor((Math.min(ax, bx) - m) / 10); gx <= Math.floor((Math.max(ax, bx) + m) / 10); gx++)
        for (let gz = Math.floor((Math.min(az, bz) - m) / 10); gz <= Math.floor((Math.max(az, bz) + m) / 10); gz++) {
          const k = gx + "," + gz; if (!roadGrid.has(k)) roadGrid.set(k, []); roadGrid.get(k).push([ax, az, bx, bz, r.w]);
        }
    }
  });
  function onRoad(x, z) {
    const l = roadGrid.get(Math.floor(x / 10) + "," + Math.floor(z / 10));
    if (l) for (const [ax, az, bx, bz, w] of l) {
      const dx = bx - ax, dz = bz - az, t = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz || 1)));
      if (Math.hypot(x - ax - dx * t, z - az - dz * t) < w / 2 + 0.2) return true;
    }
    return false;
  }
  // profil chodníku: pro každých 1,5 m úseku vzdálenost od kraje silnice, kde chodec nenarazí na dům ani nevejde na jinou silnici
  function pedProfile(e, side) {
    e.prof = e.prof || {};
    if (e.prof[side] === undefined) {
      const out = [];
      if (WALKONLY.has(e.type)) { e.prof[side] = null; return null; }
      for (let s = 0; s <= e.L + 1.5; s += 1.5) {
        const q = edgePoint(e, Math.min(s, e.L), 1), ok = (d) => {
          const o = (e.w / 2 + d) * side, x = q.x + q.fz * o, z = q.z - q.fx * o;
          const pb = { x1: x - 0.35, x2: x + 0.35, z1: z - 0.35, z2: z + 0.35 };
          return !solid(x, z, 0.3) && !cars.some((c) => !c.e && overlaps(c.col, pb))
            && (s < 3 || s > e.L - 3 || !onRoad(x, z));   // u křižovatky se silnice přechází
        };
        const d = PED_OFFS.find(ok);
        if (d == null) { e.prof[side] = false; return false; }
        out.push(d);
      }
      e.prof[side] = out;
    }
    return e.prof[side];
  }
  // dá se po této straně ulice projít (na každém místě aspoň jedna vzdálenost mimo dům)?
  function pedSideOk(e, side) {
    e.walk = e.walk || {};
    if (e.walk[side] == null) {
      e.walk[side] = WALKONLY.has(e.type) || pedProfile(e, side) !== false;
    }
    return e.walk[side];
  }
  const pedEdgeOk = (e) => pedSideOk(e, 1) || pedSideOk(e, -1);
  // strana vzhledem ke směru chůze → strana vzhledem k hraně (pedPos násobí side směrem úseku)
  const sideOk = (e, side, dir) => pedSideOk(e, side * dir);
  function pedNext(p) {
    const end = p.dir > 0 ? p.e.b : p.e.a;
    const opts = end.out.filter((o) => o !== p.e && WALKG.edges.includes(o) && pedEdgeOk(o));
    if (!opts.length) { p.dir = -p.dir; p.side = -p.side; return; }
    const o = pick(opts); p.e = o; p.dir = o.a === end ? 1 : -1;
    if (!sideOk(p.e, p.side, p.dir)) p.side = -p.side;   // přejde na druhou stranu ulice na křižovatce
  }
  function spawnPeds(n) {
    const shirts = [0xef4444, 0x22c55e, 0xeab308, 0x8b5cf6, 0x06b6d4, 0xf97316, 0xec4899, 0x14b8a6, 0xffffff, 0x1f2937];
    const hairs = [0x3f2a1d, 0x111827, 0xfacc15, 0x9ca3af, 0xb45309, 0x7c2d12];
    const skins = [0xf2c9a0, 0xe0ac7e, 0xc68642, 0x8d5524, 0xfce3c7];
    // víc chodců blízko centra (náměstí), ať jsou vidět
    const edges = WALKG.edges.filter((e) => e.L > 12 && pedEdgeOk(e));
    for (let k = 0; k < n; k++) {
      const ch = makeChar(Math.random() < 0.5 ? "person" : "person_f",
        { shirt: pick(shirts), pants: pick([0x1e3a8a, 0x374151, 0x78350f, 0x111827, 0x065f46]), hair: pick(hairs), skin: pick(skins) }, false);
      ch.root.scale.setScalar(rand(0.92, 1.05));
      let e = pick(edges);
      for (let t = 0; t < 6 && Math.hypot((e.a.x + e.b.x) / 2, (e.a.z + e.b.z) / 2) > 230; t++) e = pick(edges);
      const p = { ch, e, s: rand(0, e.L), dir: Math.random() < 0.5 ? 1 : -1, side: Math.random() < 0.5 ? 1 : -1,
        speed: rand(1.1, 1.6), idle: 0, nextIdle: rand(6, 20), line: pick(PED_LINES), vy: 0, y: 0, scared: 0, saidAt: -99 };
      if (!sideOk(e, p.side, p.dir)) p.side = -p.side;
      peds.push(p);
    }
  }
  function updatePeds(dt) {
    for (const p of peds) {
      const cur = pedPos(p);
      const dpx = G.pos.x - cur.x, dpz = G.pos.z - cur.z, dPlayer = Math.hypot(dpx, dpz);
      // auto hráče jede moc blízko → uskočí a zakřičí
      if (G.car && dPlayer < 2.4 && Math.abs(G.car.speed) > 3 && p.y <= 0) {
        p.vy = 5; p.scared = 2.5; G.car.speed *= 0.5; p.line = "Hej! Dívej se na cestu!"; p.saidAt = elapsed; sound.hey();
      }
      p.vy -= GRAVITY * dt; p.y = Math.max(0, p.y + p.vy * dt); if (p.y === 0) p.vy = 0;
      let moving = true;
      if (p.idle > 0) { p.idle -= dt; moving = false; }
      else if ((p.nextIdle -= dt) <= 0) { p.idle = rand(1.5, 4); p.nextIdle = rand(8, 22); }
      if (!G.car && dPlayer < 2.2 && G.mode === "free") moving = false;
      const sp = p.scared > 0 ? p.speed * 2.6 : p.speed;
      if (p.scared > 0) { p.scared -= dt; moving = true; }
      if (moving) { p.s += sp * dt; if (p.s >= p.e.L) { p.s -= p.e.L; pedNext(p); } }
      const np = pedPos(p);
      p.ch.root.position.set(np.x, p.y, np.z);
      let face = np.rot;
      if (!moving && dPlayer < 5) face = Math.atan2(dpx, dpz);
      let d = face - p.ch.root.rotation.y;
      while (d > Math.PI) d -= Math.PI * 2;
      while (d < -Math.PI) d += Math.PI * 2;
      p.ch.root.rotation.y += d * Math.min(1, dt * 8);
      // vzdálené chodce animujeme méně často (výkon)
      const far = Math.hypot(camera.position.x - np.x, camera.position.z - np.z) > 90;
      p.ch.root.visible = !far || Math.hypot(camera.position.x - np.x, camera.position.z - np.z) < 260;
      if (!far || (p.skip = (p.skip || 0) + 1) % 4 === 0) animateChar(p.ch, moving ? sp : 0, far ? dt * 4 : dt, p.y > 0.05);
    }
  }
  // bublina s řečí nejbližšího chodce
  const pedBubble = document.createElement("div");
  pedBubble.className = "ped-bubble"; pedBubble.hidden = true;
  document.getElementById("hud").appendChild(pedBubble);
  let bubblePed = null;
  const projV = new THREE.Vector3();
  function updatePedBubble() {
    let best = null, bd = 4;
    if (G.mode === "free") for (const p of peds) {
      const d = Math.hypot(p.ch.root.position.x - G.pos.x, p.ch.root.position.z - G.pos.z);
      if (d < bd && (!G.car || elapsed - p.saidAt < 2.5)) { bd = d; best = p; }
    }
    if (best !== bubblePed) {
      if (best && best !== bubblePed && elapsed - best.saidAt > 2.5) best.line = pick(PED_LINES.concat(["Dobrý den, pane techniku!", "Hezký den!", "Vítej ve Slatině!"]));
      bubblePed = best;
      if (best) { pedBubble.textContent = best.line; best.saidAt = Math.max(best.saidAt, elapsed - 2.4); }
    }
    if (!best) { pedBubble.hidden = true; return; }
    if (pedBubble.textContent !== best.line) pedBubble.textContent = best.line;
    projV.copy(best.ch.root.position); projV.y += 2.3;
    projV.project(camera);
    if (projV.z > 1) { pedBubble.hidden = true; return; }
    pedBubble.hidden = false;
    pedBubble.style.left = `${(projV.x * 0.5 + 0.5) * window.innerWidth}px`;
    pedBubble.style.top = `${(-projV.y * 0.5 + 0.5) * window.innerHeight}px`;
  }

  /* ---------- manuály (sběratelské předměty) – rozeseté po chodnících ---------- */
  const pickups = [];
  const pickupSpots = (() => {
    const out = [], edges = WALKG.edges.filter((e) => e.L > 15);
    let seed = 1234;
    const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
    for (let t = 0; t < 600 && out.length < 12; t++) {
      const e = edges[Math.floor(rnd() * edges.length)], q = edgePoint(e, e.L * (0.3 + rnd() * 0.4), 1);
      const o = pedOffset(e) * (rnd() < 0.5 ? 1 : -1), x = q.x + q.fz * o, z = q.z - q.fx * o;
      const pb = { x1: x - 0.8, x2: x + 0.8, z1: z - 0.8, z2: z + 0.8 };
      if (solid(x, z, 0.8) || colliders.some((k) => overlaps(k, pb)) || out.some(([a, b]) => Math.hypot(a - x, b - z) < 90)) continue;
      out.push([x, z]);
    }
    return out;
  })();
  function spawnPickups() {
    pickups.forEach((p) => scene.remove(p.mesh));
    pickups.length = 0;
    pickupSpots.forEach(([x, z]) => {
      const g = new THREE.Group();
      g.add(box(0.6, 0.8, 0.2, 0x2563eb, 0, 0, 0, false));
      g.add(box(0.55, 0.75, 0.21, 0xffffff, 0.04, 0, 0, false));
      g.add(box(0.08, 0.8, 0.23, 0x1e3a8a, -0.28, 0, 0, false));
      const glow = new THREE.Mesh(new THREE.SphereGeometry(0.7, 12, 8), new THREE.MeshBasicMaterial({ color: 0x60a5fa, transparent: true, opacity: 0.2, depthWrite: false }));
      g.add(glow);
      g.position.set(x, 1.1, z); scene.add(g);
      pickups.push({ mesh: g, x, z, taken: false });
    });
  }

  spawnTraffic(IS_TOUCH ? 12 : 18);
  spawnPeds(IS_TOUCH ? 14 : 24);

  /* =====================================================================
   *  DOTYKOVÉ OVLÁDÁNÍ (iPhone / iPad)
   * ===================================================================== */
  let touchAction = null;
  const ACTION_LABELS = { talk: "💬<small>Mluvit</small>", enter: "🚗<small>Nastoupit</small>", exit: "🚪<small>Vystoupit</small>" };
  function updateTouchButtons(action) {
    if (!IS_TOUCH) return;
    if (action !== touchAction) {
      touchAction = action;
      const b = $("tb-action");
      b.hidden = !action;
      if (action) b.innerHTML = ACTION_LABELS[action];
    }
    const inCar = !!G.car;
    if ($("tb-horn").hidden === inCar) {
      $("tb-horn").hidden = !inCar;
      $("tb-jump").innerHTML = inCar ? "🛑<small>Brzda</small>" : "⤒<small>Skok</small>";
    }
  }
  const fakeKey = (code) => onKey({ code, repeat: false, preventDefault() {} });
  if (IS_TOUCH) {
    document.addEventListener("gesturestart", (e) => e.preventDefault());
    // joystick (vlevo dole) – plovoucí: střed se objeví tam, kam položíš prst.
    // Používáme Touch Events (na iOS nejspolehlivější), každý prst sledujeme podle identifier.
    const zone = $("joy-zone"), base = $("joy-base"), knob = $("joy-knob");
    const RADIUS = 55;
    let joyId = null, cx = 0, cy = 0;
    const resetJoy = () => { joyId = null; touch.mx = touch.my = 0; knob.style.transform = ""; base.classList.remove("active"); base.style.left = base.style.top = ""; };
    const findTouch = (list, id) => { for (let i = 0; i < list.length; i++) if (list[i].identifier === id) return list[i]; return null; };
    zone.addEventListener("touchstart", (e) => {
      e.preventDefault();
      if (joyId !== null) return;
      const t = e.changedTouches[0];
      joyId = t.identifier;
      const r = zone.getBoundingClientRect();
      cx = t.clientX; cy = t.clientY;
      base.style.left = `${cx - r.left}px`; base.style.top = `${cy - r.top}px`;
      base.classList.add("active");
    }, { passive: false });
    zone.addEventListener("touchmove", (e) => {
      e.preventDefault();
      const t = findTouch(e.changedTouches, joyId); if (!t) return;
      let dx = t.clientX - cx, dy = t.clientY - cy;
      const d = Math.hypot(dx, dy);
      if (d > RADIUS) { dx *= RADIUS / d; dy *= RADIUS / d; }
      knob.style.transform = `translate(${dx}px, ${dy}px)`;
      touch.mx = dx / RADIUS; touch.my = dy / RADIUS;
    }, { passive: false });
    const joyEnd = (e) => { if (findTouch(e.changedTouches, joyId)) resetJoy(); };
    zone.addEventListener("touchend", joyEnd);
    zone.addEventListener("touchcancel", joyEnd);

    // rozhled – táhnutí prstem kdekoli jinde
    const look = $("look-zone");
    let lookId = null, lx = 0, ly = 0;
    look.addEventListener("touchstart", (e) => {
      e.preventDefault();
      if (lookId !== null) return;
      const t = e.changedTouches[0]; lookId = t.identifier; lx = t.clientX; ly = t.clientY;
    }, { passive: false });
    look.addEventListener("touchmove", (e) => {
      e.preventDefault();
      const t = findTouch(e.changedTouches, lookId); if (!t || G.mode !== "free") return;
      yaw -= (t.clientX - lx) * 0.0065;
      pitch = Math.min(1.2, Math.max(-0.35, pitch + (t.clientY - ly) * 0.005));
      lx = t.clientX; ly = t.clientY; lastMouse = elapsed;
    }, { passive: false });
    const lookEnd = (e) => { if (findTouch(e.changedTouches, lookId)) lookId = null; };
    look.addEventListener("touchend", lookEnd);
    look.addEventListener("touchcancel", lookEnd);

    // tlačítka
    const hold = (el, code) => {
      el.addEventListener("touchstart", (e) => { e.preventDefault(); keys.add(code); }, { passive: false });
      ["touchend", "touchcancel"].forEach((t) => el.addEventListener(t, () => keys.delete(code)));
    };
    hold($("tb-jump"), "Space");
    const tap = (el, fn) => {
      el.addEventListener("touchstart", (e) => { e.preventDefault(); fn(); }, { passive: false });
      el.addEventListener("click", fn); // pro jistotu i myš / stylus
    };
    tap($("tb-action"), () => { if (touchAction === "talk") fakeKey("KeyE"); else if (touchAction) fakeKey("KeyF"); });
    tap($("tb-horn"), () => fakeKey("KeyH"));
    $("tb-notes").addEventListener("click", () => fakeKey("KeyN"));
    $("tb-pause").addEventListener("click", () => pause(true));
    window.addEventListener("blur", resetJoy);
  }

  /* =====================================================================
   *  OVLÁDÁNÍ
   * ===================================================================== */
  const keys = new Set();
  let yaw = Math.PI, pitch = 0.32, camDist = 5;
  let dragging = false, lastMouse = -10;

  const isLocked = () => document.pointerLockElement === canvas;

  window.addEventListener("keydown", (e) => {
    keys.add(e.code);
    if (e.code === "KeyM" && !e.repeat) { audio.cycle(); return; }
    onKey(e);
  });
  window.addEventListener("keyup", (e) => keys.delete(e.code));
  window.addEventListener("blur", () => keys.clear());

  canvas.addEventListener("mousedown", () => {
    if (G.mode !== "free") return;
    dragging = true;
    if (!isLocked() && canvas.requestPointerLock) {
      try { const p = canvas.requestPointerLock(); if (p && p.catch) p.catch(() => {}); } catch { /* fallback: tažení myší */ }
    }
  });
  window.addEventListener("mouseup", () => (dragging = false));
  window.addEventListener("mousemove", (e) => {
    if (G.mode !== "free") return;
    if (!isLocked() && !dragging) return;
    lastMouse = elapsed;
    yaw -= e.movementX * 0.0028;
    pitch = Math.min(1.2, Math.max(-0.35, pitch + e.movementY * 0.0022));
  });
  canvas.addEventListener("wheel", (e) => { camDist = Math.min(11, Math.max(2.5, camDist + Math.sign(e.deltaY) * 0.6)); }, { passive: true });

  document.addEventListener("pointerlockchange", () => {
    if (!isLocked() && G.mode === "free" && !G.intentionalUnlock && G.started) pause(true);
    G.intentionalUnlock = false;
  });

  function releasePointer() {
    if (isLocked()) { G.intentionalUnlock = true; document.exitPointerLock(); }
  }
  function lockPointer() {
    try { const p = canvas.requestPointerLock && canvas.requestPointerLock(); if (p && p.catch) p.catch(() => {}); } catch { /* nic */ }
  }

  /* =====================================================================
   *  HERNÍ STAV
   * ===================================================================== */
  const G = {
    mode: "title",       // title | free | pause | repair | result | end
    started: false, intentionalUnlock: false,
    missionIdx: 0, money: 0, score: 0, helps: START_HELPS,
    answered: 0, correct: 0, streak: 0, maxStreak: 0, wrong: [],
    used: new Set(), notes: [], pos: new THREE.Vector3(), vel: new THREE.Vector3(), onGround: true, facing: Math.PI
  };

  function resetGame() {
    Object.assign(G, {
      missionIdx: 0, money: 0, score: 0, helps: START_HELPS,
      answered: 0, correct: 0, streak: 0, maxStreak: 0, wrong: [],
      onGround: true, facing: Math.PI
    });
    G.used = new Set(); G.notes = [];
    if (G.car) { G.car.speed = 0; G.car = null; }
    player.root.visible = true;
    G.pos.set(START.x, 0, START.z); G.vel.set(0, 0, 0);
    yaw = Math.PI; pitch = 0.32;
    G.bonus = false; boards.forEach((b) => { b.userData.on = false; drawBoard(b, false); });
    MISSIONS.forEach((M, i) => { M.done = false; M.exMark.visible = i < MAIN_MISSIONS; });
    spawnPickups();
    updateHud();
  }

  function setOverlay(id) {
    ["screen-title", "screen-pause", "screen-repair", "screen-result", "screen-end", "screen-dialog", "screen-notes", "screen-cine"].forEach((s) => ($(s).hidden = s !== id));
    $("hud").hidden = !(G.mode === "free" || G.mode === "pause" || G.mode === "notes");
  }

  function startGame() {
    resetGame();
    G.started = true;
    radio.kick(); // ještě v rámci kliknutí – mobily jinak přehrávání zablokují
    playDialog(STORY.intro, null, () => {
      G.mode = "free";
      setOverlay(null);
      lockPointer();
      startMission();
    }, voiceKeys("intro", STORY.intro));
  }
  const voiceKeys = (base, lines) => lines.map((_, i) => `${base}-${i}`);

  /* =====================================================================
   *  DIALOGY (příběh)
   * ===================================================================== */
  const D = { lines: [], idx: 0, done: null, npc: null };

  function playDialog(lines, npcChar, done, voiceKeys = []) {
    G.mode = "dialog";
    MISSIONS.forEach((M) => (M.exMark.visible = false));
    releasePointer(); keys.clear(); G.vel.set(0, 0, 0);
    Object.assign(D, { lines, idx: 0, done, npc: npcChar, voices: voiceKeys });
    voiceKeys.slice(0, 3).forEach((k) => k && loadVoice(k));
    setOverlay("screen-dialog");
    showLine();
  }
  function showLine() {
    const [who, text] = D.lines[D.idx];
    const sp = SPEAKERS[who] || { name: who, icon: "💬", color: "#38bdf8" };
    const box = $("dlg-box");
    box.style.setProperty("--who", sp.color);
    $("dlg-portrait").textContent = sp.icon;
    $("dlg-name").textContent = sp.name;
    $("dlg-text").innerHTML = text;           // text z story.js (obsahuje <b>)
    $("dlg-progress").textContent = `${D.idx + 1}/${D.lines.length}`;
    box.classList.remove("anim"); void box.offsetWidth; box.classList.add("anim");
    D.speaker = who;
    // dabing repliky (a načtení té další dopředu); bez dabingu jen krátké pípnutí
    const vk = D.voices && D.voices[D.idx];
    if (vk && hasVoice(vk)) playVoice(vk); else { stopVoice(); sound.beep(who === "ty" ? 520 : 400, .05, "triangle", 0, .03); }
    const nk = D.voices && D.voices[D.idx + 1]; if (nk) loadVoice(nk);
  }
  function dialogNext() {
    if (D.idx < D.lines.length - 1) { D.idx++; showLine(); }
    else endDialog();
  }
  function dialogPrev() { if (D.idx > 0) { D.idx--; showLine(); } }
  function endDialog() {
    stopVoice();
    MISSIONS.forEach((M, i) => (M.exMark.visible = !M.done && (G.bonus || i < MAIN_MISSIONS)));
    const cb = D.done; D.done = null; D.npc = null;
    cb && cb();
  }

  /* ---------- zápisník ---------- */
  function openNotes() {
    G.mode = "notes"; releasePointer(); keys.clear();
    const list = $("notes-list"); list.innerHTML = "";
    if (!G.notes.length) list.innerHTML = `<p class="notes-empty">Zatím prázdný. Poznámky přibydou po rozhovoru se zákazníkem.</p>`;
    G.notes.forEach((mi) => {
      const sec = document.createElement("div"); sec.className = "notes-sec";
      sec.innerHTML = `<h3></h3><ul>${STORY.missions[mi].notes.map((n) => `<li>${n}</li>`).join("")}</ul>`;
      sec.querySelector("h3").textContent = `${missionLabel(mi)}: ${MISSIONS[mi].client}`;
      list.appendChild(sec);
    });
    setOverlay("screen-notes");
  }
  function closeNotes() { G.mode = "free"; setOverlay(null); lockPointer(); }

  function talkToClient() {
    const M = MISSIONS[G.missionIdx];
    // postav hráče čelem k zákazníkovi
    const np = M.npcChar.root.position;
    const dx = G.pos.x - np.x, dz = G.pos.z - np.z, d = Math.hypot(dx, dz) || 1;
    G.pos.set(np.x + (dx / d) * 1.5, 0, np.z + (dz / d) * 1.5);
    G.facing = Math.atan2(np.x - G.pos.x, np.z - G.pos.z);
    player.root.position.copy(G.pos); player.root.rotation.y = G.facing;
    M.npcChar.root.rotation.y = Math.atan2(G.pos.x - np.x, G.pos.z - np.z);
    playDialog(STORY.missions[G.missionIdx].dialog, M.npcChar, () => {
      if (!G.notes.includes(G.missionIdx)) { G.notes.push(G.missionIdx); toast("📒 Poznámky uloženy do zápisníku (N)"); }
      beginRepair();
    }, voiceKeys(`m${G.missionIdx}`, STORY.missions[G.missionIdx].dialog));
  }

  function startMission() {
    const M = MISSIONS[G.missionIdx];
    marker.position.copy(M.pos);
    marker.visible = true;
    $("mc-small").textContent = missionLabel(G.missionIdx).toUpperCase();
    $("mc-big").textContent = M.name;
    const card = $("mission-card");
    card.hidden = true; void card.offsetWidth; card.hidden = false;
    clearTimeout(startMission.t); startMission.t = setTimeout(() => (card.hidden = true), 3300);
    $("objective").innerHTML = `Dojdi do budovy <b>${M.client}</b> a promluv si se zákazníkem.`;
    updateHud();
  }

  function pause(on) {
    if (on) { G.mode = "pause"; setOverlay("screen-pause"); radio.showNow(); keys.clear(); touch.mx = touch.my = 0; }
    else { G.mode = "free"; setOverlay(null); lockPointer(); }
  }

  function toast(text) {
    const t = $("toast");
    t.textContent = text; t.classList.add("show");
    clearTimeout(toast.t); toast.t = setTimeout(() => t.classList.remove("show"), 2200);
  }

  function updateHud() {
    $("hud-money").textContent = fmtKc(G.money);
    $("hud-mission").textContent = G.missionIdx < MAIN_MISSIONS ? `Mise ${G.missionIdx + 1}/${MAIN_MISSIONS}` : `⭐ Bonus ${Math.min(G.missionIdx, MISSIONS.length - 1) - MAIN_MISSIONS + 1}/${MISSIONS.length - MAIN_MISSIONS}`;
    $("hud-helps").textContent = G.helps;
    $("hud-score").textContent = G.score;
  }

  function onKey(e) {
    if (G.mode === "cutscene") {
      if (e.code === "Space" || e.code === "Enter") { e.preventDefault(); if (!CS.video) nextShot(); }
      if (e.code === "Escape") endCutscene();
      return;
    }
    if (G.mode === "free") {
      if (e.code === "KeyE" && nearMarker() && !G.car) talkToClient();
      if (e.code === "KeyF") { if (G.car) exitCar(); else { const c = nearestCar(); if (c) enterCar(c); } }
      if (e.code === "KeyH" && G.car && !e.repeat && elapsed - (G.hornAt || -9) > 1.6) { G.hornAt = elapsed; sound.horn(0.05, 1.5); }
      if (e.code === "KeyN") openNotes();
      if (e.code === "Space") e.preventDefault();
      if (e.code === "Escape") pause(true);
    } else if (G.mode === "dialog") {
      if (e.code === "Space" || e.code === "Enter" || e.code === "ArrowRight") { e.preventDefault(); dialogNext(); }
      else if (e.code === "Backspace" || e.code === "ArrowLeft") { e.preventDefault(); dialogPrev(); }
      else if (e.code === "Escape") endDialog();
    } else if (G.mode === "notes") {
      if (e.code === "KeyN" || e.code === "Escape" || e.code === "Enter") closeNotes();
    } else if (G.mode === "pause") {
      if (e.code === "Enter" || e.code === "Escape") pause(false);
    } else if (G.mode === "repair") {
      repairKey(e);
    } else if (G.mode === "result") {
      if (e.code === "Enter" || e.code === "Space") { e.preventDefault(); $("result-btn").click(); }
    }
  }

  function nearMarker() {
    if (!marker.visible) return false;
    const dx = G.pos.x - marker.position.x, dz = G.pos.z - marker.position.z;
    return dx * dx + dz * dz < 2.8 * 2.8;
  }

  /* =====================================================================
   *  FYZIKA A KAMERA
   * ===================================================================== */
  const R = 0.35; // poloměr hráče
  function collide(axis, ox, oz) {
    // budovy (polygony): když nový bod leží v budově, vrátíme osu zpět
    if (solid(G.pos.x, G.pos.z, R)) { if (axis === "x") G.pos.x = ox; else G.pos.z = oz; }
    for (const c of colliders) {
      if (G.pos.x + R > c.x1 && G.pos.x - R < c.x2 && G.pos.z + R > c.z1 && G.pos.z - R < c.z2) {
        if (G.pos.y > 1.6) continue; // vyskočil na auto
        if (c.obb) {
          const o = c.obb, dx = G.pos.x - o.x, dz = G.pos.z - o.z;
          const lx = dx * Math.cos(o.rot) - dz * Math.sin(o.rot), lz = dx * Math.sin(o.rot) + dz * Math.cos(o.rot);
          if (Math.abs(lx) < o.hw + R && Math.abs(lz) < o.hl + R) { if (axis === "x") G.pos.x = ox; else G.pos.z = oz; }
          continue;
        }
        if (axis === "x") G.pos.x = G.vel.x > 0 ? c.x1 - R : c.x2 + R;
        else G.pos.z = G.vel.z > 0 ? c.z1 - R : c.z2 + R;
      }
    }
  }

  /* ---------- řízení auta ---------- */
  function nearestCar() {
    if (!G.onGround) return null;
    let best = null, bd = 3.2;
    cars.forEach((c) => { const d = Math.hypot(c.x - G.pos.x, c.z - G.pos.z); if (d < bd) { bd = d; best = c; } });
    return best;
  }
  function enterCar(c) {
    G.car = c; c.speed = 0;
    player.root.visible = false;
    G.vel.set(0, 0, 0);
    sound.beep(180, .15, "sawtooth", 0, .04); sound.beep(240, .2, "sawtooth", .12, .04);
    toast("🚗 W/S plyn a couvání · A/D zatáčení · mezerník brzda · F vystoupit");
  }
  function exitCar() {
    const c = G.car;
    if (Math.abs(c.speed) > 4) { toast("Nejdřív zpomal!"); return; }
    c.speed = 0;
    const fx = Math.sin(c.rot), fz = Math.cos(c.rot);
    const spots = [[fz * 1.7, -fx * 1.7], [-fz * 1.7, fx * 1.7], [fx * 3, fz * 3], [-fx * 3, -fz * 3]];
    let spot = null;
    for (const [ox, oz] of spots) {
      const x = c.x + ox, z = c.z + oz;
      const b = { x1: x - R, x2: x + R, z1: z - R, z2: z + R };
      if (!colliders.some((k) => overlaps(k, b)) && !solid(x, z, R)) { spot = [x, z]; break; }
    }
    if (!spot) { toast("Tady se nedá vystoupit."); return; }
    G.pos.set(spot[0], 0, spot[1]);
    G.facing = c.rot;
    G.car = null;
    player.root.visible = true;
    stopEngine();
  }

  let engine = null;
  function updateEngine(on, speed) {
    try {
      if (on && !engine) {
        if (!audio.init()) return;
        const o = sound.ctx.createOscillator(), g = sound.ctx.createGain(), f = sound.ctx.createBiquadFilter();
        o.type = "sawtooth"; f.type = "lowpass"; f.frequency.value = 400; g.gain.value = 0.025;
        o.connect(f).connect(g).connect(audio.sfx); o.start();
        engine = { o, g };
      }
      if (!on) return stopEngine();
      engine.o.frequency.setTargetAtTime(45 + Math.abs(speed) * 6, sound.ctx.currentTime, 0.1);
    } catch { /* bez zvuku */ }
  }
  function stopEngine() {
    if (!engine) return;
    try { engine.g.gain.setTargetAtTime(0, sound.ctx.currentTime, 0.05); engine.o.stop(sound.ctx.currentTime + 0.3); } catch { /* nic */ }
    engine = null;
  }

  const CAR_MAX = 19, CAR_REV = 6, CAR_ACC = 8.5, CAR_BRAKE = 22, CAR_DRAG = 3.5;
  function updateCar(dt) {
    const c = G.car;
    const clamp1 = (v) => Math.max(-1, Math.min(1, v));
    const thr = clamp1((keys.has("KeyW") || keys.has("ArrowUp") ? 1 : 0) - (keys.has("KeyS") || keys.has("ArrowDown") ? 1 : 0) - touch.my);
    const steerIn = clamp1((keys.has("KeyA") || keys.has("ArrowLeft") ? 1 : 0) - (keys.has("KeyD") || keys.has("ArrowRight") ? 1 : 0) - touch.mx);
    if (thr > 0.15) c.speed += (c.speed < 0 ? CAR_BRAKE : CAR_ACC * Math.min(1, thr * 1.2)) * dt;
    else if (thr < -0.15) c.speed -= (c.speed > 0 ? CAR_BRAKE : CAR_ACC * 0.7) * dt;
    else c.speed -= Math.sign(c.speed) * Math.min(Math.abs(c.speed), CAR_DRAG * dt);
    if (keys.has("Space")) c.speed -= Math.sign(c.speed) * Math.min(Math.abs(c.speed), CAR_BRAKE * 1.4 * dt);
    c.speed = Math.max(-CAR_REV, Math.min(CAR_MAX, c.speed));
    c.steer += (steerIn - c.steer) * Math.min(1, dt * 8);

    const oldRot = c.rot, oldX = c.x, oldZ = c.z;
    // co auto na dané pozici překrývá (auta, překážky) a jestli je v budově
    const blockers = (x, z, rot) => { const b = carBounds(x, z, rot); return colliders.filter((k) => k !== c.col && overlaps(k, b)); };
    const before = blockers(oldX, oldZ, oldRot), wasSolid = carSolid(oldX, oldZ, oldRot);
    // pohyb je povolený, když nepřibude žádná nová překážka (z překryvu se tak dá vždycky vycouvat)
    const free = (x, z, rot) => (wasSolid || !carSolid(x, z, rot)) && blockers(x, z, rot).every((k) => before.includes(k));
    const dRot = c.steer * 1.7 * dt * Math.sign(c.speed) * Math.min(1, Math.abs(c.speed) / 4);
    const nr = oldRot + dRot;
    const tries = [
      [oldX + Math.sin(nr) * c.speed * dt, oldZ + Math.cos(nr) * c.speed * dt, nr],          // normální jízda
      [oldX + Math.sin(oldRot) * c.speed * dt, oldZ + Math.cos(oldRot) * c.speed * dt, oldRot], // bez natočení (sklouznutí podél zdi)
      [oldX, oldZ, nr]                                                                          // jen natočení na místě
    ];
    const ok = tries.find(([x, z, r]) => free(x, z, r));
    if (ok && ok !== tries[2]) {
      [c.x, c.z, c.rot] = ok;
      c.stuck = 0;
    } else {
      if (ok) c.rot = ok[2];
      if (Math.abs(c.speed) > 5) { sound.beep(90, .2, "sawtooth", 0, .07); toast("💥 Bum! Opatrně, ať nemusíš opravovat i auto."); }
      c.speed *= -0.25;
      // zaklíněné auto: hráč drží plyn/couvání a auto se 1 s nehne → posuneme ho na nejbližší volné místo
      if (Math.abs(thr) > 0.15 && (c.stuck = (c.stuck || 0) + dt) > 1) {
        const fx = Math.sin(c.rot), fz = Math.cos(c.rot), rx = fz, rz = -fx;
        let spot = null;
        for (let d = 0.3; d <= 2.4 && !spot; d += 0.3)
          for (const [ax, az] of [[-fx * Math.sign(thr), -fz * Math.sign(thr)], [rx, rz], [-rx, -rz], [fx * Math.sign(thr), fz * Math.sign(thr)]]) {
            const x = c.x + ax * d, z = c.z + az * d;
            if (!carSolid(x, z, c.rot) && !blockers(x, z, c.rot).length) { spot = [x, z]; break; }
          }
        if (spot) { [c.x, c.z] = spot; c.speed = 0; }
        c.stuck = 0;
      }
    }
    Object.assign(c.col, carBounds(c.x, c.z, c.rot));
    c.g.position.set(c.x, 0, c.z);
    c.g.rotation.y = c.rot;
    c.wheels.forEach((w) => { w.rotation.x -= (c.speed * dt) / 0.33; });
    c.body.rotation.z = c.steer * Math.min(1, Math.abs(c.speed) / CAR_MAX) * 0.05;
    c.body.position.y = c.bodyY + Math.sin(elapsed * 30) * 0.01 * Math.min(1, Math.abs(c.speed) / 3);

    G.pos.set(c.x, 0, c.z);
    G.facing = c.rot;
    player.root.position.set(c.x, 0, c.z);
    $("speedo-val").textContent = Math.round(Math.abs(c.speed) * 3.6);
    updateEngine(true, c.speed);
    if (elapsed - lastMouse > 1.2 && Math.abs(c.speed) > 1) {
      const target = c.rot + (c.speed >= 0 ? Math.PI : 0);
      let d = target - yaw;
      while (d > Math.PI) d -= Math.PI * 2;
      while (d < -Math.PI) d += Math.PI * 2;
      yaw += d * Math.min(1, dt * 2.5);
      pitch += (0.28 - pitch) * Math.min(1, dt * 2);
    }
  }

  const ray = new THREE.Raycaster();
  const tmpV = new THREE.Vector3(), headPos = new THREE.Vector3();

  function updatePlayer(dt) {
    let fwd = (keys.has("KeyW") || keys.has("ArrowUp") ? 1 : 0) - (keys.has("KeyS") || keys.has("ArrowDown") ? 1 : 0) - touch.my;
    let side = (keys.has("KeyD") || keys.has("ArrowRight") ? 1 : 0) - (keys.has("KeyA") || keys.has("ArrowLeft") ? 1 : 0) + touch.mx;
    const mag = Math.hypot(fwd, side);
    if (mag > 1) { fwd /= mag; side /= mag; }
    const sprint = keys.has("ShiftLeft") || keys.has("ShiftRight") || Math.hypot(touch.mx, touch.my) > 0.92;
    const speed = sprint ? SPRINT : WALK;

    const fx = -Math.sin(yaw), fz = -Math.cos(yaw);
    const rx = -fz, rz = fx;
    let mx = fx * fwd + rx * side, mz = fz * fwd + rz * side;
    const len = Math.hypot(mx, mz);
    if (len > 1) { mx /= len; mz /= len; }

    const accel = G.onGround ? 14 : 5;
    G.vel.x += (mx * speed - G.vel.x) * Math.min(1, accel * dt);
    G.vel.z += (mz * speed - G.vel.z) * Math.min(1, accel * dt);

    if (keys.has("Space") && G.onGround) { G.vel.y = JUMP; G.onGround = false; sound.jump(); }
    G.vel.y -= GRAVITY * dt;

    const ox = G.pos.x, oz = G.pos.z;
    G.pos.x += G.vel.x * dt; collide("x", ox, oz);
    G.pos.z += G.vel.z * dt; collide("z", ox, oz);
    G.pos.y += G.vel.y * dt;
    if (G.pos.y <= 0) { G.pos.y = 0; G.vel.y = 0; G.onGround = true; }

    const hs = Math.hypot(G.vel.x, G.vel.z);
    if (len > 0) {
      const target = Math.atan2(mx, mz);
      let d = target - G.facing;
      while (d > Math.PI) d -= Math.PI * 2;
      while (d < -Math.PI) d += Math.PI * 2;
      G.facing += d * Math.min(1, dt * 12);
    }
    player.root.position.copy(G.pos);
    player.root.rotation.y = G.facing;
    const before = Math.sin(player.phase);
    animateChar(player, hs, dt, !G.onGround);
    if (G.onGround && hs > 1 && Math.sign(before) !== Math.sign(Math.sin(player.phase))) sound.step(sprint);
  }

  function updateCamera(dt) {
    headPos.set(G.pos.x, G.pos.y + (G.car ? 1.7 : 1.55), G.pos.z);
    const off = tmpV.set(Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch), Math.cos(yaw) * Math.cos(pitch));
    const want = G.car ? camDist + 3.5 : camDist;
    let dist = want;
    ray.set(headPos, off); ray.far = want;
    const hit = ray.intersectObjects(camBlockers, false)[0];
    if (hit) dist = Math.max(1.2, hit.distance - 0.3);
    const target = headPos.clone().addScaledVector(off, dist);
    target.x += Math.cos(yaw) * 0.45; target.z -= Math.sin(yaw) * 0.45;
    if (target.y < 0.4) target.y = 0.4;
    camera.position.lerp(target, Math.min(1, dt * 14));
    const look = headPos.clone(); look.x += Math.cos(yaw) * 0.45; look.z -= Math.sin(yaw) * 0.45;
    camera.lookAt(look);

    sun.position.set(G.pos.x + 50, 100, G.pos.z + 30);
    sun.target.position.set(G.pos.x, 0, G.pos.z);
  }

  /* =====================================================================
   *  MINIMAPA – skutečný plán Slatiny
   * ===================================================================== */
  const mm = $("minimap"), mctx = mm.getContext("2d");
  const MM = mm.width, MM_SCALE = 1.0; // px na metr (mapa kolem hráče)
  const staticMap = document.createElement("canvas");
  {
    const S = 2, OFF = HALF + 30;
    staticMap.width = staticMap.height = OFF * 2 * S;
    const g = staticMap.getContext("2d");
    const tx = (v) => (v + OFF) * S;
    g.fillStyle = "#6a9b4f"; g.fillRect(0, 0, staticMap.width, staticMap.height);
    g.strokeStyle = "#3a3f4a"; g.lineCap = g.lineJoin = "round";
    MAP.roads.forEach((r) => {
      g.strokeStyle = WALKONLY.has(r.type) ? "#c9bfa8" : "#3a3f4a";
      g.lineWidth = (WALKONLY.has(r.type) ? 2 : r.w) * S;
      g.beginPath(); r.pts.forEach(([x, z], i) => (i ? g.lineTo(tx(x), tx(z)) : g.moveTo(tx(x), tx(z)))); g.stroke();
    });
    const mission = new Map(MISSIONS.map((M) => [M.place.bidx, "#" + new THREE.Color(M.color).getHexString()]));
    MAP.buildings.forEach((p, i) => {
      g.fillStyle = mission.get(i) || "#e9dcc4";
      g.beginPath(); p.forEach(([x, z], k) => (k ? g.lineTo(tx(x), tx(z)) : g.moveTo(tx(x), tx(z)))); g.closePath(); g.fill();
    });
    staticMap.userData = { S, tx };
  }
  function drawMinimap() {
    const { S, tx } = staticMap.userData;
    const k = MM_SCALE / S;
    mctx.save();
    mctx.clearRect(0, 0, MM, MM);
    mctx.beginPath(); mctx.arc(MM / 2, MM / 2, MM / 2, 0, Math.PI * 2); mctx.clip();
    mctx.fillStyle = "#5d8a3f"; mctx.fillRect(0, 0, MM, MM);
    mctx.translate(MM / 2, MM / 2);
    mctx.rotate(yaw);
    mctx.scale(k, k);
    mctx.translate(-tx(G.pos.x), -tx(G.pos.z));
    mctx.drawImage(staticMap, 0, 0);
    pickups.forEach((p) => {
      if (p.taken) return;
      mctx.fillStyle = "#60a5fa"; mctx.beginPath(); mctx.arc(tx(p.x), tx(p.z), 4 * S / MM_SCALE, 0, Math.PI * 2); mctx.fill();
    });
    mctx.restore();

    if (marker.visible) {
      let dx = (marker.position.x - G.pos.x) * MM_SCALE, dz = (marker.position.z - G.pos.z) * MM_SCALE;
      let px = dx * Math.cos(yaw) - dz * Math.sin(yaw), pz = dx * Math.sin(yaw) + dz * Math.cos(yaw);
      const r = Math.hypot(px, pz), maxR = MM / 2 - 12;
      if (r > maxR) { px *= maxR / r; pz *= maxR / r; }
      mctx.fillStyle = "#facc15"; mctx.strokeStyle = "#000"; mctx.lineWidth = 2;
      mctx.beginPath(); mctx.arc(MM / 2 + px, MM / 2 + pz, 8, 0, Math.PI * 2); mctx.fill(); mctx.stroke();
      mctx.fillStyle = "#000"; mctx.font = "bold 11px sans-serif"; mctx.textAlign = "center"; mctx.textBaseline = "middle";
      mctx.fillText("!", MM / 2 + px, MM / 2 + pz + 1);
    }
    mctx.save();
    mctx.translate(MM / 2, MM / 2);
    mctx.rotate(-(G.facing - yaw) + Math.PI);
    mctx.fillStyle = "#fff"; mctx.strokeStyle = "#1e3a8a"; mctx.lineWidth = 2;
    mctx.beginPath(); mctx.moveTo(0, -9); mctx.lineTo(7, 7); mctx.lineTo(0, 3); mctx.lineTo(-7, 7); mctx.closePath(); mctx.fill(); mctx.stroke();
    mctx.restore();
    const nr = MM / 2 - 14;
    mctx.fillStyle = "#fff"; mctx.strokeStyle = "#000"; mctx.lineWidth = 3;
    mctx.font = "bold 14px sans-serif"; mctx.textAlign = "center"; mctx.textBaseline = "middle";
    mctx.strokeText("S", MM / 2 + Math.sin(yaw) * nr, MM / 2 - Math.cos(yaw) * nr);
    mctx.fillText("S", MM / 2 + Math.sin(yaw) * nr, MM / 2 - Math.cos(yaw) * nr);
  }

  /* ---------- název ulice pod hráčem ---------- */
  let lastStreet = "", streetT = 0;
  function updateStreet(dt) {
    if ((streetT -= dt) > 0) return;
    streetT = 0.3;
    const nr = nearestRoad(G.pos.x, G.pos.z, (r) => !!r.name);
    const st = nr.d < nr.w / 2 + 7 ? nr.name : "";
    if (st !== lastStreet) { lastStreet = st; $("street").innerHTML = st ? `<small>ULICE</small>${st}` : ""; }
  }

  /* =====================================================================
   *  HLAVNÍ SMYČKA
   * ===================================================================== */
  const clock = new THREE.Clock();
  let elapsed = 0;

  function tick() {
    const dt = Math.min(0.05, clock.getDelta());
    elapsed += dt;

    if (G.mode === "free") {
      if (G.car) updateCar(dt); else updatePlayer(dt);
      $("speedo").hidden = !G.car;
      pickups.forEach((p) => {
        if (p.taken) return;
        if ((G.pos.x - p.x) ** 2 + (G.pos.z - p.z) ** 2 < 1.6 ** 2 && G.pos.y < 2) {
          p.taken = true; scene.remove(p.mesh);
          G.helps++; updateHud(); sound.pickup();
          toast("📘 Sebral(a) jsi manuál! Při opravě odstraní 2 špatné odpovědi.");
        }
      });
      const near = nearMarker();
      let promptHtml = "", action = null;
      if (near && G.car) { promptHtml = "<kbd>F</kbd> Vystoupit z auta"; action = "exit"; }
      else if (near) { promptHtml = "<kbd>E</kbd> Promluvit se zákazníkem"; action = "talk"; }
      else if (!G.car && nearestCar()) { promptHtml = "<kbd>F</kbd> Nastoupit do auta"; action = "enter"; }
      else if (G.car) action = "exit";
      updateTouchButtons(action);
      $("prompt").hidden = !promptHtml;
      if (promptHtml && $("prompt").innerHTML !== promptHtml) $("prompt").innerHTML = promptHtml;
      if (marker.visible) {
        const d = Math.hypot(G.pos.x - marker.position.x, G.pos.z - marker.position.z);
        $("distance").textContent = near ? "" : `▲ ${Math.round(d)} m`;
      }
      updateStreet(dt);
    } else {
      $("prompt").hidden = true;
      $("speedo").hidden = true;
      updateEngine(false);
      if (G.mode !== "free") animateChar(player, 0, dt, false);
    }
    $("street").hidden = G.mode !== "free";

    if (G.mode !== "pause") { updateTraffic(dt); updatePeds(dt); }
    updatePedBubble();
    if (audio.ctx) {
      let nd = 999;
      for (const c of traffic) nd = Math.min(nd, Math.hypot(c.x - G.pos.x, c.z - G.pos.z));
      const near = (G.mode === "free" || G.mode === "dialog") ? Math.max(0, 1 - nd / 35) : 0;
      audio.trafficGain.gain.setTargetAtTime(0.05 * near * near, audio.ctx.currentTime, 0.2);
      audio.setAmbient(G.mode === "free" || G.mode === "dialog" ? 0.9 : G.mode === "title" ? 0.5 : 0.15);
      if (G.mode === "free" && Math.random() < dt / 5) sound.bird();
    }
    radio.update();

    pickups.forEach((p, i) => { if (!p.taken) { p.mesh.rotation.y += dt * 2; p.mesh.position.y = 1.1 + Math.sin(elapsed * 2 + i) * 0.2; } });
    marker.userData.wrench.visible = marker.userData.beam.visible = G.mode === "free" || G.mode === "pause";
    marker.userData.wrench.rotation.y += dt * 2.5;
    marker.userData.wrench.position.y = 1.7 + Math.sin(elapsed * 3) * 0.15;
    marker.children[0].scale.setScalar(1 + Math.sin(elapsed * 4) * 0.05);
    {
      const cd = Math.hypot(camera.position.x - marker.position.x, camera.position.z - marker.position.z);
      marker.userData.beam.material.opacity = 0.22 * Math.min(1, Math.max(0, (cd - 4) / 14));
    }
    MISSIONS.forEach((M) => {
      if (!M.npcChar) return;
      const np = M.npcChar.root.position;
      const dx = G.pos.x - np.x, dz = G.pos.z - np.z, d2 = dx * dx + dz * dz;
      const talking = G.mode === "dialog" && D.npc === M.npcChar && D.speaker !== "ty";
      M.npcChar.hold = talking ? "Talk" : null;
      if (d2 < 120 * 120 || talking) animateChar(M.npcChar, 0, dt, false);
      M.exMark.rotation.y += dt * 2;
      M.exMark.position.y = 2.45 + Math.sin(elapsed * 3) * 0.1;
      if (d2 < 100) M.npcChar.root.rotation.y = Math.atan2(dx, dz);
    });
    clouds.forEach((c) => { c.position.x += dt * 2.5; if (c.position.x > 700) c.position.x = -700; });

    if (G.mode === "dialog") {
      const p = G.pos;
      let cx, cy, cz, lx, ly, lz;
      if (D.npc) {
        const n = D.npc.root.position;
        const mx = (p.x + n.x) / 2, mz = (p.z + n.z) / 2;
        const ax = n.x - p.x, az = n.z - p.z, al = Math.hypot(ax, az) || 1;
        let sx = -az / al, sz = ax / al;
        // kamera ze strany, kde nestojí budova
        if (solid(mx + sx * 3.4, mz + sz * 3.4, 0.3)) { sx = -sx; sz = -sz; }
        const bias = D.speaker === "ty" ? -0.9 : 0.9;
        cx = mx + sx * 3.6 + (ax / al) * bias * -0.8; cz = mz + sz * 3.6 + (az / al) * bias * -0.8; cy = 1.95;
        lx = mx + (ax / al) * bias * 0.35; lz = mz + (az / al) * bias * 0.35; ly = 1.55;
        player.hold = D.speaker === "ty" ? "Talk" : null;
      } else {
        // telefonát – detail na technika
        cx = p.x + Math.sin(G.facing) * 2.6 + Math.cos(G.facing) * 0.9; cz = p.z + Math.cos(G.facing) * 2.6 - Math.sin(G.facing) * 0.9; cy = 1.85;
        lx = p.x; ly = 1.55; lz = p.z;
        player.hold = "Phone";
      }
      camera.position.lerp(tmpV.set(cx, cy, cz), Math.min(1, dt * 4));
      camera.lookAt(lx, ly, lz);
    } else if (G.mode === "cutscene") {
      updateCutscene(dt);
    } else if (G.mode === "title") {
      const a = elapsed * 0.05;
      camera.position.set(Math.cos(a) * 240, 120, Math.sin(a) * 240);
      camera.lookAt(0, 0, 0);
      player.root.position.set(START.x, 0, START.z);
      sun.position.set(50, 100, 30); sun.target.position.set(0, 0, 0);
    } else {
      player.hold = null;
      updateCamera(dt);
    }
    if (G.mode === "free" || G.mode === "pause") drawMinimap();

    renderer.render(scene, camera);
    requestAnimationFrame(tick);
  }

  window.addEventListener("resize", () => {
    camera.aspect = window.innerWidth / window.innerHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(window.innerWidth, window.innerHeight);
  });

  /* =====================================================================
   *  OPRAVA – KVÍZ
   * ===================================================================== */
  const Q = { stepIdx: 0, lives: LIVES_PER_MISSION, errors: 0, current: null, locked: false, awaiting: null, timeLeft: 0, timer: null };

  function beginRepair() {
    const M = MISSIONS[G.missionIdx];
    G.mode = "repair";
    releasePointer();
    keys.clear();
    G.vel.set(0, 0, 0);
    Object.assign(Q, { stepIdx: 0, lives: LIVES_PER_MISSION, errors: 0, awaiting: null });
    resetPc();
    $("ticket-no").textContent = `Mise #${G.missionIdx + 1}`;
    $("ticket-pay").textContent = `💰 ${fmtKc(M.pay)}`;
    $("ticket-client").textContent = M.client;
    $("ticket-issue").textContent = M.issue;
    $("ticket-steps").innerHTML = "";
    M.steps.forEach((s) => { const li = document.createElement("li"); li.textContent = s.text; $("ticket-steps").appendChild(li); });
    setOverlay("screen-repair");
    $("screen-repair").scrollTop = 0;
    nextQuestion();
  }

  const partEl = (name) => document.querySelector(`.part[data-part="${name}"]`);
  function resetPc() {
    document.querySelectorAll(".part").forEach((p) => p.classList.remove("fixed", "target", "broken"));
    $("pc").classList.remove("running"); $("sparks").innerHTML = "";
  }
  function sparks(name) {
    const el = partEl(name); if (!el) return;
    const bb = el.getBBox(), cx = bb.x + bb.width / 2, cy = bb.y + bb.height / 2, g = $("sparks");
    g.innerHTML = "";
    for (let i = 0; i < 10; i++) {
      const c = document.createElementNS("http://www.w3.org/2000/svg", "circle");
      const ang = Math.random() * Math.PI * 2, dist = 20 + Math.random() * 30;
      c.setAttribute("cx", cx); c.setAttribute("cy", cy); c.setAttribute("r", 2 + Math.random() * 2);
      c.style.setProperty("--dx", `${Math.cos(ang) * dist}px`); c.style.setProperty("--dy", `${Math.sin(ang) * dist}px`);
      g.appendChild(c);
    }
  }
  function say(text) {
    const b = $("bubble"); b.textContent = text;
    b.classList.remove("pop"); void b.offsetWidth; b.classList.add("pop");
  }
  function renderRepairStatus() {
    [...$("ticket-steps").children].forEach((li, i) => {
      li.classList.toggle("done", i < Q.stepIdx);
      li.classList.toggle("active", i === Q.stepIdx);
    });
    $("lives").innerHTML = Array.from({ length: LIVES_PER_MISSION }, (_, i) => `<span class="${i < Q.lives ? "" : "lost"}">❤️</span>`).join("");
    $("help-count").textContent = G.helps;
  }

  function drawQuestion() {
    const topics = MISSIONS[G.missionIdx].topics;
    let cand = QUESTIONS.filter((q) => topics.includes(q.t) && !G.used.has(q));
    if (!cand.length) {
      // všechny otázky tématu už padly → znovu (kromě té poslední)
      QUESTIONS.forEach((q) => { if (topics.includes(q.t)) G.used.delete(q); });
      cand = QUESTIONS.filter((q) => topics.includes(q.t) && q !== Q.current?.src);
    }
    const src = pick(cand);
    G.used.add(src);
    return { src, order: shuffle(src.a.map((text, i) => ({ text, ok: i === 0 }))) };
  }

  function nextQuestion() {
    const M = MISSIONS[G.missionIdx], step = M.steps[Q.stepIdx];
    Q.current = drawQuestion(); Q.locked = false; Q.awaiting = null;
    document.querySelectorAll(".part").forEach((p) => p.classList.remove("target", "broken"));
    partEl(step.part)?.classList.add("target");
    say(step.say);
    $("step-label").textContent = `Krok ${Q.stepIdx + 1}/${M.steps.length}: ${step.text}`;
    $("q-topic").textContent = Q.current.src.t || "Topologie";
    $("question").textContent = Q.current.src.q;
    const opts = $("options"); opts.innerHTML = "";
    Q.current.order.forEach((o, i) => {
      const b = document.createElement("button");
      b.className = "opt";
      b.innerHTML = `<span class="key">${i + 1}</span><span></span>`;
      b.lastChild.textContent = o.text;
      b.addEventListener("click", () => answer(i));
      opts.appendChild(b);
    });
    $("feedback").hidden = true;
    $("btn-help").disabled = G.helps <= 0;
    renderRepairStatus();
    startTimer();
  }

  function startTimer() {
    stopTimer();
    const t0 = performance.now(); let lastSec = TIME_PER_Q;
    const update = () => {
      const left = Math.max(0, TIME_PER_Q - (performance.now() - t0) / 1000);
      Q.timeLeft = left;
      $("timer-bar").style.width = `${(left / TIME_PER_Q) * 100}%`;
      $("timer-bar").classList.toggle("low", left <= 8);
      const sec = Math.ceil(left);
      $("timeleft").textContent = `${sec} s`;
      if (sec !== lastSec) { lastSec = sec; if (sec <= 5 && sec > 0) sound.tick(); }
      if (left <= 0) { stopTimer(); answer(-1); }
    };
    update(); Q.timer = setInterval(update, 100);
  }
  function stopTimer() { if (Q.timer) clearInterval(Q.timer); Q.timer = null; }

  function useHelp() {
    if (Q.locked || G.helps <= 0) return;
    G.helps--; updateHud();
    const btns = [...$("options").children];
    shuffle(Q.current.order.map((o, i) => (o.ok ? -1 : i)).filter((i) => i >= 0)).slice(0, 2)
      .forEach((i) => { btns[i].disabled = true; btns[i].classList.add("removed"); });
    $("btn-help").disabled = true;
    say("Manuál: „Tyhle dvě možnosti to určitě nejsou.“");
    renderRepairStatus();
  }

  function answer(i) {
    if (Q.locked) return;
    const btns = [...$("options").children];
    if (i >= 0 && btns[i]?.disabled) return;
    Q.locked = true; stopTimer(); G.answered++;
    const M = MISSIONS[G.missionIdx], step = M.steps[Q.stepIdx];
    const correctIdx = Q.current.order.findIndex((o) => o.ok), ok = i === correctIdx;
    btns.forEach((b, k) => { b.disabled = true; if (k === correctIdx) b.classList.add("correct"); else if (k === i) b.classList.add("wrong"); });
    const fb = $("feedback"); fb.classList.remove("ok", "bad");
    const part = partEl(step.part); part?.classList.remove("target");

    if (ok) {
      G.correct++; G.streak++; G.maxStreak = Math.max(G.maxStreak, G.streak);
      const mult = G.streak >= 5 ? 2 : G.streak >= 3 ? 1.5 : 1;
      const gained = Math.round((100 + Math.ceil(Q.timeLeft * 2.5)) * mult);
      G.score += gained;
      part?.classList.add("fixed"); say(pick(PRAISE)); sound.ok();
      fb.classList.add("ok");
      $("fb-title").textContent = `✔ Správně! +${gained} bodů${mult > 1 ? ` (série ×${mult})` : ""}`;
      Q.awaiting = "step";
    } else {
      Q.lives--; Q.errors++; G.streak = 0;
      G.wrong.push({ q: Q.current.src.q, a: Q.current.src.a[0], e: Q.current.src.e });
      part?.classList.add("broken"); sparks(step.part);
      say(i < 0 ? "Zákazník: „Tak co, bude to dneska?“" : pick(OOPS)); sound.bad();
      fb.classList.add("bad");
      $("fb-title").textContent = `${i < 0 ? "⏰ Čas vypršel!" : "✘ Špatně."} Správně: ${Q.current.src.a[0]}`;
      Q.awaiting = Q.lives <= 0 ? "fail" : "retry";
    }
    $("fb-text").textContent = Q.current.src.e;
    $("btn-next").textContent = Q.awaiting === "fail" ? "Pokračovat ▶" : Q.awaiting === "retry" ? "Zkusit znovu (nová otázka) ▶" : "Pokračovat ▶";
    fb.hidden = false;
    updateHud(); renderRepairStatus();
    $("btn-next").focus({ preventScroll: true });
    fb.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  function proceed() {
    if (!Q.awaiting) return;
    const a = Q.awaiting; Q.awaiting = null;
    if (a === "fail") return missionFailed();
    if (a === "retry") return nextQuestion();
    Q.stepIdx++;
    if (Q.stepIdx >= MISSIONS[G.missionIdx].steps.length) return missionPassed();
    nextQuestion();
  }

  function repairKey(e) {
    if (!Q.locked) {
      const map = { Digit1: 0, Digit2: 1, Digit3: 2, Digit4: 3, Numpad1: 0, Numpad2: 1, Numpad3: 2, Numpad4: 3 };
      if (e.code in map) { e.preventDefault(); answer(map[e.code]); }
      else if (e.code === "KeyH") useHelp();
    } else if (e.code === "Enter" && Q.awaiting) { e.preventDefault(); proceed(); }
  }

  /* ---------- výsledek mise ---------- */
  let resultCb = null;
  function showResult(fail, html, btn, cb) {
    G.mode = "result";
    const big = $("result-big");
    big.textContent = fail ? "MISE SELHALA" : "MISE SPLNĚNA";
    big.classList.toggle("fail", fail);
    $("result-text").innerHTML = html;
    $("result-btn").textContent = btn;
    resultCb = cb;
    setOverlay("screen-result");
    $("result-btn").focus();
  }

  function missionPassed() {
    const M = MISSIONS[G.missionIdx];
    $("pc").classList.add("running");
    const pay = Math.round(M.pay * (1 - 0.15 * Q.errors));
    let bonus = "";
    if (Q.errors === 0) { G.score += 300; bonus = "<br>⭐ Oprava bez chyby: +300 bodů!"; }
    G.money += pay; M.done = true; M.exMark.visible = false;
    updateHud(); sound.win();
    const last = G.missionIdx === MISSIONS.length - 1;
    setTimeout(() => showResult(false,
      `${M.client}: spokojený zákazník.<br><span style="color:#86efac;font-weight:800;font-size:26px">+${fmtKc(pay)}</span>` +
      (Q.errors ? `<br><small>(srážka ${Q.errors * 15} % za chyby)</small>` : "") + bonus,
      last ? "Pokračovat ▶" : G.missionIdx === MAIN_MISSIONS - 1 ? "Pokračovat ▶" : "Další mise ▶",
      () => {
        if (last) return playCutscene("finale", endGame);
        if (G.missionIdx === MAIN_MISSIONS - 1 && !G.bonus) {
          return playCutscene("alarm", () => {
            G.bonus = true; G.missionIdx++;
            MISSIONS.forEach((M, i) => (M.exMark.visible = !M.done));
            G.mode = "free"; setOverlay(null); lockPointer(); startMission();
            toast("⭐ Bonusové mise odemčeny: najdi Viktora!");
          });
        }
        G.missionIdx++;
        G.mode = "free"; setOverlay(null); lockPointer();
        startMission();
      }), 700);
  }

  function missionFailed() {
    const M = MISSIONS[G.missionIdx];
    sound.bad();
    showResult(true, `${M.client} tě vyhodil(a) z kanceláře.<br>Nevadí – nastuduj vysvětlení a zkus to znovu.`,
      "Zkusit znovu ↻", () => playDialog(
        [["ty", "Tak znovu. Nejdřív si to ještě jednou zopakujeme…"], ...STORY.missions[G.missionIdx].dialog],
        MISSIONS[G.missionIdx].npcChar, beginRepair,
        ["retry-0", ...voiceKeys(`m${G.missionIdx}`, STORY.missions[G.missionIdx].dialog)]));
  }

  /* =====================================================================
   *  CUT SCÉNY – ve v2 budou předrenderované z Blenderu (zatím titulková karta)
   * ===================================================================== */
  const CS = { done: null, t: 0, dur: 0, name: null, video: false };
  // video/<jméno>.mp4 (render z Blenderu, v jednosouborové verzi v VIDEO_DATA); když nejde, krátká titulková karta
  const CS_CARDS = {
    alarm: { title: "⚠ POPLACH V NETCORE", text: "Někdo napadl páteř sítě ze tří míst najednou: univerzita, taxi dispečink a nádraží. V logu je podpis <b>v.zamek</b>. Viktor Zámek, bývalý technik, kterého vyhodili kvůli sběrnici, se mstí. Šéfová ti dává <b>bonusové zakázky</b>." },
    finale: { title: "✅ SÍŤ MĚSTA JE ZASE V POŘÁDKU", text: "Tabule na nádraží svítí. Viktor se ukázal a pochopil, že stačí <b>jeden bod selhání</b> a všechno padne. Proto hvězda a v páteři mesh. Šéfová Marta mu nabídla práci – pod dohledem a <b>bez sběrnic</b>." }
  };
  const csVideo = $("cine-video");
  const vidBlobs = {};
  function videoSrc(name) {
    if (typeof VIDEO_DATA === "undefined") return "video/" + name + ".mp4";
    const d = VIDEO_DATA["video/" + name + ".mp4"];
    if (!d) return "video/" + name + ".mp4";  // video vedle stránky (online verze); když chybí -> karta
    if (!vidBlobs[name]) {  // data: URI -> Blob (iOS Safari dlouhé data: video nepřehraje)
      const bin = atob(d.slice(d.indexOf(",") + 1)), u = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i);
      vidBlobs[name] = URL.createObjectURL(new Blob([u], { type: "video/mp4" }));
    }
    return vidBlobs[name];
  }
  function playCutscene(name, done) {
    G.mode = "cutscene"; releasePointer(); keys.clear(); touch.mx = touch.my = 0;
    marker.visible = false; MISSIONS.forEach((M) => (M.exMark.visible = false));
    Object.assign(CS, { done, name, t: 0, dur: 9, video: false });
    if (name === "finale") boards.forEach((b) => { b.userData.on = true; drawBoard(b, true); });
    setOverlay("screen-cine");
    $("cine-title").classList.remove("show"); $("cine-sub").classList.remove("show");
    const src = videoSrc(name);
    if (!src) return showCard(name);
    CS.video = true; $("screen-cine").classList.add("video");
    csVideo.hidden = false; csVideo.src = src; csVideo.currentTime = 0;
    csVideo.onended = () => endCutscene();
    csVideo.onerror = () => { if (CS.video && G.mode === "cutscene") { stopVideo(); showCard(name); } };
    const p = csVideo.play();
    if (p && p.catch) p.catch(() => { if (CS.video && G.mode === "cutscene") { stopVideo(); showCard(name); } });
  }
  function stopVideo() {
    CS.video = false; $("screen-cine").classList.remove("video");
    csVideo.onended = csVideo.onerror = null; csVideo.pause(); csVideo.removeAttribute("src"); csVideo.load(); csVideo.hidden = true;
  }
  function showCard(name) {
    const c = CS_CARDS[name] || { title: "", text: "" };
    $("cine-title").textContent = c.title; $("cine-title").classList.remove("show"); void $("cine-title").offsetWidth; $("cine-title").classList.add("show");
    const sub = $("cine-sub");
    sub.querySelector(".cs-name").textContent = "PŘÍBĚH"; sub.querySelector(".cs-name").style.color = "#facc15";
    sub.querySelector(".cs-text").innerHTML = c.text + "<br><small style='opacity:.7'>(klikni pro pokračování)</small>";
    sub.classList.remove("show"); void sub.offsetWidth; sub.classList.add("show");
    $("screen-cine").classList.toggle("alarm", name === "alarm");
    sound[name === "alarm" ? "bad" : "win"]();
  }
  function nextShot() { endCutscene(); }
  function updateCutscene(dt) {
    CS.t += dt;
    // pomalý průlet nad místem děje
    const P = CS.name === "alarm" ? MISSIONS[4].pos : MISSIONS[7].pos, a = elapsed * 0.12;
    camera.position.set(P.x + Math.cos(a) * 45, 30, P.z + Math.sin(a) * 45);
    camera.lookAt(P.x, 3, P.z);
    sun.position.set(P.x + 50, 100, P.z + 30); sun.target.position.copy(P);
  }
  function endCutscene() {
    if (G.mode !== "cutscene") return;
    if (CS.video) stopVideo();
    $("screen-cine").classList.remove("alarm");
    $("cine-sub").classList.remove("show"); $("cine-title").classList.remove("show");
    const d = CS.done; CS.done = null; if (d) d();
  }
  $("screen-cine").addEventListener("click", (e) => { if (e.target.id !== "cine-skip" && !CS.video) nextShot(); });
  $("cine-skip").addEventListener("click", (e) => { e.stopPropagation(); endCutscene(); });

  /* ---------- odjezdové tabule u nádraží (svítí až po finále) ---------- */
  function makeScreen(w, h) {
    const c = document.createElement("canvas"); c.width = 512; c.height = 256;
    const t = new THREE.CanvasTexture(c); t.encoding = THREE.sRGBEncoding;
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: t }));
    m.userData = { c, g: c.getContext("2d"), t };
    return m;
  }
  const boards = [];
  {
    const P = MISSIONS[7].place, nx = P.nx, nz = P.nz, tx = -nz, tz = nx, face = Math.atan2(nx, nz);
    [-1, 1].forEach((sd, i) => {
      const bx = P.door[0] + nx * 2.2 + tx * sd * 4.2, bz = P.door[1] + nz * 2.2 + tz * sd * 4.2;
      const frame = box(3.2, 1.6, 0.2, 0x1f2937, bx, 2.6, bz); frame.rotation.y = face; scene.add(frame);
      const scr = makeScreen(2.9, 1.35);
      scr.position.set(bx + nx * 0.11, 2.6, bz + nz * 0.11); scr.rotation.y = face; scene.add(scr);
      [-1.3, 1.3].forEach((o) => scene.add(box(0.14, 1.8, 0.14, 0x4b5563, bx + tx * o, 0.9, bz + tz * o)));
      addCollider(bx, bz, 1.2, 1.2);
      scr.userData.rows = i ? [["Os 4512", "Kamenná Lhota", "14:22", "4"], ["R 916", "Nové Údolí", "14:30", "2"], ["Sp 1844", "Horní Brod", "14:41", "3"]]
                            : [["R 812", "Praha hl.n.", "14:05", "3"], ["Ex 571", "Ostrava hl.n.", "14:12", "5"], ["Os 4508", "Lipová", "14:18", "1"]];
      boards.push(scr); drawBoard(scr, false);
    });
  }
  function drawBoard(scr, on) {
    const { g, t } = scr.userData;
    g.fillStyle = on ? "#0b1f4d" : "#0a0a0a"; g.fillRect(0, 0, 512, 256);
    if (on) {
      g.fillStyle = "#93c5fd"; g.font = "bold 22px Arial"; g.fillText("ODJEZDY", 16, 32);
      scr.userData.rows.forEach((r, i) => {
        const y = 86 + i * 58; g.fillStyle = i % 2 ? "#12306b" : "#0f2a5e"; g.fillRect(8, y - 34, 496, 50);
        g.fillStyle = "#fde047"; g.font = "bold 24px monospace"; g.fillText(r[0], 16, y);
        g.fillStyle = "#fff"; g.font = "bold 26px Arial"; g.fillText(r[1], 150, y);
        g.fillStyle = "#fde047"; g.font = "bold 26px monospace"; g.fillText(r[2], 380, y); g.fillText(r[3], 476, y);
      });
    } else { g.fillStyle = "#262626"; g.font = "bold 40px monospace"; g.fillText("– – – – – –", 110, 140); }
    t.needsUpdate = true;
  }

  /* ---------- dabing: předgenerované repliky (voice/*.mp3, délky ve voices.js) ---------- */
  const VO = { cache: new Map(), cur: null, el: null, tok: 0 };
  const hasVoice = (key) => typeof VOICES !== "undefined" && VOICES[key] != null;
  const voiceSrc = (key) => (typeof VOICE_DATA !== "undefined" && VOICE_DATA[key]) || `voice/${key}.mp3`;
  function loadVoice(key) {
    if (!hasVoice(key) || !audio.init()) return null;
    if (!VO.cache.has(key)) {
      VO.cache.set(key, fetch(voiceSrc(key)).then((r) => { if (!r.ok) throw 0; return r.arrayBuffer(); })
        .then((b) => new Promise((ok, no) => audio.ctx.decodeAudioData(b, ok, no))).catch(() => null));
    }
    return VO.cache.get(key);
  }
  function stopVoice() {
    VO.tok++;
    if (VO.cur) { try { VO.cur.stop(); } catch { /* už dohrálo */ } VO.cur = null; }
    if (VO.el) { VO.el.pause(); VO.el = null; }
  }
  function playVoice(key) {
    stopVoice();
    const p = loadVoice(key); if (!p) return;
    const tok = ++VO.tok, mode = G.mode;
    p.then((buf) => {
      if (tok !== VO.tok || G.mode !== mode) return;
      if (buf) {
        const src = audio.ctx.createBufferSource(), g = audio.ctx.createGain(); g.gain.value = 1.15;
        src.buffer = buf; src.connect(g).connect(audio.sfx); src.start(); VO.cur = src;
        src.onended = () => { if (VO.cur === src) { VO.cur = null; } };
      } else {
        // záloha (např. stránka otevřená přímo ze souboru): obyčejný <audio>
        if (audio.level === 2) return;
        VO.el = new Audio(voiceSrc(key)); VO.el.play().catch(() => {});
      }
    });
  }

  function flash() { const f = $("cine-flash"); f.classList.remove("go"); void f.offsetWidth; f.classList.add("go"); }

  /* ---------- konec hry ---------- */
  function rankFor(pct) {
    if (pct >= 95) return "🧠 Síťový guru";
    if (pct >= 80) return "🛠️ Senior technik";
    if (pct >= 60) return "🔧 Junior technik";
    return "🔌 Pomocník technika";
  }
  function endGame() {
    G.mode = "end"; G.started = false; releasePointer(); marker.visible = false;
    const pct = G.answered ? Math.round((G.correct / G.answered) * 100) : 0;
    const rank = rankFor(pct);
    $("end-rank").textContent = rank;
    $("end-score").textContent = G.score;
    $("end-money").textContent = fmtKc(G.money);
    $("end-correct").textContent = `${pct} %`;
    $("end-streak").textContent = G.maxStreak;
    const best = store.get();
    if (!best || G.score > best.score) { store.set({ score: G.score, rank }); $("end-best").textContent = "🏆 Nový rekord!"; }
    else $("end-best").textContent = `Rekord: ${best.score} bodů (${best.rank})`;
    const list = $("review-list"); list.innerHTML = "";
    if (!G.wrong.length) list.innerHTML = "<li>Žádná chyba – klobouk dolů! 🎩</li>";
    G.wrong.forEach((w) => {
      const li = document.createElement("li");
      li.innerHTML = `<div class="rq"></div><div class="ra"></div><div class="re"></div>`;
      li.children[0].textContent = w.q; li.children[1].textContent = "✔ " + w.a; li.children[2].textContent = w.e;
      list.appendChild(li);
    });
    $("end-review").open = G.wrong.length > 0 && G.wrong.length <= 6;
    setOverlay("screen-end");
    sound.win();
  }

  /* ================= TLAČÍTKA ================= */
  $("btn-start").addEventListener("click", () => { audio.init(); goFullscreen(); startGame(); });

  /* ---------- Android / mobil: celá obrazovka, na šířku, tlačítko Zpět, přepínání aplikací ---------- */
  function goFullscreen() {
    if (!IS_TOUCH) return;
    const el = document.documentElement;
    const req = el.requestFullscreen || el.webkitRequestFullscreen;
    try {
      const p = req && req.call(el, { navigationUI: "hide" });
      const lock = () => { try { screen.orientation && screen.orientation.lock && screen.orientation.lock("landscape").catch(() => {}); } catch (e) {} };
      if (p && p.then) p.then(lock).catch(() => {}); else lock();
    } catch (e) {}
  }
  // systémové tlačítko / gesto Zpět hru nezavře, ale pozastaví
  try { history.pushState({ game: 1 }, ""); } catch (e) {}
  window.addEventListener("popstate", () => {
    if (G.mode === "free") pause(true);
    try { history.pushState({ game: 1 }, ""); } catch (e) {}
  });
  // přepnutí do jiné aplikace / zhasnutí displeje: pauza + ztlumit zvuk
  document.addEventListener("visibilitychange", () => {
    const ctx = audio.ctx;
    if (document.hidden) {
      if (G.mode === "free") pause(true);
      stopEngine();
      if (ctx && ctx.state === "running") ctx.suspend();
    } else if (ctx && ctx.state === "suspended") ctx.resume();
  });
  // instalovatelná aplikace (PWA) + offline – jen na http(s)
  if ("serviceWorker" in navigator && location.protocol === "https:") {
    window.addEventListener("load", () => navigator.serviceWorker.register("sw.js").catch(() => {}));
  }
  $("btn-audio").addEventListener("click", (e) => { e.stopPropagation(); audio.cycle(); });
  $("btn-restart").addEventListener("click", () => { audio.init(); startGame(); });
  $("btn-resume").addEventListener("click", () => pause(false));
  radio.showNow();
  // edice hry (např. School Edition) – nastavuje music.js
  if (typeof EDITION !== "undefined" && EDITION) {
    const bd = document.querySelector("#screen-title .badge"); if (bd) bd.textContent += " · " + EDITION.toUpperCase();
    document.title += " – " + EDITION;
  }
  $("screen-pause").addEventListener("click", (e) => { if (e.target.id === "screen-pause") pause(false); });
  $("btn-next").addEventListener("click", proceed);
  $("screen-dialog").addEventListener("click", (e) => { if (e.target.id !== "dlg-skip") dialogNext(); });
  $("dlg-skip").addEventListener("click", (e) => { e.stopPropagation(); endDialog(); });
  $("btn-notes-close").addEventListener("click", closeNotes);
  $("btn-help").addEventListener("click", useHelp);
  $("result-btn").addEventListener("click", () => { const cb = resultCb; resultCb = null; cb && cb(); });

  { const b = store.get(); $("best-score").textContent = b ? `🏆 Tvůj rekord: ${b.score} bodů (${b.rank})` : ""; }

  // test hook (jen pro automatické testy)
  window.__game = { radio, G, player, MISSIONS, playCutscene, CS, boards, beginRepair, startGame, talkToClient, D, traffic, peds, touch, cars, keys, solid, nearestRoad, START, PLACES, pickups, enterCar: (c) => enterCar(c), nearestCar: () => nearestCar(),
    dbg: { MAP, ROADG, WALKG, edgePoint, laneOf, carSolid, carBounds, overlaps, colliders, updateTraffic, updatePeds, pedPos, treeAt, PED_OFF, updateCar, playCutscene, CS } };

  resetGame();
  audio.applyLevel();
  tick();
};
