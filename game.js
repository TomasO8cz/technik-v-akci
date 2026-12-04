/* =====================================================================
 *  TECHNIK V AKCI – 3D edukativní hra o síťových topologiích
 *  three.js r128 (lib/three.min.js), otázky v questions.js
 * ===================================================================== */
(() => {
  "use strict";

  /* ================= NASTAVENÍ ================= */
  const TIME_PER_Q = 60;
  const LIVES_PER_MISSION = 3;
  const START_HELPS = 1;
  const BEST_KEY = "technik-topologie-3d-best";
  const WORLD = 150;            // město je od -WORLD do +WORLD
  const WALK = 7, SPRINT = 12.5, JUMP = 8.5, GRAVITY = 24;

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
  /* ---------- RÁDIO: vlastní MP3 (music.js nebo soubory načtené v pauze) ---------- */
  const radio = {
    tracks: (typeof MUSIC !== "undefined" ? MUSIC : []).map((t) => ({ ...t })),
    i: 0, el: null, gain: null, errors: 0,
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
      if (!this.on || !audio.ctx) return false;
      const el = this.el = new Audio(); el.preload = "auto";
      el.addEventListener("ended", () => this.next(false));
      el.addEventListener("playing", () => { this.errors = 0; });
      el.addEventListener("error", () => { if (++this.errors < this.tracks.length) this.next(false); });
      try {
        this.gain = audio.ctx.createGain(); this.gain.gain.value = 0;
        audio.ctx.createMediaElementSource(el).connect(this.gain).connect(audio.master);
      } catch { this.gain = null; }
      el.src = this.src(this.tracks[this.i]);
      return true;
    },
    title() { return this.on ? this.tracks[this.i].title : "původní hudba hry"; },
    showNow() { const n = document.getElementById("radio-now"); if (n) n.textContent = "📻 " + this.title(); },
    play(i, show = true) {
      if (!this.on) return;
      this.i = (i + this.tracks.length) % this.tracks.length;
      if (this.el) { this.el.src = this.src(this.tracks[this.i]); this.kick(); }
      this.showNow(); if (show) toast("📻 " + this.title());
    },
    next(show = true) { this.play(this.i + 1, show); },
    add(files) {
      const start = this.tracks.length;
      for (const f of files) this.tracks.push({ title: f.name.replace(/\.[^.]+$/, ""), url: URL.createObjectURL(f) });
      if (this.tracks.length === start) return;
      audio.init(); audio.applyLevel(); this.ensure(); this.play(start);
      const b = document.getElementById("btn-radio"); if (b) b.hidden = false;
    },
    wanted() { return this.on && audio.level === 0 && G.mode !== "pause" && G.mode !== "title"; },
    kick() { if (this.ensure() && this.wanted() && this.el.paused) this.el.play().catch(() => {}); },
    update() {
      if (!this.ensure()) return;
      const want = this.wanted();
      if (want && this.el.paused) this.kick();
      else if (!want && !this.el.paused) this.el.pause();
      const voice = VO.cur || VO.el;
      const vol = !want ? 0 : voice || G.mode === "cutscene" ? 0.12 : G.mode === "dialog" ? 0.22
        : G.mode === "repair" || G.mode === "notes" || G.mode === "result" ? 0.3 : 0.65;
      if (this.gain) this.gain.gain.setTargetAtTime(vol, audio.ctx.currentTime, 0.3);
      else this.el.volume = vol;
    },
  };
  // mobilní prohlížeče pustí přehrávání jen po dotyku / kliknutí
  ["pointerdown", "keydown", "touchend"].forEach((ev) => window.addEventListener(ev, () => radio.kick(), true));
  const MUSIC_VOL = () => (radio.on ? 0 : 0.3); // s rádiem se původní hudba vypne

  const AUDIO_KEY = "technik-topologie-audio";
  const audio = {
    ctx: null, master: null, sfx: null, music: null, amb: null, noise: null,
    level: (() => { try { return +(localStorage.getItem(AUDIO_KEY) ?? 0) || 0; } catch { return 0; } })(), // 0 vše, 1 bez hudby, 2 ticho
    musicMode: "full", step: 0, nextTime: 0, timer: null,
    init() {
      if (this.ctx) { if (this.ctx.state === "suspended") this.ctx.resume(); return true; }
      try {
        const ctx = this.ctx = new (window.AudioContext || window.webkitAudioContext)();
        this.master = ctx.createGain(); this.master.connect(ctx.destination);
        this.sfx = ctx.createGain(); this.sfx.connect(this.master);
        this.music = ctx.createGain(); this.music.connect(this.master);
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
        this.nextTime = ctx.currentTime + 0.1;
        this.timer = setInterval(() => this.schedule(), 25);
        return true;
      } catch { this.ctx = null; return false; }
    },
    applyLevel() {
      if (this.ctx) {
        const t = this.ctx.currentTime;
        this.master.gain.setTargetAtTime(this.level === 2 ? 0 : 0.9, t, 0.05);
        this.music.gain.setTargetAtTime(this.level === 0 ? MUSIC_VOL() : 0, t, 0.1);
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
    kick(t) {
      const c = this.ctx, o = c.createOscillator(), g = c.createGain();
      o.frequency.setValueAtTime(140, t); o.frequency.exponentialRampToValueAtTime(40, t + 0.14);
      g.gain.setValueAtTime(0.7, t); g.gain.exponentialRampToValueAtTime(0.0001, t + 0.2);
      o.connect(g).connect(this.music); o.start(t); o.stop(t + 0.22);
    },

    /* ---------- hudba (vlastní skladba, 4 takty v C dur, 112 BPM) ---------- */
    schedule() {
      if (!this.ctx) return;
      const spb = 60 / 112 / 4; // délka šestnáctinky
      while (this.nextTime < this.ctx.currentTime + 0.12) {
        if (this.level === 0) this.playStep(this.step, this.nextTime, spb);
        this.nextTime += spb; this.step = (this.step + 1) % 64;
      }
    },
    playStep(step, t, spb) {
      const mf = (m) => 440 * Math.pow(2, (m - 69) / 12);
      const bar = Math.floor(step / 16), s = step % 16;
      const CHORDS = [[48, 52, 55], [45, 48, 52], [41, 45, 48], [43, 47, 50]]; // C Am F G
      const ch = CHORDS[bar];
      const MEL = [
        76, 0, 79, 0, 81, 0, 79, 0, 76, 0, 74, 0, 72, 0, 0, 0,
        72, 0, 76, 0, 79, 0, 76, 0, 81, 0, 0, 0, 79, 0, 0, 0,
        81, 0, 79, 0, 77, 0, 76, 0, 74, 0, 72, 0, 74, 0, 0, 0,
        74, 0, 79, 0, 83, 0, 81, 0, 79, 0, 77, 0, 74, 0, 0, 0
      ];
      const mode = this.musicMode;
      if (mode === "off") return;
      // podklad (pad) – vždy na začátku taktu
      if (s === 0) ch.forEach((m) => this.tone(mf(m + 12), t, spb * 16, "triangle", mode === "calm" ? 0.05 : 0.035, this.music, 0.08));
      // arpeggio
      if (s % 2 === 0) this.tone(mf(ch[(s / 2) % 3] + 24), t, spb * 1.6, "square", mode === "calm" ? 0.018 : 0.025, this.music);
      if (mode === "calm") { if (s % 4 === 0) this.noiseHit(t, 0.03, 0.04, "highpass", 7000, this.music); return; }
      // bas
      if (s === 0 || s === 6 || s === 8 || s === 14) this.tone(mf(ch[0] - 12 + (s === 14 ? 7 : 0)), t, spb * 2.5, "triangle", 0.22, this.music);
      // melodie
      const m = MEL[step]; if (m) this.tone(mf(m), t, spb * 2.2, "square", 0.045, this.music);
      // bicí
      if (s === 0 || s === 8 || (s === 10 && bar % 2)) this.kick(t);
      if (s === 4 || s === 12) this.noiseHit(t, 0.12, 0.25, "bandpass", 1800, this.music, 0.8);
      if (s % 2 === 0) this.noiseHit(t, 0.035, 0.09, "highpass", 8000, this.music);
    }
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
   *  3D SCÉNA
   * ===================================================================== */
  const canvas = $("world");
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, IS_TOUCH ? 1.5 : 2));
  renderer.setSize(window.innerWidth, window.innerHeight);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.outputEncoding = THREE.sRGBEncoding;

  const scene = new THREE.Scene();
  const SKY = 0x8fd8ff;
  scene.fog = new THREE.Fog(SKY, 90, 300);

  // obloha – gradient
  {
    const c = document.createElement("canvas"); c.width = 2; c.height = 256;
    const g = c.getContext("2d"), gr = g.createLinearGradient(0, 0, 0, 256);
    gr.addColorStop(0, "#3b82f6"); gr.addColorStop(0.55, "#8fd8ff"); gr.addColorStop(1, "#e0f7ff");
    g.fillStyle = gr; g.fillRect(0, 0, 2, 256);
    const tex = new THREE.CanvasTexture(c); tex.encoding = THREE.sRGBEncoding;
    const sky = new THREE.Mesh(new THREE.SphereGeometry(400, 24, 12),
      new THREE.MeshBasicMaterial({ map: tex, side: THREE.BackSide, fog: false, depthWrite: false }));
    scene.add(sky);
  }

  const camera = new THREE.PerspectiveCamera(65, window.innerWidth / window.innerHeight, 0.1, 800);

  scene.add(new THREE.HemisphereLight(0xcfe8ff, 0x4a6b2a, 0.5));
  const sun = new THREE.DirectionalLight(0xfff1d6, 0.8);
  sun.castShadow = true;
  sun.shadow.mapSize.set(IS_TOUCH ? 1024 : 2048, IS_TOUCH ? 1024 : 2048);
  Object.assign(sun.shadow.camera, { left: -60, right: 60, top: 60, bottom: -60, near: 1, far: 220 });
  sun.shadow.bias = -0.0005;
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

  const colliders = [];   // {x1,x2,z1,z2}
  const camBlockers = []; // meshe, kterými kamera neprojde
  const addCollider = (x, z, w, d) => colliders.push({ x1: x - w / 2, x2: x + w / 2, z1: z - d / 2, z2: z + d / 2 });

  /* ---------- textura oken ---------- */
  const windowTex = (() => {
    const c = document.createElement("canvas"); c.width = c.height = 64;
    const g = c.getContext("2d");
    g.fillStyle = "#ffffff"; g.fillRect(0, 0, 64, 64);
    g.fillStyle = "#cfe9ff"; g.fillRect(12, 12, 40, 34);
    g.fillStyle = "#9fd0f5"; g.fillRect(12, 12, 40, 12);
    g.strokeStyle = "#e5e7eb"; g.lineWidth = 4; g.strokeRect(12, 12, 40, 34);
    const t = new THREE.CanvasTexture(c);
    t.wrapS = t.wrapT = THREE.RepeatWrapping; t.encoding = THREE.sRGBEncoding;
    return t;
  })();

  function building(x, z, w, d, h, color) {
    const tex = windowTex.clone(); tex.needsUpdate = true;
    tex.repeat.set(Math.max(1, Math.round(w / 4)), Math.max(1, Math.round(h / 4)));
    const texD = windowTex.clone(); texD.needsUpdate = true;
    texD.repeat.set(Math.max(1, Math.round(d / 4)), Math.max(1, Math.round(h / 4)));
    const side = toon(color, { map: tex }), sideD = toon(color, { map: texD }), top = toon(shade(color, 0.8));
    const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), [sideD, sideD, top, top, side, side]);
    m.position.set(x, h / 2, z);
    m.castShadow = m.receiveShadow = true;
    scene.add(m); camBlockers.push(m);
    addCollider(x, z, w, d);
    // střecha – detaily
    const roof = box(w + 0.6, 0.6, d + 0.6, shade(color, 0.7), x, h + 0.3, z);
    scene.add(roof);
    for (let i = 0; i < 2; i++) scene.add(box(rand(1.5, 3), rand(1, 2), rand(1.5, 3), 0xd1d5db, x + rand(-w / 3, w / 3), h + 1.2, z + rand(-d / 3, d / 3)));
    return m;
  }
  function shade(hex, f) {
    const c = new THREE.Color(hex); c.multiplyScalar(f); return c.getHex();
  }

  /* ---------- terén a silnice ---------- */
  {
    const grass = new THREE.Mesh(new THREE.PlaneGeometry(800, 800), toon(0x6cc24a));
    grass.rotation.x = -Math.PI / 2; grass.receiveShadow = true; scene.add(grass);

    const roadMat = toon(0x4b5563), lineMat = toon(0xfde047);
    const roads = [-120, -60, 0, 60, 120];
    roads.forEach((p) => {
      const h = new THREE.Mesh(new THREE.PlaneGeometry(WORLD * 2 + 10, 10), roadMat);
      h.rotation.x = -Math.PI / 2; h.position.set(0, 0.02, p); h.receiveShadow = true; scene.add(h);
      const v = new THREE.Mesh(new THREE.PlaneGeometry(10, WORLD * 2 + 10), roadMat);
      v.rotation.x = -Math.PI / 2; v.position.set(p, 0.021, 0); v.receiveShadow = true; scene.add(v);
      for (let s = -WORLD; s < WORLD; s += 8) {
        if (roads.some((r) => Math.abs(s + 2 - r) < 6)) continue;
        const l1 = new THREE.Mesh(new THREE.PlaneGeometry(4, 0.4), lineMat);
        l1.rotation.x = -Math.PI / 2; l1.position.set(s + 2, 0.03, p); scene.add(l1);
        const l2 = new THREE.Mesh(new THREE.PlaneGeometry(0.4, 4), lineMat);
        l2.rotation.x = -Math.PI / 2; l2.position.set(p, 0.03, s + 2); scene.add(l2);
      }
    });

    // vzdálené kopce
    for (let i = 0; i < 26; i++) {
      const a = (i / 26) * Math.PI * 2, r = rand(230, 280);
      const hill = new THREE.Mesh(new THREE.ConeGeometry(rand(30, 55), rand(35, 80), 7), toon(pick([0x4ade80, 0x22c55e, 0x16a34a, 0x86efac])));
      hill.position.set(Math.cos(a) * r, 0, Math.sin(a) * r); scene.add(hill);
    }
    // ohrada města
    const hedge = toon(0x15803d);
    [[0, -WORLD - 3, WORLD * 2 + 12, 4], [0, WORLD + 3, WORLD * 2 + 12, 4], [-WORLD - 3, 0, 4, WORLD * 2 + 12], [WORLD + 3, 0, 4, WORLD * 2 + 12]]
      .forEach(([x, z, w, d]) => { const m = box(w, 3, d, hedge, x, 1.5, z); scene.add(m); addCollider(x, z, w, d); });
  }

  /* ---------- stromy, lampy, auta ---------- */
  function tree(x, z, s = 1) {
    const g = new THREE.Group();
    const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.25 * s, 0.35 * s, 2.2 * s, 6), toon(0x8b5a2b));
    trunk.position.y = 1.1 * s; trunk.castShadow = true; g.add(trunk);
    const col = pick([0x22c55e, 0x16a34a, 0x4ade80, 0x65a30d]);
    if (Math.random() < 0.5) {
      const top = new THREE.Mesh(new THREE.IcosahedronGeometry(1.7 * s, 0), toon(col));
      top.position.y = 3.2 * s; top.castShadow = true; g.add(top);
    } else {
      for (let i = 0; i < 3; i++) {
        const c = new THREE.Mesh(new THREE.ConeGeometry((1.8 - i * 0.45) * s, 1.8 * s, 7), toon(col));
        c.position.y = (2.4 + i * 1.0) * s; c.castShadow = true; g.add(c);
      }
    }
    g.position.set(x, 0, z); scene.add(g);
    addCollider(x, z, 0.8 * s, 0.8 * s);
  }
  function lamp(x, z) {
    scene.add(box(0.25, 5, 0.25, 0x374151, x, 2.5, z));
    const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.45, 10, 8), new THREE.MeshBasicMaterial({ color: 0xfff7cc }));
    bulb.position.set(x, 5.2, z); scene.add(bulb);
    addCollider(x, z, 0.4, 0.4);
  }
  /* ---------- auta (dají se řídit!) ---------- */
  const cars = [];
  const CAR_W = 2.3, CAR_L = 4.6;
  function carBounds(x, z, rot) {
    const s = Math.abs(Math.sin(rot)), c = Math.abs(Math.cos(rot));
    const hw = (CAR_W / 2) * c + (CAR_L / 2) * s, hd = (CAR_W / 2) * s + (CAR_L / 2) * c;
    return { x1: x - hw, x2: x + hw, z1: z - hd, z2: z + hd };
  }
  const overlaps = (a, b) => a.x1 < b.x2 && a.x2 > b.x1 && a.z1 < b.z2 && a.z2 > b.z1;

  function car(x, z, rotY, color) {
    const bounds = carBounds(x, z, rotY);
    if (colliders.some((c) => overlaps(c, bounds))) return null; // místo je obsazené
    const m = carMesh(color);
    m.g.position.set(x, 0, z); m.g.rotation.y = rotY; scene.add(m.g);
    const c = { g: m.g, body: m.body, wheels: m.wheels, x, z, rot: rotY, speed: 0, steer: 0, col: bounds };
    colliders.push(bounds);
    cars.push(c);
    return c;
  }
  function carMesh(color) {
    const g = new THREE.Group();
    const col = color ?? pick([0xef4444, 0x3b82f6, 0xf59e0b, 0x10b981, 0xec4899, 0xffffff, 0x8b5cf6, 0x06b6d4]);
    const body = new THREE.Group(); g.add(body);
    body.add(box(2.2, 0.9, 4.4, col, 0, 0.85, 0));
    body.add(box(2.0, 0.85, 2.3, 0xdbeafe, 0, 1.7, -0.3));
    body.add(box(2.06, 0.12, 2.36, col, 0, 2.15, -0.3));
    body.add(box(2.24, 0.3, 0.3, 0x9ca3af, 0, 0.55, 2.2));   // nárazník
    body.add(box(2.24, 0.3, 0.3, 0x9ca3af, 0, 0.55, -2.2));
    [-0.75, 0.75].forEach((lx) => {
      const head = new THREE.Mesh(new THREE.BoxGeometry(0.45, 0.25, 0.1), new THREE.MeshBasicMaterial({ color: 0xfff7c2 }));
      head.position.set(lx, 1.0, 2.21); body.add(head);
      const tail = new THREE.Mesh(new THREE.BoxGeometry(0.45, 0.25, 0.1), new THREE.MeshBasicMaterial({ color: 0xef4444 }));
      tail.position.set(lx, 1.0, -2.21); body.add(tail);
    });
    const wheels = [];
    [[-1.1, 1.4], [1.1, 1.4], [-1.1, -1.4], [1.1, -1.4]].forEach(([wx, wz]) => {
      const pivot = new THREE.Group(); pivot.position.set(wx, 0.45, wz);
      const w = new THREE.Mesh(new THREE.CylinderGeometry(0.45, 0.45, 0.4, 12), toon(0x111827));
      w.rotation.z = Math.PI / 2; w.castShadow = true; pivot.add(w);
      const hub = box(0.42, 0.2, 0.2, 0xd1d5db, 0, 0, 0, false); pivot.add(hub);
      g.add(pivot); wheels.push(pivot);
    });
    return { g, body, wheels };
  }

  /* ---------- bloky města ---------- */
  const PALETTE = [0xf472b6, 0x60a5fa, 0xfacc15, 0x34d399, 0xa78bfa, 0xfb923c, 0xf87171, 0x2dd4bf, 0xe5e7eb, 0x818cf8];
  const blockCenters = [-90, -30, 30, 90];
  const missionBlocks = new Map(MISSIONS.map((m, i) => [m.block.join(","), i]));
  const mapRects = []; // pro minimapu

  blockCenters.forEach((cx) => blockCenters.forEach((cz) => {
    // chodník
    const walk = box(48, 0.15, 48, 0xd6d3d1, cx, 0.075, cz, false); scene.add(walk);
    const mi = missionBlocks.get(`${cx},${cz}`);
    if (mi !== undefined) {
      const M = MISSIONS[mi];
      const h = mi === 4 ? 30 : mi === MISSIONS.length - 1 ? 14 : Math.min(16 + mi * 3, 26);
      building(cx, cz - 4, 28, 26, h, M.color);
      mapRects.push({ x: cx, z: cz - 4, w: 28, d: 26, c: "#" + new THREE.Color(M.color).getHexString() });
      // vchod + cedule
      scene.add(box(5, 4, 0.6, 0x1f2937, cx, 2, cz + 9.1, false));
      const sign = makeSign(M.client, M.color);
      sign.position.set(cx, 6.2, cz + 9.35); scene.add(sign);
      // markýza
      scene.add(box(9, 0.4, 3, shade(M.color, 0.75), cx, 4.6, cz + 10.4));
      M.pos = new THREE.Vector3(cx, 0, cz + 15);
      tree(cx - 14, cz + 18, 0.9); tree(cx + 14, cz + 18, 0.9);
    } else if (Math.random() < 0.18) {
      // park
      const park = box(44, 0.2, 44, 0x86d96b, cx, 0.1, cz, false); scene.add(park);
      for (let i = 0; i < 14; i++) tree(cx + rand(-19, 19), cz + rand(-19, 19), rand(0.8, 1.3));
      const pond = new THREE.Mesh(new THREE.CylinderGeometry(6, 6, 0.25, 20), toon(0x38bdf8));
      pond.position.set(cx, 0.15, cz); scene.add(pond);
      mapRects.push({ x: cx, z: cz, w: 44, d: 44, c: "#4ade80" });
    } else {
      [[-11, -11], [11, -11], [-11, 11], [11, 11]].forEach(([ox, oz]) => {
        if (Math.random() < 0.15) { tree(cx + ox, cz + oz, 1.2); return; }
        const w = rand(14, 19), d = rand(14, 19), h = rand(7, 36);
        const col = pick(PALETTE);
        building(cx + ox, cz + oz, w, d, h, col);
        mapRects.push({ x: cx + ox, z: cz + oz, w, d, c: "#" + new THREE.Color(col).getHexString() });
      });
    }
    lamp(cx - 23.5, cz + 23.5); lamp(cx + 23.5, cz - 23.5);
  }));

  // auta u startu, ať hned nějaké najdeš
  car(-4.2, 20, 0, 0xef4444);
  car(4.2, -14, Math.PI, 0x3b82f6);
  car(14, 4.2, Math.PI / 2, 0xfacc15);
  // zaparkovaná auta podél silnic
  for (let i = 0; i < 30; i++) {
    const road = pick([-120, -60, 0, 60, 120]);
    const t = pick(blockCenters) + rand(-15, 15);
    const lane = pick([-4.2, 4.2]);
    if (Math.random() < 0.5) car(t, road + lane, Math.PI / 2); else car(road + lane, t, 0);
  }

  function makeSign(text, color) {
    const c = document.createElement("canvas"); c.width = 512; c.height = 96;
    const g = c.getContext("2d");
    g.fillStyle = "#" + new THREE.Color(color).getHexString(); g.fillRect(0, 0, 512, 96);
    g.fillStyle = "#ffffff"; g.fillRect(8, 8, 496, 80);
    g.fillStyle = "#1f2937"; g.font = "bold 40px Arial Black, Arial, sans-serif";
    g.textAlign = "center"; g.textBaseline = "middle";
    let fs = 40; while (g.measureText(text).width > 470 && fs > 18) { fs -= 2; g.font = `bold ${fs}px Arial Black, Arial, sans-serif`; }
    g.fillText(text, 256, 50);
    const t = new THREE.CanvasTexture(c); t.encoding = THREE.sRGBEncoding;
    return new THREE.Mesh(new THREE.PlaneGeometry(14, 2.6), new THREE.MeshBasicMaterial({ map: t }));
  }

  /* ---------- mraky ---------- */
  const clouds = [];
  for (let i = 0; i < 16; i++) {
    const g = new THREE.Group();
    for (let k = 0; k < 5; k++) {
      const s = new THREE.Mesh(new THREE.IcosahedronGeometry(rand(4, 8), 1), new THREE.MeshLambertMaterial({ color: 0xffffff, flatShading: true }));
      s.position.set(k * 6 - 12, rand(-1.5, 1.5), rand(-3, 3)); g.add(s);
    }
    g.position.set(rand(-250, 250), rand(70, 100), rand(-250, 250));
    scene.add(g); clouds.push(g);
  }

  /* =====================================================================
   *  POSTAVY
   * ===================================================================== */
  function makeChar({ shirt = 0x2563eb, pants = 0x1e3a8a, skin = 0xf2c9a0, hat = null, hair = 0x3f2a1d, logo = false }) {
    const root = new THREE.Group();
    const body = new THREE.Group(); root.add(body);
    const torso = box(1.1, 1.2, 0.65, shirt, 0, 2.05, 0); body.add(torso);
    if (logo) {
      const c = document.createElement("canvas"); c.width = c.height = 64;
      const g = c.getContext("2d"); g.fillStyle = "#fff"; g.font = "bold 34px Arial Black, Arial"; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText("IT", 32, 34);
      const t = new THREE.CanvasTexture(c);
      const p = new THREE.Mesh(new THREE.PlaneGeometry(0.6, 0.6), new THREE.MeshBasicMaterial({ map: t, transparent: true }));
      p.position.set(0, 2.15, 0.33); body.add(p);
      const belt = box(1.12, 0.18, 0.67, 0xf59e0b, 0, 1.5, 0); body.add(belt);
    }
    const head = new THREE.Group(); head.position.set(0, 3.05, 0); body.add(head);
    head.add(box(0.85, 0.85, 0.8, skin, 0, 0, 0));
    // oči
    [-0.18, 0.18].forEach((ex) => head.add(box(0.12, 0.16, 0.05, 0x111827, ex, 0.05, 0.41, false)));
    if (hat) {
      head.add(box(0.92, 0.3, 0.88, hat, 0, 0.5, 0));
      head.add(box(0.92, 0.08, 0.5, hat, 0, 0.38, 0.6));
    } else {
      head.add(box(0.9, 0.25, 0.85, hair, 0, 0.5, -0.02));
    }
    const limb = (w, h, d, color, x, y) => {
      const pivot = new THREE.Group(); pivot.position.set(x, y, 0);
      const m = box(w, h, d, color, 0, -h / 2, 0); pivot.add(m); body.add(pivot);
      return pivot;
    };
    const armL = limb(0.32, 1.1, 0.35, shirt, -0.72, 2.6);
    const armR = limb(0.32, 1.1, 0.35, shirt, 0.72, 2.6);
    armL.children[0].add(box(0.3, 0.25, 0.33, skin, 0, -0.6, 0));
    armR.children[0].add(box(0.3, 0.25, 0.33, skin, 0, -0.6, 0));
    const legL = limb(0.42, 1.45, 0.45, pants, -0.27, 1.45);
    const legR = limb(0.42, 1.45, 0.45, pants, 0.27, 1.45);
    legL.children[0].add(box(0.44, 0.22, 0.6, 0x111827, 0, -0.68, 0.08));
    legR.children[0].add(box(0.44, 0.22, 0.6, 0x111827, 0, -0.68, 0.08));
    scene.add(root);
    return { root, body, head, armL, armR, legL, legR, phase: 0 };
  }
  function animateChar(ch, speed, dt, airborne) {
    if (airborne) {
      ch.armL.rotation.x = ch.armR.rotation.x = -2.6;
      ch.legL.rotation.x = 0.4; ch.legR.rotation.x = -0.3;
      return;
    }
    if (speed > 0.2) {
      ch.phase += dt * speed * 1.4;
      const s = Math.sin(ch.phase) * Math.min(1, speed / 8) * 0.9;
      ch.armL.rotation.x = s; ch.armR.rotation.x = -s;
      ch.legL.rotation.x = -s; ch.legR.rotation.x = s;
      ch.body.position.y = Math.abs(Math.cos(ch.phase)) * 0.12;
    } else {
      ch.phase += dt * 2;
      const k = 1 - Math.min(1, dt * 10);
      ["armL", "armR", "legL", "legR"].forEach((p) => (ch[p].rotation.x *= k));
      ch.armL.rotation.z = -0.05 - Math.sin(ch.phase) * 0.03; ch.armR.rotation.z = 0.05 + Math.sin(ch.phase) * 0.03;
      ch.body.position.y = Math.sin(ch.phase) * 0.03;
    }
  }

  /* ---------- hlavní postava: modrá batikovaná mikina, tmavé tepláky, batoh ---------- */
  const tieDye = (() => {
    const c = document.createElement("canvas"); c.width = c.height = 128;
    const g = c.getContext("2d");
    g.fillStyle = "#1d6fb8"; g.fillRect(0, 0, 128, 128);
    const blobs = ["#0f3f7a", "#2b8fd6", "#5fb4ea", "#13508f"];
    for (let i = 0; i < 40; i++) {
      g.fillStyle = blobs[i % blobs.length]; g.globalAlpha = 0.55;
      g.beginPath(); g.ellipse(Math.random() * 128, Math.random() * 128, 6 + Math.random() * 18, 4 + Math.random() * 10, Math.random() * 3, 0, 7); g.fill();
    }
    // bílé „blesky“ batiky
    g.globalAlpha = 0.9; g.strokeStyle = "#eaf6ff"; g.lineCap = "round";
    for (let i = 0; i < 14; i++) {
      g.lineWidth = 1 + Math.random() * 2.2; g.beginPath();
      let x = Math.random() * 128, y = Math.random() * 128; g.moveTo(x, y);
      for (let k = 0; k < 5; k++) { x += (Math.random() - 0.5) * 34; y += (Math.random() - 0.3) * 26; g.lineTo(x, y); }
      g.stroke();
    }
    const t = new THREE.CanvasTexture(c); t.magFilter = THREE.LinearFilter;
    if (renderer.outputEncoding !== undefined) t.encoding = THREE.sRGBEncoding;
    return toon(0xffffff, { map: t });
  })();
  const player = makeChar({ shirt: tieDye, pants: 0x2d3036, skin: 0xf0c9a8, hair: 0x4a3222 });
  // rozcuchané hnědé vlasy (víc objemu nahoře a vepředu)
  player.head.add(box(0.95, 0.22, 0.6, 0x4a3222, 0.04, 0.62, 0.12));
  player.head.add(box(0.6, 0.16, 0.25, 0x4a3222, -0.12, 0.52, 0.42));
  player.head.add(box(0.94, 0.5, 0.2, 0x4a3222, 0, 0.25, -0.42));
  // kapuce mikiny na zádech + šňůrky
  player.body.add(box(0.9, 0.4, 0.3, tieDye, 0, 2.6, -0.42));
  [-0.15, 0.15].forEach((x) => player.body.add(box(0.05, 0.35, 0.04, 0xeaf6ff, x, 2.35, 0.34, false)));
  // kapsa klokanka
  player.body.add(box(0.7, 0.32, 0.04, tieDye, 0, 1.75, 0.34));
  // tmavý batoh + popruhy
  player.body.add(box(0.85, 0.95, 0.38, 0x1f2329, 0, 2.15, -0.52));
  [-0.32, 0.32].forEach((x) => player.body.add(box(0.12, 1.1, 0.06, 0x1f2329, x, 2.1, 0.34, false)));

  /* ---------- vymyšlené postavy s vlastním vzhledem ---------- */
  function plaidMat() {
    const c = document.createElement("canvas"); c.width = c.height = 64;
    const g = c.getContext("2d"); g.fillStyle = "#e8f0fb"; g.fillRect(0, 0, 64, 64);
    g.globalAlpha = 0.55; g.fillStyle = "#3b6fc4";
    for (let i = 0; i < 64; i += 16) { g.fillRect(i, 0, 6, 64); g.fillRect(0, i, 64, 6); }
    g.globalAlpha = 0.35; g.fillStyle = "#c0392b";
    for (let i = 8; i < 64; i += 16) { g.fillRect(i, 0, 2, 64); g.fillRect(0, i, 64, 2); }
    const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(2, 2);
    t.magFilter = THREE.NearestFilter; t.encoding = THREE.sRGBEncoding;
    return toon(0xffffff, { map: t });
  }
  function glasses(head, color) {
    [-0.2, 0.2].forEach((x) => {
      head.add(box(0.28, 0.05, 0.04, color, x, 0.17, 0.43, false));
      head.add(box(0.28, 0.05, 0.04, color, x, -0.05, 0.43, false));
      head.add(box(0.05, 0.22, 0.04, color, x - 0.13, 0.06, 0.43, false));
      head.add(box(0.05, 0.22, 0.04, color, x + 0.13, 0.06, 0.43, false));
    });
    head.add(box(0.14, 0.04, 0.04, color, 0, 0.12, 0.43, false));
  }
  function decorateNpc(ch, look) {
    const h = ch.head;
    if (look === "prof") {
      // rozčepýřené bílé vlasy do stran a nahoru, knír, kravata, tvídové sako
      const W = 0xf3f4f6;
      h.add(box(1.25, 0.35, 0.95, W, 0, 0.62, -0.05));
      [-1, 1].forEach((sd) => { h.add(box(0.3, 0.55, 0.8, W, sd * 0.6, 0.25, -0.05)); h.add(box(0.22, 0.3, 0.5, W, sd * 0.75, 0.55, -0.1)); });
      h.add(box(0.9, 0.5, 0.25, W, 0, 0.3, -0.5));
      h.add(box(0.45, 0.1, 0.06, 0xbdbdbd, 0, -0.2, 0.43, false));
      glasses(h, 0x2563eb);
      ch.body.add(box(0.36, 0.55, 0.04, 0xffffff, 0, 2.45, 0.34, false));
      ch.body.add(box(0.12, 0.5, 0.05, 0x1f2937, 0, 2.4, 0.36, false));
    } else if (look === "driver") {
      // brýle, šedé strniště, v ruce noviny
      glasses(h, 0x111111);
      h.add(box(0.7, 0.22, 0.06, 0xb8b8b8, 0, -0.3, 0.41, false));
      h.add(box(0.4, 0.08, 0.06, 0xb8b8b8, 0, -0.16, 0.42, false));
      const paper = box(0.08, 0.7, 0.55, 0xf5f5f4, 0.05, -0.75, 0.2);
      paper.add(box(0.09, 0.22, 0.52, 0xdc2626, 0, 0.2, 0, false));
      ch.armR.children[0].add(paper);
      ch.armR.rotation.x = -0.5;
    } else if (look === "collector") {
      // kulich, šedé vousy, brýle, cedule a pytel s plechovkami na recyklaci
      h.add(box(0.92, 0.32, 0.88, 0x4b5563, 0, 0.52, 0));
      h.add(box(0.78, 0.3, 0.1, 0xa3a3a3, 0, -0.28, 0.41, false));
      h.add(box(0.4, 0.08, 0.06, 0xa3a3a3, 0, -0.14, 0.42, false));
      glasses(h, 0x111111);
      const c = document.createElement("canvas"); c.width = 256; c.height = 160;
      const g = c.getContext("2d"); g.fillStyle = "#c8a46e"; g.fillRect(0, 0, 256, 160);
      g.fillStyle = "#2b2b2b"; g.font = "bold 30px Arial"; g.textAlign = "center";
      g.fillText("Sbírám plechovky", 128, 58); g.fillText("a petky ♻", 128, 98); g.font = "22px Arial"; g.fillText("Ptej se na sítě!", 128, 138);
      const t = new THREE.CanvasTexture(c); t.encoding = THREE.sRGBEncoding;
      const sign = new THREE.Mesh(new THREE.PlaneGeometry(1.5, 0.95), new THREE.MeshBasicMaterial({ map: t, side: THREE.DoubleSide }));
      sign.position.set(0, 1.9, 0.62); ch.body.add(sign);
      const bag = box(0.8, 0.9, 0.7, 0x2563eb, -1.1, 0.45, 0.1); ch.root.add(bag);
      for (let i = 0; i < 4; i++) bag.add(box(0.16, 0.26, 0.16, [0xd1d5db, 0xef4444, 0x22c55e, 0xfacc15][i], -0.2 + (i % 2) * 0.4, 0.5, -0.15 + (i >> 1) * 0.3, false));
    }
  }

  // zákazníci (NPC) u každé mise
  MISSIONS.forEach((M) => {
    const look = M.npc.look;
    const shirt = look === "driver" ? plaidMat() : M.npc.shirt;
    const npc = makeChar({ shirt, pants: look === "collector" ? 0x3f3f3a : 0x374151, hair: M.npc.hair, skin: look ? 0xeec4a2 : undefined });
    if (look) decorateNpc(npc, look);
    npc.root.position.set(M.pos.x + 3.5, 0, M.pos.z - 2);
    npc.root.rotation.y = -0.4;
    npc.root.scale.setScalar(0.95);
    M.npcChar = npc;
    // vykřičník
    const ex = new THREE.Group();
    const bar = box(0.35, 1.1, 0.35, 0xfacc15, 0, 0.5, 0, false); const dot = box(0.35, 0.35, 0.35, 0xfacc15, 0, -0.4, 0, false);
    ex.add(bar, dot); ex.position.set(0, 4.6, 0); npc.root.add(ex);
    M.exMark = ex;
    addCollider(npc.root.position.x, npc.root.position.z, 1.2, 1.2);
  });

  /* ---------- cílová značka ---------- */
  const marker = new THREE.Group();
  {
    const ring = new THREE.Mesh(new THREE.TorusGeometry(2.2, 0.18, 8, 40), new THREE.MeshBasicMaterial({ color: 0xfacc15 }));
    ring.rotation.x = Math.PI / 2; ring.position.y = 0.25; marker.add(ring);
    const disc = new THREE.Mesh(new THREE.CircleGeometry(2.2, 40), new THREE.MeshBasicMaterial({ color: 0xfacc15, transparent: true, opacity: 0.25, depthWrite: false }));
    disc.rotation.x = -Math.PI / 2; disc.position.y = 0.2; marker.add(disc);
    const beam = new THREE.Mesh(new THREE.CylinderGeometry(1.4, 1.4, 120, 20, 1, true),
      new THREE.MeshBasicMaterial({ color: 0xfde047, transparent: true, opacity: 0.22, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, fog: false }));
    beam.position.y = 60; marker.add(beam); marker.userData.beam = beam;
    // plovoucí klíč
    const wrench = new THREE.Group();
    wrench.add(box(0.35, 1.6, 0.2, 0xfacc15, 0, 0, 0, false));
    wrench.add(box(0.9, 0.35, 0.2, 0xfacc15, 0, 0.85, 0, false));
    wrench.position.y = 2.6; marker.add(wrench); marker.userData.wrench = wrench;
    scene.add(marker);
  }

  /* =====================================================================
   *  PROVOZ – auta jezdí po silnicích (vpravo), odbočují na křižovatkách
   * ===================================================================== */
  const ROADS = [-120, -60, 0, 60, 120];
  const LANE = 2.0;
  const traffic = [];
  const neighbors = (i, j) => [[i + 1, j], [i - 1, j], [i, j + 1], [i, j - 1]].filter(([a, b]) => a >= 0 && a < 5 && b >= 0 && b < 5);
  function pickNext(from, to) {
    const opts = neighbors(to[0], to[1]).filter(([a, b]) => !(a === from[0] && b === from[1]));
    // rovně jezdí častěji než odbočuje
    const dx = to[0] - from[0], dz = to[1] - from[1];
    const straight = opts.find(([a, b]) => a - to[0] === dx && b - to[1] === dz);
    if (straight && Math.random() < 0.55) return straight;
    return pick(opts.length ? opts : [from]);
  }
  function spawnTraffic(n) {
    const colors = [0xef4444, 0x3b82f6, 0xf59e0b, 0x10b981, 0xec4899, 0xffffff, 0x8b5cf6, 0x06b6d4, 0xf97316, 0x84cc16];
    for (let k = 0; k < n; k++) {
      const from = [Math.floor(Math.random() * 5), Math.floor(Math.random() * 5)];
      const to = pick(neighbors(from[0], from[1]));
      const m = carMesh(colors[k % colors.length]);
      scene.add(m.g);
      const c = {
        ...m, from, to, next: null, t: rand(0.1, 0.8), speed: 0, max: rand(9, 13.5),
        x: 0, z: 0, rot: 0, ox: 0, oz: 0, blocked: 0, ghost: 0, honked: 0, col: { x1: 0, x2: 0, z1: 0, z2: 0 }
      };
      c.next = pickNext(from, to);
      const p = trafficPoint(c);
      c.x = p.x; c.z = p.z; c.rot = p.rot; c.ox = p.ox; c.oz = p.oz;
      colliders.push(c.col);
      traffic.push(c);
    }
  }
  function trafficPoint(c) {
    const x1 = ROADS[c.from[0]], z1 = ROADS[c.from[1]], x2 = ROADS[c.to[0]], z2 = ROADS[c.to[1]];
    const fx = Math.sign(x2 - x1), fz = Math.sign(z2 - z1);
    return { x: x1 + (x2 - x1) * c.t, z: z1 + (z2 - z1) * c.t, rot: Math.atan2(fx, fz), ox: -fz * LANE, oz: fx * LANE, fx, fz };
  }
  function updateTraffic(dt) {
    for (const c of traffic) {
      const p = trafficPoint(c);
      // co je přede mnou?
      let minAhead = 99, playerAhead = false;
      const check = (x, z, isPlayer) => {
        const dx = x - c.x, dz = z - c.z;
        const along = dx * p.fx + dz * p.fz, lat = Math.abs(dx * p.fz - dz * p.fx);
        if (along > 0.5 && along < 11 && lat < 1.9 && along < minAhead) { minAhead = along; playerAhead = isPlayer; }
      };
      if (c.ghost <= 0) {
        for (const o of traffic) if (o !== c) check(o.x, o.z, false);
        for (const o of cars) check(o.x, o.z, o === G.car);
        if (!G.car && G.mode !== "title") check(G.pos.x, G.pos.z, true);
      } else c.ghost -= dt;
      // zpomal před odbočením
      const turning = c.next && (c.next[0] - c.to[0] !== c.to[0] - c.from[0] || c.next[1] - c.to[1] !== c.to[1] - c.from[1]);
      let target = c.max;
      if (turning && c.t > 0.85) target = 5.5;
      if (minAhead < 11) target = Math.min(target, minAhead < 5.5 ? 0 : c.max * (minAhead - 5.5) / 5.5);
      c.speed += Math.max(-22 * dt, Math.min(7 * dt, target - c.speed));
      if (c.speed < 0) c.speed = 0;
      // zablokovaný → troubí, nakonec projede (aby se provoz nezasekl)
      if (target === 0 && c.speed < 0.3) {
        c.blocked += dt;
        if (playerAhead && c.blocked > 1.5 && elapsed - c.honked > 3.5) {
          c.honked = elapsed;
          const d = Math.hypot(G.pos.x - c.x, G.pos.z - c.z);
          sound.horn(0.06 * Math.max(0, 1 - d / 45), 1.1);
        }
        if (!playerAhead && c.blocked > 5) { c.ghost = 2; c.blocked = 0; }
      } else c.blocked = 0;

      c.t += (c.speed * dt) / 60;
      if (c.t >= 1) {
        c.t -= 1;
        const nf = c.to; c.to = c.next; c.from = nf;
        c.next = pickNext(c.from, c.to);
      }
      const q = trafficPoint(c);
      c.ox += (q.ox - c.ox) * Math.min(1, dt * 3);
      c.oz += (q.oz - c.oz) * Math.min(1, dt * 3);
      c.x = q.x + c.ox; c.z = q.z + c.oz;
      let dr = q.rot - c.rot;
      while (dr > Math.PI) dr -= Math.PI * 2;
      while (dr < -Math.PI) dr += Math.PI * 2;
      c.rot += dr * Math.min(1, dt * 5);
      c.g.position.set(c.x, 0, c.z);
      c.g.rotation.y = c.rot;
      c.wheels.forEach((w, i) => { w.rotation.x += (c.speed * dt) / 0.45; if (i < 2) w.rotation.y = Math.max(-0.5, Math.min(0.5, dr)); });
      Object.assign(c.col, carBounds(c.x, c.z, c.rot));
    }
  }

  /* =====================================================================
   *  CHODCI – chodí kolem bloků a říkají zajímavosti o topologiích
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
    "Hybridní topologie je kombinace dvou a více topologií."
  ];
  const peds = [];
  const PED_H = 22.4;
  function pedPoint(p) {
    const L = PED_H * 2, per = L * 4;
    p.s = ((p.s % per) + per) % per;
    const side = Math.floor(p.s / L), u = (p.s % L) - PED_H;
    const [cx, cz] = p.block;
    switch (side) {
      case 0: return [cx + u, cz - PED_H, Math.PI / 2];
      case 1: return [cx + PED_H, cz + u, 0];
      case 2: return [cx - u, cz + PED_H, -Math.PI / 2];
      default: return [cx - PED_H, cz - u, Math.PI];
    }
  }
  function spawnPeds(n) {
    const shirts = [0xef4444, 0x22c55e, 0xeab308, 0x8b5cf6, 0x06b6d4, 0xf97316, 0xec4899, 0x14b8a6, 0xffffff, 0x1f2937];
    const hairs = [0x3f2a1d, 0x111827, 0xfacc15, 0x9ca3af, 0xb45309, 0x7c2d12];
    const skins = [0xf2c9a0, 0xe0ac7e, 0xc68642, 0x8d5524, 0xfce3c7];
    for (let k = 0; k < n; k++) {
      const ch = makeChar({ shirt: pick(shirts), pants: pick([0x1e3a8a, 0x374151, 0x78350f, 0x111827, 0x065f46]), hair: pick(hairs), skin: pick(skins), hat: Math.random() < 0.2 ? pick(shirts) : null });
      ch.root.scale.setScalar(rand(0.85, 0.97));
      const p = { ch, block: [pick(blockCenters), pick(blockCenters)], s: rand(0, PED_H * 8), dir: Math.random() < 0.5 ? 1 : -1,
        speed: rand(1.3, 2.1), idle: 0, nextIdle: rand(6, 20), line: pick(PED_LINES), vy: 0, y: 0, scared: 0, saidAt: -99 };
      peds.push(p);
    }
  }
  function updatePeds(dt) {
    for (const p of peds) {
      const [x, z, heading] = pedPoint(p);
      const dpx = G.pos.x - x, dpz = G.pos.z - z, dPlayer = Math.hypot(dpx, dpz);
      // auto hráče jede moc blízko → uskočí a zakřičí
      if (G.car && dPlayer < 2.6 && Math.abs(G.car.speed) > 3 && p.y <= 0) {
        p.vy = 7; p.scared = 2.5; G.car.speed *= 0.5; p.line = "Hej! Dívej se na cestu!"; p.saidAt = elapsed; sound.hey();
      }
      p.vy -= GRAVITY * dt; p.y = Math.max(0, p.y + p.vy * dt); if (p.y === 0) p.vy = 0;
      let moving = true;
      if (p.idle > 0) { p.idle -= dt; moving = false; }
      else if ((p.nextIdle -= dt) <= 0) { p.idle = rand(1.5, 4); p.nextIdle = rand(8, 22); }
      // hráč pěšky stojí v cestě nebo si povídáme → počkej
      if (!G.car && dPlayer < 3.2 && G.mode === "free") moving = false;
      const sp = p.scared > 0 ? p.speed * 2.6 : p.speed;
      if (p.scared > 0) { p.scared -= dt; moving = true; }
      if (moving) p.s += p.dir * sp * dt;
      const [nx, nz] = pedPoint(p);
      p.ch.root.position.set(nx, p.y, nz);
      let face = heading + (p.dir < 0 ? Math.PI : 0);
      if (!moving && dPlayer < 6) face = Math.atan2(dpx, dpz);  // otočí se k hráči
      let d = face - p.ch.root.rotation.y;
      while (d > Math.PI) d -= Math.PI * 2;
      while (d < -Math.PI) d += Math.PI * 2;
      p.ch.root.rotation.y += d * Math.min(1, dt * 8);
      animateChar(p.ch, moving ? sp * 2.2 : 0, dt, p.y > 0.05);
    }
  }
  // bublina s řečí nejbližšího chodce
  const pedBubble = document.createElement("div");
  pedBubble.className = "ped-bubble"; pedBubble.hidden = true;
  document.getElementById("hud").appendChild(pedBubble);
  let bubblePed = null;
  const projV = new THREE.Vector3();
  function updatePedBubble() {
    let best = null, bd = 5;
    if (G.mode === "free") for (const p of peds) {
      const d = Math.hypot(p.ch.root.position.x - G.pos.x, p.ch.root.position.z - G.pos.z);
      if (d < bd && (!G.car || elapsed - p.saidAt < 2.5)) { bd = d; best = p; }
    }
    if (best !== bubblePed) {
      if (best && best !== bubblePed && elapsed - best.saidAt > 2.5) best.line = pick(PED_LINES.concat(["Dobrý den, pane techniku!", "Hezký den!"]));
      bubblePed = best;
      if (best) { pedBubble.textContent = best.line; best.saidAt = Math.max(best.saidAt, elapsed - 2.4); }
    }
    if (!best) { pedBubble.hidden = true; return; }
    if (pedBubble.textContent !== best.line) pedBubble.textContent = best.line;
    projV.copy(best.ch.root.position); projV.y += 4.3;
    projV.project(camera);
    if (projV.z > 1) { pedBubble.hidden = true; return; }
    pedBubble.hidden = false;
    pedBubble.style.left = `${(projV.x * 0.5 + 0.5) * window.innerWidth}px`;
    pedBubble.style.top = `${(-projV.y * 0.5 + 0.5) * window.innerHeight}px`;
  }

  /* ---------- manuály (sběratelské předměty) ---------- */
  const pickups = [];
  const pickupSpots = [[0, 30], [-60, -90], [60, 60], [-120, 60], [120, -90], [0, -120], [-30, 60], [120, 30], [-90, -60], [60, -60]];
  function spawnPickups() {
    pickups.forEach((p) => scene.remove(p.mesh));
    pickups.length = 0;
    pickupSpots.forEach(([x, z]) => {
      const g = new THREE.Group();
      g.add(box(1.1, 1.4, 0.35, 0x2563eb, 0, 0, 0, false));
      g.add(box(1.0, 1.3, 0.37, 0xffffff, 0.06, 0, 0, false));
      g.add(box(0.15, 1.4, 0.4, 0x1e3a8a, -0.5, 0, 0, false));
      const glow = new THREE.Mesh(new THREE.SphereGeometry(1.2, 12, 8), new THREE.MeshBasicMaterial({ color: 0x60a5fa, transparent: true, opacity: 0.2, depthWrite: false }));
      g.add(glow);
      g.position.set(x, 1.6, z); scene.add(g);
      pickups.push({ mesh: g, x, z, taken: false });
    });
  }

  spawnTraffic(IS_TOUCH ? 12 : 16);
  spawnPeds(IS_TOUCH ? 18 : 26);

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
  let yaw = Math.PI, pitch = 0.32, camDist = 8;
  let dragging = false, lastMouse = -10;

  const isLocked = () => document.pointerLockElement === canvas;

  window.addEventListener("keydown", (e) => {
    keys.add(e.code);
    if (e.code === "KeyM" && !e.repeat) { audio.cycle(); return; }
    if (e.code === "KeyR" && !e.repeat && radio.on && G.mode !== "repair") { radio.next(); return; }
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
  canvas.addEventListener("wheel", (e) => { camDist = Math.min(14, Math.max(4, camDist + Math.sign(e.deltaY) * 0.8)); }, { passive: true });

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
    G.pos.set(7, 0, 8); G.vel.set(0, 0, 0);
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
    G.pos.set(np.x + (dx / d) * 2.6, 0, np.z + (dz / d) * 2.6);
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
      if (e.code === "Space" || e.code === "Enter") { e.preventDefault(); nextShot(); }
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
    return dx * dx + dz * dz < 3.2 * 3.2;
  }

  /* =====================================================================
   *  FYZIKA A KAMERA
   * ===================================================================== */
  const R = 0.55; // poloměr hráče
  function collide(axis) {
    for (const c of colliders) {
      if (G.pos.x + R > c.x1 && G.pos.x - R < c.x2 && G.pos.z + R > c.z1 && G.pos.z - R < c.z2) {
        if (axis === "x") G.pos.x = G.vel.x > 0 ? c.x1 - R : c.x2 + R;
        else G.pos.z = G.vel.z > 0 ? c.z1 - R : c.z2 + R;
      }
    }
  }

  /* ---------- řízení auta ---------- */
  function nearestCar() {
    if (!G.onGround) return null;
    let best = null, bd = 3.8;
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
    if (Math.abs(c.speed) > 5) { toast("Nejdřív zpomal!"); return; }
    c.speed = 0;
    // vystup vlevo, vpravo, vpředu nebo vzadu – kde je volno
    const fx = Math.sin(c.rot), fz = Math.cos(c.rot);
    const spots = [[fz * 2.2, -fx * 2.2], [-fz * 2.2, fx * 2.2], [fx * 3.4, fz * 3.4], [-fx * 3.4, -fz * 3.4]];
    let spot = null;
    for (const [ox, oz] of spots) {
      const x = c.x + ox, z = c.z + oz;
      const b = { x1: x - R, x2: x + R, z1: z - R, z2: z + R };
      if (!colliders.some((k) => overlaps(k, b))) { spot = [x, z]; break; }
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
      engine.o.frequency.setTargetAtTime(45 + Math.abs(speed) * 4.5, sound.ctx.currentTime, 0.1);
    } catch { /* bez zvuku */ }
  }
  function stopEngine() {
    if (!engine) return;
    try { engine.g.gain.setTargetAtTime(0, sound.ctx.currentTime, 0.05); engine.o.stop(sound.ctx.currentTime + 0.3); } catch { /* nic */ }
    engine = null;
  }

  const CAR_MAX = 26, CAR_REV = 9, CAR_ACC = 13, CAR_BRAKE = 32, CAR_DRAG = 5;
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
    c.rot += c.steer * 1.9 * dt * Math.sign(c.speed) * Math.min(1, Math.abs(c.speed) / 5);
    c.x += Math.sin(c.rot) * c.speed * dt;
    c.z += Math.cos(c.rot) * c.speed * dt;
    const nb = carBounds(c.x, c.z, c.rot);
    const hit = colliders.some((k) => k !== c.col && overlaps(k, nb));
    if (hit) {
      c.x = oldX; c.z = oldZ; c.rot = oldRot;
      if (Math.abs(c.speed) > 6) { sound.beep(90, .2, "sawtooth", 0, .07); toast("💥 Bum! Opatrně, ať nemusíš opravovat i auto."); }
      c.speed *= -0.25;
    } else {
      Object.assign(c.col, nb);
    }
    c.g.position.set(c.x, 0, c.z);
    c.g.rotation.y = c.rot;
    c.wheels.forEach((w, i) => {
      w.rotation.x += (c.speed * dt) / 0.45;
      if (i < 2) w.rotation.y = c.steer * 0.45;
    });
    c.body.rotation.z = -c.steer * Math.min(1, Math.abs(c.speed) / CAR_MAX) * 0.06;
    c.body.position.y = Math.sin(elapsed * 30) * 0.015 * Math.min(1, Math.abs(c.speed) / 3);

    G.pos.set(c.x, 0, c.z);
    G.facing = c.rot;
    player.root.position.set(c.x, 0, c.z);
    $("speedo-val").textContent = Math.round(Math.abs(c.speed) * 3.6);
    updateEngine(true, c.speed);
    // kamera se sama srovná za auto, pokud nehýbeš myší
    if (elapsed - lastMouse > 1.2 && Math.abs(c.speed) > 1) {
      const target = c.rot + (c.speed >= 0 ? Math.PI : 0);
      let d = target - yaw;
      while (d > Math.PI) d -= Math.PI * 2;
      while (d < -Math.PI) d += Math.PI * 2;
      yaw += d * Math.min(1, dt * 2.5);
      pitch += (0.3 - pitch) * Math.min(1, dt * 2);
    }
  }

  const ray = new THREE.Raycaster();
  const tmpV = new THREE.Vector3(), headPos = new THREE.Vector3();

  function updatePlayer(dt) {
    let fwd = (keys.has("KeyW") || keys.has("ArrowUp") ? 1 : 0) - (keys.has("KeyS") || keys.has("ArrowDown") ? 1 : 0) - touch.my;
    let side = (keys.has("KeyD") || keys.has("ArrowRight") ? 1 : 0) - (keys.has("KeyA") || keys.has("ArrowLeft") ? 1 : 0) + touch.mx;
    const mag = Math.hypot(fwd, side);
    if (mag > 1) { fwd /= mag; side /= mag; }
    // na dotyku: joystick vytlačený na doraz = sprint
    const sprint = keys.has("ShiftLeft") || keys.has("ShiftRight") || Math.hypot(touch.mx, touch.my) > 0.92;
    const speed = sprint ? SPRINT : WALK;

    // směr podle kamery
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

    G.pos.x += G.vel.x * dt; collide("x");
    G.pos.z += G.vel.z * dt; collide("z");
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
    headPos.set(G.pos.x, G.pos.y + (G.car ? 2.6 : 2.9), G.pos.z);
    const off = tmpV.set(Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch), Math.cos(yaw) * Math.cos(pitch));
    const want = G.car ? camDist + 5 : camDist;
    let dist = want;
    ray.set(headPos, off); ray.far = want;
    const hit = ray.intersectObjects(camBlockers, false)[0];
    if (hit) dist = Math.max(1.5, hit.distance - 0.4);
    const target = headPos.clone().addScaledVector(off, dist);
    // posun přes rameno
    target.x += Math.cos(yaw) * 0.9; target.z -= Math.sin(yaw) * 0.9;
    if (target.y < 0.5) target.y = 0.5;
    camera.position.lerp(target, Math.min(1, dt * 14));
    const look = headPos.clone(); look.x += Math.cos(yaw) * 0.9; look.z -= Math.sin(yaw) * 0.9;
    camera.lookAt(look);

    sun.position.set(G.pos.x + 40, 80, G.pos.z + 25);
    sun.target.position.set(G.pos.x, 0, G.pos.z);
  }

  /* =====================================================================
   *  MINIMAPA
   * ===================================================================== */
  const mm = $("minimap"), mctx = mm.getContext("2d");
  const MM = mm.width, MM_SCALE = 1.25; // px na metr (mapa kolem hráče)
  const staticMap = document.createElement("canvas");
  {
    const S = 2; staticMap.width = staticMap.height = (WORLD * 2 + 20) * S;
    const g = staticMap.getContext("2d");
    const tx = (v) => (v + WORLD + 10) * S;
    g.fillStyle = "#5fae47"; g.fillRect(0, 0, staticMap.width, staticMap.height);
    g.fillStyle = "#cfcfcf";
    blockCenters.forEach((cx) => blockCenters.forEach((cz) => g.fillRect(tx(cx - 24), tx(cz - 24), 48 * S, 48 * S)));
    g.fillStyle = "#374151";
    [-120, -60, 0, 60, 120].forEach((p) => {
      g.fillRect(tx(-WORLD), tx(p - 5), WORLD * 2 * S, 10 * S);
      g.fillRect(tx(p - 5), tx(-WORLD), 10 * S, WORLD * 2 * S);
    });
    mapRects.forEach((r) => { g.fillStyle = r.c; g.fillRect(tx(r.x - r.w / 2), tx(r.z - r.d / 2), r.w * S, r.d * S); });
    staticMap.userData = { S, tx };
  }
  function drawMinimap() {
    const { S, tx } = staticMap.userData;
    const k = MM_SCALE / S;
    mctx.save();
    mctx.clearRect(0, 0, MM, MM);
    mctx.beginPath(); mctx.arc(MM / 2, MM / 2, MM / 2, 0, Math.PI * 2); mctx.clip();
    mctx.translate(MM / 2, MM / 2);
    mctx.rotate(yaw);                     // mapa se otáčí s kamerou (směr pohledu = nahoru)
    mctx.scale(k, k);
    mctx.translate(-tx(G.pos.x), -tx(G.pos.z));
    mctx.drawImage(staticMap, 0, 0);
    // manuály
    pickups.forEach((p) => {
      if (p.taken) return;
      mctx.fillStyle = "#60a5fa"; mctx.beginPath(); mctx.arc(tx(p.x), tx(p.z), 5 * S / MM_SCALE, 0, Math.PI * 2); mctx.fill();
    });
    mctx.restore();

    // cíl (i když je mimo dosah – na okraji)
    if (marker.visible) {
      let dx = (marker.position.x - G.pos.x) * MM_SCALE, dz = (marker.position.z - G.pos.z) * MM_SCALE;
      // stejná rotace jako u mapy
      let px = dx * Math.cos(yaw) - dz * Math.sin(yaw), pz = dx * Math.sin(yaw) + dz * Math.cos(yaw);
      const r = Math.hypot(px, pz), maxR = MM / 2 - 12;
      if (r > maxR) { px *= maxR / r; pz *= maxR / r; }
      mctx.fillStyle = "#facc15"; mctx.strokeStyle = "#000"; mctx.lineWidth = 2;
      mctx.beginPath(); mctx.arc(MM / 2 + px, MM / 2 + pz, 8, 0, Math.PI * 2); mctx.fill(); mctx.stroke();
      mctx.fillStyle = "#000"; mctx.font = "bold 11px sans-serif"; mctx.textAlign = "center"; mctx.textBaseline = "middle";
      mctx.fillText("!", MM / 2 + px, MM / 2 + pz + 1);
    }
    // hráč – šipka
    mctx.save();
    mctx.translate(MM / 2, MM / 2);
    mctx.rotate(-(G.facing - yaw) + Math.PI);
    mctx.fillStyle = "#fff"; mctx.strokeStyle = "#1e3a8a"; mctx.lineWidth = 2;
    mctx.beginPath(); mctx.moveTo(0, -9); mctx.lineTo(7, 7); mctx.lineTo(0, 3); mctx.lineTo(-7, 7); mctx.closePath(); mctx.fill(); mctx.stroke();
    mctx.restore();
    // sever (svět −z) – písmeno S na okraji mapy
    const nr = MM / 2 - 14;
    mctx.fillStyle = "#fff"; mctx.strokeStyle = "#000"; mctx.lineWidth = 3;
    mctx.font = "bold 14px sans-serif"; mctx.textAlign = "center"; mctx.textBaseline = "middle";
    mctx.strokeText("S", MM / 2 + Math.sin(yaw) * nr, MM / 2 - Math.cos(yaw) * nr);
    mctx.fillText("S", MM / 2 + Math.sin(yaw) * nr, MM / 2 - Math.cos(yaw) * nr);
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
      // sběr manuálů
      pickups.forEach((p) => {
        if (p.taken) return;
        if ((G.pos.x - p.x) ** 2 + (G.pos.z - p.z) ** 2 < 2.2 ** 2 && G.pos.y < 3) {
          p.taken = true; scene.remove(p.mesh);
          G.helps++; updateHud(); sound.pickup();
          toast("📘 Sebral(a) jsi manuál! Při opravě odstraní 2 špatné odpovědi.");
        }
      });
      // značka mise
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
    } else {
      $("prompt").hidden = true;
      $("speedo").hidden = true;
      updateEngine(false);
      if (!(G.mode === "dialog" && !D.npc) && G.mode !== "cutscene") animateChar(player, 0, dt, false);
    }

    // provoz a chodci běží pořád (i v menu jako kulisa)
    if (G.mode !== "pause") { updateTraffic(dt); updatePeds(dt); }
    updatePedBubble();
    if (audio.ctx) {
      // hukot nejbližšího auta v provozu
      let nd = 999;
      for (const c of traffic) nd = Math.min(nd, Math.hypot(c.x - G.pos.x, c.z - G.pos.z));
      const near = (G.mode === "free" || G.mode === "dialog") ? Math.max(0, 1 - nd / 35) : 0;
      audio.trafficGain.gain.setTargetAtTime(0.05 * near * near, audio.ctx.currentTime, 0.2);
      audio.setAmbient(G.mode === "free" || G.mode === "dialog" ? 0.9 : G.mode === "title" ? 0.5 : 0.15);
      audio.musicMode = G.mode === "repair" || G.mode === "dialog" || G.mode === "notes" || G.mode === "cutscene" ? "calm" : G.mode === "pause" ? "off" : "full";
      if (G.mode === "free" && Math.random() < dt / 5) sound.bird();
      radio.update();
    }

    // animace prostředí
    pickups.forEach((p, i) => { if (!p.taken) { p.mesh.rotation.y += dt * 2; p.mesh.position.y = 1.6 + Math.sin(elapsed * 2 + i) * 0.3; } });
    marker.userData.wrench.rotation.y += dt * 2.5;
    marker.userData.wrench.position.y = 2.6 + Math.sin(elapsed * 3) * 0.25;
    marker.children[0].scale.setScalar(1 + Math.sin(elapsed * 4) * 0.05);
    {
      // sloup světla zeslábne, když je kamera blízko (aby nezakryl obraz)
      const cd = Math.hypot(camera.position.x - marker.position.x, camera.position.z - marker.position.z);
      marker.userData.beam.material.opacity = 0.22 * Math.min(1, Math.max(0, (cd - 4) / 14));
    }
    MISSIONS.forEach((M) => {
      if (!M.npcChar || G.mode === "cutscene") return;
      animateChar(M.npcChar, 0, dt, false);
      M.exMark.rotation.y += dt * 2;
      M.exMark.position.y = 4.6 + Math.sin(elapsed * 3) * 0.15;
      // zákazník se dívá na hráče, když je blízko
      const dx = G.pos.x - M.npcChar.root.position.x, dz = G.pos.z - M.npcChar.root.position.z;
      if (dx * dx + dz * dz < 200) M.npcChar.root.rotation.y = Math.atan2(dx, dz);
    });
    clouds.forEach((c) => { c.position.x += dt * 2; if (c.position.x > 280) c.position.x = -280; });

    if (G.mode === "dialog") {
      const p = G.pos;
      let cx, cy, cz, lx, ly, lz;
      if (D.npc) {
        const n = D.npc.root.position;
        const mx = (p.x + n.x) / 2, mz = (p.z + n.z) / 2;
        const ax = n.x - p.x, az = n.z - p.z, al = Math.hypot(ax, az) || 1;
        // kamera z boku, mírně natočená na toho, kdo mluví
        const sx = -az / al, sz = ax / al;
        const bias = D.speaker === "ty" ? -0.9 : 0.9;
        cx = mx + sx * 6.5 + (ax / al) * bias * -1.5; cz = mz + sz * 6.5 + (az / al) * bias * -1.5; cy = 3.6;
        lx = mx + (ax / al) * bias * 0.6; lz = mz + (az / al) * bias * 0.6; ly = 2.9;
      } else {
        // telefonát – detail na technika
        cx = p.x + Math.sin(G.facing) * 4.5 + Math.cos(G.facing) * 1.5; cz = p.z + Math.cos(G.facing) * 4.5 - Math.sin(G.facing) * 1.5; cy = 3.4;
        lx = p.x; ly = 2.9; lz = p.z;
        player.armR.rotation.x = -2.4; player.armR.rotation.z = 0.35;
      }
      camera.position.lerp(tmpV.set(cx, cy, cz), Math.min(1, dt * 4));
      camera.lookAt(lx, ly, lz);
    } else if (G.mode === "cutscene") {
      updateCutscene(dt);
    } else if (G.mode === "title") {
      // úvodní průlet kamery
      const a = elapsed * 0.08;
      camera.position.set(Math.cos(a) * 110, 55, Math.sin(a) * 110);
      camera.lookAt(0, 5, 0);
      player.root.position.set(7, 0, 8);
    } else {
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
   *  CUT SCÉNY – 3D „video“ přímo v enginu hry (kamera, herci, titulky)
   * ===================================================================== */
  const CS = { shots: [], i: -1, t: 0, done: null, finish: null, actors: [], props: [], moved: new Set() };
  const ease = (x) => (x <= 0 ? 0 : x >= 1 ? 1 : x * x * (3 - 2 * x));
  const V3 = (x, y, z) => new THREE.Vector3(x, y, z);
  const csLook = new THREE.Vector3();

  function csActor(ch) { CS.actors.push(ch); return ch; }
  function csProp(o) { scene.add(o); CS.props.push(o); return o; }
  function face(ch, x, z) { const p = ch.root.position; ch.root.rotation.y = Math.atan2(x - p.x, z - p.z); }
  function walk(ch, from, to, k, dt) {
    ch.root.position.set(from[0] + (to[0] - from[0]) * k, 0, from[1] + (to[1] - from[1]) * k);
    if (k < 1) { face(ch, to[0], to[1]); animateChar(ch, 5, dt, false); CS.moved.add(ch); }
  }

  function makeViktor() {
    const ch = makeChar({ shirt: 0x1f2937, pants: 0x111827, hair: 0x111111, skin: 0xe8bf9c });
    const hood = new THREE.Group();
    hood.add(box(0.99, 0.28, 0.96, 0x111827, 0, 0.53, -0.03));
    [-1, 1].forEach((s) => hood.add(box(0.12, 0.8, 0.92, 0x111827, s * 0.49, 0.1, -0.05)));
    hood.add(box(0.97, 0.85, 0.14, 0x111827, 0, 0.1, -0.46));
    ch.head.add(hood); ch.hood = hood;
    ch.body.add(box(0.5, 0.08, 0.05, 0xef4444, 0, 2.35, 0.34, false)); // červený proužek na mikině
    const lap = new THREE.Group();
    lap.add(box(0.75, 0.06, 0.5, 0x6b7280, 0, 0, 0));
    const scr = new THREE.Mesh(new THREE.PlaneGeometry(0.7, 0.45), new THREE.MeshBasicMaterial({ color: 0x22d3ee }));
    scr.position.set(0, 0.24, -0.22); scr.rotation.x = -0.3; lap.add(scr);
    lap.position.set(0, 1.85, 0.62); ch.body.add(lap); ch.laptop = lap;
    return csActor(ch);
  }
  function makeMarta() {
    const ch = makeChar({ shirt: 0x7c3aed, pants: 0x1f2937, hair: 0x7c2d12, skin: 0xf2c9a0 });
    ch.head.add(box(0.95, 0.95, 0.22, 0x7c2d12, 0, -0.08, -0.46));
    [-1, 1].forEach((s) => ch.head.add(box(0.12, 0.85, 0.65, 0x7c2d12, s * 0.48, -0.05, -0.15)));
    ch.body.add(box(0.2, 0.2, 0.05, 0xfacc15, 0.3, 2.4, 0.34, false)); // jmenovka
    return csActor(ch);
  }
  function makeScreen(w, h) {
    const c = document.createElement("canvas"); c.width = 512; c.height = 256;
    const t = new THREE.CanvasTexture(c); t.encoding = THREE.sRGBEncoding;
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: t }));
    m.userData = { c, g: c.getContext("2d"), t };
    return m;
  }
  const LOC = () => ({ dc: MISSIONS[4].pos, uni: MISSIONS[5].pos, taxi: MISSIONS[6].pos, sta: MISSIONS[7].pos });
  function drawAlert(scr, mode, blink) {
    const { g, t } = scr.userData;
    if (mode === "log") {
      g.fillStyle = "#020617"; g.fillRect(0, 0, 512, 256);
      g.font = "bold 22px monospace"; g.fillStyle = "#4ade80";
      ["> netcore-core: AUDIT LOG", "> login: v.zamek   [OK ?!]", "> route: UNI → TAXI → NÁDRAŽÍ", "> odpojeno uzlů: 37", "> zpráva: „Jeden bod selhání", ">  a všechno padne. –V.Z.“"]
        .forEach((l, i) => { g.fillStyle = i === 1 && blink ? "#f87171" : "#4ade80"; g.fillText(l, 18, 40 + i * 36); });
    } else {
      g.fillStyle = blink ? "#7f1d1d" : "#450a0a"; g.fillRect(0, 0, 512, 256);
      g.fillStyle = "#fecaca"; g.font = "bold 30px Arial"; g.fillText("⚠ NEZNÁMÉ PŘIPOJENÍ × 3", 18, 42);
      // mini mapa města
      const L = LOC(), mx = (x) => 300 + x * 0.62, mz = (z) => 150 + z * 0.55;
      g.strokeStyle = "#fca5a5"; g.lineWidth = 3;
      [-120, -60, 0, 60, 120].forEach((r) => { g.beginPath(); g.moveTo(mx(-150), mz(r)); g.lineTo(mx(150), mz(r)); g.stroke(); g.beginPath(); g.moveTo(mx(r), mz(-150)); g.lineTo(mx(r), mz(150)); g.stroke(); });
      [["UNI", L.uni], ["TAXI", L.taxi], ["NÁDRAŽÍ", L.sta]].forEach(([n, p]) => {
        g.fillStyle = blink ? "#ef4444" : "#fde047"; g.beginPath(); g.arc(mx(p.x), mz(p.z), blink ? 11 : 8, 0, 7); g.fill();
        g.fillStyle = "#fff"; g.font = "bold 16px Arial"; g.fillText(n, n === "NÁDRAŽÍ" ? mx(p.x) - 92 : mx(p.x) + 12, mz(p.z) + 5);
      });
      g.fillStyle = "#fff"; g.font = "16px Arial"; g.fillText("páteř NetCore: přetížena", 18, 236);
    }
    t.needsUpdate = true;
  }
  function redBeam(x, z) {
    const b = new THREE.Mesh(new THREE.CylinderGeometry(4, 4, 160, 16, 1, true),
      new THREE.MeshBasicMaterial({ color: 0xff1f1f, transparent: true, opacity: 0.55, depthWrite: false, side: THREE.DoubleSide, fog: false }));
    b.position.set(x, 80, z); b.visible = false; return csProp(b);
  }
  function sparks(x, y, z) {
    const g = new THREE.Group(); g.position.set(x, y, z);
    for (let i = 0; i < 26; i++) {
      const s = box(0.1, 0.1, 0.1, new THREE.MeshBasicMaterial({ color: i % 3 ? 0xfde047 : 0xffffff }), 0, 0, 0, false);
      s.userData.v = V3((Math.random() - 0.5) * 6, Math.random() * 6 + 2, (Math.random() - 0.5) * 6); g.add(s);
    }
    g.userData.update = (dt) => g.children.forEach((s) => { s.userData.v.y -= 14 * dt; s.position.addScaledVector(s.userData.v, dt); if (s.position.y < -y) s.visible = false; });
    return csProp(g);
  }
  function siren(t, dt, every = 0.75) {
    if (Math.floor(t / every) !== Math.floor((t - dt) / every)) sound.beep(Math.floor(t / every) % 2 ? 660 : 880, 0.35, "sawtooth", 0, 0.025);
  }

  /* ---------- odjezdové tabule na nádraží (svítí až po finále) ---------- */
  const boards = [];
  {
    const S = MISSIONS[7].pos;
    [S.x - 9.5, S.x + 9.5].forEach((bx, i) => {
      const scr = makeScreen(5.2, 2.4);
      scr.position.set(bx, 4.4, S.z - 4.3); scene.add(scr);
      scene.add(box(5.6, 2.8, 0.3, 0x1f2937, bx, 4.4, S.z - 4.5));
      scene.add(box(0.25, 3.2, 0.25, 0x4b5563, bx - 2, 1.5, S.z - 4.5)); scene.add(box(0.25, 3.2, 0.25, 0x4b5563, bx + 2, 1.5, S.z - 4.5));
      addCollider(bx, S.z - 4.5, 5.6, 0.6);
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

  /* ---------- scénáře ---------- */
  const CUTSCENES = {
    // po 5. misi: alarm v datacentru + flashback (proč a kde to celé vzniklo)
    alarm() {
      const L = LOC(), D = L.dc, petr = MISSIONS[4].npcChar;
      const petrSave = { p: petr.root.position.clone(), r: petr.root.rotation.y };
      const P = [D.x - 2, D.z], PE = [D.x + 2.2, D.z - 0.5];            // technik a Petr před vchodem
      const screen = csProp(makeScreen(12, 6)); screen.position.set(D.x, 12.5, D.z - 5.7);
      const lights = [];
      [[-14, -6], [14, -6], [-14, -32], [14, -32]].forEach(([ox, oz]) => {
        const l = csProp(box(1.4, 1.4, 1.4, new THREE.MeshBasicMaterial({ color: 0xff2020 }), D.x + ox, 31, D.z + oz, false)); lights.push(l);
      });
      const beams = [redBeam(L.uni.x, L.uni.z - 12), redBeam(L.taxi.x, L.taxi.z - 12), redBeam(L.sta.x, L.sta.z - 12)];
      const vik = makeViktor(); vik.root.visible = false; vik.laptop.visible = false; vik.hood.visible = false;
      const rack = csProp(box(1.6, 1.9, 0.9, 0x6b7280, D.x - 6, 0.95, D.z - 4.6)); rack.visible = false;
      const coax = csProp(box(0.12, 0.12, 6, 0x111111, D.x - 6, 0.1, D.z - 1.2)); coax.visible = false;
      const crate = box(0.8, 0.6, 0.6, 0xb45309, 0, 1.9, 0.6); vik.body.add(crate); crate.visible = false;
      let sp = null;
      const blinkLights = (t) => lights.forEach((l) => (l.visible = Math.floor(t * 3) % 2 === 0));
      const placeDuo = () => {
        player.root.visible = true; player.root.position.set(P[0], 0, P[1]); face(player, D.x, D.z - 10);
        petr.root.position.set(PE[0], 0, PE[1]); face(petr, P[0], P[1]);
      };
      return {
        finish() {
          petr.root.position.copy(petrSave.p); petr.root.rotation.y = petrSave.r; petr.body.position.y = 0;
          player.root.visible = true; player.armR.rotation.set(0, 0, 0);
          G.pos.set(D.x, 0, D.z + 3); G.vel.set(0, 0, 0); G.facing = 0; yaw = Math.PI; pitch = 0.3;
        },
        shots: [
          { dur: 4.5, alarm: true, title: "NETCORE · O PĚT MINUT POZDĚJI",
            cam: [V3(D.x + 22, 2.5, D.z + 24), V3(D.x + 16, 9, D.z + 18), V3(D.x, 14, D.z - 12), V3(D.x, 19, D.z - 12)],
            start() { placeDuo(); }, update(t, dt) { blinkLights(t); siren(t, dt); } },
          { dur: 5, alarm: true, sub: ["petr", "Co to…? Celá páteř hlásí <b>neznámé připojení</b>!"],
            cam: [V3(D.x - 5, 3.2, D.z + 7), V3(D.x - 4, 3, D.z + 5.5), V3(D.x, 2.6, D.z - 1.5)],
            start() { drawAlert(screen, "alert", true); }, update(t, dt) { siren(t, dt); face(petr, D.x, D.z - 10); } },
          { dur: 5.5, alarm: true, sub: ["petr", "Někdo se nám dostal do sítě. Ze <b>tří míst ve městě</b> najednou!"],
            cam: [V3(D.x, 9, D.z + 9), V3(D.x, 11.5, D.z + 3), V3(D.x, 12.5, D.z - 6)],
            update(t, dt) { drawAlert(screen, "alert", Math.floor(t * 3) % 2 === 0); siren(t, dt); } },
          { dur: 3.6, alarm: true, sub: ["ty", "Ze tří míst? Odkud?"],
            cam: [V3(P[0] + 0.8, 3.3, P[1] - 5), V3(P[0] + 0.5, 3.2, P[1] - 4.4), V3(P[0], 2.7, P[1])],
            start() { face(player, P[0], P[1] - 10); } },
          { dur: 9, sub: ["petr", "Univerzita… taxi dispečink… a hlavní nádraží."],
            cam: [V3(D.x + 20, 75, D.z + 45), V3(40, 170, 150), V3(20, 0, 10), V3(-30, 0, -15)],
            update(t) {
              beams.forEach((b, i) => { const on = t > 1.4 + i * 2; if (on && !b.visible) sound.beep(220 - i * 30, 0.5, "sawtooth", 0, 0.05); b.visible = on; b.material.opacity = 0.5 + Math.sin(t * 6) * 0.15; });
            } },
          { dur: 6, alarm: true, sub: ["petr", "A ten podpis v logu… <b>v.zamek</b>. To snad ne. <b>Viktor Zámek</b>!"],
            cam: [V3(D.x, 12.5, D.z + 1.5), V3(D.x, 12.5, D.z - 0.5), V3(D.x, 12.5, D.z - 6)],
            update(t) { drawAlert(screen, "log", Math.floor(t * 2.5) % 2 === 0); } },
          { dur: 3.4, sub: ["ty", "Kdo je Viktor Zámek?"],
            cam: [V3(P[0] + 2.2, 3.3, P[1] - 3.8), V3(P[0] + 2, 3.2, P[1] - 3.5), V3(P[0], 2.7, P[1])],
            start() { face(player, PE[0], PE[1]); } },
          // ---- FLASHBACK ----
          { dur: 3.2, flashback: true, title: "O DVA ROKY DŘÍV…",
            cam: [V3(D.x + 12, 6, D.z + 16), V3(D.x + 10, 5, D.z + 14), V3(D.x - 2, 3, D.z - 3)],
            start() {
              player.root.visible = false; lights.forEach((l) => (l.visible = false)); beams.forEach((b) => (b.visible = false));
              rack.visible = coax.visible = true; vik.root.visible = true;
              vik.root.position.set(D.x - 6, 0, D.z - 3.4); vik.root.rotation.y = Math.PI; vik.body.position.y = -0.55;
              petr.root.position.set(D.x + 5, 0, D.z + 1); face(petr, D.x - 6, D.z - 3.4);
              drawAlert(screen, "log", false); screen.visible = false;
            } },
          { dur: 6.5, flashback: true, sub: ["petr", "Viktor u nás dělal technika. Šikovnej, ale tvrdohlavej. Všechno zapojoval <b>sběrnicí</b>, prý je to <b>levný</b>."],
            cam: [V3(D.x - 10, 2.4, D.z + 1), V3(D.x - 9, 2.1, D.z - 0.5), V3(D.x - 6, 1.3, D.z - 4)],
            update(t) { vik.armR.rotation.x = -1.3 + Math.sin(t * 9) * 0.35; vik.armL.rotation.x = -1.1; } },
          { dur: 6.5, flashback: true, sub: ["petr", "Jednou se ten koax přerušil a padlo <b>celé datacentrum</b>. U sběrnice stačí <b>jeden vadný kabel</b>…"],
            cam: [V3(D.x + 3, 4, D.z + 9), V3(D.x + 2, 3.4, D.z + 7), V3(D.x - 3, 2, D.z - 3)],
            update(t, dt) {
              if (t > 1 && !sp) {
                sp = sparks(D.x - 6, 0.3, D.z - 1); flash(); sound.bad(); audio.noiseHit && audio.ctx && audio.noiseHit(audio.ctx.currentTime, 0.4, 0.3, "lowpass", 900, audio.sfx);
                $("world").classList.add("blackout");
              }
              if (sp) sp.userData.update(dt);
              if (t > 2) { vik.body.position.y = 0; vik.armR.rotation.x = vik.armL.rotation.x = 0; face(vik, D.x + 2, D.z + 1); }
              if (t > 2.5) walk(petr, [D.x + 5, D.z + 1], [D.x - 2.5, D.z - 1.5], ease((t - 2.5) / 2), dt);
              if (t > 4.5) { petr.armR.rotation.x = -2 + Math.sin(t * 12) * 0.4; face(petr, vik.root.position.x, vik.root.position.z); }
            },
            end() { petr.armR.rotation.x = 0; } },
          { dur: 7, flashback: true, sub: ["petr", "Vyhodili ho. Na odchodu řekl: „Ještě uvidíte, jak <b>křehká</b> ta vaše síť je.“"],
            cam: [V3(D.x - 12, 2.6, D.z + 3), V3(D.x - 13, 3.2, D.z + 14)],
            look: () => csLook.set(vik.root.position.x, 2.4, vik.root.position.z),
            start() { $("world").classList.remove("blackout"); crate.visible = true; vik.armL.rotation.x = vik.armR.rotation.x = -1.2; },
            update(t, dt) { walk(vik, [D.x - 6, D.z - 2], [D.x - 7, D.z + 15], ease(t / 6.5), dt); vik.armL.rotation.x = vik.armR.rotation.x = -1.2; } },
          // ---- zpět v přítomnosti ----
          { dur: 5.5, alarm: true, sub: ["petr", "Jestli je to on, shodí půl města. Jeho starý profesor z <b>univerzity</b> by mohl vědět, kde je."],
            cam: [V3(D.x - 5, 3.2, D.z + 6.5), V3(D.x - 4.5, 3.1, D.z + 5.5), V3(D.x, 2.6, D.z - 1.5)],
            start() { vik.root.visible = false; rack.visible = coax.visible = false; if (sp) sp.visible = false; screen.visible = true; drawAlert(screen, "alert", true); placeDuo(); face(petr, P[0], P[1]); face(player, PE[0], PE[1]); },
            update(t, dt) { siren(t, dt, 1.2); } },
          { dur: 5.5, sub: ["sefova", "Slyšela jsem to. S tímhle nikdo nepočítal, ber to jako <b>bonusové zakázky</b>. Zaplatím ti je navíc!"],
            cam: [V3(P[0] + 3, 3.4, P[1] + 4), V3(P[0] + 2.5, 3.3, P[1] + 3.6), V3(P[0], 2.7, P[1])],
            start() { face(player, P[0] + 3, P[1] + 3); },
            update() { player.armR.rotation.x = -2.4; player.armR.rotation.z = 0.35; },
            end() { player.armR.rotation.set(0, 0, 0); } },
          { dur: 4, title: "⭐ BONUSOVÉ MISE ODEMČENY",
            cam: [V3(D.x, 6, D.z + 12), V3(D.x - 30, 70, D.z + 60), V3(D.x, 5, D.z), V3(-30, 0, -20)],
            start() { beams.forEach((b) => (b.visible = true)); sound.win(); } }
        ]
      };
    },

    // po 8. misi: tabule svítí, Viktor se ukáže, šéfová přijede
    finale() {
      const S = LOC().sta, ple = MISSIONS[7].npcChar;
      const pleSave = { p: ple.root.position.clone(), r: ple.root.rotation.y };
      const P = [S.x - 1.5, S.z + 1];
      const vik = makeViktor(); vik.root.visible = false;
      const VK = [S.x - 7, S.z + 3.5];
      const marta = makeMarta(); marta.root.visible = false;
      const mcar = carMesh(0x7c3aed); csProp(mcar.g); mcar.g.visible = false;
      const roadZ = S.z + 14; // silnice u nádraží
      return {
        finish() {
          boards.forEach((b) => drawBoard(b, true));
          ple.root.position.copy(pleSave.p); ple.root.rotation.y = pleSave.r; player.root.visible = true;
        },
        shots: [
          { dur: 5, sub: ["plechacek", "Svítí! Dvacet let svítily a zase <b>svítí</b>!"],
            cam: [V3(S.x, 2.6, S.z + 12), V3(S.x, 4, S.z + 7.5), V3(S.x, 4.3, S.z - 4.3)],
            start() { player.root.position.set(P[0], 0, P[1]); face(player, S.x, S.z - 5); ple.root.position.set(S.x + 3, 0, S.z + 0.5); face(ple, S.x, S.z - 5); },
            update(t) { boards.forEach((b, i) => { const on = t > 1 + i * 1.2; if (on && !b.userData.on) { b.userData.on = true; drawBoard(b, true); sound.pickup(); } }); } },
          { dur: 5.5, sub: ["viktor", "Tak ty jsi ten technik, co mi celý den kazí plán."],
            cam: [V3(S.x + 4, 2.8, S.z + 9), V3(S.x + 3, 2.6, S.z + 8)],
            look: () => csLook.set(vik.root.position.x, 2.6, vik.root.position.z),
            start() { vik.root.visible = true; face(player, VK[0], VK[1]); },
            update(t, dt) { walk(vik, [S.x - 16, S.z - 3], VK, ease(t / 4), dt); if (t > 4) face(vik, P[0], P[1]); face(player, vik.root.position.x, vik.root.position.z); } },
          { dur: 4.5, sub: ["ty", "Viktore? Proč tohle děláš? Odpojil jsi půl města!"],
            cam: [V3(P[0] + 2.4, 3.1, P[1] + 2.2), V3(P[0] + 2.1, 3.0, P[1] + 1.9), V3(P[0], 2.9, P[1])] },
          { dur: 7, sub: ["viktor", "Chtěl jsem, aby viděli, že stačí <b>jeden bod selhání</b> a všechno padne. Mně nikdo nevěřil."],
            cam: [V3(VK[0] + 3, 3.1, VK[1] + 1.4), V3(VK[0] + 2.6, 3.0, VK[1] + 1.2), V3(VK[0], 2.9, VK[1])] },
          { dur: 7, sub: ["ty", "Proto se dnes staví <b>hvězda</b> a v páteři <b>mesh</b>, aby vždycky existovala <b>alternativní cesta</b>. Ne sběrnice."],
            cam: [V3(P[0] + 2.4, 3.1, P[1] + 2.2), V3(P[0] + 2.2, 3.0, P[1] + 2), V3(P[0], 2.9, P[1])] },
          { dur: 5.5, sub: ["plechacek", "Kluku, já taky dělal na poště chyby. Ale tabule jsem nikdy nevypínal."],
            cam: [V3(S.x + 2, 3.1, S.z + 4), V3(S.x + 2.2, 3.0, S.z + 3.5), V3(S.x + 3, 2.9, S.z + 0.5)],
            start() { face(ple, VK[0], VK[1]); } },
          { dur: 6.5, sub: ["marta", "Viktore. Kdo umí síť takhle rozbít, umí ji i <b>opravit</b>."],
            cam: [V3(S.x + 4, 4.5, S.z + 27), V3(S.x + 2, 4, S.z + 25), V3(S.x - 4, 1.5, S.z + 9), V3(S.x - 4, 1.5, S.z + 8)],
            start() { mcar.g.visible = true; mcar.g.rotation.y = -Math.PI / 2; },
            update(t, dt) {
              const k = ease(Math.min(1, t / 3.5)); mcar.g.position.set(S.x + 40 - 42 * k, 0, roadZ);
              if (t > 4 && !marta.root.visible) { marta.root.visible = true; sound.beep(520, 0.12, "square", 0, 0.03); }
              if (marta.root.visible) walk(marta, [S.x - 2, roadZ - 2], [S.x - 3, S.z + 4.5], ease((t - 4) / 2.3), dt);
              if (t > 6.3) face(marta, VK[0], VK[1]);
            } },
          { dur: 5.5, sub: ["marta", "Chceš u nás dělat? Pod dohledem. A hlavně <b>žádné sběrnice</b>."],
            cam: [V3(S.x - 1, 3.1, S.z + 7.5), V3(S.x - 1.3, 3.0, S.z + 7), V3(S.x - 3, 2.9, S.z + 4.5)],
            start() { marta.root.position.set(S.x - 3, 0, S.z + 4.5); face(marta, VK[0], VK[1]); } },
          { dur: 5, sub: ["viktor", "…Vážně? Tak jo. Slibuju: jen hvězda a mesh."],
            cam: [V3(VK[0] + 3, 3.1, VK[1] + 1.4), V3(VK[0] + 2.6, 3.0, VK[1] + 1.2), V3(VK[0], 2.9, VK[1])],
            start() { face(vik, S.x - 3, S.z + 4.5); },
            update(t) { if (t > 1.2 && vik.hood.visible) { vik.hood.visible = false; vik.laptop.visible = false; sound.ok(); } } },
          { dur: 6.5, title: "SÍŤ MĚSTA JE ZASE V POŘÁDKU", sub: ["plechacek", "A já jdu sbírat plechovky. ♻️"],
            cam: [V3(S.x, 4, S.z + 12), V3(S.x + 30, 60, S.z + 70), V3(S.x, 4, S.z - 4), V3(S.x, 0, S.z - 10)] }
        ]
      };
    }
  };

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
    duck(false);
  }
  function duck(on) {
    if (!audio.ctx) return;
    audio.music.gain.setTargetAtTime(audio.level === 0 ? (on ? MUSIC_VOL() * 0.27 : MUSIC_VOL()) : 0, audio.ctx.currentTime, 0.15);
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
        src.onended = () => { if (VO.cur === src) { VO.cur = null; duck(false); } };
      } else {
        // záloha (např. stránka otevřená přímo ze souboru): obyčejný <audio>
        if (audio.level === 2) return;
        VO.el = new Audio(voiceSrc(key)); VO.el.play().catch(() => {});
      }
      duck(true);
    });
  }

  function flash() { const f = $("cine-flash"); f.classList.remove("go"); void f.offsetWidth; f.classList.add("go"); }

  function playCutscene(name, done) {
    G.mode = "cutscene"; releasePointer(); keys.clear(); touch.mx = touch.my = 0;
    marker.visible = false; MISSIONS.forEach((M) => (M.exMark.visible = false));
    const sc = CUTSCENES[name]();
    Object.assign(CS, { shots: sc.shots, finish: sc.finish, i: -1, t: 0, done, name });
    // délka záběru se natáhne podle repliky, ať postava stihne domluvit; repliky se načtou dopředu
    sc.shots.forEach((s, i) => { const k = `${name}-${i}`; s.voice = hasVoice(k) ? k : null; if (s.voice) { s.dur = Math.max(s.dur, VOICES[k] + 0.7); loadVoice(k); } });
    setOverlay("screen-cine");
    nextShot();
  }
  function nextShot() {
    const prev = CS.shots[CS.i]; if (prev && prev.end) prev.end();
    CS.i++; CS.t = 0;
    const s = CS.shots[CS.i];
    if (!s) return endCutscene();
    if (s.start) s.start();
    if (s.voice) playVoice(s.voice); else stopVoice();
    const sub = $("cine-sub");
    sub.classList.remove("show");
    if (s.sub) {
      const sp = SPEAKERS[s.sub[0]] || { name: s.sub[0], color: "#fff" };
      sub.querySelector(".cs-name").textContent = sp.name; sub.querySelector(".cs-name").style.color = sp.color;
      sub.querySelector(".cs-text").innerHTML = s.sub[1];
      void sub.offsetWidth; sub.classList.add("show");
    }
    const ti = $("cine-title"); ti.classList.remove("show");
    if (s.title) { ti.textContent = s.title; void ti.offsetWidth; ti.classList.add("show"); }
    $("world").classList.toggle("flashback", !!s.flashback);
    if (!s.flashback) $("world").classList.remove("blackout");
    $("screen-cine").classList.toggle("alarm", !!s.alarm);
    $("screen-cine").classList.toggle("flashback", !!s.flashback);
    if (CS.i > 0 && !!s.flashback !== !!prev?.flashback) flash();
  }
  function updateCutscene(dt) {
    const s = CS.shots[CS.i]; if (!s) return;
    CS.t += dt; CS.moved.clear();
    const k = ease(CS.t / s.dur), c = s.cam;
    if (c) camera.position.lerpVectors(c[0], c[1] || c[0], k);
    if (s.update) s.update(CS.t, dt, k);
    if (s.look) s.look(); else if (c) csLook.lerpVectors(c[2] || c[1], c[3] || c[2] || c[1], k);
    camera.lookAt(csLook);
    for (const a of [...CS.actors, player, MISSIONS[4].npcChar, MISSIONS[7].npcChar]) if (!CS.moved.has(a)) animateChar(a, 0, dt, false);
    if (CS.t >= s.dur) nextShot();
  }
  function endCutscene() {
    if (G.mode !== "cutscene") return;
    stopVoice();
    const s = CS.shots[CS.i]; if (s && s.end) s.end();
    if (CS.finish) CS.finish();
    CS.actors.forEach((a) => scene.remove(a.root)); CS.props.forEach((o) => scene.remove(o));
    CS.actors = []; CS.props = []; CS.shots = []; CS.i = -1;
    $("world").classList.remove("flashback", "blackout");
    $("screen-cine").classList.remove("alarm", "flashback");
    $("cine-sub").classList.remove("show"); $("cine-title").classList.remove("show");
    const d = CS.done; CS.done = null; if (d) d();
  }
  $("screen-cine").addEventListener("click", (e) => { if (e.target.id !== "cine-skip") nextShot(); });
  $("cine-skip").addEventListener("click", (e) => { e.stopPropagation(); endCutscene(); });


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
  $("btn-radio-next").addEventListener("click", (e) => { e.stopPropagation(); radio.next(); });
  $("radio-file").addEventListener("change", (e) => { radio.add(e.target.files); e.target.value = ""; });
  $("btn-radio").hidden = !radio.on;
  $("btn-radio").addEventListener("click", (e) => { e.stopPropagation(); radio.next(); });
  $("screen-pause").addEventListener("click", (e) => { if (e.target.id === "screen-pause") pause(false); });
  $("btn-next").addEventListener("click", proceed);
  $("screen-dialog").addEventListener("click", (e) => { if (e.target.id !== "dlg-skip") dialogNext(); });
  $("dlg-skip").addEventListener("click", (e) => { e.stopPropagation(); endDialog(); });
  $("btn-notes-close").addEventListener("click", closeNotes);
  $("btn-help").addEventListener("click", useHelp);
  $("result-btn").addEventListener("click", () => { const cb = resultCb; resultCb = null; cb && cb(); });

  { const b = store.get(); $("best-score").textContent = b ? `🏆 Tvůj rekord: ${b.score} bodů (${b.rank})` : ""; }

  // test hook (jen pro automatické testy)
  window.__game = { radio, G, player, MISSIONS, playCutscene, CS, boards, beginRepair, startGame, talkToClient, D, traffic, peds, touch };

  resetGame();
  audio.applyLevel();
  tick();
})();
