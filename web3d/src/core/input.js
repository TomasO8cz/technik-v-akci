// Klávesnice, myš, dotyk a gamepad -> jednotný vstup.
export const input = {
  keys: new Set(), stisk: new Set(),
  dx: 0, dy: 0, kolecko: 0,
  osa: { x: 0, y: 0 },          // joystick
  dotyk: matchMedia('(pointer: coarse)').matches,
  zamceno: false,              // okna/dialogy berou vstup
};

const MAPA = { KeyW: 'w', ArrowUp: 'w', KeyS: 's', ArrowDown: 's', KeyA: 'a', ArrowLeft: 'a', KeyD: 'd', ArrowRight: 'd', ShiftLeft: 'shift', ShiftRight: 'shift', Space: 'space' };

export function stisk(k) { const v = input.stisk.has(k); input.stisk.delete(k); return v; }
export function drzi(k) { return !input.zamceno && input.keys.has(k); }
export function osaX() { return input.zamceno ? 0 : (drzi('d') ? 1 : 0) - (drzi('a') ? 1 : 0) + input.osa.x; }
export function osaY() { return input.zamceno ? 0 : (drzi('w') ? 1 : 0) - (drzi('s') ? 1 : 0) + input.osa.y; }

export function initInput(canvas, koren) {
  addEventListener('keydown', (e) => {
    if (e.target.tagName === 'INPUT' || e.target.tagName === 'SELECT') return;
    const k = MAPA[e.code] || e.code.replace('Key', '').replace('Digit', '').toLowerCase();
    if (!e.repeat) input.stisk.add(k);
    input.keys.add(k);
    if (['space', 'w', 's', 'a', 'd', 'tab'].includes(k)) e.preventDefault();
  });
  addEventListener('keyup', (e) => { input.keys.delete(MAPA[e.code] || e.code.replace('Key', '').replace('Digit', '').toLowerCase()); });
  addEventListener('blur', () => input.keys.clear());

  // rozhlížení myší: táhnutím (bez zamykání ukazatele, ať jde hrát i v okně)
  const ukazatele = new Map();
  canvas.addEventListener('pointerdown', (e) => { canvas.setPointerCapture(e.pointerId); ukazatele.set(e.pointerId, [e.clientX, e.clientY]); });
  canvas.addEventListener('pointermove', (e) => {
    const p = ukazatele.get(e.pointerId);
    if (!p) return;
    if (ukazatele.size === 2) {
      const [a, b] = [...ukazatele.entries()];
      const jiny = a[0] === e.pointerId ? b[1] : a[1];
      input.kolecko += (Math.hypot(p[0] - jiny[0], p[1] - jiny[1]) - Math.hypot(e.clientX - jiny[0], e.clientY - jiny[1])) * 4;
    } else {
      input.dx += e.clientX - p[0];
      input.dy += e.clientY - p[1];
    }
    p[0] = e.clientX; p[1] = e.clientY;
  });
  const pust = (e) => ukazatele.delete(e.pointerId);
  canvas.addEventListener('pointerup', pust);
  canvas.addEventListener('pointercancel', pust);
  canvas.addEventListener('wheel', (e) => { input.kolecko += e.deltaY; e.preventDefault(); }, { passive: false });
  canvas.addEventListener('contextmenu', (e) => e.preventDefault());

  if (input.dotyk) dotykove(koren);
}

function dotykove(koren) {
  koren.classList.add('dotyk');
  const joy = document.getElementById('joy'), knob = joy.firstElementChild;
  let id = null;
  const nastav = (e) => {
    const r = joy.getBoundingClientRect();
    let x = (e.clientX - r.left - r.width / 2) / (r.width / 2), y = (e.clientY - r.top - r.height / 2) / (r.height / 2);
    const L = Math.hypot(x, y);
    if (L > 1) { x /= L; y /= L; }
    input.osa.x = Math.abs(x) < 0.12 ? 0 : x;
    input.osa.y = Math.abs(y) < 0.12 ? 0 : -y;
    knob.style.transform = `translate(${x * 40}px, ${y * 40}px)`;
  };
  joy.addEventListener('pointerdown', (e) => { id = e.pointerId; joy.setPointerCapture(id); nastav(e); e.preventDefault(); });
  joy.addEventListener('pointermove', (e) => { if (e.pointerId === id) nastav(e); });
  const konec = (e) => { if (e.pointerId !== id) return; id = null; input.osa.x = input.osa.y = 0; knob.style.transform = ''; };
  joy.addEventListener('pointerup', konec);
  joy.addEventListener('pointercancel', konec);
  for (const b of document.querySelectorAll('[data-k]')) {
    const k = b.dataset.k;
    b.addEventListener('pointerdown', (e) => { e.preventDefault(); input.keys.add(k); input.stisk.add(k); });
    const nahoru = () => input.keys.delete(k);
    b.addEventListener('pointerup', nahoru);
    b.addEventListener('pointercancel', nahoru);
    b.addEventListener('pointerleave', nahoru);
  }
}

export function gamepad() {
  const g = navigator.getGamepads?.()[0];
  if (!g) return;
  const d = (v) => (Math.abs(v) < 0.15 ? 0 : v);
  input.osa.x = d(g.axes[0]);
  input.osa.y = -d(g.axes[1]);
  input.dx += d(g.axes[2]) * 14;
  input.dy += d(g.axes[3]) * 9;
  const tl = { 0: 'space', 1: 'e', 2: 'f', 3: 'v', 4: 'q', 5: 'shift', 9: 'escape', 8: 'm' };
  for (const [i, k] of Object.entries(tl)) {
    const p = g.buttons[i]?.pressed;
    if (p && !input.keys.has(k)) input.stisk.add(k);
    if (p) { input.keys.add(k); input['g' + k] = true; } else if (input['g' + k]) { input.keys.delete(k); input['g' + k] = false; }
  }
  if (g.buttons[7]?.value > 0.1) input.osa.y = g.buttons[7].value;
  if (g.buttons[6]?.value > 0.1) input.osa.y = -g.buttons[6].value;
}
