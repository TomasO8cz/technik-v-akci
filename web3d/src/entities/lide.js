// Náhodní lidé ve městě: desítky různých lidí z vlákna postav (dav_lide.js). Chodci po chodnících,
// čekající na zastávkách, cestující ve vozech a klienti misí.
import { USPORNE } from '../core/vykon.js';
import * as THREE from 'three';
import { Lide as Dav } from './dav_lide.js';
import { nactiGLB } from './character.js';
import { bodNaCare, T_AUTO, T_TUNEL, T_VPRED, T_VZAD } from '../core/mesto.js';
import { save } from '../core/save.js';
import { input } from '../core/input.js';

const KAP_STINU = 900;
const SIRKY = [11, 10, 8.5, 7.5, 6, 5, 3.8];
const BEZ_STINU = new Set(['sedi', 'mobil', 'drzi', 'SitRide', 'SitPhone', 'SitTalk', 'HoldPole', 'HoldBar', 'DriveTram', 'DriveBus']);   // ve voze

export class Lide {
  constructor(G) {
    this.G = G;
    this.dav = null;
    this.chodci = [];
    this.skupiny = new Map();      // čekající na zastávkách: index -> [lidé]
    this.pocet = 0;
    this.pridano = 0;
    this.t = 0;
    this.snimek = 0;
    const m = new Date().getMonth();
    this.sezona = m >= 10 || m <= 2 ? 'zima' : 'leto';
    const stin = new THREE.CircleGeometry(0.34, 10).rotateX(-Math.PI / 2);
    this.stiny = new THREE.InstancedMesh(stin, new THREE.MeshBasicMaterial({ color: 0x000000, transparent: true, opacity: 0.22, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -3 }), KAP_STINU);
    this.stiny.frustumCulled = false;
    this.stiny.count = 0;
    G.scene.add(this.stiny);
    this.m4 = new THREE.Matrix4();
  }

  // modely a pohyby davu (jednou při startu)
  async nacti() {
    const { json: h, data } = this.G.data.dav;
    const lod = await Promise.all(h.lod.map(([o, l]) => nactiGLB(data.subarray(o, o + l))));
    // méně různých lidí = méně kreslicích volání na slabších strojích
    const sada = USPORNE ? 6 : input.dotyk ? 22 : [24, 40, 0][save.nast.lide];
    this.dav = new Dav({ lod, klipy: this.G.postavy.klipy, data: h.data, scena: this.G.scene, sada, vzdalenosti: USPORNE ? [3, 10] : input.dotyk ? [8, 24] : [13, 36] });
  }

  // ------------------------------------------------------------ kreslení jednoho člověka (volá i MHD)
  clovek(c, x, y, z, yaw, pohyb, d) {
    if (!this.dav || !this.dav.clovek(c, x, y, z, yaw, pohyb, d)) return;
    if (d < 55 && this.stiny.count < KAP_STINU && !BEZ_STINU.has(pohyb)) {
      this.m4.makeTranslation(x, y + 0.04, z);
      this.stiny.setMatrixAt(this.stiny.count++, this.m4);
    }
    this.pocet++;
  }

  nahodny(rnd = Math.random, misto = 'chodnik', typ = null) {
    const h = this.G.cas.hodina;
    const c = this.dav.nahodny(misto, { rnd, typ, sezona: this.sezona, vecer: h >= 20 || h < 6 });
    if (misto === 've_voze') { c.sed = this.dav.coDela(misto, 'sedi', rnd); c.stoj = this.dav.coDela(misto, 'stoji', rnd); }
    return c;
  }

  // konkrétní člověk s vlastní kostrou (klient mise): stejné semínko = stejný vzhled
  osoba(typ, seminko) {
    let a = seminko >>> 0;
    const rnd = () => { a = (a + 0x6d2b79f5) >>> 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t ^= t + Math.imul(t ^ (t >>> 7), 61 | t); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
    const posledni = this.dav.posledni;
    this.dav.posledni = [];
    const c = this.dav.nahodny('chodnik', { rnd, typ, sezona: this.sezona });
    this.dav.posledni = posledni;
    return this.dav.samostatny(c);
  }

  // postava s daným vzhledem (kapitán Rys jako v úvodním filmu); když model v sadě není, náhodná
  konkretni(id, barvy, typ, seminko) {
    if (!this.dav.modely.get(id)) return this.osoba(typ, seminko);
    return this.dav.samostatny({ id, barvy, vel: 1.02 });
  }

  // ------------------------------------------------------------ chodci po chodnících
  chodnik(h) { return h.cls >= 1 && h.cls <= 12 && h.cls !== 10 && !(h.fl & T_TUNEL); }
  zalozChodce(hrany, delky, celkem, px, pz, minD) {
    let r = Math.random() * celkem, i = 0;
    while (i < hrany.length - 1 && (r -= delky[i]) > 0) i++;
    const h = hrany[i];
    const c = this.nahodny();
    c.h = h; c.s = Math.random() * h.L; c.smer = Math.random() < 0.5 ? 1 : -1;
    this.strana(c, Math.random() < 0.5 ? 1 : -1);
    c.stoji = Math.random() < 0.06 ? this.dav.coDela('chodnik', 'stoji') : null;
    this.poloha(c);
    if (Math.hypot(c.x - px, c.z - pz) < minD || Math.hypot(c.x - px, c.z - pz) > 170) return false;
    c.y = this.G.world.povrch(c.x, c.z);
    if (c.silnice) {
      this.zVozovky(c, 30);
      this.poloha(c);
      if (this.G.world.naVozovce(c.x, c.z, 0.3) > 0 || this.G.world.kolize(c.x, c.z, 0.3, c.y)) return false;
      c.y = this.G.world.povrch(c.x, c.z);
    }
    this.chodci.push(c);
    return true;
  }
  // kde na hraně jde: po silnici vedle vozovky (po chodníku), jinak po cestě samotné
  strana(c, znamenko) {
    const h = c.h;
    c.silnice = !!(h.cls <= 6 && h.fl & T_AUTO);
    if (!c.silnice) { c.bok = (Math.random() - 0.5) * 1.6; return; }
    if (h.fl & (T_VPRED | T_VZAD)) znamenko = h.fl & T_VPRED ? 1 : -1;      // u jednosměrky vnější okraj, ne střední pás
    c.zaklad = SIRKY[h.cls] / 2 + 0.9 + Math.random() * 0.8;
    c.bok = znamenko * c.zaklad;
  }
  // skutečná silnice bývá širší než podle třídy: odsunout, dokud chodec stojí na vozovce (a vrátit se, kde se zúží)
  zVozovky(c, kroku = 1) {
    if (!c.silnice) return;
    const W = this.G.world, p = bodNaCare(c.h.pts, c.s, this.bod || (this.bod = {})), z = Math.sign(c.bok) || 1;
    let b = Math.abs(c.bok);
    for (let i = 0; i < kroku && b < 16 && W.naVozovce(p.x - p.dz * b * z, p.z + p.dx * b * z, 0.4) > 0; i++) b += 0.6;
    if (kroku === 1 && b === Math.abs(c.bok) && b > c.zaklad + 0.5 && !W.naVozovce(p.x - p.dz * (b - 0.6) * z, p.z + p.dx * (b - 0.6) * z, 0.4)) b -= 0.3;
    c.bok = z * b;
  }
  poloha(c, dt) {
    const p = bodNaCare(c.h.pts, c.s, this.bod || (this.bod = {}));
    const x = p.x - p.dz * c.bok, z = p.z + p.dx * c.bok;
    const yaw = Math.atan2(p.dz * c.smer, p.dx * c.smer);
    if (dt === undefined) { c.x = x; c.z = z; c.yaw = yaw; return; }
    const k = Math.min(1, dt * 5);
    c.x += (x - c.x) * k; c.z += (z - c.z) * k;
    c.yaw += Math.atan2(Math.sin(yaw - c.yaw), Math.cos(yaw - c.yaw)) * Math.min(1, dt * 6);
  }
  dalsiHrana(c) {
    const h = c.h, uzel = c.smer > 0 ? h.b : h.a;
    const stranaChuze = c.bok * c.smer;
    const volby = this.G.mesto.sousede[uzel].filter((x) => x !== h && this.chodnik(x));
    const n = volby.length ? volby[(Math.random() * volby.length) | 0] : h;
    c.smer = n === h ? -c.smer : n.a === uzel ? 1 : -1;
    c.h = n;
    c.s = c.smer > 0 ? 0 : n.L;
    this.strana(c, Math.sign(stranaChuze || 1) * c.smer);
    this.zVozovky(c, 30);
  }

  cilovyPocet() {
    const h = this.G.cas.hodina;
    const denni = h < 5 ? 0.12 : h < 6 ? 0.35 : h < 9 ? 1 : h < 14 ? 0.8 : h < 18 ? 1 : h < 21 ? 0.6 : 0.3;
    return Math.round((USPORNE ? 30 : [70, 320, 800][save.nast.lide] * (this.G.pomalu ? 0.5 : 1)) * denni);
  }

  udrzuj() {
    const { x, z } = this.G.hrac;
    const prvni = !this.chodci.length;
    this.chodci = this.chodci.filter((c) => Math.hypot(c.x - x, c.z - z) < 185);
    const cil = this.cilovyPocet();
    if (this.chodci.length > cil) this.chodci.length = cil;
    if (this.chodci.length >= cil) return;
    const hrany = [...this.G.mesto.hranyKolem(x, z, 150)].filter((h) => this.chodnik(h));
    if (!hrany.length) return;
    const delky = hrany.map((h) => h.L * (h.cls === 7 ? 3 : h.cls >= 8 ? 0.6 : 1));
    const celkem = delky.reduce((a, b) => a + b, 0);
    const strop = Math.min(cil, Math.round(hrany.reduce((a, h) => a + h.L, 0) / 7));
    let chci = Math.min(strop - this.chodci.length, prvni ? strop : 25);
    for (let k = 0; k < chci * 3 && chci > 0; k++) if (this.zalozChodce(hrany, delky, celkem, x, z, prvni ? 4 : 55)) chci--;
    this.zastavky(x, z);
  }

  // čekající na zastávkách
  zastavky(px, pz) {
    const S = this.G.data.zast.stanoviste;
    for (const [i] of this.skupiny) if (Math.hypot(S[i][1] - px, S[i][2] - pz) > 220) this.skupiny.delete(i);
    const cil = [0.35, 1, 1.7][save.nast.lide];
    for (let i = 0; i < S.length; i++) {
      const [, x, z, smer] = S[i];
      if (Math.abs(x - px) > 160 || Math.abs(z - pz) > 160 || this.skupiny.has(i)) continue;
      if (this.G.world.teren(x, z) === null) continue;
      const n = Math.round((2 + Math.random() * 7) * cil * (this.G.cas.hodina < 5 ? 0.2 : 1));
      const a = (smer * Math.PI) / 180, dx = Math.cos(a), dz = Math.sin(a);
      const lide = [];
      for (let k = 0; k < n; k++) {
        const c = this.nahodny(Math.random, 'zastavka');
        const podel = -9 + Math.random() * 11, stranou = 0.3 + Math.random() * 1.4;
        c.x = x + dx * podel - dz * stranou; c.z = z + dz * podel + dx * stranou;
        c.y = this.G.world.povrch(c.x, c.z);
        c.yaw = a - Math.PI / 2 + (Math.random() - 0.5) * 1.8;
        c.pohyb = this.dav.coDela('zastavka');
        lide.push(c);
      }
      this.skupiny.set(i, lide);
    }
  }
  // vůz zastavil: část čekajících nastoupí
  nastoupit(x, z) {
    for (const [, lide] of this.skupiny) {
      for (let i = lide.length - 1; i >= 0; i--) if (Math.hypot(lide[i].x - x, lide[i].z - z) < 14 && Math.random() < 0.7) lide.splice(i, 1);
    }
  }

  // začátek snímku: vyprázdnit, spočítat chodce; MHD pak přidá cestující
  zacni(dt) {
    this.dav.zacni(dt, this.G.camera);
    this.stiny.count = 0;
    this.pocet = 0;
  }

  update(dt) {
    if (!this.dav) return;
    this.t -= dt;
    if (this.t <= 0 && this.G.world.tiles.size) { this.t = 0.6; this.udrzuj(); }
    this.zacni(dt);
    this.snimek++;
    const G = this.G, hr = G.hrac, auto = hr.rezim === 'auto' ? hr.vozidlo.fyz : null;
    const px = hr.x, pz = hr.z;
    let i = 0;
    for (const c of this.chodci) {
      i++;
      const dx = c.x - px, dz = c.z - pz, d = Math.hypot(dx, dz);
      let pohyb = c.stoji || 'jde';
      if (c.uskok > 0) {
        c.uskok -= dt;
        c.x += c.ux * dt * 3; c.z += c.uz * dt * 3;
        c.yaw = Math.atan2(c.uz, c.ux);
        pohyb = 'bezi';
      } else if (!c.stoji) {
        c.s += c.smer * c.v * dt;
        if (c.s < 0 || c.s > c.h.L) this.dalsiHrana(c);
        if (c.silnice && d < 120 && (i + this.snimek) % 12 === 0) this.zVozovky(c);
        if (d < 120 || (i + this.snimek) % 4 === 0) this.poloha(c, d < 120 ? dt : dt * 4);
      }
      // uhnout před autem, neprocházet hráčem
      if (auto && d < 5 && Math.abs(auto.v) > 1.5) {
        const fx = Math.cos(auto.yaw) * Math.sign(auto.v), fz = Math.sin(auto.yaw) * Math.sign(auto.v);
        const pred = dx * fx + dz * fz, bokem = -dx * fz + dz * fx;
        if (pred > -1 && Math.abs(bokem) < 2) { const s = Math.sign(bokem || 1); c.ux = -fz * s; c.uz = fx * s; c.uskok = 0.8; }
      } else if (!auto && d < 0.55 && d > 0.01) { c.x += (dx / d) * (0.55 - d); c.z += (dz / d) * (0.55 - d); }
      if (d < 40 ? (i + this.snimek) % 3 === 0 : (i + this.snimek) % 20 === 0) c.y = G.world.povrch(c.x, c.z, c.y + 0.8);
      if (d < 165) this.clovek(c, c.x, c.y, c.z, c.yaw, pohyb, d);
    }
    for (const [, lide] of this.skupiny) for (const c of lide) {
      const d = Math.hypot(c.x - px, c.z - pz);
      if (d < 165) this.clovek(c, c.x, c.y, c.z, c.yaw, c.pohyb, d);
    }
  }

  // konec snímku (po MHD)
  hotovo() {
    if (!this.dav) return;
    this.dav.hotovo();
    this.stiny.instanceMatrix.needsUpdate = true;
  }
}
