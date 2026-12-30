// Náhrada web3d/src/core/data.js pro iPad: data nejsou v HTML jako base64, ale v souborech data/*.
import { gunzip, hlavickaData } from './bin.js';

export async function bajty(jmeno) {
  if (window.__soubor) return window.__soubor(jmeno);     // verze pro Safari (boot-safari.js)
  const r = await fetch('data/' + jmeno);
  if (!r.ok) throw new Error('chybí soubor dat ' + jmeno);
  return new Uint8Array(await r.arrayBuffer());
}
const text = (u) => new TextDecoder().decode(u);
const blob = (u, type) => URL.createObjectURL(new Blob([u], { type }));

export async function nactiFilm() {
  return { smycka: blob(await bajty('filmsmycka'), 'video/mp4') };
}
// následující dvě funkce hra volá bez čekání, soubory proto předem načte boot.js do window.__data
export function nactiFilmyKapitol() {
  const d = window.__data;
  const { filmy, klienti } = JSON.parse(text(d.filmyidx));
  const url = ([off, len], type) => blob(d.filmy.subarray(off, off + len), type);
  return { filmy, klienti, zdroje: (id) => filmy[id] && { film: url(filmy[id].film, 'video/mp4'), obrazek: url(filmy[id].obrazek, 'image/jpeg'), titulky: filmy[id].titulky } };
}
export function nactiZapisnik() {
  const d = window.__data;
  const { kapitoly, obrazky } = JSON.parse(text(d.zapidx));
  const kus = ([off, len]) => d.zapis.subarray(off, off + len);
  const obr = new Map();
  return {
    zapis: (id) => kapitoly[id] && JSON.parse(text(kus(kapitoly[id].text))),
    obrazek: (jm) => { if (!obr.has(jm) && obrazky[jm]) obr.set(jm, blob(kus(obrazky[jm]), 'image/webp')); return obr.get(jm); },
    soubor: (id, druh) => blob(kus(kapitoly[id][druh]), druh === 'pdf' ? 'application/pdf' : 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'),
  };
}
// hra si z nahrávek vyřezává base64; místo jednoho dlouhého řetězce se převede jen žádaný kus
async function hlasy() {
  const [idx, u] = await Promise.all([bajty('hlasyidx'), bajty('hlasy')]);
  const substring = (a, b) => {
    const k = u.subarray((a / 4) * 3, (b / 4) * 3);
    let s = '';
    for (let i = 0; i < k.length; i += 0x8000) s += String.fromCharCode.apply(null, k.subarray(i, i + 0x8000));
    return btoa(s);
  };
  return { idx: JSON.parse(text(idx)), b64: { substring } };
}
const json = async (j) => JSON.parse(text(await gunzip(await bajty(j))));

export async function nactiData(prubeh) {
  let hotovo = 0;
  const krok = (nazev, p) => p.then((v) => { prubeh(++hotovo / 13, nazev); return v; });
  const [city, tiles, tilesIdx, vozy, auta, postavy, dav, mhd, obsah, zast, media, zvuky, sit] = await Promise.all([
    krok('město', bajty('city').then(gunzip)),
    krok('dlaždice mapy', bajty('tiles')),
    krok('rejstřík mapy', bajty('tilesidx').then((u) => JSON.parse(text(u)))),
    krok('vozy DPMB', bajty('vozy').then(gunzip)),
    krok('auta', bajty('auta').then(gunzip)),
    krok('postavy', bajty('postavy').then(gunzip)),
    krok('lidé ve městě', bajty('dav').then(gunzip)),
    krok('jízdní řády', json('mhd')),
    krok('učivo', json('obsah')),
    krok('zastávky', json('zast')),
    krok('nahrávky', bajty('media')),
    krok('zvuky', bajty('zvuky')),
    krok('silnice', json('sit')),
  ]);
  return {
    city, tiles, tilesIdx,
    vozy: hlavickaData(vozy, true), auta: hlavickaData(auta), postavy: hlavickaData(postavy), dav: hlavickaData(dav),
    mhd, obsah, zast, hlasy: await hlasy(), media: hlavickaData(media), zvuky: hlavickaData(zvuky), sit,
  };
}
