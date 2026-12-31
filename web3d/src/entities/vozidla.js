// Vozy DPMB podle vlákna vozů (ue/vozy): zblízka karoserie, skla, interiér, kola, podvozky, křídla dveří
// a ohebný měch; zdálky model z jednoho kusu. Články se kladou na trať jako pevný řetěz (nastroje/jizda.py).
import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';

const DOSTRACTU = 55;                                  // do této vzdálenosti se kreslí díly zblízka [m]
const uhel = (a) => Math.atan2(Math.sin(a), Math.cos(a));

export class Modely {
  constructor(bin) {
    this.h = bin.json;
    this.data = bin.data;
    this.cache = new Map();
    this.dily = new Map();
    this.slozene = new Map();
    this.mat = {
      lak: new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.38, metalness: 0.15, side: THREE.DoubleSide }),
      sklo: new THREE.MeshStandardMaterial({ color: 0x3c5560, roughness: 0.05, metalness: 0.4, transparent: true, opacity: 0.34, side: THREE.DoubleSide, depthWrite: false }),
      okno: new THREE.MeshStandardMaterial({ color: 0x1a1f22, roughness: 0.05, metalness: 0.5, transparent: true, opacity: 0.24, side: THREE.DoubleSide, depthWrite: false }),
      svitici: new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.DoubleSide }),
      uvnitr: new THREE.MeshLambertMaterial({ vertexColors: true, emissive: 0x262626, side: THREE.DoubleSide }),
    };
  }

  // která souprava pojede (podle skutečné vypravenosti na lince); dvě id spojená + je spřažená dvojice
  vyber(linka, typ, klic, vsedni) {
    const l = this.h.linky[linka];
    let v = (l?.typ === typ && (vsedni || !l.svatek?.length ? l.vsedni : l.svatek)) || [];
    v = v.filter((s) => s.vozy.every((id) => this.zaklad(id)));
    if (!v.length) v = this.h.vozy.filter((x) => x.typ === typ).map((x) => ({ vozy: [x.id], vaha: x.vaha }));
    const celkem = v.reduce((s, x) => s + x.vaha, 0);
    let r = ((klic * 2654435761) >>> 0) / 4294967296 * celkem;
    return (v.find((x) => (r -= x.vaha) <= 0) || v[0]).vozy.join('+');
  }
  zaklad(id) { return this.h.vozy.find((v) => v.id === id); }
  vozy(id) { return id.split('+').map((x) => this.zaklad(x)); }
  info(id) { return this.zaklad(id.split('+')[0]); }
  sprazeni(v) { return v.sprahly ? Math.max(0.3, v.sprahly - v.delka) : this.h.mezera; }
  delka(id) {
    return this.vozy(id).reduce((s, v, i, vse) => s + v.clanky.reduce((a, c) => a + c.delka + c.mezera, 0) + (i ? this.sprazeni(vse[i - 1]) : 0), 0);
  }

  geometrie(cast, barva) {
    const d = this.data, kus = (od, delka) => d.buffer.slice(d.byteOffset + od, d.byteOffset + od + delka);
    const p = new Int16Array(kus(cast.p, cast.v * 6));
    const n = new Int8Array(kus(cast.n, cast.v * 4));
    const t = cast.w === 2 ? new Uint16Array(kus(cast.t, cast.i * 2)) : new Uint32Array(kus(cast.t, cast.i * 4));
    const pos = new Float32Array(cast.v * 3), nor = new Float32Array(cast.v * 3), col = new Float32Array(cast.v * 3);
    for (let i = 0; i < cast.v; i++) for (let k = 0; k < 3; k++) {
      pos[i * 3 + k] = p[i * 3 + k] / 500;
      nor[i * 3 + k] = n[i * 4 + k] / 127;
      col[i * 3 + k] = k === 0 ? barva.r : k === 1 ? barva.g : barva.b;
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setAttribute('normal', new THREE.BufferAttribute(nor, 3));
    g.setAttribute('color', new THREE.BufferAttribute(col, 3));
    g.setIndex(new THREE.BufferAttribute(Uint32Array.from(t), 1));
    if (cast.u !== undefined) {
      const u = new Uint8Array(kus(cast.u, cast.v));
      g.setAttribute('ohyb', new THREE.BufferAttribute(Float32Array.from(u, (x) => x / 255), 1));
    }
    return g;
  }

  // části poskládané do skupin podle materiálu: {zaklad, sklo, svitici}
  slep(casti, zaklad) {
    const skup = { [zaklad]: [], sklo: [], svitici: [] };
    for (const c of casti) {
      if (c.mat === 'displej') continue;
      const m = this.h.materialy[c.mat] || { barva: '#888', svitivost: 0 };
      skup[c.mat === 'sklo' ? 'sklo' : m.svitivost || c.mat.startsWith('svetla') ? 'svitici' : zaklad].push(this.geometrie(c, new THREE.Color(m.barva)));
    }
    return Object.fromEntries(Object.entries(skup).map(([k, l]) => [k, l.length ? mergeGeometries(l) : null]));
  }
  dil(jmeno, zaklad = 'lak') {
    let g = this.dily.get(jmeno);
    if (!g) { g = this.slep(this.h.dily[jmeno] || [], zaklad); this.dily.set(jmeno, g); }
    return g;
  }

  // geometrie jednoho typu vozu (sdílená všemi vozy)
  sablona(id) {
    let s = this.cache.get(id);
    if (s) return s;
    const v = this.zaklad(id);
    s = v.clanky.map((cl, ci) => {
      const bezKol = cl.model.casti.filter((c) => !c.kolo);
      const kola = cl.model.kola.map((k, i) => ({ g: this.slep(cl.model.casti.filter((c) => c.kolo === i + 1), 'lak').lak, x: k[0], y: k[1], z: k[2], r: k[3] })).filter((k) => k.g);
      const d = cl.det;
      const poh = pohybM(v.pohyb[ci]);
      const sirka = Math.max(1.1, ...poh.podlaha.map((r) => Math.max(-r[2], r[3])));
      return {
        daleko: { ...this.slep(bezKol, 'lak'), kola },
        kar: this.dil(d.kar), uvnitr: this.dil(d.int, 'uvnitr'), okna: this.dil(d.sklo),
        kola: d.kola.map((k) => ({ ...k, g: this.dil(k.d).lak })).filter((k) => k.g),
        podvozky: d.podvozky.map((q) => ({ p: q.p, g: this.dil(q.d).lak })),
        dvere: d.dvere.map((q) => ({ ...q, kridla: q.kridla.map((k) => ({ ...k, g: this.dil(k.d) })) })),
        delka: cl.delka, mezera: cl.mezera, sirka, poh, ...mista(poh),
      };
    });
    this.cache.set(id, s);
    return s;
  }
}

// ---------------------------------------------------------------- chůze uvnitř (ue/vozy/pohyb.json), v metrech
// soustava článku: x dopředu, y nahoru (od země), z doprava
function pohybM(q) {
  const m = (a) => a / 100, bod = (p) => ({ x: m(p[0]), z: m(p[1]), y: m(p[2]) });
  const k = q.kabina;
  return {
    podlaha: q.podlaha_cm.map((r) => r.map(m)),                     // [x0, x1, z0, z1, výška]
    prekazky: q.prekazky.map((p) => p.box_cm.map(m)),               // [x0, x1, z0, z1, spodek, vršek]
    tyce: (q.tyce_cm || []).map((t) => t.map(m)),
    dvere: q.dvere.map((d) => ({ strana: d.strana, x0: m(d.x_cm[0]), x1: m(d.x_cm[1]), venku: bod(d.venku_cm), uvnitr: bod(d.uvnitr_cm) })),
    sedadla: q.sedadla_cm.map((s, i) => ({ x: m(s[0]), z: m(s[1]), h: m(s[2]), yaw: s[3] * Math.PI / 180, pristup: bod(q.sedadla_pristup_cm[i]) })),
    kabina: k && {
      konec: k.konec, ridic: { x: m(k.ridic_cm[0]), z: m(k.ridic_cm[1]), h: m(k.ridic_cm[2]) },
      zona: k.zona_cm.map(m),
    },
  };
}
export function podlahaV(poh, x, z) {
  let y = null;
  for (const [x0, x1, z0, z1, h] of poh.podlaha) if (x >= x0 && x <= x1 && z >= z0 && z <= z1) y = h;
  return y;
}
// vejde se tam postava (kruh o poloměru r)? vrací výšku podlahy, nebo null
export function stojiV(poh, x, z, odkud, r = 0.18) {
  const y = podlahaV(poh, x, z);
  if (y === null || (odkud !== undefined && Math.abs(y - odkud) > 0.41)) return null;
  for (const [x0, x1, z0, z1, y0, y1] of poh.prekazky) {
    if (y1 <= y + 0.25 || y0 >= y + 1.7) continue;
    const dx = Math.max(x0 - x, 0, x - x1), dz = Math.max(z0 - z, 0, z - z1);
    if (dx * dx + dz * dz < r * r) return null;
  }
  for (const [tx, tz] of poh.tyce) if ((tx - x) ** 2 + (tz - z) ** 2 < (r + 0.017) ** 2) return null;
  return y;
}
// kam posadit a postavit cestující a řidiče; kořen sedící postavy je 27 cm před středem sedáku
function mista(poh) {
  const sedadla = poh.sedadla.map((s) => ({ x: s.x + 0.27 * Math.cos(s.yaw), y: s.h - 0.45, z: s.z + 0.27 * Math.sin(s.yaw), yaw: s.yaw }));
  const stani = [];
  const zkus = (x, z) => { const y = stojiV(poh, x, z); if (y !== null && !stani.some((q) => Math.hypot(q.x - x, q.z - z) < 0.6)) stani.push({ x, y, z }); };
  for (const d of poh.dvere) if (d.strana === 'R') { zkus(d.uvnitr.x, 0.35); zkus(d.uvnitr.x - 0.45, -0.3); }
  if (poh.podlaha.length) for (let x = poh.podlaha[0][0] + 1; x < poh.podlaha[0][1] - 1; x += 1.7) zkus(x, 0);
  const r = poh.kabina?.konec === 'A' ? poh.kabina.ridic : null;
  return { sedadla, stani, ridic: r && { x: r.x + 0.05, y: r.h - 0.45, z: r.z } };
}

// ---------------------------------------------------------------- jeden vůz (nebo spřažená dvojice) ve světě
export class Vuz {
  constructor(modely, id) {
    this.id = id;
    this.info = modely.info(id);
    this.delka = modely.delka(id);
    this.root = new THREE.Group();
    this.clanky = [];
    this.klouby = [];
    this.vozy = [];
    this.kola = [];
    this.dvere = [];
    this.kridla = [];
    this.otevreno = 0;
    this.ujeto = 0;
    this.blizko = true;
    const M = modely.mat;
    const sit = (kam, g, mat, stin = false) => {
      if (!g) return null;
      const m = new THREE.Mesh(g, mat);
      m.castShadow = stin;
      if (mat === M.sklo || mat === M.okno) m.renderOrder = 3;
      kam.add(m);
      return m;
    };
    let od = 0;
    modely.vozy(id).forEach((v, vi, vse) => {
      if (vi) od += modely.sprazeni(vse[vi - 1]);
      const zac = this.clanky.length;
      this.vozy.push({ v, od, zac });
      modely.sablona(v.id).forEach((s) => {
        const i = this.clanky.length;
        const g = new THREE.Group(), blizko = new THREE.Group(), dal = new THREE.Group();
        dal.visible = false;
        g.add(blizko, dal);
        this.root.add(g);
        // zdálky
        sit(dal, s.daleko.lak, M.lak, true); sit(dal, s.daleko.svitici, M.svitici); sit(dal, s.daleko.sklo, M.sklo);
        for (const k of s.daleko.kola) { const m = sit(dal, k.g, M.lak); m.position.set(k.x, k.y, k.z); this.kola.push({ m, r: k.r }); }
        // zblízka
        sit(blizko, s.kar.lak, M.lak, true); sit(blizko, s.kar.svitici, M.svitici); sit(blizko, s.kar.sklo, M.sklo);
        sit(blizko, s.uvnitr.uvnitr, M.uvnitr); sit(blizko, s.uvnitr.svitici, M.svitici); sit(blizko, s.uvnitr.sklo, M.okno);
        sit(blizko, s.okna.sklo || s.okna.lak, M.okno);
        const c = { g, s, blizko, dal, stred: od + s.delka / 2, delka: s.delka, vuz: vi, k: i - zac, x: 0, y: 0, z: 0, yaw: 0, pitch: 0, podvozky: [], rejd: [] };
        od += s.delka + s.mezera;
        s.podvozky.forEach((q) => {
          const p = new THREE.Group();
          p.position.set(...q.p);
          sit(p, q.g, M.lak);
          blizko.add(p);
          c.podvozky.push({ g: p, x: q.p[0] });
        });
        for (const k of s.kola) {
          const osa = new THREE.Group();
          const pv = c.podvozky[k.podvozek];
          if (pv) osa.position.set(k.p[0] - pv.g.position.x, k.p[1] - pv.g.position.y, k.p[2] - pv.g.position.z);
          else osa.position.set(...k.p);
          const m = sit(osa, k.g, M.lak);
          (pv ? pv.g : blizko).add(osa);
          this.kola.push({ m, r: k.r });
          if (k.ridici) c.rejd.push({ g: osa, x: k.p[0] });
        }
        for (const d of s.dvere) {
          const kridla = d.kridla.map((k) => {
            const w = new THREE.Group();
            w.position.set(...k.p);
            sit(w, k.g.lak, M.lak); sit(w, k.g.svitici, M.svitici); sit(w, k.g.sklo, M.okno);
            blizko.add(w);
            return { w, p: k.p, o: k.o };
          });
          if (d.strana !== 'R') continue;               // otevírají se dveře u nástupiště (vpravo)
          this.dvere.push({ clanek: i, x: (d.x0 + d.x1) / 2, y: s.sirka });
          this.kridla.push(...kridla);
        }
        this.clanky.push(c);
      });
      for (const kl of v.klouby) {
        const vzor = modely.dil(kl.mech).lak;
        if (!vzor) continue;
        const g = new THREE.BufferGeometry();
        for (const n of ['position', 'normal']) g.setAttribute(n, vzor.attributes[n].clone());
        for (const n of ['color', 'ohyb']) g.setAttribute(n, vzor.attributes[n]);
        g.setIndex(vzor.index);
        const m = new THREE.Mesh(g, M.lak);
        m.position.x = kl.xa;
        m.frustumCulled = false;
        this.clanky[zac + kl.a].blizko.add(m);
        this.klouby.push({ a: zac + kl.a, b: zac + kl.b, xa: kl.xa, xb: kl.xb, m, vzor, yaw: 0, pitch: 0 });
      }
    });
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
      const m = new THREE.Mesh(new THREE.PlaneGeometry(d.sirka / 100, d.vyska / 100), new THREE.MeshBasicMaterial({ map: tex(320, 64, celo), toneMapped: false }));
      if (bok) m.position.set(d.x / 100, d.z / 100, d.y / 100 + 0.02);
      else { m.position.set(d.x / 100 + 0.04, d.z / 100, 0); m.rotation.y = Math.PI / 2; }
      this.clanky[0].g.add(m);
      this.disp.push(m);
    }
  }

  // Polohy článků na trati. bod(s, out) -> {x,y,z}, sPred = poloha přídě; bod2 totéž bez výšky (levnější).
  // Osa kloubu je pro oba sousední články stejné místo, takže se kloub nikdy nenatáhne.
  umisti(bod, sPred, bod2 = bod) {
    const za = (f) => (s) => {
      const o = {};
      if (s >= 0) return f(s, o);
      const a = f(0, {}), b = f(1, {});                   // před začátkem stopy rovně dozadu
      return { x: a.x + (b.x - a.x) * s, y: a.y, z: a.z + (b.z - a.z) * s };
    };
    const T = za(bod), T2 = za(bod2);
    for (const { v, od, zac } of this.vozy) {
      const Q = [];
      let s = sPred - od;
      const stred = v.clanky.map((c) => { const x = s - c.delka / 2; s -= c.delka + c.mezera; return x; });
      const osa = (k, m) => { const kl = v.klouby[Math.min(k, m)]; return k < m ? kl.xa : kl.xb; };
      const bodC = (k, x) => ({ x: Q[k].x + x * Math.cos(Q[k].yaw), y: Q[k].y + x * Math.tan(Q[k].pitch), z: Q[k].z + x * Math.sin(Q[k].yaw) });
      // článek, jehož body xa > xb leží v A a B
      const zBodu = (k, A, xa, B, xb) => {
        const dx = A.x - B.x, dz = A.z - B.z, L = Math.hypot(dx, dz);
        const yaw = L > 0.01 ? Math.atan2(dz, dx) : this.clanky[zac + k].yaw;
        const dy = (A.y ?? 0) - (B.y ?? 0);
        Q[k] = { x: A.x - Math.cos(yaw) * xa, y: (B.y ?? 0) - (dy * xb) / (xa - xb), z: A.z - Math.sin(yaw) * xa, yaw, pitch: Math.atan2(dy, L || 1) };
      };
      const vzd = (a, b) => Math.hypot(a.x - b.x, a.z - b.z);
      const naTrati = (k, sA, xa, xb, f) => {
        const A = f(sA), L = xa - xb;
        const sB = -najdi((q) => vzd(A, T2(-q)) - L, -(sA - L));
        zBodu(k, A, xa, f(sB), xb);
      };
      for (const q of v.razeni) {
        const k = q.clanek;
        if (q.zpusob === 'na_trati') naTrati(k, stred[k] + q.body_cm[0], q.body_cm[0], q.body_cm[1], T);
        else if (q.zpusob === 'za_kloub') {
          const J = bodC(q.soused, osa(q.soused, k)), xj = osa(k, q.soused), x = q.bod_cm, sg = x > xj ? 1 : -1;
          const sq = sg * najdi((t) => vzd(T2(sg * t), J) - Math.abs(x - xj), sg * (stred[k] + x));
          if (sg > 0) zBodu(k, T(sq), x, J, xj); else zBodu(k, J, xj, T(sq), x);
        } else if (q.zpusob === 'pres_clanek') {
          const m = q.soused, p = q.pres, J = bodC(m, osa(m, p)), L = Math.abs(osa(p, m) - osa(p, k)), [xa, xb] = q.body_cm, sg = k < m ? 1 : -1;
          const t = najdi((t) => { naTrati(k, sg * t, xa, xb, T2); return vzd(bodC(k, osa(k, p)), J) - L; }, sg * (stred[k] + xa), 0.6, 10);
          naTrati(k, sg * t, xa, xb, T);
        } else {                                           // mezi_klouby
          const [a, b] = [...q.sousedi].sort((x, y) => x - y);
          zBodu(k, bodC(a, osa(a, k)), osa(k, a), bodC(b, osa(b, k)), osa(k, b));
        }
      }
      Q.forEach((p, k) => {
        const c = this.clanky[zac + k];
        c.x = p.x; c.y = p.y; c.z = p.z; c.yaw = p.yaw; c.pitch = p.pitch;
        c.g.position.set(p.x, p.y, p.z);
        c.g.rotation.set(0, -p.yaw, 0);
        c.g.rotateZ(p.pitch);
      });
    }
    if (!this.blizko) return;
    // podvozky a řízená kola se natáčejí podle trati, měchy se ohýbají
    const smer = (s) => { const a = T2(s + 0.6), b = T2(s - 0.6); return Math.atan2(a.z - b.z, a.x - b.x); };
    for (const c of this.clanky) {
      for (const p of c.podvozky) p.g.rotation.y = -uhel(smer(sPred - c.stred + p.x) - c.yaw);
      for (const r of c.rejd) r.g.rotation.y = -Math.max(-0.7, Math.min(0.7, uhel(smer(sPred - c.stred + r.x) - c.yaw)));
    }
    for (const k of this.klouby) ohni(k, uhel(this.clanky[k.b].yaw - this.clanky[k.a].yaw), this.clanky[k.b].pitch - this.clanky[k.a].pitch);
  }
  doSveta(i, x, y, z, out = {}) {
    const g = this.clanky[i].g, c = Math.cos(this.clanky[i].yaw), s = Math.sin(this.clanky[i].yaw);
    out.x = g.position.x + c * x - s * z;
    out.y = g.position.y + y + x * Math.tan(this.clanky[i].pitch);
    out.z = g.position.z + s * x + c * z;
    return out;
  }
  pohyb(ujeto, dt, maOtevrene) {
    this.ujeto += ujeto;
    for (const k of this.kola) k.m.rotation.z = -(this.ujeto / k.r) % (Math.PI * 2);
    const cil = maOtevrene ? 1 : 0;
    if (this.otevreno !== cil) {
      this.otevreno = Math.max(0, Math.min(1, this.otevreno + (cil ? 1 : -1) * dt * 0.75));
      const t = this.otevreno;
      for (const q of this.kridla) {
        let j = 1;
        while (j < q.o.length - 1 && q.o[j][0] < t) j++;
        const a = q.o[j - 1], b = q.o[j], u = Math.max(0, Math.min(1, (t - a[0]) / (b[0] - a[0] || 1)));
        const v = (n) => a[n] + (b[n] - a[n]) * u;
        q.w.position.set(q.p[0] + v(1), q.p[1] + v(2), q.p[2] + v(3));
        q.w.rotation.y = (-v(4) * Math.PI) / 180;
      }
    }
  }
  detail(d) {
    const blizko = d < DOSTRACTU;
    if (blizko === this.blizko && this.nastaveno) return;
    this.nastaveno = true;
    this.blizko = blizko;
    for (const c of this.clanky) { c.blizko.visible = blizko; c.dal.visible = !blizko; }
  }
  zrus() {
    for (const d of this.disp || []) { d.material.map.dispose(); d.material.dispose(); d.geometry.dispose(); }
    for (const k of this.klouby) k.m.geometry.dispose();
    this.root.removeFromParent();
  }
}

// kořen rostoucí funkce f(s) poblíž s: rozšířit meze, pak půlit
function najdi(f, s, krok = 0.6, puleni = 14) {
  let a = s - krok, b = s + krok;
  for (let i = 0; i < 12; i++) { if (f(a) > 0) a -= krok; else if (f(b) < 0) b += krok; else break; }
  for (let i = 0; i < puleni; i++) { const m = (a + b) / 2; if (f(m) < 0) a = m; else b = m; }
  return (a + b) / 2;
}

// měch: bod se natočí se zadním článkem tím víc, čím větší má váhu (0 u předního, 1 u zadního)
function ohni(k, dyaw, dpitch) {
  if (Math.abs(dyaw - k.yaw) < 0.003 && Math.abs(dpitch - k.pitch) < 0.003) return;
  k.yaw = dyaw; k.pitch = dpitch;
  const cy = Math.cos(dyaw), sy = Math.sin(dyaw), cp = Math.cos(dpitch), sp = Math.sin(dpitch), u = k.vzor.attributes.ohyb.array;
  for (const [jmeno, vyska] of [['position', 0.6], ['normal', 0]]) {
    const z = k.vzor.attributes[jmeno].array, na = k.m.geometry.attributes[jmeno], c = na.array;
    for (let i = 0; i < u.length; i++) {
      const x = z[i * 3], y = z[i * 3 + 1], w = z[i * 3 + 2];
      const qx = x * cy - w * sy, qz = x * sy + w * cy;
      const rx = qx * cp - (y - vyska) * sp, ry = qx * sp + (y - vyska) * cp + vyska;
      c[i * 3] = x + (rx - x) * u[i];
      c[i * 3 + 1] = y + (ry - y) * u[i];
      c[i * 3 + 2] = w + (qz - w) * u[i];
    }
    na.needsUpdate = true;
  }
}
