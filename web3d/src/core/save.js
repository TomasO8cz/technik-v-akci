// Uložený postup v prohlížeči (podle id, ne podle pořadí).
const KLIC = 'technik-v-akci-3d-v1';

const vychozi = () => ({
  penize: 0, skin: 'technik', skiny: ['technik', 'technicka'], hotovo: {}, kapitoly: {}, odpovedi: [], karty: {},
  nast: { kvalita: 1, hlasitost: 0.8, hlasy: true, lide: 1, doprava: 1, cas: 'skutecny', snih: true, citlivost: 1,
    kamVzd: 1, kamVyska: 0, kamUhel: 0.2, kamFov: 0, kamCit: 1, kamOtaceni: 1, kabVpred: 0, kabVyska: 0, kabStranou: 0 },
  poloha: null, poznamky: [], jmeno: '',
});

export const save = vychozi();
try {
  const s = JSON.parse(localStorage.getItem(KLIC) || 'null');
  if (s) {
    Object.assign(save, s);
    save.nast = { ...vychozi().nast, ...s.nast };
  }
} catch { /* bez uložení */ }

let cas = 0, smazano = false;
export function uloz(hned = false) {
  if (smazano) return;
  const zapis = () => { try { localStorage.setItem(KLIC, JSON.stringify(save)); } catch { /* plno */ } };
  clearTimeout(cas);
  if (hned) zapis(); else cas = setTimeout(zapis, 500);
}
export function smaz() { smazano = true; clearTimeout(cas); try { localStorage.removeItem(KLIC); } catch { /* nic */ } location.reload(); }
addEventListener('pagehide', () => uloz(true));
