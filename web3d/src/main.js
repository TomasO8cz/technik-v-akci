// Technik v akci – 3D hra v prohlížeči. Spuštění, herní smyčka a propojení částí.
import * as THREE from 'three';
import WORKER from 'virtual:worker';
import { nactiData, nactiFilm, nactiFilmyKapitol, nactiZapisnik } from './core/data.js';
import { gunzip } from './core/bin.js';
import { dekodujMesto, T_AUTO, T_MOST, T_TUNEL, T_VPRED, T_VZAD } from './core/mesto.js';
import { input, initInput, stisk, gamepad } from './core/input.js';
import { save, uloz } from './core/save.js';
import { kvalita, USPORNE } from './core/vykon.js';
import { Audio2 } from './core/audio.js';
import { World, T } from './world/world.js';
import { Sky } from './world/sky.js';
import { U } from './world/materials.js';
import { Postavy } from './entities/character.js';
import { Auta, firemniDodavka } from './entities/cars.js';
import { Hrac } from './entities/hrac.js';
import { Kamera } from './entities/kamera.js';
import { Mapa } from './ui/mapa.js';
import { Navigace } from './game/navigace.js';
import { Hud, $ } from './ui/hud.js';
import { Menu } from './ui/menu.js';
import { spustUvod } from './ui/uvod.js';
import { Mise } from './game/mise.js';
import { Lide } from './entities/lide.js';
import { MHD } from './entities/mhd.js';
import { Doprava } from './entities/doprava.js';
import { Zastavky } from './world/zastavky.js';
import { Statistiky } from './game/statistiky.js';
import { ObrazovkaStatistik } from './ui/statistiky.js';

const G = {
  save, input,
  systemy: [],              // {update(dt)}
  prekazky: [],             // {vytlac(x,z,r), naraz?, vlastnik}
  zdrojeBodu: [],           // () => [{x,z,barva,nazev,znak}]
  zastavky: [],
  cas: { t: 0, hodina: 12, sekDne: 43200, den: 'vsedni' },
  zamceno: 0,
  pauza: false,
};
window.G = G;

G.body = (vse) => {
  const out = [];
  for (const f of G.zdrojeBodu) for (const b of f(vse)) out.push(b);
  if (!vse && G.nav?.cil) out.push({ x: G.nav.cil.x, z: G.nav.cil.z, barva: '#2f9bff', nazev: G.nav.cil.nazev });
  return out;
};
G.zamkni = (ano) => {
  G.zamceno = Math.max(0, G.zamceno + (ano ? 1 : -1));
  input.zamceno = G.zamceno > 0;
  if (input.zamceno) { input.keys.clear(); input.osa.x = input.osa.y = 0; }
};
G.zavriMapu = () => { if (G.mapa.otevrena) { G.mapa.zavri(); G.zamkni(false); } };
G.otevriMapu = () => { if (!G.mapa.otevrena && !G.zamceno) { G.zamkni(true); G.mapa.otevri(); } };

// obchody kolem bodu (z načtených dlaždic)
G.obchodyVidet = (x, z, r) => {
  const out = [];
  for (const t of G.world.tiles.values()) {
    if (Math.abs((t.tx + 0.5) * T - x) > r + T || Math.abs((t.tz + 0.5) * T - z) > r + T) continue;
    out.push(...t.obchody);
  }
  return out;
};

// místo na chodníku poblíž bodu (mise, start, přesun)
G.naChodniku = (x, z) => {
  const n = G.mesto.nejblizsi(x, z, (h) => !(h.fl & (T_MOST | T_TUNEL)), 300);
  if (!n) return { x, z, yaw: 0 };
  const h = n.h;
  const p = h.pts, k = n.i * 2;
  let dx = p[k + 2] - p[k], dz = p[k + 3] - p[k + 1];
  const L = Math.hypot(dx, dz) || 1; dx /= L; dz /= L;
  if (!(h.fl & T_AUTO) || h.cls >= 7) return { x: n.x, z: n.z, yaw: Math.atan2(dz, dx) };
  // od osy vozovky na tu stranu, kde místo leží
  const strana = (x - n.x) * -dz + (z - n.z) * dx >= 0 ? 1 : -1;
  const sirka = [11, 10, 8.5, 7.5, 6, 5, 3.8][h.cls] ?? 6;
  const o = sirka / 2 + 1.4;
  return { x: n.x - dz * o * strana, z: n.z + dx * o * strana, yaw: Math.atan2(-dx * strana, dz * strana), ulice: { x: n.x, z: n.z, dx, dz, strana, sirka } };
};

// po načtení okolí: bod nesmí být za zdí (domy těsně u silnice)
G.venku = (m) => {
  const u = m.ulice;
  if (!u) return m;
  const o = u.sirka / 2 + 1.4;
  const y = G.world.povrch(u.x, u.z) + 1;
  let nej = null;
  for (const s of [u.strana, -u.strana]) {
    const nx = -u.dz * s, nz = u.dx * s;
    const f = G.world.paprsek(u.x, u.z, y, u.x + nx * (o + 0.7), u.z + nz * (o + 0.7), y);
    const d = f >= 1 ? o : Math.max(0, (o + 0.7) * f - 0.7);
    if (!nej || d > nej.d + 0.5) nej = { d, s, nx, nz };
    if (f >= 1) break;
  }
  return { ...m, x: u.x + nej.nx * nej.d, z: u.z + nej.nz * nej.d, yaw: Math.atan2(-nej.nz, -nej.nx), ulice: { ...u, strana: nej.s } };
};

// postaví hráče pár kroků před daný bod (klienta), čelem k němu; bod sám se neposouvá
G.postavPred = (x, z) => {
  const y = (G.world.teren(x, z) ?? 250) + 1.1;
  const n = G.mesto.nejblizsi(x, z, () => true, 300);
  const zakl = n && n.d > 0.3 ? Math.atan2(n.z - z, n.x - x) : 0;
  for (const d of [5, 3]) for (const o of [0, 0.8, -0.8, 1.6, -1.6, 2.4, -2.4, Math.PI]) {
    const a = zakl + o, sx = x + Math.cos(a) * d, sz = z + Math.sin(a) * d;
    if (G.world.paprsek(x, z, y, sx, sz, y) >= 1) { G.hrac.postav(sx, sz, a + Math.PI); return; }
  }
  G.hrac.postav(x, z, zakl);
};

G.presun = (x, z, nazev, presne = false) => {
  const m = presne ? { x, z, yaw: 0 } : G.naChodniku(x, z);
  if (G.hrac.rezim !== 'pesky') {
    if (G.hrac.rezim === 'auto') { G.hrac.vozidlo.fyz.v = 0; G.hrac.vystupAuto(); }
    else G.mhd?.opustit();
  }
  G.nav.zrus();
  G.cekejNaSvet(m.x, m.z, () => {
    if (presne) G.postavPred(x, z);
    else { const b = G.venku(m); G.hrac.postav(b.x, b.z, b.yaw); }
    G.dodavkaK(G.hrac.x, G.hrac.z);
    if (nazev) G.hud.zprava(nazev, 3);
  });
};

// firemní dodávka zaparkovaná u bodu
G.dodavkaK = (x, z) => {
  const d = G.dodavka;
  if (!d || d.obsazeno) return;
  // raději klidná ulice poblíž než čtyřproudovka
  const smi = (h) => h.fl & T_AUTO && !(h.fl & (T_MOST | T_TUNEL));
  let n = G.mesto.nejblizsi(x, z, (h) => smi(h) && h.cls >= 4, 70);
  if (!n || n.d > 70) n = G.mesto.nejblizsi(x, z, (h) => smi(h) && h.cls >= 2, 500);
  if (!n) return;
  const p = n.h.pts, k = n.i * 2;
  let dx = p[k + 2] - p[k], dz = p[k + 3] - p[k + 1];
  const L = Math.hypot(dx, dz) || 1; dx /= L; dz /= L;
  // vždy po směru jízdy: jednosměrka podle sebe, obousměrná tak, aby auto stálo u hráčova chodníku
  if (n.h.fl & T_VZAD || (!(n.h.fl & T_VPRED) && (z - n.z) * dx - (x - n.x) * dz < 0)) { dx = -dx; dz = -dz; }
  const sirka = [11, 10, 8.5, 7.5, 6, 5, 3.8][n.h.cls] ?? 6;
  const o = Math.max(0, sirka / 2 - 1.15);
  d.x = n.x - dz * o; d.z = n.z + dx * o; d.yaw = Math.atan2(dz, dx);
  d.fyz = null;
  d.auto.root.position.set(d.x, G.world.povrch(d.x, d.z), d.z);
  d.auto.root.rotation.set(0, -d.yaw, 0);
};

let cekani = null;
G.cekejNaSvet = (x, z, pak) => {
  cekani = { x, z, pak, t: 0 };
  $('cekani').hidden = false;
  G.zamkni(true);
};

async function start() {
  const bar = $('postup').firstElementChild, popis = $('postup-popis');
  // úvodní scéna běží od začátku a ukazuje postup; hrát jde až po načtení všeho
  let uvodKonec;
  const poUvodu = new Promise((r) => { uvodKonec = () => { G.uvodBezi = false; r(); }; });
  try {
    G.filmy = nactiFilmyKapitol();
    G.zapisnik = nactiZapisnik();
    // při načítání běží film k 1. kapitole (Židenice), po něm tichá čekací smyčka
    G.film = { ...G.filmy.zdroje('06-zidenice'), ...(await nactiFilm()) };
    G.uvodBezi = true;
    G.uvod = spustUvod({ zdroje: G.film, vzdy: true, bezTlacitka: true, onVideno: () => { G.videlUvod = true; }, onKonec: uvodKonec });
  } catch (e) { console.warn('úvod', e); uvodKonec(); }
  const prubeh = (p, n) => { bar.style.width = `${Math.round(p * 100)}%`; popis.textContent = `Načítám: ${n}…`; G.uvod?.prubeh(p, n); };
  const data = await nactiData((p, n) => prubeh(0.3 + p * 0.1, n));
  prubeh(0.41, 'stavím Brno');
  await new Promise((r) => setTimeout(r, 30));

  const platno = $('c');
  const renderer = new THREE.WebGLRenderer({ canvas: platno, antialias: !input.dotyk && !USPORNE, powerPreference: 'high-performance', logarithmicDepthBuffer: false });
  renderer.shadowMap.enabled = !USPORNE;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.shadowMap.autoUpdate = false;                 // stíny se překreslují každý druhý snímek
  renderer.toneMapping = THREE.NeutralToneMapping;
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(58, 1, 0.25, 3200);
  G.renderer = renderer; G.scene = scene; G.camera = camera;

  G.data = data;
  G.mesto = dekodujMesto(data.city);
  data.city = null;
  // koleje: rozbalit rozdílové body na metry [x,z,y]
  const koleje = data.mhd.koleje;
  for (const e of koleje.h) {
    const q = e[5], pts = new Float64Array(q.length);
    let x = 0, z = 0, h = 0;
    for (let i = 0; i < q.length; i += 3) {
      x += q[i]; z += q[i + 1]; h += q[i + 2];
      pts[i] = x / 10; pts[i + 1] = z / 10; pts[i + 2] = h / 20;
    }
    e.pts = pts;
  }
  G.zastavky = data.mhd.zastavky;

  const workerURL = URL.createObjectURL(new Blob([WORKER], { type: 'text/javascript' }));
  G.world = new World(scene, { tiles: data.tiles, index: data.tilesIdx, meta: G.mesto.meta, koleje, workerURL });
  G.sky = new Sky(scene);
  G.audio = new Audio2(data.zvuky, data.media, data.hlasy);
  G.postavy = new Postavy(data.postavy);
  await G.postavy.animace();
  G.auta = new Auta(data.auta);
  G.kamera = new Kamera(camera, G.world);
  G.hud = new Hud(G);
  G.mapa = new Mapa(G);
  G.nav = new Navigace(G);
  G.hrac = new Hrac(G);
  await G.hrac.skin(save.skin);

  // firemní dodávka
  const dauto = firemniDodavka(G.auta);
  scene.add(dauto.root);
  G.dodavka = { auto: dauto, x: 0, z: 0, yaw: 0, obsazeno: false, moje: true, vmax: 44 };
  G.zdrojeBodu.push(() => (G.hrac.rezim === 'auto' ? [] : [{ x: G.dodavka.x, z: G.dodavka.z, barva: '#f28c00', nazev: 'Dodávka', znak: '🚐' }]));
  G.prekazky.push({
    vlastnik: G.dodavka,
    vytlac: (x, z, r) => G.dodavka.obsazeno ? null : vytlacAuto(G.dodavka, x, z, r),
  });

  G.menu = new Menu(G);
  G.mise = new Mise(G);
  G.stat = new Statistiky(G);
  G.statUI = new ObrazovkaStatistik(G);
  G.lide = new Lide(G);
  prubeh(0.43, 'lidé ve městě');
  await G.lide.nacti();
  G.mhd = new MHD(G);
  G.doprava = new Doprava(G);
  G.zastavkyVybaveni = new Zastavky(G);
  initInput(platno, document.body);
  G.hud.akce.addEventListener('pointerdown', (e) => e.stopPropagation());
  // tlačítka cvaknou; skrytá záložka ztichne
  addEventListener('click', (e) => { if (e.target.closest?.('button')) G.audio.pip(520, 0.05, 'triangle', 0.07); }, true);
  document.addEventListener('visibilitychange', () => G.audio.skryto(document.hidden));

  velikost();
  addEventListener('resize', velikost);
  for (const e of ['pointerdown', 'keydown', 'touchstart']) addEventListener(e, () => { if (!G.uvodBezi) G.audio.spust(); }, { passive: true });

  G.spustHru = (nova) => {
    const m = G.data.obsah.kapitoly[0].mise[0].misto;
    const [x, z, yaw] = !nova && save.poloha ? save.poloha : [m.x, m.z, 0];
    const ulozena = !nova && save.poloha;
    G.cekejNaSvet(x, z, () => {
      if (ulozena) G.hrac.postav(x, z, yaw);
      else G.postavPred(x, z);
      G.dodavkaK(G.hrac.x, G.hrac.z);
      G.hud.zprava(input.dotyk ? 'Joystickem chodíš, tažením se rozhlížíš.' : 'WASD chodíš, myší táhni pro rozhlížení, M mapa, Esc nabídka.', 7);
      G.mise?.zacni(nova);
    });
  };
  // kamera na pozadí úvodní obrazovky
  const m0 = G.data.obsah.kapitoly[0].mise[0].misto;
  const c0 = save.poloha ? { x: save.poloha[0], z: save.poloha[1] } : m0;
  G.hrac.x = c0.x; G.hrac.z = c0.z;
  await predehrat((p, n) => prubeh(0.45 + p * 0.55, n));

  G.uvod?.nacteno();
  $('nacitani').hidden = true;
  await poUvodu;
  G.menu.uvodni();
  posledni = performance.now();
  smycka();
}

// Vše, co by se jinak doplňovalo za jízdy a hra by se cukala, se připraví předem.
async function predehrat(prubeh) {
  const dych = (ms = 0) => new Promise((r) => setTimeout(r, ms));
  const snimek = () => new Promise((r) => requestAnimationFrame(r));
  G.zamkni(true);
  const auta = G.auta.h.auta;
  for (let i = 0; i < auta.length; i++) { await G.auta.sablona(auta[i].id); prubeh(0.12 * (i + 1) / auta.length, 'auta'); }
  const vozy = G.mhd.modely.h.vozy;
  for (let i = 0; i < vozy.length; i++) { G.mhd.modely.sablona(vozy[i].id); prubeh(0.12 + 0.2 * (i + 1) / vozy.length, 'vozy DPMB'); await dych(); }
  // celé okolí místa, kde hra začne, až po obzor
  const { x, z } = G.hrac;
  const od = performance.now();
  let celkem = 0;
  for (;;) {
    G.world.update(x, z);
    for (let i = 0; i < 4; i++) G.world.zpracujFrontu();
    celkem = Math.max(celkem, G.world.chybi);
    if (!G.world.chybi || performance.now() - od > 90000) break;
    prubeh(0.32 + 0.48 * (1 - G.world.chybi / celkem), 'mapa okolí');
    await dych(15);
  }
  // pár sekund hry naprázdno: objeví se vozy, auta a lidé
  G.hrac.y = G.world.povrch(x, z);
  for (let i = 0; i < 45; i++) { G.bezKresleni = i % 15 !== 14; krok(1 / 30); prubeh(0.8 + 0.12 * (i + 1) / 45, 'provoz ve městě'); await dych(); }
  G.bezKresleni = false;
  // shadery a data na grafickou kartu, i pro to, co zatím není v záběru
  prubeh(0.93, 'grafika');
  const vratit = [];
  G.scene.traverse((o) => { if (o.frustumCulled) { o.frustumCulled = false; vratit.push(o); } });
  try { await G.renderer.compileAsync(G.scene, G.camera); } catch (e) { console.warn('shadery', e); }
  G.renderer.render(G.scene, G.camera);
  for (const o of vratit) o.frustumCulled = true;
  // počkat, až se snímky ustálí
  prubeh(0.97, 'ladím plynulost');
  const konec = performance.now() + 5000;
  let klid = 0, t0 = performance.now();
  while (klid < 8 && performance.now() < konec) {
    await snimek();
    const t = performance.now();
    krok(Math.min(0.05, (t - t0) / 1000));
    klid = t - t0 < 50 ? klid + 1 : 0;
    t0 = t;
  }
  snimky = cekalo = 0;
  G.zamkni(false);
  prubeh(1, 'hotovo');
}

// vytlačení kruhu z obdélníku stojícího auta
export function vytlacAuto(v, x, z, r) {
  const info = v.auto.info;
  const c = Math.cos(v.yaw), s = Math.sin(v.yaw);
  const dx = x - v.x, dz = z - v.z;
  let u = dx * c + dz * s, w = -dx * s + dz * c;
  const a = info.delka / 2 + r, b = info.sirka / 2 + r;
  if (Math.abs(u) >= a || Math.abs(w) >= b) return null;
  if (a - Math.abs(u) < b - Math.abs(w)) u = Math.sign(u || 1) * a; else w = Math.sign(w || 1) * b;
  const nx = v.x + u * c - w * s, nz = v.z + u * s + w * c;
  const L = Math.hypot(nx - x, nz - z) || 1;
  return { x: nx, z: nz, nx: (nx - x) / L, nz: (nz - z) / L };
}
G.vytlacAuto = vytlacAuto;

// rozlišení se přizpůsobuje výkonu, ať snímky běží plynule (jen nahoru a dolů po stupních)
const STUPNE = [1, 0.85, 0.72, 0.6];
let stupen = 0, predSnizenim = 0, strop = STUPNE.length - 1, rychlych = 0, vraceno = 0;
function prizpusob(fps) {
  if (G.bezSnizovani || G.bezKresleni || G.pauza) return;
  if (predSnizenim && fps < predSnizenim * 1.08) {        // nižší rozlišení nepomohlo: brzdí to jinde, obraz se vrátí
    strop = --stupen; predSnizenim = 0; velikost(); return;
  }
  predSnizenim = 0;
  const u = kvalita() < 0;                 // bez grafické karty se míří na 30 snímků, jinak na 60
  if (fps < (u ? 27 : 45) && stupen < strop) { predSnizenim = fps; stupen++; rychlych = 0; velikost(); }
  else if (fps > (u ? 45 : 57) && stupen > 0 && vraceno < 2) {
    if (++rychlych >= 5) { stupen--; vraceno++; rychlych = 0; velikost(); }
  } else rychlych = 0;
}
function velikost() {
  const k = kvalita(), usporne = k < 0;
  const q = [0.7, 1, 1.5][k] ?? 1;
  // bez grafické karty rozhoduje počet bodů: asi 250 tisíc, ať je okno jakkoli velké
  const d = usporne ? Math.min(0.7, Math.sqrt(250000 / (innerWidth * innerHeight))) * STUPNE[stupen]
    : Math.min(devicePixelRatio, input.dotyk ? 1.25 : 1.75) * q * STUPNE[stupen];
  G.pomalu = stupen >= 2;                    // na slabém stroji i méně lidí v ulicích
  G.renderer.setPixelRatio(d);
  G.renderer.setSize(innerWidth, innerHeight, false);
  G.camera.aspect = innerWidth / innerHeight;
  G.camera.updateProjectionMatrix();
  G.world.plny = usporne ? 130 : [450, 650, 800][k] ?? 650;
  G.world.dal = usporne ? 420 : [1100, 1600, 2200][k] ?? 1600;
  G.camera.far = usporne ? 500 : 3200;
  G.sky.dohled = G.world.dal - 80;
  G.camera.updateProjectionMatrix();
  G.sky.sun.castShadow = k > 0 && !USPORNE;
}
G.velikost = velikost;

function hodiny() {
  const d = new Date();
  G.cas.sekDne = d.getHours() * 3600 + d.getMinutes() * 60 + d.getSeconds() + d.getMilliseconds() / 1000;
  const den = d.getDay();
  G.cas.den = den === 0 ? 'nedele' : den === 6 || (d.getMonth() === 11 && d.getDate() >= 24 && d.getDate() <= 26) ? (d.getDate() === 25 || d.getDate() === 26 ? 'nedele' : 'sobota') : 'vsedni';
  const mod = save.nast.cas;
  G.cas.hodina = mod === 'den' ? 11.5 : mod === 'vecer' ? 16.6 : mod === 'noc' ? 22 : G.cas.sekDne / 3600;
}

let posledni = performance.now(), snimky = 0, cekalo = 0;
function smycka(ted = performance.now()) {
  requestAnimationFrame(smycka);
  const dt = Math.min(0.05, Math.max(0.001, (ted - posledni) / 1000));
  cekalo += Math.min(1, (ted - posledni) / 1000);
  posledni = ted;
  krok(dt);
  snimky++;
  if (cekalo > 3) {
    G.fps = snimky / cekalo;
    prizpusob(G.fps);
    snimky = 0; cekalo = 0;
  }
}

function krok(dt) {
  G.cas.t += dt;
  hodiny();
  gamepad();

  if (stisk('escape') || stisk('tab')) {
    if (G.mapa.otevrena) G.zavriMapu();
    else if (G.hud.aktualniOkno) { if (G.hud.aktualniOkno.zavritelne) G.hud.aktualniOkno.zavri(); }
    else if (!G.zamceno) G.menu.hlavni();
  }
  if (stisk('m')) { if (G.mapa.otevrena) G.zavriMapu(); else G.otevriMapu(); }
  if (stisk('e') || stisk('f')) G.hud.proved();
  if (stisk('t')) G.hud.proved2();
  if (stisk('j') && !G.zamceno) G.mise.denik();

  const h = G.hrac;
  if (!h.y && G.world.teren(h.x, h.z) !== null) h.y = G.world.povrch(h.x, h.z);
  const x = cekani ? cekani.x : h.x, z = cekani ? cekani.z : h.z;
  const f = h.rezim === 'auto' && h.vozidlo.fyz.v > 8 ? [Math.cos(h.yaw), Math.sin(h.yaw)] : null;
  G.world.update(x, z, f);
  G.world.zpracujFrontu();

  if (cekani) {
    cekani.t += dt;
    G.world.zpracujFrontu();
    if ((G.world.zbyvaPlnych(x, z, Math.min(400, G.world.plny)) === 0 && cekani.t > 0.3) || cekani.t > 25) {
      const c = cekani; cekani = null;
      $('cekani').hidden = true;
      G.zamkni(false);
      c.pak();
    }
  }

  const stoji = G.pauza || cekani;
  if (!stoji) {
    G.kamera.vstup(dt);
    h.update(dt);
    interakce();
    for (const s of G.systemy) s.update(dt);
    G.lide.update(dt);
    G.mhd?.update(dt);
    G.doprava.update(dt);
    G.zastavkyVybaveni.update(dt);
    G.lide.hotovo();
    G.nav.update(dt);
  }
  const oci = h.oci();
  G.kamera.veVozidle = h.rezim !== 'pesky';
  G.kamera.smerVozu = h.yaw;
  if (h.rezim === 'auto') {
    const v = h.vozidlo;
    G.kamera.sleduj(dt, h.x, h.y + 1.3, h.z, 7.5, h.yaw, v.fyz.v, oci);
  } else if (h.rezim === 'mhd') {
    G.mhd.kamera(dt);
  } else {
    if (!stoji) G.kamera.zaChuzi(dt, h.yaw, h.rychlost);
    G.kamera.sleduj(dt, h.x, h.y + 1.45, h.z, 4.6, undefined, 0, oci);
  }
  if (!G.dodavka.obsazeno) {
    const d = Math.hypot(G.dodavka.x - h.x, G.dodavka.z - h.z);
    G.dodavka.auto.lod(d);
  }

  G.sky.update(G.cas.hodina, dt, G.camera, h);
  const noc = U.noc.value;
  if (Math.abs(noc - (G.nocMinula ?? -1)) > 0.02) { G.nocMinula = noc; G.world.noc(noc); }
  const zima = save.nast.snih;
  G.sky.snih.visible = zima && kvalita() >= 0;
  G.hud.update(dt);
  G.hud.konecSnimku();
  G.mapaT = (G.mapaT || 0) + dt;
  if (G.mapaT > 0.1 && !G.mapa.otevrena) { G.mapaT = 0; G.mapa.kresliMini(); }
  if (!G.bezKresleni) {
    G.renderer.shadowMap.needsUpdate = !(G.snimekStinu = !G.snimekStinu);
    G.renderer.render(G.scene, G.camera);
  }

  input.stisk.clear();          // nevyužitý stisk neplatí do budoucna (klakson po nastoupení apod.)
}
G.krok = krok;

// nabídky pro pěšího/řidiče: dodávka, auta
function interakce() {
  const h = G.hrac;
  if (h.rezim === 'auto') {
    if (Math.abs(h.vozidlo.fyz.v) < 2.5) G.hud.nabidni(50, 'Vystoupit', () => h.vystupAuto());
    return;
  }
  if (h.rezim !== 'pesky') return;
  const d = G.dodavka;
  const vz = Math.hypot(d.x - h.x, d.z - h.z);
  if (vz < 4) G.hud.nabidni(vz, 'Nastoupit do dodávky', () => h.nastupAuto(d));
}

addEventListener('beforeunload', () => { if (G.hrac) { G.hrac.uloz(); uloz(true); } });
setInterval(() => { if (G.hrac && !cekani && G.hrac.rezim !== 'mhd') { G.hrac.uloz(); uloz(); } }, 10000);

start().catch((e) => {
  console.error(e);
  G.uvod?.chyba('Hru se nepodařilo spustit: ' + (e && e.message || e) + '. Zkus aktuální Chrome, Edge nebo Firefox.');
  $('nacitani').hidden = false;
  $('postup-popis').textContent = 'Hru se nepodařilo spustit: ' + (e && e.message || e) + '. Zkus aktuální Chrome, Edge nebo Firefox.';
});
export { gunzip };
