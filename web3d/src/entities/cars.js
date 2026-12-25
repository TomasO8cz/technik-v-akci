// Osobní auta (21 nejčastějších modelů v Brně) a firemní dodávka: modely, točící se kola, fyzika.
import * as THREE from 'three';
import { nactiGLB } from './character.js';

export class Auta {
  constructor(bin) {
    this.h = bin.json;
    this.data = bin.data;
    this.modely = new Map();
    this.laky = new Map();
    const mat = this.h.materialy;
    this.mat = {};
    for (const [jm, m] of Object.entries(mat)) {
      const o = { color: new THREE.Color(m.barva) };
      if (m.nepruhlednost < 1) Object.assign(o, { transparent: true, opacity: Math.max(0.3, m.nepruhlednost), depthWrite: false });
      if (m.svitivost) Object.assign(o, { emissive: new THREE.Color(m.barva), emissiveIntensity: m.svitivost });
      // sklo je jednostranné, aby se zevnitř dívalo čistě ven
      this.mat[jm] = new THREE.MeshStandardMaterial({ ...o, roughness: m.drsnost, metalness: m.kov * 0.6 });
    }
    const celkem = this.h.auta.reduce((s, a) => s + a.vaha, 0);
    let c = 0;
    this.kum = this.h.auta.map((a) => [(c += a.vaha / celkem), a.id]);
    let b = 0;
    const vb = this.h.barvy.reduce((s, x) => s + (x.vaha || 1), 0);
    this.barvy = this.h.barvy.map((x) => [(b += (x.vaha || 1) / vb), x.barva || x.hex || x]);
  }
  nahodne(r = Math.random()) { return (this.kum.find((k) => r <= k[0]) || this.kum[0])[1]; }
  barva(r = Math.random()) { return (this.barvy.find((k) => r <= k[0]) || this.barvy[0])[1]; }
  info(id) { return this.h.auta.find((a) => a.id === id) || this.h.kamiony.find((a) => a.id === id) || this.h.navesy.find((a) => a.id === id); }
  // kamion, návěs a jejich barvy podle četnosti
  zVahy(l, r = Math.random()) { let x = r * l.reduce((s, a) => s + a.vaha, 0); return l.find((a) => (x -= a.vaha) <= 0) || l[0]; }
  lak(hex) {
    let m = this.laky.get(hex);
    if (!m) { m = this.mat.lak.clone(); m.color.set(hex); this.laky.set(hex, m); }
    return m;
  }
  sablona(id) {
    let p = this.modely.get(id);
    if (!p) {
      const a = this.info(id);
      p = nactiGLB(this.data.subarray(a.glb[0], a.glb[0] + a.glb[1])).then((g) => g.scene);
      this.modely.set(id, p);
    }
    return p;
  }
  // auto se hned vytvoří jako prázdné, model se doplní po rozbalení
  vytvor(id, hex, { plne = true } = {}) {
    const a = this.info(id);
    const auto = new Auto(a, hex);
    this.sablona(id).then((s) => {
      const nahrad = (o) => { if (o.isMesh) { const n = o.material.name; o.material = n === 'lak' || n === 'plachta' ? this.lak(hex) : this.mat[n] || this.mat.plast; o.castShadow = true; } };
      const lod0 = s.getObjectByName('lod0'), lod1 = s.getObjectByName('lod1');
      const near = new THREE.Group(), far = lod1.clone(true);
      far.traverse(nahrad);
      if (plne) {
        const k = lod0.clone(true);
        k.traverse(nahrad);
        const kola = [];
        for (const o of [...k.children]) {
          if (!o.name.startsWith('kolo')) continue;
          const otoc = new THREE.Group(), spin = new THREE.Group();
          otoc.position.copy(o.position);
          o.position.set(0, 0, 0);
          spin.add(o); otoc.add(spin); k.add(otoc);
          const q = a.kola.find((x) => `kolo_${x.n}` === o.name);
          kola.push({ otoc, spin, x: otoc.position.x, z: otoc.position.z, r: q?.r || a.r, predni: !!q?.ridi });
        }
        near.add(k);
        auto.kola = kola;
        auto.telo = k.getObjectByName('karoserie') || k;
        // kabina: interiér se kreslí jen zblízka, volant a ručička se točí kolem svých os (uzly modelu je po zabalení nemají)
        const interier = k.getObjectByName('interier');
        if (interier) interier.traverse((o) => { o.castShadow = false; });
        auto.interier = interier;
        k.updateMatrixWorld(true);
        for (const jm of ['volant', 'rucicka']) {
          const o = k.getObjectByName(jm), d = a[jm];
          if (!o || !d?.p) continue;
          const osa = new THREE.Group(), toc = new THREE.Group();
          osa.position.fromArray(d.p); osa.rotation.z = -THREE.MathUtils.degToRad(d.sklon); osa.add(toc); k.add(osa);
          k.updateMatrixWorld(true);
          toc.attach(o);
          o.traverse((q) => { q.castShadow = false; });
          auto[jm] = toc;
          (auto.drobne ||= []).push(osa);
        }
      }
      auto.near = near; auto.far = far;
      auto.root.add(near, far);
      near.visible = plne; far.visible = !plne;
      auto.plne = plne;
      auto.poNacteni?.(auto);
    });
    return auto;
  }
}

export class Auto {
  constructor(info, hex) {
    this.info = info;
    this.hex = hex;
    this.root = new THREE.Group();
    this.kola = [];
    this.uhel = 0;
    this.r = info.r;
  }
  lod(d) {
    if (!this.near || !this.plne) return;
    const blizko = d < 45;
    this.near.visible = blizko;
    this.far.visible = !blizko;
    if (this.interier) this.interier.visible = d < 22;
    for (const o of this.drobne || []) o.visible = d < 22;
  }
  toc(ujeto, rizeni, kmh) {
    this.uhel -= ujeto / this.r;
    for (const k of this.kola) {
      k.spin.rotation.z = (this.uhel * this.r / k.r) % (Math.PI * 2);
      if (k.predni) k.otoc.rotation.y = -rizeni;
    }
    if (this.volant) this.volant.rotation.x = Math.max(-2.4, Math.min(2.4, rizeni * 7));
    const u = this.info.rucicka;
    if (this.rucicka && kmh !== undefined) this.rucicka.rotation.x = THREE.MathUtils.degToRad(u.uhel0 + (u.uhelMax - u.uhel0) * Math.min(1, kmh / u.max));
  }
  zrus() { this.root.removeFromParent(); }
}

// firemní dodávka: Transporter v oranžové se žebříkem, majákem a nápisem
export function firemniDodavka(auta) {
  const d = auta.vytvor('transporter', '#f28c00');
  const c = document.createElement('canvas');
  c.width = 512; c.height = 96;
  const g = c.getContext('2d');
  g.fillStyle = '#1d2733'; g.font = 'bold 52px system-ui, sans-serif'; g.textBaseline = 'middle';
  g.fillText('⚡ TECHNIK V AKCI', 8, 50);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  d.poNacteni = () => {
    const doplnky = new THREE.Group();
    const hlinik = new THREE.MeshLambertMaterial({ color: 0xc9ced3 });
    const tyc = (w, h, dd, x, y, z) => { const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, dd), hlinik); m.position.set(x, y, z); m.castShadow = true; doplnky.add(m); };
    const v = d.info.vyska, L = d.info.delka;
    for (const z of [-0.6, 0.6]) tyc(L * 0.6, 0.05, 0.05, -0.35, v + 0.08, z);
    for (const x of [-1.4, -0.4, 0.6]) tyc(0.05, 0.05, 1.45, x, v + 0.11, 0);
    for (const z of [-0.18, 0.18]) tyc(2.9, 0.04, 0.04, -0.5, v + 0.17, z);
    for (let x = -1.9; x <= 0.9; x += 0.3) tyc(0.035, 0.035, 0.38, x, v + 0.17, 0);
    const majak = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.12, 0.7), new THREE.MeshStandardMaterial({ color: 0xff8c00, emissive: 0xff7a00, emissiveIntensity: 0.4 }));
    majak.position.set(0.75, v + 0.1, 0);
    doplnky.add(majak);
    d.majak = majak;
    for (const s of [-1, 1]) {
      const n = new THREE.Mesh(new THREE.PlaneGeometry(2.1, 0.4), new THREE.MeshBasicMaterial({ map: tex, transparent: true, polygonOffset: true, polygonOffsetFactor: -2 }));
      n.position.set(-0.55, 0.88, s * (d.info.sirka / 2 - 0.02));
      if (s < 0) n.rotation.y = Math.PI;
      doplnky.add(n);
    }
    d.near.add(doplnky);
  };
  return d;
}

// ------------------------------------------------------------------ fyzika (jednostopý model s přilnavostí)
export class Fyzika {
  constructor(auto, world) {
    this.a = auto;
    this.world = world;
    this.x = 0; this.y = 0; this.z = 0; this.yaw = 0;
    this.v = 0; this.bok = 0; this.w = 0; this.rizeni = 0;
    this.pruz = { p: 0, vp: 0, r: 0, vr: 0 };
    this.sklon = 0; this.naklon = 0;
  }
  postav(x, z, yaw) {
    Object.assign(this, { x, z, yaw, v: 0, bok: 0, w: 0, rizeni: 0 });
    this.y = this.world.povrch(x, z);
    this.umisti(0);
  }
  get rychlost() { return Math.abs(this.v) * 3.6; }

  krok(dt, plyn, smer, rucni, vmax = 38) {
    const n = Math.ceil(dt / 0.012);
    const h = dt / n;
    let naraz = 0;
    for (let i = 0; i < n; i++) naraz = Math.max(naraz, this.dilci(h, plyn, smer, rucni, vmax));
    this.umisti(dt);
    return naraz;
  }
  dilci(dt, plyn, smer, rucni, vmax) {
    const a = this.a.info;
    const cil = smer * 0.62 / (1 + Math.abs(this.v) / 11);
    this.rizeni += Math.max(-dt * 2.2, Math.min(dt * 2.2, cil - this.rizeni));
    let ac = 0;
    if (plyn > 0) ac = this.v < -0.5 ? 9 * plyn : 4.6 * plyn * Math.max(0, 1 - Math.pow(this.v / vmax, 2));
    else if (plyn < 0) ac = this.v > 0.5 ? 9.5 * plyn : this.v > -7 ? 2.8 * plyn : 0;
    if (rucni) ac -= Math.sign(this.v) * 4.5;
    ac -= Math.sign(this.v) * (0.18 + 0.0009 * this.v * this.v) + 9.81 * Math.sin(this.sklon);
    const pred = this.v;
    this.v = Math.min(130 / 3.6, this.v + ac * dt);       // omezovač na 130 km/h
    if (!plyn && Math.abs(this.v) < 0.35) this.v *= Math.max(0, 1 - dt * 8);
    if (pred * this.v < 0 && !plyn) this.v = 0;
    // zatáčení omezené přilnavostí pneumatik
    let wcil = (this.v * Math.tan(this.rizeni)) / a.rozvor;
    const max = (rucni ? 14 : 9) / Math.max(3, Math.abs(this.v));
    wcil = Math.max(-max, Math.min(max, wcil));
    this.w += (wcil - this.w) * Math.min(1, dt * 9);
    this.bok += -this.w * this.v * dt * (rucni ? 0.55 : 0.12);
    this.bok *= Math.exp(-dt * (rucni ? 1.4 : 6.5));
    this.yaw += this.w * dt;
    const c = Math.cos(this.yaw), s = Math.sin(this.yaw);
    this.x += (c * this.v - s * this.bok) * dt;
    this.z += (s * this.v + c * this.bok) * dt;
    this.zrychleni = ac;

    // kolize: tři kruhy po délce
    const r = a.sirka / 2, d = a.delka / 2 - r;
    let naraz = 0;
    for (const k of [d, 0, -d]) {
      const c2 = Math.cos(this.yaw), s2 = Math.sin(this.yaw);
      const px = this.x + c2 * k, pz = this.z + s2 * k;
      const h = this.world.kolize(px, pz, r, this.y + 0.35);
      if (!h) continue;
      this.x += h.x - px; this.z += h.z - pz;
      let vx = c2 * this.v - s2 * this.bok, vz = s2 * this.v + c2 * this.bok;
      const dot = vx * h.nx + vz * h.nz;
      if (dot < 0) {
        vx -= h.nx * dot * 1.25; vz -= h.nz * dot * 1.25;
        naraz = Math.max(naraz, -dot);
        this.v = (vx * c2 + vz * s2) * 0.985;
        this.bok = -vx * s2 + vz * c2;
        this.w += (k / (d || 1)) * (-s2 * h.nx + c2 * h.nz) * Math.min(8, -dot) * 0.09;
      }
    }
    return naraz;
  }

  // posazení na povrch: čtyři kola zvlášť + pérování karoserie
  umisti(dt) {
    const a = this.a.info, c = Math.cos(this.yaw), s = Math.sin(this.yaw);
    const L = a.rozvor / 2, B = a.sirka / 2 - 0.15;
    const bod = (dx, dz) => this.world.povrch(this.x + c * dx - s * dz, this.z + s * dx + c * dz, this.y + 0.3, 0.7);
    const fl = bod(L, -B), fr = bod(L, B), rl = bod(-L, -B), rr = bod(-L, B);
    const ycil = (fl + fr + rl + rr) / 4;
    const dy = ycil - this.y;
    // zlomy terénu se tlumí jako pérováním, jinak auto na nich cuká
    const k = dt ? 1 - Math.exp(-dt * 14) : 1;
    this.y += dt ? Math.max(-12 * dt, Math.min(12 * dt, dy * k)) : dy;
    if (dt && Math.abs(dy) > 0.25) this.y = ycil - Math.sign(dy) * 0.25;
    this.sklon += (Math.atan2((fl + fr - rl - rr) / 2, a.rozvor) - this.sklon) * k;
    this.naklon += (Math.atan2((fr + rr - fl - rl) / 2, B * 2) - this.naklon) * k;
    const p = this.pruz;
    if (dt) {
      const cp = Math.max(-0.05, Math.min(0.05, (this.zrychleni || 0) * 0.0048));
      const cr = Math.max(-0.07, Math.min(0.07, this.w * this.v * 0.0065));
      p.vp += ((cp - p.p) * 90 - p.vp * 9) * dt; p.p += p.vp * dt;
      p.vr += ((cr - p.r) * 70 - p.vr * 8) * dt; p.r += p.vr * dt;
    }
    const root = this.a.root;
    root.position.set(this.x, this.y, this.z);
    root.rotation.set(0, -this.yaw, 0);
    root.rotateZ(this.sklon);
    root.rotateX(this.naklon);
    if (this.a.telo) this.a.telo.rotation.set(-p.r, 0, p.p);
    this.a.toc(this.v * dt, this.rizeni, this.rychlost);
  }
}
