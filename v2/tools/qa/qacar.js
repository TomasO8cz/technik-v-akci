const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist'] });
  const p = await b.newPage({ viewport: { width: 800, height: 450 } }); p.setDefaultTimeout(0);
  const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.goto(process.argv[2]);
  await p.waitForFunction(() => !document.getElementById('btn-start').disabled, null, { timeout: 240000 });
  await p.click('#btn-start'); await p.waitForTimeout(600); await p.click('#dlg-skip'); await p.waitForTimeout(1500);
  const r = await p.evaluate(() => {
    const g = window.__game, D = g.dbg, K = g.keys, dt = 1 / 30;
    g.G.mode = 'pause';                   // hlavní smyčka auto neřídí, krokujeme sami
    const run = (c, keys, sec, withTraffic) => {
      K.clear(); keys.forEach((k) => K.add(k));
      const x0 = c.x, z0 = c.z;
      for (let i = 0; i < sec * 30; i++) { D.updateCar(dt); if (withTraffic) D.updateTraffic(dt); }
      K.clear();
      return Math.hypot(c.x - x0, c.z - z0);
    };
    const settle = (c) => { for (let i = 0; i < 60; i++) D.updateCar(dt); };
    const res = { cars: 0, cantForward: [], cantBack: [], stuckAfterCrash: [], crashes: 0 };
    const list = g.cars.slice();
    for (const c of list) {
      res.cars++;
      g.G.car = c; c.speed = 0; c.steer = 0;
      const x0 = c.x, z0 = c.z, r0 = c.rot;
      const f = run(c, ['KeyW'], 1.5); settle(c);
      const bk = run(c, ['KeyS'], 2.5); settle(c);
      if (f < 0.5) res.cantForward.push([Math.round(c.x), Math.round(c.z), f.toFixed(2)]);
      if (bk < 0.5) res.cantBack.push([Math.round(c.x), Math.round(c.z), bk.toFixed(2)]);
      // náraz: plný plyn 8 s (s mírnou zatáčkou), pak couvání, pak znovu dopředu se zatáčením
      for (const steer of ['', 'KeyA', 'KeyD']) {
        run(c, steer ? ['KeyW', steer] : ['KeyW'], 8, true); settle(c);
        const back = run(c, ['KeyS'], 2.5, true); settle(c);
        const fw = run(c, ['KeyW', 'KeyA'], 2, true); settle(c);
        const fw2 = run(c, ['KeyW', 'KeyD'], 2, true); settle(c);
        res.crashes++;
        if (back < 0.5 && fw < 0.5 && fw2 < 0.5) {
          // diagnóza: co blokuje
          const nb = D.carBounds(c.x, c.z, c.rot);
          const who = D.colliders.filter((k) => k !== c.col && D.overlaps(k, nb)).map((k) => (k.obb ? 'car' : 'box'));
          res.stuckAfterCrash.push([Math.round(c.x), Math.round(c.z), steer, back.toFixed(2), fw.toFixed(2), 'overlapNow:' + who.join(','), 'inBld:' + D.carSolid(c.x, c.z, c.rot)]);
          break;
        }
      }
      // vrátit auto
      c.x = x0; c.z = z0; c.rot = r0; c.speed = 0; Object.assign(c.col, D.carBounds(x0, z0, r0)); c.g.position.set(x0, 0, z0); c.g.rotation.y = r0;
      g.G.car = null;
    }
    // překryv s autem z provozu: hráčovo auto postavíme přímo na stojící auto z provozu
    res.overlapEscape = [];
    for (let i = 0; i < 6; i++) {
      const t = g.traffic[i], c = list[i];
      const x0 = c.x, z0 = c.z, r0 = c.rot;
      c.x = t.x + Math.sin(t.rot) * 1.5; c.z = t.z + Math.cos(t.rot) * 1.5; c.rot = t.rot + 0.6; Object.assign(c.col, D.carBounds(c.x, c.z, c.rot));
      g.G.car = c; c.speed = 0;
      const back = run(c, ['KeyS'], 2.5, true), fw = run(c, ['KeyW'], 2.5, true);
      res.overlapEscape.push((back + fw).toFixed(1));
      c.x = x0; c.z = z0; c.rot = r0; c.speed = 0; Object.assign(c.col, D.carBounds(x0, z0, r0)); g.G.car = null;
    }
    return res;
  });
  console.log(JSON.stringify(r)); console.log('ERR', errs);
  await b.close();
})();
