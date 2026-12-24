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
    mhd, obsah, zast, media: hlavickaData(media), zvuky: hlavickaData(zvuky), sit,
  };
}
