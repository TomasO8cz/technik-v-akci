// Zjednoduší a zabalí modely vozů a zastávek: _build/modely_raw -> _build/vozy.bin
// Formát: u32 délka JSON hlavičky, hlavička, pak binární data (vše dohromady gzip).
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';
import { MeshoptSimplifier, MeshoptEncoder } from 'meshoptimizer';

const KOREN = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const RAW = path.join(KOREN, '_build', 'modely_raw');
const VYSTUP = path.join(KOREN, '_build', 'vozy.bin');

await MeshoptSimplifier.ready;
await MeshoptEncoder.ready;

const chunks = [];
let offset = 0;
function pridej(typed) {
  const b = Buffer.from(typed.buffer, typed.byteOffset, typed.byteLength);
  const pad = (4 - (b.length % 4)) % 4;
  const off = offset;
  chunks.push(b);
  if (pad) chunks.push(Buffer.alloc(pad));
  offset += b.length + pad;
  return off;
}

let trisIn = 0, trisOut = 0;

function zpracuj(jmeno, ratio, chyba) {
  const meta = JSON.parse(fs.readFileSync(path.join(RAW, jmeno + '.json')));
  const bin = fs.readFileSync(path.join(RAW, jmeno + '.bin'));
  const casti = [];
  for (const c of meta.casti) {
    const ab = bin.buffer.slice(bin.byteOffset + c.off, bin.byteOffset + c.off + c.v * 24 + c.i * 4 + (c.w ? c.v * 4 : 0));
    const vaha = c.w ? new Float32Array(ab, c.v * 24 + c.i * 4, c.v) : null;
    const pos = new Float32Array(ab, 0, c.v * 3);
    const nor = new Float32Array(ab, c.v * 12, c.v * 3);
    const ind = new Uint32Array(ab, c.v * 24, c.i);
    trisIn += c.i / 3;
    let out = ind;
    if (c.i > 90 && ratio < 1) {
      const cil = Math.max(36, Math.floor((c.i * ratio) / 3) * 3);
      [out] = MeshoptSimplifier.simplifyWithAttributes(ind, pos, 3, nor, 3, [0.35, 0.35, 0.35], null, cil, chyba, ['ErrorAbsolute']);
    }
    trisOut += out.length / 3;
    if (!out.length) continue;
    // přeuspořádání vrcholů (menší soubor, rychlejší vykreslení)
    const kopie = new Uint32Array(out);
    const [remap, pocet] = MeshoptEncoder.reorderMesh(kopie, true, false);
    const P = new Int16Array(pocet * 3), N = new Int8Array(pocet * 4), U = vaha && new Uint8Array(pocet);
    for (let i = 0; i < c.v; i++) {
      const j = remap[i];
      if (j === 0xffffffff) continue;
      for (let k = 0; k < 3; k++) {
        P[j * 3 + k] = Math.max(-32767, Math.min(32767, Math.round(pos[i * 3 + k] * 500)));
        N[j * 4 + k] = Math.round(nor[i * 3 + k] * 127);
      }
      if (U) U[j] = Math.round(Math.max(0, Math.min(1, vaha[i])) * 255);
    }
    const I = pocet <= 65535 ? Uint16Array.from(kopie) : kopie;
    casti.push({ kolo: c.kolo, mat: c.mat, v: pocet, i: I.length, p: pridej(P), n: pridej(N), t: pridej(I), w: I.BYTES_PER_ELEMENT, ...(U && { u: pridej(U) }) });
  }
  return { casti, kola: meta.kola, dvere: meta.dvere };
}

const katalog = JSON.parse(fs.readFileSync(path.join(RAW, 'vozy_katalog.json')));
const materialy = JSON.parse(fs.readFileSync(path.join(RAW, 'vozy_materialy.json')));
// ---------------------------------------------------------------- díly zblízka
// souřadnice Unrealu (cm, Y doprava, Z nahoru) -> web (m, y nahoru, z doprava)
const xyz = (p) => [p[0] / 100, p[2] / 100, p[1] / 100];
const DET = { kar: [0.36, 0.008], int: [0.65, 0.005], sklo: [1, 0], dv: [0.5, 0.005], mech: [1, 0], dily: [0.4, 0.006] };
const dily = {};
function dil(cesta) {
  const j = path.basename(cesta, '.fbx');
  if (!dily[j]) {
    const typ = /_kar$/.test(j) ? 'kar' : /_int$/.test(j) ? 'int' : /_sklo$/.test(j) ? 'sklo' : /_dv\d+$/.test(j) ? 'dv' : /_mech\d+$/.test(j) ? 'mech' : 'dily';
    dily[j] = zpracuj('det_' + j, ...DET[typ]).casti;
  }
  return j;
}
const detail = (d) => ({
  kar: dil(d.karoserie), sklo: dil(d.skla), int: dil(d.interier),
  kola: (d.kola || []).map((k) => ({ d: dil(k.fbx), p: xyz(k.poloha_cm), r: k.polomer_cm / 100, ridici: !!k.ridici, podvozek: k.podvozek ?? -1 })),
  podvozky: (d.podvozky || []).map((q) => ({ d: dil(q.fbx), p: xyz(q.poloha_cm) })),
  dvere: (d.dvere || []).map((q) => ({
    strana: q.strana, x0: q.x_cm[0] / 100, x1: q.x_cm[1] / 100,
    kridla: q.kridla.map((k) => ({ d: dil(k.fbx), p: xyz(k.poloha_cm), o: k.otevreni.map((o) => [o.t, ...xyz(o.posun_cm), o.yaw]) })),
  })),
});
const razeni = (r) => r && r.map((q) => ({ ...q, ...(q.body_cm && { body_cm: q.body_cm.map((x) => x / 100) }), ...(q.bod_cm !== undefined && { bod_cm: q.bod_cm / 100 }) }));
const pohyb = JSON.parse(fs.readFileSync(path.join(RAW, 'vozy_pohyb.json')));
const linky = JSON.parse(fs.readFileSync(path.join(RAW, 'vozy_linky.json')));

const vozy = katalog.map((v) => ({
  id: v.id, typ: v.typ, nazev: v.nazev, delka: v.delka_cm / 100, obousmerna: !!v.obousmerna,
  vaha: Math.max(1, v.pocet_2025 || 1), sprahly: v.delka_se_sprahly_cm ? v.delka_se_sprahly_cm / 100 : 0,
  dispC: v.displej_celo, dispB: v.displej_bok,
  clanky: v.clanky.map((c, i) => ({
    delka: c.delka_cm / 100, mezera: (c.mezera_cm || 0) / 100,
    osy: (c.podvozky_x_cm || c.napravy_x_cm || []).map((x) => x / 100),
    model: zpracuj(`vuz_${v.id}_${i}`, 0.18, 0.02),
    det: detail(c.detail),
  })),
  klouby: (v.klouby || []).map((k) => ({ a: k.clanky[0], b: k.clanky[1], xa: k.osa_predni_cm[0] / 100, xb: k.osa_zadni_cm[0] / 100, mech: dil(k.mech) })),
  razeni: razeni(v.razeni),
  pohyb: pohyb[v.id],
}));

let zast = [], zmat = {};
if (fs.existsSync(path.join(RAW, 'zast_katalog.json'))) {
  const kat = JSON.parse(fs.readFileSync(path.join(RAW, 'zast_katalog.json')));
  zmat = JSON.parse(fs.readFileSync(path.join(RAW, 'zast_materialy.json')));
  zast = kat.filter((k) => fs.existsSync(path.join(RAW, `zast_${k.id}.json`))).map((k) => ({
    id: k.id, texty: k.texty || [], rozmer: k.rozmer_cm, model: zpracuj(`zast_${k.id}`, 0.8, 0.004),
  }));
}

const soupravy = Object.fromEntries(Object.entries(linky.linky).map(([k, l]) => [k, { typ: l.typ, vsedni: l.soupravy, svatek: l.svatek }]));
const hlavicka = Buffer.from(JSON.stringify({ vozy, materialy, zastavky: zast, zmaterialy: zmat, dily, linky: soupravy, mezera: (linky.mezera_dvojice_cm?.hodnota ?? 120) / 100 }));
const delka = Buffer.alloc(4);
delka.writeUInt32LE(hlavicka.length);
const pad = Buffer.alloc((4 - ((4 + hlavicka.length) % 4)) % 4);
const vse = Buffer.concat([delka, hlavicka, pad, ...chunks]);
const z = zlib.gzipSync(vse, { level: 9 });
fs.writeFileSync(VYSTUP, z);
console.log(`vozy.bin: ${(z.length / 1e6).toFixed(2)} MB (bez komprese ${(vse.length / 1e6).toFixed(1)} MB), trojúhelníky ${trisIn} -> ${trisOut}`);
