// Obloha, slunce, stíny, mlha, den a noc podle herního času, sníh.
import * as THREE from 'three';
import { U } from './materials.js';

const smooth = (a, b, x) => { const t = Math.max(0, Math.min(1, (x - a) / (b - a))); return t * t * (3 - 2 * t); };

// barvy a vektory se nevytvářejí znovu každý snímek
const B = { denH: new THREE.Color(0.19, 0.4, 0.75), denD: new THREE.Color(0.62, 0.74, 0.86), zapad: new THREE.Color(0.93, 0.55, 0.32), sluncZ: new THREE.Color(1, 0.6, 0.35), mesic: new THREE.Color(0.5, 0.6, 0.9), hemiD: new THREE.Color(0.82, 0.89, 1) };
const V = { smer: new THREE.Vector3(), l: new THREE.Vector3() };

export class Sky {
  constructor(scene) {
    this.scene = scene;
    this.uni = {
      horni: { value: new THREE.Color() }, dolni: { value: new THREE.Color() }, slunce: { value: new THREE.Vector3(0, 1, 0) },
      noc: U.noc, cas: { value: 0 }, mraky: { value: 0.45 },
    };
    this.dome = new THREE.Mesh(new THREE.SphereGeometry(1, 24, 12), new THREE.ShaderMaterial({
      uniforms: this.uni, side: THREE.BackSide, depthWrite: false, depthTest: false, fog: false,
      vertexShader: 'varying vec3 vD; void main(){ vD = position; vec4 p = projectionMatrix * vec4(mat3(viewMatrix) * position, 1.0); gl_Position = p.xyww; }',
      fragmentShader: `
        uniform vec3 horni, dolni, slunce; uniform float noc, cas, mraky; varying vec3 vD;
        float h(vec2 p){ return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5453); }
        float n(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f);
          return mix(mix(h(i), h(i+vec2(1,0)), f.x), mix(h(i+vec2(0,1)), h(i+vec2(1,1)), f.x), f.y); }
        void main(){
          vec3 d = normalize(vD);
          vec3 c = mix(dolni, horni, pow(clamp(d.y, 0.0, 1.0), 0.55));
          float s = max(dot(d, slunce), 0.0);
          c += vec3(1.0, 0.85, 0.6) * (pow(s, 900.0) * 3.0 + pow(s, 12.0) * 0.18) * (1.0 - noc);
          if (d.y > 0.01) {
            vec2 p = d.xz / (d.y + 0.08) * 1.3 + cas * 0.004;
            float m = n(p) * 0.55 + n(p * 2.3) * 0.3 + n(p * 5.1) * 0.15;
            m = smoothstep(1.0 - mraky, 1.0 - mraky + 0.3, m) * smoothstep(0.01, 0.15, d.y);
            c = mix(c, mix(vec3(0.95, 0.96, 0.98), vec3(0.09, 0.1, 0.14), noc) * (0.9 + 0.1 * n(p * 3.0)), m * 0.85);
            float hv = step(0.9985, h(floor(d.xz / (d.y + 0.3) * 260.0))) * noc * (1.0 - m);
            c += hv * 0.8;
          }
          gl_FragColor = vec4(c, 1.0);
          #include <colorspace_fragment>
        }`,
    }));
    this.dome.frustumCulled = false;
    this.dome.renderOrder = -10;
    scene.add(this.dome);

    this.hemi = new THREE.HemisphereLight(0xcfe3ff, 0x6b6253, 1.2);
    scene.add(this.hemi);
    this.sun = new THREE.DirectionalLight(0xfff2dd, 2.0);
    this.sun.castShadow = true;
    this.sun.shadow.mapSize.set(2048, 2048);
    const c = this.sun.shadow.camera;
    c.left = -90; c.right = 90; c.top = 90; c.bottom = -90; c.near = 10; c.far = 700;
    this.sun.shadow.bias = -0.0006;
    this.sun.shadow.normalBias = 0.6;
    scene.add(this.sun, this.sun.target);
    scene.fog = new THREE.Fog(0xbfd3e8, 250, 1500);

    // sníh (Vánoce)
    const n = 2500, p = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) p.set([Math.random() * 60 - 30, Math.random() * 30, Math.random() * 60 - 30], i * 3);
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(p, 3));
    const vl = document.createElement('canvas');
    vl.width = vl.height = 32;
    const vg = vl.getContext('2d'), gr = vg.createRadialGradient(16, 16, 2, 16, 16, 16);
    gr.addColorStop(0, '#fff'); gr.addColorStop(1, 'rgba(255,255,255,0)');
    vg.fillStyle = gr; vg.fillRect(0, 0, 32, 32);
    this.snih = new THREE.Points(g, new THREE.PointsMaterial({ color: 0xffffff, size: 0.1, map: new THREE.CanvasTexture(vl), transparent: true, opacity: 0.9, depthWrite: false }));
    this.snih.frustumCulled = false;
    this.snih.visible = false;
    scene.add(this.snih);
    this.dohled = 1500;
  }

  // hodina 0–24 herního času
  update(hodina, dt, kamera, stred) {
    const uhel = ((hodina - 6) / 12) * Math.PI;           // v 6 východ, v 18 západ (zimně nízko)
    const elev = Math.sin(uhel);
    const azim = -Math.PI / 2 + ((hodina - 12) / 12) * Math.PI;
    const vyska = Math.max(-0.3, elev) * 0.75;
    const smer = V.smer.set(Math.cos(vyska) * Math.sin(-azim - Math.PI / 2), Math.sin(vyska) + 0.02, Math.cos(vyska) * Math.cos(azim + Math.PI / 2)).normalize();
    const den = smooth(-0.12, 0.25, elev);
    const soumrak = 1 - Math.min(1, Math.abs(elev) / 0.35);
    U.noc.value = 1 - smooth(-0.15, 0.18, elev);
    this.uni.slunce.value.copy(smer);
    this.uni.cas.value += dt;
    const h = this.uni.horni.value, d = this.uni.dolni.value;
    h.setRGB(0.012, 0.02, 0.05).lerp(B.denH, den);
    d.setRGB(0.05, 0.065, 0.1).lerp(B.denD, den);
    d.lerp(B.zapad, soumrak * 0.65);
    this.scene.fog.color.copy(d);
    this.scene.fog.near = this.dohled * 0.22;
    this.scene.fog.far = this.dohled;
    const noc = U.noc.value;
    U.jas.value = 0.34 + 0.66 * den;
    this.sun.intensity = 2.1 * smooth(0.0, 0.3, elev) + 0.45 * noc;
    this.sun.color.setRGB(1, 0.94, 0.85).lerp(B.sluncZ, soumrak).lerp(B.mesic, noc);
    this.hemi.intensity = 0.45 + den * 0.95 + noc * 0.45;
    this.hemi.color.setRGB(0.3, 0.38, 0.6).lerp(B.hemiD, den);
    const l = noc > 0.8 ? V.l.set(0.3, 0.8, 0.4).normalize() : V.l.copy(smer).setY(Math.max(smer.y, 0.18)).normalize();
    // stíny se hýbou po krocích, ať nepoblikávají
    const sx = Math.round(stred.x / 2) * 2, sz = Math.round(stred.z / 2) * 2;
    this.sun.target.position.set(sx, stred.y, sz);
    this.sun.position.set(sx + l.x * 300, stred.y + l.y * 300, sz + l.z * 300);

    if (this.snih.visible) {
      const a = this.snih.geometry.attributes.position.array;
      for (let i = 0; i < a.length; i += 3) {
        a[i + 1] -= dt * (1.1 + (i % 7) * 0.1);
        a[i] += Math.sin(this.uni.cas.value + i) * dt * 0.3;
        if (a[i + 1] < 0) a[i + 1] += 30;
      }
      this.snih.geometry.attributes.position.needsUpdate = true;
      this.snih.position.set(kamera.position.x, kamera.position.y - 12, kamera.position.z);
    }
  }
}
