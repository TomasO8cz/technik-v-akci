// Kapitoly a mise: klienti na místech, rozhovory s dabingem, kroky jako minihry, zkouška, zápisník.
import * as THREE from 'three';
import { el, $ } from '../ui/hud.js';
import { save, uloz } from '../core/save.js';
import { input, stisk } from '../core/input.js';
import { hrajKrok, zkouska, mTopologie, html } from './minihry.js';

const TOPOLOGIE = ['Hvězda', 'Kruh', 'Sběrnice', 'Strom', 'Mesh'];
const hash = (s) => { let h = 0; for (const c of s) h = (h * 31 + c.charCodeAt(0)) | 0; return Math.abs(h); };

export class Mise {
  constructor(G) {
    this.G = G;
    this.kapitoly = G.data.obsah.kapitoly;
    this.klienti = new Map();
    this.dialogFronta = null;
    this.t = 0;
    this.vykricnik = this.textura('!', '#ff9f1c');
    G.zdrojeBodu.push((vse) => this.body(vse));
    G.systemy.push(this);
    $('dialog-dal').onclick = () => this.dalsiReplika();
    $('dialog-preskoc').onclick = () => this.konecDialogu();
    addEventListener('keydown', (e) => { if (!$('dialog').hidden && ['KeyE', 'Space', 'Enter'].includes(e.code)) { e.preventDefault(); if (!e.repeat) this.dalsiReplika(); } });
  }

  textura(znak, barva) {
    const c = document.createElement('canvas');
    c.width = c.height = 128;
    const g = c.getContext('2d');
    g.fillStyle = barva; g.beginPath(); g.arc(64, 64, 58, 0, 7); g.fill();
    g.lineWidth = 8; g.strokeStyle = '#fff'; g.stroke();
    g.fillStyle = '#fff'; g.font = 'bold 84px system-ui, sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle';
    g.fillText(znak, 64, 70);
    const t = new THREE.CanvasTexture(c);
    t.colorSpace = THREE.SRGBColorSpace;
    return t;
  }

  stav(k) { return (save.kapitoly[k.id] ||= {}); }
  splneneMise(k) { return k.mise.filter((m) => save.hotovo[m.id]).length; }
  hotova(k) { return this.splneneMise(k) === k.mise.length && !!this.stav(k).zkouska; }
  aktualni() {
    const v = this.kapitoly.find((k) => k.id === save.kapitola);
    if (v && !this.hotova(v)) return v;
    return this.kapitoly.find((k) => !this.hotova(k)) || this.kapitoly[this.kapitoly.length - 1];
  }
  dalsiMise(k = this.aktualni()) { return k.mise.find((m) => !save.hotovo[m.id]); }

  // bod mise: vlákno učiva ho dává přímo na chodník, neposouvá se; klient kouká k ulici
  misto(m) {
    if (!m._m) {
      const { x, z } = m.misto;
      const n = this.G.mesto.nejblizsi(x, z, () => true, 200);
      m._m = { x, z, yaw: n && n.d > 0.3 ? Math.atan2(n.z - z, n.x - x) : 0 };
    }
    return m._m;
  }

  body(vse) {
    const out = [], k = this.aktualni();
    k.mise.forEach((m, i) => {
      if (save.hotovo[m.id]) return;
      const p = this.misto(m);
      out.push({ x: p.x, z: p.z, barva: '#ff9f1c', nazev: m.nazev, znak: String(i + 1), popis: `${k.nazev} · ${m.klient}`, mise: m });
    });
    if (vse) for (const q of this.kapitoly) {
      if (q === k) continue;
      const m = this.dalsiMise(q) || q.mise[0], p = this.misto(m);
      out.push({ x: p.x, z: p.z, barva: this.hotova(q) ? '#2e9e5b' : '#5b6b85', nazev: `${q.poradi}. ${q.nazev}`, znak: String(q.poradi), popis: q.tema, kapitola: q });
    }
    return out;
  }

  zacni(nova) {
    const k = this.aktualni();
    const pokracuj = () => {
      const m = this.dalsiMise(k);
      if (m) this.naviguj(m);
      this.ukol();
    };
    if (!this.stav(k).uvod) {
      this.dialog(k, k.uvod || [], () => { this.stav(k).uvod = true; uloz(); pokracuj(); });
    } else if (nova) pokracuj();
    else this.ukol();
  }
  naviguj(m) { const p = this.misto(m); this.G.nav.nastav({ x: p.x, z: p.z, nazev: m.nazev }); }

  ukol() {
    const k = this.aktualni(), m = this.dalsiMise(k), e = $('ukol');
    e.hidden = false;
    e.innerHTML = '';
    e.append(el('small', {}, `Kapitola ${k.poradi} · ${k.nazev}`));
    if (m) {
      e.append(el('b', {}, `${this.splneneMise(k) + 1}/${k.mise.length} ${m.nazev}`), el('small', {}, [m.klient, m.misto.ulice, m.misto.zastavka && `zastávka ${m.misto.zastavka.nazev}`].filter(Boolean).join(' · ')));
    } else e.append(el('b', {}, 'Závěrečná zkouška'), el('small', {}, 'Otevři zápisník (J)'));
  }

  // ------------------------------------------------------------ rozhovory
  dialog(k, repliky, konec) {
    if (!repliky.length) return konec?.();
    this.G.zamkni(true);
    this.dialogFronta = { k, repliky, i: -1, konec };
    $('dialog').hidden = false;
    this.dalsiReplika();
  }
  dalsiReplika() {
    const d = this.dialogFronta;
    if (!d) return;
    if (++d.i >= d.repliky.length) return this.konecDialogu();
    const r = d.repliky[d.i];
    const p = d.k.postavy.find((x) => x.klic === r.kdo) || { jmeno: r.kdo, barva: '#9fb0c6' };
    $('dialog-kdo').textContent = p.jmeno;
    $('dialog-kdo').style.color = p.barva;
    $('dialog-text').innerHTML = html('span', r.text).innerHTML;
    $('dialog-dal').textContent = d.i === d.repliky.length - 1 ? 'Hotovo ✓' : 'Dál ▶';
    this.G.audio.hlas(r.hlas, r.text);
    this.mluvi = r.kdo;
  }
  konecDialogu() {
    const d = this.dialogFronta;
    if (!d) return;
    this.dialogFronta = null;
    this.mluvi = null;
    $('dialog').hidden = true;
    this.G.audio.ztichni();
    this.G.zamkni(false);
    d.konec?.();
  }

  video(jmeno) {
    const url = this.G.audio.video(jmeno);
    if (!url) return Promise.resolve();
    return new Promise((res) => {
      const o = this.G.hud.okno('Ve zprávách', { siroke: true, poZavreni: () => { URL.revokeObjectURL(url); res(); } });
      const v = el('video', { src: url, autoplay: true, playsinline: true, controls: true, class: 'video' });
      v.onended = () => o.zavri();
      o.telo.append(v, el('button', { class: 'hlavni', onclick: () => o.zavri() }, 'Přeskočit'));
    });
  }

  // ------------------------------------------------------------ průběh mise
  async hraj(k, m) {
    if (this.probiha) return;
    this.probiha = true;
    const G = this.G;
    save.kapitola = k.id;
    G.nav.zrus();
    try {
      if (k.id === '01-slatina' && m === k.mise[k.mise.length - 1]) await this.video('alarm');
      const klient = this.klienti.get(m.id);
      klient?.postava?.hraj('Talk');
      await new Promise((res) => this.dialog(k, m.rozhovor || [], res));
      const ctx = { kapitola: k, mise: m, pouzite: new Set(), pravidlaHotova: false };
      for (const krok of m.kroky) {
        G.hrac.animuj(/měř|zkouš|ověř/i.test(krok.nazev) ? 'MeterHold' : /spočít|porovn|navrh|sepsat|nastav/i.test(krok.nazev) ? 'Tablet' : 'Repair', 1.5);
        const ok = await hrajKrok(G, { ...ctx, krok });
        ctx.pravidlaHotova ||= /^(vypnout|zamknout|zajistit)/i.test(krok.nazev);
        if (!ok) { G.hud.zprava('Misi jsi přerušil(a). Vrať se za klientem, až budeš chtít.', 4); return; }
        G.hud.zprava(`✓ ${krok.hlaska || krok.nazev}`, 3);
      }
      const topo = (m.temata || []).find((t) => TOPOLOGIE.includes(t));
      if (topo) {
        const ok = await new Promise((res) => {
          let hotovo = false;
          const o = G.hud.okno('Zapoj síť', { siroke: true, poZavreni: () => res(hotovo) });
          mTopologie(G, o, topo, () => { hotovo = true; o.zavri(); });
        });
        if (!ok) return;
      }
      save.hotovo[m.id] = Date.now();
      save.penize += m.odmena || 1000;
      uloz(true);
      klient?.postava?.hraj('Cheer');
      G.hrac.animuj('ThumbsUp', 2);
      G.audio.pip(880, 0.12, 'triangle'); setTimeout(() => G.audio.pip(1320, 0.2, 'triangle'), 130);
      await this.shrnuti(k, m);
      if (k.id === '01-slatina' && !this.dalsiMise(k)) await this.video('finale');
      this.ukol();
      const dalsi = this.dalsiMise(k);
      if (dalsi) this.naviguj(dalsi);
      else await this.konecKapitoly(k);
    } finally {
      this.probiha = false;
      this.ukol();
    }
  }

  shrnuti(k, m) {
    return new Promise((res) => {
      const o = this.G.hud.okno('Mise splněna', { poZavreni: res });
      o.telo.append(
        html('p', m.dokonceno || 'Hotovo.'),
        el('p', { class: 'penize' }, `+ ${(m.odmena || 1000).toLocaleString('cs-CZ')} Kč`),
        el('b', {}, 'Do zápisníku:'), el('ul', {}, (m.poznamky || []).map((p) => html('li', p))),
        el('button', { class: 'hlavni', onclick: () => o.zavri() }, 'Pokračovat'));
    });
  }

  async konecKapitoly(k) {
    await new Promise((res) => this.dialog(k, k.zaver || [], res));
    await this.zkousej(k);
  }
  async zkousej(k) {
    const v = await zkouska(this.G, k, { nazev: `Zkouška: ${k.nazev}` });
    if (!v) return;
    if (v.ok) {
      const poprve = !this.stav(k).zkouska;
      this.stav(k).zkouska = Math.max(this.stav(k).zkouska || 0, v.body);
      if (poprve) { save.penize += 3000; this.G.hud.zprava('Kapitola splněna, bonus 3 000 Kč!', 5); }
      uloz(true);
      this.ukol();
      if (poprve && this.splneneMise(k) === k.mise.length) {
        const dalsi = this.aktualni();
        if (dalsi !== k) { save.kapitola = dalsi.id; this.zacni(true); }
      }
    } else uloz(true);
  }

  // ------------------------------------------------------------ zápisník
  denik() {
    const G = this.G;
    const o = G.hud.okno('Zápisník technika', { siroke: true });
    const spravne = save.odpovedi.filter((x) => x[3]).length;
    const jmeno = el('input', { type: 'text', value: save.jmeno || '', placeholder: 'tvoje jméno (do výsledků)', onchange: (e) => { save.jmeno = e.target.value.slice(0, 60); uloz(); }, onkeydown: (e) => e.stopPropagation() });
    o.telo.append(el('div', { class: 'denik-hlava' },
      el('span', {}, `Splněno ${this.kapitoly.filter((k) => this.hotova(k)).length} z ${this.kapitoly.length} kapitol · odpovědi ${spravne}/${save.odpovedi.length}`),
      jmeno, el('button', { onclick: () => this.csv() }, 'Stáhnout výsledky (CSV)')));
    let blok = '';
    const akt = this.aktualni();
    for (const k of this.kapitoly) {
      if (k.blok && k.blok !== blok) { blok = k.blok; o.telo.append(el('h3', {}, blok)); }
      const st = this.stav(k), n = this.splneneMise(k);
      const det = el('details', { class: 'kapitola' });
      const sum = el('summary', {}, el('b', {}, `${k.poradi}. ${k.nazev}`), el('span', {}, `${k.mestska_cast.replace('Brno-', '')} · mise ${n}/${k.mise.length}${st.zkouska ? ` · zkouška ${st.zkouska}/10 ✓` : ''}`));
      det.append(sum);
      const obsah = () => {
        det.append(
          html('p', k.popis || k.tema),
          el('div', { class: 'tlacitka vlevo' },
            el('button', { class: 'hlavni', onclick: () => { save.kapitola = k.id; uloz(); o.zavri(); const m = this.dalsiMise(k) || k.mise[0]; this.naviguj(m); this.ukol(); if (!this.stav(k).uvod) this.zacni(); } }, 'Vybrat a navigovat'),
            el('button', { onclick: () => { o.zavri(); const m = this.dalsiMise(k) || k.mise[0], p = this.misto(m); save.kapitola = k.id; G.presun(p.x, p.z, m.nazev, true); this.ukol(); } }, 'Přesunout se tam'),
            el('button', { onclick: () => { o.zavri(); zkouska(G, k, { nazev: `Procvičování: ${k.nazev}`, rezim: 'procvičování' }).then(() => uloz(true)); } }, 'Procvičit otázky'),
            el('button', { onclick: () => { o.zavri(); this.zkousej(k); } }, 'Zkouška')),
          el('b', {}, 'Cíle'), el('ul', {}, (k.cile || []).map((c) => html('li', c))),
          el('b', {}, 'Mise'), el('ul', {}, k.mise.map((m) => el('li', {}, `${save.hotovo[m.id] ? '✓ ' : ''}${m.nazev} (${m.misto.ulice || m.misto.popis})`, save.hotovo[m.id] ? el('ul', {}, (m.poznamky || []).map((p) => html('li', p))) : null))),
          el('b', {}, 'Zdroje'), el('ul', {}, (k.zdroje || []).map((z) => el('li', {}, z.url ? el('a', { href: z.url, target: '_blank', rel: 'noopener' }, z.nazev) : z.nazev || String(z)))));
      };
      det.addEventListener('toggle', () => { if (det.open && det.childElementCount === 1) obsah(); });
      if (k === akt) det.open = true;
      o.telo.append(det);
    }
  }

  csv() {
    const otazky = new Map();
    for (const k of this.kapitoly) for (const q of k.otazky) otazky.set(q.id, [k, q]);
    const q = (s) => `"${String(s).replace(/<[^>]+>/g, '').replace(/"/g, '""')}"`;
    const radky = [['jméno', 'datum', 'čas', 'kapitola', 'otázka', 'znění', 'správně', 'režim'].join(';')];
    for (const [t, , id, ok, rezim] of save.odpovedi) {
      const d = new Date(t), [k, o] = otazky.get(id) || [];
      radky.push([q(save.jmeno), d.toLocaleDateString('cs-CZ'), d.toLocaleTimeString('cs-CZ'), q(k ? `${k.poradi}. ${k.nazev}` : ''), id, q(o?.text || ''), ok ? 'ano' : 'ne', rezim].join(';'));
    }
    const a = el('a', { href: URL.createObjectURL(new Blob(['﻿' + radky.join('\r\n')], { type: 'text/csv' })), download: `technik-v-akci-vysledky.csv` });
    document.body.append(a); a.click(); a.remove();
  }

  // ------------------------------------------------------------ klienti ve městě
  async postavKlienta(k, m) {
    const zaznam = { postava: null, sprite: null };
    this.klienti.set(m.id, zaznam);
    const skiny = ['ucitel', 'makerka', 'sitar', 'technicka', 'vanocni', 'technik'];
    const skin = skiny[hash(m.klient) % skiny.length];
    const p = await this.G.postavy.vytvor(skin, true);
    if (this.klienti.get(m.id) !== zaznam) return;
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: this.vykricnik, depthTest: true }));
    s.scale.set(0.38, 0.38, 1);
    zaznam.postava = p; zaznam.sprite = s;
    const q = this.misto(m);
    zaznam.x = q.x; zaznam.z = q.z; zaznam.yaw = q.yaw;
    const W = this.G.world;
    p.root.position.set(q.x, W.povrch(q.x, q.z, (W.teren(q.x, q.z) ?? 250) + 2.5), q.z);
    p.yaw = q.yaw;
    s.position.set(0, 2.25, 0);
    p.root.add(s);
    this.G.scene.add(p.root);
  }

  update(dt) {
    const G = this.G, h = G.hrac, k = this.aktualni();
    this.t += dt;
    if (this.t > 0.5) {
      this.t = 0;
      const chci = new Map();
      for (const q of this.kapitoly) for (const m of q.mise) {
        if (save.hotovo[m.id]) continue;
        if (Math.abs(m.misto.x - h.x) > 160 || Math.abs(m.misto.z - h.z) > 160) continue;
        if (q !== k && m !== this.dalsiMise(q)) continue;
        chci.set(m.id, [q, m]);
      }
      for (const [id, z] of this.klienti) if (!chci.has(id) && !this.probiha) { z.postava?.zrus(); this.klienti.delete(id); }
      for (const [id, [q, m]] of chci) if (!this.klienti.has(id) && G.world.teren(m.misto.x, m.misto.z) !== null) this.postavKlienta(q, m);
    }
    for (const [id, z] of this.klienti) {
      const p = z.postava;
      if (!p) continue;
      const d = Math.hypot(z.x - h.x, z.z - h.z);
      p.root.visible = d < 150;
      if (!p.root.visible) continue;
      p.update(dt);
      const y = G.world.povrch(z.x, z.z, p.root.position.y + 1);
      p.root.position.y = y;
      z.sprite.position.y = 2.2 + Math.sin(G.cas.t * 3) * 0.06;
      z.sprite.visible = d > 3 && this.G.camera.position.distanceTo(p.root.position) > 4;
      if (!this.probiha) {
        if (d < 12 && d > 4) p.hraj('Wave');
        else if (d <= 4) { p.hraj('Idle'); p.yaw = Math.atan2(h.z - z.z, h.x - z.x); }
        else { p.hraj('Idle'); p.yaw = z.yaw; }
      }
      if (h.rezim === 'pesky' && d < 3.5 && !this.probiha) {
        const [q, m] = this.najdi(id);
        G.hud.nabidni(d, `Promluvit: ${m.klient}`, () => this.hraj(q, m));
      }
    }
  }
  najdi(id) {
    for (const k of this.kapitoly) for (const m of k.mise) if (m.id === id) return [k, m];
    return [null, null];
  }
}
export { input, stisk };
