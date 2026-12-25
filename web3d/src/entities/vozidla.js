// Modely vozů DPMB: karoserie po článcích, točící se kola, interiér, dveře a displeje.
import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';

// co je vidět v otevřených dveřích: schody, tyč a tlumené světlo uvnitř
function obrazDveri() {
  const c = document.createElement('canvas'); c.width = 64; c.height = 128;
  const g = c.getContext('2d');
  const p = g.createLinearGradient(0, 0, 0, 128);
  p.addColorStop(0, '#59636d'); p.addColorStop(0.55, '#2b3138'); p.addColorStop(1, '#14181d');
  g.fillStyle = p; g.fillRect(0, 0, 64, 128);
  g.fillStyle = '#e8eef2'; g.fillRect(6, 3, 52, 3);
  g.fillStyle = '#d9a400'; g.fillRect(31, 14, 3, 88); g.fillRect(8, 46, 2, 44); g.fillRect(54, 46, 2, 44);
  for (let i = 0; i < 2; i++) { g.fillStyle = '#4a5056'; g.fillRect(0, 100 + i * 14, 64, 9); g.fillStyle = '#e0b000'; g.fillRect(0, 100 + i * 14, 64, 2); }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

export class Modely {
  constructor(bin) {
    this.h = bin.json;
    this.data = bin.data;
    this.cache = new Map();
    this.mat = {
      lak: new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.38, metalness: 0.15, side: THREE.DoubleSide }),
      sklo: new THREE.MeshStandardMaterial({ color: 0x3c5560, roughness: 0.05, metalness: 0.4, transparent: true, opacity: 0.34, side: THREE.DoubleSide, depthWrite: false }),
      svitici: new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.DoubleSide }),
      uvnitr: new THREE.MeshLambertMaterial({ vertexColors: true, emissive: 0x222222 }),
      otvor: new THREE.MeshBasicMaterial({ map: obrazDveri() }),
      kridlo: new THREE.MeshStandardMaterial({ color: 0x6f8f9e, roughness: 0.1, metalness: 0.3, transparent: true, opacity: 0.55, side: THREE.DoubleSide }),
    };
  }
  vyber(typ, klic) {
    const v = this.h.vozy.filter((x) => x.typ === typ);
    const celkem = v.reduce((s, x) => s + x.vaha, 0);
    let r = ((klic * 2654435761) >>> 0) / 4294967296 * celkem;
    return (v.find((x) => (r -= x.vaha) <= 0) || v[0]).id;
  }
  info(id) { return this.h.vozy.find((v) => v.id === id); }
  delka(v) { return v.clanky.reduce((s, c) => s + c.delka + c.mezera, 0); }

  geometrie(cast, barva) {
    const d = this.data;
    const p = new Int16Array(d.buffer.slice(d.byteOffset + cast.p, d.byteOffset + cast.p + cast.v * 6));
    const n = new Int8Array(d.buffer.slice(d.byteOffset + cast.n, d.byteOffset + cast.n + cast.v * 4));
    const t = cast.w === 2 ? new Uint16Array(d.buffer.slice(d.byteOffset + cast.t, d.byteOffset + cast.t + cast.i * 2)) : new Uint32Array(d.buffer.slice(d.byteOffset + cast.t, d.byteOffset + cast.t + cast.i * 4));
    const pos = new Float32Array(cast.v * 3), nor = new Float32Array(cast.v * 3), col = new Float32Array(cast.v * 3);
    for (let i = 0; i < cast.v; i++) for (let k = 0; k < 3; k++) {
      pos[i * 3 + k] = p[i * 3 + k] / 500;
      nor[i * 3 + k] = n[i * 4 + k] / 127;
      col[i * 3 + k] = barva[k === 0 ? 'r' : k === 1 ? 'g' : 'b'];
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setAttribute('normal', new THREE.BufferAttribute(nor, 3));
    g.setAttribute('color', new THREE.BufferAttribute(col, 3));
    g.setIndex(new THREE.BufferAttribute(Uint32Array.from(t), 1));
    return g;
  }

  // geometrie jednoho modelu (sdílená všemi vozy)
  sablona(id) {
    let s = this.cache.get(id);
    if (s) return s;
    const v = this.info(id);
    const M = this.h.materialy;
    s = v.clanky.map((cl, ci) => {
      const skup = { lak: [], sklo: [], svitici: [] }, kola = cl.model.kola.map(() => []);
      for (const c of cl.model.casti) {
        if (c.mat === 'displej') continue;
        const m = M[c.mat] || { barva: '#888', svitivost: 0 };
        const g = this.geometrie(c, new THREE.Color(m.barva));
        if (c.kolo) kola[c.kolo - 1]?.push(g);
        else (c.mat === 'sklo' ? skup.sklo : m.svitivost || c.mat.startsWith('svetla') ? skup.svitici : skup.lak).push(g);
      }
      const sluc = (l) => (l.length ? mergeGeometries(l) : null);
      return {
        lak: sluc(skup.lak), sklo: sluc(skup.sklo), svitici: sluc(skup.svitici),
        kola: cl.model.kola.map((k, i) => ({ g: sluc(kola[i]), x: k[0], y: k[1], z: k[2], r: k[3] })).filter((k) => k.g),
        dvere: cl.model.dvere.filter((d) => d[4] > 0),
        ...interier(v, cl, ci),
      };
    });
    this.cache.set(id, s);
    return s;
  }
}

// ---------------------------------------------------------------- interiér (podle délky a dveří)
function interier(v, cl, ci) {
  const kusy = [];
  const kvadr = (w, h, d, x, y, z, barva) => {
    const g = new THREE.BoxGeometry(w, h, d).translate(x, y, z);
    const c = new THREE.Color(barva), n = g.attributes.position.count, col = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) col.set([c.r, c.g, c.b], i * 3);
    g.setAttribute('color', new THREE.BufferAttribute(col, 3));
    g.deleteAttribute('uv');
    kusy.push(g);
  };
  const tram = v.typ === 'tram';
  const podlaha = tram ? 0.55 : 0.4;
  const sirka = tram ? 1.14 : 1.2;
  const L = cl.delka;
  const prvni = ci === 0, posledni = ci === v.clanky.length - 1;
  const dvere = cl.model.dvere.filter((d) => d[4] > 0);
  const uDveri = (x, o = 0.3) => dvere.some((d) => Math.abs(x - d[0]) < d[1] / 2 + o);
  // vzadu za kloubem se nesedí s nosem v měchu
  const x0 = -L / 2 + 0.1, x1 = L / 2 - (prvni ? 1.85 : 0.55);
  kvadr(L - 0.2, 0.06, sirka * 2, 0, podlaha - 0.03, 0, '#4a4d52');
  kvadr(L - 0.5, 0.05, 0.5, 0, 2.52, 0, '#eef1f4');
  // madla končí před kabinou řidiče
  const od = -L / 2 + 0.3, po = prvni ? x1 : L / 2 - 0.3;
  for (const z of [-sirka + 0.04, sirka - 0.04]) kvadr(po - od, 0.03, 0.03, (od + po) / 2, 1.95, z * 0.72, '#f2c200');
  const sedadla = [], stani = [];
  for (let x = x0 + 0.45; x < x1 - 0.3; x += 0.82) {
    for (const z of tram ? [-0.82, 0.82] : [-0.93, -0.48, 0.93]) {
      if (z > 0 && uDveri(x)) continue;
      kvadr(0.42, 0.09, 0.4, x, podlaha + 0.42, z, '#2c4b86');
      kvadr(0.09, 0.52, 0.4, x - 0.22, podlaha + 0.72, z, '#2c4b86');
      kvadr(0.1, 0.4, 0.06, x, podlaha + 0.2, z, '#555a62');
      sedadla.push([x + 0.27, podlaha + 0.015, z]);   // kořen sedící postavy patří 27 cm před střed sedáku
    }
  }
  for (const d of dvere) {
    for (const s of [-1, 1]) kvadr(0.04, 2.0, 0.04, d[0] + (s * d[1]) / 2 + s * 0.05, podlaha + 1.0, sirka - 0.22, '#f2c200');
    stani.push([d[0], podlaha, 0.2], [d[0] - 0.4, podlaha, -0.1]);
    kvadr(d[1] - 0.1, 0.02, 0.18, d[0], podlaha + 0.012, sirka - 0.09, '#f2c200');
  }
  for (let x = x0 + 1.2; x < x1; x += 2.4) if (!uDveri(x)) { kvadr(0.04, 2.0, 0.04, x, podlaha + 1.0, 0.32, '#f2c200'); stani.push([x + 0.3, podlaha, 0.1]); }
  let ridic = null;
  if (prvni) {
    const xr = L / 2 - 1.15;
    kvadr(0.08, 1.2, sirka * 0.9, xr - 0.62, podlaha + 0.6, -sirka * 0.55, '#353c48');
    kvadr(0.5, 0.45, sirka * 1.7, L / 2 - 0.45, podlaha + 0.62, 0, '#2b3038');
    kvadr(0.4, 0.08, 0.45, xr - 0.1, podlaha + 0.45, -0.55, '#1d1f24');
    kvadr(0.08, 0.6, 0.45, xr - 0.33, podlaha + 0.75, -0.55, '#1d1f24');
    if (!tram) kvadr(0.05, 0.42, 0.42, xr + 0.38, podlaha + 0.86, -0.55, '#15171a');
    else kvadr(0.18, 0.12, 0.3, xr + 0.35, podlaha + 0.88, -0.75, '#c23b2e');
    ridic = [xr - 0.08, podlaha, -0.55];
  }
  if (posledni && !tram) kvadr(0.5, 1.1, sirka * 2, -L / 2 + 0.3, podlaha + 0.55, 0, '#3a3f47');
  // ulička mezi sedadly, po které se dá chodit
  const ulicka = [-sirka + 0.45, sirka - 0.45];
  for (const [, , z] of sedadla) { if (z < 0) ulicka[0] = Math.max(ulicka[0], z + 0.28); else ulicka[1] = Math.min(ulicka[1], z - 0.28); }
  return { interier: mergeGeometries(kusy), sedadla, stani, ridic, podlaha, delka: L, sirka, ulicka, dvereX: dvere.map((d) => [d[0], d[1]]) };
}

// ---------------------------------------------------------------- jeden vůz ve světě
export class Vuz {
  constructor(modely, id) {
    this.id = id;
    this.info = modely.info(id);
    this.delka = modely.delka(this.info);
    this.root = new THREE.Group();
    this.kola = [];
    this.dvere = [];
    this.otevreno = 0;
    this.uhel = 0;
    let od = 0;
    this.clanky = modely.sablona(id).map((s, i) => {
      const cl = this.info.clanky[i];
      const g = new THREE.Group();
      const M = modely.mat;
      for (const k of ['lak', 'svitici', 'sklo']) if (s[k]) { const m = new THREE.Mesh(s[k], M[k]); m.castShadow = k === 'lak'; if (k === 'sklo') m.renderOrder = 3; g.add(m); }
      const uvnitr = new THREE.Mesh(s.interier, M.uvnitr);
      g.add(uvnitr);
      for (const k of s.kola) { const m = new THREE.Mesh(k.g, M.lak); m.position.set(k.x, k.y, k.z); g.add(m); this.kola.push({ m, r: k.r }); }
      for (const [x, w, z0, z1, , y] of s.dvere) {
        const otvor = new THREE.Mesh(new THREE.PlaneGeometry(w - 0.08, z1 - 0.3), M.otvor);
        otvor.position.set(x, (z1 + 0.3) / 2, y + 0.012);
        const kridla = [-1, 1].map((sm) => {
          const k = new THREE.Mesh(new THREE.BoxGeometry(w / 2 - 0.06, z1 - 0.34, 0.03), M.kridlo);
          k.position.set(x + (sm * w) / 4, (z1 + 0.3) / 2, y + 0.02);
          g.add(k);
          return { k, x: k.position.x, sm, w, z: k.position.z };
        });
        otvor.visible = false;
        for (const q of kridla) q.k.visible = false;
        g.add(otvor);
        this.dvere.push({ clanek: i, x, y, otvor, kridla });
      }
      this.root.add(g);
      const stred = od + cl.delka / 2;
      od += cl.delka + cl.mezera;
      return { g, s, stred, delka: cl.delka, uvnitr, osy: cl.osy };
    });
    // měchy mezi články
    this.mechy = [];
    for (let i = 0; i + 1 < this.clanky.length; i++) {
      const m = new THREE.Mesh(new THREE.BoxGeometry(1, 2.4, 2.25), new THREE.MeshLambertMaterial({ color: 0x33363c }));
      this.root.add(m);
      this.mechy.push(m);
    }
  }

  // displeje čela a boku s číslem linky a cílem
  displej(linka, cil) {
    for (const d of this.disp || []) { d.removeFromParent(); d.material.map.dispose(); }
    this.disp = [];
    const tex = (w, h, kresli) => {
      const c = document.createElement('canvas'); c.width = w; c.height = h;
      const g = c.getContext('2d');
      g.fillStyle = '#0b0b0b'; g.fillRect(0, 0, w, h);
      g.fillStyle = '#ffb000'; g.textBaseline = 'middle';
      kresli(g);
      const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4;
      return t;
    };
    const celo = (g) => {
      g.font = 'bold 50px system-ui, sans-serif'; g.fillText(linka, 6, 34);
      const x = g.measureText(linka).width + 20;
      g.font = 'bold 34px system-ui, sans-serif'; g.fillText(cil, x, 34, 320 - x - 6);
    };
    for (const [d, bok] of [[this.info.dispC, false], [this.info.dispB, true]]) {
      if (!d) continue;
      const w = d.sirka / 100, h = d.vyska / 100;
      const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: tex(320, 64, celo), toneMapped: false }));
      if (bok) m.position.set(d.x / 100, d.z / 100, this.clanky[0].s.sirka + 0.13);
      else { m.position.set(d.x / 100 + 0.04, d.z / 100, 0); m.rotation.y = Math.PI / 2; }
      this.clanky[0].g.add(m);
      this.disp.push(m);
    }
  }

  // bod(s, out) -> {x,y,z}; sPred = poloha přídě na trase
  umisti(bod, sPred) {
    const a = {}, b = {};
    for (const c of this.clanky) {
      const s = sPred - c.stred;
      const r = c.delka * 0.34;
      bod(s + r, a); bod(s - r, b);
      const dx = a.x - b.x, dy = a.y - b.y, dz = a.z - b.z;
      const L = Math.hypot(dx, dz) || 1;
      c.g.position.set((a.x + b.x) / 2, (a.y + b.y) / 2, (a.z + b.z) / 2);
      c.yaw = Math.atan2(dz, dx);
      c.g.rotation.set(0, -c.yaw, 0);
      c.g.rotateZ(Math.atan2(dy, L));
    }
    for (let i = 0; i < this.mechy.length; i++) {
      const c1 = this.clanky[i], c2 = this.clanky[i + 1], m = this.mechy[i];
      const p1 = this.doSveta(i, -c1.delka / 2 + 0.05, 1.55, 0, a), p2 = this.doSveta(i + 1, c2.delka / 2 - 0.05, 1.55, 0, b);
      m.position.set((p1.x + p2.x) / 2, (p1.y + p2.y) / 2, (p1.z + p2.z) / 2);
      m.scale.x = Math.max(0.2, Math.hypot(p2.x - p1.x, p2.z - p1.z) + 0.1);
      m.rotation.y = -Math.atan2(p1.z - p2.z, p1.x - p2.x);
    }
  }
  doSveta(i, x, y, z, out = {}) {
    const g = this.clanky[i].g, c = Math.cos(this.clanky[i].yaw), s = Math.sin(this.clanky[i].yaw);
    out.x = g.position.x + c * x - s * z;
    out.y = g.position.y + y;
    out.z = g.position.z + s * x + c * z;
    return out;
  }
  pohyb(ujeto, dt, maOtevrene) {
    this.uhel -= ujeto / 0.4;
    for (const k of this.kola) k.m.rotation.z = this.uhel % (Math.PI * 2);
    const cil = maOtevrene ? 1 : 0;
    if (this.otevreno !== cil) {
      this.otevreno = Math.max(0, Math.min(1, this.otevreno + (cil ? 1 : -1) * dt * 1.4));
      const o = this.otevreno;
      for (const d of this.dvere) {
        d.otvor.visible = o > 0.05;
        for (const q of d.kridla) { q.k.visible = o > 0.001; q.k.position.x = q.x + q.sm * o * (q.w / 2 - 0.1); q.k.position.z = q.z + o * 0.07; }
      }
    }
  }
  detail(d) { for (const c of this.clanky) c.uvnitr.visible = d < 90; }
  zrus() {
    for (const d of this.disp || []) { d.material.map.dispose(); d.material.dispose(); d.geometry.dispose(); }
    for (const d of this.dvere) { d.otvor.geometry.dispose(); for (const q of d.kridla) q.k.geometry.dispose(); }
    for (const m of this.mechy) m.geometry.dispose();
    this.root.removeFromParent();
  }
}
