// Výklad před otázkou (karty od šéfové Marty) a jejich zápis do zápisníku.
import { el } from '../ui/hud.js';
import { save, uloz } from '../core/save.js';

export const cisty = (t) => String(t ?? '').replace(/<(?!\/?(b|i|br|sub|sup)\b)[^>]*>/g, '');
const odstavec = (t, cls, popisek) => el('p', { class: cls, html: (popisek ? `<b>${popisek}</b> ` : '') + cisty(t) });

// karty, které otázka potřebuje (mohou být i z jiného tématu kapitoly)
export const kartyOtazky = (kapitola, q) => (q.vyklad || []).map((id) => (kapitola.vyklad || []).find((k) => k.id === id)).filter(Boolean);
export const nevidene = (karty) => karty.filter((k) => k && !save.karty[k.id]);

// obsah jedné karty (i pro zápisník a pro opětovné zobrazení)
export function textKarty(k) {
  return el('div', { class: 'karta-text' }, el('h3', {}, k.nazev), odstavec(k.text), k.priklad ? odstavec(k.priklad, 'priklad', 'Příklad:') : null);
}

// ukáže karty jednu po druhé do okna; po poslední se pokračuje voláním pak()
export function ukazKarty(G, telo, karty, pak, { konec = 'Rozumím, ukaž otázku' } = {}) {
  let i = 0;
  const dalsi = () => {
    const k = karty[i];
    if (!k) { G.audio.ztichni(); return pak(); }
    i++;
    save.karty[k.id] = Date.now();
    uloz();
    const obr = G.postavy.portretURL('marta');
    telo.innerHTML = '';
    telo.append(
      el('p', { class: 'pozn' }, karty.length > 1 ? `Nejdřív výklad, ${i} z ${karty.length}` : 'Nejdřív výklad'),
      el('div', { class: 'karta' }, obr ? el('img', { src: obr, alt: '' }) : null, el('div', {}, el('b', { class: 'kdo' }, 'Šéfová Marta'), textKarty(k))),
      el('button', { class: 'hlavni', onclick: dalsi }, i < karty.length ? 'Další karta' : konec));
    telo.scrollTop = 0;
    if (G.audio.nahravka(k.id)) { G.audio.hlas(k.id); G.audio.karta = true; }   // jen nahrávka, bez hlasu prohlížeče
  };
  dalsi();
}

// ukáže dosud neviděné karty a pak zavolá pak(); když žádné nejsou, pokračuje hned
export function nejdrivVyklad(G, telo, karty, pak, volby) {
  const n = nevidene(karty);
  if (n.length) ukazKarty(G, telo, n, pak, volby);
  else pak();
}

// rozbor po odpovědi: po chybě správná možnost, proč neplatí zvolená, vysvětlení, postup a výklad znovu
export function rozbor(G, kapitola, q, ok, zvolena = null) {
  const d = el('div', {});
  if (ok) { d.append(odstavec(q.vysvetleni, '', 'Správně.')); return d; }
  d.append(odstavec(q.moznosti[q.spravna], 'spravna-je', 'Správně je:'));
  const omyl = zvolena === null ? '' : q.omyly?.[zvolena];
  if (omyl) d.append(odstavec(omyl, '', 'Proč ne tvoje volba:'));
  if (q.vysvetleni) d.append(odstavec(q.vysvetleni, '', 'Proč:'));
  if (q.postup?.length) d.append(el('ol', { class: 'postup' }, q.postup.map((p) => el('li', { html: cisty(p) }))));
  const karty = kartyOtazky(kapitola, q);
  if (karty.length) {
    const det = el('details', { class: 'znovu' }, el('summary', {}, 'Ukázat výklad znovu'), karty.map(textKarty));
    det.addEventListener('toggle', () => { if (det.open && G.audio.nahravka(karty[0].id)) { G.audio.hlas(karty[0].id); G.audio.karta = true; } else G.audio.ztichni(); });
    d.append(det);
  }
  return d;
}
