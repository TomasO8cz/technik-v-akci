// Složí projekt pro Swift Playgrounds: node ipad/tools/build.mjs <sestavena-hra.html>
// S volbou --safari složí místo toho web do dist/safari (bez aplikace, data po částech do 30 MB).
// Kód hry se bere z web3d/src (s náhradou data.js), data se vyjmou ze sestaveného HTML.
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const ipad = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const web3d = path.join(ipad, '..', 'web3d');
const esbuild = createRequire(path.join(web3d, 'package.json'))('esbuild');
const safari = process.argv.includes('--safari');
const html = process.argv.slice(2).find((a) => !a.startsWith('--'));
if (!html) throw new Error('chybí cesta k technik-v-akci-3d.html');

const dist = path.join(ipad, 'dist');
const balik = path.join(dist, 'TechnikVAkci.swiftpm');
const web = safari ? path.join(dist, 'safari') : path.join(balik, 'Resources');
fs.rmSync(safari ? web : balik, { recursive: true, force: true });
fs.mkdirSync(path.join(web, 'data'), { recursive: true });
if (!safari) fs.cpSync(path.join(ipad, 'app'), balik, { recursive: true });

// data
const d = fs.readFileSync(html);
const ZNAK = '<script type="application/octet-stream" id="d-';
const data = {};
for (let i = d.indexOf(ZNAK); i >= 0; i = d.indexOf(ZNAK, i + 1)) {
  const q = d.indexOf('">', i + ZNAK.length), e = d.indexOf('</script>', q);
  const jmeno = d.toString('latin1', i + ZNAK.length, q);
  data[jmeno] = Buffer.from(d.toString('latin1', q + 2, e), 'base64');
  if (!safari) fs.writeFileSync(path.join(web, 'data', jmeno), data[jmeno]);
}
if (safari) {
  const MEZ = 30 * 1024 * 1024, casti = {};
  for (const [jmeno, b] of Object.entries(data)) {
    const n = Math.max(1, Math.ceil(b.length / MEZ));
    casti[jmeno] = [];
    for (let i = 0; i < n; i++) {
      const kus = b.subarray(i * MEZ, (i + 1) * MEZ);
      // hosting pozná obsah podle prvních bajtů a chce k němu odpovídající příponu
      const typ = kus.toString('latin1', 4, 8) === 'ftyp' ? 'mp4' : kus.readUInt32BE(0) === 0x1a45dfa3 ? 'webm' : kus.toString('latin1', 8, 12) === 'WEBP' ? 'webp' : 'wasm';   // .bin prohlížeč od hostingu nedostane (415), .wasm ano
      casti[jmeno].push(`${jmeno}${n > 1 ? '.' + i : ''}.${typ}`);
      fs.writeFileSync(path.join(web, 'data', casti[jmeno][i]), kus);
    }
  }
  fs.writeFileSync(path.join(web, 'casti.json'), JSON.stringify(casti));
}
if (!data.obsah || !data.city) throw new Error('v HTML nejsou data hry');

// seznam kapitol pro nativní nabídku
const zlib = await import('node:zlib');
const obsah = JSON.parse(zlib.gunzipSync(data.obsah));
const kapitoly = obsah.kapitoly.slice().sort((a, b) => a.poradi - b.poradi).map((k) => ({
  id: k.id, poradi: k.poradi, nazev: k.nazev, tema: k.tema, cast: k.mestska_cast.replace('Brno-', ''),
  mise: k.mise.map((m) => m.id), x: k.mise[0].misto.x, z: k.mise[0].misto.z,
}));
if (!safari) fs.writeFileSync(path.join(web, 'kapitoly.json'), JSON.stringify(kapitoly));

// kód
const kopie = path.join(dist, '_web3d');
const src = path.join(kopie, 'src');
for (const d of ['src', 'data']) fs.cpSync(path.join(web3d, d), path.join(kopie, d), { recursive: true });
fs.copyFileSync(path.join(ipad, 'web', 'data.js'), path.join(src, 'core', 'data.js'));
const spolecne = { bundle: true, format: 'iife', minify: true, write: false, target: 'safari17', legalComments: 'none', charset: 'utf8', logLevel: 'warning', nodePaths: [path.join(web3d, 'node_modules')] };
const worker = await esbuild.build({ ...spolecne, entryPoints: [path.join(src, 'world', 'worker.js')] });
const app = await esbuild.build({ ...spolecne, entryPoints: [path.join(src, 'main.js')], plugins: [{ name: 'worker', setup(b) {
  b.onResolve({ filter: /^virtual:worker$/ }, () => ({ path: 'worker', namespace: 'w' }));
  b.onLoad({ filter: /.*/, namespace: 'w' }, () => ({ contents: worker.outputFiles[0].text, loader: 'text' }));
} }] });
fs.writeFileSync(path.join(web, 'app.js'), app.outputFiles[0].text);
fs.copyFileSync(path.join(ipad, 'web', safari ? 'boot-safari.js' : 'boot.js'), path.join(web, 'boot.js'));

let stranka = fs.readFileSync(path.join(src, 'index.html'), 'utf8');
const nahrad = (co, cim) => { if (!stranka.includes(co)) throw new Error('v index.html chybí ' + co); stranka = stranka.replace(co, () => cim); };
nahrad('</style>', fs.readFileSync(path.join(ipad, 'web', 'ipad.css'), 'utf8') + '</style>');
nahrad('Celé Brno je uvnitř jednoho souboru, první spuštění chvilku trvá.', 'První spuštění chvilku trvá.');
nahrad('<!--DATA-->', '');
if (safari) nahrad('<title>Technik v akci 3D</title>', '<title>Technik v akci 3D</title>\n<meta name="claude:search" content="3D hra o elektrotechnice v ulicích Brna. Hráč chodí a jezdí po městě, plní mise a odpovídá na otázky.">\n<meta name="apple-mobile-web-app-capable" content="yes">');
nahrad('<script>/*APP*/</script>', '<script src="boot.js"></script>');
if (safari) nahrad(', viewport-fit=cover', '');
fs.writeFileSync(path.join(web, 'index.html'), stranka);
fs.rmSync(kopie, { recursive: true });
console.log(safari ? web : balik);
