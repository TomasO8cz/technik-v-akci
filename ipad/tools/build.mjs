// Složí projekt pro Swift Playgrounds: node ipad/tools/build.mjs <sestavena-hra.html>
// Kód hry se bere z web3d/src (s náhradou data.js), data se vyjmou ze sestaveného HTML.
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const ipad = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const web3d = path.join(ipad, '..', 'web3d');
const esbuild = createRequire(path.join(web3d, 'package.json'))('esbuild');
const html = process.argv[2];
if (!html) throw new Error('chybí cesta k technik-v-akci-3d.html');

const dist = path.join(ipad, 'dist');
const balik = path.join(dist, 'TechnikVAkci.swiftpm');
const web = path.join(balik, 'Resources');
fs.rmSync(dist, { recursive: true, force: true });
fs.mkdirSync(path.join(web, 'data'), { recursive: true });
fs.cpSync(path.join(ipad, 'app'), balik, { recursive: true });

// data
const d = fs.readFileSync(html);
const ZNAK = '<script type="application/octet-stream" id="d-';
const data = {};
for (let i = d.indexOf(ZNAK); i >= 0; i = d.indexOf(ZNAK, i + 1)) {
  const q = d.indexOf('">', i + ZNAK.length), e = d.indexOf('</script>', q);
  const jmeno = d.toString('latin1', i + ZNAK.length, q);
  data[jmeno] = Buffer.from(d.toString('latin1', q + 2, e), 'base64');
  fs.writeFileSync(path.join(web, 'data', jmeno), data[jmeno]);
}
if (!data.obsah || !data.city) throw new Error('v HTML nejsou data hry');

// seznam kapitol pro nativní nabídku
const zlib = await import('node:zlib');
const obsah = JSON.parse(zlib.gunzipSync(data.obsah));
const kapitoly = obsah.kapitoly.slice().sort((a, b) => a.poradi - b.poradi).map((k) => ({
  id: k.id, poradi: k.poradi, nazev: k.nazev, tema: k.tema, cast: k.mestska_cast.replace('Brno-', ''),
  mise: k.mise.map((m) => m.id), x: k.mise[0].misto.x, z: k.mise[0].misto.z,
}));
fs.writeFileSync(path.join(web, 'kapitoly.json'), JSON.stringify(kapitoly));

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
fs.copyFileSync(path.join(ipad, 'web', 'boot.js'), path.join(web, 'boot.js'));

let stranka = fs.readFileSync(path.join(src, 'index.html'), 'utf8');
const nahrad = (co, cim) => { if (!stranka.includes(co)) throw new Error('v index.html chybí ' + co); stranka = stranka.replace(co, () => cim); };
nahrad('</style>', fs.readFileSync(path.join(ipad, 'web', 'ipad.css'), 'utf8') + '</style>');
nahrad('Celé Brno je uvnitř jednoho souboru, první spuštění chvilku trvá.', 'První spuštění chvilku trvá.');
nahrad('<!--DATA-->', '');
nahrad('<script>/*APP*/</script>', '<script src="boot.js"></script>');
fs.writeFileSync(path.join(web, 'index.html'), stranka);
fs.rmSync(kopie, { recursive: true });
console.log(balik);
