// Kapitoly a mise: klienti na místech, rozhovory s dabingem, kroky jako minihry, zkouška, zápisník.
import * as THREE from 'three';
import { el, $ } from '../ui/hud.js';
import { save, uloz } from '../core/save.js';
import { input, stisk } from '../core/input.js';
import { hrajKrok, zkouska, mTopologie, html } from './minihry.js';
import { textKarty } from './vyklad.js';
import { studijniZapis } from './zapisnik.js';
import { Postava } from '../entities/character.js';
import { spustKapitolu } from '../ui/uvod.js';

const TOPOLOGIE = ['Hvězda', 'Kruh', 'Sběrnice', 'Strom', 'Mesh'];
const hash = (s) => { let h = 0; for (const c of s) h = (h * 31 + c.charCodeAt(0)) | 0; return Math.abs(h); };
const VYPRAVECI = new Set(['ty', 'viktor', 'marta', 'sefova']);
// kdo z učiva je žena (podle něj se vybírá postava klienta); ostatní jsou muži
const ZENY = new Set('lektorka klara sona kapitan elektrarnik eliska metrolozka lenka nela vlasta mia bilkova stastna sklad knihovna inspektorka olga dana iva bara jitka hana iveta radka zdena mila tereza kamila jana zuzana alena'.split(' '));
const SENIORKY = new Set(['babicka', 'ruza', 'sousedka']);
const SENIORI = new Set(['dedek', 'jarda', 'benes', 'plechacek', 'profesor']);
function typKlienta(p) {
  if (/syn, 1[0-5] let/.test(p.role || '')) return 'kluk';
  if (SENIORKY.has(p.klic)) return 'seniorka';
  if (SENIORI.has(p.klic)) return 'senior';
  return ZENY.has(p.klic) ? 'zena' : 'muz';
}
// vzhled podle úvodního filmu: model a barvy (vlasy, vršek, spodek, doplněk)
const VZHLED = { 'Kapitán Rys': ['Muz04', [0x4a2f1e, 0xd2691e, 0x3b4252, 0x84cc16]] };
const maViktora = (m) => (m.rozhovor || []).some((r) => r.kdo === 'viktor');

export class Mise {
  constructor(G) {
    this.G = G;
    this.kapitoly = G.data.obsah.kapitoly;
    this.klienti = new Map();
    this.osoby = new Map();        // id mise -> postava klienta (vytvoří se jen jednou)
    this.pribeh = {};              // Viktor a Marta
    this.dialogFronta = null;
    this.t = 0;
    this.vykricnik = this.textura('!', '#ff9f1c');
    G.zdrojeBodu.push((vse) => this.body(vse));
    G.systemy.push(this);
    $('dialog-dal').onclick = () => this.dalsiReplika();
    $('dialog-preskoc').onclick = () => this.konecDialogu();
    addEventListener('keydown', (e) => { if (!$('dialog').hidden && ['KeyE', 'Space', 'Enter'].includes(e.code)) { e.preventDefault(); e.stopImmediatePropagation(); if (!e.repeat) this.dalsiReplika(); } });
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
      const hotovo = () => { this.stav(k).uvod = true; uloz(); pokracuj(); };
      const rozhovor = (repliky) => { this.privolejMartu(repliky); this.dialog(k, repliky, hotovo); };
      const film = this.G.filmy?.filmy[k.id];
      if (!film) return rozhovor(k.uvod || []);
      if (k.id === '06-zidenice' && this.G.videlUvod) return hotovo();      // právě ho viděl při načítání
      // film úvodní rozhovor nahrazuje; jen u Slatiny po něm zazní repliky, které ve filmu nejsou
      this.film(k.id, `Kapitola ${k.poradi} · ${k.nazev}`, () => {
        const zbytek = k.id === '01-slatina' ? (k.uvod || []).filter((r) => !film.hlas.includes(r.hlas)) : [];
        if (zbytek.length) rozhovor(zbytek); else hotovo();
      });
    } else if (nova) pokracuj();
    else this.ukol();
  }
  // filmový úvod kapitoly nebo finále: hra pod ním stojí, jde přeskočit
  film(id, nazev, konec) {
    const G = this.G;
    if (this.hrajeFilm) return;
    const zdroje = G.filmy.zdroje(id);
    this.hrajeFilm = true;
    G.zamkni(true); G.audio.ztichni(); G.audio.ctx?.suspend(); G.uvodBezi = true; G.bezKresleni = true;
    spustKapitolu({ id, nazev, zdroje, onKonec: () => {
      this.hrajeFilm = false; G.uvodBezi = false; G.bezKresleni = false; G.audio.ctx?.resume(); G.zamkni(false);
      setTimeout(() => { URL.revokeObjectURL(zdroje.film); URL.revokeObjectURL(zdroje.obrazek); }, 1500);
      konec();
    } });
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
    const kdo = r.kdo === 'ty' ? save.skin : r.kdo === 'sefova' ? 'marta' : r.kdo, obr = this.G.postavy.portretURL(kdo), portret = $('dialog-portret');
    portret.hidden = !obr;
    if (obr) portret.src = obr;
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
    this.pribeh.marta?.zrus();
    this.pribeh.martaTu = false;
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
      this.aktivni = m.id;
      klient?.postava?.hraj('Talk');
      // zadání zakázky řekne klient, pak jde rozhovor
      const rozhovor = m.rozhovor || [];
      const klientKdo = (rozhovor.find((r) => !['ty', 'viktor', 'marta', 'sefova'].includes(r.kdo)) || {}).kdo;
      const zadani = m.problem && klientKdo ? [{ kdo: klientKdo, text: m.problem, hlas: m.hlasProblem }] : [];
      await new Promise((res) => this.dialog(k, [...zadani, ...rozhovor], res));
      const ctx = { kapitola: k, mise: m, pouzite: new Set(), pravidlaHotova: false };
      for (const krok of m.kroky) {
        G.hrac.animuj(/měř|zkouš|ověř/i.test(krok.nazev) ? 'MeterHold' : /spočít|porovn|navrh|sepsat|nastav/i.test(krok.nazev) ? 'Tablet' : 'Repair', 1.5);
        const ok = await hrajKrok(G, { ...ctx, krok });
        ctx.pravidlaHotova ||= /^(vypnout|zamknout|zajistit)/i.test(krok.nazev);
        if (!ok) { G.hud.zprava('Misi jsi přerušil(a). Vrať se za klientem, až budeš chtít.', 4); return; }
        G.hud.zprava(`✓ ${krok.nazev}`, 3);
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
      const o = this.G.hud.okno('Mise splněna', { poZavreni: () => { this.G.audio.ztichni(); res(); } });
      if (typeof m.dokonceno === 'string') this.G.audio.hlas(m.hlasDokonceno, m.dokonceno);
      o.telo.append(
        html('p', m.dokonceno || 'Hotovo.'),
        el('p', { class: 'penize' }, `+ ${(m.odmena || 1000).toLocaleString('cs-CZ')} Kč`),
        el('b', {}, 'Do zápisníku:'), el('ul', {}, (m.poznamky || []).map((p) => html('li', p))),
        el('button', { class: 'hlavni', onclick: () => o.zavri() }, 'Pokračovat'));
    });
  }

  async konecKapitoly(k) {
    // po poslední misi v Brně-středu nahrazuje závěrečný rozhovor filmové finále
    if (k.id === '29-brno-stred' && this.G.filmy?.filmy.finale) await new Promise((res) => this.film('finale', 'Finále', res));
    else {
      this.privolejMartu(k.zaver);
      await new Promise((res) => this.dialog(k, k.zaver || [], res));
    }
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
    const jmeno = el('input', { type: 'text', value: save.jmeno || '', placeholder: 'tvoje jméno', onchange: (e) => { save.jmeno = e.target.value.slice(0, 60); uloz(); }, onkeydown: (e) => e.stopPropagation() });
    o.telo.append(el('div', { class: 'denik-hlava' },
      el('span', {}, `Splněno ${this.kapitoly.filter((k) => this.hotova(k)).length} z ${this.kapitoly.length} kapitol · odpovědi ${spravne}/${save.odpovedi.length}`),
      jmeno, el('button', { onclick: () => this.csv() }, 'Stáhnout výsledky (CSV)')));
    const M = G.data.obsah.minihry;
    const kPraci = [M.pravidla.karta, M.multimetr.karta, M.vodice.karta, M.soucastky.karta, ...Object.values(M.topologie).map((t) => t.karta)].filter((k) => save.karty[k.id]);
    if (kPraci.length) o.telo.append(el('details', { class: 'kapitola' }, el('summary', {}, el('b', {}, 'Výklad k práci'), el('span', {}, `karet: ${kPraci.length}`)), kPraci.map(textKarty)));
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
          this.hotova(k) && G.zapisnik ? studijniZapis(G, k) : el('p', { class: 'pozn' }, 'Celý studijní zápis (i jako PDF a Word) se tu objeví po dokončení kapitoly.'),
          el('div', { class: 'tlacitka vlevo' },
            el('button', { class: 'hlavni', onclick: () => { save.kapitola = k.id; uloz(); o.zavri(); const m = this.dalsiMise(k) || k.mise[0]; this.naviguj(m); this.ukol(); if (!this.stav(k).uvod) this.zacni(); } }, 'Vybrat a navigovat'),
            el('button', { onclick: () => { o.zavri(); const m = this.dalsiMise(k) || k.mise[0], p = this.misto(m); save.kapitola = k.id; G.presun(p.x, p.z, m.nazev, true); this.ukol(); } }, 'Přesunout se tam'),
            el('button', { onclick: () => { o.zavri(); zkouska(G, k, { nazev: `Procvičování: ${k.nazev}`, rezim: 'procvičování' }).then(() => uloz(true)); } }, 'Procvičit otázky'),
            el('button', { onclick: () => { o.zavri(); this.zkousej(k); } }, 'Zkouška')),
          (k.vyklad || []).some((c) => save.karty[c.id]) ? el('details', { class: 'vyklad' }, el('summary', {}, `Výklad od Marty (${k.vyklad.filter((c) => save.karty[c.id]).length} z ${k.vyklad.length})`), k.vyklad.filter((c) => save.karty[c.id]).map(textKarty)) : null,
          el('b', {}, 'Cíle'), el('ul', {}, (k.cile || []).map((c) => html('li', c))),
          el('b', {}, 'Mise'), el('ul', {}, k.mise.map((m) => el('li', {}, `${save.hotovo[m.id] ? '✓ ' : ''}${m.nazev} (${m.misto.ulice || m.misto.popis})`, save.hotovo[m.id] ? el('ul', {}, (m.poznamky || []).map((p) => html('li', p))) : null))));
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
  // zákazník má ve hře vypadat jako ve filmu (klienti.json od vlákna postav)
  vzhled(k, o) {
    if (!o) return null;
    const f = this.G.filmy?.klienti.find((x) => (x.kapitola === k.id || x.kapitola === '*') && x.klic === o.klic);
    return f ? [f.clovek, f.barvy.map((c) => parseInt(c, 16))] : VZHLED[o.jmeno];
  }
  postavKlienta(k, m) {
    let p = this.osoby.get(m.id);
    if (!p) {
      const mluvci = (m.rozhovor || []).find((r) => !VYPRAVECI.has(r.kdo));
      const o = mluvci && k.postavy.find((x) => x.klic === mluvci.kdo);
      const typ = o ? typKlienta(o) : /Paní/.test(m.klient) ? 'zena' : 'muz';
      const sem = hash(o ? o.jmeno + o.role : m.klient), v = this.vzhled(k, o);
      p = new Postava(v ? this.G.lide.konkretni(v[0], v[1], typ, sem) : this.G.lide.osoba(typ, sem), this.G.postavy.klipy);
      const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: this.vykricnik, depthTest: true }));
      s.scale.set(0.38, 0.38, 1);
      s.position.set(0, 2.25, 0);
      p.root.add(s);
      p.vykricnik = s;
      this.osoby.set(m.id, p);
    } else { p.ted = null; p.hraj('Idle', 0); }
    const q = this.misto(m), W = this.G.world;
    p.root.position.set(q.x, W.povrch(q.x, q.z, (W.teren(q.x, q.z) ?? 250) + 2.5), q.z);
    p.yaw = q.yaw;
    this.G.scene.add(p.root);
    this.klienti.set(m.id, { postava: p, x: q.x, z: q.z, yaw: q.yaw, viktor: maViktora(m) });
  }

  // Viktor a Marta: načtou se při prvním použití
  async postavaPribehu(id) {
    const P = this.pribeh;
    P[id + 'P'] ||= this.G.postavy.vytvor(id, true).then((p) => (P[id] = p));
    return P[id + 'P'];
  }
  // volné místo ve vzdálenosti d od bodu, nejdřív ve směru a
  volne(x, z, y, a, d) {
    const W = this.G.world;
    for (const o of [0, 0.7, -0.7, 1.5, -1.5, 2.4, -2.4, Math.PI]) {
      const px = x + Math.cos(a + o) * d, pz = z + Math.sin(a + o) * d;
      if (!W.kolize(px, pz, 0.3, y)) return { x: px, z: pz, y: W.povrch(px, pz, y + 1) };
    }
    return { x, z, y };
  }
  async privolejMartu(repliky) {
    const h = this.G.hrac;
    if (h.rezim !== 'pesky' || !(repliky || []).some((r) => r.kdo === 'marta')) return;
    this.pribeh.martaTu = true;
    const p = await this.postavaPribehu('marta');
    if (!this.pribeh.martaTu) return;                 // rozhovor mezitím skončil
    const q = this.volne(h.x, h.z, h.y, this.G.kamera.yaw + 0.45, 2);
    p.root.position.set(q.x, q.y, q.z);
    p.yaw = Math.atan2(h.z - q.z, h.x - q.x);
    p.ted = null;
    p.hraj('Idle', 0);
    this.G.scene.add(p.root);
  }
  // Viktor stojí vedle klienta nejbližší mise, ve které mluví
  viktor(dt) {
    let z = null, d = 60;
    const h = this.G.hrac;
    for (const q of this.klienti.values()) {
      const dq = Math.hypot(q.x - h.x, q.z - h.z);
      if (q.viktor && dq < d) { z = q; d = dq; }
    }
    const v = this.pribeh.viktor;
    if (!z) { v?.root.removeFromParent(); this.pribeh.u = null; return; }
    if (!v) { this.postavaPribehu('viktor'); return; }
    if (this.pribeh.u !== z) {
      const q = this.volne(z.x, z.z, z.postava.root.position.y, z.yaw + Math.PI / 2, 0.95);
      v.root.position.set(q.x, q.y, q.z);
      this.pribeh.u = z;
      v.ted = null;
      v.hraj('Idle', 0);
      this.G.scene.add(v.root);
    }
    const p = v.root.position;
    v.yaw = d < 4 ? Math.atan2(h.z - p.z, h.x - p.x) : z.yaw;
    v.hraj(this.mluvi === 'viktor' ? 'Talk' : 'Idle');
    v.update(dt);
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
      for (const [id, z] of this.klienti) if (!chci.has(id) && !this.probiha) { z.postava.zrus(); this.klienti.delete(id); }
      for (const [id, [q, m]] of chci) if (!this.klienti.has(id) && G.world.teren(m.misto.x, m.misto.z) !== null) this.postavKlienta(q, m);
    }
    for (const [id, z] of this.klienti) {
      const p = z.postava, sprite = p.vykricnik;
      const d = Math.hypot(z.x - h.x, z.z - h.z);
      p.root.visible = d < 150;
      if (!p.root.visible) continue;
      p.update(dt);
      const y = G.world.povrch(z.x, z.z, p.root.position.y + 1);
      p.root.position.y = y;
      sprite.position.y = 2.2 + Math.sin(G.cas.t * 3) * 0.06;
      sprite.visible = d > 3 && this.G.camera.position.distanceTo(p.root.position) > 4;
      if (!this.probiha) {
        if (d < 12 && d > 4) p.hraj('Wave');
        else if (d <= 4) { p.hraj('Idle'); p.yaw = Math.atan2(h.z - z.z, h.x - z.x); }
        else { p.hraj('Idle'); p.yaw = z.yaw; }
      } else if (this.dialogFronta && id === this.aktivni) p.hraj(VYPRAVECI.has(this.mluvi) ? 'Idle' : 'Talk');
      if (h.rezim === 'pesky' && d < 3.5 && !this.probiha) {
        const [q, m] = this.najdi(id);
        G.hud.nabidni(d, `Promluvit: ${m.klient}`, () => this.hraj(q, m));
      }
    }
    this.viktor(dt);
    if (this.pribeh.martaTu && this.pribeh.marta?.root.parent) {
      this.pribeh.marta.hraj(this.mluvi === 'marta' ? 'Talk' : 'Idle');
      this.pribeh.marta.update(dt);
    }
  }
  najdi(id) {
    for (const k of this.kapitoly) for (const m of k.mise) if (m.id === id) return [k, m];
    return [null, null];
  }
}
export { input, stisk };
