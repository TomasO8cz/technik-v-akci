// Postavy (14 skinů, společná kostra) a 84 animací z vlákna postav.
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import * as SkeletonUtils from 'three/examples/jsm/utils/SkeletonUtils.js';

export const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
export const nactiGLB = (u8) => loader.parseAsync(u8.slice().buffer, '');

export class Postavy {
  constructor(bin) {
    this.h = bin.json;
    this.data = bin.data;
    this.cache = new Map();
    this.klipy = new Map();
  }
  kus([off, len]) { return this.data.subarray(off, off + len); }
  async animace() {
    const g = await nactiGLB(this.kus(this.h.anim));
    for (const c of g.animations) this.klipy.set(c.name.replace(/^.*\|/, ''), c);
  }
  katalog() { return this.h.postavy.filter((p) => !p.npc); }
  info(id) { return this.h.postavy.find((p) => p.id === id); }
  nahledURL(id, co = 'nahled') {
    const p = this.info(id);
    return URL.createObjectURL(new Blob([this.kus(p[co])], { type: 'image/webp' }));
  }
  portretURL(id) {
    if (!this.info(id)?.portret) return null;
    return (this.portrety ||= new Map()).get(id) || this.portrety.set(id, this.nahledURL(id, 'portret')).get(id);
  }
  sablona(id, dav) {
    const k = id + (dav ? ':dav' : '');
    let p = this.cache.get(k);
    if (!p) {
      const info = this.info(id) || this.h.postavy[0];
      p = nactiGLB(this.kus(dav && info.dav ? info.dav : info.glb)).then((g) => {
        g.scene.traverse((o) => {
          if (!o.isMesh) return;
          o.frustumCulled = false;
          const m = o.material;
          if (m.transparent || m.alphaTest > 0) { m.transparent = false; m.alphaTest = 0.45; m.alphaToCoverage = true; m.depthWrite = true; }
          m.roughness = Math.max(0.55, m.roughness ?? 1);
          m.metalness = Math.min(0.2, m.metalness ?? 0);
        });
        return g.scene;
      });
      this.cache.set(k, p);
    }
    return p;
  }
  async vytvor(id, dav = false) {
    const s = await this.sablona(id, dav);
    return new Postava(SkeletonUtils.clone(s), this.klipy);
  }
}

export class Postava {
  constructor(model, klipy) {
    this.root = new THREE.Group();
    this.model = model;
    model.rotation.y = Math.PI / 2;             // model kouká do +Z, hra do +X
    this.root.add(model);
    this.mixer = new THREE.AnimationMixer(model);
    this.klipy = klipy;
    this.akce = new Map();
    this.ted = null;
    this.stin(true);
    this.hraj('Idle', 0);
  }
  stin(v) { this.model.traverse((o) => { if (o.isMesh) o.castShadow = v; }); }
  set yaw(a) { this.root.rotation.y = -a; }
  get yaw() { return -this.root.rotation.y; }

  hraj(jmeno, prolnuti = 0.22, { jednou = false, rychlost = 1 } = {}) {
    let a = this.akce.get(jmeno);
    if (!a) {
      const k = this.klipy.get(jmeno);
      if (!k) return null;
      a = this.mixer.clipAction(k);
      this.akce.set(jmeno, a);
    }
    a.timeScale = rychlost;
    if (this.ted === a && !jednou) return a;
    a.reset();
    a.setLoop(jednou ? THREE.LoopOnce : THREE.LoopRepeat, Infinity);
    a.clampWhenFinished = jednou;
    a.enabled = true;
    if (this.ted && prolnuti > 0 && this.ted !== a) { a.play(); this.ted.crossFadeTo(a, prolnuti, false); }
    else { this.ted?.stop(); a.play(); }
    this.ted = a;
    this.jmeno = jmeno;
    return a;
  }
  trvani(jmeno) { return this.klipy.get(jmeno)?.duration || 1; }
  update(dt) { this.mixer.update(dt); }
  zrus() { this.mixer.stopAllAction(); this.root.removeFromParent(); }
}
