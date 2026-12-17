// Test cut scén: video se pustí, ztlumí rádio, Přeskočit ukončí a zavolá pokračování; bez videa titulková karta.
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist', '--autoplay-policy=no-user-gesture-required'] });
  const p = await b.newPage({ viewport: { width: 960, height: 540 } }); p.setDefaultTimeout(0);
  const errs = []; p.on('pageerror', (e) => errs.push('PAGEERR ' + e.message));
  await p.goto(process.argv[2]);
  await p.waitForFunction(() => !document.getElementById('btn-start').disabled, null, { timeout: 240000 });
  await p.click('#btn-start'); await p.waitForTimeout(600); await p.click('#dlg-skip'); await p.waitForTimeout(1000);
  const out = {};
  for (const name of ['alarm', 'finale']) {
    await p.evaluate((n) => { window.__done = 0; window.__game.dbg.playCutscene(n, () => { window.__done++; }); }, name);
    await p.waitForTimeout(2500);
    out[name] = await p.evaluate(() => {
      const v = document.getElementById('cine-video');
      return { video: window.__game.dbg.CS.video, playing: !v.paused, t: +v.currentTime.toFixed(1), hidden: v.hidden,
        card: document.getElementById('cine-title').textContent };
    });
    await p.screenshot({ path: process.argv[3] + '/cs_' + name + '.png' });
    await p.click('#cine-skip'); await p.waitForTimeout(400);
    out[name].after = await p.evaluate(() => ({ done: window.__done, mode: window.__game.G ? window.__game.G.mode : null, vhidden: document.getElementById('cine-video').hidden }));
  }
  console.log(JSON.stringify(out, null, 1), errs);
  await b.close();
})();
