// Přehrávač filmových scén (vlákno postav, ue/film/web/uvod.js, chování popisuje ue/film/README.md). Ve hře v jednom souboru dostává vždy zdroje.
// Úvodní filmová scéna k načítání hry. Bez závislostí, nic neblokuje: když video nejde přehrát, zůstane obrázek a průběh načítání.
//
//   import { spustUvod } from './uvod.js';
//   const u = spustUvod({ kam: document.body, cesta: 'film/', scena: 'uvod', nazev: 'Technik v akci', onKonec: () => hra.start() });
//   u.prubeh(0.4, 'mapa');   // kdykoli během načítání, 0 až 1
//   u.nacteno();             // hra je celá načtená
//   u.chyba('text');         // načtení selhalo, text zůstane na obrazovce
//
//   import { spustKapitolu } from './uvod.js';       // úvod kapitoly místo úvodního rozhovoru, hra už běží a stojí pod ním
//   spustKapitolu({ cesta: 'film/kapitoly/', id: '05-bosonohy', nazev: 'Kapitola 2 · Bosonohy', onKonec: () => mise.zacni() });
//
// Místo cesty jdou obojímu předat hotové adresy (soubor zabalený v HTML): zdroje: { film, obrazek, titulky, smycka }.
//
// Chování: scéna hraje, dokud neskončí nebo ji hráč nepřeskočí. Když ještě není načteno, plynule přejde do čekací smyčky.
// Když je načteno, onKonec se zavolá na konci scény, po přeskočení, nebo hned, jak načtení doběhne ve smyčce.
// Kdo scénu jednou viděl, dostane příště rovnou smyčku (vzdy: true ji přehraje pokaždé, třeba z menu).

const CSS = `
.uvod{position:fixed;inset:0;z-index:50;background:#070b16 center/cover no-repeat;color:#fff;font:600 16px/1.4 system-ui,sans-serif;overflow:hidden;transition:opacity .5s}
.uvod.pryc{opacity:0;pointer-events:none}
.uvod video{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;opacity:0}
.uvod video.ukaz{opacity:1}
.uvod .u-spodek{position:absolute;left:0;right:0;bottom:0}
.uvod .u-tit{text-align:center;padding:0 16px 10px;pointer-events:none;font-size:clamp(17px,2.5vw,28px);white-space:pre-line}
.uvod .u-tit span{display:inline-block;background:rgba(7,11,22,.78);border-radius:8px;padding:.3em .7em}
.uvod .u-tit span:empty{display:none}
.uvod .u-tit b{color:#ffb84d;font-weight:700}
.uvod .u-tit b::after{content:': '}
.uvod .u-dole{display:flex;gap:12px 16px;align-items:center;flex-wrap:wrap;padding:14px max(16px,env(safe-area-inset-right)) calc(14px + env(safe-area-inset-bottom)) max(16px,env(safe-area-inset-left));background:linear-gradient(transparent,rgba(7,11,22,.88) 45%)}
.uvod .u-stav{flex:1 1 260px;text-align:left;min-width:0}
.uvod .u-popis{display:block;font-size:15px;text-shadow:0 1px 3px #000}
.uvod .u-bar{height:8px;border-radius:4px;background:rgba(255,255,255,.25);overflow:hidden;margin-top:6px}
.uvod .u-bar i{display:block;height:100%;width:0;background:#ff9f1c;transition:width .3s}
.uvod button{font:inherit;min-height:44px;padding:8px 18px;border-radius:10px;border:1px solid rgba(255,255,255,.5);background:rgba(7,11,22,.7);color:#fff;cursor:pointer}
.uvod button:hover{background:rgba(40,56,92,.9)}
.uvod button:focus-visible{outline:3px solid #ff9f1c;outline-offset:2px}
.uvod button.u-hrat{background:#ff9f1c;border-color:#ff9f1c;color:#1a1205}
.uvod [hidden]{display:none}`;

// Úvod kapitoly: bez načítání a bez čekací smyčky, po konci nebo přeskočení se zavolá onKonec. Když film nejde přehrát, zavolá se taky.
export function spustKapitolu({ id, nazev, hratText = 'Přeskočit', ...o }) {
  const u = spustUvod({ ...o, scena: id, nazev, hratText, hotovoText: nazev, vzdy: true, maSmycku: false });
  u.nacteno(); return u;
}

export function spustUvod({ kam = document.body, cesta = './', scena = 'uvod', nazev = 'Technik v akci', zdroje = null, vzdy = false, maSmycku = true,
  bezTlacitka = false, hratText = 'Hrát', hotovoText = 'Hra je načtená', onKonec = () => {}, onVideno = () => {} } = {}) {
  zdroje ??= { film: `${cesta}${scena}.mp4`, smycka: `${cesta}${scena}_smycka.mp4`, obrazek: `${cesta}${scena}.jpg` };
  if (!document.getElementById('uvod-css')) document.head.append(Object.assign(document.createElement('style'), { id: 'uvod-css', textContent: CSS }));
  const klic = `tva_film_${scena}`;
  let videno = false; try { videno = localStorage.getItem(klic) === '1'; } catch { /* soukromé okno */ }
  const el = (t, o = {}) => Object.assign(document.createElement(t), o);
  const b = el('div', { className: 'uvod' });
  b.setAttribute('role', 'region'); b.setAttribute('aria-label', maSmycku ? `${nazev}: úvod a načítání` : `${nazev}: úvod kapitoly`);
  b.style.backgroundImage = `url("${zdroje.obrazek}")`;
  const video = s => { const v = el('video', { ...(s && { src: s }), playsInline: true, preload: 'metadata' }); v.disablePictureInPicture = true; v.tabIndex = -1; return v; };
  const film = video(zdroje.film), smycka = video(maSmycku && zdroje.smycka);
  smycka.loop = true; smycka.muted = true;
  const tit = el('div', { className: 'u-tit' }), titT = el('span'); tit.append(titT);
  const dole = el('div', { className: 'u-dole' }), stav = el('div', { className: 'u-stav' });
  const popis = el('span', { className: 'u-popis', textContent: 'Načítám…' }), bar = el('div', { className: 'u-bar' }), i = el('i'); bar.append(i); stav.append(popis, bar); bar.hidden = !maSmycku;
  bar.setAttribute('role', 'progressbar'); bar.setAttribute('aria-valuemin', 0); bar.setAttribute('aria-valuemax', 100); bar.setAttribute('aria-label', 'Načítání hry');
  const zvuk = el('button', { type: 'button', textContent: 'Zapnout zvuk', hidden: true }), dal = el('button', { type: 'button', textContent: 'Přeskočit' });
  dole.append(stav, zvuk, dal); const spodek = el('div', { className: 'u-spodek' }); spodek.append(tit, dole); b.append(smycka, film, spodek); kam.append(b);

  let hotovo = false, vSmycce = false, konec = false, titulky = zdroje.titulky || [];
  if (!zdroje.titulky) fetch(`${cesta}${scena}.json`).then(r => r.json()).then(d => { titulky = d.titulky; }).catch(() => {});
  const obnov = () => {
    if (hotovo) { popis.textContent = hotovoText; i.style.width = '100%'; dal.textContent = hratText; dal.classList.toggle('u-hrat', maSmycku); dal.hidden = false; }
    else dal.hidden = vSmycce;
    if (bezTlacitka) dal.hidden = true;                        // hra se spustí sama
  };
  const ukonci = () => {
    if (konec) return; konec = true;
    removeEventListener('keydown', klavesa, true); cancelAnimationFrame(raf);
    const h0 = film.volume; let k = 10; const t = setInterval(() => { film.volume = Math.max(0, h0 * --k / 10); if (k <= 0) clearInterval(t); }, 45);
    b.classList.add('pryc'); onKonec();
    setTimeout(() => { for (const v of [film, smycka]) { v.pause(); v.removeAttribute('src'); v.load(); } b.remove(); }, 550);
  };
  const doSmycky = () => {
    if (vSmycce || konec) return;
    try { localStorage.setItem(klic, '1'); } catch { /* nevadí */ }
    if (hotovo) return ukonci();
    vSmycce = true; titT.textContent = ''; zvuk.hidden = true;
    if (!maSmycku) return obnov();                                                                                // bez smyčky zůstane poslední obrázek, než je načteno
    smycka.currentTime = 0;
    const ukaz = () => { smycka.classList.add('ukaz'); film.classList.remove('ukaz'); film.pause(); };       // film zmizí, až když smyčka opravdu běží
    smycka.play().then(() => smycka.requestVideoFrameCallback ? smycka.requestVideoFrameCallback(ukaz) : ukaz()).catch(() => film.pause());
    obnov();
  };
  const klavesa = e => { if (e.repeat || !['Escape', 'Enter', ' '].includes(e.key) || e.target === zvuk || dal.hidden) return; e.preventDefault(); e.stopPropagation(); dal.click(); };
  dal.onclick = () => hotovo ? ukonci() : doSmycky();
  zvuk.onclick = () => { film.muted = !film.muted; zvuk.textContent = film.muted ? 'Zapnout zvuk' : 'Ztlumit'; };
  addEventListener('keydown', klavesa, true);
  if (bezTlacitka) {
    dal.hidden = true;
    b.onclick = e => { if (e.target !== zvuk && film.muted) zvuk.click(); };   // zvuk prohlížeč pustí až po kliknutí
  }
  film.onended = () => { onVideno(); doSmycky(); }; film.onerror = doSmycky;
  film.onplaying = () => film.classList.add('ukaz');
  let raf = 0, ted; const titulek = () => {
    if (!vSmycce) {
      const t = film.currentTime, x = titulky.find(q => t >= q.od && t < q.do);
      if (x !== ted) { ted = x; titT.replaceChildren(...(x ? [x.jmeno && el('b', { textContent: x.jmeno }), x.text].filter(Boolean) : [])); }
    }
    raf = requestAnimationFrame(titulek);
  }; titulek();

  if (maSmycku) smycka.preload = 'auto'; if (!videno || vzdy) film.preload = 'auto';
  if (videno && !vzdy) doSmycky();
  else film.play().then(() => { zvuk.hidden = false; zvuk.textContent = 'Ztlumit'; })                       // se zvukem to jde jen po kliknutí hráče
    .catch(() => { film.muted = true; zvuk.hidden = false; return film.play(); }).catch(doSmycky);
  return {
    prubeh(p, co) { if (hotovo) return; const n = Math.round(Math.min(1, Math.max(0, p)) * 100); i.style.width = `${n}%`; bar.setAttribute('aria-valuenow', n); popis.textContent = co ? `Načítám: ${co} (${n} %)` : `Načítám ${n} %`; },
    nacteno() { hotovo = true; if (vSmycce) ukonci(); else { obnov(); if (bezTlacitka) setTimeout(ukonci, ((film.duration || 60) - film.currentTime + 15) * 1000); } },
    chyba(text) { doSmycky(); popis.textContent = text; bar.hidden = true; },
    prvek: b,
  };
}
