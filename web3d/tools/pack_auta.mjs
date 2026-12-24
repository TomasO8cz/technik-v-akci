// 21 nejčastějších aut v Brně (vlákno dopravy, ue/auta) -> _build/auta.bin
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { weld, simplify, meshopt, prune, dedup } from '@gltf-transform/functions';
import { MeshoptEncoder, MeshoptDecoder, MeshoptSimplifier } from 'meshoptimizer';
import { execFileSync } from 'node:child_process';
import { writeFileSync, mkdirSync } from 'node:fs';
import { gzipSync } from 'node:zlib';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const koren = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const V = 'origin/claude/project-thread-1xmxfo';
const git = (p) => execFileSync('git', ['-C', koren, 'show', `${V}:${p}`], { maxBuffer: 64 << 20 });

await MeshoptEncoder.ready;
await MeshoptSimplifier.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS)
  .registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });

const katalog = JSON.parse(git('ue/auta/katalog.json'));
const materialy = JSON.parse(git('ue/auta/materialy.json'));
const auta = [];
const data = [];
let off = 0;
for (const a of katalog.auta) {
  const doc = await io.readBinary(new Uint8Array(git(`ue/auta/${a.glb}`)));
  await doc.transform(dedup(), weld(), simplify({ simplifier: MeshoptSimplifier, ratio: 0.62, error: 0.003 }),
    prune({ keepLeaves: true }), meshopt({ encoder: MeshoptEncoder, level: 'medium' }));
  const glb = Buffer.from(await io.writeBinary(doc));
  auta.push({ id: a.id, nazev: a.nazev, karoserie: a.karoserie, delka: a.delka_cm / 100, sirka: a.sirka_cm / 100,
    vyska: a.vyska_cm / 100, rozvor: a.rozvor_cm / 100, r: a.polomer_kola_cm / 100, vaha: a.vaha,
    ridic: [a.ridic_cm.x / 100, a.ridic_cm.z / 100, -a.ridic_cm.y / 100], glb: [off, glb.length] });
  data.push(glb);
  off += glb.length;
}
const hlava = Buffer.from(JSON.stringify({ barvy: katalog.barvy, materialy, auta }));
const delka = Buffer.alloc(4);
delka.writeUInt32LE(hlava.length);
const vse = Buffer.concat([delka, hlava, ...data]);
mkdirSync(path.join(koren, '_build'), { recursive: true });
writeFileSync(path.join(koren, '_build', 'auta.bin'), gzipSync(vse, { level: 9 }));
console.log(`auta: ${auta.length}, ${(vse.length / 1e6).toFixed(2)} MB, gzip ${(gzipSync(vse).length / 1e6).toFixed(2)} MB`);
