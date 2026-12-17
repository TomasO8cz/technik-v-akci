// QA hry v2: statické kontroly mapy + dlouhá simulace provozu a chodců
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist'] });
  const p = await b.newPage({ viewport: { width: 960, height: 540 } }); p.setDefaultTimeout(0);
  const errs = []; p.on('pageerror', (e) => errs.push('PAGEERR ' + e.message));
  p.on('console', (m) => { if (m.type() === 'error') errs.push('CONSOLE ' + m.text()); });
  await p.goto(process.argv[2]);
  await p.waitForFunction(() => !document.getElementById('btn-start').disabled, null, { timeout: 240000 });
  await p.click('#btn-start'); await p.waitForTimeout(600); await p.click('#dlg-skip'); await p.waitForTimeout(1500);
  const r = await p.evaluate(() => {
    const g = window.__game, D = g.dbg, M = D.MAP, out = {};
    const DR = new Set(["primary", "secondary", "tertiary", "unclassified", "residential", "living_street", "service"]);
    const near = (x, z, f) => g.nearestRoad(x, z, f);
    // 1) stromy vs silnice
    out.treesOnRoad = (M.trees || []).filter(([x, z]) => { const n = near(x, z, (q) => DR.has(q.type)); return n.d < n.w / 2 + 2; }).length;
    out.trees = (M.trees || []).length;
    // 2) zaparkovaná auta
    const parked = g.cars.filter((c) => c !== g.G.car);
    let wrongSide = 0, inLane = 0, inBld = 0, carOverlap = 0;
    parked.forEach((c, i) => {
      const n = near(c.x, c.z, (q) => DR.has(q.type));
      const fx = Math.sin(n.rot), fz = Math.cos(n.rot), dx = c.x - n.x, dz = c.z - n.z;
      const right = dx * -fz + dz * fx;                  // >0 vpravo od směru silnice
      const same = Math.sin(c.rot) * fx + Math.cos(c.rot) * fz > 0;
      if (n.d > 0.3 && (right > 0) !== same) wrongSide++;
      if (n.d < n.w / 2 - 0.4) inLane++;
      if (D.carSolid(c.x, c.z, c.rot)) inBld++;
      parked.forEach((o, j) => { if (j > i && D.overlaps(c.col, o.col)) carOverlap++; });
    });
    Object.assign(out, { parked: parked.length, parkedWrongSide: wrongSide, parkedInLane: inLane, parkedInBuilding: inBld, parkedOverlap: carOverlap });
    // 3) průjezdnost pruhů: auto v pravém pruhu po celé síti nesmí narazit na statickou překážku
    const trafficCols = new Set(g.traffic.map((t) => t.col));
    const statics = D.colliders.filter((k) => !trafficCols.has(k));
    const blocked = [];
    for (const e of D.ROADG.edges) for (const dir of [1, -1]) for (let s = 1; s < e.L - 1; s += 2) {
      const q = D.edgePoint(e, s, dir), L = D.laneOf(e, dir), x = q.x - q.fz * L, z = q.z + q.fx * L, rot = Math.atan2(q.fx, q.fz);
      const bb = D.carBounds(x, z, rot);
      const hitC = statics.find((k) => D.overlaps(k, bb));
      if (hitC) blocked.push(['col', e.name, Math.round(x), Math.round(z)]);
      else if (D.carSolid(x, z, rot)) blocked.push(['bld', e.name, Math.round(x), Math.round(z)]);
    }
    out.laneBlockedSamples = blocked.length; out.laneBlockedEx = blocked.slice(0, 30).map((v) => v.join(' '));
    // 3b) místa zakázek, manuály, start
    const bad = [];
    const freePt = (x, z, r = 0.4) => !g.solid(x, z, r) && !D.colliders.some((k) => D.overlaps(k, { x1: x - r, x2: x + r, z1: z - r, z2: z + r }));
    g.MISSIONS.forEach((m, i) => {
      if (g.solid(m.pos.x, m.pos.z, 1.2)) bad.push('mise ' + i + ' značka v budově');
      const n = near(m.pos.x, m.pos.z, (q) => DR.has(q.type)); if (n.d < n.w / 2) bad.push('mise ' + i + ' značka na silnici');
      const np = m.npcChar.root.position; if (g.solid(np.x, np.z, 0.3)) bad.push('mise ' + i + ' zákazník v budově');
      const n2 = near(np.x, np.z, (q) => DR.has(q.type)); if (n2.d < n2.w / 2 + 0.5) bad.push('mise ' + i + ' zákazník na silnici');
      g.cars.forEach((c) => { if (Math.hypot(c.x - m.pos.x, c.z - m.pos.z) < 3) bad.push('mise ' + i + ' auto na značce'); });
    });
    g.pickups.forEach((pk, i) => { const o = pk.g || pk.mesh || pk; const x = o.position ? o.position.x : pk.x, z = o.position ? o.position.z : pk.z;
      if (!freePt(x, z, 0.5)) bad.push('manuál ' + i + ' nedostupný'); const n = near(x, z, (q) => DR.has(q.type)); if (n.d < n.w / 2) bad.push('manuál ' + i + ' na silnici'); });
    if (!freePt(g.START.x, g.START.z)) bad.push('start blokovaný');
    out.placeProblems = bad; out.pickups = g.pickups.length;
    // 4) simulace 10 minut provozu a chodců
    const T = g.traffic, st = T.map(() => ({ stuck: 0, maxStuck: 0 }));
    let leftSide = 0, inBuilding = 0, trafficOverlap = 0, trafficParked = 0, ghosts = 0, samples = 0;
    const pedMid = [], pedCar = [], bldEx = [], leftEx = [], pedEx = []; let pedSolid = 0, pedInCar = 0, pedOnRoad = 0, pedSamples = 0;
    const dt = 1 / 30;
    for (let k = 0; k < 18000; k++) {
      D.updateTraffic(dt);
      if (k % 3 === 0) D.updatePeds(dt * 3);
      if (k % 15) continue;
      T.forEach((c, i) => {
        samples++;
        const q = D.edgePoint(c.e, c.s, c.dir), side = (c.x - q.x) * -q.fz + (c.z - q.z) * q.fx;
        if (side < 0.3) { leftSide++; if (leftEx.length < 8) leftEx.push([c.e.name, Math.round(c.x), Math.round(c.z), c.e.L - c.s < 6 || c.s < 6]); }
        if (D.carSolid(c.x, c.z, c.rot)) { inBuilding++; if (bldEx.length < 400) bldEx.push([c.e.name, c.e.w, Math.round(c.x), Math.round(c.z)]); }
        if (c.ghost > 0) ghosts++;
        if (c.speed < 0.3) { st[i].stuck += dt * 15; st[i].maxStuck = Math.max(st[i].maxStuck, st[i].stuck); } else st[i].stuck = 0;
        T.forEach((o, j) => { if (j > i && D.overlaps(c.col, o.col)) trafficOverlap++; });
        parked.forEach((o) => { if (D.overlaps(c.col, o.col)) trafficParked++; });
      });
      g.peds.forEach((pd) => {
        pedSamples++;
        const pp = pd.ch.root.position;
        if (D.carSolid(pp.x, pp.z, 0) && false) pedSolid++;
        if (window.__game.solid(pp.x, pp.z, 0.2)) { pedSolid++; if (pedEx.length < 300) pedEx.push([pd.e.name, Math.round(pp.x), Math.round(pp.z)]); }
        const b = { x1: pp.x - 0.3, x2: pp.x + 0.3, z1: pp.z - 0.3, z2: pp.z + 0.3 };
        if (parked.some((c) => D.overlaps(c.col, b))) { pedInCar++; pedCar.push([pd.e.name, Math.round(pp.x), Math.round(pp.z), (pd.s).toFixed(1), pd.e.L.toFixed(0)]); }
        const n = near(pp.x, pp.z, (q) => DR.has(q.type) && q.w >= 4.5);
        if (n.d < n.w / 2 - 0.3) { pedOnRoad++; const mid = pd.s > 4 && pd.s < pd.e.L - 4; if (mid) pedMid.push([pd.e.name, n.name, Math.round(pp.x/10)*10, Math.round(pp.z/10)*10]); }
      });
    }
    Object.assign(out, { trafficSamples: samples, trafficLeftSide: leftSide, trafficInBuilding: inBuilding, trafficOverlap,
      trafficThroughParked: trafficParked, ghostSamples: ghosts, maxStuckSec: Math.max(...st.map((s) => s.maxStuck)).toFixed(1),
      stuckOver10s: st.filter((s) => s.maxStuck > 10).length, pedSamples, pedInBuilding: pedSolid, pedInParkedCar: pedInCar, pedOnRoad });
    const grp = (a) => { const m = {}; a.forEach((v) => { const k = v.join(' '); m[k] = (m[k] || 0) + 1; }); return Object.entries(m).sort((x, y) => y[1] - x[1]).slice(0, 10); };
    out.bldEx = grp(bldEx.map((v) => [v[0], v[1], Math.round(v[2] / 10) * 10, Math.round(v[3] / 10) * 10])); out.leftEx = leftEx; out.pedEx = grp(pedEx.map((v) => [v[0], Math.round(v[1] / 10) * 10, Math.round(v[2] / 10) * 10]));
    out.pedMid = grp(pedMid); out.pedMidN = pedMid.length; out.pedCar = pedCar.slice(0, 16).map((v) => v.join(' '));
    out.stuckWhere = T.filter((c, i) => st[i].maxStuck > 10).map((c) => [c.e.name, Math.round(c.x), Math.round(c.z)]);
    return out;
  });
  // jízda hráče: nastoupí do auta u startu a jede rovně 5 s
  const drive = await p.evaluate(async () => {
    const g = window.__game; g.G.mode = 'free';
    const c = g.nearestCar() || g.cars.reduce((a, b) => (Math.hypot(a.x - g.G.pos.x, a.z - g.G.pos.z) < Math.hypot(b.x - g.G.pos.x, b.z - g.G.pos.z) ? a : b));
    g.G.pos.set(c.x, 0, c.z); g.enterCar(c);
    const x0 = c.x, z0 = c.z; g.keys.add('KeyW');
    await new Promise((r) => setTimeout(r, 5000)); g.keys.delete('KeyW');
    const sp = c.speed;
    return { moved: Math.hypot(c.x - x0, c.z - z0).toFixed(1), speedKmh: Math.round(Math.abs(sp) * 3.6), inCar: g.G.car === c };
  });
  r.playerDrive = drive;
  console.log(JSON.stringify(r, null, 1)); console.log('ERRORS', errs);
  await b.close();
})();
