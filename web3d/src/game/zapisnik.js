// Studijní zápis kapitoly v zápisníku (ue/obsah/zapisnik): po dokončení kapitoly celý, k uložení jako PDF nebo Word.
import { el } from '../ui/hud.js';
import { html } from './minihry.js';

// jediná značka v datech je <b>; X_L znamená X s dolním indexem
const t = (tag, text, trida) => html(tag, String(text ?? '').replace(/([A-Za-zΑ-ω])_([A-Za-z0-9]+)/g, '$1<sub>$2</sub>'), trida);
const body = (nadpis, l) => (l?.length ? [el('h4', {}, nadpis), el('ul', {}, l.map((x) => t('li', x)))] : []);

export function studijniZapis(G, k) {
  const z = G.zapisnik.zapis(k.id);
  if (!z) return null;
  const uloz = (druh) => {
    const url = G.zapisnik.soubor(k.id, druh);
    const a = el('a', { href: url, download: `technik-v-akci-${z[druh]}` });
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  };
  const obsah = el('div', {});
  const det = el('details', { class: 'zapis' }, el('summary', {}, 'Studijní zápis'), obsah);
  det.addEventListener('toggle', () => {
    if (!det.open || obsah.childElementCount) return;              // obrázky se rozbalí až při otevření
    obsah.append(
      ...body('Po této kapitole umíš', z.cile),
      ...z.temata.flatMap((tm) => [
        el('h4', {}, tm.nazev),
        ...(tm.obrazek ? [el('figure', {}, el('img', { src: G.zapisnik.obrazek(tm.obrazek.soubor), alt: tm.obrazek.popisek }), t('figcaption', tm.obrazek.popisek))] : []),
        ...tm.vyklad.flatMap((v) => [t('p', `<b>${v.nazev}.</b> ${v.text}`), ...(v.priklad ? [t('p', `<b>Příklad:</b> ${v.priklad}`, 'priklad')] : [])]),
      ]),
      ...(z.vzorce?.length ? [el('h4', {}, 'Vzorce'), el('table', {}, z.vzorce.map((v) => el('tr', {}, t('td', v.nazev), t('td', `<b>${v.vzorec}</b>`),
        t('td', (v.veliciny || []).map((q) => `${q.znacka} ${q.nazev} [${q.jednotka}]`).join(', ')))))] : []),
      ...(z.priklady?.length ? [el('h4', {}, 'Řešené příklady'), ...z.priklady.flatMap((p) => [t('p', `<b>${p.zadani}</b>`), el('ol', {}, (p.postup || []).map((x) => t('li', x))),
        t('p', `<b>Výsledek:</b> ${p.vysledek}`), ...(p.vysvetleni ? [t('p', p.vysvetleni)] : [])])] : []),
      ...body('Bezpečnost', z.bezpecnost),
      ...body('Shrnutí', z.shrnuti),
      ...(z.otazky?.length ? [el('h4', {}, 'Otázky k opakování'), el('ol', {}, z.otazky.map((q) => el('li', {}, t('span', q.text), el('ul', {}, q.moznosti.map((m) => t('li', m))))))] : []));
  });
  return el('div', {}, el('div', { class: 'tlacitka vlevo' }, el('button', { onclick: () => uloz('pdf') }, 'Uložit PDF'), el('button', { onclick: () => uloz('docx') }, 'Uložit Word')), det);
}
