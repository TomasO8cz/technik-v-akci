// Náhodní lidé do města (ue/postavy z vlákna postav: tři úrovně podrobnosti na společné kostře
// a popis v lide.json) zmenší a zabalí do _build/dav.bin: u32 délka hlavičky, JSON, data; celé gzip.
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import sharp from 'sharp';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { meshopt, textureCompress } from '@gltf-transform/functions';
import { MeshoptEncoder, MeshoptDecoder } from 'meshoptimizer';

const KOREN = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const REPO = path.dirname(KOREN);
const VETEV = 'origin/claude/project-thread-ff4htg';
const git = (cesta) => execFileSync('git', ['-C', REPO, 'show', `${VETEV}:ue/postavy/${cesta}`], { maxBuffer: 1 << 27 });

await MeshoptEncoder.ready;
await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS)
  .registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });

const chunks = [];
let offset = 0;
const pridej = (buf) => { const off = offset; chunks.push(buf); offset += buf.length; return [off, buf.length]; };

const lod = [];
for (const jm of ['lide', 'lide_l1', 'lide_l2']) {
  const doc = await io.readBinary(git(`gltf/${jm}.glb`));
  // jména sítí se nesmí sloučit ani proředit: podle nich se hledá, kdo je kdo
  await doc.transform(textureCompress({ encoder: sharp, targetFormat: 'webp', quality: 82 }), meshopt({ encoder: MeshoptEncoder, level: 'medium' }));
  const glb = Buffer.from(await io.writeBinary(doc));
  console.log(jm, (glb.length / 1024).toFixed(0), 'kB');
  lod.push(pridej(glb));
}
const data = JSON.parse(git('lide.json'));
const hlavicka = Buffer.from(JSON.stringify({ lod, data }));
const delka = Buffer.alloc(4);
delka.writeUInt32LE(hlavicka.length);
const z = zlib.gzipSync(Buffer.concat([delka, hlavicka, ...chunks]), { level: 9 });
fs.writeFileSync(path.join(KOREN, '_build', 'dav.bin'), z);
console.log(`dav.bin: ${(z.length / 1e6).toFixed(2)} MB`);
