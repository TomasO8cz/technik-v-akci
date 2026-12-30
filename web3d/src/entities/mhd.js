// MHD podle jízdního řádu: šaliny po kolejích, trolejbusy a autobusy po trasách, nástup, jízda,
// převzetí řízení (šalina přehazuje výhybky místo zatáčení), odjezdy na zastávkách, hlášení.
import { el, $ } from '../ui/hud.js';
import { input, stisk, drzi, osaX, osaY } from '../core/input.js';
import { save, uloz } from '../core/save.js';
import { Modely, Vuz, stojiV, podlahaV } from './vozidla.js';

const PRIDEJ = 1.25, BRZDI = 2.6;
const VMAX = { tram: 16.7, trolejbus: 18, bus: 22 };
const hash = (a) => ((a * 2654435761) >>> 0) / 4294967296;

// lomená čára se vzdálenostmi; prodlouží se i před začátek a za konec
export class Cesta {
  constructor() { this.p = []; this.s = []; this.delka = 0; }
  pridej(x, z, y = 0) {
    const n = this.s.length;
    if (n) {
      const d = Math.hypot(x - this.p[n * 3 - 3], z - this.p[n * 3 - 2]);
      if (d < 0.05) return;
      this.delka += d;
    }
    this.p.push(x, z, y);
    this.s.push(this.delka);
  }
  bod(s, out) {
    const S = this.s, p = this.p, n = S.length;
    let a = 0, b = n - 1;
    while (b - a > 1) { const m = (a + b) >> 1; if (S[m] <= s) a = m; else b = m; }
    const L = S[b] - S[a] || 1, t = (s - S[a]) / L;
    out.x = p[a * 3] + (p[b * 3] - p[a * 3]) * t;
    out.z = p[a * 3 + 1] + (p[b * 3 + 1] - p[a * 3 + 1]) * t;
    out.y = p[a * 3 + 2] + (p[b * 3 + 2] - p[a * 3 + 2]) * Math.max(0, Math.min(1, t));
    return out;
  }
}

// body kolejí jsou po 10 cm a výška po 5 cm: bez vyhlazení vůz za jízdy klepe (konce hran se nehýbou)
function vyhlad(pts) {
  const c = new Cesta();
  for (let i = 0; i < pts.length; i += 3) c.pridej(pts[i], pts[i + 1], pts[i + 2]);
  const L = c.delka, out = [], q = {}, meze = (s, o) => Math.min(o, s, L - s);
  const kroku = Math.max(1, Math.ceil(L / 1.2));
  for (let i = 0; i <= kroku; i++) {
    const s = (L * i) / kroku;
    let x = 0, z = 0, y = 0;
    for (let k = -3; k <= 3; k++) {
      c.bod(s + (k / 3) * meze(s, 2.5), q); x += q.x; z += q.z;
      c.bod(s + (k / 3) * meze(s, 7), q); y += q.y;
    }
    out.push(x / 7, z / 7, y / 7);
  }
  return Float64Array.from(out);
}


export class MHD {
  constructor(G) {
    this.G = G;
    this.d = G.data.mhd;
    this.modely = new Modely(G.data.vozy);
    this.cesty = new Map();
    this.spoje = new Map();           // jízdy poblíž hráče
    this.cestujici = null;            // jízda hráče
    this.ridim = null;
    this.rizene = null;
    this.t = 0; this.tOdj = 0;
    this.den = null;
    this.vyhybky = new Map(this.d.koleje.vyh.map((v) => [v[0], { moznosti: v[1], vychozi: v[2], cislo: v[3] }]));
    G.prekazky.push({ vlastnik: this, vytlac: (x, z, r) => this.vytlac(x, z, r), naraz: () => {} });
    G.zdrojeBodu.push(() => (this.rizene && this.ridim?.cil ? [{ ...this.ridim.cil, barva: '#35d07f', znak: 'Z' }] : []));
  }

  jizdnirad() {
    const den = this.G.cas.den;
    if (den === this.den) return;
    this.den = den;
    const j = this.d.jizdy[den] || this.d.jizdy.vsedni;
    this.start = new Int32Array(j.length / 2);
    this.vzor = new Int32Array(j.length / 2);
    for (let i = 0, t = 0; i < j.length; i += 2) { t += j[i + 1]; this.vzor[i / 2] = j[i]; this.start[i / 2] = t; }
  }
  od(t) { let a = 0, b = this.start.length; while (a < b) { const m = (a + b) >> 1; if (this.start[m] < t) a = m + 1; else b = m; } return a; }

  linka(v) { const [c, typ, barva, nocni] = this.d.linky[v[0]]; return { cislo: c, typ, barva, nocni }; }

  // cesta vzoru (sdílená)
  cesta(vi) {
    const v = this.d.vzory[vi];
    const tram = v.length > 6;
    const klic = tram ? 't' + v[6] : 'b' + v[1];
    let c = this.cesty.get(klic);
    if (c) return c;
    c = new Cesta();
    if (tram) {
      for (const e of this.d.koleje.trasy[v[6]][1]) this.hrana(c, e);
    } else {
      const p = this.d.trasy[v[1]].p;
      let x = 0, z = 0;
      for (let i = 0; i < p.length; i += 2) { x += p[i]; z += p[i + 1]; c.pridej(x / 10, z / 10); }
      c.bezVysky = true;
    }
    this.cesty.set(klic, c);
    return c;
  }
  // body koleje (orientovaná hrana) na konec cesty
  hrana(c, e) {
    const h = this.d.koleje.h[e >> 1], p = (h.hladke ||= vyhlad(h.pts)), n = p.length / 3;
    for (let k = 0; k < n; k++) { const i = (e & 1 ? n - 1 - k : k) * 3; c.pridej(p[i], p[i + 1], p[i + 2]); }
  }
  delkaHrany(e) {
    const h = this.d.koleje.h[e >> 1];
    if (h.L === undefined) { let L = 0; const p = h.pts; for (let i = 3; i < p.length; i += 3) L += Math.hypot(p[i] - p[i - 3], p[i + 1] - p[i - 2]); h.L = L; }
    return h.L;
  }

  // poloha podle jízdního řádu: {s, v, stoji, zast}
  rozvrh(v, tau) {
    const cas = v[4], vzd = v[5], n = cas.length;
    if (tau <= cas[0]) return { s: vzd[0], v: 0, stoji: true, zast: 0 };
    if (tau >= cas[n - 1]) return { s: vzd[n - 1], v: 0, stoji: true, zast: n - 1 };
    let i = 0;
    while (i < n - 2 && cas[i + 1] <= tau) i++;
    const T = cas[i + 1] - cas[i], D = vzd[i + 1] - vzd[i];
    const stani = Math.max(Math.min(14, T * 0.3), Math.min(T * 0.4, T - D / 9));
    const jede = Math.max(1, T - stani), t = tau - cas[i];
    if (t >= jede) return { s: vzd[i + 1], v: 0, stoji: true, zast: i + 1 };
    const ta = Math.min(jede * 0.3, 11), jm = ta * (jede - ta);
    const p = t < ta ? (0.5 * t * t) / jm : t > jede - ta ? 1 - (0.5 * (jede - t) ** 2) / jm : (t - ta / 2) / (jede - ta);
    const rych = (D / (jede - ta)) * Math.min(1, t / ta, (jede - t) / ta);
    return { s: vzd[i] + D * p, v: rych, stoji: false, zast: i };
  }

  // body cesty s výškou z terénu (autobusy)
  bodFn(c) {
    if (!c.bezVysky) return (s, out) => c.bod(s, out);
    return (s, out) => { c.bod(s, out); out.y = this.G.world.povrch(out.x, out.z, out.yPred !== undefined ? out.yPred + 1.2 : Infinity); out.yPred = out.y; return out; };
  }

  // které jízdy jsou poblíž
  obnov() {
    this.jizdnirad();
    const G = this.G, ted = G.cas.sekDne, hr = G.hrac, tmp = {};
    const videt = new Set();
    for (const posun of [0, 86400]) {
      const t = ted + posun;
      const b = this.od(t + 20);
      for (let j = this.od(t - 9000); j < b; j++) {
        const v = this.d.vzory[this.vzor[j]], tau = t - this.start[j];
        if (tau > v[4][v[4].length - 1] + 25) continue;
        const klic = this.den + j;
        const c = this.cesta(this.vzor[j]);
        const r = this.rozvrh(v, tau);
        c.bod(r.s, tmp);
        const d = Math.hypot(tmp.x - hr.x, tmp.z - hr.z);
        let s = this.spoje.get(klic);
        if (!s && d < 650) {
          s = { klic, j, vi: this.vzor[j], v, start: this.start[j] - posun, cesta: c, linka: this.linka(v), s: r.s, rych: r.v, vuz: null, zast: r.zast };
          this.spoje.set(klic, s);
        }
        if (s) videt.add(klic);
      }
    }
    for (const [k, s] of this.spoje) if (!videt.has(k) && s !== this.cestujici?.spoj && s !== this.ridim?.spoj && !s.odstaven) this.zrus(k);
  }
  zrus(k) { const s = this.spoje.get(k); s?.vuz?.zrus(); this.spoje.delete(k); }

  vytvorVuz(s) {
    const typ = s.linka.typ;
    const id = this.modely.vyber(s.linka.cislo, typ, s.j, this.G.cas.den === 'vsedni');
    const vuz = new Vuz(this.modely, id);
    const cil = s.v[2];
    vuz.displej(s.linka.cislo, cil);
    this.G.scene.add(vuz.root);
    s.vuz = vuz;
    s.bod = this.bodFn(s.cesta);
    // cestující
    const h = this.G.cas.hodina, obsazeni = (h < 5 ? 0.08 : h < 9 || (h > 13 && h < 18) ? 0.6 : 0.3) * (0.5 + hash(s.j + 7));
    s.pas = [];
    let n = 0;
    vuz.clanky.forEach((c, i) => {
      c.s.sedadla.forEach((m, j) => { if (hash(s.j * 31 + n++) < obsazeni) s.pas.push({ i, j, ...m, sedi: true, c: this.clovekPro(s.j * 97 + n) }); });
      for (const m of c.s.stani) if (hash(s.j * 53 + n++) < obsazeni * 0.45) s.pas.push({ i, ...m, sedi: false, c: this.clovekPro(s.j * 89 + n), yaw: hash(n) * 6.28 });
    });
  }
  clovekPro(k) { let i = k; return this.G.lide.nahodny(() => hash(i++ * 13 + 5), 've_voze'); }

  // ------------------------------------------------------------ snímek
  update(dt) {
    const G = this.G, hr = G.hrac;
    if (!G.world.tiles.size) return;
    this.t -= dt;
    if (this.t <= 0) { this.t = 0.8; this.obnov(); }
    const ted = G.cas.sekDne;
    let nejZvuk = null, nejD = 45;
    for (const s of this.spoje.values()) {
      const rizeny = s === this.ridim?.spoj;
      if (!rizeny && !s.odstaven) this.pohyb(s, dt, ted);
      const tmp = s.poz || (s.poz = {});
      s.cesta.bod(s.s - 6, tmp);
      const d = Math.hypot(tmp.x - hr.x, tmp.z - hr.z);
      s.d = d;
      const moje = rizeny || s === this.cestujici?.spoj;
      if (!s.vuz && d < 420 && G.world.teren(tmp.x, tmp.z) !== null) this.vytvorVuz(s);
      else if (s.vuz && d > 480 && !moje) { s.vuz.zrus(); s.vuz = null; }
      if (s.odstaven && d > 220) { this.zrus(s.klic); continue; }
      const vz = s.vuz;
      if (!vz) continue;
      if (!rizeny) {
        vz.umisti(s.bod, s.s + 1, (q, out) => s.cesta.bod(q, out));
        vz.pohyb(s.rych * dt, dt, s.dvereOtevrene);
      }
      vz.detail(moje ? 0 : d);
      this.posadCestujici(s, d, moje);
      if (moje) { nejZvuk = s; nejD = 0; } else if (d < nejD) { nejZvuk = s; nejD = d; }
    }
    if (this.cestujici) this.jedu(dt);
    if (this.ridim) this.rizeni(dt);
    this.zvuky(nejZvuk, nejD);
    this.nabidky();
    this.tOdj -= dt;
    if (this.tOdj <= 0) { this.tOdj = 2; this.odjezdy(); }
  }

  // jízda podle řádu se setrvačností; zastaví před hráčem na kolejích
  pohyb(s, dt, ted) {
    const r = this.rozvrh(s.v, ted - s.start);
    s.zast = r.zast;
    let chci = Math.max(0, r.v + (r.s - s.s) * 0.35);
    chci = Math.min(chci, VMAX[s.linka.typ]);
    if (s.vuz && s.d < 70 && this.prekazkaPred(s)) { chci = 0; if (!s.zvonil && s.rych > 1) { s.zvonil = true; this.G.audio.hraj(s.linka.typ === 'tram' ? 'tramvaj/zvonek' : 'auto/klakson', { hlas: 0.7 }); } } else s.zvonil = false;
    const dv = chci - s.rych;
    s.rych += Math.max(-BRZDI * dt * (chci === 0 ? 1.6 : 1), Math.min(PRIDEJ * dt, dv));
    s.s += s.rych * dt;
    if (Math.abs(r.s - s.s) > 160 && (s.d === undefined || s.d > 90)) { s.s = r.s; s.rych = r.v; }
    if (r.stoji && Math.abs(r.s - s.s) < 2 && s.rych < 0.6) { s.s = r.s; s.rych = 0; }
    const otevrit = r.stoji && s.rych === 0 && Math.abs(r.s - s.s) < 2;
    if (otevrit !== !!s.dvereOtevrene) this.dvere(s, otevrit);
    if (s === this.cestujici?.spoj) this.hlaseni(s, r);
  }
  dvere(s, otevrit) {
    s.dvereOtevrene = otevrit;
    if (s.d < 30) this.G.audio.hraj(otevrit ? 'mhd/dvere_otevrit' : 'mhd/dvere_zavrit', { hlas: Math.max(0.2, 1 - s.d / 30) });
    if (otevrit && s.vuz) {
      for (const d of s.vuz.dvere) { const p = s.vuz.doSveta(d.clanek, d.x, 0, d.y + 1.2); this.G.lide.nastoupit(p.x, p.z); }
    }
  }
  prekazkaPred(s) {
    const h = this.G.hrac;
    if (h.rezim === 'mhd') return false;
    const q = {};
    for (let k = 2; k < 4 + s.rych * s.rych / 4; k += 2) {
      s.cesta.bod(s.s + k, q);
      if (Math.hypot(q.x - h.x, q.z - h.z) < 1.7) return true;
    }
    return false;
  }

  posadCestujici(s, d, moje) {
    if (d > 65 && !moje) return;
    const L = this.G.lide, vz = s.vuz, p = {};
    const cam = this.G.camera.position, hr = this.G.hrac;
    for (const c of s.pas) {
      vz.doSveta(c.i, c.x, c.y, c.z, p);
      // kdo stojí těsně u hráče, by zakryl výhled
      if (s === this.cestujici?.spoj && !c.sedi && Math.hypot(p.x - hr.x, p.z - hr.z) < 1.1) continue;
      const yaw = vz.clanky[c.i].yaw + c.yaw;
      L.clovek(c.c, p.x, p.y, p.z, yaw, c.sedi ? c.c.sed : c.c.stoj, Math.hypot(p.x - cam.x, p.z - cam.z));
    }
    // řidič
    const r = vz.clanky[0].s.ridic;
    if (r && s !== this.ridim?.spoj) {
      vz.doSveta(0, r.x, r.y, r.z, p);
      s.ridicC ||= this.G.lide.nahodny(() => hash(s.j * 7 + 3), 've_voze', 'ridic');
      L.clovek(s.ridicC, p.x, p.y, p.z, vz.clanky[0].yaw, s.linka.typ === 'tram' ? 'DriveTram' : 'DriveBus', Math.hypot(p.x - cam.x, p.z - cam.z));
    }
  }

  vytlac(x, z, r) {
    for (const s of this.spoje.values()) {
      if (!s.vuz || s.d > 80 || s === this.ridim?.spoj || s === this.cestujici?.spoj) continue;
      for (const c of s.vuz.clanky) {
        const cos = Math.cos(c.yaw), sin = Math.sin(c.yaw);
        const dx = x - c.g.position.x, dz = z - c.g.position.z;
        let u = dx * cos + dz * sin, w = -dx * sin + dz * cos;
        const a = c.delka / 2 + r + 0.3, b = c.s.sirka + 0.12 + r;
        if (Math.abs(u) >= a || Math.abs(w) >= b) continue;
        if (a - Math.abs(u) < b - Math.abs(w)) u = Math.sign(u || 1) * a; else w = Math.sign(w || 1) * b;
        const nx = c.g.position.x + u * cos - w * sin, nz = c.g.position.z + u * sin + w * cos;
        const L = Math.hypot(nx - x, nz - z) || 1;
        return { x: nx, z: nz, nx: (nx - x) / L, nz: (nz - z) / L };
      }
    }
    return null;
  }

  // ------------------------------------------------------------ nástup a jízda
  nabidky() {
    const G = this.G, h = G.hrac;
    if (h.rezim === 'pesky') {
      for (const s of this.spoje.values()) {
        if (!s.vuz || s.d > 45 || !(s.dvereOtevrene || s.odstaven) || s.rych > 0.3) continue;
        for (const d of s.vuz.dvere) {
          const p = s.vuz.doSveta(d.clanek, d.x, 0, d.y + 0.5);
          const vzd = Math.hypot(p.x - h.x, p.z - h.z);
          if (vzd < 2.6) G.hud.nabidni(vzd, `Nastoupit: ${s.linka.cislo} → ${s.v[2]}`, () => this.nastoupit(s, d));
        }
      }
    } else if (this.ridim) {
      const s = this.ridim.spoj;
      G.hud.nabidni2(s.dvereOtevrene ? 'Zavřít dveře' : 'Otevřít dveře', () => this.prepniDvere(), 'o');
      if (Math.abs(this.ridim.v) < 0.3) G.hud.nabidni(1, 'Předat řízení a vystoupit', () => this.vystoupit());
    } else if (this.cestujici) {
      const c = this.cestujici, s = c.spoj;
      const venku = c.chciVen ? 'Vystoupíš na příští zastávce ✓' : 'Vystoupit na příští zastávce';
      const prepni = () => { c.chciVen = !c.chciVen; };
      if (c.sed) {
        if (c.sed.faze === 'sedi') G.hud.nabidni(1, 'Vstát', () => this.vstat());
        if (s.dvereOtevrene) G.hud.nabidni2('Vystoupit', () => this.vystoupit());
        else G.hud.nabidni2(venku, prepni);
        return;
      }
      if (!s.vuz) return;
      const sedadlo = this.volneSedadlo();
      if (sedadlo) G.hud.nabidni(sedadlo.vzd, 'Sednout si', () => this.sednout(sedadlo));
      const doDveri = Math.min(10, ...s.vuz.dvere.filter((d) => d.clanek === c.i).map((d) => Math.abs(d.x - c.x)));
      if (s.dvereOtevrene) G.hud.nabidni(doDveri < 1.2 ? 0.1 : 3, 'Vystoupit', () => this.vystoupit());
      else G.hud.nabidni(5, venku, prepni);
      // řízení jde převzít jen vepředu u kabiny
      const k = s.vuz.clanky[c.i].s.poh.kabina;
      if (s.rych < 0.3 && c.i === 0 && k?.konec === 'A' && c.x >= k.zona[0] && c.x <= k.zona[1] && c.z >= k.zona[2] && c.z <= k.zona[3]) G.hud.nabidni2('Převzít řízení', () => this.prevzit());
    }
  }

  // ------------------------------------------------------------ sedání
  volneSedadlo() {
    const c = this.cestujici, s = c.spoj, poh = s.vuz.clanky[c.i].s.poh;
    let nej = null;
    poh.sedadla.forEach((m, j) => {
      const vzd = Math.hypot(m.pristup.x - c.x, m.pristup.z - c.z);
      if (vzd > 0.9 || (nej && vzd >= nej.vzd) || s.pas.some((q) => q.sedi && q.i === c.i && q.j === j)) return;
      nej = { vzd, i: c.i, j };
    });
    return nej;
  }
  sednout({ i, j }) {
    const c = this.cestujici;
    c.sed = { i, j, faze: 'jde', t: 0 };
  }
  vstat() { const c = this.cestujici; if (c.sed?.faze === 'sedi') Object.assign(c.sed, { faze: 'vstava', t: 0 }); }

  // fáze: dojít k řadě, úkrok na místo, dosednout; zpátky opačně
  sezeni(dt) {
    const c = this.cestujici, q = c.sed, cl = c.spoj.vuz.clanky[q.i], p = this.G.hrac.p;
    const m = cl.s.poh.sedadla[q.j], koren = cl.s.sedadla[q.j];
    q.t += dt;
    let anim = 'SitRide', volby = {};
    // posun k bodu; vrací true, když tam je
    const k = (x, z, rychlost) => {
      const dx = x - c.x, dz = z - c.z, d = Math.hypot(dx, dz), krok = rychlost * dt;
      if (d <= krok) { c.x = x; c.z = z; return true; }
      c.x += (dx / d) * krok; c.z += (dz / d) * krok;
      return false;
    };
    const bokem = (x, z) => (-(x - c.x) * Math.sin(m.yaw) + (z - c.z) * Math.cos(m.yaw) > 0 ? 'SideStepR' : 'SideStepL');
    if (q.faze === 'jde') {
      anim = 'RideWalk';
      c.yaw = Math.atan2(m.pristup.z - c.z, m.pristup.x - c.x);
      if (k(m.pristup.x, m.pristup.z, 1.1)) q.faze = 'ukrok';
      c.y = podlahaV(cl.s.poh, c.x, c.z) ?? c.y;
    } else if (q.faze === 'ukrok') {
      anim = bokem(koren.x, koren.z);
      c.yaw = m.yaw;
      if (k(koren.x, koren.z, 0.5)) Object.assign(q, { faze: 'dosedne', t: 0 });
    } else if (q.faze === 'dosedne') {
      anim = 'SitDown'; volby = { jednou: true };
      c.y = koren.y; c.yaw = m.yaw;
      if (q.t > (p?.trvani('SitDown') || 1.2) - 0.1) q.faze = 'sedi';
    } else if (q.faze === 'sedi') { c.y = koren.y; c.yaw = m.yaw; }
    else if (q.faze === 'vstava') {
      anim = 'StandUp'; volby = { jednou: true };
      if (q.t > (p?.trvani('StandUp') || 1.2) - 0.1) q.faze = 'zpet';
    } else {
      anim = bokem(m.pristup.x, m.pristup.z);
      c.y = m.pristup.y;
      if (k(m.pristup.x, m.pristup.z, 0.5)) c.sed = null;
    }
    return { anim, volby };
  }

  nastoupit(s, dv, tichy = false) {
    const G = this.G, h = G.hrac;
    const cl = s.vuz.clanky[dv.clanek];
    const d = cl.s.poh.dvere.filter((d) => d.strana === 'R').sort((a, b) => Math.abs(a.uvnitr.x - dv.x) - Math.abs(b.uvnitr.x - dv.x))[0];
    const x = d ? d.uvnitr.x : dv.x, z = d ? d.uvnitr.z : 0.4;
    this.cestujici = { spoj: s, i: dv.clanek, x, z, y: podlahaV(cl.s.poh, x, z) ?? 0.4, yaw: -Math.PI / 2, zast: s.zast, hlaseno: -1, chciVen: false, sed: null };
    h.rezim = 'mhd';
    G.kamera.pohled = 0;
    G.kamera.yaw = cl.yaw - 0.55;
    G.kamera.pitch = 0.3;
    this.yawMinuly = cl.yaw;
    if (!tichy) {
      G.audio.hlaseni([['spolecne', 'gong'], ['linky', s.linka.cislo], ['smery', s.v[2]]]);
      G.hud.zprava(input.dotyk ? 'U sedadla se dá sednout. Vepředu u kabiny jde převzít řízení.' : 'WASD: chodíš po voze, u sedadla si sedneš (E). V: pohled. Řízení jde převzít vepředu.', 5);
    }
  }

  // jeden krok po voze: nejdřív po délce, pak do stran (u překážky se po ní klouže)
  chuze(c, dx, dz) {
    const poh = c.spoj.vuz.clanky[c.i].s.poh;
    const zkus = (x, z) => { const y = stojiV(poh, x, z, c.y); if (y === null) return false; c.x = x; c.z = z; c.y = y; return true; };
    if (!zkus(c.x + dx, c.z + dz) && !(Math.abs(dx) > Math.abs(dz) && zkus(c.x + dx, c.z))) {
      // o sedadlo nebo sloupek se postava neopře, ale obejde ho směrem k uličce nebo na druhou stranu
      const krok = Math.hypot(dx, dz);
      if (Math.abs(dx) > Math.abs(dz)) {
        const s = c.z > 0.02 ? -1 : c.z < -0.02 ? 1 : 0;
        for (const q of s ? [s, -s] : [1, -1]) if (zkus(c.x + dx * 0.5, c.z + q * krok * 0.8) || zkus(c.x, c.z + q * krok * 0.8)) break;
      } else if (!zkus(c.x, c.z + dz)) zkus(c.x + dx, c.z);
    }
    // kloubem do dalšího článku
    const vz = c.spoj.vuz;
    for (const k of vz.klouby) {
      // podlaha článku končí v ose kloubu, proto se přechází už kousek před ní a ve směru chůze
      const dopredu = k.b === c.i && c.x > k.xb - 0.08 && dx > 0, dozadu = k.a === c.i && c.x < k.xa + 0.08 && dx < 0;
      if (!dopredu && !dozadu) continue;
      const od = vz.clanky[c.i], na = vz.clanky[dozadu ? k.b : k.a], o = od.yaw - na.yaw;
      const px = c.x - (dozadu ? k.xa : k.xb), pz = c.z;
      const x = (dozadu ? k.xb : k.xa) + px * Math.cos(o) - pz * Math.sin(o);
      c.x = dozadu ? Math.min(x, k.xb - 0.1) : Math.max(x, k.xa + 0.1);
      c.z = Math.max(-0.55, Math.min(0.55, px * Math.sin(o) + pz * Math.cos(o)));
      c.i = dozadu ? k.b : k.a;
      c.yaw += o;
      c.y = podlahaV(na.s.poh, c.x, c.z) ?? c.y;
      this.yawMinuly = na.yaw;
      break;
    }
  }

  jedu(dt) {
    const G = this.G, h = G.hrac, c = this.cestujici, s = c.spoj, vz = s.vuz;
    if (!vz) return;
    const kam = G.kamera;
    const yaw0 = vz.clanky[c.i].yaw;
    let dy = Math.atan2(Math.sin(yaw0 - this.yawMinuly), Math.cos(yaw0 - this.yawMinuly));
    this.yawMinuly = yaw0;
    kam.yaw += dy;
    const mx = osaX(), my = osaY();
    const tlaci = Math.hypot(mx, my) > 0.1 && !this.ridim;
    let anim = null, volby = {};
    if (c.sed && this.ridim) c.sed = null;
    if (c.sed) {
      if (tlaci) this.vstat();                // pohyb páčkou nebo klávesami postaví ze sedadla
      ({ anim, volby } = this.sezeni(dt));
    }
    const chodi = tlaci && !c.sed;
    if (chodi) {
      const rel = kam.yaw + Math.atan2(mx, my) - vz.clanky[c.i].yaw;
      c.yaw = rel;
      this.chuze(c, Math.cos(rel) * 1.4 * dt, Math.sin(rel) * 1.4 * dt);
    }
    const p = h.p;
    const cl = vz.clanky[c.i];
    const r = vz.clanky[0].s.ridic;
    const poz = this.ridim && r ? vz.doSveta(0, r.x, r.y, r.z) : vz.doSveta(c.i, c.x, c.y, c.z);
    h.x = poz.x; h.y = poz.y; h.z = poz.z;
    h.yaw = this.ridim ? vz.clanky[0].yaw : cl.yaw + c.yaw;
    if (p) {
      p.root.position.set(h.x, h.y, h.z);
      p.yaw = h.yaw;
      p.root.visible = kam.pohled === 0;
      if (this.ridim) p.hraj(s.linka.typ === 'tram' ? 'DriveTram' : 'DriveBus');
      else if (anim) p.hraj(anim, 0.2, volby);
      else p.hraj(chodi ? (s.rych > 0.5 ? 'RideWalk' : 'Walk') : s.rych > 0.5 ? 'HoldPoleL' : 'Idle');
    }
    if (!this.ridim && c.chciVen && s.dvereOtevrene) this.vystoupit();
    // konečná: spoj skončil
    if (!this.ridim && G.cas.sekDne - s.start > s.v[4][s.v[4].length - 1] + 20 && s.rych === 0) { G.hud.zprava('Konečná, prosíme vystupte.', 4); this.vystoupit(); }
  }

  hlaseni(s, r) {
    const c = this.cestujici, z = this.d.zastavky, seznam = s.v[3];
    const nazev = (i) => z[seznam[i]][0];
    if (!r.stoji && r.zast + 1 < seznam.length && c.hlaseno !== r.zast * 2 && s.s - s.v[5][r.zast] > 15) {
      c.hlaseno = r.zast * 2;
      this.G.audio.hlaseni([['spolecne', 'gong'], ['spolecne', 'pristi_zastavka'], ['zastavky', nazev(r.zast + 1)]]);
      this.G.hud.zprava(`Příští zastávka: ${nazev(r.zast + 1)}`, 4);
    } else if (r.stoji && c.hlaseno !== r.zast * 2 + 1 && r.zast > 0 && s.rych < 3) {
      c.hlaseno = r.zast * 2 + 1;
      this.G.audio.hlaseni(r.zast === seznam.length - 1 ? [['zastavky', nazev(r.zast)], ['spolecne', 'konecna']] : [['zastavky', nazev(r.zast)]]);
    }
  }

  vystoupit() {
    const G = this.G, h = G.hrac, c = this.cestujici;
    if (!c) return;
    const s = c.spoj, vz = s.vuz;
    if (this.ridim) this.predat();
    this.cestujici = null;
    h.rezim = 'pesky';
    if (vz) {
      // nejbližší dveře k nástupišti: ve stejném článku, jinak po délce vozu
      const podel = (i, x) => vz.clanky[i].stred - x;
      const nej = [...vz.dvere].sort((a, b) => Math.abs(podel(a.clanek, a.x) - podel(c.i, c.x)) - Math.abs(podel(b.clanek, b.x) - podel(c.i, c.x)))[0];
      const venku = vz.clanky[nej.clanek].s.poh.dvere.filter((d) => d.strana === 'R').sort((a, b) => Math.abs(a.venku.x - nej.x) - Math.abs(b.venku.x - nej.x))[0]?.venku;
      const p = vz.doSveta(nej.clanek, nej.x, 0, venku ? venku.z : nej.y + 1.1);
      h.x = p.x; h.z = p.z; h.y = G.world.povrch(p.x, p.z, p.y + 1);
      h.yaw = vz.clanky[nej.clanek].yaw + Math.PI / 2;
    }
    if (h.p) { h.p.root.visible = true; h.p.hraj('Idle', 0); }
    G.kamera.pohled = 0;
  }
  opustit() { if (this.cestujici) { if (this.ridim) this.predat(); this.cestujici = null; this.G.hrac.rezim = 'pesky'; } }

  kamera(dt) {
    const G = this.G, kam = G.kamera, s = this.cestujici?.spoj, h = G.hrac;
    if (!s?.vuz) return;
    const vz = s.vuz, cl = vz.clanky[this.cestujici.i];
    const sedi = this.cestujici.sed && this.cestujici.sed.faze !== 'jde';
    // po přepnutí pohledu z očí a po dosednutí se dívá, kam míří postava
    const oci1 = kam.pohled === 1 && !this.ridim ? (sedi ? 'sed' : 'stoj') : null;
    if (oci1 && oci1 !== this.ociMinule) { kam.yaw = h.yaw; kam.pitch = 0.2; }
    this.ociMinule = oci1;
    kam.smerVozu = cl.yaw;
    if (kam.pohled === 1) {
      const r = vz.clanky[0].s.ridic;
      const c = this.cestujici;                                       // vsedě u okna se oči posunou kousek do vozu
      const oci = this.ridim && r ? vz.doSveta(0, r.x + 0.25, r.y + 1.25, r.z)
        : sedi ? vz.doSveta(c.i, c.x, c.y + 1.18, Math.max(-0.8, Math.min(0.8, c.z))) : { x: h.x, y: h.y + 1.6, z: h.z };
      kam.sleduj(dt, oci.x, oci.y, oci.z, 1, undefined, 0, oci);
    } else {
      const delka = Math.min(30, vz.delka);
      const st = this.ridim ? vz.doSveta(0, 0, 0, 0) : { x: h.x, y: h.y - 0.5, z: h.z };
      const v = this.ridim ? this.ridim.v : s.rych;
      const jde = !this.ridim && (this.cestujici.sed || Math.hypot(osaX(), osaY()) > 0.1);      // uvnitř při chůzi kameru neotáčet
      kam.sleduj(dt, st.x, st.y + 3.2, st.z, 7 + delka * 0.45, jde ? undefined : cl.yaw, v);
    }
  }

  // ------------------------------------------------------------ řízení
  prevzit() {
    const G = this.G, c = this.cestujici, s = c.spoj, vz = s.vuz;
    const tram = s.linka.typ === 'tram';
    const r = this.ridim = { spoj: s, v: 0, typ: s.linka.typ, volba: null, k: 0, projel: 1e9, trzba: 0 };
    this.rizene = r;
    while (r.k + 1 < s.v[3].length && s.v[5][r.k] < s.s + 4) r.k++;
    if (tram) {
      // dynamická cesta: hrany až po aktuální, dál podle výhybek
      const hrany = this.d.koleje.trasy[s.v[6]][1];
      const c2 = new Cesta();
      let i = 0;
      for (; i < hrany.length; i++) { this.hrana(c2, hrany[i]); if (c2.delka > s.s + 2) break; }
      i = Math.min(i, hrany.length - 1);
      r.hrana = hrany[i];
      r.plan = hrany.slice(i + 1);
      s.cesta = c2;
    } else {
      // stopa přední nápravy: navazuje na dosavadní trasu
      const c2 = new Cesta(), q = {};
      for (let d = 40; d >= 0; d -= 1) { s.cesta.bod(s.s - 1.6 - d, q); c2.pridej(q.x, q.z); }
      c2.bezVysky = true;
      const a = {}, b = {};
      s.cesta.bod(s.s - 2.6, a); s.cesta.bod(s.s - 1.6, b);
      Object.assign(r, { x: b.x, z: b.z, yaw: Math.atan2(b.z - a.z, b.x - a.x), volant: 0 });
      s.cesta = c2;
      s.s = c2.delka + 1.6;
    }
    s.bod = this.bodFn(s.cesta);
    s.rych = 0;
    this.cil();
    G.hrac.rezim = 'mhd';
    G.kamera.pohled = 0;
    G.kamera.yaw = vz.clanky[0].yaw;
    G.hud.zprava(tram ? 'Řídíš šalinu: W jede, S brzdí, Q a R přehazují výhybku, O dveře, H zvonek.' : 'Řídíš: W plyn, S brzda, A/D volant, O dveře, H klakson.', 7);
  }
  cil() {
    const r = this.ridim, s = r.spoj, i = s.v[3][r.k];
    const z = this.d.zastavky[i];
    r.cil = { x: z[1], z: z[2], nazev: z[0] };
    r.projel = 1e9;
  }
  prepniDvere() {
    const r = this.ridim, s = r.spoj, G = this.G;
    if (!s.dvereOtevrene && Math.abs(r.v) > 0.3) { G.hud.zprava('Nejdřív zastav.', 1.5); return; }
    this.dvere(s, !s.dvereOtevrene);
    if (s.dvereOtevrene && r.obslouzena !== r.k) {
      const h = s.poz || {};
      s.cesta.bod(s.s - 3, h);
      if (Math.hypot(h.x - r.cil.x, h.z - r.cil.z) < 30) {
        r.obslouzena = r.k;
        const zpozdeni = G.cas.sekDne - (s.start + s.v[4][r.k]);
        const odmena = 60 + (Math.abs(zpozdeni) < 90 ? 60 : 0);
        save.penize += odmena; r.trzba += odmena; uloz();
        G.stat?.zastavka(Math.abs(zpozdeni) < 90, r.typ);
        G.hud.zprava(`${r.cil.nazev}: +${odmena} Kč${Math.abs(zpozdeni) < 90 ? ' (jedeš načas)' : ''}`, 3);
        G.audio.hlaseni([['zastavky', r.cil.nazev]]);
        // výměna cestujících
        s.pas = s.pas.filter(() => Math.random() > 0.2);
        for (const c of s.vuz.clanky.entries()) for (const m of c[1].s.sedadla) if (Math.random() < 0.08) s.pas.push({ i: c[0], x: m[0], y: m[1], z: m[2], sedi: true, c: this.G.lide.nahodny(Math.random, 've_voze') });
      }
    } else if (!s.dvereOtevrene && r.obslouzena === r.k) {
      if (r.k + 1 < s.v[3].length) {
        r.k++; this.cil();
        G.audio.hlaseni([['spolecne', 'gong'], ['spolecne', 'pristi_zastavka'], ['zastavky', r.cil.nazev]]);
      } else G.hud.zprava(`Konečná. Na trase jsi vydělal(a) ${r.trzba.toLocaleString('cs-CZ')} Kč.`, 6);
    }
  }
  predat() {
    const s = this.ridim.spoj;
    s.odstaven = true; s.rych = 0;
    this.ridim = null; this.rizene = null;
    $('vyhybka').hidden = true;
  }

  volbaDalsi(e) {
    const h = this.d.koleje.h[e >> 1];
    return e & 1 ? h[3] : h[4];
  }
  // která hrana následuje za e
  dalsiHrana(e, volba, plan) {
    const moz = this.volbaDalsi(e);
    if (!moz.length) return null;
    const v = this.vyhybky.get(e);
    if (v && volba !== null) {
      const m = v.moznosti.find((q) => q[1] === volba);
      if (m) return m[0];
    }
    if (plan?.length && moz.includes(plan[0])) return plan[0];
    if (v) { const m = v.moznosti[v.vychozi]; if (m) return m[0]; }
    return moz[0];
  }

  rizeni(dt) {
    const G = this.G, r = this.ridim, s = r.spoj, vz = s.vuz;
    const plyn = osaY(), tram = r.typ === 'tram';
    let a = 0;
    if (plyn > 0) a = r.v < -0.1 ? BRZDI : PRIDEJ * plyn * Math.max(0, 1 - (r.v / VMAX[r.typ]) ** 2);
    else if (plyn < 0) a = r.v > 0.1 ? 1.9 * plyn : r.v > -2.5 ? 0.8 * plyn : 0;
    if (drzi('space')) a = -Math.sign(r.v) * 3.4;
    if (s.dvereOtevrene) a = -Math.sign(r.v) * 3;
    const pred = r.v;
    r.v += (a - Math.sign(r.v) * (0.03 + 0.0004 * r.v * r.v)) * dt;
    if (pred * r.v < 0 || (!plyn && Math.abs(r.v) < 0.08)) r.v = 0;
    if (s.dvereOtevrene && plyn > 0 && !r.upozornen) { r.upozornen = true; G.hud.zprava('Nejdřív zavři dveře (O).', 2); }
    if (!s.dvereOtevrene) r.upozornen = false;

    let ujeto = r.v * dt;
    if (tram) {
      if (stisk('q')) r.volba = r.volba === 0 ? null : 0;
      if (stisk('r')) r.volba = r.volba === 2 ? null : 2;
      s.s += ujeto;
      while (s.s > s.cesta.delka - 1) {
        const dal = this.dalsiHrana(r.hrana, r.volba, r.plan);
        if (dal === null) { s.s = s.cesta.delka - 1; if (r.v > 1) G.hud.zprava('Konec koleje.', 2); r.v = 0; break; }
        if (this.vyhybky.has(r.hrana)) r.volba = null;
        r.plan = r.plan[0] === dal ? r.plan.slice(1) : [];
        r.hrana = dal;
        this.hrana(s.cesta, dal);
      }
      s.s = Math.max(vz.delka + 1, s.s);
      this.vyhybkaHud();
    } else {
      r.volant += Math.max(-dt * 1.6, Math.min(dt * 1.6, osaX() * 0.62 / (1 + Math.abs(r.v) / 9) - r.volant));
      r.yaw += (r.v * Math.tan(r.volant) / 5.6) * dt;
      let x = r.x + Math.cos(r.yaw) * ujeto, z = r.z + Math.sin(r.yaw) * ujeto;
      const k = G.world.kolize(x + Math.cos(r.yaw) * 1.6, z + Math.sin(r.yaw) * 1.6, 1.25, (s.poz?.y ?? G.world.povrch(x, z)) + 0.4);
      if (k) {
        x += k.x - (x + Math.cos(r.yaw) * 1.6); z += k.z - (z + Math.sin(r.yaw) * 1.6);
        if (Math.abs(r.v) > 3) { G.audio.hraj('auto/naraz_stredni'); G.stat?.naraz(); }
        r.v *= 0.4;
      }
      r.x = x; r.z = z;
      s.cesta.pridej(x, z);
      // za poslední bod stopy se míří podle natočení
      const fx = Math.cos(r.yaw), fz = Math.sin(r.yaw), c = s.cesta, fn = this.bodFn(c);
      s.bod2 = (q, out) => { if (q <= c.delka) return c.bod(q, out); out.x = r.x + fx * (q - c.delka); out.z = r.z + fz * (q - c.delka); return out; };
      s.bod = (q, out) => {
        if (q <= c.delka) return fn(q, out);
        out.x = r.x + fx * (q - c.delka); out.z = r.z + fz * (q - c.delka);
        out.y = G.world.povrch(out.x, out.z, (out.yPred ?? Infinity) + 1.2); out.yPred = out.y;
        return out;
      };
      s.s = c.delka + 1.6;
      if (stisk('q') || stisk('r')) G.hud.zprava('Výhybky se přehazují jen u šaliny.', 2);
    }
    vz.umisti(s.bod, s.s + (tram ? 1 : 0.4), s.bod2 || s.bod);
    vz.pohyb(ujeto, dt, s.dvereOtevrene);
    s.rych = Math.abs(r.v);
    if (stisk('o')) this.prepniDvere();
    if (stisk('h')) G.audio.hraj(tram ? 'tramvaj/zvonek' : 'auto/klakson');
    // projeté zastávky
    const q = s.poz || (s.poz = {});
    s.cesta.bod(s.s - 3, q);
    const d = Math.hypot(q.x - r.cil.x, q.z - r.cil.z);
    r.projel = Math.min(r.projel, d);
    if (d > r.projel + 90 && r.projel < 40 && r.obslouzena !== r.k && r.k + 1 < s.v[3].length) { G.hud.zprava(`Projel(a) jsi zastávku ${r.cil.nazev}.`, 4); r.k++; this.cil(); }
    const odjezd = s.start + s.v[4][r.k], zpozdeni = Math.round((G.cas.sekDne - odjezd) / 60);
    const hh = `${String(Math.floor(odjezd / 3600) % 24).padStart(2, '0')}:${String(Math.floor((odjezd % 3600) / 60)).padStart(2, '0')}`;
    G.hud.nastav('navi', `${s.linka.cislo} → ${s.v[2]} · příští ${r.cil.nazev} ${Math.round(d / 10) * 10} m · ${hh}${zpozdeni > 1 ? ` (zpoždění ${zpozdeni} min)` : ''}`);
  }

  // nejbližší výhybka před vozem a její nastavení
  vyhybkaHud() {
    const r = this.ridim, s = r.spoj, box = $('vyhybka');
    let e = r.hrana, plan = r.plan, vzd = s.cesta.delka - s.s, nalez = null;
    for (let i = 0; i < 12 && vzd < 160; i++) {
      const v = this.vyhybky.get(e);
      if (v && v.moznosti.length > 1) { nalez = { e, v, vzd, plan }; break; }
      const dal = this.dalsiHrana(e, null, plan);
      if (dal === null) break;
      plan = plan[0] === dal ? plan.slice(1) : [];
      e = dal;
      vzd += this.delkaHrany(e);
    }
    if (!nalez) { box.hidden = true; this.vyhText = ''; return; }
    const vybrana = this.dalsiHrana(nalez.e, r.volba, nalez.plan);
    const naLince = nalez.plan[0];
    const smery = nalez.v.moznosti.map((m) => m[1]);
    const txt = `${Math.round(Math.max(0, nalez.vzd) / 5) * 5}|${vybrana}|${smery}`;
    box.hidden = false;
    if (txt === this.vyhText) return;
    this.vyhText = txt;
    box.innerHTML = '';
    box.append(el('small', {}, `Výhybka za ${Math.round(Math.max(0, nalez.vzd) / 5) * 5} m`),
      el('div', { class: 'vyh' }, [0, 1, 2].filter((d) => smery.includes(d)).map((d) => {
        const m = nalez.v.moznosti.find((q) => q[1] === d);
        return el('span', { class: (m[0] === vybrana ? 'na ' : '') + (m[0] === naLince ? 'linka' : '') }, ['↰', '↑', '↱'][d]);
      })), el('small', {}, 'Q vlevo · R vpravo'));
  }

  zvuky(s, d) {
    const A = this.G.audio;
    if (!s || !s.vuz) { A.ticho('mhd:'); this.zvukTyp = null; return; }
    const typ = s.linka.typ;
    if (typ !== this.zvukTyp) { A.ticho('mhd:'); this.zvukTyp = typ; }
    const vn = this.cestujici?.spoj === s ? 1 : Math.max(0, 1 - d / 45) * 0.8;
    const kmh = s.rych * 3.6;
    if (typ === 'bus') {
      const rpm = 650 + Math.min(1, ((kmh % 24) / 24) * (kmh > 3 ? 1 : 0)) * 900 + (kmh > 3 ? 200 : 0);
      for (const [n, k] of [[650, 'autobus/motor_0650'], [1200, 'autobus/motor_1200'], [1800, 'autobus/motor_1800']]) A.smycka('mhd:' + n, k, vn * Math.max(0, 1 - Math.abs(rpm - n) / 560), rpm / n);
    } else {
      const sk = typ === 'tram' ? 'tramvaj' : 'trolejbus';
      A.smycka('mhd:pohon', sk + '/pohon', vn * Math.min(1, 0.1 + kmh / 20), 0.3 + 0.7 * kmh / 30);
      A.smycka('mhd:stani', sk + '/stani', vn * (kmh < 2 ? 0.6 : 0));
    }
    A.smycka('mhd:valeni', (typ === 'tram' ? 'tramvaj' : typ === 'bus' ? 'autobus' : 'trolejbus') + '/valeni', vn * Math.min(1, kmh / 40));
  }

  // nejbližší odjezdy ze zastávky: [čas, linka, cíl, barva]
  odjezdyZ(nazev) {
    const seznam = [], ted = this.G.cas.sekDne;
    if (!this.start) return seznam;
    const b = this.od(ted + 2400);
    for (let j = this.od(ted - 7200); j < b; j++) {
      const v = this.d.vzory[this.vzor[j]];
      for (let i = 0; i < v[3].length - 1; i++) {
        if (this.d.zastavky[v[3][i]][0] !== nazev) continue;
        const t = this.start[j] + v[4][i];
        if (t >= ted - 20 && t < ted + 3600) seznam.push([t, this.linka(v).cislo, v[2], this.linka(v).barva]);
        break;
      }
    }
    return seznam.sort((a, b2) => a[0] - b2[0]);
  }

  // tabule odjezdů u zastávky
  odjezdy() {
    const G = this.G, h = G.hrac, box = $('odjezdy');
    let nazev = null, nd = 13;
    if (h.rezim === 'pesky') for (const [n, x, z] of this.d.zastavky) { const d = Math.hypot(x - h.x, z - h.z); if (d < nd) { nd = d; nazev = n; } }
    if (!nazev || !this.start) { box.hidden = true; return; }
    const seznam = this.odjezdyZ(nazev), ted = G.cas.sekDne;
    box.hidden = false;
    box.innerHTML = '';
    box.append(el('b', {}, nazev), seznam.slice(0, 5).map(([t, c, cil, barva]) => el('div', {}, el('span', { class: 'cislo', style: `background:${barva}` }, c), el('span', {}, cil), el('span', {}, t - ted < 60 ? 'teď' : `${Math.round((t - ted) / 60)} min`))).reduce((frag, x) => (frag.append(x), frag), document.createDocumentFragment()));
  }
}
