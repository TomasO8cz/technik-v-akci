// Spuštění v prohlížeči bez aplikace (Safari na iPadu): data jsou v souborech vedle stránky.
(async () => {
  const chyba = (t) => { const p = document.getElementById('postup-popis'); if (p) p.textContent = t; };
  // Pravidla stránky můžou zakázat fetch() na blob: adresy (three.js tak čte textury modelů),
  // proto se na ně odpovídá přímo z paměti.
  const bloby = new Map();
  const vytvor = URL.createObjectURL.bind(URL), zrus = URL.revokeObjectURL.bind(URL), puvodni = window.fetch.bind(window);
  URL.createObjectURL = (b) => { const u = vytvor(b); bloby.set(u, b); return u; };
  URL.revokeObjectURL = (u) => { bloby.delete(u); zrus(u); };
  window.fetch = (co, jak) => {
    const b = bloby.get(typeof co === 'string' ? co : co?.url);
    return b ? Promise.resolve(new Response(b, { headers: { 'Content-Type': b.type } })) : puvodni(co, jak);
  };
  try {
    const casti = await (await fetch('casti.json')).json();   // jméno -> počet částí (velká data jsou rozdělená)
    let hotovo = 0;
    const stahni = async (cesta) => {
      for (let pokus = 1; ; pokus++) {
        try {
          const r = await fetch(cesta);
          if (!r.ok) throw new Error(r.status);
          return new Uint8Array(await r.arrayBuffer());
        } catch (e) {
          if (pokus === 3) throw new Error('nestáhl se soubor ' + cesta);
          await new Promise((ok) => setTimeout(ok, 1000 * pokus));
        }
      }
    };
    window.__soubor = async (jmeno) => {
      const n = casti[jmeno] || 1;
      const kusy = [];
      for (let i = 0; i < n; i++) kusy.push(await stahni(`data/${jmeno}${n > 1 ? '.' + i : ''}.bin`));
      const out = n === 1 ? kusy[0] : new Uint8Array(await new Blob(kusy).arrayBuffer());
      hotovo++;
      if (!window.G?.hrac) chyba(`Stahuji hru… ${hotovo} souborů`);
      return out;
    };
    const [filmyidx, filmy] = await Promise.all(['filmyidx', 'filmy'].map(window.__soubor));
    window.__data = { filmyidx, filmy };
    Promise.all(['zapidx', 'zapis'].map(window.__soubor))
      .then(([zapidx, zapis]) => Object.assign(window.__data, { zapidx, zapis }))
      .catch((e) => console.warn('zápisník', e));

    // telefon: napoprvé úsporná grafika, ať se hra vejde do paměti
    const KLIC = 'technik-v-akci-3d-v1';
    try {
      const telefon = matchMedia('(pointer: coarse)').matches && Math.min(screen.width, screen.height) < 600;
      if (telefon && !localStorage.getItem(KLIC)) localStorage.setItem(KLIC, JSON.stringify({ nast: { kvalita: 0, kvalitaZvolena: 1, lide: 0, doprava: 1 } }));
    } catch { /* bez ukládání */ }

    // celá obrazovka (jen po klepnutí)
    const celá = document.createElement('button');
    celá.textContent = '⛶';
    celá.title = 'Celá obrazovka';
    celá.onclick = () => {
      const d = document, k = d.documentElement;
      if (d.fullscreenElement || d.webkitFullscreenElement) (d.exitFullscreen || d.webkitExitFullscreen).call(d);
      else (k.requestFullscreen || k.webkitRequestFullscreen)?.call(k)?.catch?.(() => {});
    };
    document.querySelector('#rohP .rada:last-child').append(celá);

    const s = document.createElement('script');
    s.src = 'app.js';
    s.onerror = () => chyba('Hru se nepodařilo spustit.');
    document.body.append(s);
  } catch (e) {
    chyba('Hru se nepodařilo spustit: ' + (e?.message || e));
  }
})();
