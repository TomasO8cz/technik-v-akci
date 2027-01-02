// Stromy, lampy a drobný mobiliář jako instance (sdílené geometrie).
import { USPORNE } from '../core/vykon.js';
import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';

const sum = (a) => { const s = Math.sin(a * 91.7) * 43758.5453; return s - Math.floor(s); };

function hrbolata(geo, k) {
  const p = geo.attributes.position, v = new THREE.Vector3();
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i);
    const n = sum(Math.round(v.x * 97) + Math.round(v.y * 53) * 3 + Math.round(v.z * 71) * 7);
    v.multiplyScalar(1 + (n - 0.5) * k);
    p.setXYZ(i, v.x, v.y, v.z);
  }
  geo.computeVertexNormals();
  return geo;
}
const barevna = (geo, hex) => {
  const c = new THREE.Color(hex);
  const n = geo.attributes.position.count;
  const a = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) a.set([c.r, c.g, c.b], i * 3);
  geo.setAttribute('color', new THREE.BufferAttribute(a, 3));
  geo.deleteAttribute('uv');
  return geo.index ? geo.toNonIndexed() : geo;
};
const kvadr = (w, h, d, x, y, z, hex) => barevna(new THREE.BoxGeometry(w, h, d).translate(x, y, z), hex);
const valec = (r1, r2, h, x, y, z, hex, n = 7) => barevna(new THREE.CylinderGeometry(r1, r2, h, n).translate(x, y, z), hex);

export class Props {
  constructor() {
    const lambert = (o) => new THREE.MeshLambertMaterial(o);
    this.geo = {
      kmen: new THREE.CylinderGeometry(0.6, 1, 1, 6, 1, true).translate(0, 0.5, 0),   // podstavy nejsou vidět (zem, koruna)
      kmen2: new THREE.CylinderGeometry(0.6, 1, 1, 3, 1, true).translate(0, 0.5, 0),
      jehlican2: hrbolata(new THREE.ConeGeometry(1, 2, 4, 1, true).translate(0, 0.4, 0), 0.18),
      koruna3: hrbolata(new THREE.OctahedronGeometry(1.1, 0), 0.4),                       // za 450 m stačí 8 trojúhelníků
      koruna: hrbolata(new THREE.IcosahedronGeometry(1, 1), 0.45),
      koruna2: hrbolata(new THREE.IcosahedronGeometry(1, 0), 0.5),
      jehlican: hrbolata(new THREE.ConeGeometry(1, 2, 9, 3).translate(0, 0.4, 0), 0.18),
    };
    this.mat = {
      kmen: lambert({ color: 0x5a4636 }),
      list: lambert({ color: 0xffffff }),
      veci: lambert({ vertexColors: true }),
      sviti: lambert({ color: 0xbfc3c6, emissive: 0xffd9a0, emissiveIntensity: 0 }),
    };
    this.lampa = mergeGeometries([valec(0.06, 0.1, 5.4, 0, 2.7, 0, '#59606a'), kvadr(0.7, 0.07, 0.07, 0.35, 5.38, 0, '#59606a'), kvadr(0.45, 0.1, 0.2, 0.7, 5.36, 0, '#444a52')]);
    this.lampaV = mergeGeometries([valec(0.09, 0.16, 9.5, 0, 4.75, 0, '#70767e'), kvadr(1.4, 0.09, 0.09, 0.7, 9.45, 0, '#70767e'), kvadr(0.6, 0.14, 0.28, 1.4, 9.42, 0, '#444a52')]);
    this.sklo = new THREE.BoxGeometry(0.34, 0.04, 0.15);
    this.veci = {
      1: [mergeGeometries([valec(0.07, 0.09, 3.2, 0, 1.6, 0, '#4a5058'), kvadr(0.3, 0.85, 0.25, 0, 3.3, 0, '#23262a'), kvadr(0.14, 0.14, 0.02, 0, 3.58, 0.13, '#d02a20'), kvadr(0.14, 0.14, 0.02, 0, 3.3, 0.13, '#e8a400'), kvadr(0.14, 0.14, 0.02, 0, 3.02, 0.13, '#27b047')])],
      3: [mergeGeometries([kvadr(1.7, 0.06, 0.45, 0, 0.45, 0, '#8a5b33'), kvadr(1.7, 0.35, 0.06, 0, 0.75, -0.24, '#8a5b33'), kvadr(0.08, 0.45, 0.45, -0.75, 0.22, 0, '#33363a'), kvadr(0.08, 0.45, 0.45, 0.75, 0.22, 0, '#33363a')])],
      4: [mergeGeometries([valec(0.24, 0.2, 0.75, 0, 0.55, 0, '#3c4a3e'), valec(0.05, 0.05, 0.3, 0, 0.12, 0, '#2c2f33')])],
      5: [mergeGeometries([kvadr(0.42, 0.65, 0.3, 0, 1.05, 0, '#f08a00'), valec(0.05, 0.05, 0.75, 0, 0.37, 0, '#55585c')])],
      6: [mergeGeometries([valec(1.4, 1.5, 0.5, 0, 0.25, 0, '#a9a49a', 16), valec(1.2, 1.2, 0.1, 0, 0.5, 0, '#4a7f96', 16), valec(0.12, 0.2, 1.3, 0, 0.9, 0, '#a9a49a')])],
      7: [mergeGeometries([valec(0.07, 0.09, 3.4, 0, 1.7, 0, '#2f4a3a'), valec(0.45, 0.45, 0.2, 0, 3.7, 0, '#e8e6df', 16).rotateX(0)])],
      8: [mergeGeometries([kvadr(0.9, 1.8, 0.75, 0, 0.9, 0, '#b3262b'), kvadr(0.6, 1.0, 0.02, -0.08, 1.15, 0.38, '#1c2630')])],
      9: [mergeGeometries([kvadr(1.1, 0.4, 1.1, 0, 0.2, 0, '#8b8680'), kvadr(0.55, 1.9, 0.55, 0, 1.35, 0, '#99948c')])],
      10: [mergeGeometries([valec(1.1, 1.8, 40, 0, 20, 0, '#9a5540', 10), valec(1.15, 1.15, 3, 0, 40, 0, '#e6e2da', 10)])],
      11: [mergeGeometries([valec(0.15, 0.45, 30, 0, 15, 0, '#b9bcc0', 6), kvadr(1.4, 1.6, 0.2, 0, 28, 0, '#c8cbce')])],
      12: [mergeGeometries([kvadr(0.25, 26, 0.25, -1.4, 13, -1.4, '#8c9298'), kvadr(0.25, 26, 0.25, 1.4, 13, -1.4, '#8c9298'), kvadr(0.25, 26, 0.25, -1.4, 13, 1.4, '#8c9298'), kvadr(0.25, 26, 0.25, 1.4, 13, 1.4, '#8c9298'), kvadr(11, 0.3, 0.3, 0, 24, 0, '#8c9298'), kvadr(8, 0.3, 0.3, 0, 27, 0, '#8c9298')])],
      13: [mergeGeometries([valec(0.6, 0.9, 26, 0, 13, 0, '#c9c4b8'), valec(5, 3.2, 7, 0, 29, 0, '#c9c4b8', 12)])],
      14: [mergeGeometries([kvadr(0.06, 0.8, 0.7, -0.5, 0.4, 0, '#7d8389'), kvadr(0.06, 0.8, 0.7, 0, 0.4, 0, '#7d8389'), kvadr(0.06, 0.8, 0.7, 0.5, 0.4, 0, '#7d8389')])],
    };
    const polomer = { 1: 0.1, 4: 0.25, 5: 0.2, 6: 1.5, 7: 0.1, 8: 0.55, 9: 0.55, 10: 1.6, 11: 0.4, 12: 1.6, 13: 0.9 };
    this.polomer = polomer;
    const c = document.createElement('canvas');
    c.width = c.height = 64;
    const g = c.getContext('2d');
    const gr = g.createRadialGradient(32, 32, 1, 32, 32, 31);
    gr.addColorStop(0, 'rgba(255,230,180,1)'); gr.addColorStop(0.25, 'rgba(255,205,130,0.5)'); gr.addColorStop(1, 'rgba(255,190,100,0)');
    g.fillStyle = gr; g.fillRect(0, 0, 64, 64);
    this.zar = new THREE.PointsMaterial({ map: new THREE.CanvasTexture(c), size: 3.2, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, opacity: 0 });
    this.mat.zar = this.zar;
  }

  noc(n) {
    this.zar.opacity = n * 0.95;
    this.mat.sviti.emissiveIntensity = n * 1.6;
  }

  pridej(skupina, t) {
    const d = new THREE.Object3D(), barva = new THREE.Color();
    const prekazky = [];
    const inst = (geo, mat, n, stin) => {
      const m = new THREE.InstancedMesh(geo, mat, n);
      m.userData.sdilene = true;
      if (stin) m.userData.vrha = true;
      m.receiveShadow = false;
      skupina.add(m);
      return m;
    };
    const s = t.stromy, ns = USPORNE && t.lite ? 0 : s.length / 6;     // bez grafické karty stromy jen poblíž
    if (ns) {
      let nl = 0, nj = 0;
      for (let i = 0; i < ns; i++) (s[i * 6 + 5] & 1 ? nj++ : nl++);
      const kmeny = inst(t.lite ? this.geo.kmen2 : this.geo.kmen, this.mat.kmen, ns, !t.lite);
      const listnate = inst(t.lite ? this.geo.koruna3 : USPORNE ? this.geo.koruna2 : this.geo.koruna, this.mat.list, nl, true);
      if (!t.lite && !USPORNE) listnate.userData.lod = [this.geo.koruna, this.geo.koruna2];   // podrobné koruny jen zblízka
      const jehlicnate = nj ? inst(t.lite ? this.geo.jehlican2 : this.geo.jehlican, this.mat.list, nj, true) : null;
      let il = 0, ij = 0, ik = 0;
      for (let i = 0; i < ns; i++) {
        const x = s[i * 6], y = s[i * 6 + 1], z = s[i * 6 + 2], h = s[i * 6 + 3], r = s[i * 6 + 4], druh = s[i * 6 + 5];
        const ker = druh >= 2, jehl = druh & 1;
        const q = sum(x * 3.1 + z);
        const km = ker ? 0.02 : Math.max(0.08, Math.min(0.45, h * 0.022));
        d.position.set(x, y - 0.2, z); d.rotation.set(0, q * 6, 0); d.scale.set(km, ker ? 0.01 : h * 0.55, km); d.updateMatrix();
        kmeny.setMatrixAt(ik++, d.matrix);
        if (!ker && !t.lite) prekazky.push(t.tx * 500 + x, t.tz * 500 + z, km, 0);
        const vys = ker ? h * 0.55 : Math.max(h * 0.33, r * 0.8);
        if (jehl) {
          d.position.set(x, y + (ker ? h * 0.3 : h * 0.55), z); d.scale.set(r, ker ? h * 0.5 : h * 0.33, r); d.updateMatrix();
          jehlicnate.setMatrixAt(ij, d.matrix);
          jehlicnate.setColorAt(ij++, barva.setHSL(0.34 + q * 0.04, 0.4, 0.17 + q * 0.07));
        } else {
          d.position.set(x, y + (ker ? h * 0.4 : h - vys * 0.95), z); d.scale.set(r, vys, r); d.updateMatrix();
          listnate.setMatrixAt(il, d.matrix);
          listnate.setColorAt(il++, barva.setHSL(0.22 + q * 0.09, 0.42 + sum(q) * 0.15, 0.24 + sum(q * 7) * 0.1));
        }
      }
    }
    const l = t.lampy, nl = l.length / 4;
    if (nl) {
      let nv = 0;
      for (let i = 0; i < nl; i++) if (l[i * 4 + 3]) nv++;
      const male = inst(this.lampa, this.mat.veci, nl - nv, false), velke = inst(this.lampaV, this.mat.veci, nv, false);
      const sviti = inst(this.sklo, this.mat.sviti, nl, false);
      const body = new Float32Array(nl * 3);
      let im = 0, iv = 0;
      for (let i = 0; i < nl; i++) {
        const x = l[i * 4], y = l[i * 4 + 1], z = l[i * 4 + 2], v = l[i * 4 + 3];
        const uhel = sum(x + z * 7) * Math.PI * 2;
        d.position.set(x, y, z); d.rotation.set(0, uhel, 0); d.scale.set(1, 1, 1); d.updateMatrix();
        (v ? velke : male).setMatrixAt(v ? iv++ : im++, d.matrix);
        const dx = Math.cos(uhel), dz = -Math.sin(uhel), dal = v ? 1.4 : 0.7, vys = v ? 9.32 : 5.29;
        d.position.set(x + dx * dal, y + vys, z + dz * dal); d.updateMatrix();
        sviti.setMatrixAt(i, d.matrix);
        body.set([x + dx * dal, y + vys - 0.15, z + dz * dal], i * 3);
        prekazky.push(t.tx * 500 + x, t.tz * 500 + z, 0.12, 0);
      }
      const bg = new THREE.BufferGeometry();
      bg.setAttribute('position', new THREE.BufferAttribute(body, 3));
      const zar = new THREE.Points(bg, this.zar);
      skupina.add(zar);
    }
    const v = t.veci, pocty = new Map();
    for (let i = 0; i < v.length; i += 4) pocty.set(v[i + 3], (pocty.get(v[i + 3]) || 0) + 1);
    const meshe = new Map();
    for (const [typ, n] of pocty) if (this.veci[typ]) meshe.set(typ, { m: inst(this.veci[typ][0], this.mat.veci, n, typ >= 9), i: 0 });
    for (let i = 0; i < v.length; i += 4) {
      const e = meshe.get(v[i + 3]);
      if (!e) continue;
      d.position.set(v[i], v[i + 1], v[i + 2]); d.rotation.set(0, sum(v[i] * 3 + v[i + 2]) * 6.28, 0); d.scale.set(1, 1, 1); d.updateMatrix();
      e.m.setMatrixAt(e.i++, d.matrix);
      const r = this.polomer[v[i + 3]];
      if (r) prekazky.push(t.tx * 500 + v[i], t.tz * 500 + v[i + 2], r, 0);
    }
    t.prekazky = prekazky;
  }
}
