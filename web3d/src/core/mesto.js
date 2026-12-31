// Společná data města: čtvrti, graf ulic (navigace, doprava, chodci) a přehledová mapa.
import { Reader } from './bin.js';

export const T_AUTO = 1, T_VPRED = 2, T_VZAD = 4, T_MOST = 8, T_TUNEL = 16;
const G = 60; // buňka mřížky hran [m]
const SIRKY = [11, 10, 8.5, 7.5, 6, 5, 3.8];   // šířka vozovky podle třídy [m]

export function dekodujMesto(u8) {
  const r = new Reader(u8);
  const cast = () => r.bytes(r.u32());
  const meta = JSON.parse(new TextDecoder().decode(cast()));
  const g = new Reader(cast()), o = new Reader(cast());

  const qu = g.cara(2);
  const uzly = new Float32Array(qu.length);
  for (let i = 0; i < qu.length; i++) uzly[i] = qu[i] / 10;
  const n = g.var();
  const hrany = new Array(n);
  let pa = 0;
  for (let i = 0; i < n; i++) {
    const a = pa + g.svar(), b = a + g.svar();
    pa = a;
    const cls = g.u8(), fl = g.u8(), jm = g.var(), m = g.var();
    const pts = new Float32Array((m + 2) * 2);
    pts[0] = uzly[a * 2]; pts[1] = uzly[a * 2 + 1];
    let px = qu[a * 2], pz = qu[a * 2 + 1];
    for (let k = 1; k <= m; k++) { px += g.svar(); pz += g.svar(); pts[k * 2] = px / 10; pts[k * 2 + 1] = pz / 10; }
    pts[m * 2 + 2] = uzly[b * 2]; pts[m * 2 + 3] = uzly[b * 2 + 1];
    let L = 0;
    for (let k = 2; k < pts.length; k += 2) L += Math.hypot(pts[k] - pts[k - 2], pts[k + 1] - pts[k - 1]);
    hrany[i] = { i, a, b, cls, fl, jm, pts, L };
  }

  const plochy = [];
  for (let i = o.u32(); i > 0; i--) {
    const typ = o.u8(), rings = [];
    for (let k = o.u16(); k > 0; k--) {
      const m = o.u16(), a = new Int32Array(m * 2);
      for (let j = 0; j < m * 2; j++) a[j] = o.i32();
      rings.push(a);
    }
    plochy.push({ typ, rings });
  }
  const trate = [];
  for (let i = o.u32(); i > 0; i--) {
    const typ = o.u8(), m = o.u16(), a = new Int32Array(m * 2);
    for (let j = 0; j < m * 2; j++) a[j] = o.i32();
    trate.push({ typ, pts: a });
  }
  return new Mesto(meta, uzly, hrany, plochy, trate);
}

// nejbližší bod na lomené čáře; vrací {d, x, z, s (vzdálenost od začátku), i (úsek)}
export function naCare(pts, x, z) {
  let nej = { d: Infinity, x: 0, z: 0, s: 0, i: 0 }, s = 0;
  for (let k = 0; k + 3 < pts.length; k += 2) {
    const ax = pts[k], az = pts[k + 1], dx = pts[k + 2] - ax, dz = pts[k + 3] - az;
    const L2 = dx * dx + dz * dz || 1e-9;
    const t = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / L2));
    const qx = ax + dx * t, qz = az + dz * t, d = Math.hypot(x - qx, z - qz);
    const L = Math.sqrt(L2);
    if (d < nej.d) nej = { d, x: qx, z: qz, s: s + t * L, i: k / 2 };
    s += L;
  }
  return nej;
}
// bod na čáře ve vzdálenosti s: {x, z, dx, dz}
export function bodNaCare(pts, s, out = {}) {
  let k = 0;
  for (; k + 3 < pts.length; k += 2) {
    const dx = pts[k + 2] - pts[k], dz = pts[k + 3] - pts[k + 1];
    const L = Math.hypot(dx, dz);
    if (s <= L || k + 5 >= pts.length) {
      const t = L ? Math.max(0, Math.min(1, s / L)) : 0;
      out.x = pts[k] + dx * t; out.z = pts[k + 1] + dz * t;
      out.dx = L ? dx / L : 1; out.dz = L ? dz / L : 0;
      return out;
    }
    s -= L;
  }
  out.x = pts[0]; out.z = pts[1]; out.dx = 1; out.dz = 0;
  return out;
}

export class Mesto {
  constructor(meta, uzly, hrany, plochy, trate) {
    Object.assign(this, { meta, uzly, hrany, plochy, trate });
    this.sousede = Array.from({ length: uzly.length / 2 }, () => []);
    this.mrizka = new Map();
    for (const h of hrany) {
      this.sousede[h.a].push(h);
      if (h.b !== h.a) this.sousede[h.b].push(h);
      const uz = new Set();
      const p = h.pts;
      for (let k = 0; k + 3 < p.length; k += 2) {
        const L = Math.hypot(p[k + 2] - p[k], p[k + 3] - p[k + 1]);
        const m = Math.max(1, Math.ceil(L / (G / 2)));
        for (let j = 0; j <= m; j++) uz.add(this.bunka(p[k] + (p[k + 2] - p[k]) * j / m, p[k + 1] + (p[k + 3] - p[k + 1]) * j / m));
      }
      for (const c of uz) { let l = this.mrizka.get(c); if (!l) this.mrizka.set(c, (l = [])); l.push(h); }
    }
  }
  bunka(x, z) { return Math.floor(x / G) * 100000 + Math.floor(z / G); }
  hranyKolem(x, z, r) {
    const uz = new Set();
    for (let a = Math.floor((x - r) / G); a <= Math.floor((x + r) / G); a++) {
      for (let b = Math.floor((z - r) / G); b <= Math.floor((z + r) / G); b++) {
        const l = this.mrizka.get(a * 100000 + b);
        if (l) for (const h of l) uz.add(h);
      }
    }
    return uz;
  }
  // nejbližší hrana splňující filtr
  nejblizsi(x, z, filtr = () => true, max = 400) {
    for (const r of [40, 130, max]) {
      let nej = null;
      for (const h of this.hranyKolem(x, z, r)) {
        if (!filtr(h)) continue;
        const q = naCare(h.pts, x, z);
        if (!nej || q.d < nej.d) nej = { ...q, h };
      }
      if (nej && nej.d <= r) return nej;
      if (r === max) return nej;
    }
    return null;
  }
  ulice(x, z) {
    const n = this.nejblizsi(x, z, (h) => h.jm > 0, 80);
    return n ? this.meta.jmena[n.h.jm] : '';
  }
  ctvrt(x, z) {
    for (const c of this.meta.ctvrti) {
      let uvnitr = false;
      for (const ring of c.obrys) {
        for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
          const [xi, zi] = ring[i], [xj, zj] = ring[j];
          if (zi > z !== zj > z && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi) uvnitr = !uvnitr;
        }
      }
      if (uvnitr) return c.nazev;
    }
    return '';
  }

  // silnice, po které se jede: nejbližší, ale jednosměrka proti směru auta se nebere, když je vedle správná
  hranaProAuto(x, z, yaw) {
    let nej = null;
    for (const r of [30, 130, 1500]) {
      for (const h of this.hranyKolem(x, z, r)) {
        if (!(h.fl & T_AUTO)) continue;
        const q = naCare(h.pts, x, z), k = q.i * 2, p = h.pts;
        let trest = 0;
        if (yaw !== undefined && h.fl & (T_VPRED | T_VZAD)) {
          const smer = Math.atan2(p[k + 3] - p[k + 1], p[k + 2] - p[k]) + (h.fl & T_VZAD ? Math.PI : 0);
          if (Math.cos(smer - yaw) < 0) trest = 25;
        }
        if (!nej || q.d + trest < nej.body) nej = { ...q, h, body: q.d + trest };
      }
      if (nej && nej.d <= r) break;
    }
    return nej;
  }

  // A* po grafu; auto=true respektuje jednosměrky a jen silnice (yaw = kam auto míří). Vrací {pts:[x,z,…], delka} nebo null.
  trasa(x0, z0, x1, z1, auto = false, yaw = undefined) {
    const s = auto ? this.hranaProAuto(x0, z0, yaw) : this.nejblizsi(x0, z0, () => true, 1500);
    const c = this.nejblizsi(x1, z1, auto ? (h) => h.fl & T_AUTO : () => true, 1500);
    if (!s || !c) return null;
    const jed = (h, vpred) => !auto || !(h.fl & (vpred ? T_VZAD : T_VPRED));       // smí se po hraně tímto směrem?
    // kam auto míří vůči hraně: opačným směrem se začíná jen za cenu otočení
    let celem = 0;
    if (auto && yaw !== undefined) {
      const k = s.i * 2, p = s.h.pts;
      celem = Math.cos(Math.atan2(p[k + 3] - p[k + 1], p[k + 2] - p[k]) - yaw) >= 0 ? 1 : -1;
    }
    const OTOCKA = 60;
    if (s.h === c.h) {
      const vpred = c.s >= s.s;
      if (!auto || (jed(s.h, vpred) && celem !== (vpred ? -1 : 1))) return this.slozit([this.pruhem(s.h, s.s, c.s, auto)]);
    }
    const N = this.uzly.length / 2;
    const g = new Float64Array(N).fill(Infinity), odkud = new Array(N), hotovo = new Uint8Array(N);
    const halda = new Halda();
    const odhad = (u) => Math.hypot(this.uzly[u * 2] - c.x, this.uzly[u * 2 + 1] - c.z);
    const start = (u, d) => { if (d < g[u]) { g[u] = d; odkud[u] = null; halda.push(d + odhad(u), u); } };
    if (jed(s.h, false)) start(s.h.a, s.s + (celem > 0 ? OTOCKA : 0));
    if (jed(s.h, true)) start(s.h.b, s.h.L - s.s + (celem < 0 ? OTOCKA : 0));
    const konce = new Map();
    if (jed(c.h, true)) konce.set(c.h.a, c.s);
    if (jed(c.h, false)) konce.set(c.h.b, c.h.L - c.s);
    let nejK = null, nejD = Infinity, kroku = 0;
    while (halda.n && kroku++ < 200000) {
      const [f, u] = halda.pop();
      if (f >= nejD) break;
      if (hotovo[u]) continue;
      hotovo[u] = 1;
      if (konce.has(u) && g[u] + konce.get(u) < nejD) { nejD = g[u] + konce.get(u); nejK = u; }
      for (const h of this.sousede[u]) {
        const vpred = h.a === u;
        if (auto && (!(h.fl & T_AUTO) || !jed(h, vpred))) continue;
        const v = vpred ? h.b : h.a;
        const vaha = auto ? (h.cls >= 6 ? 1.8 : h.cls >= 4 ? 1.25 : 1) : h.cls <= 3 ? 1.15 : 1;
        const d = g[u] + h.L * vaha;
        if (d < g[v]) { g[v] = d; odkud[v] = h; halda.push(d + odhad(v), v); }
      }
    }
    if (nejK === null) return null;
    const casti = [];
    let u = nejK;
    casti.push(this.pruhem(c.h, u === c.h.a ? 0 : c.h.L, c.s, auto));
    while (odkud[u]) {
      const h = odkud[u];
      const zA = h.b === u;
      casti.push(this.pruhem(h, zA ? 0 : h.L, zA ? h.L : 0, auto));
      u = zA ? h.a : h.b;
    }
    casti.push(this.pruhem(s.h, s.s, u === s.h.a ? 0 : s.h.L, auto));
    casti.reverse();
    return this.slozit(casti);
  }
  // úsek hrany ve směru jízdy; autem po obousměrné silnici vede čára pravým pruhem, ne středem
  pruhem(h, s0, s1, auto) {
    const c = useky(h.pts, s0, s1);
    if (!auto || h.fl & (T_VPRED | T_VZAD)) return c;
    const o = (SIRKY[h.cls] ?? 6) / 4, out = c.slice();
    for (let i = 0; i < c.length; i += 2) {
      const a = Math.max(0, i - 2), b = Math.min(c.length - 2, i + 2);
      const dx = c[b] - c[a], dz = c[b + 1] - c[a + 1], L = Math.hypot(dx, dz) || 1;
      out[i] = c[i] - (dz / L) * o;
      out[i + 1] = c[i + 1] + (dx / L) * o;
    }
    return out;
  }
  slozit(casti) {
    const pts = [];
    for (const c of casti) for (let i = 0; i < c.length; i += 2) {
      const n = pts.length;
      if (n && Math.abs(pts[n - 2] - c[i]) < 0.3 && Math.abs(pts[n - 1] - c[i + 1]) < 0.3) continue;
      pts.push(c[i], c[i + 1]);
    }
    let delka = 0;
    for (let i = 2; i < pts.length; i += 2) delka += Math.hypot(pts[i] - pts[i - 2], pts[i + 1] - pts[i - 1]);
    return { pts, delka };
  }
}

// část lomené čáry mezi vzdálenostmi s0 a s1 (i pozpátku)
function useky(pts, s0, s1) {
  const obracene = s1 < s0;
  const a = Math.min(s0, s1), b = Math.max(s0, s1);
  const out = [];
  const q = bodNaCare(pts, a);
  out.push([q.x, q.z]);
  let s = 0;
  for (let k = 2; k < pts.length; k += 2) {
    s += Math.hypot(pts[k] - pts[k - 2], pts[k + 1] - pts[k - 1]);
    if (s > a && s < b) out.push([pts[k], pts[k + 1]]);
  }
  const e = bodNaCare(pts, b);
  out.push([e.x, e.z]);
  if (obracene) out.reverse();
  return out.flat();
}

class Halda {
  constructor() { this.k = []; this.v = []; this.n = 0; }
  push(k, v) {
    let i = this.n++;
    while (i > 0) {
      const p = (i - 1) >> 1;
      if (this.k[p] <= k) break;
      this.k[i] = this.k[p]; this.v[i] = this.v[p]; i = p;
    }
    this.k[i] = k; this.v[i] = v;
  }
  pop() {
    const out = [this.k[0], this.v[0]];
    const n = --this.n;
    const k = this.k[n], v = this.v[n];
    let i = 0;
    for (;;) {
      let c = 2 * i + 1;
      if (c >= n) break;
      if (c + 1 < n && this.k[c + 1] < this.k[c]) c++;
      if (this.k[c] >= k) break;
      this.k[i] = this.k[c]; this.v[i] = this.v[c]; i = c;
    }
    this.k[i] = k; this.v[i] = v;
    return out;
  }
}
