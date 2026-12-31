// Web worker: rozbalí dlaždici mapy a vyrobí geometrii (terén s texturou povrchů, domy, silnice,
// mosty, koleje, ploty, stromy, lampy, vývěsní štíty) a data pro kolize.

import earcut from 'three/src/extras/lib/earcut.js';
import { Reader, gunzip } from '../core/bin.js';
import { chodniky, mezery, mimoVozovku, zvedSilnice } from './chodniky.js';

const T = 500, N = 51, KROK = 10;
let ZDI = [], OBCHODY = [], BARVY_OBCH = [];

// ---------------------------------------------------------------- pomocné
class Pole {
  constructor(k) { this.k = k; this.a = new Float32Array(3 * 1024); this.n = 0; }
  push(...v) {
    if (this.n + v.length > this.a.length) { const b = new Float32Array(Math.max(this.a.length * 2, this.n + v.length)); b.set(this.a); this.a = b; }
    for (let i = 0; i < v.length; i++) this.a[this.n++] = v[i];
  }
  get count() { return this.n / this.k; }
  hotovo() { return this.a.slice(0, this.n); }
}
class Idx {
  constructor() { this.a = new Uint32Array(3 * 1024); this.n = 0; }
  push(...v) {
    if (this.n + v.length > this.a.length) { const b = new Uint32Array(Math.max(this.a.length * 2, this.n + v.length)); b.set(this.a); this.a = b; }
    for (let i = 0; i < v.length; i++) this.a[this.n++] = v[i];
  }
  hotovo() { return this.a.slice(0, this.n); }
}
const hash = (a, b = 0) => { const s = Math.sin(a * 127.1 + b * 311.7) * 43758.5453; return s - Math.floor(s); };

// ---------------------------------------------------------------- dekódování dlaždice
function dekoduj(buf, ox, oz) {
  const r = new Reader(buf);
  const base = r.f32();
  const hc = new Int32Array(N * N);
  for (let i = 0; i < N; i++) {
    for (let j = 0; j < N; j++) {
      const p = i === 0 ? (j === 0 ? 0 : hc[j - 1]) : j === 0 ? hc[(i - 1) * N] : hc[i * N + j - 1] + hc[(i - 1) * N + j] - hc[(i - 1) * N + j - 1];
      hc[i * N + j] = r.svar() + p;
    }
  }
  const h = new Float32Array(N * N);
  for (let i = 0; i < h.length; i++) h[i] = base + hc[i] / 20;

  const domy = [];
  const nd = r.u16();
  for (let b = 0; b < nd; b++) {
    const styl = r.u8(), zed = r.u8(), strecha = r.u8();
    const qx = r.svar(), qs = r.svar(), qz = r.svar();
    const dp = r.var();
    const spodek = base + qs / 10, pata = spodek + dp / 10;
    const nf = r.var();
    let px = qx, py = dp * 5, pz = qz;
    const plochy = [];
    for (let f = 0; f < nf; f++) {
      const nr = r.var();
      const ringy = [];
      for (let k = 0; k < nr; k++) {
        const n = r.var();
        const ring = new Array(n);
        for (let i = 0; i < n; i++) {
          px += r.svar(); py += r.svar(); pz += r.svar();
          ring[i] = [ox + px / 25, spodek + py / 50, oz + pz / 25];
        }
        ringy.push(ring);
      }
      plochy.push(ringy);
    }
    domy.push({ styl, zed, strecha, spodek, pata, plochy });
  }

  const cara2 = () => { const a = r.cara(2); const o = new Array(a.length / 2); for (let i = 0; i < o.length; i++) o[i] = [ox + a[i * 2] / 10, oz + a[i * 2 + 1] / 10]; return o; };
  const cara3 = () => { const a = r.cara(3); const o = new Array(a.length / 3); for (let i = 0; i < o.length; i++) o[i] = [ox + a[i * 3] / 10, oz + a[i * 3 + 1] / 10, base + a[i * 3 + 2] / 20]; return o; };

  const silnice = [];
  for (let n = r.var(); n > 0; n--) {
    const cls = r.u8(), w = r.u8() / 10, fl = r.u8(), pruhy = r.u8(), vrstva = r.u8() - 8, jmeno = r.var();
    silnice.push({ cls, w, fl, pruhy, vrstva, jmeno, pts: fl & 1 ? cara3() : cara2() });
  }
  const plochy = [];
  for (let n = r.var(); n > 0; n--) {
    const typ = r.u8();
    const ringy = [];
    for (let k = r.var(); k > 0; k--) ringy.push(cara2());
    plochy.push({ typ, ringy });
  }
  const chodniky = []; for (let n = r.var(); n > 0; n--) chodniky.push(cara2());
  const prechody = []; for (let n = r.var(); n > 0; n--) prechody.push(cara2());
  const koleje = [];
  for (let n = r.var(); n > 0; n--) { const t = r.u8(); koleje.push({ typ: t & 1, tunel: !!(t & 4), pts: t & 2 ? cara3() : cara2() }); }
  const bariery = []; for (let n = r.var(); n > 0; n--) { const typ = r.u8(); bariery.push({ typ, pts: cara2() }); }
  const body = [];
  for (let n = r.var(); n > 0; n--) { const typ = r.u8(), extra = r.u8(); body.push({ typ, extra, x: ox + r.svar() / 10, z: oz + r.svar() / 10 }); }
  const stromy = [];
  const ns = r.var();
  if (ns) {
    const p = cara2();
    const v = r.bytes(ns), k = r.bytes(ns), druh = r.bytes(ns);
    for (let i = 0; i < ns; i++) stromy.push([p[i][0], p[i][1], v[i] / 5, k[i] / 20, druh[i]]);
  }
  const obchody = [];
  for (let n = r.var(); n > 0; n--) { const typ = r.u8(), x = ox + r.svar() / 10, z = oz + r.svar() / 10; obchody.push({ typ, x, z, nazev: r.text() }); }
  return { base, h, domy, silnice, plochy, chodniky, prechody, koleje, bariery, body, stromy, obchody };
}

// výška terénu přesně podle trojúhelníků mřížky
function vyska(h, ox, oz, x, z) {
  let fx = (x - ox) / KROK, fz = (z - oz) / KROK;
  let j = Math.floor(fx), i = Math.floor(fz);
  j = Math.max(0, Math.min(N - 2, j)); i = Math.max(0, Math.min(N - 2, i));
  fx -= j; fz -= i;
  const a = h[i * N + j], b = h[i * N + j + 1], c = h[(i + 1) * N + j], d = h[(i + 1) * N + j + 1];
  return fx + fz <= 1 ? a + (b - a) * fx + (c - a) * fz : d + (c - d) * (1 - fx) + (b - d) * (1 - fz);
}

// zahuštění lomené čáry po max m, s interpolací všech složek
function zahusti(pts, max) {
  const o = [pts[0]];
  for (let i = 1; i < pts.length; i++) {
    const a = pts[i - 1], b = pts[i];
    const L = Math.hypot(b[0] - a[0], b[1] - a[1]);
    const k = Math.max(1, Math.ceil(L / max));
    for (let j = 1; j <= k; j++) o.push(a.map((v, q) => v + (b[q] - v) * (j / k)));
  }
  return o;
}
// kolmice (vlevo od směru) s pokosem v každém bodě
function normaly(pts) {
  const n = pts.length, o = new Array(n);
  let prev = null;
  const dir = [];
  for (let i = 0; i < n - 1; i++) {
    let dx = pts[i + 1][0] - pts[i][0], dz = pts[i + 1][1] - pts[i][1];
    const L = Math.hypot(dx, dz);
    if (L > 1e-6) { dx /= L; dz /= L; prev = [dx, dz]; }
    dir.push(prev || [1, 0]);
  }
  for (let i = 0; i < n; i++) {
    const a = dir[Math.max(0, i - 1)], b = dir[Math.min(n - 2, i)];
    let mx = a[1] + b[1], mz = -a[0] - b[0];
    const L = Math.hypot(mx, mz) || 1;
    mx /= L; mz /= L;
    const c = mx * a[1] - mz * a[0];
    const k = 1 / Math.max(0.5, c);
    o[i] = [mx * k, mz * k];
  }
  return o;
}

// ---------------------------------------------------------------- textura povrchů
const PLOCHA_BARVA = {
  0: '#a7a293', 1: '#9a9893', 2: '#a19d96', 3: '#9b9465', 4: '#6f8a47', 5: '#7d8c52', 6: '#66794c', 7: '#a9a493',
  8: '#6d8c46', 9: '#4a6334', 10: '#5f7a3f', 11: '#b0a999', 12: '#77787a', 13: '#6e9a55', 14: '#c2a678',
  15: '#3f6478', 16: '#b3aea3', 17: '#7d8f4e', 18: '#a9a295', 19: '#9d9b96', 20: '#4f9fbd',
};
// pořadí malování: velká území dole, voda a detaily nahoře
const PORADI = [0, 1, 2, 3, 7, 6, 5, 9, 10, 4, 8, 17, 18, 11, 16, 12, 13, 14, 19, 15, 20];

function textura(d, ox, oz, rozliseni) {
  const c = new OffscreenCanvas(rozliseni, rozliseni);
  const g = c.getContext('2d');
  const s = rozliseni / T;
  g.fillStyle = '#8f9179';
  g.fillRect(0, 0, rozliseni, rozliseni);
  g.setTransform(s, 0, 0, s, -ox * s, -oz * s);
  const cesta = (ring) => { g.moveTo(ring[0][0], ring[0][1]); for (let i = 1; i < ring.length; i++) g.lineTo(ring[i][0], ring[i][1]); g.closePath(); };
  const podleTypu = new Map();
  for (const p of d.plochy) { if (!podleTypu.has(p.typ)) podleTypu.set(p.typ, []); podleTypu.get(p.typ).push(p); }
  for (const typ of PORADI) {
    const l = podleTypu.get(typ);
    if (!l) continue;
    g.fillStyle = PLOCHA_BARVA[typ];
    for (const p of l) { g.beginPath(); for (const r of p.ringy) cesta(r); g.fill('evenodd'); }
    if (typ === 12) {                       // stání na parkovištích
      g.save();
      for (const p of l) {
        g.beginPath(); for (const r of p.ringy) cesta(r); g.clip('evenodd');
        g.strokeStyle = 'rgba(235,235,235,0.55)'; g.lineWidth = 0.12;
        const xs = p.ringy[0].map((q) => q[0]), zs = p.ringy[0].map((q) => q[1]);
        const x0 = Math.min(...xs), x1 = Math.max(...xs), z0 = Math.min(...zs), z1 = Math.max(...zs);
        g.beginPath();
        for (let z = z0 + 2; z < z1; z += 11) for (let x = x0; x < x1; x += 2.5) { g.moveTo(x, z); g.lineTo(x, z + 5); }
        g.stroke();
        g.restore(); g.save();
      }
      g.restore();
    }
    if (typ === 15) { g.strokeStyle = '#6c7a5e'; g.lineWidth = 0.8; for (const p of l) { g.beginPath(); for (const r of p.ringy) cesta(r); g.stroke(); } }
    if (typ === 13) {
      g.strokeStyle = 'rgba(255,255,255,0.6)'; g.lineWidth = 0.25;
      for (const p of l) { g.beginPath(); cesta(p.ringy[0]); g.stroke(); }
    }
  }
  g.lineCap = 'round'; g.lineJoin = 'round';
  const linie = (pts, sirka, barva) => {
    g.strokeStyle = barva; g.lineWidth = sirka; g.beginPath();
    g.moveTo(pts[0][0], pts[0][1]); for (let i = 1; i < pts.length; i++) g.lineTo(pts[i][0], pts[i][1]); g.stroke();
  };
  // chodníky z pasportu a pěšiny z OSM
  for (const ch of d.chodniky) linie(ch, 2.6, '#8d8a83');
  for (const ch of d.chodniky) linie(ch, 2.2, '#bab5aa');
  for (const r of d.silnice) {
    if (r.fl & 1) continue;
    if (r.cls === 7) linie(r.pts, r.w, '#b5ae9f');
    else if (r.cls === 8) linie(r.pts, r.w, '#b8b2a5');
    else if (r.cls === 9) linie(r.pts, r.w, '#a8977a');
    else if (r.cls === 11) linie(r.pts, r.w, '#8e6f66');
    else if (r.cls === 12) { linie(r.pts, r.w, '#8c8880'); g.setLineDash([0.25, 0.35]); linie(r.pts, r.w * 0.9, '#d0ccc2'); g.setLineDash([]); }
    else if (r.cls === 13) linie(r.pts, r.w || 3, '#a7a39a');
  }
  // obrubníkový pás kolem vozovek
  for (const r of d.silnice) if (!(r.fl & 1) && r.cls <= 5) linie(r.pts, r.w + 0.7, '#9d9a92');
  // drobná zrnitost
  g.setTransform(1, 0, 0, 1, 0, 0);
  const img = g.getImageData(0, 0, rozliseni, rozliseni);
  const px = img.data;
  let seed = (ox * 7 + oz * 13) | 0;
  for (let i = 0; i < px.length; i += 4) {
    seed = (Math.imul(seed, 1103515245) + 12345) | 0;
    const n = ((seed >>> 16) & 31) - 16;
    px[i] += n * 0.6; px[i + 1] += n * 0.7; px[i + 2] += n * 0.5;
  }
  g.putImageData(img, 0, 0);
  return c.transferToImageBitmap();
}

// ---------------------------------------------------------------- domy
const STRECHY = [];
function barvaStrechy(q) {
  if (!STRECHY[q]) {
    let r = Math.floor(q / 42) * 256 / 6 + 20, g = Math.floor((q % 42) / 6) * 256 / 7 + 18, b = (q % 6) * 256 / 6 + 20;
    const m = (r + g + b) / 3;
    r = m + (r - m) * 1.15; g = m + (g - m) * 1.15; b = m + (b - m) * 1.15;
    STRECHY[q] = [r / 255, g / 255, b / 255].map((v) => Math.max(0, Math.min(1, v)));
  }
  return STRECHY[q];
}

function domy(d, ox, oz, kolize) {
  const pos = new Pole(3), nor = new Pole(3), col = new Pole(3), auv = new Pole(4), ast = new Pole(2);
  const idx = new Idx();
  let v = 0;
  const bod = (x, y, z, nx, ny, nz, c, u, vv, L, H, st, sd) => {
    pos.push(x - ox, y, z - oz); nor.push(nx, ny, nz); col.push(c[0], c[1], c[2]); auv.push(u, vv, L, H); ast.push(st, sd);
    return v++;
  };
  const steny = [];
  d.domy.forEach((dum, idu) => {
    const zed = ZDI[dum.zed] || [210, 200, 190];
    const czed = [zed[0] / 255, zed[1] / 255, zed[2] / 255];
    const cstr = barvaStrechy(dum.strecha);
    const sd = hash(idu + 1, ox + oz * 3);
    const hrany = new Map();
    for (const ringy of dum.plochy) {
      const vn = ringy[0];
      // normála plochy (Newell)
      let nx = 0, ny = 0, nz = 0;
      for (let i = 0; i < vn.length; i++) {
        const a = vn[i], b = vn[(i + 1) % vn.length];
        nx += (a[1] - b[1]) * (a[2] + b[2]); ny += (a[2] - b[2]) * (a[0] + b[0]); nz += (a[0] - b[0]) * (a[1] + b[1]);
      }
      let L = Math.hypot(nx, ny, nz) || 1; nx /= L; ny /= L; nz /= L;
      if (ny < 0) { nx = -nx; ny = -ny; nz = -nz; }
      const ax = Math.abs(nx), ay = Math.abs(ny), az = Math.abs(nz);
      const plosky = [], diry = [], body = [];
      for (let r = 0; r < ringy.length; r++) {
        if (r > 0) diry.push(body.length);
        for (const p of ringy[r]) {
          body.push(p);
          if (ay >= ax && ay >= az) plosky.push(p[0], p[2]);
          else if (ax >= az) plosky.push(p[2], p[1]);
          else plosky.push(p[0], p[1]);
        }
      }
      const tri = earcut(plosky, diry.length ? diry : null, 2);
      if (tri.length) {
        const zacatek = v;
        const stred = ay > 0.5 ? cstr : czed;
        for (const p of body) bod(p[0], p[1], p[2], nx, ny, nz, stred, p[0], p[2], 0, 0, -1, sd);
        for (let t = 0; t < tri.length; t += 3) {
          // otočení podle normály
          const a = body[tri[t]], b = body[tri[t + 1]], c = body[tri[t + 2]];
          const cx = (b[1] - a[1]) * (c[2] - a[2]) - (b[2] - a[2]) * (c[1] - a[1]);
          const cy = (b[2] - a[2]) * (c[0] - a[0]) - (b[0] - a[0]) * (c[2] - a[2]);
          const cz = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
          if (cx * nx + cy * ny + cz * nz >= 0) idx.push(zacatek + tri[t], zacatek + tri[t + 1], zacatek + tri[t + 2]);
          else idx.push(zacatek + tri[t], zacatek + tri[t + 2], zacatek + tri[t + 1]);
        }
      }
      for (let r = 0; r < ringy.length; r++) {
        const ring = ringy[r];
        let plocha = 0;
        for (let i = 0; i < ring.length; i++) { const a = ring[i], b = ring[(i + 1) % ring.length]; plocha += a[0] * b[2] - b[0] * a[2]; }
        const znam = (plocha > 0 ? 1 : -1) * (r > 0 ? -1 : 1);
        for (let i = 0; i < ring.length; i++) {
          const a = ring[i], b = ring[(i + 1) % ring.length];
          const ka = `${Math.round(a[0] * 10)},${Math.round(a[2] * 10)}`, kb = `${Math.round(b[0] * 10)},${Math.round(b[2] * 10)}`;
          if (ka === kb) continue;
          const klic = ka < kb ? ka + ';' + kb : kb + ';' + ka;
          let l = hrany.get(klic);
          if (!l) hrany.set(klic, (l = []));
          l.push({ a, b, znam });
        }
      }
    }
    for (const l of hrany.values()) {
      let horni = l[0], dolniY = dum.spodek, dolniY2 = dum.spodek;
      let venku = true;
      if (l.length > 1) {
        l.sort((p, q) => (q.a[1] + q.b[1]) - (p.a[1] + p.b[1]));
        horni = l[0];
        const s = l[l.length - 1];
        const rozdil = (horni.a[1] + horni.b[1] - s.a[1] - s.b[1]) / 2;
        if (rozdil < 0.3) continue;                       // hřeben nebo spoj dvou ploch
        // spodní hrana ve stejném směru jako horní
        const stejne = Math.abs(s.a[0] - horni.a[0]) < 0.3 && Math.abs(s.a[2] - horni.a[2]) < 0.3;
        dolniY = stejne ? s.a[1] : s.b[1];
        dolniY2 = stejne ? s.b[1] : s.a[1];
        venku = false;
      }
      const { a, b, znam } = horni;
      const dx = b[0] - a[0], dz = b[2] - a[2];
      const L = Math.hypot(dx, dz);
      if (L < 0.15) continue;
      const nx = (dz / L) * znam, nz = (-dx / L) * znam;
      if (a[1] - dolniY < 0.05 && b[1] - dolniY2 < 0.05) continue;
      const H = Math.max(a[1], b[1]) - dum.pata;
      const st = dum.styl;
      const i0 = bod(a[0], a[1], a[2], nx, 0, nz, czed, 0, a[1] - dum.pata, L, H, st, sd);
      const i1 = bod(b[0], b[1], b[2], nx, 0, nz, czed, L, b[1] - dum.pata, L, H, st, sd);
      const i2 = bod(b[0], dolniY2, b[2], nx, 0, nz, czed, L, dolniY2 - dum.pata, L, H, st, sd);
      const i3 = bod(a[0], dolniY, a[2], nx, 0, nz, czed, 0, dolniY - dum.pata, L, H, st, sd);
      // líc ven: (-dz, dx) je normála trojúhelníku (a, dole a, b)
      if (-dz * nx + dx * nz > 0) idx.push(i0, i3, i1, i1, i3, i2); else idx.push(i0, i1, i3, i1, i2, i3);
      if (venku) {
        kolize.push(a[0], a[2], b[0], b[2], dum.spodek, Math.max(a[1], b[1]));
        steny.push([a[0], a[2], b[0], b[2], nx, nz, dum.pata, H]);
      }
    }
  });
  return { geo: { pos: pos.hotovo(), nor: nor.hotovo(), col: col.hotovo(), auv: auv.hotovo(), ast: ast.hotovo(), idx: idx.hotovo() }, steny };
}

// ---------------------------------------------------------------- konstrukce (mosty, zdi, ploty)
class Stavba {
  constructor(ox, oz) { this.pos = new Pole(3); this.nor = new Pole(3); this.col = new Pole(3); this.uv = new Pole(2); this.idx = new Idx(); this.v = 0; this.ox = ox; this.oz = oz; }
  quad(a, b, c, d, col, ua = 0, ub = 1, va = 0, vb = 1) {
    // a,b,c,d proti směru hodin při pohledu zepředu; [x,y,z]
    const e1 = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], e2 = [c[0] - a[0], c[1] - a[1], c[2] - a[2]];
    let n = [e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0]];
    const L = Math.hypot(...n) || 1; n = n.map((q) => q / L);
    const uvs = [[ua, va], [ub, va], [ub, vb], [ua, vb]];
    [a, b, c, d].forEach((p, i) => {
      this.pos.push(p[0] - this.ox, p[1], p[2] - this.oz); this.nor.push(...n); this.col.push(...col); this.uv.push(...uvs[i]);
    });
    this.idx.push(this.v, this.v + 1, this.v + 2, this.v, this.v + 2, this.v + 3);
    this.v += 4;
  }
  // svislý pás podél čáry: pts [x,z,y], výška od y+spod do y+vrch
  stena(pts, spod, vrch, col, uvKrok = 1) {
    let u = 0;
    for (let i = 1; i < pts.length; i++) {
      const a = pts[i - 1], b = pts[i];
      const L = Math.hypot(b[0] - a[0], b[1] - a[1]);
      this.quad([a[0], a[2] + spod, a[1]], [b[0], b[2] + spod, b[1]], [b[0], b[2] + vrch, b[1]], [a[0], a[2] + vrch, a[1]], col, u / uvKrok, (u + L) / uvKrok, 0, 1);
      u += L;
    }
  }
  vodorovne(levy, pravy, dy, col) {
    for (let i = 1; i < levy.length; i++) {
      const a = levy[i - 1], b = levy[i], c = pravy[i], d = pravy[i - 1];
      this.quad([a[0], a[2] + dy, a[1]], [b[0], b[2] + dy, b[1]], [c[0], c[2] + dy, c[1]], [d[0], d[2] + dy, d[1]], col);
    }
  }
  hotovo() { return this.idx.n ? { pos: this.pos.hotovo(), nor: this.nor.hotovo(), col: this.col.hotovo(), uv: this.uv.hotovo(), idx: this.idx.hotovo() } : null; }
}

const BETON = [0.62, 0.61, 0.58], BETON_T = [0.47, 0.46, 0.44], ZABRADLI = [0.34, 0.36, 0.39];

function most(s, pts3, sirka, parapet, paluby) {
  const nm = normaly(pts3);
  const L = pts3.map((p, i) => [p[0] + nm[i][0] * sirka / 2, p[1] + nm[i][1] * sirka / 2, p[2]]);
  const R = pts3.map((p, i) => [p[0] - nm[i][0] * sirka / 2, p[1] - nm[i][1] * sirka / 2, p[2]]);
  s.stena(L, -1.0, 0, BETON); s.stena(L.slice().reverse(), -1.0, 0, BETON_T);
  s.stena(R.slice().reverse(), -1.0, 0, BETON); s.stena(R, -1.0, 0, BETON_T);
  s.vodorovne(R, L, -1.0, BETON_T);
  s.vodorovne(L, R, -0.02, BETON);
  if (parapet) {
    for (const k of [L, R]) {
      s.stena(k, 0.95, 1.1, ZABRADLI); s.stena(k.slice().reverse(), 0.95, 1.1, ZABRADLI);
      let u = 0;
      for (let i = 1; i < k.length; i++) {
        const a = k[i - 1], b = k[i], d = Math.hypot(b[0] - a[0], b[1] - a[1]);
        for (let t = (2 - (u % 2)) % 2; t < d; t += 2) {
          const x = a[0] + (b[0] - a[0]) * t / d, z = a[1] + (b[1] - a[1]) * t / d, y = a[2] + (b[2] - a[2]) * t / d;
          s.quad([x - 0.04, y, z], [x + 0.04, y, z], [x + 0.04, y + 1, z], [x - 0.04, y + 1, z], ZABRADLI);
          s.quad([x, y, z - 0.04], [x, y, z + 0.04], [x, y + 1, z + 0.04], [x, y + 1, z - 0.04], ZABRADLI);
        }
        u += d;
      }
    }
  }
  for (let i = 1; i < pts3.length; i++) {
    const a = pts3[i - 1], b = pts3[i];
    paluby.push(a[0], a[2], a[1], b[0], b[2], b[1], sirka / 2);
  }
}

// ---------------------------------------------------------------- silnice, přechody, koleje
function pas(cil, pts3, sirka, atrib, v0 = 0, mez = null) {
  const nm = normaly(pts3);
  const { pos, uv, kind, idx } = cil;
  let delka = v0;
  const zac = cil.v;
  for (let i = 0; i < pts3.length; i++) {
    const p = pts3[i];
    if (i) delka += Math.hypot(p[0] - pts3[i - 1][0], p[1] - pts3[i - 1][1]);
    for (const k of [1, 0, -1]) {
      const x = p[0] + nm[i][0] * k * sirka / 2, z = p[1] + nm[i][1] * k * sirka / 2;
      pos.push(x - cil.ox, k === 0 || !p[3] ? p[2] : p[3](x, z), z - cil.oz);
      uv.push(-k * sirka / 2, delka);
      kind.push(...atrib);
      if (cil.mez) cil.mez.push(mez ? mez(delka) : 10);
      cil.v++;
    }
  }
  for (let i = 0; i < pts3.length - 1; i++) {
    const a = zac + i * 3;
    for (let q = 0; q < 2; q++) idx.push(a + q, a + q + 1, a + 3 + q, a + q + 1, a + 4 + q, a + 3 + q);
  }
  return delka;
}
const pasovy = (ox, oz) => ({ pos: new Pole(3), uv: new Pole(2), kind: new Pole(4), idx: new Idx(), v: 0, ox, oz });
const pasHotovo = (c) => (c.idx.n ? { pos: c.pos.hotovo(), uv: c.uv.hotovo(), kind: c.kind.hotovo(), idx: c.idx.hotovo(), ...(c.mez && { mez: c.mez.hotovo() }) } : null);

function cesty(d, ox, oz, stavba, paluby, lite) {
  const c = pasovy(ox, oz);
  c.mez = new Pole(1);
  const kde = lite ? null : mezery(d.silnice, d.prechody);
  const obsazeno = new Set();
  const kresli = d.silnice.filter((r) => (r.cls <= 6 || r.cls === 10 || r.fl & 1) && !(r.fl & 2));
  kresli.sort((a, b) => b.cls - a.cls);
  for (const r of kresli) {
    const most3 = r.fl & 1;
    const off = zvedSilnice(r.cls);
    const pts = zahusti(r.pts, lite ? 12 : 3.5);
    const terenBod = (x, z) => vyska(d.h, ox, oz, x, z) + off;
    const p3 = pts.map((p) => (most3 ? [p[0], p[1], p[2] + off] : [p[0], p[1], terenBod(p[0], p[1]), terenBod]));
    pas(c, p3, r.w, [r.cls, r.fl, r.pruhy, r.w], 0, kde && r.cls <= 5 ? kde(r) : null);
    if (most3) most(stavba, pts.map((p) => [p[0], p[1], p[2]]), r.w + 1.0, true, paluby);
    for (const p of pts) obsazeno.add(((p[0] / 6) | 0) * 100000 + ((p[1] / 6) | 0));
  }
  return { geo: pasHotovo(c), obsazeno };
}

function prechody(d, ox, oz) {
  const c = pasovy(ox, oz);
  for (const l of d.prechody) {
    const pts = zahusti(l, 2);
    const t = (x, z) => vyska(d.h, ox, oz, x, z) + 0.11;
    pas(c, pts.map((p) => [p[0], p[1], t(p[0], p[1]), t]), 3.2, [0, 0, 0, 3.2]);
  }
  return pasHotovo(c);
}

function vlaky(d, ox, oz, stavba, paluby) {
  const c = pasovy(ox, oz);
  for (const k of d.koleje) {
    if (k.typ !== 1 || k.tunel) continue;
    const pts = zahusti(k.pts, 4);
    const most3 = pts[0].length === 3;
    const t = (x, z) => vyska(d.h, ox, oz, x, z) + 0.12;
    pas(c, pts.map((p) => (most3 ? [p[0], p[1], p[2] + 0.12] : [p[0], p[1], t(p[0], p[1]), t])), 3.0, [0, 0, 0, 3]);
    if (most3) most(stavba, pts, 4.6, true, paluby);
  }
  return pasHotovo(c);
}

// tramvajové koleje z kolejové sítě (přesně stejné body jako jízda šalin)
function tramvaje(tram, d, ox, oz) {
  const c = pasovy(ox, oz);
  const luzko = pasovy(ox, oz);
  for (const t of tram) {
    const pts = [];
    for (let i = 0; i < t.length; i += 3) pts.push([t[i], t[i + 1], t[i + 2]]);
    if (pts.length < 2) continue;
    const hus = zahusti(pts, 3);
    // na ulici nesmí kolej zapadnout pod vozovku; mosty a zářezy (jiná výška než terén) se nechají
    for (const p of hus) { const z = vyska(d.h, ox, oz, p[0], p[1]); if (Math.abs(p[2] - z) < 0.5) p[2] = Math.max(p[2], z); }
    pas(c, hus.map((p) => [p[0], p[1], p[2] + 0.115]), 1.62, [1, 0, 0, 1.62]);
    pas(luzko, hus.map((p) => [p[0], p[1], p[2] + 0.035]), 2.6, [2, 0, 0, 2.6]);
  }
  return { geo: pasHotovo(c), luzko: pasHotovo(luzko) };
}

function bariery(d, ox, oz, stavba, plot, kolize) {
  for (const b of d.bariery) {
    const pts = zahusti(b.pts, 5).map((p) => [p[0], p[1], vyska(d.h, ox, oz, p[0], p[1])]);
    const obe = (s, spod, vrch, col, uk) => { s.stena(pts, spod, vrch, col, uk); s.stena(pts.slice().reverse(), spod, vrch, col, uk); };
    let vys = 1.3;
    if (b.typ === 0) { obe(stavba, -0.3, 1.4, [0.66, 0.62, 0.56]); }
    else if (b.typ === 3) { vys = 4.5; obe(stavba, -0.3, 4.5, [0.55, 0.5, 0.43]); }
    else if (b.typ === 1) { obe(plot, 0, 1.3, [0.25, 0.27, 0.28], 1); }
    else if (b.typ === 2) {
      const nm = normaly(pts);
      const L = pts.map((p, i) => [p[0] + nm[i][0] * 0.35, p[1] + nm[i][1] * 0.35, p[2]]);
      const R = pts.map((p, i) => [p[0] - nm[i][0] * 0.35, p[1] - nm[i][1] * 0.35, p[2]]);
      stavba.stena(L, 0, 1.15, [0.25, 0.37, 0.18]); stavba.stena(R.slice().reverse(), 0, 1.15, [0.25, 0.37, 0.18]);
      stavba.vodorovne(L, R, 1.15, [0.3, 0.44, 0.2]);
    } else { vys = 0.75; obe(stavba, 0.45, 0.75, [0.72, 0.74, 0.76]); }
    for (let i = 1; i < pts.length; i++) kolize.push(pts[i - 1][0], pts[i - 1][1], pts[i][0], pts[i][1], pts[i][2] - 0.5, pts[i][2] + vys);
  }
}

// stromy ze souboru a les rozsazený v plochách lesa
function stromy(d, ox, oz, obsazeno, lite, mimo) {
  const out = new Pole(6);
  d.stromy.forEach((s, i) => {
    if (lite && (s[4] >= 2 || i % 2)) return;
    const q = mimo(s[0], s[1], s[4] >= 2 ? 1.1 : 0.8, 2.5);
    if (q) out.push(q[0] - ox, vyska(d.h, ox, oz, q[0], q[1]), q[1] - oz, s[2], s[3], s[4]);
  });
  const G = lite ? 17 : 11;
  for (const p of d.plochy) {
    if (p.typ !== 9 && !(p.typ === 10 && !lite)) continue;
    const xs = p.ringy[0].map((q) => q[0]), zs = p.ringy[0].map((q) => q[1]);
    const x0 = Math.max(ox, Math.min(...xs)), x1 = Math.min(ox + T, Math.max(...xs));
    const z0 = Math.max(oz, Math.min(...zs)), z1 = Math.min(oz + T, Math.max(...zs));
    const k = p.typ === 10 ? G * 0.8 : G;
    for (let gx = Math.floor(x0 / k); gx * k < x1; gx++) {
      for (let gz = Math.floor(z0 / k); gz * k < z1; gz++) {
        const x = (gx + hash(gx, gz) * 0.9) * k, z = (gz + hash(gz + 9, gx) * 0.9) * k;
        if (x < x0 || x >= x1 || z < z0 || z >= z1) continue;
        if (!uvnitr(p.ringy, x, z) || obsazeno.has(((x / 6) | 0) * 100000 + ((z / 6) | 0))) continue;
        const h = hash(gx + 3, gz + 7);
        const volny = mimo(x, z, 1.5);                                   // vysazený les ať do silnice nezasahuje
        if (!volny || volny[0] !== x || volny[1] !== z) continue;
        if (p.typ === 10) out.push(x - ox, vyska(d.h, ox, oz, x, z), z - oz, 1 + h * 1.6, 0.8 + h, 2);
        else out.push(x - ox, vyska(d.h, ox, oz, x, z), z - oz, 9 + h * 9, 2.4 + h * 2, hash(gz, gx + 1) < 0.18 ? 1 : 0);
      }
    }
  }
  return out.hotovo();
}
function uvnitr(ringy, x, z) {
  let v = false;
  for (const r of ringy) {
    for (let i = 0, j = r.length - 1; i < r.length; j = i++) {
      const a = r[i], b = r[j];
      if ((a[1] > z) !== (b[1] > z) && x < ((b[0] - a[0]) * (z - a[1])) / (b[1] - a[1]) + a[0]) v = !v;
    }
  }
  return v;
}

// ---------------------------------------------------------------- vývěsní štíty obchodů
const IKONY = ['🛒', '🔌', '🧴', '✚', '🍽', '☕', '🍔', '€', '✉', '👕', '🥐', '💐', '📚', '⚽', '🛋', '🚗', '🔧', '🏬', '🎭', '⛽', '🍺', '🏬'];
function stity(d, ox, oz, steny) {
  if (!d.obchody.length || !steny.length) return null;
  const pos = new Pole(3), uv = new Pole(2), idx = new Idx();
  const W = 384, H = 56, SLOUPCE = 2, RADKY = 18;
  const atlasy = [];
  let c, g, k = 0, v = 0;
  const usazene = [];
  const obsazene = new Map();
  for (const o of d.obchody) {
    let best = null, bd = 900;
    for (const s of steny) {
      const [ax, az, bx, bz] = s;
      const dx = bx - ax, dz = bz - az, L2 = dx * dx + dz * dz;
      if (L2 < 6) continue;
      const t = Math.max(0.1, Math.min(0.9, ((o.x - ax) * dx + (o.z - az) * dz) / L2));
      const px = ax + dx * t, pz = az + dz * t;
      const q = (o.x - px) ** 2 + (o.z - pz) ** 2;
      if (q < bd) { bd = q; best = { s, t, L: Math.sqrt(L2) }; }
    }
    if (!best) continue;
    const { s, L } = best;
    let t = best.t;
    const klic = s[0].toFixed(1) + ',' + s[1].toFixed(1);
    const pouzite = obsazene.get(klic) || [];
    const sirka = Math.min(3.4, L * 0.9);
    let tries = 0;
    while (pouzite.some((u) => Math.abs(u - t) * L < sirka) && tries < 8) { t = 0.1 + (tries % 2 ? 1 : -1) * Math.ceil((tries + 1) / 2) * sirka / L + best.t - 0.1; tries++; }
    if (t < 0.05 || t > 0.95 || tries >= 8) continue;
    pouzite.push(t); obsazene.set(klic, pouzite);
    const nazev = o.nazev || OBCHODY[o.typ] || 'obchod';
    const cap = SLOUPCE * RADKY;
    if (k % cap === 0) {
      if (c) atlasy.push(c);
      c = new OffscreenCanvas(W * SLOUPCE, H * RADKY);
      g = c.getContext('2d');
      v = 0;
    }
    const sl = k % SLOUPCE, rd = Math.floor((k % cap) / SLOUPCE);
    g.fillStyle = BARVY_OBCH[o.typ] || '#2e3b4e';
    g.fillRect(sl * W, rd * H, W, H);
    g.fillStyle = '#fff';
    g.textBaseline = 'middle';
    g.font = '30px system-ui, sans-serif';
    g.fillText(IKONY[o.typ] || '•', sl * W + 8, rd * H + H / 2 + 2);
    let vel = 30;
    g.font = `bold ${vel}px system-ui, sans-serif`;
    while (g.measureText(nazev).width > W - 62 && vel > 16) { vel -= 2; g.font = `bold ${vel}px system-ui, sans-serif`; }
    g.fillText(nazev, sl * W + 52, rd * H + H / 2 + 1, W - 58);
    const [ax, az, bx, bz, nx, nz, pata] = s;
    const cx = ax + (bx - ax) * t + nx * 0.12, cz = az + (bz - az) * t + nz * 0.12;
    // tečna tak, aby text nebyl zrcadlově
    let tx = nz, tz = -nx;
    const y0 = pata + 2.75, y1 = y0 + sirka * H / W;
    const u0 = sl / SLOUPCE, u1 = (sl + 1) / SLOUPCE, v0 = rd / RADKY, v1 = (rd + 1) / RADKY;
    const p = [[cx - tx * sirka / 2, y0, cz - tz * sirka / 2, u0, v1], [cx + tx * sirka / 2, y0, cz + tz * sirka / 2, u1, v1],
      [cx + tx * sirka / 2, y1, cz + tz * sirka / 2, u1, v0], [cx - tx * sirka / 2, y1, cz - tz * sirka / 2, u0, v0]];
    const at = atlasy.length;
    if (!usazene[at]) usazene[at] = { zac: pos.count, n: 0 };
    for (const q of p) { pos.push(q[0] - ox, q[1], q[2] - oz); uv.push(q[3], q[4]); }
    const i0 = pos.count - 4;
    idx.push(i0, i0 + 1, i0 + 2, i0, i0 + 2, i0 + 3);
    usazene[at].n += 6;
    k++;
  }
  if (c) {
    // poslední plátno ořízne na použité řádky (jinak leží v paměti grafiky prázdné)
    const radku = Math.ceil((k % (SLOUPCE * RADKY) || SLOUPCE * RADKY) / SLOUPCE);
    if (radku < RADKY) {
      const mensi = new OffscreenCanvas(W * SLOUPCE, H * radku);
      mensi.getContext('2d').drawImage(c, 0, 0);
      const od = usazene[atlasy.length];
      for (let i = od.zac; i < pos.count; i++) uv.a[i * 2 + 1] *= RADKY / radku;
      c = mensi;
    }
    atlasy.push(c);
  }
  if (!atlasy.length) return null;
  let od = 0;
  const skupiny = usazene.map((u) => { const s = [od, u.n]; od += u.n; return s; });
  return { pos: pos.hotovo(), uv: uv.hotovo(), idx: idx.hotovo(), skupiny, atlasy: atlasy.map((a) => a.transferToImageBitmap()) };
}

// ---------------------------------------------------------------- hlavní
function zpracuj({ buf, tx, tz, lite, tram }) {
  const ox = tx * T, oz = tz * T;
  const d = dekoduj(buf, ox, oz);
  const kolize = new Pole(6), paluby = new Pole(7);
  const stavba = new Stavba(ox, oz), plot = new Stavba(ox, oz);
  const tex = textura(d, ox, oz, lite ? 256 : 1024);
  const { geo: budovy, steny } = domy(d, ox, oz, kolize);
  const c = cesty(d, ox, oz, stavba, paluby, lite);
  const vl = vlaky(d, ox, oz, stavba, paluby);
  const tr = tramvaje(tram, d, ox, oz);
  let pre = null, st = null;
  if (!lite) {
    pre = prechody(d, ox, oz);
    bariery(d, ox, oz, stavba, plot, kolize);
    st = stity(d, ox, oz, steny);
  }
  // chodníky potřebují zdi domů a plotů, proto až po nich
  const chod = lite ? null : chodniky({ d, ox, oz, T, kolize: kolize.hotovo(), vyska, zahusti, normaly });
  const mimo = mimoVozovku(d);
  const strom = stromy(d, ox, oz, c.obsazeno, lite, mimo);
  const lampy = new Pole(4), veci = new Pole(4);
  if (!lite) {
    for (const b of d.body) {
      const q = mimo(b.x, b.z, 0.45);
      if (!q) continue;
      const [x, z] = q, y = vyska(d.h, ox, oz, x, z) + chod.zvednuti(x, z);
      if (b.typ === 0) lampy.push(x - ox, y, z - oz, b.extra);
      else veci.push(x - ox, y, z - oz, b.typ);
    }
  }
  return {
    h: d.h, tex, budovy, silnice: c.geo, stavba: stavba.hotovo(), plot: plot.hotovo(), vlaky: vl, tram: tr.geo, luzko: tr.luzko,
    prechody: pre, stity: st, stromy: strom, lampy: lampy.hotovo(), veci: veci.hotovo(),
    kolize: kolize.hotovo(), paluby: paluby.hotovo(), vozovky: vozovky(d.silnice),
    chodnik: chod && chod.geo, plosky: chod ? chod.plosky : null,
    obchody: lite ? [] : d.obchody,
  };
}

// úseky vozovek pro hlavní vlákno (chodci se jim vyhýbají): ax, az, bx, bz, polovina šířky
function vozovky(silnice) {
  const out = [];
  for (const r of silnice) {
    if (r.cls > 6 || r.fl & 2) continue;                 // jen silnice, ne v tunelu
    for (let i = 1; i < r.pts.length; i++) out.push(r.pts[i - 1][0], r.pts[i - 1][1], r.pts[i][0], r.pts[i][1], r.w / 2);
  }
  return Float32Array.from(out);
}

function prenos(o, list = []) {
  if (!o) return list;
  if (ArrayBuffer.isView(o)) { list.push(o.buffer); return list; }
  if (typeof ImageBitmap !== 'undefined' && o instanceof ImageBitmap) { list.push(o); return list; }
  if (typeof o === 'object') for (const v of Object.values(o)) prenos(v, list);
  return list;
}

self.onmessage = async (e) => {
  const m = e.data;
  if (m.typ === 'init') { ZDI = m.zdi; OBCHODY = m.obchody; BARVY_OBCH = m.barvyObchodu; return; }
  try {
    const buf = await gunzip(m.bytes);
    const vysledek = zpracuj({ buf, tx: m.tx, tz: m.tz, lite: m.lite, tram: m.tram });
    self.postMessage({ id: m.id, vysledek }, [...new Set(prenos(vysledek))]);
  } catch (err) {
    self.postMessage({ id: m.id, chyba: String(err && err.stack || err) });
  }
};
