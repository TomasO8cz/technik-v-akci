// Dlaždice 500 m se dělí na menší díly, ať se kreslí jen to, co je v zorném poli (vše za hráčem odpadne).
import * as THREE from 'three';
import { USPORNE } from '../core/vykon.js';

// S grafickou kartou rozhoduje počet kreslicích volání (větší díly), bez ní počet bodů (menší díly). Změřeno na obou.
const DIL = USPORNE ? 125 : 250;                      // hrana dílu v metrech
const MIN_TRI = USPORNE ? 300 : 3000, MIN_INST = USPORNE ? 8 : 60;   // menší kusy se nedělí
const N = 500 / DIL;
const bunka = (x, z) => Math.min(N - 1, Math.max(0, Math.floor(z / DIL))) * N + Math.min(N - 1, Math.max(0, Math.floor(x / DIL)));

// Rozdělí indexovanou geometrii dlaždice podle polohy trojúhelníků. Body (atributy) zůstávají sdílené.
export function rozdelGeometrii(geo) {
  const idx = geo.index.array, pos = geo.attributes.position.array;
  if (idx.length < MIN_TRI * 3) return [geo];
  const pocet = new Uint32Array(N * N), kam = new Uint8Array(idx.length / 3);
  for (let t = 0; t < kam.length; t++) {
    const a = idx[t * 3] * 3, b = idx[t * 3 + 1] * 3, c = idx[t * 3 + 2] * 3;
    pocet[kam[t] = bunka((pos[a] + pos[b] + pos[c]) / 3, (pos[a + 2] + pos[b + 2] + pos[c + 2]) / 3)] += 3;
  }
  const dily = [...pocet].map((n) => (n ? new idx.constructor(n) : null)), k = new Uint32Array(N * N);
  for (let t = 0; t < kam.length; t++) { const d = kam[t]; for (let i = 0; i < 3; i++) dily[d][k[d]++] = idx[t * 3 + i]; }
  const out = [], v = new THREE.Vector3();
  for (const d of dily) {
    if (!d) continue;
    const g = new THREE.BufferGeometry();
    for (const [jm, a] of Object.entries(geo.attributes)) g.setAttribute(jm, a);
    g.setIndex(new THREE.BufferAttribute(d, 1));
    // obal jen z bodů tohoto dílu (computeBoundingSphere by počítal všechny body dlaždice)
    const box = new THREE.Box3();
    for (let i = 0; i < d.length; i++) box.expandByPoint(v.fromArray(pos, d[i] * 3));
    g.boundingBox = box;
    g.boundingSphere = box.getBoundingSphere(new THREE.Sphere());
    out.push(g);
  }
  return out;
}

// Instance (stromy, lampy, vybavení) rozdělí stejně.
export function rozdelInstance(skupina) {
  const m4 = new THREE.Matrix4(), barva = new THREE.Color();
  for (const im of skupina.children.filter((o) => o.isInstancedMesh && o.count > MIN_INST)) {
    const dily = new Map();
    for (let i = 0; i < im.count; i++) {
      im.getMatrixAt(i, m4);
      const d = bunka(m4.elements[12], m4.elements[14]);
      if (!dily.has(d)) dily.set(d, []);
      dily.get(d).push(i);
    }
    if (dily.size < 2) continue;
    for (const l of dily.values()) {
      const n = new THREE.InstancedMesh(im.geometry, im.material, l.length);
      l.forEach((i, k) => {
        im.getMatrixAt(i, m4); n.setMatrixAt(k, m4);
        if (im.instanceColor) { im.getColorAt(i, barva); n.setColorAt(k, barva); }
      });
      n.userData = { ...im.userData };
      n.receiveShadow = im.receiveShadow;
      n.computeBoundingSphere();
      skupina.add(n);
    }
    skupina.remove(im);
    im.dispose();
  }
}
