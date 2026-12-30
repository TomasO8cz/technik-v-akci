// Obrazovka „Statistiky a úspěchy“ a oznámení o odemčení.
import { el, $ } from './hud.js';
import { save } from '../core/save.js';
import { USPECHY, KATEGORIE, den } from '../game/statistiky.js';

const CSS = `
.st-zalozky { display: flex; gap: 6px; flex-wrap: wrap; position: sticky; top: -16px; background: #111824; padding: 10px 0; margin-top: -10px; z-index: 1; }
.st-zalozky button.na { background: var(--oranz); border-color: var(--oranz); color: #1b1206; font-weight: 700; }
.st-hodnost { display: flex; gap: 16px; align-items: center; padding: 16px; border-radius: 14px; background: linear-gradient(120deg, #2a3a5c, #1a2434); margin-bottom: 12px; }
.st-hodnost .znak { font-size: 44px; }
.st-hodnost b { font-size: 22px; display: block; } .st-hodnost > div:last-child { flex: 1; min-width: 0; }
.st-pruh { height: 8px; border-radius: 5px; background: #0f1622; overflow: hidden; margin-top: 6px; }
.st-pruh i { display: block; height: 100%; background: var(--oranz); border-radius: 5px; }
.st-mriz { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 10px; }
.st-dlazdice { border: 1px solid var(--linka); border-radius: 12px; padding: 12px; background: #16202f; }
.st-dlazdice b { display: block; font-size: 24px; font-variant-numeric: tabular-nums; } .st-dlazdice span { color: var(--slabe); font-size: 13px; }
.st-graf { display: flex; align-items: flex-end; gap: 4px; height: 90px; }
.st-graf div { flex: 1; display: flex; flex-direction: column; justify-content: flex-end; align-items: center; height: 100%; }
.st-graf i { display: block; width: 100%; background: var(--modra); border-radius: 4px 4px 0 0; min-height: 2px; }
.st-graf span { font-size: 11px; color: var(--slabe); }
.st-uspechy { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 10px; }
.st-uspech { display: flex; gap: 12px; border: 1px solid var(--linka); border-radius: 12px; padding: 10px 12px; background: #141c29; }
.st-uspech .znak { font-size: 28px; filter: grayscale(1); opacity: .4; }
.st-uspech.mam { border-color: var(--oranz); background: #2a2416; } .st-uspech.mam .znak { filter: none; opacity: 1; }
.st-uspech > div { flex: 1; min-width: 0; } .st-uspech small { display: block; color: var(--slabe); }
.st-tab td, .st-tab th { padding: 6px 8px; border-bottom: 1px solid var(--linka); text-align: left; } .st-tab th { color: var(--slabe); font-weight: 600; font-size: 13px; }
.st-obal { overflow-x: auto; }
#st-oznameni { position: fixed; top: 84px; left: 50%; transform: translateX(-50%); z-index: 35; pointer-events: none; width: min(420px, 92vw); }
#st-oznameni > div { display: flex; gap: 12px; align-items: center; padding: 12px 16px; border-radius: 14px; background: #2a2416; border: 2px solid var(--oranz); box-shadow: 0 10px 40px rgba(0,0,0,.5); animation: st-prijezd .45s cubic-bezier(.2,1.4,.4,1); transition: opacity .35s, transform .35s; }
#st-oznameni > div.pryc { opacity: 0; transform: translateY(-14px); }
#st-oznameni .znak { font-size: 34px; } #st-oznameni small { display: block; color: var(--slabe); }
@keyframes st-prijezd { from { opacity: 0; transform: translateY(-20px) scale(.92); } }
@media (prefers-reduced-motion: reduce) { #st-oznameni > div { animation: none; } }
`;

const cislo = (n, d = 0) => n.toLocaleString('cs-CZ', { maximumFractionDigits: d, minimumFractionDigits: d });
const km = (m) => `${cislo(m / 1000, 1)} km`;
const cas = (s) => (s < 60 ? '0 min' : s < 3600 ? `${Math.floor(s / 60)} min` : `${Math.floor(s / 3600)} h ${Math.floor((s % 3600) / 60)} min`);
const datum = (t) => new Date(t).toLocaleDateString('cs-CZ');
const hodiny = (t) => new Date(t).toLocaleTimeString('cs-CZ', { hour: '2-digit', minute: '2-digit' });
const dlazdice = (hodnota, popis) => el('div', { class: 'st-dlazdice' }, el('b', {}, hodnota), el('span', {}, popis));
const pruh = (podil) => el('div', { class: 'st-pruh' }, el('i', { style: `width:${Math.round(Math.min(1, podil) * 100)}%` }));
const tabulka = (hlava, radky) => el('div', { class: 'st-obal' }, el('table', { class: 'st-tab' }, el('tr', {}, hlava.map((h) => el('th', {}, h))), radky.map((r) => el('tr', {}, r.map((b) => el('td', {}, b))))));
const znakKategorie = (id) => KATEGORIE.find((k) => k.id === id)?.znak || '🏆';

export class ObrazovkaStatistik {
  constructor(G) {
    this.G = G;
    this.st = G.stat;
    this.fronta = [];
    document.head.append(el('style', {}, CSS));
    this.bublina = el('div', { id: 'st-oznameni', role: 'status' });
    document.body.append(this.bublina);
    $('b-menu').before(el('button', { id: 'b-stat', title: 'Statistiky a úspěchy', onclick: () => { if (!G.zamceno) this.otevri(); } }, '🏆'));
    this.st.naOdemceni = (nove, hodnost) => this.oznam(nove, hodnost);
  }

  // ------------------------------------------------------------ oznámení
  oznam(nove, hodnost) {
    if (nove.length > 3) {
      const kc = nove.reduce((a, u) => a + u.odmena, 0);
      this.fronta.push(['🏆', `Odemčeno úspěchů: ${nove.length}`, `+ ${cislo(kc)} Kč · přehled najdeš v nabídce`]);
    } else for (const u of nove) this.fronta.push([znakKategorie(u.kategorie), `Úspěch: ${u.nazev}`, `${u.popis} + ${cislo(u.odmena)} Kč`]);
    if (hodnost) this.fronta.push(['⭐', `Nová hodnost: ${hodnost}`, 'Jen tak dál!']);
    if (!this.bezi) this.dalsi();
  }
  dalsi() {
    this.bezi = this.fronta.length > 0;
    if (!this.bezi) return;
    if (this.G.uvodBezi) return void setTimeout(() => this.dalsi(), 1000);        // během filmu počkat
    const [znak, nadpis, text] = this.fronta.shift();
    const d = el('div', {}, el('span', { class: 'znak' }, znak), el('span', {}, el('b', {}, nadpis), el('small', {}, text)));
    this.bublina.append(d);
    this.G.audio?.pip(988, 0.12, 'triangle');
    setTimeout(() => this.G.audio?.pip(1319, 0.12, 'triangle'), 110);
    setTimeout(() => this.G.audio?.pip(1760, 0.25, 'triangle'), 220);
    setTimeout(() => d.classList.add('pryc'), 4200);
    setTimeout(() => { d.remove(); this.dalsi(); }, 4600);
  }

  // ------------------------------------------------------------ obrazovka
  otevri(zalozka = 'prehled') {
    this.st.odpovedi();
    const o = this.G.hud.okno('Statistiky a úspěchy', { siroke: true });
    const obsah = el('div', {});
    const zalozky = [['prehled', 'Přehled'], ['uspechy', 'Úspěchy'], ['kapitoly', 'Kapitoly'], ['jizda', 'Jízda a město'], ['historie', 'Historie']];
    const tl = zalozky.map(([id, nazev]) => el('button', { onclick: () => ukaz(id) }, nazev));
    const ukaz = (id) => {
      tl.forEach((b, i) => b.classList.toggle('na', zalozky[i][0] === id));
      obsah.innerHTML = '';
      obsah.append(...[this[id]()].flat(9));
      o.telo.scrollTop = 0;
    };
    o.telo.append(el('div', { class: 'st-zalozky' }, tl), obsah);
    ukaz(zalozka);
  }

  prehled() {
    const st = this.st, s = st.s, m = st.metriky(), body = st.body(), h = st.hodnost(body);
    const mam = USPECHY.filter((u) => save.uspechy[u.id]);
    const posledni = mam.slice().sort((a, b) => save.uspechy[b.id] - save.uspechy[a.id]).slice(0, 3);
    const blizko = USPECHY.filter((u) => !save.uspechy[u.id]).map((u) => [st.hodnota(u, m) / u.cil, u]).sort((a, b) => b[0] - a[0]).slice(0, 3).map((x) => x[1]);
    const dny = Array.from({ length: 14 }, (_, i) => Date.now() - (13 - i) * 86400000);
    const max = Math.max(600, ...dny.map((t) => s.dny[den(t)] || 0));
    return [
      el('div', { class: 'st-hodnost' }, el('span', { class: 'znak' }, '🎖️'), el('div', {}, el('b', {}, save.jmeno ? `${save.jmeno}: ${h.nazev}` : h.nazev),
        el('span', {}, h.dalsi ? `${body} bodů · do hodnosti ${h.dalsi.nazev} chybí ${h.dalsi.od - body}` : `${body} bodů · nejvyšší hodnost`),
        pruh(h.dalsi ? (body - h.od) / (h.dalsi.od - h.od) : 1))),
      el('div', { class: 'st-mriz' },
        dlazdice(cas(m.hodiny * 3600), 'odehraný čas'),
        dlazdice(`${m.kapitoly}/${st.kapitoly.length}`, 'hotových kapitol'),
        dlazdice(`${m.mise}/${st.kapitoly.reduce((a, k) => a + k.mise.length, 0)}`, 'splněných misí'),
        dlazdice(s.odpovedi ? `${Math.round((100 * s.spravne) / s.odpovedi)} %` : '–', `správně (${s.spravne} z ${s.odpovedi})`),
        dlazdice(km(s.m.pesky + s.m.auto + s.m.rizeni + s.m.cestujici), 'nacestováno'),
        dlazdice(`${cislo(s.vydelano)} Kč`, 'vyděláno celkem'),
        dlazdice(`${mam.length}/${USPECHY.length}`, 'úspěchů'),
        dlazdice(String(m.nej_dny_v_rade), 'nejvíc dní v řadě')),
      el('h3', {}, 'Posledních 14 dní'),
      el('div', { class: 'st-graf' }, dny.map((t) => el('div', { title: `${datum(t)}: ${cas(s.dny[den(t)] || 0)}` },
        el('i', { style: `height:${Math.round((70 * (s.dny[den(t)] || 0)) / max)}px` }), el('span', {}, String(new Date(t).getDate()))))),
      posledni.length ? [el('h3', {}, 'Naposledy odemčeno'), el('div', { class: 'st-uspechy' }, posledni.map((u) => this.karta(u, m)))] : [],
      blizko.length ? [el('h3', {}, 'Nejblíž k odemčení'), el('div', { class: 'st-uspechy' }, blizko.map((u) => this.karta(u, m)))] : [],
      s.stare ? el('p', { class: 'pozn' }, `Mise, zkoušky a odpovědi jsou převzaté z tvé dřívější hry. Čas a vzdálenosti se měří od ${datum(s.od)}.`) : [],
    ];
  }

  karta(u, m) {
    const kdy = save.uspechy[u.id], v = Math.min(u.cil, this.st.hodnota(u, m));
    const d = u.cil >= 1000 ? 0 : v % 1 && u.metrika !== 'blok' ? 1 : 0;
    return el('div', { class: 'st-uspech' + (kdy ? ' mam' : '') }, el('span', { class: 'znak' }, znakKategorie(u.kategorie)),
      el('div', {}, el('b', {}, u.nazev), el('small', {}, u.popis),
        kdy ? el('small', {}, `✓ ${datum(kdy)} · ${cislo(u.odmena)} Kč · ${u.body} bodů`)
          : [pruh(v / u.cil), el('small', {}, `${cislo(v === u.cil ? v : Math.floor(v * 10 ** d) / 10 ** d, d)} / ${cislo(u.cil, u.cil % 1 ? 1 : 0)} · odměna ${cislo(u.odmena)} Kč`)]));
  }

  uspechy() {
    const m = this.st.metriky();
    return KATEGORIE.map((k) => {
      const v = USPECHY.filter((u) => u.kategorie === k.id);
      return [el('h3', {}, `${k.znak} ${k.nazev} (${v.filter((u) => save.uspechy[u.id]).length}/${v.length})`), el('div', { class: 'st-uspechy' }, v.map((u) => this.karta(u, m)))];
    }).flat();
  }

  kapitoly() {
    const s = this.st.s;
    return [el('p', { class: 'pozn' }, 'Zkouška ukazuje nejlepší výsledek. Úspěšnost počítá mise, zkoušky i procvičování.'),
      tabulka(['Kapitola', 'Mise', 'Zkouška', 'Úspěšnost', 'Stav'], this.st.kapitoly.map((k) => {
        const [ok, n] = s.kap[k.id] || [0, 0], z = save.kapitoly[k.id]?.zkouska;
        const mise = k.mise.filter((x) => save.hotovo[x.id]).length;
        return [`${k.poradi}. ${k.nazev}`, `${mise}/${k.mise.length}`, z ? `${z}/10` : '–', n ? `${Math.round((100 * ok) / n)} % (${ok}/${n})` : '–',
          this.st.kapitolaHotova(k) ? '✅ hotovo' : mise || n ? 'rozdělaná' : '–'];
      }))];
  }

  jizda() {
    const s = this.st.s, m = this.st.metriky(), c = s.cas;
    const sekce = (nadpis, ...d) => [el('h3', {}, nadpis), el('div', { class: 'st-mriz' }, d)];
    return [
      ...sekce('Kde trávíš čas', dlazdice(cas(c.pesky), `pěšky · ${km(s.m.pesky)}`), dlazdice(cas(c.auto), `dodávkou · ${km(s.m.auto)}`),
        dlazdice(cas(c.rizeni), `za řízením MHD · ${km(s.m.rizeni)}`), dlazdice(cas(c.cestujici), `jako cestující · ${km(s.m.cestujici)}`)),
      ...sekce('Řízení', dlazdice(`${s.maxKmh} km/h`, 'nejvyšší rychlost dodávky'), dlazdice(km(s.vLimitu), 'v povolené rychlosti'),
        dlazdice(String(s.nehody), 'nárazů'), dlazdice(km(s.nejBezNehody), 'nejdelší jízda bez nehody')),
      ...sekce('MHD', dlazdice(String(s.zastRizeni), 'obsloužených zastávek'), dlazdice(s.zastRizeni ? `${Math.round((100 * s.nacas) / s.zastRizeni)} %` : '–', 'z toho načas'),
        dlazdice(String(s.nejSerieNacas), 'nejvíc načas za sebou'), dlazdice(String(m.linky), 'vyzkoušených linek')),
      ...sekce('Brno', dlazdice(`${m.casti}/29`, 'městských částí'), dlazdice(String(m.zastavky_navstivene), 'navštívených zastávek')),
      m.casti ? el('p', { class: 'pozn' }, 'Byl(a) jsi v: ' + Object.entries(s.casti).filter((x) => x[1] >= 100).map((x) => x[0].replace('Brno-', '')).sort((a, b) => a.localeCompare(b, 'cs')).join(', ')) : [],
    ];
  }

  historie() {
    const s = this.st.s, udalosti = [];
    const nazvy = new Map();
    for (const k of this.st.kapitoly) { for (const x of k.mise) nazvy.set(x.id, `${x.nazev} (${k.nazev})`); nazvy.set(k.id, `${k.poradi}. ${k.nazev}`); }
    for (const [id, t] of Object.entries(save.hotovo)) udalosti.push([t, '🔧 Mise', nazvy.get(id) || id]);
    for (const [t, k, body, z, ok, rezim] of s.zkousky) udalosti.push([t, rezim === 'zkouška' ? '📝 Zkouška' : '🔁 Procvičování', `${nazvy.get(k) || k}: ${body}/${z}${rezim === 'zkouška' ? (ok ? ', prošel' : ', neprošel') : ''}`]);
    for (const u of USPECHY) if (save.uspechy[u.id]) udalosti.push([save.uspechy[u.id], '🏆 Úspěch', u.nazev]);
    udalosti.sort((a, b) => b[0] - a[0]);
    const relace = s.relace.filter((r) => r[1] >= 60).reverse().slice(0, 15);
    return [
      el('h3', {}, 'Události'),
      udalosti.length ? tabulka(['Kdy', 'Co', ''], udalosti.slice(0, 100).map(([t, co, text]) => [`${datum(t)} ${hodiny(t)}`, co, text]))
        : el('p', { class: 'pozn' }, 'Zatím nic. Zajdi za prvním klientem.'),
      relace.length ? [el('h3', {}, 'Hraní'), tabulka(['Začátek', 'Délka', 'Vzdálenost'], relace.map((r) => [`${datum(r[0])} ${hodiny(r[0])}`, cas(r[1]), km(r[2])]))] : [],
    ];
  }
}
