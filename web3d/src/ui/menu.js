// Úvodní obrazovka, nabídka, obchod se skiny, nastavení, ovládání, zdroje.
import { spustUvod } from './uvod.js';
import { $, el } from './hud.js';
import { save, uloz, smaz } from '../core/save.js';

const ZDROJE = [
  ['Domy, terén, stromy, městské části', 'Statutární město Brno, data.brno.cz (CC BY 4.0, upraveno)'],
  ['Ulice, chodníky, koleje, obchody, parkoviště', '© přispěvatelé OpenStreetMap (ODbL, upraveno)'],
  ['Intenzity dopravy', 'BKOM, data.brno.cz (CC BY 4.0)'],
  ['Zastávky a jejich vybavení', '© přispěvatelé OpenStreetMap (ODbL); KORDIS JMK (CC BY 4.0); data.brno.cz (CC BY 4.0); ČÚZK (CC BY 4.0, kontrola)'],
  ['Pruhy a semafory', '© přispěvatelé OpenStreetMap (ODbL); fáze semaforů jsou odhad'],
  ['Zastoupení modelů aut', 'Ministerstvo dopravy ČR, registr silničních vozidel'],
  ['Jízdní řády a linky', 'KORDIS JMK, GTFS (CC BY 4.0, upraveno); data.brno.cz (CC BY-SA 4.0)'],
  ['Postavy a animace', 'MakeHuman (CC0), Quaternius Universal Animation Library (CC0), vlastní'],
  ['Vozy DPMB a auta', 'vlastní modely podle skutečných, bez log'],
  ['Zvuky', 'vlastní syntéza, OpenGameArt (CC0), USC Optical Sound Effects (CC0), radio aporee (Public Domain Mark)'],
  ['Dabing postav a výkladu', 'umělé hlasy: ElevenLabs, část karet výkladu Supertonic 3'],
  ['Filmové scény a hlasy', 'vytvořila umělá inteligence (Higgsfield, ElevenLabs, Supertonic)'],
  ['Hlášení zastávek', 'syntetický hlas Piper cs_CZ jirka (CC0; model z Hi-Fi TTS, CC BY 4.0)'],
  ['Knihovny', 'three.js (MIT), earcut (ISC), meshoptimizer (MIT)'],
];

const OVLADANI = [
  ['W A S D / šipky', 'chůze a řízení'],
  ['Shift', 'běh'], ['mezerník', 'skok, ruční brzda'],
  ['táhnutí myší', 'rozhlížení'], ['kolečko', 'přiblížení kamery'], ['V', 'pohled z očí / od volantu'],
  ['E', 'nastoupit, vystoupit, mluvit, použít'], ['M', 'velká mapa (klikni na místo a dej si navigaci)'],
  ['H', 'klakson, zvonek'], ['Q / R', 'výhybka vlevo / vpravo (šalina)'], ['O', 'dveře vozu MHD'],
  ['T', 'převzít řízení šaliny, trolejbusu nebo autobusu (když stojí)'],
  ['J', 'zápisník s misemi'], ['Esc / Tab', 'nabídka'],
];

export class Menu {
  constructor(G) {
    this.G = G;
    $('b-menu').onclick = () => { if (!G.zamceno) this.hlavni(); };
    $('b-mapa').onclick = () => G.otevriMapu();
    $('b-denik').onclick = () => { if (!G.zamceno) G.mise?.denik(); };
    $('minimapa').onclick = () => G.otevriMapu();
  }

  uvodni() {
    const G = this.G;
    const box = $('uvod');
    box.hidden = false;
    G.zamkni(true);
    const pokracovani = !!save.poloha;
    const hrat = (novaPoloha) => {
      box.hidden = true;
      G.zamkni(false);
      G.audio.spust();
      $('hud').hidden = false;
      G.spustHru(novaPoloha);
    };
    const postavy = ['technik', 'technicka'].map((id) => {
      const img = el('img', { src: G.postavy.nahledURL(id), alt: G.postavy.info(id).nazev });
      const b = el('button', { class: 'postava' + (save.skin === id ? ' vybrana' : ''), onclick: async () => {
        save.skin = id; uloz();
        for (const x of b.parentNode.children) x.classList.toggle('vybrana', x === b);
        await G.hrac.skin(id);
      } }, img, el('span', {}, G.postavy.info(id).nazev));
      return b;
    });
    box.innerHTML = '';
    box.append(el('div', { class: 'panel uvodni' },
      el('h1', {}, 'Technik v akci'),
      el('p', { class: 'pod' }, 'Elektrotechnika v ulicích celého Brna · 29 kapitol · MHD podle jízdního řádu'),
      el('div', { class: 'postavy' }, postavy),
      el('div', { class: 'tlacitka' },
        el('button', { class: 'hlavni', onclick: () => hrat(!pokracovani) }, pokracovani ? 'Pokračovat' : 'Hrát'),
        el('button', { onclick: () => this.ovladani() }, 'Ovládání'),
        el('button', { onclick: () => this.prehratUvod() }, 'Úvodní scéna'),
        el('button', { onclick: () => this.oHre() }, 'O hře a zdroje'),
        pokracovani ? el('button', { onclick: () => this.novaHra() }, 'Nová hra') : null),
      el('p', { class: 'pozn' }, 'Učivo před výukou zkontroluje učitel. Neoficiální vzdělávací hra, nesouvisí s DPMB ani městem Brnem.')));
  }

  hlavni() {
    const G = this.G;
    const o = G.hud.okno('Nabídka');
    const tl = (t, f) => el('button', { onclick: () => { o.zavri(); f(); } }, t);
    o.telo.append(el('div', { class: 'sloupec' },
      tl('Pokračovat ve hře', () => {}),
      tl('Mapa', () => G.otevriMapu()),
      tl('Zápisník a mise', () => G.mise?.denik()),
      tl('Obchod se skiny', () => this.obchod()),
      tl('Nastavení', () => this.nastaveni()),
      tl('Ovládání', () => this.ovladani()),
      tl('Úvodní scéna', () => this.prehratUvod()),
      tl('O hře a zdroje', () => this.oHre()),
      tl('Vrátit se k dodávce', () => { if (G.hrac.rezim === 'pesky') { G.dodavkaK(G.hrac.x, G.hrac.z); G.hud.zprava('Dodávka stojí u nejbližší silnice.', 3); } })));
  }

  prehratUvod() {
    const G = this.G;
    if (!G.film || G.uvodBezi) return;
    G.uvodBezi = true;
    G.audio.ctx?.suspend();
    G.zamkni(true);
    const u = spustUvod({ zdroje: G.film, vzdy: true, hratText: 'Zavřít', onKonec: () => { G.uvodBezi = false; G.audio.ctx?.resume(); G.zamkni(false); } });
    u.nacteno();
  }

  obchod() {
    const G = this.G;
    const o = G.hud.okno('Obchod se skiny', { siroke: true });
    const kresli = () => {
      o.telo.innerHTML = '';
      o.telo.append(el('p', { class: 'penize' }, `Máš ${save.penize.toLocaleString('cs-CZ')} Kč. Peníze vyděláš za mise a jízdy.`));
      const mriz = el('div', { class: 'skiny' });
      for (const p of G.postavy.katalog()) {
        const mam = save.skiny.includes(p.id), na = save.skin === p.id;
        mriz.append(el('div', { class: `skin ${p.vzacnost}${na ? ' vybrana' : ''}` },
          el('img', { src: G.postavy.nahledURL(p.id), alt: p.nazev, loading: 'lazy' }),
          el('b', {}, p.nazev), el('small', {}, p.popis),
          el('button', { disabled: na || (!mam && save.penize < p.cena), onclick: async () => {
            if (!mam) { save.penize -= p.cena; save.skiny.push(p.id); G.audio.pip(1320, 0.15, 'triangle'); }
            save.skin = p.id; uloz(true);
            if (G.hrac.rezim === 'pesky') await G.hrac.skin(p.id);
            kresli();
          } }, na ? 'Na sobě' : mam ? 'Obléct' : `Koupit za ${p.cena.toLocaleString('cs-CZ')} Kč`)));
      }
      o.telo.append(mriz);
    };
    kresli();
  }

  nastaveni() {
    const G = this.G, n = save.nast;
    const o = G.hud.okno('Nastavení');
    const vyber = (popis, klic, moznosti, pak) => {
      const s = el('select', { onchange: () => { n[klic] = isNaN(+s.value) ? s.value : +s.value; uloz(); pak?.(); } },
        moznosti.map(([v, t]) => el('option', { value: v, selected: String(n[klic]) === String(v) }, t)));
      return el('label', {}, popis, s);
    };
    const posuv = (popis, klic, min, max, pak) => {
      const s = el('input', { type: 'range', min, max, step: 0.05, value: n[klic], oninput: () => { n[klic] = +s.value; uloz(); pak?.(); } });
      return el('label', {}, popis, s);
    };
    o.telo.append(el('div', { class: 'nastaveni' },
      vyber('Grafika', 'kvalita', [[0, 'úsporná'], [1, 'střední'], [2, 'vysoká']], () => G.velikost()),
      posuv('Hlasitost', 'hlasitost', 0, 1, () => G.audio.hlasitost()),
      vyber('Dabing a hlášení', 'hlasy', [[1, 'zapnuto'], [0, 'vypnuto']]),
      vyber('Denní doba', 'cas', [['den', 'den'], ['vecer', 'podvečer'], ['noc', 'noc'], ['skutecny', 'podle skutečných hodin']]),
      vyber('Sníh', 'snih', [[1, 'sněží'], [0, 'nesněží']]),
      vyber('Lidé na ulicích', 'lide', [[0, 'málo'], [1, 'hodně'], [2, 'co nejvíc']]),
      vyber('Auta v provozu', 'doprava', [[0, 'žádná'], [1, 'běžný provoz'], [2, 'hustý provoz']]),
      posuv('Citlivost myši', 'citlivost', 0.3, 2.5),
      el('button', { onclick: () => this.novaHra() }, 'Smazat postup a začít znovu')));
  }

  ovladani() {
    const o = this.G.hud.okno('Ovládání');
    o.telo.append(el('table', {}, OVLADANI.map(([a, b]) => el('tr', {}, el('td', {}, el('kbd', {}, a)), el('td', {}, b)))),
      el('p', {}, 'Na telefonu a tabletu: levý joystick chodí a řídí, tlačítka vpravo, rozhlížíš se tažením po obrazovce.'));
  }

  oHre() {
    const o = this.G.hud.okno('O hře a zdroje', { siroke: true });
    o.telo.append(
      el('p', {}, 'Technik v akci: 3D hra o elektrotechnice v Brně. Mapa je z otevřených dat, domy stojí tam, kde opravdu stojí. Šaliny, trolejbusy a autobusy jezdí podle jízdního řádu.'),
      el('p', { class: 'pozn' }, 'Učivo před výukou zkontroluje učitel. Neoficiální hra, nesouvisí s DPMB ani městem Brnem, proto na vozech nejsou loga.'),
      el('table', {}, ZDROJE.map(([a, b]) => el('tr', {}, el('td', {}, a), el('td', {}, b)))),
      el('p', {}, 'Data Googlu se nepoužívají.'));
  }

  novaHra() {
    const o = this.G.hud.okno('Nová hra');
    o.telo.append(el('p', {}, 'Opravdu smazat postup, peníze i koupené skiny? Nejde to vrátit.'),
      el('div', { class: 'tlacitka' }, el('button', { class: 'hlavni', onclick: () => smaz() }, 'Smazat'), el('button', { onclick: () => o.zavri() }, 'Ne, zpět')));
  }
}
