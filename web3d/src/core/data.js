// Data zabalená v HTML jako base64 (viz tools/build.mjs).
import { gunzip, hlavickaData } from './bin.js';

async function surova(jmeno) {
  const el = document.getElementById('d-' + jmeno);
  const b64 = el.textContent;
  el.textContent = '';
  try {
    const r = await fetch('data:application/octet-stream;base64,' + b64);
    return new Uint8Array(await r.arrayBuffer());
  } catch {
    const s = atob(b64), u = new Uint8Array(s.length);
    for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i);
    return u;
  }
}
// úvodní scéna: potřebuje se hned, ještě před ostatními daty; adresy platí po celou dobu (znovu z nabídky)
export async function nactiFilm() {
  const url = async (jmeno, type) => URL.createObjectURL(new Blob([await surova(jmeno)], { type }));
  return { smycka: await url('filmsmycka', 'video/mp4') };
}
// úvody kapitol se z base64 vyřezávají po jednom, až když na kapitolu dojde
export function nactiFilmyKapitol() {
  const text = (id) => { const el = document.getElementById(id); if (!el) return null; const t = el.textContent; el.textContent = ''; return t; };
  const bajty = (b64) => { const s = atob(b64), u = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); return u; };
  const i = text('d-filmyidx'), b64 = text('d-filmy');
  if (!i || !b64) return { filmy: {}, klienti: [], zdroje: () => null };
  const { filmy, klienti } = JSON.parse(new TextDecoder().decode(bajty(i)));
  const url = ([off, len], type) => URL.createObjectURL(new Blob([bajty(b64.substring((off / 3) * 4, Math.ceil((off + len) / 3) * 4)).subarray(0, len)], { type }));
  return { filmy, klienti, zdroje: (id) => filmy[id] && { film: url(filmy[id].film, 'video/mp4'), obrazek: url(filmy[id].obrazek, 'image/jpeg'), titulky: filmy[id].titulky } };
}
// studijní zápisy: text, obrázky i PDF a Word se rozbalují až na požádání
export function nactiZapisnik() {
  const text = (id) => { const el = document.getElementById(id); if (!el) return null; const t = el.textContent; el.textContent = ''; return t; };
  const bajty = (b64) => { const s = atob(b64), u = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); return u; };
  const i = text('d-zapidx'), b64 = text('d-zapis');
  if (!i || !b64) return null;
  const { kapitoly, obrazky } = JSON.parse(new TextDecoder().decode(bajty(i)));
  const kus = ([off, len]) => bajty(b64.substring((off / 3) * 4, Math.ceil((off + len) / 3) * 4)).subarray(0, len);
  const url = (o, type) => URL.createObjectURL(new Blob([kus(o)], { type }));
  const obr = new Map();
  return {
    zapis: (id) => kapitoly[id] && JSON.parse(new TextDecoder().decode(kus(kapitoly[id].text))),
    obrazek: (jm) => { if (!obr.has(jm) && obrazky[jm]) obr.set(jm, url(obrazky[jm], 'image/webp')); return obr.get(jm); },
    soubor: (id, druh) => url(kapitoly[id][druh], druh === 'pdf' ? 'application/pdf' : 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'),
  };
}
// namluvené repliky se rozbalují až po jedné, když zazní
function hlasy() {
  const text = (id) => { const el = document.getElementById(id); const t = el.textContent; el.textContent = ''; return t; };
  return { idx: JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(text('d-hlasyidx')), (c) => c.charCodeAt(0)))), b64: text('d-hlasy') };
}
const json = async (j) => JSON.parse(new TextDecoder().decode(await gunzip(await surova(j))));

export async function nactiData(prubeh) {
  const kroky = [];
  const krok = (nazev, p) => p.then((v) => { kroky.push(nazev); prubeh(kroky.length / 13, nazev); return v; });
  const [city, tiles, tilesIdx, vozy, auta, postavy, dav, mhd, obsah, zast, media, zvuky, sit] = await Promise.all([
    krok('město', surova('city').then(gunzip)),
    krok('dlaždice mapy', surova('tiles')),
    krok('rejstřík mapy', surova('tilesidx').then((u) => JSON.parse(new TextDecoder().decode(u)))),
    krok('vozy DPMB', surova('vozy').then(gunzip)),
    krok('auta', surova('auta').then(gunzip)),
    krok('postavy', surova('postavy').then(gunzip)),
    krok('lidé ve městě', surova('dav').then(gunzip)),
    krok('jízdní řády', json('mhd')),
    krok('učivo', json('obsah')),
    krok('zastávky', json('zast')),
    krok('nahrávky', surova('media')),
    krok('zvuky', surova('zvuky')),
    krok('silnice', json('sit')),
  ]);
  return {
    city, tiles, tilesIdx,
    vozy: hlavickaData(vozy, true), auta: hlavickaData(auta), postavy: hlavickaData(postavy), dav: hlavickaData(dav),
    mhd, obsah, zast, hlasy: hlasy(), media: hlavickaData(media), zvuky: hlavickaData(zvuky), sit,
  };
}
