// Minimapa a velká klikací mapa: silnice, voda, parky, koleje, zastávky, obchody, parkoviště, mise, trasa.
import { naCare } from '../core/mesto.js';

const BARVY = { pozadi: '#1b222b', zastavba: '#262f3a', prumysl: '#2a2c36', park: '#24402f', les: '#1d3a27', voda: '#1f4a6e', trat: '#6d6f78', tram: '#c4515d' };
const STYL = [ // [barva, šířka m, minimální přiblížení px/m]
  ['#ffcf6b', 14, 0], ['#ffe08a', 12, 0], ['#fff0b8', 10, 0], ['#f3f5f8', 9, 0], ['#dfe4ea', 7, 0.09], ['#cdd4dd', 6, 0.2], ['#9aa5b3', 4, 0.35],
  ['#b9ae9a', 5, 0.45], ['#7f8a7a', 2, 0.8], ['#77806f', 1.5, 1.1], ['#8a7a60', 2, 0.8], ['#6f8a94', 2, 0.9], ['#8a8a8a', 2, 1.1], ['#888', 2, 2],
];

export class Mapa {
  constructor(G) {
    this.G = G;
    this.mesto = G.mesto;
    this.mini = document.getElementById('minimapa');
    this.velka = document.getElementById('mapa-platno');
    this.okno = document.getElementById('mapa');
    this.info = document.getElementById('mapa-info');
    this.stred = [0, 0]; this.merit = 0.35;
    this.otevrena = false;
    this.priprav();
    this.ovladani();
  }

  priprav() {
    const M = this.mesto;
    this.plochyP = { [BARVY.voda]: new Path2D(), [BARVY.les]: new Path2D(), [BARVY.park]: new Path2D(), [BARVY.zastavba]: new Path2D(), [BARVY.prumysl]: new Path2D() };
    for (const p of M.plochy) {
      const b = p.typ === 15 ? BARVY.voda : p.typ === 9 ? BARVY.les : p.typ === 8 ? BARVY.park : p.typ === 1 ? BARVY.prumysl : BARVY.zastavba;
      const path = this.plochyP[b];
      for (const r of p.rings) {
        path.moveTo(r[0], r[1]);
        for (let i = 2; i < r.length; i += 2) path.lineTo(r[i], r[i + 1]);
        path.closePath();
      }
    }
    this.cesty = STYL.map(() => new Path2D());
    for (const h of M.hrany) {
      const path = this.cesty[h.cls] || this.cesty[13];
      const p = h.pts;
      path.moveTo(p[0], p[1]);
      for (let i = 2; i < p.length; i += 2) path.lineTo(p[i], p[i + 1]);
    }
    this.vlaky = new Path2D(); this.tramvaj = new Path2D();
    for (const t of M.trate) {
      const path = t.typ === 1 ? this.vlaky : this.tramvaj;
      path.moveTo(t.pts[0], t.pts[1]);
      for (let i = 2; i < t.pts.length; i += 2) path.lineTo(t.pts[i], t.pts[i + 1]);
    }
    this.obrysy = new Path2D();
    for (const c of M.meta.ctvrti) for (const r of c.obrys) {
      this.obrysy.moveTo(r[0][0], r[0][1]);
      for (let i = 1; i < r.length; i++) this.obrysy.lineTo(r[i][0], r[i][1]);
      this.obrysy.closePath();
    }
  }

  // společné kreslení; merit = px na metr
  podklad(g, merit, viditelne) {
    const plosne = [BARVY.zastavba, BARVY.prumysl, BARVY.park, BARVY.les, BARVY.voda];
    for (const b of plosne) { g.fillStyle = b; g.fill(this.plochyP[b], 'evenodd'); }
    g.lineCap = 'round'; g.lineJoin = 'round';
    const kresli = (path, barva, sirka) => { g.strokeStyle = barva; g.lineWidth = sirka; g.stroke(path); };
    if (viditelne) {
      // jen hrany v okolí (rychlé, pro minimapu)
      const skup = STYL.map(() => []);
      for (const h of viditelne) skup[h.cls]?.push(h);
      for (let c = STYL.length - 1; c >= 0; c--) {
        if (!skup[c].length) continue;
        const path = new Path2D();
        for (const h of skup[c]) { const p = h.pts; path.moveTo(p[0], p[1]); for (let i = 2; i < p.length; i += 2) path.lineTo(p[i], p[i + 1]); }
        kresli(path, STYL[c][0], Math.max(STYL[c][1], 1.5 / merit));
      }
    } else {
      for (let c = STYL.length - 1; c >= 0; c--) {
        const [barva, m, min] = STYL[c];
        if (merit < min) continue;
        kresli(this.cesty[c], barva, Math.max(m, (c <= 3 ? 2.4 : 1) / merit));
      }
    }
    kresli(this.vlaky, BARVY.trat, Math.max(2.5, 1.2 / merit));
    kresli(this.tramvaj, BARVY.tram, Math.max(1.8, 1.3 / merit));
  }

  trasaNa(g, merit) {
    const t = this.G.nav?.trasa;
    if (!t) return;
    g.strokeStyle = '#2f9bff'; g.lineWidth = Math.max(6, 5 / merit); g.lineCap = 'round'; g.lineJoin = 'round';
    g.beginPath();
    g.moveTo(t.pts[0], t.pts[1]);
    for (let i = 2; i < t.pts.length; i += 2) g.lineTo(t.pts[i], t.pts[i + 1]);
    g.stroke();
  }

  // ------------------------------------------------------------ minimapa
  kresliMini() {
    const G = this.G, c = this.mini, g = c.getContext('2d');
    const W = c.width, merit = (G.hrac.rezim === 'pesky' ? 1.6 : 0.95) * (W / 220);
    const { x, z } = G.hrac;
    const uhel = -Math.PI / 2 - G.kamera.yaw;
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.fillStyle = BARVY.pozadi;
    g.fillRect(0, 0, W, W);
    g.translate(W / 2, W * 0.6);
    g.rotate(uhel);
    g.scale(merit, merit);
    g.translate(-x, -z);
    const R = (W * 0.85) / merit;
    this.podklad(g, merit, this.mesto.hranyKolem(x, z, R));
    this.trasaNa(g, merit);
    const bod = (px, pz, barva, r) => { g.fillStyle = barva; g.beginPath(); g.arc(px, pz, r / merit, 0, 7); g.fill(); };
    for (const s of G.zastavky) if (Math.abs(s[1] - x) < R && Math.abs(s[2] - z) < R) bod(s[1], s[2], '#ff5964', 3);
    for (const p of this.mesto.meta.parkoviste) if (Math.abs(p[0] - x) < R && Math.abs(p[1] - z) < R) this.ikonaP(g, p[0], p[1], 11 / merit, -uhel);
    for (const m of G.body()) {
      let dx = m.x - x, dz = m.z - z;
      const d = Math.hypot(dx, dz), max = (W * 0.36) / merit;
      if (d > max) { dx *= max / d; dz *= max / d; }
      bod(x + dx, z + dz, m.barva, 6);
    }
    // šipka hráče
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.translate(W / 2, W * 0.6);
    g.rotate(uhel + G.hrac.yaw);
    this.sipka(g, W / 24);
  }
  sipka(g, r) {
    g.fillStyle = '#fff'; g.strokeStyle = '#0a84ff'; g.lineWidth = r / 4;
    g.beginPath(); g.moveTo(r, 0); g.lineTo(-r * 0.75, r * 0.7); g.lineTo(-r * 0.35, 0); g.lineTo(-r * 0.75, -r * 0.7); g.closePath(); g.fill(); g.stroke();
  }
  ikonaP(g, x, z, a, rot = 0) {
    g.save(); g.translate(x, z); g.rotate(rot);
    g.fillStyle = '#1668d6'; g.fillRect(-a / 2, -a / 2, a, a);
    g.fillStyle = '#fff'; g.font = `bold ${a * 0.8}px system-ui, sans-serif`; g.textAlign = 'center'; g.textBaseline = 'middle';
    g.fillText('P', 0, a * 0.04);
    g.restore();
  }

  // ------------------------------------------------------------ velká mapa
  otevri() {
    this.otevrena = true;
    this.okno.hidden = false;
    this.info.hidden = true;
    this.stred = [this.G.hrac.x, this.G.hrac.z];
    this.merit = Math.max(this.merit, 0.5);
    this.velikost();
    this.kresli();
  }
  zavri() { this.otevrena = false; this.okno.hidden = true; }
  velikost() {
    const d = Math.min(devicePixelRatio, 2);
    this.velka.width = this.velka.clientWidth * d;
    this.velka.height = this.velka.clientHeight * d;
    this.dpr = d;
  }
  naObrazovku(x, z) { return [(x - this.stred[0]) * this.merit + this.velka.clientWidth / 2, (z - this.stred[1]) * this.merit + this.velka.clientHeight / 2]; }
  zObrazovky(sx, sy) { return [(sx - this.velka.clientWidth / 2) / this.merit + this.stred[0], (sy - this.velka.clientHeight / 2) / this.merit + this.stred[1]]; }

  kresli() {
    if (!this.otevrena) return;
    cancelAnimationFrame(this.raf);
    this.raf = requestAnimationFrame(() => this.kresliTed());
  }
  kresliTed() {
    const G = this.G, c = this.velka, g = c.getContext('2d'), m = this.merit, d = this.dpr;
    const W = c.clientWidth, H = c.clientHeight;
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.fillStyle = BARVY.pozadi;
    g.fillRect(0, 0, c.width, c.height);
    g.setTransform(d * m, 0, 0, d * m, d * (W / 2 - this.stred[0] * m), d * (H / 2 - this.stred[1] * m));
    this.podklad(g, m, m > 0.9 ? this.mesto.hranyKolem(this.stred[0], this.stred[1], Math.hypot(W, H) / 2 / m) : null);
    g.strokeStyle = 'rgba(255,255,255,.22)'; g.lineWidth = 1.5 / m; g.setLineDash([8 / m, 6 / m]); g.stroke(this.obrysy); g.setLineDash([]);
    this.trasaNa(g, m);
    g.setTransform(d, 0, 0, d, 0, 0);
    const vid = (p) => p[0] > -40 && p[1] > -40 && p[0] < W + 40 && p[1] < H + 40;
    const text = (t, x, y, vel, barva = '#fff', tucne = false) => {
      g.font = `${tucne ? 'bold ' : ''}${vel}px system-ui, sans-serif`;
      g.textAlign = 'center'; g.textBaseline = 'middle';
      g.lineWidth = 3; g.strokeStyle = 'rgba(10,14,20,.85)';
      g.strokeText(t, x, y); g.fillStyle = barva; g.fillText(t, x, y);
    };
    // názvy ulic
    if (m > 1.1) {
      const videne = new Set(), mista = [];
      for (const h of this.mesto.hranyKolem(this.stred[0], this.stred[1], Math.max(W, H) / 2 / m)) {
        if (!h.jm || h.cls > 7 || h.L * m < 60 || videne.has(h.jm)) continue;
        const p = h.pts, k = ((p.length / 4) | 0) * 2;
        const [sx, sy] = this.naObrazovku((p[k] + p[k + 2]) / 2, (p[k + 1] + p[k + 3]) / 2);
        if (!vid([sx, sy]) || mista.some((q) => Math.abs(q[0] - sx) < 80 && Math.abs(q[1] - sy) < 18)) continue;
        videne.add(h.jm); mista.push([sx, sy]);
        let a = Math.atan2(p[k + 3] - p[k + 1], p[k + 2] - p[k]);
        if (a > Math.PI / 2) a -= Math.PI; if (a < -Math.PI / 2) a += Math.PI;
        g.save(); g.translate(sx, sy); g.rotate(a); text(this.mesto.meta.jmena[h.jm], 0, 0, 11, '#e8edf3'); g.restore();
      }
    }
    // obchody
    this.body = [];
    if (m > 1.4) for (const o of G.obchodyVidet(this.stred[0], this.stred[1], Math.max(W, H) / 2 / m)) {
      const p = this.naObrazovku(o.x, o.z);
      if (!vid(p)) continue;
      g.fillStyle = '#ffd166'; g.beginPath(); g.arc(p[0], p[1], 3.5, 0, 7); g.fill();
      if (m > 2.6) text(o.nazev || this.mesto.meta.obchody[o.typ], p[0], p[1] + 10, 10, '#ffe3a3');
      this.body.push({ p, typ: 'obchod', nazev: o.nazev || this.mesto.meta.obchody[o.typ], popis: this.mesto.meta.obchody[o.typ], x: o.x, z: o.z });
    }
    // parkoviště
    if (m > 0.3) for (const [x, z, mist, fl, nazev] of this.mesto.meta.parkoviste) {
      const p = this.naObrazovku(x, z);
      if (!vid(p) || (m < 0.7 && mist < 80)) continue;
      this.ikonaP(g, p[0], p[1], m > 1.2 ? 15 : 11);
      this.body.push({ p, typ: 'parkoviste', nazev: nazev || 'Parkoviště', popis: `asi ${mist} míst${fl & 1 ? ', P+R' : ''}${fl & 2 ? ', parkovací dům' : ''}${fl & 4 ? ', podzemní' : ''}`, x, z });
    }
    // zastávky
    if (m > 0.22) for (const [nazev, x, z] of G.zastavky) {
      const p = this.naObrazovku(x, z);
      if (!vid(p)) continue;
      g.fillStyle = '#fff'; g.strokeStyle = '#d7263d'; g.lineWidth = 2;
      g.beginPath(); g.arc(p[0], p[1], m > 0.6 ? 4.5 : 3, 0, 7); g.fill(); g.stroke();
      if (m > 0.75) text(nazev, p[0], p[1] - 11, 11, '#ffd0d5');
      this.body.push({ p, typ: 'zastavka', nazev, popis: 'zastávka MHD', x, z });
    }
    // městské části
    if (m < 0.6) for (const q of this.mesto.meta.ctvrti) {
      const p = this.naObrazovku(q.stred[0], q.stred[1]);
      if (vid(p)) text(q.nazev.replace('Brno-', ''), p[0], p[1], Math.max(11, Math.min(17, 60 * m)), 'rgba(255,255,255,.8)', true);
    }
    // mise a cíle
    for (const b of G.body(true)) {
      const p = this.naObrazovku(b.x, b.z);
      if (!vid(p)) continue;
      g.fillStyle = b.barva; g.strokeStyle = '#fff'; g.lineWidth = 2;
      g.beginPath(); g.arc(p[0], p[1], 11, 0, 7); g.fill(); g.stroke();
      text(b.znak || '!', p[0], p[1] + 1, 12, '#fff', true);
      if (m > 0.12) text(b.nazev, p[0], p[1] + 21, 11, '#fff');
      this.body.push({ p, ...b, typ: 'mise' });
    }
    const h = this.naObrazovku(G.hrac.x, G.hrac.z);
    g.save(); g.translate(h[0], h[1]); g.rotate(G.hrac.yaw); this.sipka(g, 11); g.restore();
    if (G.nav?.cil) { const p = this.naObrazovku(G.nav.cil.x, G.nav.cil.z); text('⚑', p[0], p[1] - 10, 26, '#2f9bff'); }
  }

  klik(sx, sy) {
    let nej = null, nd = 16;
    for (const b of this.body) {
      const d = Math.hypot(b.p[0] - sx, b.p[1] - sy) - (b.typ === 'mise' ? 6 : 0);
      if (d < nd) { nd = d; nej = b; }
    }
    const [x, z] = nej ? [nej.x, nej.z] : this.zObrazovky(sx, sy);
    const M = this.mesto;
    const nazev = nej?.nazev || M.ulice(x, z) || 'Bod na mapě';
    const popis = [nej?.popis, M.ctvrt(x, z), `${Math.round(Math.hypot(x - this.G.hrac.x, z - this.G.hrac.z))} m vzdušnou čarou`].filter(Boolean).join(' · ');
    this.info.hidden = false;
    this.info.innerHTML = '';
    const h = document.createElement('b'); h.textContent = nazev;
    const p = document.createElement('p'); p.textContent = popis;
    const r = document.createElement('div');
    const tl = (t, f) => { const bt = document.createElement('button'); bt.textContent = t; bt.onclick = f; r.append(bt); };
    tl('Nastavit cíl', () => { this.G.nav.nastav({ x, z, nazev }); this.info.hidden = true; this.kresli(); });
    if (nej?.kapitola) tl('Vybrat kapitolu', () => { this.G.save.kapitola = nej.kapitola.id; this.G.mise.ukol(); this.info.hidden = true; this.kresli(); });
    tl('Přesunout se tam', () => { this.G.zavriMapu(); this.G.presun(x, z, nazev, !!nej?.mise); });
    if (this.G.nav?.cil) tl('Zrušit cíl', () => { this.G.nav.zrus(); this.info.hidden = true; this.kresli(); });
    tl('Zavřít', () => { this.info.hidden = true; });
    this.info.append(h, p, r);
  }

  ovladani() {
    const c = this.velka;
    const ukazatele = new Map();
    let posun = 0;
    c.addEventListener('pointerdown', (e) => { c.setPointerCapture(e.pointerId); ukazatele.set(e.pointerId, [e.offsetX, e.offsetY]); if (ukazatele.size === 1) posun = 0; });
    c.addEventListener('pointermove', (e) => {
      const p = ukazatele.get(e.pointerId);
      if (!p) return;
      const dx = e.offsetX - p[0], dy = e.offsetY - p[1];
      posun += Math.abs(dx) + Math.abs(dy);
      if (ukazatele.size === 2) {
        const jiny = [...ukazatele.entries()].find(([k]) => k !== e.pointerId)[1];
        const pred = Math.hypot(p[0] - jiny[0], p[1] - jiny[1]), po = Math.hypot(e.offsetX - jiny[0], e.offsetY - jiny[1]);
        if (pred > 5) this.priblizit(po / pred, (p[0] + jiny[0]) / 2, (p[1] + jiny[1]) / 2);
      } else {
        this.stred[0] -= dx / this.merit; this.stred[1] -= dy / this.merit;
      }
      p[0] = e.offsetX; p[1] = e.offsetY;
      this.kresli();
    });
    c.addEventListener('pointerup', (e) => { if (ukazatele.delete(e.pointerId) && posun < 8) this.klik(e.offsetX, e.offsetY); });
    c.addEventListener('pointercancel', (e) => ukazatele.delete(e.pointerId));
    c.addEventListener('wheel', (e) => { e.preventDefault(); this.priblizit(Math.exp(-e.deltaY * 0.0015), e.offsetX, e.offsetY); }, { passive: false });
    addEventListener('resize', () => { if (this.otevrena) { this.velikost(); this.kresli(); } });
    document.getElementById('mapa-zavrit').onclick = () => this.G.zavriMapu();
    document.getElementById('mapa-plus').onclick = () => this.priblizit(1.6, c.clientWidth / 2, c.clientHeight / 2);
    document.getElementById('mapa-minus').onclick = () => this.priblizit(1 / 1.6, c.clientWidth / 2, c.clientHeight / 2);
    document.getElementById('mapa-ja').onclick = () => { this.stred = [this.G.hrac.x, this.G.hrac.z]; this.merit = Math.max(1, this.merit); this.kresli(); };
  }
  priblizit(k, sx, sy) {
    const [x, z] = this.zObrazovky(sx, sy);
    this.merit = Math.max(0.035, Math.min(8, this.merit * k));
    this.stred[0] = x - (sx - this.velka.clientWidth / 2) / this.merit;
    this.stred[1] = z - (sy - this.velka.clientHeight / 2) / this.merit;
    this.kresli();
  }
}
export { naCare };
