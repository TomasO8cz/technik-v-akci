// Navigace po skutečných cestách: trasa na mapě, modrý pruh na zemi a světelný sloup v cíli.
import * as THREE from 'three';
import { naCare, bodNaCare } from '../core/mesto.js';

export class Navigace {
  constructor(G) {
    this.G = G;
    this.cil = null;
    this.trasa = null;
    this.t = 0;
    const max = 90;
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(max * 3 * 3), 3));
    const idx = [];
    for (let i = 0; i < max - 1; i++) { const a = i * 3; idx.push(a, a + 3, a + 1, a + 1, a + 3, a + 4, a + 1, a + 4, a + 2, a + 2, a + 4, a + 5); }
    geo.setIndex(idx);
    this.max = max;
    // šipky po trase (vzor v shaderu), kreslí se přes terén mírně nad vozovkou
    this.pruh = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color: 0x2f9bff, transparent: true, opacity: 0.6, depthWrite: false, side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: -8 }));
    this.pruh.frustumCulled = false;
    this.pruh.visible = false;
    this.pruh.renderOrder = 2;
    G.scene.add(this.pruh);
    this.sloup = new THREE.Mesh(new THREE.CylinderGeometry(1.1, 1.1, 90, 16, 1, true), new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending,
      uniforms: { barva: { value: new THREE.Color(0x2f9bff) }, cas: { value: 0 } },
      vertexShader: 'varying float vY; void main(){ vY = position.y + 45.0; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
      fragmentShader: 'uniform vec3 barva; uniform float cas; varying float vY; void main(){ float a = (1.0 - vY / 90.0) * (0.35 + 0.15 * sin(vY * 1.5 - cas * 4.0)); gl_FragColor = vec4(barva * a, a); }',
    }));
    this.sloup.visible = false;
    G.scene.add(this.sloup);
  }
  nastav(cil) {
    this.cil = cil;
    this.prepocitej();
    this.G.hud.zprava(`Cíl: ${cil.nazev}`, 3);
  }
  zrus() { this.cil = null; this.trasa = null; this.pruh.visible = false; this.sloup.visible = false; }
  prepocitej() {
    const h = this.G.hrac;
    this.trasa = this.G.mesto.trasa(h.x, h.z, this.cil.x, this.cil.z, h.rezim === 'auto', h.rezim === 'auto' ? h.yaw : undefined);
    this.rezim = h.rezim;
    this.t = 0;
  }
  // zbývající délka a pokyn na další odbočce
  popis() {
    if (!this.cil) return null;
    const h = this.G.hrac;
    const primo = Math.hypot(this.cil.x - h.x, this.cil.z - h.z);
    if (!this.trasa) return { delka: primo, pokyn: '' };
    const p = this.trasa.pts;
    const q = naCare(p, h.x, h.z);
    const zbyva = Math.max(0, this.trasa.delka - q.s);
    let pokyn = '', a = {}, b = {};
    if (h.rezim === 'auto' && zbyva > 25) {
      bodNaCare(p, q.s + 8, a);
      if (a.dx * Math.cos(h.yaw) + a.dz * Math.sin(h.yaw) < -0.5) return { delka: zbyva, pokyn: 'otoč se ↶' };
    }
    for (let s = q.s + 6; s < Math.min(this.trasa.delka - 4, q.s + 600); s += 5) {
      bodNaCare(p, s - 6, a); bodNaCare(p, s + 6, b);
      const u = Math.atan2(a.dx * b.dz - a.dz * b.dx, a.dx * b.dx + a.dz * b.dz);
      if (Math.abs(u) > 0.75) { pokyn = `za ${Math.round((s - q.s) / 10) * 10} m ${u > 0 ? 'vpravo ↱' : 'vlevo ↰'}`; break; }
    }
    return { delka: zbyva, pokyn: pokyn || 'rovně ↑' };
  }
  update(dt) {
    if (!this.cil) return;
    const G = this.G, h = G.hrac;
    this.t += dt;
    const d = Math.hypot(this.cil.x - h.x, this.cil.z - h.z);
    if (d < (h.rezim === 'pesky' ? 4 : 12) && !this.cil.zustat) { G.hud.zprava(`Jsi v cíli: ${this.cil.nazev}`, 3); this.zrus(); return; }
    // autem se přepočítá i tehdy, když jede proti navržené trase (otočka neproběhla)
    if (this.trasa && h.rezim === 'auto' && h.vozidlo.fyz.v > 3) {
      const q = naCare(this.trasa.pts, h.x, h.z), b = bodNaCare(this.trasa.pts, q.s + 5);
      this.proti = b.dx * Math.cos(h.yaw) + b.dz * Math.sin(h.yaw) < -0.3 ? (this.proti || 0) + dt : 0;
    } else this.proti = 0;
    if (this.t > 1 && (!this.trasa || h.rezim !== this.rezim || naCare(this.trasa.pts, h.x, h.z).d > 25 || this.proti > 1.5 || this.t > 30)) { this.proti = 0; this.prepocitej(); }
    const y = G.world.povrch(this.cil.x, this.cil.z);
    this.sloup.visible = d > 12;
    this.sloup.position.set(this.cil.x, y + 45, this.cil.z);
    this.sloup.material.uniforms.cas.value += dt;
    this.pruhUpdate();
  }
  pruhUpdate() {
    if (!this.trasa) { this.pruh.visible = false; return; }
    const G = this.G, h = G.hrac, p = this.trasa.pts;
    const q = naCare(p, h.x, h.z);
    const a = this.pruh.geometry.attributes.position.array;
    const krok = 2, b = {};
    let n = 0, yp = h.y;
    const sirka = h.rezim === 'pesky' ? 0.22 : 0.55;
    for (let s = q.s + 3; s < this.trasa.delka && n < this.max; s += krok, n++) {
      bodNaCare(p, s, b);
      const y = G.world.povrch(b.x, b.z, yp + 1.5) + 0.2;
      yp = y;
      const hrot = (n % 4 === 3) ? 0.6 : 0;
      a.set([b.x - b.dz * sirka - b.dx * hrot, y, b.z + b.dx * sirka - b.dz * hrot, b.x, y, b.z, b.x + b.dz * sirka - b.dx * hrot, y, b.z - b.dx * sirka - b.dz * hrot], n * 9);
    }
    this.pruh.geometry.attributes.position.needsUpdate = true;
    this.pruh.geometry.setDrawRange(0, Math.max(0, n - 1) * 12);
    this.pruh.visible = n > 1;
  }
}
