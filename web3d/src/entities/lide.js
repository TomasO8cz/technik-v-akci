// Davy: stovky až tisíce lidí. Pohyby se předem upečou do textur (VAT) a lidé se kreslí instancovaně.
import * as THREE from 'three';
import { MeshoptSimplifier } from 'three/examples/jsm/libs/meshopt_simplifier.module.js';
import * as SkeletonUtils from 'three/examples/jsm/utils/SkeletonUtils.js';
import { bodNaCare, T_AUTO, T_TUNEL } from '../core/mesto.js';
import { save } from '../core/save.js';

const MODELY = ['technik', 'technicka', 'ucitel', 'makerka', 'sitar', 'vanocni', 'elektrikar', 'revizni', 'solar', 'ridicka', 'energetik'];
// [jméno, klip, počet snímků]
const POHYBY = [['jde', 'Walk', 16], ['stoji', 'Idle', 10], ['mluvi', 'Talk', 12], ['tablet', 'Tablet', 8], ['bezi', 'Run', 10], ['sedi', 'SitRide', 4], ['mobil', 'SitPhone', 6], ['drzi', 'HoldPole', 4]];
const KAP = 700;
const BARVY = [0xffffff, 0x9fb4ff, 0xff9d9d, 0x9fe0a8, 0xffd28a, 0xc9a6ff, 0x808890, 0xd8c3a5, 0x6fa8dc, 0xe06666, 0x5b6770, 0xf6f1e7].map((c) => new THREE.Color(c));
const SIRKY = [11, 10, 8.5, 7.5, 6, 5, 3.8];
const casovac = { value: 0 };

export class Lide {
  constructor(G) {
    this.G = G;
    this.modely = [];
    this.chodci = [];
    this.skupiny = new Map();      // čekající na zastávkách: index -> [lidé]
    this.pocet = 0;
    this.pridano = 0;
    this.t = 0;
    this.snimek = 0;
    const stin = new THREE.CircleGeometry(0.34, 10).rotateX(-Math.PI / 2);
    this.stiny = new THREE.InstancedMesh(stin, new THREE.MeshBasicMaterial({ color: 0x000000, transparent: true, opacity: 0.22, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -3 }), KAP);
    this.stiny.frustumCulled = false;
    this.stiny.count = 0;
    G.scene.add(this.stiny);
    this.m4 = new THREE.Matrix4(); this.q = new THREE.Quaternion(); this.v = new THREE.Vector3(); this.s = new THREE.Vector3();
    this.nahore = new THREE.Vector3(0, 1, 0);
    this.peceni = this.pec();
  }

  // ------------------------------------------------------------ pečení pohybů (po kouskách během hry)
  async *pec() {
    await MeshoptSimplifier.ready;
    for (const id of MODELY) {
      const sablona = await this.G.postavy.sablona(id, true);
      const model = SkeletonUtils.clone(sablona);
      const koren = new THREE.Group();
      koren.rotation.y = Math.PI / 2;
      koren.add(model);
      const meshe = [];
      model.traverse((o) => { if (o.isSkinnedMesh) meshe.push(o); });
      let V = 0, I = 0;
      for (const m of meshe) { V += m.geometry.attributes.position.count; I += m.geometry.index.count; }
      const barvy = new Float32Array(V * 3), tint = new Float32Array(V), idx = new Uint32Array(I), rest = new Float32Array(V * 3);
      let zv = 0, zi = 0;
      for (const m of meshe) {
        const g = m.geometry, n = g.attributes.position.count, mat = m.material;
        const obr = mat.map ? pixely(mat.map) : null;
        const uv = g.attributes.uv, c = mat.color, p = new THREE.Vector2();
        const obleceni = /Obleceni|Svetr|Kalhoty/.test(mat.name);
        if (mat.map) mat.map.updateMatrix();
        for (let i = 0; i < n; i++) {
          let r = c.r, gg = c.g, b = c.b;
          if (obr && uv) {
            p.set(uv.getX(i), uv.getY(i)).applyMatrix3(mat.map.matrix);
            const x = Math.min(obr.w - 1, ((((p.x % 1) + 1) % 1) * obr.w) | 0), y = Math.min(obr.h - 1, ((((p.y % 1) + 1) % 1) * obr.h) | 0);
            const o = (y * obr.w + x) * 4;
            r *= srgb(obr.d[o]); gg *= srgb(obr.d[o + 1]); b *= srgb(obr.d[o + 2]);
          }
          barvy.set([r, gg, b], (zv + i) * 3);
          tint[zv + i] = obleceni ? 1 : 0;
        }
        for (let i = 0; i < g.index.count; i++) idx[zi + i] = g.index.getX(i) + zv;
        zv += n; zi += g.index.count;
      }
      yield;
      const F = POHYBY.reduce((s, x) => s + x[2], 0);
      const tp = new Uint16Array(V * F * 4), tn = new Uint16Array(V * F * 4);
      const mixer = new THREE.AnimationMixer(model);
      const v = new THREE.Vector3(), nm = new Float32Array(V * 3), pos = new Float32Array(V * 3);
      const zacatky = {};
      let f = 0;
      for (const [jm, klip, pocet] of POHYBY) {
        const clip = this.G.postavy.klipy.get(klip) || this.G.postavy.klipy.get('Idle');
        zacatky[jm] = [f, pocet, pocet / Math.max(0.2, clip.duration)];
        mixer.stopAllAction();
        mixer.clipAction(clip).reset().play();
        for (let k = 0; k < pocet; k++, f++) {
          mixer.setTime((k / pocet) * clip.duration);
          koren.updateMatrixWorld(true);
          let o = 0;
          for (const m of meshe) {
            m.skeleton.update();
            const a = m.geometry.attributes.position;
            for (let i = 0; i < a.count; i++, o++) {
              v.fromBufferAttribute(a, i);
              m.applyBoneTransform(i, v);
              v.applyMatrix4(m.matrixWorld);
              pos[o * 3] = v.x; pos[o * 3 + 1] = v.y; pos[o * 3 + 2] = v.z;
            }
          }
          normaly(pos, idx, nm);
          for (let i = 0; i < V; i++) {
            const t = (f * V + i) * 4;
            for (let j = 0; j < 3; j++) { tp[t + j] = THREE.DataUtils.toHalfFloat(pos[i * 3 + j]); tn[t + j] = THREE.DataUtils.toHalfFloat(nm[i * 3 + j]); }
          }
          if (jm === 'stoji' && k === 0) rest.set(pos);
          yield;
        }
      }
      const tex = (d) => { const t = new THREE.DataTexture(d, V, F, THREE.RGBAFormat, THREE.HalfFloatType); t.needsUpdate = true; return t; };
      const vatP = tex(tp), vatN = tex(tn);
      const mat = new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide });
      mat.onBeforeCompile = (sh) => {
        sh.uniforms.vatP = { value: vatP }; sh.uniforms.vatN = { value: vatN }; sh.uniforms.uTime = casovac;
        sh.vertexShader = sh.vertexShader
          .replace('#include <common>', '#include <common>\nuniform highp sampler2D vatP, vatN; uniform float uTime; attribute vec4 aAnim; attribute float aTint;')
          .replace('#include <color_vertex>', 'vColor = vec4(color.rgb * mix(vec3(1.0), instanceColor.rgb, aTint), 1.0);')
          .replace('#include <beginnormal_vertex>', `
            float fr = aAnim.z + uTime * aAnim.w;
            float f0 = mod(floor(fr), aAnim.y), f1 = mod(f0 + 1.0, aAnim.y), kk = fract(fr);
            ivec2 a0 = ivec2(gl_VertexID, int(aAnim.x + f0)), a1 = ivec2(gl_VertexID, int(aAnim.x + f1));
            vec3 objectNormal = normalize(mix(texelFetch(vatN, a0, 0).xyz, texelFetch(vatN, a1, 0).xyz, kk));`)
          .replace('#include <begin_vertex>', 'vec3 transformed = mix(texelFetch(vatP, a0, 0).xyz, texelFetch(vatP, a1, 0).xyz, kk);');
      };
      const vyrob = (index) => {
        const g = new THREE.BufferGeometry();
        g.setAttribute('position', new THREE.BufferAttribute(rest, 3));
        g.setAttribute('normal', new THREE.BufferAttribute(new Float32Array(V * 3), 3));
        g.setAttribute('color', new THREE.BufferAttribute(barvy, 3));
        g.setAttribute('aTint', new THREE.BufferAttribute(tint, 1));
        const anim = new THREE.InstancedBufferAttribute(new Float32Array(KAP * 4), 4);
        anim.setUsage(THREE.DynamicDrawUsage);
        g.setAttribute('aAnim', anim);
        g.setIndex(new THREE.BufferAttribute(index, 1));
        const m = new THREE.InstancedMesh(g, mat, KAP);
        m.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(KAP * 3).fill(1), 3);
        m.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
        m.frustumCulled = false;
        m.count = 0;
        this.G.scene.add(m);
        return m;
      };
      let daleko = idx;
      try {
        [daleko] = MeshoptSimplifier.simplify(idx, rest, 3, Math.floor(I * 0.14 / 3) * 3, 0.08, ['LockBorder']);
        if (daleko.length > I * 0.4) [daleko] = MeshoptSimplifier.simplifySloppy(idx, rest, 3, null, Math.floor(I * 0.16 / 3) * 3, 0.1);
      } catch (e) { console.warn('zjednodušení postavy', e); }
      this.modely.push({ id, blizko: vyrob(idx), daleko: vyrob(new Uint32Array(daleko)), pohyby: zacatky });
      yield;
    }
  }

  async pecKousek() {
    if (this.pece || !this.peceni) return;
    this.pece = true;
    const t0 = performance.now();
    while (performance.now() - t0 < 11) {
      const r = await this.peceni.next();
      if (r.done) { this.peceni = null; break; }
    }
    this.pece = false;
  }

  // ------------------------------------------------------------ kreslení jednoho člověka (volá i MHD)
  clovek(c, x, y, z, yaw, pohyb, d) {
    const M = this.modely;
    if (!M.length) return;
    const m = M[c.model % M.length];
    const mesh = d < 28 ? m.blizko : m.daleko;
    const i = mesh.count;
    if (i >= KAP) return;
    this.q.setFromAxisAngle(this.nahore, -yaw);
    this.m4.compose(this.v.set(x, y, z), this.q, this.s.setScalar(c.vel));
    mesh.setMatrixAt(i, this.m4);
    const p = m.pohyby[pohyb] || m.pohyby.stoji;
    const a = mesh.geometry.attributes.aAnim.array;
    a[i * 4] = p[0]; a[i * 4 + 1] = p[1];
    a[i * 4 + 2] = c.faze * p[1];
    a[i * 4 + 3] = p[2] * (pohyb === 'jde' ? c.v / 1.35 : pohyb === 'bezi' ? 1.1 : 1);
    const b = BARVY[c.barva % BARVY.length];
    mesh.instanceColor.array.set([b.r, b.g, b.b], i * 3);
    mesh.count = i + 1;
    if (d < 55 && this.stiny.count < KAP && pohyb !== 'sedi' && pohyb !== 'mobil' && pohyb !== 'drzi') {
      this.m4.makeTranslation(x, y + 0.04, z);
      this.stiny.setMatrixAt(this.stiny.count++, this.m4);
    }
    this.pocet++;
  }

  nahodny(rnd = Math.random) {
    return { model: (rnd() * MODELY.length) | 0, barva: (rnd() * BARVY.length) | 0, faze: rnd(), vel: 0.92 + rnd() * 0.13, v: 1.0 + rnd() * 0.65 };
  }

  // ------------------------------------------------------------ chodci po chodnících
  chodnik(h) { return h.cls >= 1 && h.cls <= 12 && h.cls !== 10 && !(h.fl & T_TUNEL); }
  zalozChodce(hrany, delky, celkem, px, pz, minD) {
    let r = Math.random() * celkem, i = 0;
    while (i < hrany.length - 1 && (r -= delky[i]) > 0) i++;
    const h = hrany[i];
    const c = this.nahodny();
    c.h = h; c.s = Math.random() * h.L; c.smer = Math.random() < 0.5 ? 1 : -1;
    const silnice = h.cls <= 6 && h.fl & T_AUTO;
    c.bok = silnice ? (Math.random() < 0.5 ? 1 : -1) * (SIRKY[h.cls] / 2 + 0.8 + Math.random() * 1.1) : (Math.random() - 0.5) * 1.6;
    c.stoji = Math.random() < 0.06 ? (Math.random() < 0.5 ? 'mluvi' : 'stoji') : null;
    this.poloha(c);
    if (Math.hypot(c.x - px, c.z - pz) < minD || Math.hypot(c.x - px, c.z - pz) > 170) return false;
    c.y = this.G.world.povrch(c.x, c.z);
    this.chodci.push(c);
    return true;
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
    const silnice = n.cls <= 6 && n.fl & T_AUTO;
    c.bok = silnice ? Math.sign(stranaChuze || 1) * c.smer * (SIRKY[n.cls] / 2 + 0.8 + Math.random() * 1.1) : (Math.random() - 0.5) * 1.6;
  }

  cilovyPocet() {
    const h = this.G.cas.hodina;
    const denni = h < 5 ? 0.12 : h < 6 ? 0.35 : h < 9 ? 1 : h < 14 ? 0.8 : h < 18 ? 1 : h < 21 ? 0.6 : 0.3;
    return Math.round([70, 320, 800][save.nast.lide] * denni * (this.G.pomalu ? 0.5 : 1));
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
        const c = this.nahodny();
        const podel = -9 + Math.random() * 11, stranou = 0.3 + Math.random() * 1.4;
        c.x = x + dx * podel - dz * stranou; c.z = z + dz * podel + dx * stranou;
        c.y = this.G.world.povrch(c.x, c.z);
        c.yaw = a - Math.PI / 2 + (Math.random() - 0.5) * 1.8;
        const r = Math.random();
        c.pohyb = r < 0.62 ? 'stoji' : r < 0.8 ? 'mluvi' : 'tablet';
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
  zacni() {
    for (const m of this.modely) { m.blizko.count = 0; m.daleko.count = 0; }
    this.stiny.count = 0;
    this.pocet = 0;
  }

  update(dt) {
    this.pecKousek();
    casovac.value += dt;
    this.t -= dt;
    if (this.t <= 0 && this.G.world.tiles.size) { this.t = 0.6; this.udrzuj(); }
    this.zacni();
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
    for (const m of this.modely) for (const mesh of [m.blizko, m.daleko]) {
      mesh.visible = mesh.count > 0;
      if (!mesh.count) continue;
      mesh.instanceMatrix.clearUpdateRanges(); mesh.instanceMatrix.addUpdateRange(0, mesh.count * 16); mesh.instanceMatrix.needsUpdate = true;
      const a = mesh.geometry.attributes.aAnim; a.clearUpdateRanges(); a.addUpdateRange(0, mesh.count * 4); a.needsUpdate = true;
      mesh.instanceColor.clearUpdateRanges(); mesh.instanceColor.addUpdateRange(0, mesh.count * 3); mesh.instanceColor.needsUpdate = true;
    }
    this.stiny.instanceMatrix.needsUpdate = true;
  }
}

function pixely(tex) {
  if (tex.userData.px) return tex.userData.px;
  const img = tex.image, w = img.width, h = img.height;
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  const g = c.getContext('2d', { willReadFrequently: true });
  g.drawImage(img, 0, 0);
  return (tex.userData.px = { w, h, d: g.getImageData(0, 0, w, h).data });
}
const srgb = (v) => Math.pow(v / 255, 2.2);

function normaly(pos, idx, n) {
  n.fill(0);
  for (let i = 0; i < idx.length; i += 3) {
    const a = idx[i] * 3, b = idx[i + 1] * 3, c = idx[i + 2] * 3;
    const ux = pos[b] - pos[a], uy = pos[b + 1] - pos[a + 1], uz = pos[b + 2] - pos[a + 2];
    const vx = pos[c] - pos[a], vy = pos[c + 1] - pos[a + 1], vz = pos[c + 2] - pos[a + 2];
    const x = uy * vz - uz * vy, y = uz * vx - ux * vz, z = ux * vy - uy * vx;
    n[a] += x; n[a + 1] += y; n[a + 2] += z; n[b] += x; n[b + 1] += y; n[b + 2] += z; n[c] += x; n[c + 1] += y; n[c + 2] += z;
  }
  for (let i = 0; i < n.length; i += 3) { const L = Math.hypot(n[i], n[i + 1], n[i + 2]) || 1; n[i] /= L; n[i + 1] /= L; n[i + 2] /= L; }
}
