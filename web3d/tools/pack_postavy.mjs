// Postavy, animace a nářadí z ue/postavy/gltf (vlákno postav) zmenší pro jeden HTML soubor
// a zabalí do _build/postavy.bin: u32 délka hlavičky, JSON, data; celé gzip.
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import sharp from 'sharp';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { dedup, prune, weld, simplify, resample, meshopt, quantize, textureCompress } from '@gltf-transform/functions';
import { MeshoptSimplifier, MeshoptEncoder, MeshoptDecoder } from 'meshoptimizer';

const KOREN = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const REPO = path.dirname(KOREN);
const VETEV = 'origin/claude/project-thread-ff4htg';
const git = (cesta) => execFileSync('git', ['-C', REPO, 'show', `${VETEV}:ue/postavy/${cesta}`], { maxBuffer: 1 << 27 });

await MeshoptSimplifier.ready;
await MeshoptEncoder.ready;
await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS)
  .registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });

const chunks = [];
let offset = 0;
const pridej = (buf) => { const off = offset; chunks.push(buf); offset += buf.length; return [off, buf.length]; };

const trojuhelniky = (doc) => doc.getRoot().listMeshes().reduce((s, m) => s + m.listPrimitives()
  .reduce((t, p) => t + (p.getIndices() ? p.getIndices().getCount() : p.getAttribute('POSITION').getCount()) / 3, 0), 0);

async function zmensi(data, cil, textura) {
  const doc = await io.readBinary(data);
  const tris = trojuhelniky(doc);
  await doc.transform(dedup(), weld(), simplify({ simplifier: MeshoptSimplifier, ratio: Math.min(1, cil / tris), error: 0.006 }),
    prune({ keepLeaves: true }),
    textureCompress({ encoder: sharp, targetFormat: 'webp', resize: [textura, textura], quality: 80 }),
    quantize({ quantizeNormal: 8, quantizeTexcoord: 12 }), meshopt({ encoder: MeshoptEncoder, level: 'high' }));
  return Buffer.from(await io.writeBinary(doc));
}

const katalog = JSON.parse(git('katalog.json'));
const animace = JSON.parse(git('animace/animace.json'));
const postavy = [];
const dav = ['technik', 'technicka', 'ucitel', 'makerka', 'sitar', 'vanocni', 'elektrikar', 'revizni', 'solar', 'ridicka', 'energetik', 'volt', 'budoucnost', 'robot'];
// postavy příběhu (Marta, Viktor): neprodávají se, ve hře stojí jen u misí a v rozhovorech
const npc = JSON.parse(git('npc.json')).map((s) => ({ ...s, npc: true }));
for (const s of [...katalog, ...npc]) {
  const jm = 'SK_' + path.basename(s.mesh, '.fbx').replace(/^SK_/, '');
  const glb = await zmensi(git(`gltf/${jm}.glb`), 14000, 512);
  const obr = git(s.nahled);
  const nahled = await sharp(obr).resize(300, 400, { fit: 'inside' }).webp({ quality: 78 }).toBuffer();
  const portret = await sharp(obr).extract({ left: 268, top: 110, width: 200, height: 200 }).resize(128, 128).webp({ quality: 80 }).toBuffer();
  const p = { id: s.id, nazev: s.nazev, popis: s.popis, cena: s.cena, vzacnost: s.vzacnost, glb: pridej(glb), nahled: pridej(nahled), portret: pridej(portret) };
  if (s.npc) p.npc = true;
  if (dav.includes(s.id) || s.npc) p.dav = pridej(await zmensi(git(`gltf/${jm}_dav.glb`), 4500, 256));
  postavy.push(p);
  console.log(s.id, (glb.length / 1024).toFixed(0), 'kB');
}

// animace: jen kostra a klíče
const doc = await io.readBinary(git('gltf/animace.glb'));
for (const node of doc.getRoot().listNodes()) { node.setMesh(null); node.setSkin(null); }
await doc.transform(resample({ tolerance: 0.002 }), prune({ keepLeaves: true }), meshopt({ encoder: MeshoptEncoder, level: 'medium' }));
const aglb = Buffer.from(await io.writeBinary(doc));
console.log('animace', (aglb.length / 1024).toFixed(0), 'kB');
const rek = await io.readBinary(git('gltf/rekvizity.glb'));
await rek.transform(dedup(), weld(), textureCompress({ encoder: sharp, targetFormat: 'webp', resize: [256, 256] }),
  quantize(), meshopt({ encoder: MeshoptEncoder }));
const rglb = Buffer.from(await io.writeBinary(rek));
console.log('rekvizity', (rglb.length / 1024).toFixed(0), 'kB');

const hlavicka = Buffer.from(JSON.stringify({ postavy, animace, anim: pridej(aglb), rekvizity: pridej(rglb) }));
const delka = Buffer.alloc(4);
delka.writeUInt32LE(hlavicka.length);
const z = zlib.gzipSync(Buffer.concat([delka, hlavicka, ...chunks]), { level: 9 });
fs.writeFileSync(path.join(KOREN, '_build', 'postavy.bin'), z);
console.log(`postavy.bin: ${(z.length / 1e6).toFixed(2)} MB`);
