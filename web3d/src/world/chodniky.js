// Vyvýšené chodníky s obrubníkem podél městských ulic a místa, kde se přerušuje značení.
// Počítá se ve workeru z os silnic, takže to do souboru hry nepřidává žádná data.

const BUNKA = 8;
const PRAZDNE = [];
const OBRUBNIK = 0.13;      // o kolik je chodník výš než vozovka [m]
const SNIZENY = 0.015;      // u přechodu

export const zvedSilnice = (cls) => 0.06 + (13 - cls) * 0.0025;   // vozovka nad terénem

class Mrizka {
  constructor() { this.m = new Map(); }
  vloz(x0, z0, x1, z1, co) {
    for (let i = Math.floor(x0 / BUNKA); i <= Math.floor(x1 / BUNKA); i++) {
      for (let j = Math.floor(z0 / BUNKA); j <= Math.floor(z1 / BUNKA); j++) {
        const k = i * 100003 + j;
        const l = this.m.get(k);
        if (l) l.push(co); else this.m.set(k, [co]);
      }
    }
  }
  usecka(ax, az, bx, bz, r, co) { this.vloz(Math.min(ax, bx) - r, Math.min(az, bz) - r, Math.max(ax, bx) + r, Math.max(az, bz) + r, co); }
  u(x, z) { return this.m.get(Math.floor(x / BUNKA) * 100003 + Math.floor(z / BUNKA)) || PRAZDNE; }
}

function odUsecky(x, z, ax, az, bx, bz) {
  const dx = bx - ax, dz = bz - az;
  const t = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz || 1)));
  return Math.hypot(x - ax - dx * t, z - az - dz * t);
}
// parametr na paprsku (x,z)+t*(dx,dz), kde protne úsečku, jinak Infinity
function paprsek(x, z, dx, dz, ax, az, bx, bz) {
  const ex = bx - ax, ez = bz - az, d = dx * ez - dz * ex;
  if (Math.abs(d) < 1e-9) return Infinity;
  const t = ((ax - x) * ez - (az - z) * ex) / d, u = ((ax - x) * dz - (az - z) * dx) / d;
  return t >= 0 && u >= 0 && u <= 1 ? t : Infinity;
}

// ---------------------------------------------------------------- kde se nekreslí čáry
// Pro každou silnici vrátí funkci (vzdálenost po ose) -> kolik metrů zbývá ke křižovatce nebo přechodu;
// záporné číslo znamená, že se tu čáry nekreslí.
export function mezery(silnice, prechody) {
  const klic = (p) => `${Math.round(p[0] * 2)},${Math.round(p[1] * 2)}`;
  const uzly = new Map();
  for (const r of silnice) {
    if (r.cls > 6 || r.fl & 2) continue;
    for (let i = 0; i < r.pts.length; i++) {
      const k = klic(r.pts[i]);
      let u = uzly.get(k);
      if (!u) uzly.set(k, (u = { stupen: 0, silnice: [] }));
      u.stupen += i === 0 || i === r.pts.length - 1 ? 1 : 2;
      u.silnice.push(r);
    }
  }
  const zebry = new Mrizka();
  for (const l of prechody) {
    for (let i = 1; i < l.length; i++) {
      let [ax, az] = l[i - 1], [bx, bz] = l[i];
      const L = Math.hypot(bx - ax, bz - az) || 1, ux = (bx - ax) / L, uz = (bz - az) / L;
      ax -= ux; az -= uz; bx += ux; bz += uz;                    // čára přechodu nemusí sahat až na druhý kraj
      zebry.usecka(ax, az, bx, bz, 1, [ax, az, bx, bz]);
    }
  }
  return (r) => {
    const body = [];
    let s = 0;
    for (let i = 0; i < r.pts.length; i++) {
      const p = r.pts[i];
      if (i) {
        const a = r.pts[i - 1], L = Math.hypot(p[0] - a[0], p[1] - a[1]);
        if (L > 1e-6) {
          const dx = (p[0] - a[0]) / L, dz = (p[1] - a[1]) / L, videne = new Set();
          for (let d = 0; d <= L + BUNKA / 2; d += BUNKA / 2) {
            const q = Math.min(d, L);
            for (const z of zebry.u(a[0] + dx * q, a[1] + dz * q)) {
              if (videne.has(z)) continue;
              videne.add(z);
              const t = paprsek(a[0], a[1], dx, dz, ...z);
              if (t <= L) body.push([s + t, 2.4]);
            }
          }
        }
        s += L;
      }
      const u = uzly.get(klic(p));
      if (u && u.stupen >= 3) {
        let pol = 0;
        for (const o of u.silnice) if (o !== r && o.cls <= r.cls) pol = Math.max(pol, o.w / 2);
        if (pol) body.push([s, pol + 1]);
      }
    }
    return (d) => {
      let m = 10;
      for (const [sj, polomer] of body) m = Math.min(m, Math.abs(d - sj) - polomer);
      return m;
    };
  };
}

// ---------------------------------------------------------------- chodníky
export function chodniky({ d, ox, oz, T, kolize, vyska, zahusti, normaly }) {
  const vozovky = new Mrizka(), kolejeTram = new Mrizka(), zdi = new Mrizka(), pasport = new Mrizka(), zebry = new Mrizka();
  for (const r of d.silnice) {
    if (r.cls > 6 || r.fl & 2) continue;
    for (let i = 1; i < r.pts.length; i++) {
      const [ax, az] = r.pts[i - 1], [bx, bz] = r.pts[i];
      vozovky.usecka(ax, az, bx, bz, r.w / 2 + 0.5, [ax, az, bx, bz, r.w / 2, r]);
    }
  }
  for (const k of d.koleje) {
    if (k.typ !== 0 || k.tunel) continue;
    for (let i = 1; i < k.pts.length; i++) {
      const [ax, az] = k.pts[i - 1], [bx, bz] = k.pts[i];
      kolejeTram.usecka(ax, az, bx, bz, 2, [ax, az, bx, bz]);
    }
  }
  for (let i = 0; i < kolize.length; i += 6) {
    const [ax, az, bx, bz, y0, y1] = kolize.slice(i, i + 6);
    const y = vyska(d.h, ox, oz, (ax + bx) / 2, (az + bz) / 2);
    if (y0 > y + 1.5 || y1 < y + 0.5) continue;
    zdi.usecka(ax, az, bx, bz, 0, [ax, az, bx, bz]);
  }
  for (const l of d.chodniky) for (let i = 1; i < l.length; i++) pasport.usecka(l[i - 1][0], l[i - 1][1], l[i][0], l[i][1], 5, [l[i - 1][0], l[i - 1][1], l[i][0], l[i][1]]);
  for (const l of d.prechody) for (let i = 1; i < l.length; i++) zebry.usecka(l[i - 1][0], l[i - 1][1], l[i][0], l[i][1], 2.2, [l[i - 1][0], l[i - 1][1], l[i][0], l[i][1]]);

  // volné místo: ne v cizí vozovce a ne na tramvajové trati
  const volno = (x, z, r) => {
    for (const s of vozovky.u(x, z)) {
      const pol = s[5] === r ? s[4] - 0.25 : s[4] + 0.02;
      if (odUsecky(x, z, s[0], s[1], s[2], s[3]) < pol) return false;
    }
    for (const s of kolejeTram.u(x, z)) if (odUsecky(x, z, s[0], s[1], s[2], s[3]) < 1.45) return false;
    return true;
  };
  // vzdálenost k nejbližší zdi ve směru od silnice; za další silnicí se už nehledá
  const keZdi = (x, z, dx, dz, r) => {
    for (let t = 0; t < 14; t += 2) {
      let nej = Infinity;
      for (const s of zdi.u(x + dx * (t + 1), z + dz * (t + 1))) {
        const q = paprsek(x, z, dx, dz, s[0], s[1], s[2], s[3]);
        if (q < nej) nej = q;
      }
      if (nej <= t + 2) return nej;
      for (const s of vozovky.u(x + dx * (t + 2), z + dz * (t + 2))) {
        if (s[5] !== r && odUsecky(x + dx * (t + 2), z + dz * (t + 2), s[0], s[1], s[2], s[3]) < s[4]) return Infinity;
      }
    }
    return Infinity;
  };

  const pos = [], nor = [], uv = [], druh = [], idx = [], plosky = [];
  let v = 0;
  // čtyřúhelník a-b-c-d (každý bod [x,y,z,u,v]) s normálou n; natočení trojúhelníků se řídí normálou
  const ctverec = (a, b, c, e, n, typ) => {
    for (const p of [a, b, c, e]) { pos.push(p[0] - ox, p[1], p[2] - oz); nor.push(n[0], n[1], n[2]); uv.push(p[3], p[4]); druh.push(typ); }
    const ux = b[0] - a[0], uy = b[1] - a[1], uz = b[2] - a[2], wx = e[0] - a[0], wy = e[1] - a[1], wz = e[2] - a[2];
    const s = (uy * wz - uz * wy) * n[0] + (uz * wx - ux * wz) * n[1] + (ux * wy - uy * wx) * n[2];
    if (s >= 0) idx.push(v, v + 1, v + 3, v + 1, v + 2, v + 3);
    else idx.push(v, v + 3, v + 1, v + 1, v + 3, v + 2);
    v += 4;
  };

  for (const r of d.silnice) {
    if (r.cls < 1 || r.cls > 5 || r.fl & 3) continue;
    const pts = zahusti(r.pts, 2), nm = normaly(pts), pul = r.w / 2, zved = zvedSilnice(r.cls);
    for (const strana of [1, -1]) {
      // vzorek chodníku v bodě osy p s kolmicí n
      const vzorek = (p, n, delka) => {
        const L = Math.hypot(n[0], n[1]) || 1, dx = (n[0] * strana) / L, dz = (n[1] * strana) / L;
        const ix = p[0] + n[0] * strana * pul, iz = p[1] + n[1] * strana * pul;
        // silnice přesahují do sousední dlaždice; chodník staví jen ta, ve které leží osa
        const tady = p[0] >= ox && p[0] < ox + T && p[1] >= oz && p[1] < oz + T;
        const o = { ix, iz, dx, dz, delka, ok: tady && volno(ix + dx * 0.08, iz + dz * 0.08, r), sirka: 0, doklad: false, lift: OBRUBNIK };
        if (!o.ok) return o;
        const dz0 = keZdi(ix + dx * 0.05, iz + dz * 0.05, dx, dz, r);
        o.doklad = dz0 < 14 || pasport.u(ix + dx * 2, iz + dz * 2).some((s) => odUsecky(ix + dx * 2, iz + dz * 2, s[0], s[1], s[2], s[3]) < 4);
        const chci = dz0 <= 4.2 ? Math.max(0.6, dz0) : 2.2;
        for (const w of [chci, Math.min(chci, 1.5), Math.min(chci, 0.8)]) {
          if (volno(ix + dx * w, iz + dz * w, r) && volno(ix + dx * w * 0.5, iz + dz * w * 0.5, r)) { o.sirka = w; break; }
        }
        o.ok = o.sirka > 0;
        if (zebry.u(ix, iz).some((s) => odUsecky(ix, iz, s[0], s[1], s[2], s[3]) < 2.1)) o.lift = SNIZENY;
        return o;
      };
      let delka = 0;
      const vz = pts.map((p, i) => {
        if (i) delka += Math.hypot(p[0] - pts[i - 1][0], p[1] - pts[i - 1][1]);
        return vzorek(p, nm[i], delka);
      });
      // doklad městské ulice platí i pro okolních ±12 m, ať chodník není rozkouskovaný
      const mesto = vz.map((_, i) => { for (let j = Math.max(0, i - 6); j <= Math.min(vz.length - 1, i + 6); j++) if (vz[j].doklad) return true; return false; });
      const sirky = vz.map((o, i) => {
        const l = [];
        for (let j = Math.max(0, i - 2); j <= Math.min(vz.length - 1, i + 2); j++) if (vz[j].ok) l.push(vz[j].sirka);
        l.sort((a, b) => a - b);
        return l.length ? Math.min(l[l.length >> 1], o.sirka + 0.4) : o.sirka;
      });
      vz.forEach((o, i) => { o.sirka = sirky[i]; });
      // konec chodníku u křižovatky dotáhnout půlením
      const kraj = (i, j) => {
        let a = 0, b = 1, nej = null;
        for (let k = 0; k < 4; k++) {
          const t = (a + b) / 2;
          const p = [pts[i][0] + (pts[j][0] - pts[i][0]) * t, pts[i][1] + (pts[j][1] - pts[i][1]) * t];
          const n = [nm[i][0] + (nm[j][0] - nm[i][0]) * t, nm[i][1] + (nm[j][1] - nm[i][1]) * t];
          const o = vzorek(p, n, vz[i].delka + (vz[j].delka - vz[i].delka) * t);
          if (o.ok) { a = t; nej = o; nej.sirka = Math.min(o.sirka, vz[i].sirka); } else b = t;
        }
        return nej;
      };
      let beh = [];
      const hotovo = () => {
        if (beh.length > 1) postav(beh);
        beh = [];
      };
      for (let i = 0; i < vz.length; i++) {
        if (vz[i].ok && mesto[i]) {
          if (!beh.length && i > 0 && !vz[i - 1].ok) { const k = kraj(i, i - 1); if (k) beh.push(k); }
          beh.push(vz[i]);
        } else {
          if (beh.length && !vz[i].ok) { const k = kraj(i - 1, i); if (k) beh.push(k); }
          hotovo();
        }
      }
      hotovo();

      function postav(body) {
        for (const o of body) {
          o.ox = o.ix + o.dx * o.sirka; o.oz = o.iz + o.dz * o.sirka;
          o.yi = vyska(d.h, ox, oz, o.ix, o.iz) + zved;
          o.yo = vyska(d.h, ox, oz, o.ox, o.oz) + zved;
        }
        // rovné úseky sloučit, ať je trojúhelníků málo
        const drz = [body[0]];
        let a = 0;
        for (let b = 2; b < body.length; b++) {
          let lze = body[b].delka - body[a].delka <= 10;
          for (let k = a + 1; lze && k < b; k++) {
            const t = (body[k].delka - body[a].delka) / (body[b].delka - body[a].delka || 1);
            for (const [c, tol] of [['ix', 0.05], ['iz', 0.05], ['ox', 0.09], ['oz', 0.09], ['yi', 0.03], ['yo', 0.04], ['lift', 0.01]]) {
              if (Math.abs(body[a][c] + (body[b][c] - body[a][c]) * t - body[k][c]) > tol) { lze = false; break; }
            }
          }
          if (!lze) { drz.push(body[b - 1]); a = b - 1; }
        }
        drz.push(body[body.length - 1]);
        for (let i = 1; i < drz.length; i++) {
          const p = drz[i - 1], q = drz[i];
          if (q.delka - p.delka < 0.05) continue;
          const lem = (o) => Math.min(0.22, o.sirka);
          const vrch = (o, odsazeni) => {
            const x = o.ix + o.dx * odsazeni, z = o.iz + o.dz * odsazeni;
            return [x, vyska(d.h, ox, oz, x, z) + zved + o.lift, z, o.delka, odsazeni];
          };
          const pata = (o) => [o.ix, o.yi - 0.04, o.iz, o.delka, -0.17];
          const pI = vrch(p, 0), qI = vrch(q, 0), pK = vrch(p, lem(p)), qK = vrch(q, lem(q)), pO = vrch(p, p.sirka), qO = vrch(q, q.sirka);
          ctverec(pata(p), pata(q), qI, pI, [-p.dx, 0, -p.dz], 0);
          ctverec(pI, qI, qK, pK, [0, 1, 0], 1);
          ctverec(pK, qK, qO, pO, [0, 1, 0], 2);
          ctverec(pO, qO, [q.ox, q.yo - zved - 0.05, q.oz, q.delka, q.sirka + 0.2], [p.ox, p.yo - zved - 0.05, p.oz, p.delka, p.sirka + 0.2], [p.dx, 0, p.dz], 3);
          plosky.push(p.ix, p.iz, q.ix, q.iz, q.ox, q.oz, p.ox, p.oz, zved + p.lift, zved + q.lift);
        }
        // čela na začátku a na konci
        for (const [o, s] of [[drz[0], drz[1]], [drz[drz.length - 1], drz[drz.length - 2]]]) {
          const tx = o.ix - s.ix, tz = o.iz - s.iz, L = Math.hypot(tx, tz) || 1;
          const bod = (x, z, z0, u) => [x, vyska(d.h, ox, oz, x, z) + z0, z, u, 0];
          ctverec(bod(o.ix, o.iz, zved - 0.04, 0), bod(o.ox, o.oz, -0.05, o.sirka), bod(o.ox, o.oz, zved + o.lift, o.sirka), bod(o.ix, o.iz, zved + o.lift, 0), [tx / L, 0, tz / L], 0);
        }
      }
    }
  }

  // výška chodníku nad terénem v bodě (pro lampy a mobiliář)
  const mrizka = new Mrizka();
  for (let i = 0; i < plosky.length; i += 10) {
    const xs = [plosky[i], plosky[i + 2], plosky[i + 4], plosky[i + 6]], zs = [plosky[i + 1], plosky[i + 3], plosky[i + 5], plosky[i + 7]];
    mrizka.vloz(Math.min(...xs), Math.min(...zs), Math.max(...xs), Math.max(...zs), i);
  }
  const zvednuti = (x, z) => {
    for (const i of mrizka.u(x, z)) { const h = vPlosce(plosky, i, x, z); if (h !== null) return h; }
    return 0;
  };
  return {
    geo: idx.length ? { pos: Float32Array.from(pos), nor: Float32Array.from(nor), uv: Float32Array.from(uv), druh: Float32Array.from(druh), idx: Uint32Array.from(idx) } : null,
    plosky: Float32Array.from(plosky), zvednuti,
  };
}

// leží-li bod v plošce chodníku (10 čísel od indexu i), vrátí její výšku nad terénem, jinak null
export function vPlosce(p, i, x, z) {
  let uvnitr = false;
  for (let a = 0, b = 3; a < 4; b = a++) {
    const ax = p[i + a * 2], az = p[i + a * 2 + 1], bx = p[i + b * 2], bz = p[i + b * 2 + 1];
    if ((az > z) !== (bz > z) && x < ((bx - ax) * (z - az)) / (bz - az) + ax) uvnitr = !uvnitr;
  }
  if (!uvnitr) return null;
  const mx = (p[i] + p[i + 6]) / 2, mz = (p[i + 1] + p[i + 7]) / 2, ex = (p[i + 2] + p[i + 4]) / 2 - mx, ez = (p[i + 3] + p[i + 5]) / 2 - mz;
  const t = Math.max(0, Math.min(1, ((x - mx) * ex + (z - mz) * ez) / (ex * ex + ez * ez || 1)));
  return p[i + 8] + (p[i + 9] - p[i + 8]) * t;
}

// ---------------------------------------------------------------- nic nestojí v silnici
// Vrátí funkci (x, z, odstup, nejhloubeji) -> [x, z] mimo vozovky a koleje, nebo null (předmět se vynechá).
// `nejhloubeji`: o kolik smí předmět ve vozovce být, aby se ještě jen odsunul ke kraji.
export function mimoVozovku(d) {
  const m = new Mrizka();
  for (const r of d.silnice) {
    if (r.cls > 6 || r.fl & 3) continue;                              // mosty a tunely nejsou na zemi
    for (let i = 1; i < r.pts.length; i++) {
      const [ax, az] = r.pts[i - 1], [bx, bz] = r.pts[i];
      m.usecka(ax, az, bx, bz, r.w / 2 + 2, [ax, az, bx, bz, r.w / 2]);
    }
  }
  for (const k of d.koleje) {
    if (k.tunel || k.pts[0].length === 3) continue;
    for (let i = 1; i < k.pts.length; i++) {
      const [ax, az] = k.pts[i - 1], [bx, bz] = k.pts[i];
      m.usecka(ax, az, bx, bz, 3, [ax, az, bx, bz, 1.4]);
    }
  }
  return (x, z, odstup, nejhloubeji = Infinity) => {
    for (let kolo = 0; kolo < 5; kolo++) {
      let hl = 0.001, kam = null;
      for (const s of m.u(x, z)) {
        const [ax, az, bx, bz, pol] = s, dx = bx - ax, dz = bz - az, L2 = dx * dx + dz * dz || 1;
        const t = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / L2));
        const vx = x - ax - dx * t, vz = z - az - dz * t, v = Math.hypot(vx, vz), h = pol + odstup - v;
        if (h > hl) {
          hl = h;
          const L = Math.sqrt(L2);
          kam = v > 0.05 ? [vx / v, vz / v] : [-dz / L, dx / L];
        }
      }
      if (!kam) return [x, z];
      if (kolo === 0 && hl - odstup > nejhloubeji) return null;
      x += kam[0] * (hl + 0.03); z += kam[1] * (hl + 0.03);
    }
    return null;                                                       // křižovatka: není kam uhnout
  };
}
