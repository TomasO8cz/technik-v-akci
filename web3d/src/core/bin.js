// Čtení binárních formátů z tools/build_map.py (LEB128, zigzag, lomené čáry) a rozbalení gzip.

export class Reader {
  constructor(u8) {
    this.u = u8;
    this.d = new DataView(u8.buffer, u8.byteOffset, u8.byteLength);
    this.p = 0;
  }
  u8() { return this.u[this.p++]; }
  u16() { const v = this.d.getUint16(this.p, true); this.p += 2; return v; }
  u32() { const v = this.d.getUint32(this.p, true); this.p += 4; return v; }
  i32() { const v = this.d.getInt32(this.p, true); this.p += 4; return v; }
  f32() { const v = this.d.getFloat32(this.p, true); this.p += 4; return v; }
  var() {
    let v = 0, s = 1, b;
    do { b = this.u[this.p++]; v += (b & 0x7f) * s; s *= 128; } while (b & 0x80);
    return v;
  }
  svar() { const v = this.var(); return v % 2 ? -(v + 1) / 2 : v / 2; }
  // lomená čára: počet bodů, pak rozdíly po složkách; výsledek Float64 vynásobený měřítky
  cara(k) {
    const n = this.var();
    const out = new Array(n * k);
    const prev = new Array(k).fill(0);
    for (let i = 0; i < n; i++) {
      for (let j = 0; j < k; j++) {
        prev[j] += this.svar();
        out[i * k + j] = prev[j];
      }
    }
    return out;
  }
  text() {
    const n = this.u8();
    const t = new TextDecoder().decode(this.u.subarray(this.p, this.p + n));
    this.p += n;
    return t;
  }
  bytes(n) { const s = this.u.subarray(this.p, this.p + n); this.p += n; return s; }
}

export async function gunzip(u8) {
  const s = new Blob([u8]).stream().pipeThrough(new DecompressionStream('gzip'));
  return new Uint8Array(await new Response(s).arrayBuffer());
}

// soubor "u32 délka hlavičky, JSON, data"
export function hlavickaData(u8, zarovnat = false) {
  const L = new DataView(u8.buffer, u8.byteOffset).getUint32(0, true);
  const json = JSON.parse(new TextDecoder().decode(u8.subarray(4, 4 + L)));
  let off = 4 + L;
  if (zarovnat) off = (off + 3) & ~3;
  return { json, data: u8.subarray(off) };
}
