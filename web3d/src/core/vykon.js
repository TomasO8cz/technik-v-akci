// Počítač bez grafické karty (prohlížeč kreslí procesorem): zapne se úsporné kreslení.
import { save } from './save.js';

function bezKarty() {
  try {
    const c = document.createElement('canvas'), gl = c.getContext('webgl2') || c.getContext('webgl');
    if (!gl) return true;
    const i = gl.getExtension('WEBGL_debug_renderer_info');
    const jm = String(gl.getParameter(i ? i.UNMASKED_RENDERER_WEBGL : gl.RENDERER));
    gl.getExtension('WEBGL_lose_context')?.loseContext();
    return /swiftshader|llvmpipe|softpipe|software|basic render/i.test(jm);
  } catch { return false; }
}

export const BEZ_KARTY = bezKarty();
// -1 = bez grafické karty; dokud si hráč grafiku nevybere sám, rozhodne se podle počítače
if (!save.nast.kvalitaZvolena) save.nast.kvalita = BEZ_KARTY ? -1 : Math.max(0, save.nast.kvalita);
export const kvalita = () => save.nast.kvalita;
export const USPORNE = kvalita() < 0;          // platí pro to, co jde nastavit jen při spuštění
