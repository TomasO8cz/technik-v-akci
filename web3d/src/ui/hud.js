// Údaje přes obraz: úkol, peníze, hodiny, místo, nabídka akce, tachometr, zprávy a okna.
import { input } from '../core/input.js';

export const $ = (id) => document.getElementById(id);
export function el(tag, attrs = {}, ...deti) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === 'class') e.className = v;
    else if (k === 'html') e.innerHTML = v;
    else if (k.startsWith('on')) e[k] = v;
    else if (v !== null && v !== undefined && v !== false) e.setAttribute(k, v === true ? '' : v);
  }
  e.append(...deti.flat().filter((d) => d !== null && d !== undefined && d !== false));
  return e;
}

export class Hud {
  constructor(G) {
    this.G = G;
    this.zpravy = $('zpravy');
    this.akce = $('akce');
    this.nabidka = null;
    this.t = 0;
    this.akce.onclick = () => this.proved();
  }
  zprava(text, s = 3) {
    for (const z of this.zpravy.children) if (z.textContent === text) return;
    const d = el('div', {}, text);
    this.zpravy.append(d);
    while (this.zpravy.children.length > 3) this.zpravy.firstChild.remove();
    setTimeout(() => d.remove(), s * 1000);
  }
  // během snímku se sbírají možné akce; vyhraje nejbližší
  nabidni(vzdalenost, text, fn) {
    if (!this.kandidat || vzdalenost < this.kandidat.d) this.kandidat = { d: vzdalenost, text, fn };
  }
  proved() { if (this.nabidka && !input.zamceno) this.nabidka.fn(); }
  konecSnimku() {
    const k = this.kandidat;
    this.kandidat = null;
    this.nabidka = input.zamceno ? null : k;
    const t = this.nabidka ? this.nabidka.text : '';
    if (t !== this.textAkce) {
      this.textAkce = t;
      this.akce.hidden = !t;
      this.akce.innerHTML = '';
      if (t) this.akce.append(el('kbd', {}, 'E'), ' ' + t);
    }
  }
  nastav(id, text) {
    const e = $(id);
    if (e.textContent !== text) e.textContent = text;
    e.hidden = !text;
  }
  update(dt) {
    const G = this.G;
    this.t += dt;
    if (this.t < 0.2) return;
    this.t = 0;
    this.nastav('penize', `${G.save.penize.toLocaleString('cs-CZ')} Kč`);
    const h = G.cas.hodina;
    this.nastav('hodiny', `${String(Math.floor(h)).padStart(2, '0')}:${String(Math.floor((h % 1) * 60)).padStart(2, '0')}`);
    const u = G.mesto.ulice(G.hrac.x, G.hrac.z), c = G.mesto.ctvrt(G.hrac.x, G.hrac.z).replace('Brno-', '');
    this.nastav('misto', [u, c].filter(Boolean).join(' · '));
    const n = G.nav.popis();
    this.nastav('navi', n ? `${n.pokyn ? n.pokyn + ' · ' : ''}${n.delka > 950 ? (n.delka / 1000).toFixed(1).replace('.', ',') + ' km' : Math.round(n.delka / 10) * 10 + ' m'} · ${G.nav.cil.nazev}` : '');
    const hr = G.hrac;
    let rychl = null;
    if (hr.rezim === 'auto') rychl = Math.round(Math.abs(hr.vozidlo.fyz.v) * 3.6);
    else if (G.mhd?.rizene) rychl = Math.round(Math.abs(G.mhd.rizene.v) * 3.6);
    this.nastav('tacho', rychl === null ? '' : `${rychl} km/h`);
  }
  // modální okno; vrací {telo, zavri}
  okno(titulek, { siroke = false, zavritelne = true, poZavreni } = {}) {
    const obal = $('okno');
    obal.innerHTML = '';
    const telo = el('div', { class: 'telo' });
    const zavri = () => {
      if (obal.hidden) return;
      obal.hidden = true;
      obal.innerHTML = '';
      this.aktualniOkno = null;
      this.G.zamkni(false);
      poZavreni?.();
    };
    const panel = el('div', { class: siroke ? 'panel siroky' : 'panel' },
      el('header', {}, el('h2', {}, titulek), zavritelne ? el('button', { class: 'x', title: 'Zavřít', onclick: zavri }, '✕') : null), telo);
    obal.append(panel);
    obal.hidden = false;
    this.aktualniOkno = { zavri, zavritelne };
    this.G.zamkni(true);
    return { telo, zavri, panel };
  }
}
