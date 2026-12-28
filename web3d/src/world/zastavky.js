// Zastávky podle skutečnosti (vlákno zastávek, ue/zastavky): označníky, přístřešky, lavičky, koše,
// automaty, zábradlí a nástupiště, na tabulích skutečné názvy, linky a nejbližší odjezdy.
import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';

const Q = new THREE.Quaternion(), E = new THREE.Euler(), P = new THREE.Vector3(), JEDNA = new THREE.Vector3(1, 1, 1);
const DOSAH = 230;

export class Zastavky {
  constructor(G) {
    this.G = G;
    const z = G.data.zast, modely = G.mhd.modely;
    this.modely = modely;
    this.mobiliar = z.mobiliar;
    this.jmena = z.modely;
    this.info = new Map(modely.h.zastavky.map((m) => [m.id, m]));
    this.M = modely.h.zmaterialy;
    this.sady = new Map();
    this.mrizka = new Map();
    for (const m of this.mobiliar) this.do(this.mrizka, m[1], m[2], m);
    this.plochy = new Map();
    for (const n of z.nastupiste) if (n[1].length > 1) this.do(this.plochy, n[1][0][0], n[1][0][1], n);
    this.linky = new Map();
    const d = G.data.mhd;
    for (const v of d.vzory) for (const i of v[3]) {
      if (!this.linky.has(i)) this.linky.set(i, new Set());
      this.linky.get(i).add(d.linky[v[0]][0]);
    }
    this.neprusvitne = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.55, metalness: 0.3 });
    this.sklo = new THREE.MeshStandardMaterial({ color: 0xbcd0d6, transparent: true, opacity: 0.25, roughness: 0.05, depthWrite: false, side: THREE.DoubleSide });
    this.zare = new THREE.MeshBasicMaterial({ vertexColors: true, toneMapped: false });
    this.dlazba = new THREE.Mesh(new THREE.BufferGeometry(), new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: -1 }));
    this.dlazba.receiveShadow = true;
    G.scene.add(this.dlazba);
    this.napisy = new THREE.Group();
    G.scene.add(this.napisy);
    this.textury = new Map();
    this.tN = 0;
  }
  do(m, x, z, v) {
    const k = Math.floor(x / 100) * 10000 + Math.floor(z / 100);
    if (!m.has(k)) m.set(k, []);
    m.get(k).push(v);
  }
  okolo(m, x, z, r) {
    const out = [];
    for (let a = Math.floor((x - r) / 100); a <= Math.floor((x + r) / 100); a++) for (let b = Math.floor((z - r) / 100); b <= Math.floor((z + r) / 100); b++) out.push(...(m.get(a * 10000 + b) || []));
    return out;
  }

  sada(id) {
    let s = this.sady.get(id);
    if (s !== undefined) return s;
    const info = this.info.get(id);
    if (!info) { this.sady.set(id, null); return null; }
    const skup = { n: [], s: [], z: [] };
    for (const c of info.model.casti) {
      const m = this.M[c.mat] || { barva: '#888888', pruhlednost: 1, svitivost: 0 };
      const g = this.modely.geometrie(c, new THREE.Color(m.barva));
      (m.pruhlednost < 1 ? skup.s : m.svitivost ? skup.z : skup.n).push(g);
    }
    s = [];
    for (const [k, mat] of [['n', this.neprusvitne], ['s', this.sklo], ['z', this.zare]]) {
      if (!skup[k].length) continue;
      const im = new THREE.InstancedMesh(mergeGeometries(skup[k]), mat, 220);
      im.count = 0;
      im.frustumCulled = false;
      im.castShadow = k === 'n';
      this.G.scene.add(im);
      s.push(im);
    }
    this.sady.set(id, s);
    return s;
  }

  postav(x, z) {
    const w = this.G.world;
    let chybi = false;
    const pocet = new Map(), m4 = new THREE.Matrix4();
    for (const s of this.sady.values()) for (const im of s || []) im.count = 0;
    const seznam = this.okolo(this.mrizka, x, z, DOSAH).filter((m) => Math.hypot(m[1] - x, m[2] - z) < DOSAH);
    seznam.sort((a, b) => Math.hypot(a[1] - x, a[2] - z) - Math.hypot(b[1] - x, b[2] - z));
    this.blizko = [];
    for (const puvodni of seznam) {
      if (w.teren(puvodni[1], puvodni[2]) === null) { chybi = true; continue; }
      // sloupek ani přístřešek nesmí stát v silnici; na nástupišti (i tramvajovém ostrůvku) zůstává
      const q = !this.naNastupisti(puvodni[1], puvodni[2]) && w.mimoVozovky(puvodni[1], puvodni[2]);
      const m = q ? [puvodni[0], q[0], q[1], ...puvodni.slice(3)] : puvodni;
      const id = this.jmena[m[0]], s = this.sada(id);
      if (!s) continue;
      const i = pocet.get(id) || 0;
      if (i >= 220) continue;
      const y = w.povrch(m[1], m[2]), yaw = (m[3] * Math.PI) / 180;
      m4.compose(P.set(m[1], y, m[2]), Q.setFromEuler(E.set(0, -yaw, 0)), JEDNA);
      for (const im of s) { im.setMatrixAt(i, m4); im.count = i + 1; im.instanceMatrix.needsUpdate = true; }
      pocet.set(id, i + 1);
      if (this.info.get(id).texty.length) this.blizko.push({ m, id, y, yaw });
    }
    this.postavPlochy(x, z);
    return !chybi;
  }

  naNastupisti(x, z) {
    for (const [, body] of this.okolo(this.plochy, x, z, 60)) {
      for (let i = 1; i < body.length; i++) {
        const [ax, az] = body[i - 1], dx = body[i][0] - ax, dz = body[i][1] - az;
        const t = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz || 1)));
        if (Math.hypot(x - ax - dx * t, z - az - dz * t) < 1.8) return true;
      }
    }
    return false;
  }

  // nástupiště a hrany jako nízké vyvýšené plochy
  postavPlochy(x, z) {
    const w = this.G.world, pos = [], col = [];
    const horni = new THREE.Color('#9a9c9d'), hrana = new THREE.Color('#d9dbdc'), bok = new THREE.Color('#6f7275');
    const tri = (a, b, c, barva) => { pos.push(...a, ...b, ...c); for (let i = 0; i < 3; i++) col.push(barva.r, barva.g, barva.b); };
    const V = 0.07;
    for (const [typ, body] of this.okolo(this.plochy, x, z, DOSAH)) {
      if (Math.hypot(body[0][0] - x, body[0][1] - z) > DOSAH || w.teren(body[0][0], body[0][1]) === null) continue;
      const y = body.map((p) => w.povrch(p[0], p[1]) + 0.015);
      if (typ === 1) {
        const obrys = body.map((p) => new THREE.Vector2(p[0], p[1]));
        if (obrys.length > 3 && obrys[0].distanceTo(obrys[obrys.length - 1]) < 0.05) obrys.pop();
        const trojuhelniky = THREE.ShapeUtils.triangulateShape(obrys.slice(), []);
        const v = (i) => [obrys[i].x, y[i] + V, obrys[i].y];
        for (const [a, b, c] of trojuhelniky) tri(v(a), v(c), v(b), horni);
        for (let i = 0; i < obrys.length; i++) {
          const j = (i + 1) % obrys.length;
          tri([obrys[i].x, y[i], obrys[i].y], [obrys[j].x, y[j], obrys[j].y], v(j), bok);
          tri([obrys[i].x, y[i], obrys[i].y], v(j), v(i), bok);
        }
      } else {
        for (let i = 0; i + 1 < body.length; i++) {
          const [ax, az] = body[i], [bx, bz] = body[i + 1];
          const L = Math.hypot(bx - ax, bz - az) || 1, ox = (-(bz - az) / L) * 0.17, oz = ((bx - ax) / L) * 0.17;
          const a1 = [ax - ox, y[i] + V + 0.02, az - oz], a2 = [ax + ox, y[i] + V + 0.02, az + oz];
          const b1 = [bx - ox, y[i + 1] + V + 0.02, bz - oz], b2 = [bx + ox, y[i + 1] + V + 0.02, bz + oz];
          tri(a1, a2, b2, hrana); tri(a1, b2, b1, hrana);
          tri([a2[0], y[i], a2[2]], [b2[0], y[i + 1], b2[2]], b2, bok); tri([a2[0], y[i], a2[2]], b2, a2, bok);
          tri([a1[0], y[i], a1[2]], b1, [b1[0], y[i + 1], b1[2]], bok); tri([a1[0], y[i], a1[2]], a1, b1, bok);
        }
      }
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
    g.computeVertexNormals();
    this.dlazba.geometry.dispose();
    this.dlazba.geometry = g;
  }

  textura(text, barva, sirka, vyska) {
    const k = `${text}|${barva}|${sirka}x${vyska}`;
    let t = this.textury.get(k);
    if (t) return t;
    const c = document.createElement('canvas');
    c.width = 512; c.height = Math.max(32, Math.round((512 * vyska) / sirka));
    const g = c.getContext('2d');
    g.fillStyle = barva;
    g.textAlign = 'center'; g.textBaseline = 'middle';
    g.font = `bold ${Math.round(c.height * 0.86)}px system-ui, sans-serif`;
    g.fillText(text, 256, c.height * 0.54, 500);
    t = new THREE.CanvasTexture(c);
    t.colorSpace = THREE.SRGBColorSpace;
    t.anisotropy = 4;
    this.textury.set(k, t);
    if (this.textury.size > 260) { const [stary, tx] = this.textury.entries().next().value; tx.dispose(); this.textury.delete(stary); }
    return t;
  }

  // nápisy jen na vybavení blízko hráče
  popisky(x, z) {
    for (const q of this.napisy.children) { q.geometry.dispose(); q.material.dispose(); }
    this.napisy.clear();
    const mhd = this.G.mhd, Z = this.G.data.mhd.zastavky;
    let n = 0;
    for (const { m, id, y, yaw } of this.blizko || []) {
      const zi = m[4], zast = Z[zi];
      if (!zast || Math.hypot(m[1] - x, m[2] - z) > 55 || n > 40) continue;
      const nazev = zast[0], c = Math.cos(yaw), s = Math.sin(yaw);
      for (const t of this.info.get(id).texty) {
        let text = nazev;
        if (t.klic === 'linky') text = [...(this.linky.get(zi) || [])].sort((a, b) => a.localeCompare(b, 'cs', { numeric: true })).slice(0, 9).join('  ');
        else if (t.klic === 'automat') text = 'JÍZDENKY';
        else if (t.klic === 'odjezdy') {
          const o = mhd.odjezdyZ(nazev);
          text = o.length ? `${o[0][1]} ${o[0][2]}  ${o[0][0] - this.G.cas.sekDne < 60 ? 'teď' : Math.round((o[0][0] - this.G.cas.sekDne) / 60) + ' min'}` : nazev;
        }
        if (!text) continue;
        const p = new THREE.Mesh(new THREE.PlaneGeometry(t.sirka / 100, t.vyska / 100), new THREE.MeshBasicMaterial({ map: this.textura(text, t.barva, t.sirka, t.vyska), transparent: true, depthWrite: false, toneMapped: false }));
        const lx = t.x / 100, lz = t.y / 100, nx = c * t.nx - s * t.ny, nz = s * t.nx + c * t.ny;
        p.position.set(m[1] + c * lx - s * lz + nx * 0.012, y + t.z / 100, m[2] + s * lx + c * lz + nz * 0.012);
        p.rotation.y = Math.atan2(nx, nz);
        this.napisy.add(p);
        n++;
      }
    }
  }

  update(dt) {
    const h = this.G.hrac;
    if (!this.G.world.tiles.size) return;
    this.tN -= dt;
    const posun = this.x === undefined ? 1e9 : Math.hypot(h.x - this.x, h.z - this.z);
    if (posun > 35 || (this.chybi && this.tN < 0)) {
      this.x = h.x; this.z = h.z;
      this.chybi = !this.postav(h.x, h.z);
      this.tN = 2;
      this.px = 1e9;
    }
    if (this.px === undefined || Math.hypot(h.x - this.px, h.z - this.pz) > 12 || (this.tO = (this.tO || 0) - dt) < 0) {
      this.px = h.x; this.pz = h.z; this.tO = 20;
      this.popisky(h.x, h.z);
    }
  }
}
