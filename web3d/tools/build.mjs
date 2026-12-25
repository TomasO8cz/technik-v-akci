// Složí jeden samostatný soubor dist/technik-v-akci-3d.html (kód + všechna data jako base64).
import * as esbuild from 'esbuild';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const p = (...a) => path.join(root, ...a);
const DATA = { film: 'film.mp4', filmsmycka: 'film_smycka.mp4', filmobr: 'film.jpg', filmtit: 'film.json', city: 'city.bin', tiles: 'tiles.bin', tilesidx: 'tiles.json', vozy: 'vozy.bin', auta: 'auta.bin', postavy: 'postavy.bin', dav: 'dav.bin', mhd: 'mhd.bin', obsah: 'obsah.bin', zast: 'zast.bin', media: 'media.bin', zvuky: 'zvuky.bin', sit: 'sit.bin', hlasyidx: 'hlasy.json', hlasy: 'hlasy.bin', filmyidx: 'filmy.json', filmy: 'filmy.bin' };
const min = !process.argv.includes('--debug');
const spolecne = { bundle: true, format: 'iife', minify: min, write: false, target: 'es2022', legalComments: 'none', charset: 'utf8', logLevel: 'warning' };

const worker = await esbuild.build({ ...spolecne, entryPoints: [p('src/world/worker.js')] });
const plugin = {
  name: 'worker',
  setup(b) {
    b.onResolve({ filter: /^virtual:worker$/ }, () => ({ path: 'worker', namespace: 'w' }));
    b.onLoad({ filter: /.*/, namespace: 'w' }, () => ({ contents: worker.outputFiles[0].text, loader: 'text' }));
  },
};
const app = await esbuild.build({ ...spolecne, entryPoints: [p('src/main.js')], plugins: [plugin] });

const sablona = fs.readFileSync(p('src/index.html'), 'utf8');
const kod = app.outputFiles[0].text.replace(/<\/script/gi, '<\\/script').replace(/<!--/g, '<\\!--');
const [hlava, pata] = sablona.split('<!--DATA-->');

fs.mkdirSync(p('dist'), { recursive: true });
const cil = p('dist/technik-v-akci-3d.html');
const fd = fs.openSync(cil, 'w');
fs.writeSync(fd, hlava);
for (const [jmeno, soubor] of Object.entries(DATA)) {
  fs.writeSync(fd, `<script type="application/octet-stream" id="d-${jmeno}">`);
  fs.writeSync(fd, fs.readFileSync(p('_build', soubor)).toString('base64'));
  fs.writeSync(fd, '</script>\n');
}
fs.writeSync(fd, pata.replace('/*APP*/', () => kod));
fs.closeSync(fd);
console.log(`${cil}: ${(fs.statSync(cil).size / 1e6).toFixed(1)} MB (kód ${(kod.length / 1e6).toFixed(2)} MB)`);
