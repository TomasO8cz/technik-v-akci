// 21 nejčastějších aut v Brně s kabinami a kamiony Scania (vlákno dopravy, ue/auta) -> _build/auta.bin
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { weld, simplifyPrimitive, meshopt, prune } from '@gltf-transform/functions';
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
const nakl = JSON.parse(git('ue/auta/nakladni/kamiony.json'));
const data = [];
let off = 0;
const m = (v) => +(v / 100).toFixed(3);
const bod = (p) => [m(p.x), m(p.z), m(-p.y)];          // katalog má y doleva, web má z doprava

// interiér, volant a ručička se nezjednodušují (drobné díly by zmizely)
async function zabal(soubor) {
  const doc = await io.readBinary(new Uint8Array(git(soubor)));
  await doc.transform(weld());
  const hotove = new Set();
  for (const n of doc.getRoot().listNodes()) {
    if (/^(interier|volant|rucicka)$/.test(n.getName()) || !n.getMesh()) continue;
    for (const p of n.getMesh().listPrimitives()) {
      if (hotove.has(p)) continue;
      hotove.add(p);
      simplifyPrimitive(p, { simplifier: MeshoptSimplifier, ratio: 0.62, error: 0.003 });
    }
  }
  await doc.transform(prune({ keepLeaves: true }), meshopt({ encoder: MeshoptEncoder, level: 'medium' }));
  const glb = Buffer.from(await io.writeBinary(doc));
  const kde = [off, glb.length];
  data.push(glb);
  off += glb.length;
  return kde;
}
const spolecne = async (a, cesta) => {
  const zadni = a.kola.filter((k) => !k.ridi), predni = a.kola.filter((k) => k.ridi);
  const prumer = (l) => l.reduce((s, k) => s + k.x, 0) / l.length;
  const k = a.kabina;
  return { id: a.id, nazev: a.nazev, delka: m(a.delka_cm), sirka: m(a.sirka_cm), vyska: m(a.vyska_cm),
    rozvor: a.rozvor_cm ? m(a.rozvor_cm) : predni.length ? m(prumer(predni) - prumer(zadni)) : 0,
    r: m(a.polomer_kola_cm || a.kola[0].polomer_cm), vaha: a.vaha,
    kola: a.kola.map((q) => ({ n: q.nazev, r: m(q.polomer_cm || a.polomer_kola_cm), ridi: !!q.ridi })),
    ...(k && { ridic: a.ridic_cm ? bod(a.ridic_cm) : [m(k.oko_cm.x), m(k.oko_cm.z) - 0.72, m(-k.oko_cm.y)],
      oko: bod(k.oko_cm), volant: { p: bod(k.volant), sklon: k.volant.sklon },
      rucicka: { p: bod(k.rucicka), sklon: k.rucicka.sklon, uhel0: k.rucicka.uhel_0, uhelMax: k.rucicka.uhel_max, max: k.rucicka.max_kmh } }),
    glb: await zabal(cesta) };
};
const auta = [], kamiony = [], navesy = [];
for (const a of katalog.auta) auta.push(await spolecne(a, `ue/auta/${a.glb}`));
for (const a of nakl.kamiony) kamiony.push({ ...(await spolecne(a, `ue/auta/nakladni/${a.glb}`)), druh: a.druh, tocnice: a.tocnice_cm ? m(a.tocnice_cm.x) : null });
for (const a of nakl.navesy) navesy.push({ ...(await spolecne(a, `ue/auta/nakladni/${a.glb}`)), cep: m(a.cep_cm.x), cepNaprava: m(a.cep_k_naprave_cm) });
const hlava = Buffer.from(JSON.stringify({ barvy: katalog.barvy, materialy, auta, kamiony, navesy, barvyKamionu: nakl.barvy, plachty: nakl.plachty }));
const delka = Buffer.alloc(4);
delka.writeUInt32LE(hlava.length);
const vse = Buffer.concat([delka, hlava, ...data]);
mkdirSync(path.join(koren, '_build'), { recursive: true });
writeFileSync(path.join(koren, '_build', 'auta.bin'), gzipSync(vse, { level: 9 }));
console.log(`auta: ${auta.length}, kamionů ${kamiony.length}, návěsů ${navesy.length}, ${(vse.length / 1e6).toFixed(2)} MB, gzip ${(gzipSync(vse).length / 1e6).toFixed(2)} MB`);
