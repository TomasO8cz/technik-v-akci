// Statistiky hráče a úspěchy. Definice jsou v data/uspechy.json (popis v data/USPECHY.md),
// postup se ukládá do save.stat a save.uspechy. Běží samostatně, ze hry dostává jen tři události.
import DATA from '../../data/uspechy.json';
import { save, uloz } from '../core/save.js';

export const USPECHY = DATA.uspechy;
export const KATEGORIE = DATA.kategorie;
const NECINNOST = 180000, NECINNOST_JIZDA = 900000, VYCHOZI_SKINY = ['technik', 'technicka'];

export const den = (t) => { const d = new Date(t); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
const radaDni = (dny) => {
  let nej = 0, n = 0, minuly = 0;
  for (const d of Object.keys(dny).sort()) {
    const t = Date.parse(d + 'T12:00:00Z');
    n = t - minuly === 86400000 ? n + 1 : 1;
    minuly = t;
    nej = Math.max(nej, n);
  }
  return nej;
};

function novy() {
  return {
    od: Date.now(), stare: false,
    cas: { pesky: 0, auto: 0, rizeni: 0, cestujici: 0 }, m: { pesky: 0, auto: 0, rizeni: 0, cestujici: 0 },
    dny: {}, casti: {}, zastavky: {}, linky: {}, typy: {},
    zastRizeni: 0, nacas: 0, serieNacas: 0, nejSerieNacas: 0,
    nehody: 0, bezNehody: 0, nejBezNehody: 0, vLimitu: 0, maxKmh: 0, vydelano: 0, utraceno: 0,
    odpDo: 0, odpovedi: 0, spravne: 0, serie: 0, nejSerie: 0, opravene: 0, chybne: {}, kap: {},
    zkousky: [], relace: [],
  };
}

export class Statistiky {
  constructor(G) {
    this.G = G;
    this.naOdemceni = () => {};           // nastaví obrazovka: (uspechy, novaHodnost)
    const s = save.stat;
    this.s = save.stat = { ...novy(), ...s };
    save.uspechy ||= {};
    if (!s) this.prevezmi();
    this.penize = save.penize;
    this.pozice = null;
    this.vstup = performance.now();
    this.takt = performance.now();
    this.n = 0;
    for (const e of ['keydown', 'pointerdown', 'pointermove', 'wheel', 'touchstart']) addEventListener(e, () => { this.vstup = performance.now(); }, { passive: true, capture: true });
    this.interval = setInterval(() => this.vzorek(), 1000);
  }

  // uložená hra ze starší verze: uzná se všechno, co z ní jde poznat
  prevezmi() {
    const s = this.s, casy = [...Object.values(save.hotovo), ...save.odpovedi.map((o) => o[0])];
    s.stare = casy.length > 0 || save.penize > 0;
    for (const t of casy) if (t > 1e12) s.dny[den(t)] ||= 0;
    s.vydelano = save.penize + this.cenaSkinu();
    s.utraceno = this.cenaSkinu();
  }
  cenaSkinu() {
    return save.skiny.reduce((a, id) => a + (this.G.postavy.info(id)?.cena || 0), 0);
  }

  // ------------------------------------------------------------ průběžné měření
  vzorek() {
    const G = this.G, ted = performance.now(), dt = (ted - this.takt) / 1000;
    this.takt = ted;
    const hraje = G.hrac && !document.getElementById('hud').hidden && document.visibilityState === 'visible';
    if (!hraje) { this.pozice = null; return; }
    this.odpovedi();
    this.penizeZmena();
    this.pohyb(Math.min(dt, 3));
    this.zkontroluj();
    if (++this.n % 10 === 0) uloz();
  }

  pohyb(dt) {
    const G = this.G, s = this.s, h = G.hrac;
    const rezim = h.rezim === 'mhd' ? (G.mhd?.rizene ? 'rizeni' : 'cestujici') : h.rezim === 'auto' ? 'auto' : 'pesky';
    const p = this.pozice;
    this.pozice = { x: h.x, z: h.z, rezim };
    let d = p && p.rezim === rezim ? Math.hypot(h.x - p.x, h.z - p.z) : 0;
    if (d > (rezim === 'pesky' ? 12 : 45) * Math.max(1, dt)) d = 0;            // přesun z mapy, ne cesta
    const klid = performance.now() - this.vstup;
    if (klid > (rezim === 'cestujici' && d > 1 ? NECINNOST_JIZDA : NECINNOST)) return;

    s.cas[rezim] += dt;
    const dnes = den(Date.now());
    s.dny[dnes] = (s.dny[dnes] || 0) + dt;
    if (!this.relace) { this.relace = [Date.now(), 0, 0, Date.now()]; s.relace.push(this.relace); if (s.relace.length > 60) s.relace.shift(); }
    this.relace[1] += dt;
    this.relace[3] = Date.now();
    for (const [nazev, x, z] of G.zastavky) if (Math.abs(x - h.x) < 30 && Math.abs(z - h.z) < 30) s.zastavky[nazev] = 1;
    if (d < 0.3) return;

    s.m[rezim] += d;
    this.relace[2] += d;
    const cast = G.mesto.ctvrt(h.x, h.z);
    if (cast) s.casti[cast] = (s.casti[cast] || 0) + d;
    if (rezim === 'cestujici' || rezim === 'rizeni') {
      const linka = G.mhd.cestujici?.spoj.linka.cislo;
      if (linka) s.linky[linka] = 1;
    }
    if (rezim === 'auto' || rezim === 'rizeni') {
      s.bezNehody += d;
      s.nejBezNehody = Math.max(s.nejBezNehody, s.bezNehody);
    }
    if (rezim === 'auto') {
      const kmh = Math.abs(h.vozidlo.fyz.v) * 3.6, lim = G.doprava?.limit(h.x, h.z, h.yaw);
      s.maxKmh = Math.max(s.maxKmh, Math.round(kmh));
      if (lim && kmh <= lim + 3) s.vLimitu += d;
    }
  }

  penizeZmena() {
    const d = save.penize - this.penize;
    this.penize = save.penize;
    if (d > 0) this.s.vydelano += d; else this.s.utraceno -= d;
  }

  odpovedi() {
    const s = this.s;
    for (const [t, kap, id, ok] of save.odpovedi) {
      if (t <= s.odpDo) continue;
      s.odpDo = t;
      s.odpovedi++;
      const k = (s.kap[kap] ||= [0, 0]);
      k[1]++;
      if (ok) {
        s.spravne++; k[0]++;
        s.nejSerie = Math.max(s.nejSerie, ++s.serie);
        if (s.chybne[id]) { delete s.chybne[id]; s.opravene++; }
      } else { s.serie = 0; s.chybne[id] = 1; }
    }
  }

  // ------------------------------------------------------------ události ze hry
  zkouska(kapitola, v, rezim) {
    this.s.zkousky.push([Date.now(), kapitola, v.body, v.z, v.ok ? 1 : 0, rezim]);
    if (this.s.zkousky.length > 200) this.s.zkousky.shift();
  }
  zastavka(nacas, typ) {
    const s = this.s;
    s.zastRizeni++;
    s.typy[typ] = 1;
    if (nacas) { s.nacas++; s.nejSerieNacas = Math.max(s.nejSerieNacas, ++s.serieNacas); } else s.serieNacas = 0;
  }
  naraz() {
    const t = performance.now();
    if (t - (this.poslNaraz || 0) < 3000) return;          // jeden náraz, ne každý snímek o zeď
    this.poslNaraz = t;
    this.s.nehody++;
    this.s.bezNehody = 0;
  }

  // ------------------------------------------------------------ úspěchy
  get kapitoly() { return this.G.data.obsah.kapitoly; }
  kapitolaHotova(k) { return k.mise.every((m) => save.hotovo[m.id]) && !!save.kapitoly[k.id]?.zkouska; }

  metriky() {
    const s = this.s;
    return {
      mise: Object.keys(save.hotovo).length,
      kapitoly: this.kapitoly.filter((k) => this.kapitolaHotova(k)).length,
      zkousky_plny_pocet: Object.values(save.kapitoly).filter((k) => k.zkouska >= 10).length,
      spravne: s.spravne, nej_serie: s.nejSerie, opravene: s.opravene,
      karty: Object.keys(save.karty).length,
      km_auto: s.m.auto / 1000, km_pesky: s.m.pesky / 1000, km_cestujici: s.m.cestujici / 1000,
      nej_bez_nehody_km: s.nejBezNehody / 1000, km_v_limitu: s.vLimitu / 1000,
      zastavky_rizeni: s.zastRizeni, nej_serie_nacas: s.nejSerieNacas,
      typy_rizene: Object.keys(s.typy).length, linky: Object.keys(s.linky).length,
      casti: Object.values(s.casti).filter((m) => m >= 100).length,
      zastavky_navstivene: Object.keys(s.zastavky).length,
      hodiny: Object.values(s.cas).reduce((a, b) => a + b, 0) / 3600,
      nej_dny_v_rade: radaDni(s.dny),
      skiny_koupene: save.skiny.filter((id) => !VYCHOZI_SKINY.includes(id)).length,
      vydelano: s.vydelano,
    };
  }
  hodnota(u, m = this.metriky()) {
    if (u.metrika !== 'blok') return m[u.metrika] || 0;
    const blok = this.kapitoly.filter((k) => k.blok === u.parametr);
    return blok.length && blok.every((k) => this.kapitolaHotova(k)) ? 1 : 0;
  }
  body() { return USPECHY.reduce((a, u) => a + (save.uspechy[u.id] ? u.body : 0), 0); }
  hodnost(body = this.body()) {
    const h = DATA.hodnosti;
    let i = 0;
    while (i + 1 < h.length && body >= h[i + 1].od) i++;
    return { nazev: h[i].nazev, od: h[i].od, dalsi: h[i + 1] || null };
  }

  zkontroluj() {
    const m = this.metriky(), pred = this.hodnost().nazev, nove = [];
    for (const u of USPECHY) {
      if (save.uspechy[u.id] || this.hodnota(u, m) < u.cil) continue;
      save.uspechy[u.id] = Date.now();
      save.penize += u.odmena;
      this.s.vydelano += u.odmena;
      if (u.skin && !save.skiny.includes(u.skin)) save.skiny.push(u.skin);
      nove.push(u);
    }
    if (!nove.length) return;
    this.penize = save.penize;
    uloz(true);
    const po = this.hodnost().nazev;
    this.naOdemceni(nove, po !== pred ? po : null);
  }
}
