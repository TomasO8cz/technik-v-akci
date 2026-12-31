// Doprava: auta na silniční síti s pruhy a semafory, zaparkovaná auta a jejich půjčování.
import { USPORNE } from '../core/vykon.js';
import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { Cesta } from './mhd.js';
import { save } from '../core/save.js';

const h2 = (a, b) => { const s = Math.sin(a * 12.9898 + b * 78.233) * 43758.5453; return s - Math.floor(s); };
const uhel = (a) => Math.atan2(Math.sin(a), Math.cos(a));
const Q = new THREE.Quaternion(), E = new THREE.Euler(), P = new THREE.Vector3(), JEDNA = new THREE.Vector3(1, 1, 1);
const matice = (x, y, z, yaw, sklon, m) => m.compose(P.set(x, y, z), Q.setFromEuler(E.set(0, -yaw, sklon, 'YZX')), JEDNA);

// vzdálená a zaparkovaná auta po modelech v jedné instancované síti
class Hromadne {
  constructor(auta, scene) {
    this.auta = auta; this.scene = scene; this.sady = new Map();
    this.lak = auta.mat.lak.clone();
    this.lak.color.set('#ffffff');
    // ostatní díly (skla, pneumatiky, světla) v jedné síti s barvou ve vrcholech: málo vykreslovacích volání
    this.zbytek = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.35, metalness: 0.25 });
  }
  sada(id, lod) {
    const k = id + lod;
    let s = this.sady.get(k);
    if (s !== undefined) return s;
    this.sady.set(k, null);
    this.auta.sablona(id).then((scena) => {
      scena.updateMatrixWorld(true);
      const podle = new Map();
      scena.getObjectByName(lod).traverse((o) => {
        if (!o.isMesh) return;
        const g = new THREE.BufferGeometry(), src = o.geometry;
        for (const jm of ['position', 'normal']) {
          const a = src.attributes[jm], f = new Float32Array(a.count * 3);
          for (let i = 0; i < a.count; i++) { f[i * 3] = a.getX(i); f[i * 3 + 1] = a.getY(i); f[i * 3 + 2] = a.getZ(i); }
          g.setAttribute(jm, new THREE.BufferAttribute(f, 3));
        }
        if (src.index) g.setIndex(new THREE.BufferAttribute(Uint32Array.from(src.index.array), 1));
        g.applyMatrix4(o.matrixWorld);
        const n = o.material.name === 'lak' || o.material.name === 'plachta' ? 'lak' : 'zbytek';
        const h = src.index ? g.toNonIndexed() : g;
        if (n === 'zbytek') {
          const c = o.material.name === 'sklo' ? new THREE.Color('#27313b') : (this.auta.mat[o.material.name] || this.auta.mat.plast).color;
          const pocet = h.attributes.position.count, b = new Float32Array(pocet * 3);
          for (let i = 0; i < pocet; i++) b.set([c.r, c.g, c.b], i * 3);
          h.setAttribute('color', new THREE.BufferAttribute(b, 3));
        }
        if (!podle.has(n)) podle.set(n, []);
        podle.get(n).push(h);
      });
      const cap = 90, meshe = [];
      for (const [n, l] of podle) {
        const im = new THREE.InstancedMesh(mergeGeometries(l), n === 'lak' ? this.lak : this.zbytek, cap);
        if (n === 'lak') { im.userData.lak = true; im.setColorAt(0, new THREE.Color('#ffffff')); }
        im.count = 0;
        im.frustumCulled = false;
        this.scene.add(im);
        meshe.push(im);
      }
      this.sady.set(k, { meshe, n: 0, cap });
    });
    return null;
  }
  zacni() { for (const s of this.sady.values()) if (s) s.n = 0; }
  pridej(id, lod, m, barva) {
    const s = this.sada(id, lod);
    if (!s || s.n >= s.cap) return;
    for (const im of s.meshe) { im.setMatrixAt(s.n, m); if (im.userData.lak) im.setColorAt(s.n, barva); }
    s.n++;
  }
  hotovo() {
    for (const s of this.sady.values()) if (s) for (const im of s.meshe) {
      im.count = s.n;
      im.instanceMatrix.needsUpdate = true;
      if (im.instanceColor) im.instanceColor.needsUpdate = true;
    }
  }
}

// semafory: sloup, skříň a světla jako instance
class Semafory {
  constructor(scene) {
    const tmava = new THREE.MeshLambertMaterial({ color: 0x26292e });
    const im = (g, m, n) => { const x = new THREE.InstancedMesh(g, m, n); x.count = 0; x.frustumCulled = false; scene.add(x); return x; };
    this.sloupy = im(new THREE.CylinderGeometry(0.055, 0.07, 1, 8).translate(0, 0.5, 0), new THREE.MeshLambertMaterial({ color: 0x6b7078 }), 220);
    this.skrine = im(new THREE.BoxGeometry(0.22, 1, 0.3), tmava, 220);
    this.svetla = im(new THREE.CircleGeometry(0.095, 12).rotateY(Math.PI / 2), new THREE.MeshBasicMaterial({ toneMapped: false }), 620);
    this.svetla.setColorAt(0, new THREE.Color());
    this.lampy = [];
    this.m = new THREE.Matrix4();
  }
  postav(seznam, world) {
    let n = 0, l = 0;
    this.lampy = [];
    const m = this.m, S = new THREE.Vector3();
    for (const s of seznam) {
      if (n >= 220) break;
      const [sx, sz] = world.mimoVozovky(s.x, s.z) || [s.x, s.z], y = world.povrch(sx, sz), chodci = s.chodci;
      const hs = chodci ? 0.56 : 0.84, vrch = chodci ? 2.9 : 3.5;
      Q.setFromEuler(E.set(0, -s.yaw, 0));
      this.sloupy.setMatrixAt(n, m.compose(P.set(sx, y, sz), Q, S.set(1, vrch - hs, 1)));
      this.skrine.setMatrixAt(n, m.compose(P.set(sx, y + vrch - hs / 2, sz), Q, S.set(1, hs, 1)));
      n++;
      const barvy = chodci ? [0, 2] : [0, 1, 2];
      barvy.forEach((b, i) => {
        if (l >= 620) return;
        const vy = y + vrch - 0.16 - i * 0.26;
        this.svetla.setMatrixAt(l, m.compose(P.set(sx + Math.cos(s.yaw) * 0.118, vy, sz + Math.sin(s.yaw) * 0.118), Q, JEDNA));
        this.lampy.push({ k: s.k, g: s.g, b, chodci });
        l++;
      });
    }
    this.sloupy.count = this.skrine.count = n;
    this.svetla.count = l;
    for (const x of [this.sloupy, this.skrine, this.svetla]) x.instanceMatrix.needsUpdate = true;
  }
  sviti(barva) {
    const c = new THREE.Color(), zap = ['#ff2a1f', '#ffb300', '#22e07a'], vyp = ['#3a1512', '#3a2e10', '#0f3322'];
    this.lampy.forEach((l, i) => {
      const f = barva(l.k, l.g);
      const on = l.chodci ? (l.b === 2 ? f === 2 : f !== 2) : l.b === 0 ? f === 0 || f === 3 : l.b === 1 ? f === 1 || f === 3 : f === 2;
      this.svetla.setColorAt(i, c.set(on ? zap[l.b] : vyp[l.b]));
    });
    if (this.svetla.instanceColor) this.svetla.instanceColor.needsUpdate = true;
  }
}

export class Doprava {
  constructor(G) {
    this.G = G;
    this.d = G.data.sit;
    this.auta = [];
    this.parky = new Map();      // klíč -> seznam zaparkovaných aut
    this.blizko = [];            // zaparkovaná v dosahu
    this.pujcena = [];
    this.id = 0;
    this.t = 0; this.tSpawn = 0; this.tSem = 0; this.tSvetla = 0;
    this.hromadne = new Hromadne(G.auta, G.scene);
    this.koule = new THREE.Sphere(new THREE.Vector3(), 6);
    this.semafory = new Semafory(G.scene);
    this.m = new THREE.Matrix4();
    this.hash = new Map();

    // body úseků v metrech a mřížka 200 m
    this.pts = [];
    this.mrizka = new Map();
    this.d.useky.forEach((u, i) => {
      const q = u[6], p = new Float32Array(q.length);
      let x = 0, z = 0, x0 = 1e9, z0 = 1e9, x1 = -1e9, z1 = -1e9;
      for (let k = 0; k < q.length; k += 2) {
        x += q[k]; z += q[k + 1];
        p[k] = x / 10; p[k + 1] = z / 10;
        x0 = Math.min(x0, p[k]); x1 = Math.max(x1, p[k]); z0 = Math.min(z0, p[k + 1]); z1 = Math.max(z1, p[k + 1]);
      }
      this.pts[i] = p;
      for (let a = Math.floor(x0 / 200); a <= Math.floor(x1 / 200); a++) for (let b = Math.floor(z0 / 200); b <= Math.floor(z1 / 200); b++) {
        const k = a * 10000 + b;
        if (!this.mrizka.has(k)) this.mrizka.set(k, []);
        this.mrizka.get(k).push(i);
      }
    });
    // návěstidla po křižovatkách
    this.navestidla = [];
    this.d.krizovatky.forEach((kr, k) => {
      for (const [x, z, yaw, chodci, g] of kr[3]) this.navestidla.push({ x: x / 10, z: z / 10, yaw: (yaw * Math.PI) / 180, chodci, k, g });
    });

    G.prekazky.push({ vlastnik: this, vytlac: (x, z, r) => this.vytlac(x, z, r), naraz: () => {} });
  }

  useky(x, z, r) {
    const out = new Set();
    for (let a = Math.floor((x - r) / 200); a <= Math.floor((x + r) / 200); a++) for (let b = Math.floor((z - r) / 200); b <= Math.floor((z + r) / 200); b++) for (const i of this.mrizka.get(a * 10000 + b) || []) out.add(i);
    return [...out];
  }

  // povolená rychlost [km/h] na silnici pod autem, které míří směrem yaw
  limit(x, z, yaw) {
    let nej = 16, v = null;
    const c = Math.cos(yaw), s = Math.sin(yaw);
    for (const i of this.useky(x, z, 20)) {
      const p = this.pts[i];
      for (let k = 2; k < p.length; k += 2) {
        const ax = p[k - 2], az = p[k - 1], dx = p[k] - ax, dz = p[k + 1] - az, L = Math.hypot(dx, dz) || 1;
        const u = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / (L * L)));
        const d = Math.hypot(x - ax - dx * u, z - az - dz * u) + (Math.abs(dx * c + dz * s) / L < 0.7 ? 7 : 0);
        if (d < nej) { nej = d; const U = this.d.useky[i]; v = (dx * c + dz * s >= 0 ? U[13] : U[14]) || 50; }
      }
    }
    return v;
  }

  barva(k, g) {
    const kr = this.d.krizovatky[k];
    const s = kr?.[2][g];
    if (!s) return 2;
    const c = kr[0], t = (((this.G.cas.sekDne + kr[1]) % c) + c) % c;
    const v = (a, b) => { a = (a + c) % c; b = (b + c) % c; return a <= b ? t >= a && t < b : t >= a || t < b; };
    if (v(s[1], s[2])) return 2;
    if (v(s[2], s[2] + this.d.zluta)) return 1;
    if (v(s[1] - this.d.cz, s[1])) return 3;
    return 0;
  }

  // ------------------------------------------------------------ cesta po pruzích
  pruh(u, obr, lane) {
    const U = this.d.useky[u], p = this.pts[u], n = p.length / 2;
    const w = U[3] / 10, celkem = Math.max(1, U[4] + U[5]);
    const o = U[4] === 1 && U[5] === 1 && w < 4.5 ? 0 : w / 2 - ((lane + 0.5) * w) / celkem;
    const out = [];
    for (let k = 0; k < n; k++) {
      const i = obr ? n - 1 - k : k;
      const a = obr ? Math.min(n - 1, i + 1) : Math.max(0, i - 1), b = obr ? Math.max(0, i - 1) : Math.min(n - 1, i + 1);
      let dx = p[b * 2] - p[a * 2], dz = p[b * 2 + 1] - p[a * 2 + 1];
      const L = Math.hypot(dx, dz) || 1;
      out.push(p[i * 2] - (dz / L) * o, p[i * 2 + 1] + (dx / L) * o);
    }
    return out;
  }

  // připojí úsek na konec cesty auta (s obloukem přes křižovatku)
  pridej(a, u, obr, lane) {
    const U = this.d.useky[u], q = this.pruh(u, obr, lane), c = a.cesta;
    const cara = new Cesta();
    for (let i = 0; i < q.length; i += 2) cara.pridej(q[i], q[i + 1]);
    const L = cara.delka, t = Math.min(7, L * 0.3), tmp = {};
    const prvni = !c.s.length;
    const od = prvni ? 0 : t, po = L - t;
    cara.bod(od, tmp);
    const sx = tmp.x, sz = tmp.z;
    cara.bod(Math.min(L, od + 1), tmp);
    const vyst = Math.atan2(tmp.z - sz, tmp.x - sx);
    if (!prvni) {
      const n = c.s.length, px = c.p[n * 3 - 3], pz = c.p[n * 3 - 2];
      const vst = a.smerKonec;
      // řídicí bod: průsečík směrů, jinak střed
      let mx = (px + sx) / 2, mz = (pz + sz) / 2;
      const ux = Math.cos(vst), uz = Math.sin(vst), vx = Math.cos(vyst), vz = Math.sin(vyst);
      const det = ux * vz - uz * vx;
      if (Math.abs(det) > 0.25) {
        const k = ((sx - px) * vz - (sz - pz) * vx) / det;
        if (k > 0 && k < 30) { mx = px + ux * k; mz = pz + uz * k; }
      }
      const zac = c.delka;
      for (let i = 1; i < 8; i++) {
        const s = i / 8, r = 1 - s;
        c.pridej(r * r * px + 2 * r * s * mx + s * s * sx, r * r * pz + 2 * r * s * mz + s * s * sz);
      }
      c.pridej(sx, sz);
      if (Math.abs(uhel(vyst - vst)) > 0.6) a.pomalu.push({ od: zac - 2, do: c.delka, v: 5 });
    } else c.pridej(sx, sz);
    for (let i = 0; i < cara.s.length; i++) if (cara.s[i] > od && cara.s[i] < po) c.pridej(cara.p[i * 3], cara.p[i * 3 + 1]);
    cara.bod(po, tmp);
    const ex = tmp.x, ez = tmp.z;
    cara.bod(Math.max(0, po - 1), tmp);
    a.smerKonec = Math.atan2(ez - tmp.z, ex - tmp.x);
    c.pridej(ex, ez);
    const riz = obr ? U[9] : U[10];
    if (riz) {
      const p = this.pts[u], n = p.length;
      a.udalosti.push({ s: c.delka + t - riz[1] / 10, typ: riz[0], k: riz[2], g: riz[3], x: obr ? p[0] : p[n - 2], z: obr ? p[1] : p[n - 1], cekam: 0 });
    }
    a.u = u; a.obr = obr; a.vmaxU = (Math.min(U[2] || 50, 130) / 3.6) * a.styl;
  }

  dalsi(a) {
    const U = this.d.useky[a.u], moz = [];
    let celkem = 0;
    for (const e of a.obr ? U[7] : U[8]) {
      const u = e >> 1, o = e & 1, V = this.d.useky[u];
      if (u === a.u || V[12] & 5 || !(o ? V[5] : V[4])) continue;
      // kamion se drží silnic, kde nákladní doprava jezdí
      const w = (V[11] + 3) * (a.info.druh && !(V[3] >= 55 && V[15] > 0) ? 0.03 : 1);
      moz.push([u, o, w]); celkem += w;
    }
    if (!moz.length) return null;
    let r = Math.random() * celkem;
    for (const m of moz) if ((r -= m[2]) <= 0) return m;
    return moz[0];
  }

  nove(u, obr, s0) {
    const U = this.d.useky[u], n = obr ? U[5] : U[4];
    const auta = this.G.auta;
    // kamiony jen na širších silnicích a podle podílu nákladní dopravy na úseku
    const kamion = U[3] >= 55 && Math.random() * 100 < (U[15] || 0) && auta.zVahy(auta.h.kamiony);
    const model = kamion ? kamion.id : auta.nahodne(), hex = kamion ? auta.zVahy(auta.h.barvyKamionu).barva : auta.barva();
    const info = auta.info(model);
    const a = { nr: ++this.id, model, info, hex, barva: new THREE.Color(hex), cesta: new Cesta(), udalosti: [], pomalu: [], styl: 0.85 + Math.random() * 0.18, v: 0, s: 0, y: undefined, stoji: 0, prorazi: 0, sklon: 0, klakson: 0 };
    if (info.tocnice != null) {                 // tahač veze návěs
      a.naves = auta.zVahy(auta.h.navesy);
      a.hexN = auta.zVahy(auta.h.plachty).barva;
      a.barvaN = new THREE.Color(a.hexN);
    }
    this.pridej(a, u, obr, (Math.random() * n) | 0);
    a.s = Math.max(info.delka / 2 + (a.naves ? 12 : 0), s0 * a.cesta.delka);
    a.v = a.vmaxU * 0.6;
    return a;
  }

  // ------------------------------------------------------------ vznik a zánik
  doplnit(x, z) {
    const G = this.G, nast = save.nast.doprava ?? 2;
    const hod = Math.floor(G.cas.hodina) % 24;
    const chci = Math.round([0, 26, 48][nast] * Math.max(0.15, Math.min(1, this.d.prubeh[hod] / 7)));
    if (this.auta.length >= chci) return;
    const kand = this.useky(x, z, 260);
    if (!kand.length) return;
    let vaha = 0;
    const vahy = kand.map((i) => { const U = this.d.useky[i]; return (vaha += U[12] & 24 && !(U[12] & 5) ? (U[11] + 4) * Math.min(400, this.delkaU(i)) : 0); });
    if (!vaha) return;
    const prazdno = this.auta.length < chci * 0.3;
    for (let pokus = 0, pridano = 0; pokus < 30 && pridano < (prazdno ? 8 : 2); pokus++) {
      const r = Math.random() * vaha;
      let k = 0;
      while (k < vahy.length - 1 && vahy[k] < r) k++;
      const u = kand[k], U = this.d.useky[u];
      const obr = U[12] & 8 ? (U[12] & 16 && Math.random() < 0.5 ? 1 : 0) : 1;
      if (!(obr ? U[5] : U[4])) continue;
      const p = this.pts[u], i = ((Math.random() * (p.length / 2)) | 0) * 2;
      const d = Math.hypot(p[i] - x, p[i + 1] - z);
      if (d > 280 || d < (prazdno ? 30 : 110)) continue;
      const a = this.nove(u, obr, Math.random());
      const q = a.cesta.bod(a.s, {});
      if (G.world.teren(q.x, q.z) === null || this.auta.some((b) => Math.hypot(b.x - q.x, b.z - q.z) < (a.naves || b.naves ? 22 : 14))) continue;
      a.x = q.x; a.z = q.z;
      this.auta.push(a);
      pridano++;
    }
  }
  delkaU(i) {
    const p = this.pts[i];
    let L = 0;
    for (let k = 2; k < p.length; k += 2) L += Math.hypot(p[k] - p[k - 2], p[k + 1] - p[k - 1]);
    return L;
  }
  odeber(i) { this.auta[i].auto?.zrus(); this.auta[i].autoN?.zrus(); this.auta.splice(i, 1); }

  // ------------------------------------------------------------ překážky pro auta
  vloz(x, z, r, kdo, auto) {
    const k = Math.floor(x / 8) * 100000 + Math.floor(z / 8);
    let l = this.hash.get(k);
    if (!l) this.hash.set(k, (l = []));
    l.push({ x, z, r, kdo, auto });
  }
  vlozAuto(x, z, yaw, delka, kdo, auto) {
    const c = Math.cos(yaw), s = Math.sin(yaw), d = delka / 2 - 0.9;
    for (const k of [-d, 0, d]) this.vloz(x + c * k, z + s * k, 0.9, kdo, auto);
  }
  sestavPrekazky() {
    const G = this.G, h = G.hrac;
    this.hash.clear();
    for (const a of this.auta) if (a.yaw !== undefined) {
      this.vlozAuto(a.x, a.z, a.yaw, a.info.delka, a, true);
      if (a.naves) this.vlozAuto(a.nx, a.nz, a.nyaw, a.naves.delka, a, true);
    }
    for (const s of G.mhd.spoje.values()) {
      if (!s.vuz || s.d > 300) continue;
      for (const c of s.vuz.clanky) {
        const cs = Math.cos(c.yaw), sn = Math.sin(c.yaw), p = c.g.position;
        for (let k = -c.delka / 2 + 1; k <= c.delka / 2 - 0.5; k += 2) this.vloz(p.x + cs * k, p.z + sn * k, 1.2, s, false);
      }
    }
    if (h.rezim === 'pesky') this.vloz(h.x, h.z, 0.45, h, false);
    else if (h.rezim === 'auto') this.vlozAuto(h.x, h.z, h.yaw, h.vozidlo.auto.info.delka, h, false);
    for (const v of [G.dodavka, ...this.pujcena]) if (v && !v.obsazeno) this.vlozAuto(v.x, v.z, v.yaw, v.auto.info.delka, v, false);
  }
  prekazka(x, z, a) {
    const i = Math.floor(x / 8), j = Math.floor(z / 8);
    for (let di = -1; di <= 1; di++) for (let dj = -1; dj <= 1; dj++) {
      for (const o of this.hash.get((i + di) * 100000 + j + dj) || []) {
        if (o.kdo === a || (a.prorazi > 0 && o.auto)) continue;
        if ((o.x - x) ** 2 + (o.z - z) ** 2 < (o.r + 0.85) ** 2) return o;
      }
    }
    return null;
  }

  // ------------------------------------------------------------ jízda
  jed(a, dt) {
    const half = a.info.delka / 2, tmp = {};
    while (a.cesta.delka - a.s < 55) {
      const n = this.dalsi(a);
      if (!n) break;
      const V = this.d.useky[n[0]];
      this.pridej(a, n[0], n[1], (Math.random() * (n[1] ? V[5] : V[4])) | 0);
    }
    if (a.s > a.cesta.delka - 0.3) return false;
    const celo = a.s + half;
    let cil = a.vmaxU;
    if (!(a.cesta.delka - a.s > 40)) cil = Math.min(cil, Math.sqrt(Math.max(0, 6 * (a.cesta.delka - celo))) + 1);
    let semafor = false;
    while (a.pomalu.length && a.pomalu[0].do < a.s) a.pomalu.shift();
    for (const z of a.pomalu) cil = Math.min(cil, z.od > celo ? Math.sqrt(z.v * z.v + 4 * (z.od - celo)) : z.v);
    while (a.udalosti.length && a.udalosti[0].s < celo - 1.5) a.udalosti.shift();
    for (const e of a.udalosti) {
      const d = e.s - celo;
      if (d > 70) break;
      const brzdi = Math.sqrt(Math.max(0, 6 * (d - 0.4)));
      if (e.typ === 5) {
        const f = this.barva(e.k, e.g);
        if (f === 0 || f === 3 || (f === 1 && d > (a.v * a.v) / 7 + 0.5)) { cil = Math.min(cil, brzdi); semafor = d < 25; }
      } else if (e.typ === 3 && e.cekam < 1.2) {
        cil = Math.min(cil, brzdi);
        if (d < 1.5 && a.v < 0.3) e.cekam += dt;
      } else if (e.typ === 2 || e.typ === 4) {
        cil = Math.min(cil, 4.5 + Math.max(0, d) * 0.35);
        // dej přednost: někdo jiný je v křižovatce a jede napříč
        if (e.typ === 2 && d < 6 && d > -0.5 && a.prorazi <= 0 && this.auta.some((b) => b !== a && b.v > 1 && Math.hypot(b.x - e.x, b.z - e.z) < 11 && Math.abs(Math.sin(b.yaw - a.yaw)) > 0.6)) cil = 0;
      }
    }
    const dosah = half + 4 + (a.v * a.v) / 6;
    let hrac = false;
    for (let k = half + 1; k < dosah; k += 1.8) {
      a.cesta.bod(a.s + k, tmp);
      const o = this.prekazka(tmp.x, tmp.z, a);
      if (o) {
        cil = Math.min(cil, Math.sqrt(Math.max(0, 7 * (k - half - 2.2))));
        hrac = o.kdo === this.G.hrac;
        break;
      }
    }
    a.v += Math.max(-7 * dt, Math.min(2.2 * dt, cil - a.v));
    a.v = Math.max(0, a.v);
    a.s += a.v * dt;
    a.prorazi -= dt;
    if (a.v < 0.25 && !semafor) a.stoji += dt; else a.stoji = 0;
    if (a.stoji > 10) { a.prorazi = 4; a.stoji = 5; }
    a.klakson -= dt;
    if (hrac && a.v < 0.5 && a.klakson < 0 && a.stoji > 1.5) { a.klakson = 7; this.G.audio.hraj('auto/klakson', { hlas: 0.6 }); }
    return true;
  }

  umisti(a, dt) {
    const w = this.G.world, r = a.info.rozvor / 2, p = {}, q = {};
    a.cesta.bod(a.s + r, p); a.cesta.bod(a.s - r, q);
    const x = (p.x + q.x) / 2, z = (p.z + q.z) / 2, yaw = Math.atan2(p.z - q.z, p.x - q.x);
    const y = w.povrch(x, z, a.y !== undefined ? a.y + 1.5 : Infinity);
    a.otaceni = a.yaw === undefined || a.v < 0.3 ? 0 : uhel(yaw - a.yaw) / Math.max(0.02, a.v * dt);
    a.x = x; a.z = z; a.y = y; a.yaw = yaw;
    if (!a.naves) return;
    // návěs: čep jede s točnicí tahače, střed náprav se za ním vleče
    const nv = a.naves, c = Math.cos(yaw), s = Math.sin(yaw), kx = x + c * a.info.tocnice, kz = z + s * a.info.tocnice;
    if (a.ax === undefined) { a.ax = kx - c * nv.cepNaprava; a.az = kz - s * nv.cepNaprava; }
    const L = Math.hypot(kx - a.ax, kz - a.az) || 1, ux = (kx - a.ax) / L, uz = (kz - a.az) / L;
    a.ax = kx - ux * nv.cepNaprava; a.az = kz - uz * nv.cepNaprava;
    a.nx = kx - ux * nv.cep; a.nz = kz - uz * nv.cep; a.nyaw = Math.atan2(uz, ux);
    a.ny = w.povrch(a.nx, a.nz, y + 1.5);
  }

  // ------------------------------------------------------------ zaparkovaná auta
  parkujSkupinu(klic, mista) {
    const G = this.G, out = [];
    for (const [x, z, yaw, r] of mista) {
      if (G.world.teren(x, z) === null) return;           // zkusíme později
      const y = G.world.povrch(x, z);
      const c = Math.cos(yaw), s = Math.sin(yaw);
      if (G.world.kolize(x + c * 1.4, z + s * 1.4, 1, y + 0.4) || G.world.kolize(x - c * 1.4, z - s * 1.4, 1, y + 0.4)) continue;
      const model = G.auta.nahodne(h2(r, 1)), hex = G.auta.barva(h2(r, 2));
      out.push({ klic, x, y, z, yaw, model, hex, barva: new THREE.Color(hex), info: G.auta.info(model) });
    }
    this.parky.set(klic, out);
  }
  obnovParky(x, z) {
    const G = this.G;
    const bl = new Set();
    // velká parkoviště
    G.mesto.meta.parkoviste.forEach((p, i) => {
      const [px, pz, mist, fl] = p;
      if (fl & 6 || Math.hypot(px - x, pz - z) > 260) return;
      const klic = 'p' + i;
      bl.add(klic);
      if (this.parky.has(klic)) return;
      const n = G.mesto.nejblizsi(px, pz, (h) => h.fl & 1, 200);
      const hr = n ? n.h.pts : null;
      const a = n ? Math.atan2(hr[n.i * 2 + 3] - hr[n.i * 2 + 1], hr[n.i * 2 + 2] - hr[n.i * 2]) : 0;
      const c = Math.cos(a), s = Math.sin(a), mista = [];
      const max = Math.min(40, Math.round(mist * 0.6));
      for (const rada of [0, 1, -1, 2, -2]) for (let k = -5; k <= 5 && mista.length < max; k++) {
        const u = k * 2.6, v = rada * 8;
        const mx = px + c * u - s * v, mz = pz + s * u + c * v;
        const r = i * 977 + rada * 31 + k;
        const u2 = G.mesto.nejblizsi(mx, mz, (h) => h.fl & 1 && h.cls <= 4, 40);
        if (h2(r, 3) < 0.7 && !(u2 && u2.d < 7)) mista.push([mx, mz, a + Math.PI / 2 * (h2(r, 4) < 0.5 ? 1 : -1), r]);
      }
      this.parkujSkupinu(klic, mista);
    });
    // podél vedlejších ulic, napůl na chodníku
    for (const i of this.useky(x, z, 170)) {
      const U = this.d.useky[i];
      if (U[2] > 40 || U[12] & 3 || U[3] < 55 || U[3] > 130) continue;
      const p = this.pts[i];
      if (Math.hypot(p[0] - x, p[1] - z) > 230) continue;
      const klic = 'u' + i;
      bl.add(klic);
      if (this.parky.has(klic)) continue;
      const cara = new Cesta();
      // jednosměrka vzad se prochází pozpátku, aby auta stála po směru jízdy
      const zpet = !U[4] && U[5] > 0, n = p.length / 2;
      for (let k = 0; k < n; k++) { const j = zpet ? n - 1 - k : k; cara.pridej(p[j * 2], p[j * 2 + 1]); }
      const o = U[3] / 20 + 0.25, mista = [], a = {}, b = {};
      for (let s = 9; s < cara.delka - 9; s += 5.8) {
        const r = i * 131 + Math.round(s);
        if (h2(r, 5) > 0.3) continue;
        cara.bod(s - 1, a); cara.bod(s + 1, b);
        const yaw = Math.atan2(b.z - a.z, b.x - a.x);
        mista.push([(a.x + b.x) / 2 - Math.sin(yaw) * o, (a.z + b.z) / 2 + Math.cos(yaw) * o, yaw, r]);
      }
      this.parkujSkupinu(klic, mista);
    }
    this.blizko = [];
    for (const k of bl) for (const v of this.parky.get(k) || []) if (!v.pryc && Math.hypot(v.x - x, v.z - z) < 200) this.blizko.push(v);
    if (this.parky.size > 900) for (const k of this.parky.keys()) if (!bl.has(k)) this.parky.delete(k);
  }

  vytlac(x, z, r) {
    const V = this.G.vytlacAuto;
    for (const a of this.auta) {
      if (a.yaw === undefined || Math.abs(a.x - x) > 18 || Math.abs(a.z - z) > 18) continue;
      const q = V({ x: a.x, z: a.z, yaw: a.yaw, auto: a }, x, z, r) || (a.naves && V({ x: a.nx, z: a.nz, yaw: a.nyaw, auto: { info: a.naves } }, x, z, r));
      if (q) { if (this.G.hrac.rezim === 'auto') { a.v = 0; a.stoji = 0; } return q; }
    }
    for (const a of this.blizko) {
      if (a.pryc || Math.abs(a.x - x) > 5 || Math.abs(a.z - z) > 5) continue;
      const q = V({ x: a.x, z: a.z, yaw: a.yaw, auto: a }, x, z, r);
      if (q) return q;
    }
    for (const v of this.pujcena) if (!v.obsazeno) { const q = V(v, x, z, r); if (q) return q; }
    return null;
  }

  // ------------------------------------------------------------ půjčení
  pujcit(p) {
    const G = this.G;
    p.pryc = true;
    this.blizko = this.blizko.filter((q) => q !== p);
    const auto = G.auta.vytvor(p.model, p.hex);
    auto.root.position.set(p.x, p.y, p.z);
    auto.root.rotation.set(0, -p.yaw, 0);
    G.scene.add(auto.root);
    const v = { auto, x: p.x, z: p.z, yaw: p.yaw, obsazeno: false, vmax: 44 };
    this.pujcena.push(v);
    while (this.pujcena.length > 4) { const s = this.pujcena.shift(); s.auto.zrus(); }
    G.hrac.nastupAuto(v);
  }
  nabidky() {
    const G = this.G, h = G.hrac;
    if (h.rezim !== 'pesky') return;
    for (const v of this.pujcena) {
      const d = Math.hypot(v.x - h.x, v.z - h.z);
      if (d < 3.6) G.hud.nabidni(d, 'Nastoupit do auta', () => h.nastupAuto(v));
    }
    let nej = null, nd = 3.2;
    for (const p of this.blizko) {
      const d = Math.hypot(p.x - h.x, p.z - h.z);
      if (d < nd) { nd = d; nej = p; }
    }
    if (nej) G.hud.nabidni(nd + 0.5, `Půjčit auto: ${nej.info.nazev}`, () => this.pujcit(nej));
  }

  // ------------------------------------------------------------ snímek
  // za zády se nic nekreslí
  vidi(x, y, z) {
    const p = this.G.lide.dav?.pohled;
    if (!p) return true;
    this.koule.center.set(x, y + 1, z);
    return p.intersectsSphere(this.koule);
  }
  update(dt) {
    const G = this.G, h = G.hrac, cam = G.camera.position;
    if (!G.world.tiles.size) return;
    this.t -= dt;
    if (this.t <= 0) {
      this.t = 1;
      this.obnovParky(h.x, h.z);
    }
    this.tSpawn -= dt;
    if (this.tSpawn <= 0) { this.tSpawn = 0.5; this.doplnit(h.x, h.z); }
    this.sestavPrekazky();
    this.hromadne.zacni();
    let nej = null, nd = 35;
    const max = [0, 26, 48][USPORNE ? Math.min(1, save.nast.doprava ?? 2) : save.nast.doprava ?? 2] / (USPORNE ? 2 : 1);
    for (let i = this.auta.length - 1; i >= 0; i--) {
      const a = this.auta[i];
      const d = Math.hypot(a.x - h.x, a.z - h.z);
      if (d > 340 || i >= max || (a.stoji >= 5 && a.prorazi <= 0 && d > 80) || !this.jed(a, dt)) { this.odeber(i); continue; }
      this.umisti(a, dt);
      const dc = Math.hypot(a.x - cam.x, a.z - cam.z);
      if (dc < 40 && !a.auto) {
        a.auto = G.auta.vytvor(a.model, a.hex); G.scene.add(a.auto.root);
        if (a.naves) { a.autoN = G.auta.vytvor(a.naves.id, a.hexN); G.scene.add(a.autoN.root); }
      } else if (a.auto && dc > 55) { a.auto.zrus(); a.autoN?.zrus(); a.auto = a.autoN = null; }
      const kresli = (auto, model, x, y, z, yaw, rejd, barva) => {
        if (auto?.near) {
          auto.root.position.set(x, y, z);
          auto.root.rotation.set(0, -yaw, 0);
          auto.toc(a.v * dt, rejd);
          auto.lod(dc);
        } else if (dc < (USPORNE ? 200 : 420) && this.vidi(x, y, z)) this.hromadne.pridej(model, dc < 90 ? 'lod1' : 'lod2', matice(x, y, z, yaw, 0, this.m), barva);
      };
      kresli(a.auto, a.model, a.x, a.y, a.z, a.yaw, Math.max(-0.6, Math.min(0.6, Math.atan(a.info.rozvor * a.otaceni))), a.barva);
      if (a.naves) kresli(a.autoN, a.naves.id, a.nx, a.ny, a.nz, a.nyaw, 0, a.barvaN);
      if (d < nd && a.v > 1) { nd = d; nej = a; }
    }
    for (const p of this.blizko) {
      const dc = Math.hypot(p.x - cam.x, p.z - cam.z);
      this.hromadne.pridej(p.model, dc < 70 ? 'lod1' : 'lod2', matice(p.x, p.y, p.z, p.yaw, 0, this.m), p.barva);
    }
    for (const v of this.pujcena) if (!v.obsazeno) v.auto.lod(Math.hypot(v.x - cam.x, v.z - cam.z));
    this.hromadne.hotovo();
    G.audio.smycka('dop:valeni', 'auto/valeni', nej ? Math.max(0, 1 - nd / 35) * Math.min(1, nej.v / 10) * 0.7 : 0, nej ? 0.8 + nej.v / 30 : 1);

    // semafory v okolí
    this.tSem -= dt;
    if (this.tSem <= 0 || Math.hypot(h.x - (this.sx ?? 1e9), h.z - this.sz) > 50) {
      this.tSem = 4; this.sx = h.x; this.sz = h.z;
      const l = this.navestidla.filter((n) => Math.abs(n.x - h.x) < 230 && Math.abs(n.z - h.z) < 230 && G.world.teren(n.x, n.z) !== null);
      l.sort((a, b) => Math.hypot(a.x - h.x, a.z - h.z) - Math.hypot(b.x - h.x, b.z - h.z));
      this.semafory.postav(l, G.world);
      this.tSvetla = 0;
    }
    this.tSvetla -= dt;
    if (this.tSvetla <= 0) { this.tSvetla = 0.3; this.semafory.sviti((k, g) => this.barva(k, g)); }
    this.nabidky();
  }
}
