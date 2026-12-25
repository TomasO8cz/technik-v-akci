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
  const [film, smycka, obrazek, tit] = await Promise.all([url('film', 'video/mp4'), url('filmsmycka', 'video/mp4'), url('filmobr', 'image/jpeg'), surova('filmtit')]);
  return { film, smycka, obrazek, titulky: JSON.parse(new TextDecoder().decode(tit)).titulky };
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
