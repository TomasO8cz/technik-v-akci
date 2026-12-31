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
    this.akce2 = $('akce2');
    this.akce2.onclick = () => this.proved2();
  }
  // druhá nabídka (převzít řízení, dveře), klávesa T nebo O
  nabidni2(text, fn, klavesa = 't') { this.kandidat2 = { text, fn, klavesa }; }
  proved2() { if (this.nabidka2 && !input.zamceno) this.nabidka2.fn(); }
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
    const k2 = this.kandidat2;
    this.kandidat2 = null;
    this.nabidka2 = input.zamceno ? null : k2;
    const t2 = this.nabidka2 ? this.nabidka2.text : '';
    if (t2 !== this.textAkce2) {
      this.textAkce2 = t2;
      this.akce2.hidden = !t2;
      this.akce2.innerHTML = '';
      if (t2) this.akce2.append(el('kbd', {}, this.nabidka2.klavesa.toUpperCase()), ' ' + t2);
    }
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
    const rezim = G.hrac.rezim === 'mhd' ? (G.mhd.rizene ? 'ridim' : 'jedu') : G.hrac.rezim;
    if (rezim !== this.rezim) $('tl-dotyk').dataset.rezim = this.rezim = rezim;
    const h = G.cas.hodina;
    this.nastav('hodiny', `${String(Math.floor(h)).padStart(2, '0')}:${String(Math.floor((h % 1) * 60)).padStart(2, '0')}`);
    const u = G.mesto.ulice(G.hrac.x, G.hrac.z), c = G.mesto.ctvrt(G.hrac.x, G.hrac.z).replace('Brno-', '');
    this.nastav('misto', [u, c].filter(Boolean).join(' · '));
    const n = G.mhd?.rizene ? null : G.nav.popis();
    if (!G.mhd?.rizene) this.nastav('navi', n ? `${n.pokyn ? n.pokyn + ' · ' : ''}${n.delka > 950 ? (n.delka / 1000).toFixed(1).replace('.', ',') + ' km' : Math.round(n.delka / 10) * 10 + ' m'} · ${G.nav.cil.nazev}` : '');
    const hr = G.hrac;
    let rychl = null;
    if (hr.rezim === 'auto') rychl = Math.round(Math.abs(hr.vozidlo.fyz.v) * 3.6);
    else if (G.mhd?.rizene) rychl = Math.round(Math.abs(G.mhd.rizene.v) * 3.6);
    $('tacho').hidden = rychl === null;
    if (rychl !== null) {
      // povolená rychlost na silnici, po které se jede (šalina má koleje vlastní)
      const tram = G.mhd?.rizene?.typ === 'tram', lim = tram ? null : G.doprava.limit(hr.x, hr.z, hr.yaw);
      this.nastav('rychl', `${rychl} km/h`);
      this.nastav('limit', lim ? String(lim) : '');
      $('tacho').classList.toggle('pres', !!lim && rychl > lim + 3);
    }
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
      if (this.G.audio?.karta) this.G.audio.ztichni();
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
