// Úvodní filmová scéna k načítání hry. Bez závislostí, nic neblokuje: když video nejde přehrát, zůstane obrázek a průběh načítání.
//
//   import { spustUvod } from './uvod.js';
//   const u = spustUvod({ kam: document.body, cesta: 'film/', scena: 'uvod', nazev: 'Technik v akci', onKonec: () => hra.start() });
//   u.prubeh(0.4, 'mapa');   // kdykoli během načítání, 0 až 1
//   u.nacteno();             // hra je celá načtená
//   u.chyba('text');         // načtení selhalo, text zůstane na obrazovce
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

export function spustUvod({ kam = document.body, cesta = './', scena = 'uvod', nazev = 'Technik v akci', vzdy = false, onKonec = () => {} } = {}) {
  if (!document.getElementById('uvod-css')) document.head.append(Object.assign(document.createElement('style'), { id: 'uvod-css', textContent: CSS }));
  const klic = `tva_film_${scena}`;
  let videno = false; try { videno = localStorage.getItem(klic) === '1'; } catch { /* soukromé okno */ }
  const el = (t, o = {}) => Object.assign(document.createElement(t), o);
  const b = el('div', { className: 'uvod' });
  b.setAttribute('role', 'region'); b.setAttribute('aria-label', `${nazev}: úvod a načítání`);
  b.style.backgroundImage = `url("${cesta}${scena}.jpg")`;
  const video = s => { const v = el('video', { src: cesta + s, playsInline: true, preload: 'metadata' }); v.disablePictureInPicture = true; v.tabIndex = -1; return v; };
  const film = video(`${scena}.mp4`), smycka = video(`${scena}_smycka.mp4`);
  smycka.loop = true; smycka.muted = true;
  const tit = el('div', { className: 'u-tit' }), titT = el('span'); tit.append(titT);
  const dole = el('div', { className: 'u-dole' }), stav = el('div', { className: 'u-stav' });
  const popis = el('span', { className: 'u-popis', textContent: 'Načítám…' }), bar = el('div', { className: 'u-bar' }), i = el('i'); bar.append(i); stav.append(popis, bar);
  bar.setAttribute('role', 'progressbar'); bar.setAttribute('aria-valuemin', 0); bar.setAttribute('aria-valuemax', 100); bar.setAttribute('aria-label', 'Načítání hry');
  const zvuk = el('button', { type: 'button', textContent: 'Zapnout zvuk', hidden: true }), dal = el('button', { type: 'button', textContent: 'Přeskočit' });
  dole.append(stav, zvuk, dal); const spodek = el('div', { className: 'u-spodek' }); spodek.append(tit, dole); b.append(smycka, film, spodek); kam.append(b);

  let hotovo = false, vSmycce = false, konec = false, titulky = [];
  fetch(`${cesta}${scena}.json`).then(r => r.json()).then(d => { titulky = d.titulky; }).catch(() => {});
  const obnov = () => {
    if (hotovo) { popis.textContent = 'Hra je načtená'; i.style.width = '100%'; dal.textContent = 'Hrát'; dal.classList.add('u-hrat'); dal.hidden = false; }
    else dal.hidden = vSmycce;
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
    smycka.currentTime = 0;
    const ukaz = () => { smycka.classList.add('ukaz'); film.classList.remove('ukaz'); film.pause(); };       // film zmizí, až když smyčka opravdu běží
    smycka.play().then(() => smycka.requestVideoFrameCallback ? smycka.requestVideoFrameCallback(ukaz) : ukaz()).catch(() => film.pause());
    obnov();
  };
  const klavesa = e => { if (e.repeat || !['Escape', 'Enter', ' '].includes(e.key) || e.target === zvuk || dal.hidden) return; e.preventDefault(); e.stopPropagation(); dal.click(); };
  dal.onclick = () => hotovo ? ukonci() : doSmycky();
  zvuk.onclick = () => { film.muted = !film.muted; zvuk.textContent = film.muted ? 'Zapnout zvuk' : 'Ztlumit'; };
  addEventListener('keydown', klavesa, true);
  film.onended = doSmycky; film.onerror = doSmycky;
  film.onplaying = () => film.classList.add('ukaz');
  let raf = 0; const titulek = () => {
    if (!vSmycce) { const t = film.currentTime, x = titulky.find(q => t >= q.od && t < q.do); const s = x ? x.text : ''; if (titT.textContent !== s) titT.textContent = s; }
    raf = requestAnimationFrame(titulek);
  }; titulek();

  smycka.preload = 'auto'; if (!videno || vzdy) film.preload = 'auto';
  if (videno && !vzdy) doSmycky();
  else film.play().then(() => { zvuk.hidden = false; zvuk.textContent = 'Ztlumit'; })                       // se zvukem to jde jen po kliknutí hráče
    .catch(() => { film.muted = true; zvuk.hidden = false; return film.play(); }).catch(doSmycky);
  return {
    prubeh(p, co) { if (hotovo) return; const n = Math.round(Math.min(1, Math.max(0, p)) * 100); i.style.width = `${n}%`; bar.setAttribute('aria-valuenow', n); popis.textContent = co ? `Načítám: ${co} (${n} %)` : `Načítám ${n} %`; },
    nacteno() { hotovo = true; if (vSmycce) ukonci(); else obnov(); },
    chyba(text) { doSmycky(); popis.textContent = text; bar.hidden = true; },
    prvek: b,
  };
}
