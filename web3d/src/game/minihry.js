// Minihry pro kroky misí a zkoušení z otázek kapitoly.
import { el } from '../ui/hud.js';
import { kartyOtazky, nejdrivVyklad, rozbor, cisty } from './vyklad.js';

export const zamichej = (a) => { const b = a.slice(); for (let i = b.length - 1; i > 0; i--) { const j = (Math.random() * (i + 1)) | 0; [b[i], b[j]] = [b[j], b[i]]; } return b; };
export const html = (tag, t, cls) => el(tag, { class: cls, html: cisty(t) });

// vybere otázku ke kroku: nejdřív stejné téma, každou nejvýš jednou
export function vyberOtazku(kapitola, tema, filtr = () => true, pouzite = new Set()) {
  const vse = kapitola.otazky.filter((q) => !pouzite.has(q.id) && filtr(q));
  const stejne = vse.filter((q) => tema && q.tema === tema);
  const z = stejne.length ? stejne : vse;
  const q = z[(Math.random() * z.length) | 0];
  if (q) pouzite.add(q.id);
  return q;
}

// jedna otázka s možnostmi; před ní dosud neviděné karty, po odpovědi rozbor
export function otazka(G, telo, kapitola, q, poOdpovedi) {
  nejdrivVyklad(G, telo, kartyOtazky(kapitola, q), () => {
    telo.innerHTML = '';
    const moznosti = zamichej(q.moznosti.map((m, i) => ({ m, i, ok: i === q.spravna })));
    const vys = el('div', { class: 'vysvetleni', hidden: true });
    const tl = moznosti.map(({ m, i, ok }) => el('button', { class: 'moznost', onclick: function () {
      for (const b of tl) b.disabled = true;
      this.classList.add(ok ? 'dobre' : 'spatne');
      tl[moznosti.findIndex((x) => x.ok)].classList.add('dobre');
      G.audio.pip(ok ? 1040 : 220, ok ? 0.12 : 0.3, ok ? 'triangle' : 'sawtooth', 0.15);
      vys.hidden = false;
      vys.append(rozbor(G, kapitola, q, ok, i));
      poOdpovedi(ok, vys);
      if (!ok) vys.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    }, html: cisty(m) }));
    telo.append(html('p', q.text, 'otazka'), el('div', { class: 'moznosti' }, tl), vys);
  });
}

export function zaznam(G, kapitola, q, ok, rezim) {
  G.save.odpovedi.push([Date.now(), kapitola.id, q.id, ok ? 1 : 0, rezim]);
  if (G.save.odpovedi.length > 3000) G.save.odpovedi.splice(0, 500);
}

// ---------------------------------------------------------------- jednotlivé minihry
function mOtazka(G, o, ctx, hotovo) {
  const q = vyberOtazku(ctx.kapitola, ctx.krok.tema, () => true, ctx.pouzite);
  if (!q) return hotovo();
  otazka(G, o.telo, ctx.kapitola, q, (ok, vys) => {
    zaznam(G, ctx.kapitola, q, ok, 'mise');
    vys.append(el('button', { class: 'hlavni', onclick: () => (ok ? hotovo() : mOtazka(G, o, ctx, hotovo)) }, ok ? 'Pokračovat' : 'Zkusit jinou otázku'));
  });
}

function mVypocet(G, o, ctx, hotovo) {
  const q = vyberOtazku(ctx.kapitola, ctx.krok.tema, (x) => x.vypocet, ctx.pouzite);
  if (!q) return mOtazka(G, o, ctx, hotovo);
  const spravna = q.moznosti[q.spravna];
  const cislo = parseFloat(String(spravna).replace(/\s/g, '').replace(',', '.'));
  const jednotka = String(spravna).replace(/^[\s\d,.\-−+]+/, '').trim();
  if (!isFinite(cislo) || /[×x^]|10\^|:/.test(spravna)) return mOtazka(G, o, ctx, hotovo);
  let pokusy = 0;
  nejdrivVyklad(G, o.telo, kartyOtazky(ctx.kapitola, q), () => {
  o.telo.innerHTML = '';
  const vstup = el('input', { type: 'text', inputmode: 'decimal', autocomplete: 'off', placeholder: 'výsledek' });
  const odp = el('div', { class: 'vysvetleni', hidden: true });
  const zkontroluj = () => {
    const v = parseFloat(vstup.value.replace(/\s/g, '').replace(',', '.'));
    if (!isFinite(v)) return;
    const ok = Math.abs(v - cislo) <= Math.max(Math.abs(cislo) * 0.02, 0.005);
    pokusy++;
    if (pokusy === 1) zaznam(G, ctx.kapitola, q, ok, 'výpočet');
    G.audio.pip(ok ? 1040 : 220, 0.2, ok ? 'triangle' : 'sawtooth', 0.15);
    odp.hidden = false;
    odp.innerHTML = '';
    // když zadané číslo odpovídá některé typické chybě, řekne se rovnou která
    const i = ok ? -1 : q.moznosti.findIndex((m, j) => j !== q.spravna && Math.abs(v - parseFloat(String(m).replace(/\s/g, '').replace(',', '.'))) <= Math.max(Math.abs(v) * 0.02, 0.005));
    if (ok || pokusy >= 3) {
      odp.append(rozbor(G, ctx.kapitola, q, ok, i < 0 ? null : i), el('button', { class: 'hlavni', onclick: hotovo }, 'Pokračovat'));
      vstup.disabled = true;
    } else odp.append(html('p', `Zatím ne. Zbývá pokusů: ${3 - pokusy}. ${q.omyly?.[i] || 'Zkontroluj vzorec a převod jednotek.'}`));
  };
  vstup.onkeydown = (e) => { if (e.key === 'Enter') zkontroluj(); e.stopPropagation(); };
  o.telo.append(html('p', q.text, 'otazka'), el('div', { class: 'vypocet' }, vstup, el('b', {}, jednotka), el('button', { class: 'hlavni', onclick: zkontroluj }, 'Zkontrolovat')), odp);
  vstup.focus();
  });
}

const PRAVIDLA = ['Vypnout obvod', 'Zajistit proti opětovnému zapnutí', 'Ověřit beznapěťový stav', 'Uzemnit a zkratovat', 'Zakrýt nebo ohradit sousední živé části'];
function mPravidla(G, o, ctx, hotovo) {
  o.telo.innerHTML = '';
  let dalsi = 0;
  const seznam = el('ol', { class: 'poradi' });
  const info = el('p', { class: 'pozn' }, 'Klikej na pravidla v pořadí, v jakém se dělají.');
  const tl = zamichej(PRAVIDLA).map((t) => el('button', { class: 'moznost', onclick: function () {
    if (t === PRAVIDLA[dalsi]) {
      this.disabled = true; this.classList.add('dobre');
      seznam.append(el('li', {}, t)); dalsi++;
      G.audio.pip(700 + dalsi * 100, 0.1, 'triangle', 0.15);
      if (dalsi === PRAVIDLA.length) o.telo.append(el('button', { class: 'hlavni', onclick: hotovo }, 'Hotovo, je bezpečno'));
    } else {
      G.audio.pip(200, 0.3, 'sawtooth', 0.15);
      info.innerHTML = cisty(G.data.obsah.minihry.pravidla.chyby[t]);
    }
  } }, t));
  o.telo.append(el('p', { class: 'otazka' }, 'Pět základních pravidel pro práci bez napětí'), info, el('div', { class: 'moznosti' }, tl), seznam);
}

const PREPINAC = ['OFF', 'V~', 'V⎓', 'A⎓', 'Ω', '))) '];
function mMultimetr(G, o, ctx, hotovo) {
  const n = ctx.krok.nazev.toLowerCase();
  let co, spravne, hodnota, bez = false;
  if (/odpor|ohm|žárovk|topidl|vinutí|pojistk/.test(n)) { co = 'odpor'; spravne = ['Ω']; hodnota = `${(20 + Math.random() * 30).toFixed(1).replace('.', ',')} Ω`; bez = true; }
  else if (/přerušen|kontinuit|spoj|propojen/.test(n)) { co = 'celistvost vodiče'; spravne = ['))) ', 'Ω']; hodnota = 'pípá, vodič je celý'; bez = true; }
  else if (/proud/.test(n)) { co = 'stejnosměrný proud'; spravne = ['A⎓']; hodnota = `${(0.2 + Math.random() * 1.5).toFixed(2).replace('.', ',')} A`; }
  else if (/bateri|článk|akumul|12 v|panel|stejnosměr|zdroj|usb|logic/.test(n)) { co = 'stejnosměrné napětí'; spravne = ['V⎓']; hodnota = `${(12.1 + Math.random() * 0.8).toFixed(1).replace('.', ',')} V`; }
  else { co = 'síťové napětí v zásuvce (230 V)'; spravne = ['V~']; hodnota = `${228 + ((Math.random() * 6) | 0)} V`; }
  o.telo.innerHTML = '';
  let poloha = 'OFF', vypnuto = false;
  const displej = el('div', { class: 'displej' }, '----');
  const info = el('p', { class: 'pozn' }, `Měříš: ${co}.`);
  const tl = PREPINAC.map((p) => el('button', { class: 'poloha', onclick: function () { poloha = p; for (const b of tl) b.classList.toggle('vybrana', b === this); displej.textContent = p === 'OFF' ? '' : '0.00'; G.audio.pip(500, 0.04); } }, p.trim()));
  const napeti = bez ? el('label', { class: 'zaskrt' }, el('input', { type: 'checkbox', onchange: (e) => { vypnuto = e.target.checked; } }), ' Obvod je vypnutý a ověřený bez napětí') : null;
  const mer = el('button', { class: 'hlavni', onclick: () => {
    const chyby = G.data.obsah.minihry.multimetr.chyby;
    if (!spravne.includes(poloha)) { G.audio.pip(200, 0.3, 'sawtooth'); info.innerHTML = cisty(chyby[poloha === 'OFF' ? 'OFF' : co.replace(/ v zásuvce.*/, '')]); return; }
    if (bez && !vypnuto) { G.audio.pip(160, 0.6, 'square', 0.2); info.innerHTML = cisty(chyby['obvod pod napětím']); return; }
    displej.textContent = hodnota;
    G.audio.pip(1040, 0.15, 'triangle');
    mer.replaceWith(el('button', { class: 'hlavni', onclick: hotovo }, 'Zapsat hodnotu a pokračovat'));
  } }, 'Přiložit hroty a změřit');
  o.telo.append(el('p', { class: 'otazka' }, ctx.krok.nazev), el('div', { class: 'multimetr' }, displej, el('div', { class: 'prepinac' }, tl)), info, napeti || '', mer);
}

function mVodice(G, o, ctx, hotovo) {
  o.telo.innerHTML = '';
  const vodice = [['L', 'fázový', 'hneda'], ['N', 'nulový', 'modra'], ['PE', 'ochranný', 'zz']];
  let vybrany = null, hotove = 0;
  const info = el('p', { class: 'pozn' }, 'Vyber vodič podle barvy a pak svorku, kam patří.');
  const levy = el('div', { class: 'sloupec' }, zamichej(vodice).map(([s, n, c]) => el('button', { class: `vodic ${c}`, 'data-s': s, onclick: function () { if (this.disabled) return; vybrany = this; for (const b of this.parentNode.children) b.classList.toggle('vybrana', b === this); } }, el('span', {}, `${n} vodič`))));
  const pravy = el('div', { class: 'sloupec' }, zamichej(vodice).map(([s]) => el('button', { class: 'svorka', onclick: function () {
    if (!vybrany) { info.textContent = 'Nejdřív vyber vodič.'; return; }
    if (vybrany.dataset.s !== s) { G.audio.pip(200, 0.3, 'sawtooth'); info.innerHTML = cisty(G.data.obsah.minihry.vodice.chyby[vybrany.dataset.s]); return; }
    vybrany.disabled = true; vybrany.classList.remove('vybrana'); this.disabled = true; this.classList.add('dobre');
    this.textContent = `${s} ✓`; vybrany = null; hotove++;
    G.audio.pip(600 + hotove * 150, 0.1, 'triangle');
    if (hotove === 3) o.telo.append(el('button', { class: 'hlavni', onclick: hotovo }, 'Utaženo, pokračovat'));
  } }, s === 'PE' ? 'PE ⏚' : s)));
  o.telo.append(el('p', { class: 'otazka' }, ctx.krok.nazev), info, el('div', { class: 'svorkovnice' }, levy, pravy));
}

const DILY = { disk: ['💽', 'SSD disk'], sitovka: ['📶', 'Síťová karta'], ram: ['🧠', 'Paměť RAM'], ventilator: ['🌀', 'Ventilátor chladiče'], zdroj: ['🔌', 'Počítačový zdroj'], mb: ['🟩', 'Základní deska'], kabel: ['🔗', 'Patch kabel'], switch: ['🔀', 'Switch'] };
const MISTA = { disk: 'pozice pro disk', sitovka: 'slot PCIe', ram: 'slot DIMM', ventilator: 'patice chladiče', zdroj: 'prostor pro zdroj', mb: 'distanční sloupky skříně', kabel: 'port RJ45', switch: 'police v racku' };
function mKomponenta(G, o, ctx, hotovo) {
  const s = ctx.krok.soucastka;
  o.telo.innerHTML = '';
  const info = el('p', { class: 'pozn' }, 'Vyber správný díl.');
  const dily = zamichej([s, ...zamichej(Object.keys(DILY).filter((k) => k !== s)).slice(0, 3)]);
  const krok2 = () => {
    info.textContent = `${DILY[s][1]} v ruce. Kam ho dáš?`;
    const mista = zamichej([s, ...zamichej(Object.keys(MISTA).filter((k) => k !== s)).slice(0, 3)]);
    volby.innerHTML = '';
    volby.append(...mista.map((m) => el('button', { class: 'moznost', onclick: function () {
      if (m !== s) { this.classList.add('spatne'); this.disabled = true; G.audio.pip(200, 0.3, 'sawtooth'); info.innerHTML = cisty(G.data.obsah.minihry.soucastky.chyby[s]); return; }
      this.classList.add('dobre'); G.audio.pip(1040, 0.15, 'triangle');
      for (const b of volby.children) b.disabled = true;
      o.telo.append(el('button', { class: 'hlavni', onclick: hotovo }, 'Namontováno, pokračovat'));
    } }, MISTA[m])));
  };
  const volby = el('div', { class: 'moznosti dily' }, dily.map((d) => el('button', { class: 'moznost', onclick: function () {
    if (d !== s) { this.classList.add('spatne'); this.disabled = true; G.audio.pip(200, 0.3, 'sawtooth'); info.innerHTML = `Tohle teď nepotřebuješ. ${cisty(G.data.obsah.minihry.soucastky.chyby[d])}`; return; }
    G.audio.pip(880, 0.1, 'triangle'); krok2();
  } }, el('span', { class: 'ikona' }, DILY[d][0]), DILY[d][1])));
  o.telo.append(el('p', { class: 'otazka' }, ctx.krok.nazev), info, volby);
}

// kreslení topologie: spoj uzly tak, aby vznikla zadaná síť
const TOPO = {
  'Hvězda': { popis: 'Hvězda: každý počítač vede kabelem do switche uprostřed.', uzly: 'S', ok: (e, n) => e.length === n && e.every(([a, b]) => a === 0 || b === 0) },
  'Kruh': { popis: 'Kruh: každý počítač má právě dva sousedy a všechny tvoří jednu smyčku.', ok: (e, n) => e.length === n && stupne(e, n).every((d) => d === 2) && souvisle(e, n) },
  'Sběrnice': { popis: 'Sběrnice: počítače v řadě na jednom vedení, krajní jsou zakončené.', ok: (e, n) => e.length === n - 1 && stupne(e, n).filter((d) => d === 1).length === 2 && stupne(e, n).every((d) => d <= 2) && souvisle(e, n) },
  'Strom': { popis: 'Strom: hlavní switch nahoře, pod ním dva switche a pod každým dva počítače.', strom: true, ok: (e, n) => e.length === 6 && [[0, 1], [0, 2], [1, 3], [1, 4], [2, 5], [2, 6]].every(([a, b]) => e.some(([x, y]) => (x === a && y === b) || (x === b && y === a))) },
  'Mesh': { popis: 'Úplný mesh: každý uzel je spojený přímo s každým.', ok: (e, n) => e.length === (n * (n - 1)) / 2 },
};
const stupne = (e, n) => { const d = new Array(n).fill(0); for (const [a, b] of e) { d[a]++; d[b]++; } return d; };
function souvisle(e, n) { const v = new Set([0]); let z = true; while (z) { z = false; for (const [a, b] of e) if (v.has(a) !== v.has(b)) { v.add(a); v.add(b); z = true; } } return v.size === n; }

export function mTopologie(G, o, typ, hotovo) {
  const T = G.data.obsah.minihry.topologie, tvar = T[typ] ? typ : 'Hvězda';
  nejdrivVyklad(G, o.telo, [T[tvar].karta], () => kresleni(G, o, tvar, T[tvar].chyba, hotovo), { konec: 'Rozumím, jdu zapojovat' });
}
function kresleni(G, o, typ, chyba, hotovo) {
  const t = TOPO[typ];
  const n = t.strom ? 7 : typ === 'Mesh' ? 4 : typ === 'Hvězda' ? 6 : 5;
  const body = t.strom
    ? [[200, 40], [100, 130], [300, 130], [50, 240], [150, 240], [250, 240], [350, 240]]
    : Array.from({ length: n }, (_, i) => (t.uzly === 'S' && i === 0 ? [200, 140] : (() => { const k = t.uzly === 'S' ? i - 1 : i, m = t.uzly === 'S' ? n - 1 : n; const a = (k / m) * Math.PI * 2 - Math.PI / 2; return [200 + Math.cos(a) * 140, 140 + Math.sin(a) * 110]; })()));
  const jeSwitch = (i) => (t.uzly === 'S' && i === 0) || (t.strom && i < 3);
  o.telo.innerHTML = '';
  let hrany = [], vybrany = null;
  const NS = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(NS, 'svg');
  svg.setAttribute('viewBox', '0 0 400 280'); svg.setAttribute('class', 'topologie');
  const info = el('p', { class: 'pozn' }, 'Klikni na dva uzly a spojíš je kabelem. Kliknutím na kabel ho odstraníš.');
  const kresli = () => {
    svg.innerHTML = '';
    hrany.forEach(([a, b], i) => {
      const l = document.createElementNS(NS, 'line');
      l.setAttribute('x1', body[a][0]); l.setAttribute('y1', body[a][1]); l.setAttribute('x2', body[b][0]); l.setAttribute('y2', body[b][1]);
      l.onclick = () => { hrany.splice(i, 1); kresli(); };
      svg.append(l);
    });
    body.forEach(([x, y], i) => {
      const g = document.createElementNS(NS, 'g');
      const c = document.createElementNS(NS, 'circle');
      c.setAttribute('cx', x); c.setAttribute('cy', y); c.setAttribute('r', 22);
      if (vybrany === i) c.setAttribute('class', 'vybrany');
      const tx = document.createElementNS(NS, 'text');
      tx.setAttribute('x', x); tx.setAttribute('y', y + 7); tx.textContent = jeSwitch(i) ? '🔀' : '🖥️';
      g.append(c, tx);
      g.onclick = () => {
        if (vybrany === null) vybrany = i;
        else if (vybrany === i) vybrany = null;
        else { if (!hrany.some(([a, b]) => (a === i && b === vybrany) || (b === i && a === vybrany))) hrany.push([vybrany, i]); vybrany = null; G.audio.pip(600, 0.05); }
        kresli();
      };
      svg.append(g);
    });
  };
  kresli();
  o.telo.append(el('p', { class: 'otazka' }, t.popis), info, svg, el('div', { class: 'tlacitka' },
    el('button', { onclick: () => { hrany = []; vybrany = null; kresli(); } }, 'Smazat kabely'),
    el('button', { class: 'hlavni', onclick: () => {
      if (t.ok(hrany, n)) {
        G.audio.pip(1040, 0.2, 'triangle');
        o.telo.innerHTML = '';
        o.telo.append(html('p', `<b>Síť běží.</b> Zapojil(a) jsi topologii ${typ.toLowerCase()}.`), el('button', { class: 'hlavni', onclick: hotovo }, 'Pokračovat'));
      } else { G.audio.pip(200, 0.3, 'sawtooth'); info.innerHTML = cisty(chyba); }
    } }, 'Otestovat síť')));
}

function vyberHru(ctx) {
  const n = ctx.krok.nazev, l = n.toLowerCase();
  if (ctx.krok.soucastka) return mKomponenta;
  if (/^(spočítat|vypočítat|sečíst|přepočítat|dopočítat)/.test(l)) return mVypocet;
  if (/^(vypnout|zamknout|zajistit)/.test(l) && !ctx.pravidlaHotova) { ctx.pravidlaHotova = true; return mPravidla; }
  if (/^(změřit|proměřit|měřit)/.test(l) || (/^(ověřit|vyzkoušet|zkontrolovat)/.test(l) && /napětí|odpor|proud|přerušen|pojistk/.test(l))) return mMultimetr;
  if (/^(zapojit|připojit|přepojit|vyměnit|osadit|namontovat)/.test(l) && /zásuvk|svítidl|spotřebič|vypínač|jistič|chránič|rozvaděč|přívod|svork|motor|ohřívač|zvonek/.test(l)) return mVodice;
  return mOtazka;
}

// spustí minihru kroku; Promise<true> po splnění, false když hráč zavře
export function hrajKrok(G, ctx) {
  return new Promise((res) => {
    let ok = false;
    const o = G.hud.okno(ctx.krok.nazev, { poZavreni: () => { G.audio.ztichni(); res(ok); } });
    // k čemu krok je, řekne technik nahlas
    if (ctx.krok.hlaska) o.telo.before(el('p', { class: 'pozn hlaska' }, ctx.krok.hlaska));
    const hra = vyberHru(ctx), M = G.data.obsah.minihry;
    const karta = hra === mPravidla ? M.pravidla.karta : hra === mMultimetr ? M.multimetr.karta : hra === mVodice ? M.vodice.karta : hra === mKomponenta ? M.soucastky.karta : null;
    G.audio.hlas(ctx.krok.hlas, `${ctx.krok.nazev}. ${ctx.krok.hlaska || ''}`);
    nejdrivVyklad(G, o.telo, karta ? [karta] : [], () => hra(G, o, ctx, () => { ok = true; o.zavri(); }), { konec: 'Rozumím, jdu na to' });
  });
}

// zkouška: n otázek, nutných 70 %
export function zkouska(G, kapitola, { pocet = 10, nazev = 'Závěrečná zkouška', rezim = 'zkouška' } = {}) {
  return new Promise((res) => {
    const otazky = zamichej(kapitola.otazky).slice(0, pocet);
    let i = 0, body = 0, vysledek = null;
    const o = G.hud.okno(nazev, { siroke: true, poZavreni: () => res(vysledek) });
    const dalsi = () => {
      if (i >= otazky.length) {
        const ok = body >= Math.ceil(otazky.length * 0.7);
        vysledek = { body, z: otazky.length, ok };
        G.stat?.zkouska(kapitola.id, vysledek, rezim);
        o.telo.innerHTML = '';
        o.telo.append(html('p', `<b>${body} z ${otazky.length}</b> správně. ${ok ? 'Prošel jsi, výborně!' : 'Na splnění je potřeba 70 %. Projdi si poznámky v zápisníku a zkus to znovu.'}`, 'otazka'),
          el('button', { class: 'hlavni', onclick: () => o.zavri() }, ok ? 'Pokračovat' : 'Zavřít'));
        G.audio.pip(ok ? 1320 : 260, 0.4, 'triangle');
        return;
      }
      const q = otazky[i++];
      otazka(G, o.telo, kapitola, q, (ok, vys) => {
        zaznam(G, kapitola, q, ok, rezim);
        if (ok) body++;
        vys.append(el('button', { class: 'hlavni', onclick: dalsi }, i >= otazky.length ? 'Vyhodnotit' : 'Další otázka'));
      });
      o.telo.prepend(el('p', { class: 'pozn' }, `Otázka ${i} z ${otazky.length}`));
    };
    const karty = (kapitola.vyklad || []).filter((k) => otazky.some((q) => q.vyklad?.includes(k.id)));
    nejdrivVyklad(G, o.telo, karty, dalsi, { konec: 'Rozumím, začít' });
  });
}
