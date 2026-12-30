// Spojka mezi hrou a aplikací pro iPad. Běží před hrou.
(async () => {
  const KLIC = 'technik-v-akci-3d-v1';
  const app = (m) => window.webkit?.messageHandlers?.app?.postMessage(m);
  const chyba = (t) => {
    app({ typ: 'chyba', text: t });
    const p = document.getElementById('postup-popis');
    if (p) p.textContent = t;
  };
  // když je otevřená nabídka aplikace, hra se tváří jako skrytá a nepočítá odehraný čas
  Object.defineProperty(document, 'visibilityState', { get: () => (window.__pauza ? 'hidden' : 'visible') });
  try {
    // postup drží aplikace; hra ho čte z localStorage, proto se tam před startem vloží
    const ulozeno = await (await fetch('save.json')).text();
    if (ulozeno) localStorage.setItem(KLIC, ulozeno); else localStorage.removeItem(KLIC);
    const set = Storage.prototype.setItem, rem = Storage.prototype.removeItem;
    let smazano = false;                        // po „Nová hra“ se starý postup nesmí zapsat zpátky
    Storage.prototype.setItem = function (k, v) {
      if (k === KLIC) { if (smazano) return; app({ typ: 'save', json: String(v) }); }
      set.call(this, k, v);
    };
    Storage.prototype.removeItem = function (k) {
      if (k === KLIC) { smazano = true; app({ typ: 'save', json: '' }); }
      rem.call(this, k);
    };

    const soubor = async (n) => {
      const r = await fetch('data/' + n);
      if (!r.ok) throw new Error('chybí soubor dat ' + n);
      return new Uint8Array(await r.arrayBuffer());
    };
    const [filmyidx, filmy, zapidx, zapis] = await Promise.all(['filmyidx', 'filmy', 'zapidx', 'zapis'].map(soubor));
    window.__data = { filmyidx, filmy, zapidx, zapis };

    // Úvodní obrazovku hry nahrazuje nabídka aplikace: po načtení se rovnou hraje.
    const uvod = document.getElementById('uvod');
    const hlidac = new MutationObserver(() => {
      const b = !uvod.hidden && uvod.querySelector('button.hlavni');
      if (b) { hlidac.disconnect(); b.click(); app({ typ: 'nacteno' }); }
    });
    hlidac.observe(uvod, { childList: true, subtree: true, attributes: true });

    const domu = document.createElement('button');
    domu.textContent = '🏠';
    domu.title = 'Hlavní nabídka';
    domu.onclick = () => app({ typ: 'menu' });
    document.querySelector('#rohP .rada:last-child').append(domu);

    addEventListener('unhandledrejection', (e) => app({ typ: 'log', text: String(e.reason) }));
    const s = document.createElement('script');
    s.src = 'app.js';
    s.onerror = () => chyba('Hru se nepodařilo spustit.');
    document.body.append(s);
  } catch (e) {
    chyba('Hru se nepodařilo spustit: ' + (e?.message || e));
  }
})();
