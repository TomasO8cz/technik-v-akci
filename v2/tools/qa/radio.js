const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch({args:['--use-gl=swiftshader','--enable-webgl','--ignore-gpu-blocklist','--autoplay-policy=no-user-gesture-required']});
  const p = await b.newPage({viewport:{width:960,height:540}});
  const errs=[]; p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
  await p.goto('file://'+process.argv[2]);
  await p.waitForFunction(()=>!document.getElementById('btn-start').disabled,{timeout:180000});
  await p.click("#btn-start"); await p.waitForTimeout(800); await p.click('#dlg-skip'); await p.waitForTimeout(2500);
  await p.keyboard.press('Escape'); await p.waitForTimeout(500);
  console.log(await p.evaluate(()=>({mode:__game.G.mode, tracks:__game.radio.tracks.map(t=>t.title), loop:__game.radio.el&&__game.radio.el.loop, badge:document.querySelector('#screen-title .badge').textContent, title:document.title, now:document.getElementById('radio-now').textContent, radioBtns:document.querySelectorAll('#btn-radio,#btn-radio-next,#radio-file').length})), errs);
  await b.close();
})();
