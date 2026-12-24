// Převzato beze změny z ue/postavy/gltf/lide.js (vlákno postav); upravovat tam, ne tady.
// Náhodní lidé do města pro three.js (vyzkoušeno s r188): stovky různých lidí, jeden materiál, jedna textura.
// Všichni mají stejnou kostru, takže stačí jedna malá textura s pohyby kostí pro celý dav. Každý kreslený člověk
// má svůj pohyb, fázi, výšku a čtyři barvy (vlasy, vršek, spodek, doplněk). Popis použití je v ../README.md.
import * as THREE from 'three';

const SEDA = 0.515;                 // šedá v atlasu (lineárně), kterou se barvy dělí
const ALIAS = { stoji: 'Idle', mluvi: 'Talk', tablet: 'Tablet', bezi: 'Run', sedi: 'SitRide', mobil: 'SitPhone', drzi: 'HoldPole' };
const VERTEX = `
uniform highp sampler2D uKosti; uniform float uCas;
attribute vec4 aAnim, aBarvy, oblast, kosti, vahy;
varying vec3 vObarveni;
vec3 barvaZ(float n) { vec3 c = vec3(floor(n / 65536.), mod(floor(n / 256.), 256.), mod(n, 256.)) / 255.; return pow(c, vec3(2.2)); }
vec4 kr0, kr1, kr2;
void kostiNa(float radek, float w) {
  int y = int(radek);
  for (int i = 0; i < KOSTI; i++) {
    float v = vahy[i] * w; if (v <= 0.) continue;
    int x = int(kosti[i]) * 3;
    kr0 += v * texelFetch(uKosti, ivec2(x, y), 0); kr1 += v * texelFetch(uKosti, ivec2(x + 1, y), 0); kr2 += v * texelFetch(uKosti, ivec2(x + 2, y), 0);
  }
}
void kostiSpocti() {
  float f = aAnim.z + uCas * aAnim.w, a = mod(floor(f), aAnim.y);
  kr0 = kr1 = kr2 = vec4(0.);
#ifdef PLYNULE
  float k = fract(f); kostiNa(aAnim.x + a, 1. - k); kostiNa(aAnim.x + mod(a + 1., aAnim.y), k);
#else
  kostiNa(aAnim.x + a, 1.);
#endif
  float s = 0.; for (int i = 0; i < KOSTI; i++) s += vahy[i];
  kr0 /= s; kr1 /= s; kr2 /= s;
}`;

export class Lide {
  /**
   * lod    [lide.glb, lide_l1.glb, lide_l2.glb] načtené GLTFLoaderem (klidně jen první, nebo jen poslední dva)
   * klipy  Map nebo objekt jméno -> AnimationClip z animace.glb
   * data   obsah lide.json
   * scena  kam se lidé kreslí
   */
  constructor({ lod, klipy, data, scena, vzdalenosti = [14, 38], fps = 15, stiny = false, pohyby = null, sada = 0, rnd = Math.random }) {
    this.data = data; this.scena = scena; this.vzdalenosti = vzdalenosti; this.pocet = 0; this.cas = { value: 0 };
    this.klip = (n) => (klipy.get ? klipy.get(n) : klipy[n]);
    this.m4 = new THREE.Matrix4(); this.q = new THREE.Quaternion(); this.v = new THREE.Vector3(); this.s = new THREE.Vector3(); this.nahore = new THREE.Vector3(0, 1, 0);
    this.koule = new THREE.Sphere(new THREE.Vector3(), 1.35); this.pohled = null;
    this.#kostra(lod[0].scene);
    this.#pohyby(pohyby || this.#potrebne(), fps);
    let atlas = null;
    for (const g of lod) g.scene.traverse((o) => { if (o.isMesh && o.material.map) atlas = o.material.map; });
    this.atlas = atlas;
    this.materialy = lod.map((_, i) => this.#material(i < 2));
    this.hloubka = stiny ? this.#material(false, true) : null;
    this.lide = data.lide.map((x, i) => ({ ...x, i }));
    if (sada) this.#vyber(sada, rnd);
    const chci = new Set([...this.lide.map((x) => x.id), ...Object.keys(data.veci)]);
    this.modely = new Map();                    // id -> [mesh pro každou úroveň]
    lod.forEach((g, i) => g.scene.traverse((o) => {
      if (!o.isSkinnedMesh) return;
      const id = chci.has(o.name) ? o.name : chci.has(o.parent?.name) ? o.parent.name : null;
      if (!id) return;
      if (!this.modely.has(id)) this.modely.set(id, []);
      this.modely.get(id)[i] = this.#davka(this.#tvar(o), i);
    }));
    this.sada = this.lide.filter((x) => this.modely.has(x.id));
    this.podleTypu = {};
    for (const x of this.sada) (this.podleTypu[x.typ] ||= []).push(x);
    this.veci = Object.fromEntries(Object.entries(data.veci).map(([n, b]) => [n, balik([0, 1, 2, 3].map((i) => b[i] || '#000000'))]));
  }

  // ------------------------------------------------------------ příprava
  #kostra(scena) {
    scena.updateMatrixWorld(true);
    let sk = null;
    scena.traverse((o) => { if (o.isSkinnedMesh && !sk) sk = o.skeleton; });
    this.koren = scena.clone(true);
    const smaz = [];
    this.koren.traverse((o) => { if (o.isMesh) smaz.push(o); });
    smaz.forEach((o) => o.removeFromParent());
    this.koren.updateMatrixWorld(true);
    this.jmena = []; this.kosti = [];
    this.koren.traverse((o) => { if (o.isBone) { this.jmena.push(o.name); this.kosti.push(o); } });
    this.klid = this.kosti.map((k) => k.matrixWorld.clone());
    this.inverze = this.klid.map((m) => m.clone().invert());
    this.index = new Map(this.jmena.map((n, i) => [n, i]));
  }

  #potrebne() {
    const D = this.data, s = new Set(['Idle', 'Talk', 'Listen', 'Run', 'Walk', 'SitRide', 'SitPhone', 'HoldPole', 'Tablet', 'DriveBus', 'DriveTram', 'HoldBrake', 'Validate']);
    for (const t of Object.values(D.typy)) t.chuze.forEach((c) => s.add(c.pohyb));
    for (const m of Object.values(D.mista)) for (const k of ['stoji', 'sedi', 'prijezd']) (m[k] || []).forEach((c) => s.add(c.pohyb));
    return [...s];
  }

  // pohyby všech kostí do jedné textury: řádek = snímek, 3 texely = kost
  #pohyby(jmena, fps) {
    const K = this.kosti.length, plan = [];
    let F = 0;
    for (const n of jmena) { const k = this.klip(n); if (!k) continue; const p = Math.max(2, Math.round(k.duration * fps)); plan.push([n, k, p]); F += p; }
    const d = new Uint16Array(K * 3 * F * 4), h = THREE.DataUtils.toHalfFloat, m = new THREE.Matrix4(), mix = new THREE.AnimationMixer(this.koren);
    const klid = this.kosti.map((k) => [k.position.clone(), k.quaternion.clone(), k.scale.clone()]);
    this.pohyby = {};
    let f = 0;
    for (const [n, klip, p] of plan) {
      this.pohyby[n] = { od: f, pocet: p, fps: p / klip.duration, ms: this.data.rychlost_ms[n] || 0 };
      this.kosti.forEach((k, i) => { k.position.copy(klid[i][0]); k.quaternion.copy(klid[i][1]); k.scale.copy(klid[i][2]); });
      mix.stopAllAction(); mix.clipAction(klip).reset().play();
      for (let i = 0; i < p; i++, f++) {
        mix.setTime((i / p) * klip.duration); this.koren.updateMatrixWorld(true);
        for (let b = 0; b < K; b++) {
          const e = m.multiplyMatrices(this.kosti[b].matrixWorld, this.inverze[b]).elements, o = (f * K + b) * 12;
          for (let r = 0; r < 3; r++) for (let c = 0; c < 4; c++) d[o + r * 4 + c] = h(e[c * 4 + r]);
        }
      }
    }
    mix.stopAllAction(); mix.uncacheRoot(this.koren);
    this.kosti.forEach((k, i) => { k.position.copy(klid[i][0]); k.quaternion.copy(klid[i][1]); k.scale.copy(klid[i][2]); });
    this.texKosti = new THREE.DataTexture(d, K * 3, F, THREE.RGBAFormat, THREE.HalfFloatType); this.texKosti.needsUpdate = true;
  }

  #material(plynule, hloubka = false) {
    const m = hloubka ? new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking }) : new THREE.MeshLambertMaterial({ map: this.atlas, side: plynule ? THREE.DoubleSide : THREE.FrontSide });      // kabát je zevnitř vidět, obal do dálky je uzavřený
    m.defines = { ...(m.defines || {}), KOSTI: plynule ? 4 : 2, ...(plynule ? { PLYNULE: 1 } : {}) };
    m.onBeforeCompile = (s) => {
      s.uniforms.uKosti = { value: this.texKosti }; s.uniforms.uCas = this.cas;
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>' + VERTEX)
        .replace('#include <beginnormal_vertex>', 'kostiSpocti(); vec3 objectNormal = vec3(dot(kr0.xyz, normal), dot(kr1.xyz, normal), dot(kr2.xyz, normal));')
        .replace('#include <begin_vertex>', (hloubka ? 'kostiSpocti();' : '') + `vec3 transformed = vec3(dot(kr0, vec4(position, 1.)), dot(kr1, vec4(position, 1.)), dot(kr2, vec4(position, 1.)));
          vObarveni = (oblast.x * barvaZ(aBarvy.x) + oblast.y * barvaZ(aBarvy.y) + oblast.z * barvaZ(aBarvy.z) + oblast.w * barvaZ(aBarvy.w)) / ${SEDA} + (1. - clamp(dot(oblast, vec4(1.)), 0., 1.));`);
      if (!hloubka) s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vObarveni;').replace('#include <color_fragment>', '#include <color_fragment>\ndiffuseColor.rgb *= vObarveni;');
    };
    m.customProgramCacheKey = () => 'lide' + plynule + hloubka;
    return m;
  }

  // tvar převedený do společného klidového prostoru, funguje i po dodatečném zmenšení (quantize, meshopt)
  #tvar(o) {
    const g = o.geometry, sk = o.skeleton, n = g.attributes.position.count, D = new THREE.Matrix4().multiplyMatrices(this.klid[this.index.get(sk.bones[0].name)], sk.boneInverses[0]).multiply(o.bindMatrix), N = new THREE.Matrix3().getNormalMatrix(D);
    const P = new Float32Array(n * 3), Q = new Int8Array(n * 4), U = new Float32Array(n * 2), O = new Uint8Array(n * 4), J = new Uint8Array(n * 4), W = new Uint8Array(n * 4), a = g.attributes, v = new THREE.Vector3(), pre = sk.bones.map((b) => this.index.get(b.name));
    for (let i = 0; i < n; i++) {
      v.fromBufferAttribute(a.position, i).applyMatrix4(D).toArray(P, i * 3);
      v.fromBufferAttribute(a.normal, i).applyMatrix3(N).normalize(); Q[i * 4] = v.x * 127; Q[i * 4 + 1] = v.y * 127; Q[i * 4 + 2] = v.z * 127;
      U[i * 2] = a.uv.getX(i); U[i * 2 + 1] = a.uv.getY(i);
      const c = a.color, x = ['getX', 'getY', 'getZ', 'getW'], w = x.map((f, k) => [a.skinWeight[f](i), pre[a.skinIndex[f](i)]]).sort((p, q) => q[0] - p[0]);      // nejsilnější kosti první, v dálce stačí dvě
      for (let k = 0; k < 4; k++) { O[i * 4 + k] = c && c[x[k]](i) > 0.5 ? 255 : 0; W[i * 4 + k] = Math.round(w[k][0] * 255); J[i * 4 + k] = w[k][0] > 0 ? w[k][1] : 0; }
    }
    const G = new THREE.BufferGeometry(), A = (n_, arr, s, norm) => G.setAttribute(n_, new THREE.BufferAttribute(arr, s, norm));
    A('position', P, 3); A('normal', Q, 4, true); A('uv', U, 2); A('oblast', O, 4, true); A('kosti', J, 4); A('vahy', W, 4, true);
    G.setIndex(g.index ? new THREE.BufferAttribute(n < 65536 ? Uint16Array.from(g.index.array) : Uint32Array.from(g.index.array), 1) : null);
    return G;
  }

  #davka(g, uroven) {
    const d = { g, uroven, kap: 0, pocet: 0, mesh: null };
    this.#zvetsi(d, 8);
    return d;
  }
  #zvetsi(d, kap) {
    const stary = d.mesh, g = new THREE.BufferGeometry();
    for (const n of ['position', 'normal', 'uv', 'oblast', 'kosti', 'vahy']) g.setAttribute(n, d.g.attributes[n]);
    g.setIndex(d.g.index);
    for (const n of ['aAnim', 'aBarvy']) { const a = new THREE.InstancedBufferAttribute(new Float32Array(kap * 4), 4); a.setUsage(THREE.DynamicDrawUsage); if (stary) a.array.set(stary.geometry.attributes[n].array); g.setAttribute(n, a); }
    const m = new THREE.InstancedMesh(g, this.materialy[d.uroven], kap);
    if (stary) { m.instanceMatrix.array.set(stary.instanceMatrix.array); stary.removeFromParent(); stary.geometry.attributes.aAnim = null; delete stary.geometry.attributes.aAnim; stary.dispose(); }
    m.instanceMatrix.setUsage(THREE.DynamicDrawUsage); m.frustumCulled = false; m.count = 0; m.visible = false; m.name = 'lide';
    if (this.hloubka) { m.customDepthMaterial = this.hloubka; m.castShadow = d.uroven > 0; }
    d.mesh = m; d.kap = kap; this.scena.add(m);
  }

  // menší výběr lidí (telefony): z každého typu poměrná část, aby zůstaly děti, senioři i povolání
  #vyber(n, rnd) {
    const k = n / this.lide.length, typy = {};
    for (const x of this.lide) (typy[x.typ] ||= []).push(x);
    this.lide = Object.values(typy).flatMap((t) => { t.sort(() => rnd() - 0.5); return t.slice(0, Math.max(1, Math.round(t.length * k))); });
  }

  // ------------------------------------------------------------ kdo to bude
  /** Náhodný člověk pro místo z lide.json (chodnik, zastavka, ve_voze, namesti, u_skoly, obchod, stavba). typ se dá vynutit. */
  nahodny(misto = 'chodnik', { rnd = Math.random, sezona = 'zima', typ = null, vecer = false } = {}) {
    const D = this.data, M = D.mista[misto] || D.mista.chodnik, P = D.pravidla['sezona_' + sezona];
    if (!typ) typ = vyber(Object.entries(M.typy).filter(([t]) => this.podleTypu[t] && !(vecer && (t === 'holka' || t === 'kluk'))).map(([t, v]) => [t, v]), rnd);
    let kdo = this.podleTypu[typ] || this.sada;
    const zima = rnd() < P.zima, vhodni = kdo.filter((x) => x.sezona === 'vzdy' || (x.sezona === 'zima') === zima);
    if (vhodni.length) kdo = vhodni;
    let x = kdo[(rnd() * kdo.length) | 0];
    for (let i = 0; i < 4 && this.posledni?.includes(x.id); i++) x = kdo[(rnd() * kdo.length) | 0];
    (this.posledni ||= []).push(x.id); if (this.posledni.length > D.pravidla.naposledy_neopakovat) this.posledni.shift();
    const T = D.typy[typ], ch = T.chuze[vyberI(T.chuze.map((c) => c.vaha), rnd)], b = {};
    for (const o of ['vlasy', 'vrch', 'spodek', 'doplnek']) { const s = x.barvy[o]; b[o] = s ? s[(rnd() * s.length) | 0] : '#808080'; }
    if (x.oblek) b.spodek = b.vrch;
    return { id: x.id, typ, barvy: balik([b.vlasy, b.vrch, b.spodek, b.doplnek]), hex: b, vel: T.meritko[0] + rnd() * (T.meritko[1] - T.meritko[0]), v: ch.od_ms + rnd() * (ch.do_ms - ch.od_ms), chuze: ch.pohyb, faze: rnd(), zbozi: balik(['#272729', ['#3b2a20', '#1f2630', '#5a4632', '#6b1f24'][(rnd() * 4) | 0], '#ced1d6', '#000000']) };
  }
  /** Co má člověk na místě dělat, když nejde: pohyb podle vah z lide.json. druh: stoji, sedi, prijezd */
  coDela(misto, druh = 'stoji', rnd = Math.random) { const s = this.data.mista[misto]?.[druh] || this.data.mista.chodnik.stoji; return s[vyberI(s.map((x) => x.vaha), rnd)].pohyb; }

  // ------------------------------------------------------------ každý snímek: zacni, clovek pro každého, hotovo
  zacni(dt, kamera = null) {
    this.cas.value += dt; this.pocet = 0;
    for (const u of this.modely.values()) for (const d of u) if (d) d.pocet = 0;
    if (kamera) { kamera.updateMatrixWorld(); (this.pohled ||= new THREE.Frustum()).setFromProjectionMatrix(this.m4.multiplyMatrices(kamera.projectionMatrix, kamera.matrixWorldInverse)); } else this.pohled = null;
  }

  /** x, y, z chodidla; yaw směr chůze v rovině (cos yaw, sin yaw) = (x, z); pohyb jméno z animace.json, nebo jde; d vzdálenost od kamery */
  clovek(c, x, y, z, yaw, pohyb = 'jde', d = 0) {
    if (this.pohled) { this.koule.center.set(x, y + 0.9 * c.vel, z); if (!this.pohled.intersectsSphere(this.koule)) return false; }
    const n = pohyb === 'jde' ? c.chuze : ALIAS[pohyb] || pohyb, p = this.pohyby[n] || this.pohyby.Idle;
    this.q.setFromAxisAngle(this.nahore, Math.PI / 2 - yaw);
    this.m4.compose(this.v.set(x, y, z), this.q, this.s.setScalar(c.vel));
    const rychl = p.fps * (p.ms ? (pohyb === 'jde' ? c.v : p.ms * c.vel * 1.1) / (p.ms * c.vel) : 1), u = d < this.vzdalenosti[0] ? 0 : d < this.vzdalenosti[1] ? 1 : 2;
    this.#pridej(c.id, u, p, c.faze * p.pocet, rychl, c.barvy);
    const vec = u < 2 && this.data.v_ruce[n];
    if (vec) this.#pridej(vec, u, p, c.faze * p.pocet, rychl, vec === 'SM_Kufrik' ? c.zbozi : this.veci[vec]);
    this.pocet++;
    return true;
  }
  #pridej(id, u, p, faze, rychl, barvy) {
    const U = this.modely.get(id); if (!U) return;
    let d = U[u]; for (let k = 1; !d && k < 3; k++) d = U[u - k] || U[u + k];
    if (!d) return;
    if (d.pocet >= d.kap) this.#zvetsi(d, d.kap * 2);
    const i = d.pocet++, A = d.mesh.geometry.attributes, a = A.aAnim.array, b = A.aBarvy.array;
    this.m4.toArray(d.mesh.instanceMatrix.array, i * 16);
    a[i * 4] = p.od; a[i * 4 + 1] = p.pocet; a[i * 4 + 2] = faze; a[i * 4 + 3] = rychl;
    b[i * 4] = barvy[0]; b[i * 4 + 1] = barvy[1]; b[i * 4 + 2] = barvy[2]; b[i * 4 + 3] = barvy[3];
  }

  hotovo() {
    for (const U of this.modely.values()) for (const d of U) {
      if (!d) continue;
      const m = d.mesh; m.count = d.pocet; m.visible = d.pocet > 0;
      if (!d.pocet) continue;
      for (const [a, s] of [[m.instanceMatrix, 16], [m.geometry.attributes.aAnim, 4], [m.geometry.attributes.aBarvy, 4]]) { a.clearUpdateRanges(); a.addUpdateRange(0, d.pocet * s); a.needsUpdate = true; }
    }
  }

  // ------------------------------------------------------------ jeden člověk zvlášť (zadavatel mise, rozhovor zblízka)
  /** Vrátí Group s vlastní kostrou; hraje se na něm THREE.AnimationMixer se stejnými klipy. Čelem k +Z. */
  samostatny(c) {
    const U = this.modely.get(c.id), g0 = U.find((d) => d).g, g = new THREE.BufferGeometry(), O = g0.attributes.oblast, n = O.count, C = new Float32Array(n * 3), t = [...c.barvy].map((x) => new THREE.Color(x));
    for (let i = 0; i < n; i++) { let s = -1; for (let k = 0; k < 4; k++) if (O.array[i * 4 + k] > 127) s = k; for (let k = 0; k < 3; k++) C[i * 3 + k] = s < 0 ? 1 : t[s].getComponent ? t[s].getComponent(k) / SEDA : [t[s].r, t[s].g, t[s].b][k] / SEDA; }
    g.setAttribute('position', g0.attributes.position); g.setAttribute('normal', g0.attributes.normal); g.setAttribute('uv', g0.attributes.uv); g.setAttribute('skinIndex', g0.attributes.kosti); g.setAttribute('skinWeight', g0.attributes.vahy); g.setAttribute('color', new THREE.BufferAttribute(C, 3)); g.setIndex(g0.index);
    const kor = this.koren.clone(true), k = new Map(); kor.traverse((o) => { if (o.isBone) k.set(o.name, o); });
    const m = new THREE.SkinnedMesh(g, (this.matJeden ||= new THREE.MeshLambertMaterial({ map: this.atlas, vertexColors: true, side: THREE.DoubleSide })));
    m.frustumCulled = false; m.normalizeSkinWeights(); kor.add(m); kor.updateMatrixWorld(true); m.bind(new THREE.Skeleton(this.jmena.map((j) => k.get(j)), this.inverze.map((x) => x.clone())), new THREE.Matrix4());
    const G = new THREE.Group(); G.add(kor); G.scale.setScalar(c.vel); return G;
  }
}

function balik(h) { return Float64Array.from(h.map((x) => parseInt(x.slice(1), 16))); }
function vyberI(v, rnd) { let r = rnd() * v.reduce((a, b) => a + b, 0); for (let i = 0; i < v.length; i++) if ((r -= v[i]) < 0) return i; return v.length - 1; }
function vyber(s, rnd) { return s[vyberI(s.map((x) => x[1]), rnd)][0]; }
