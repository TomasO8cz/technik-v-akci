// Správa dlaždic: načítání ve workeru, výroba meshů, dotazy na výšku povrchu a kolize.
import { USPORNE } from '../core/vykon.js';
import * as THREE from 'three';
import { rozdelGeometrii, rozdelInstance } from './vyrez.js';
import * as MAT from './materials.js';
import { Props } from './props.js';
import { vPlosce } from './chodniky.js';

export const T = 500;
const N = 51;

export class World {
  constructor(scene, { tiles, index, meta, koleje, workerURL }) {
    this.scene = scene;
    this.data = tiles;
    this.index = index;
    this.meta = meta;
    this.tiles = new Map();
    this.fronta = [];
    this.props = new Props();
    this.nextId = 1;
    this.cekaji = new Map();
    this.plny = 650;          // poloměr plných detailů [m]
    this.dal = 1600;          // poloměr zjednodušených dlaždic
    this.nast = { stiny: true };
    const n = Math.max(1, Math.min(3, (navigator.hardwareConcurrency || 4) - 2));
    this.workeri = [];
    const barvyObch = ['#2e7d32', '#1565c0', '#6a1b9a', '#2e7d32', '#8e2b1f', '#5d4037', '#e65100', '#283593', '#c9a227', '#6d3b5e', '#a0662a', '#b23a6f', '#37474f', '#00695c', '#4e342e', '#455a64', '#546e7a', '#2e3b4e', '#7b1fa2', '#b71c1c', '#795548', '#263238'];
    for (let i = 0; i < n; i++) {
      const w = new Worker(workerURL);
      w.onmessage = (e) => this.hotovo(e.data);
      w.postMessage({ typ: 'init', zdi: meta.zdi, obchody: meta.obchody, barvyObchodu: barvyObch });
      w.volny = 2;
      this.workeri.push(w);
    }
    // tramvajové koleje rozdělené po dlaždicích
    this.tramT = new Map();
    for (const h of koleje.h) {
      const p = h.pts;
      const uz = new Set();
      for (let i = 0; i < p.length; i += 3) uz.add(`${Math.floor(p[i] / T)},${Math.floor(p[i + 1] / T)}`);
      for (const k of uz) {
        const [tx, tz] = k.split(',').map(Number);
        const x0 = tx * T - 15, z0 = tz * T - 15, x1 = x0 + T + 30, z1 = z0 + T + 30;
        let kus = [];
        const konec = () => { if (kus.length >= 6) { if (!this.tramT.has(k)) this.tramT.set(k, []); this.tramT.get(k).push(kus); } kus = []; };
        for (let i = 0; i < p.length; i += 3) {
          if (p[i] >= x0 && p[i] < x1 && p[i + 1] >= z0 && p[i + 1] < z1) kus.push(p[i], p[i + 1], p[i + 2]);
          else konec();
        }
        konec();
      }
    }
    this.mrizka = [N, N];
  }

  klic(tx, tz) { return `${tx},${tz}`; }

  // ------------------------------------------------------------ streamování
  update(x, z, vpred) {
    const chci = [];
    const R = Math.ceil(this.dal / T) + 1;
    const cx = Math.floor(x / T), cz = Math.floor(z / T);
    for (let i = -R; i <= R; i++) {
      for (let j = -R; j <= R; j++) {
        const tx = cx + i, tz = cz + j, k = this.klic(tx, tz);
        if (!this.index[k]) continue;
        const dx = Math.max(tx * T - x, 0, x - (tx + 1) * T), dz = Math.max(tz * T - z, 0, z - (tz + 1) * T);
        const d = Math.hypot(dx, dz);
        let lite = null;
        if (d < this.plny) lite = false;
        else if (d < this.dal) lite = true;
        if (lite === null) continue;
        const t = this.tiles.get(k);
        // hystereze: plnou dlaždici nezjednodušovat hned
        if (t && t.lite === false && lite && d < this.plny + 250) { t.potreba = true; continue; }
        if (t) t.potreba = true;
        if (!t || t.lite !== lite) chci.push({ k, tx, tz, lite, d: d + (lite ? 2000 : 0) - (vpred ? ((tx + 0.5) * T - x) * vpred[0] + ((tz + 0.5) * T - z) * vpred[1] : 0) * 0.3 });
      }
    }
    this.chybi = chci.length;                    // dlaždic v dohledu, které ještě nestojí
    chci.sort((a, b) => a.d - b.d);
    for (const c of chci) {
      if (this.cekaji.has(c.k)) continue;
      const w = this.workeri.reduce((a, b) => (a.volny >= b.volny ? a : b));
      if (w.volny <= 0) break;
      w.volny--;
      const [off, len] = this.index[c.k];
      const bytes = this.data.slice(off, off + len);
      const id = this.nextId++;
      this.cekaji.set(c.k, { id, w, ...c });
      w.postMessage({ id, tx: c.tx, tz: c.tz, lite: c.lite, bytes, tram: this.tramT.get(c.k) || [] }, [bytes.buffer]);
    }
    // uvolnit daleké
    for (const [k, t] of this.tiles) {
      if (t.potreba) { t.potreba = false; continue; }
      const dx = Math.max(t.tx * T - x, 0, x - (t.tx + 1) * T), dz = Math.max(t.tz * T - z, 0, z - (t.tz + 1) * T);
      if (Math.hypot(dx, dz) > this.dal + 250) { this.zrus(t); this.tiles.delete(k); }
    }
    // stromy dál než 220 m dostanou jednodušší korunu (přepíná se po dílech, dvakrát za sekundu stačí)
    if ((this.lodCas = (this.lodCas || 0) + 1) % 30 === 0) {
      for (const t of this.tiles.values()) {
        if (t.lite) continue;
        for (const o of t.group.children) {
          const l = o.userData.lod;
          if (!l) continue;
          if (!o.boundingSphere) o.computeBoundingSphere();
          const s = o.boundingSphere, daleko = Math.hypot(t.tx * T + s.center.x - x, t.tz * T + s.center.z - z) - s.radius > 220;
          o.geometry = l[daleko ? 1 : 0];
        }
      }
    }
    // stíny jen poblíž
    for (const t of this.tiles.values()) {
      const dx = (t.tx + 0.5) * T - x, dz = (t.tz + 0.5) * T - z;
      const blizko = !t.lite && Math.abs(dx) < 420 && Math.abs(dz) < 420;
      if (t.blizko !== blizko) {
        t.blizko = blizko;
        t.group.traverse((o) => { if (o.userData.vrha) o.castShadow = blizko; });
      }
    }
  }

  zbyvaPlnych(x, z, r = 150) {
    let n = 0;
    for (let tx = Math.floor((x - r) / T); tx <= Math.floor((x + r) / T); tx++) {
      for (let tz = Math.floor((z - r) / T); tz <= Math.floor((z + r) / T); tz++) {
        const k = this.klic(tx, tz);
        if (!this.index[k]) continue;
        const t = this.tiles.get(k);
        if (!t || t.lite) n++;
      }
    }
    return n;
  }

  hotovo(m) {
    let key, job;
    for (const [k, j] of this.cekaji) if (j.id === m.id) { key = k; job = j; break; }
    if (!job) return;
    job.w.volny++;
    this.cekaji.delete(key);
    if (m.chyba) { console.error('dlaždice', key, m.chyba); return; }
    this.fronta.push({ key, job, v: m.vysledek });
  }

  // vytvoření meshů (nejvýš jedna dlaždice za snímek, ať se hra necuká)
  zpracujFrontu() {
    const f = this.fronta.shift();
    if (!f) return;
    const { key, job, v } = f;
    const stary = this.tiles.get(key);
    if (stary) this.zrus(stary);
    this.tiles.set(key, this.postav(job.tx, job.tz, job.lite, v));
  }

  postav(tx, tz, lite, v) {
    const ox = tx * T, oz = tz * T;
    const g = new THREE.Group();
    g.position.set(ox, 0, oz);
    const t = { tx, tz, lite, group: g, h: v.h, textury: [], potreba: true, kolize: v.kolize, vozovky: v.vozovky, plosky: v.plosky, paluby: v.paluby, obchody: v.obchody, lampy: v.lampy, veci: v.veci, stromy: v.stromy };

    // terén
    const pos = new Float32Array(N * N * 3), uv = new Float32Array(N * N * 2), idx = new Uint16Array((N - 1) * (N - 1) * 6);
    for (let i = 0, p = 0; i < N; i++) for (let j = 0; j < N; j++, p++) {
      pos[p * 3] = j * 10; pos[p * 3 + 1] = v.h[p]; pos[p * 3 + 2] = i * 10;
      uv[p * 2] = j / (N - 1); uv[p * 2 + 1] = i / (N - 1);
    }
    let k = 0;
    for (let i = 0; i < N - 1; i++) for (let j = 0; j < N - 1; j++) {
      const a = i * N + j, b = a + 1, c = a + N, d = c + 1;
      idx[k++] = a; idx[k++] = c; idx[k++] = b; idx[k++] = b; idx[k++] = c; idx[k++] = d;
    }
    const tg = new THREE.BufferGeometry();
    tg.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    tg.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
    tg.setIndex(new THREE.BufferAttribute(idx, 1));
    tg.computeVertexNormals();
    const tex = new THREE.Texture(v.tex);
    tex.flipY = false;
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = USPORNE ? 1 : 8;
    tex.needsUpdate = true;
    t.textury.push(tex);
    const matTerenu = MAT.teren(tex);
    rozdelGeometrii(tg).forEach((geo, i) => {
      const teren = new THREE.Mesh(geo, matTerenu);
      teren.receiveShadow = true;
      if (!i) teren.userData.vlastniMaterial = true;
      g.add(teren);
    });

    const mesh = (data, mat, atributy, normalyNahoru, stin) => {
      if (!data) return null;
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.BufferAttribute(data.pos, 3));
      for (const [jm, klic, n] of atributy) {
        const a = data[klic];
        geo.setAttribute(jm, new THREE.BufferAttribute(a, n));
      }
      if (normalyNahoru) {
        const nn = new Float32Array(data.pos.length);
        for (let i = 1; i < nn.length; i += 3) nn[i] = 1;
        geo.setAttribute('normal', new THREE.BufferAttribute(nn, 3));
      }
      geo.setIndex(new THREE.BufferAttribute(data.idx, 1));
      for (const dil of rozdelGeometrii(geo)) {
        if (!dil.boundingSphere) dil.computeBoundingSphere();
        const m = new THREE.Mesh(dil, mat);
        m.receiveShadow = true;
        if (stin) m.userData.vrha = true;
        g.add(m);
      }
    };
    if (v.budovy.idx.length) mesh(v.budovy, MAT.domy, [['normal', 'nor', 3], ['color', 'col', 3], ['auv', 'auv', 4], ['ast', 'ast', 2]], false, true);
    const pas = [['uv', 'uv', 2], ['kind', 'kind', 4]];
    mesh(v.silnice, MAT.silnice, [...pas, ['mez', 'mez', 1]], true);
    mesh(v.chodnik, MAT.chodnik, [['normal', 'nor', 3], ['uv', 'uv', 2], ['druh', 'druh', 1]], false);
    mesh(v.prechody, MAT.prechody, pas, true);
    mesh(v.vlaky, MAT.vlaky, pas, true);
    mesh(v.luzko, MAT.luzko, pas, true);
    mesh(v.tram, MAT.kolejnice, pas, true);
    mesh(v.stavba, MAT.stavba, [['normal', 'nor', 3], ['color', 'col', 3]], false, true);
    mesh(v.plot, MAT.plot, [['normal', 'nor', 3], ['color', 'col', 3], ['uv', 'uv', 2]], false);
    if (v.stity) {
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.BufferAttribute(v.stity.pos, 3));
      geo.setAttribute('uv', new THREE.BufferAttribute(v.stity.uv, 2));
      geo.setIndex(new THREE.BufferAttribute(v.stity.idx, 1));
      const mats = v.stity.atlasy.map((b, i) => {
        const tx2 = new THREE.Texture(b); tx2.flipY = false; tx2.colorSpace = THREE.SRGBColorSpace; tx2.needsUpdate = true; tx2.anisotropy = 4;
        t.textury.push(tx2);
        const s = v.stity.skupiny[i];
        geo.addGroup(s[0], s[1], i);
        return new THREE.MeshBasicMaterial({ map: tx2, side: THREE.DoubleSide, toneMapped: false, color: 0xdddddd });
      });
      const m = new THREE.Mesh(geo, mats);
      m.userData.vlastniMaterial = true;
      m.userData.stity = true;
      g.add(m);
    }
    this.props.pridej(g, t);
    rozdelInstance(g);
    this.indexKolizi(t);
    this.scene.add(g);
    return t;
  }

  zrus(t) {
    this.scene.remove(t.group);
    t.group.traverse((o) => {
      if (o.isInstancedMesh) { o.dispose(); return; }
      if (o.geometry && !o.userData.sdilene) o.geometry.dispose();
      if (o.userData.vlastniMaterial) for (const m of [].concat(o.material)) m.dispose();
    });
    for (const x of t.textury) { x.image?.close?.(); x.dispose(); }
  }

  // jak hluboko je bod ve vozovce [m] (0 = není na silnici); rezerva = kolik od obrubníku ještě vadí
  naVozovce(x, z, rezerva = 0) {
    let nej = 0;
    const videno = new Set();
    for (const [ox, oz] of [[0, 0], [-12, 0], [12, 0], [0, -12], [0, 12]]) {
      const t = this.dlazdice(x + ox, z + oz);
      if (!t || videno.has(t) || !t.vozovky) continue;
      videno.add(t);
      const s = t.vozovky;
      for (let i = 0; i < s.length; i += 5) {
        const ax = s[i], az = s[i + 1], dx = s[i + 2] - ax, dz = s[i + 3] - az, r = s[i + 4] + rezerva;
        if (x < Math.min(ax, ax + dx) - r || x > Math.max(ax, ax + dx) + r || z < Math.min(az, az + dz) - r || z > Math.max(az, az + dz) + r) continue;
        const u = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz || 1)));
        const v = r - Math.hypot(x - ax - dx * u, z - az - dz * u);
        if (v > nej) nej = v;
      }
    }
    return nej;
  }

  // bod posunutý ke kraji, když leží ve vozovce (sloupy semaforů a zastávek)
  mimoVozovky(x, z, odstup = 0.35) {
    for (let kolo = 0; kolo < 5; kolo++) {
      let hl = 0.001, kam = null;
      const videno = new Set();
      for (const [ox, oz] of [[0, 0], [-12, 0], [12, 0], [0, -12], [0, 12]]) {
        const t = this.dlazdice(x + ox, z + oz);
        if (!t || videno.has(t) || !t.vozovky) continue;
        videno.add(t);
        const s = t.vozovky;
        for (let i = 0; i < s.length; i += 5) {
          const ax = s[i], az = s[i + 1], dx = s[i + 2] - ax, dz = s[i + 3] - az, r = s[i + 4] + odstup;
          if (x < Math.min(ax, ax + dx) - r || x > Math.max(ax, ax + dx) + r || z < Math.min(az, az + dz) - r || z > Math.max(az, az + dz) + r) continue;
          const u = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz || 1)));
          const vx = x - ax - dx * u, vz = z - az - dz * u, v = Math.hypot(vx, vz), L = Math.hypot(dx, dz) || 1;
          if (r - v > hl) { hl = r - v; kam = v > 0.05 ? [vx / v, vz / v] : [-dz / L, dx / L]; }
        }
      }
      if (!kam) return [x, z];
      x += kam[0] * (hl + 0.03); z += kam[1] * (hl + 0.03);
    }
    return null;
  }

  // ------------------------------------------------------------ výšky
  dlazdice(x, z) { return this.tiles.get(this.klic(Math.floor(x / T), Math.floor(z / T))); }

  teren(x, z) {
    const t = this.dlazdice(x, z);
    if (!t) return null;
    let fx = (x - t.tx * T) / 10, fz = (z - t.tz * T) / 10;
    const j = Math.max(0, Math.min(N - 2, Math.floor(fx))), i = Math.max(0, Math.min(N - 2, Math.floor(fz)));
    fx -= j; fz -= i;
    const h = t.h, a = h[i * N + j], b = h[i * N + j + 1], c = h[(i + 1) * N + j], d = h[(i + 1) * N + j + 1];
    return fx + fz <= 1 ? a + (b - a) * fx + (c - a) * fz : d + (c - d) * (1 - fx) + (b - d) * (1 - fz);
  }

  // o kolik je v bodě vyvýšený chodník nad terénem (0 = žádný tu není)
  chodnik(x, z) {
    const t = this.dlazdice(x, z);
    if (!t || !t.plosky) return 0;
    const p = t.plosky;
    if (!t.plochy) {
      const m = (t.plochy = new Map());
      for (let i = 0; i < p.length; i += 10) {
        const x0 = Math.floor(Math.min(p[i], p[i + 2], p[i + 4], p[i + 6]) / 8), x1 = Math.floor(Math.max(p[i], p[i + 2], p[i + 4], p[i + 6]) / 8);
        const z0 = Math.floor(Math.min(p[i + 1], p[i + 3], p[i + 5], p[i + 7]) / 8), z1 = Math.floor(Math.max(p[i + 1], p[i + 3], p[i + 5], p[i + 7]) / 8);
        for (let a = x0; a <= x1; a++) for (let b = z0; b <= z1; b++) {
          const k = a * 100003 + b, l = m.get(k);
          if (l) l.push(i); else m.set(k, [i]);
        }
      }
    }
    for (const i of t.plochy.get(Math.floor(x / 8) * 100003 + Math.floor(z / 8)) || []) {
      const h = vPlosce(p, i, x, z);
      if (h !== null) return h;
    }
    return 0;
  }

  // nejvyšší povrch (terén, chodník nebo mostovka), který není výš než yRef + schod
  povrch(x, z, yRef = Infinity, schod = 1.3) {
    let y = this.teren(x, z);
    if (y === null) y = this.posledni ?? 250; else this.posledni = y;
    y += this.chodnik(x, z);
    const tx = Math.floor(x / T), tz = Math.floor(z / T);
    let nej = y <= yRef + schod ? y : -Infinity;
    for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) {
      if (a && b) continue;
      const t = this.tiles.get(this.klic(tx + a, tz + b));
      if (!t || !t.paluby.length) continue;
      const p = t.paluby;
      for (let i = 0; i < p.length; i += 7) {
        const ax = p[i], ay = p[i + 1], az = p[i + 2], bx = p[i + 3], by = p[i + 4], bz = p[i + 5], hw = p[i + 6];
        const dx = bx - ax, dz = bz - az, L2 = dx * dx + dz * dz || 1;
        let s = ((x - ax) * dx + (z - az) * dz) / L2;
        if (s < -0.02 || s > 1.02) continue;
        s = Math.max(0, Math.min(1, s));
        const qx = ax + dx * s - x, qz = az + dz * s - z;
        if (qx * qx + qz * qz > hw * hw) continue;
        const h = ay + (by - ay) * s;
        if (h <= yRef + schod && h > nej) nej = h;
      }
    }
    return nej === -Infinity ? y : nej;
  }

  // ------------------------------------------------------------ kolize (svislé stěny jako úsečky)
  indexKolizi(t) {
    const k = t.kolize, m = new Map();
    for (let i = 0; i < k.length; i += 6) {
      const x0 = Math.floor(Math.min(k[i], k[i + 2]) / 8), x1 = Math.floor(Math.max(k[i], k[i + 2]) / 8);
      const z0 = Math.floor(Math.min(k[i + 1], k[i + 3]) / 8), z1 = Math.floor(Math.max(k[i + 1], k[i + 3]) / 8);
      if ((x1 - x0) * (z1 - z0) > 400) continue;
      for (let a = x0; a <= x1; a++) for (let b = z0; b <= z1; b++) {
        const key = a * 100003 + b;
        let l = m.get(key);
        if (!l) m.set(key, (l = []));
        l.push(i);
      }
    }
    t.mrizka = m;
  }

  // vytlačí kruh (x,z,r) ve výšce y ze stěn; vrací {x,z,nx,nz} posun nebo null
  kolize(x, z, r, y) {
    let px = x, pz = z, nx = 0, nz = 0, narazil = false;
    for (let iter = 0; iter < 3; iter++) {
      let zmena = false;
      const tx = Math.floor(px / T), tz = Math.floor(pz / T);
      for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) {
        const t = this.tiles.get(this.klic(tx + a, tz + b));
        if (!t || !t.mrizka) continue;
        const cx = Math.floor(px / 8), cz = Math.floor(pz / 8);
        for (let gx = cx - 1; gx <= cx + 1; gx++) for (let gz = cz - 1; gz <= cz + 1; gz++) {
          const l = t.mrizka.get(gx * 100003 + gz);
          if (!l) continue;
          const k = t.kolize;
          for (const i of l) {
            if (y > k[i + 5] - 0.2 || y + 1.7 < k[i + 4]) continue;
            const ax = k[i], az = k[i + 1], dx = k[i + 2] - ax, dz = k[i + 3] - az;
            const L2 = dx * dx + dz * dz || 1;
            const s = Math.max(0, Math.min(1, ((px - ax) * dx + (pz - az) * dz) / L2));
            let qx = px - ax - dx * s, qz = pz - az - dz * s;
            let d = Math.hypot(qx, qz);
            if (d >= r) continue;
            if (d < 1e-4) { qx = -dz; qz = dx; d = Math.hypot(qx, qz); qx /= d; qz /= d; d = 0; } else { qx /= d; qz /= d; }
            px += qx * (r - d); pz += qz * (r - d);
            nx = qx; nz = qz; narazil = true; zmena = true;
          }
        }
      }
      // kmeny stromů a sloupy
      const t = this.dlazdice(px, pz);
      if (t && t.prekazky) {
        const p = t.prekazky;
        for (let i = 0; i < p.length; i += 4) {
          const dx = px - p[i], dz = pz - p[i + 1], rr = r + p[i + 2];
          if (Math.abs(dx) > rr || Math.abs(dz) > rr) continue;
          const d = Math.hypot(dx, dz);
          if (d >= rr || d < 1e-4) continue;
          nx = dx / d; nz = dz / d;
          px += nx * (rr - d); pz += nz * (rr - d);
          narazil = true; zmena = true;
        }
      }
      if (!zmena) break;
    }
    return narazil ? { x: px, z: pz, nx, nz } : null;
  }

  // úsečka protíná stěnu? (kamera)
  paprsek(ax, az, ay, bx, bz, by) {
    let best = 1;
    const tx = Math.floor(ax / T), tz = Math.floor(az / T);
    const rx = bx - ax, rz = bz - az;
    const x0 = Math.floor(Math.min(ax, bx) / 8), x1 = Math.floor(Math.max(ax, bx) / 8);
    const z0 = Math.floor(Math.min(az, bz) / 8), z1 = Math.floor(Math.max(az, bz) / 8);
    for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) {
      const t = this.tiles.get(this.klic(tx + a, tz + b));
      if (!t || !t.mrizka) continue;
      for (let gx = x0; gx <= x1; gx++) for (let gz = z0; gz <= z1; gz++) {
        const l = t.mrizka.get(gx * 100003 + gz);
        if (!l) continue;
        const k = t.kolize;
        for (const i of l) {
          const cx = k[i], cz = k[i + 1], sx = k[i + 2] - cx, sz = k[i + 3] - cz;
          const den = rx * sz - rz * sx;
          if (Math.abs(den) < 1e-6) continue;
          const u = ((cx - ax) * sz - (cz - az) * sx) / den, v = ((cx - ax) * rz - (cz - az) * rx) / den;
          if (u > 0 && u < best && v >= 0 && v <= 1) {
            const y = ay + (by - ay) * u;
            if (y < k[i + 5] && y > k[i + 4]) best = u;
          }
        }
      }
    }
    return best;
  }

  noc(n) {
    this.props.noc(n);
    for (const t of this.tiles.values()) t.group.traverse((o) => { if (o.userData.stity) for (const m of o.material) m.color.setScalar(0.85 - 0.25 * n + 0.3 * n); });
  }
}
