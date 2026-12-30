// Zvuk: efekty a smyčky vozidel a města, hlášení zastávek po částech, dabing rozhovorů.
import { save } from './save.js';

export class Audio2 {
  constructor(zvuky, media, hlasy) {
    this.z = zvuky;
    this.hlasy = hlasy;
    this.media = new Map(media.json.map((m) => [m.jmeno, media.data.subarray(m.off, m.off + m.len)]));
    this.mediaMime = new Map(media.json.map((m) => [m.jmeno, m.mime]));
    this.ctx = null;
    this.cache = new Map();
    this.smycky = new Map();
    this.hlaseniKonec = 0;
  }

  // po prvním kliknutí/klávese (pravidla prohlížečů)
  spust() {
    if (this.ctx) { if (this.ctx.state === 'suspended') this.ctx.resume(); return; }
    const C = window.AudioContext || window.webkitAudioContext;
    if (!C) return;
    this.ctx = new C();
    this.hlavni = this.ctx.createGain();
    this.hlavni.connect(this.ctx.destination);
    this.hlasitost();
  }
  skryto(ano) {
    if (ano) { this.ctx?.suspend(); this.rec?.pause(); window.speechSynthesis?.pause(); }
    else { this.ctx?.resume(); if (this.rec && !this.rec.ended) this.rec.play().catch(() => {}); window.speechSynthesis?.resume(); }
  }
  hlasitost() { if (this.hlavni) this.hlavni.gain.value = save.nast.hlasitost; }

  buffer(klic, data) {
    let b = this.cache.get(klic);
    if (!b) {
      b = this.ctx.decodeAudioData(data.slice().buffer).catch(() => null);
      this.cache.set(klic, b);
      if (klic.startsWith('h:')) {            // hlášení zastávek jsou stovky: v paměti jen naposledy použitá
        const h = (this.hlaseniKlice ||= []);
        h.push(klic);
        if (h.length > 60) this.cache.delete(h.shift());
      }
    }
    return b;
  }
  sfxData(k) { const e = this.z.json.sfx[k]; return e ? this.z.data.subarray(e[0], e[0] + e[1]) : null; }

  async hraj(k, { hlas = 1, rychlost = 1 } = {}) {
    if (!this.ctx) return;
    const e = this.z.json.sfx[k];
    if (!e) return;
    const b = await this.buffer(k, this.sfxData(k));
    if (!b) return;
    const s = this.ctx.createBufferSource(), g = this.ctx.createGain();
    s.buffer = b; s.playbackRate.value = rychlost;
    g.gain.value = e[2] * hlas;
    s.connect(g).connect(this.hlavni);
    s.start();
  }

  // trvalá smyčka s plynulou hlasitostí a výškou; id rozliší stejné zvuky
  smycka(id, k, hlas, rychlost = 1) {
    if (!this.ctx) return;
    let s = this.smycky.get(id);
    if (s && s.k !== k) { this.zastav(id); s = null; }
    if (!s) {
      if (hlas <= 0.01) return;
      const e = this.z.json.sfx[k];
      if (!e) return;
      s = { k, g: this.ctx.createGain(), src: null, zakl: e[2] };
      s.g.gain.value = 0;
      s.g.connect(this.hlavni);
      this.smycky.set(id, s);
      this.buffer(k, this.sfxData(k)).then((b) => {
        if (!b || this.smycky.get(id) !== s) return;
        const src = this.ctx.createBufferSource();
        src.buffer = b; src.loop = true;
        if (e[3]) { src.loopStart = e[3][0]; src.loopEnd = e[3][1]; }
        src.connect(s.g);
        src.start(0, e[3] ? e[3][0] : 0);
        s.src = src;
      });
    }
    s.g.gain.setTargetAtTime(Math.max(0, hlas) * s.zakl, this.ctx.currentTime, 0.08);
    if (s.src) s.src.playbackRate.setTargetAtTime(rychlost, this.ctx.currentTime, 0.06);
  }
  zastav(id) {
    const s = this.smycky.get(id);
    if (!s) return;
    this.smycky.delete(id);
    s.g.gain.setTargetAtTime(0, this.ctx.currentTime, 0.1);
    if (s.src) { s.src.onended = () => s.g.disconnect(); s.src.stop(this.ctx.currentTime + 0.5); }
    else s.g.disconnect();
  }
  ticho(prefix) { for (const id of [...this.smycky.keys()]) if (id.startsWith(prefix)) this.zastav(id); }

  // hlášení: casti = [['spolecne','gong'], ['linky','12'], …]
  async hlaseni(casti) {
    if (!this.ctx || !save.nast.hlasy) return;
    const bufs = [];
    for (const [sk, n] of casti) {
      const e = this.z.json.hlaseni[sk]?.[n];
      if (!e) continue;
      const b = await this.buffer(`h:${sk}:${n}`, this.z.data.subarray(e[0], e[0] + e[1]));
      if (b) bufs.push(b);
    }
    let t = Math.max(this.ctx.currentTime + 0.05, this.hlaseniKonec);
    if (t - this.ctx.currentTime > 6) return;
    for (const b of bufs) {
      const s = this.ctx.createBufferSource(), g = this.ctx.createGain();
      s.buffer = b; g.gain.value = 0.8;
      s.connect(g).connect(this.hlavni);
      s.start(t);
      t += b.duration + 0.15;
    }
    this.hlaseniKonec = t + 0.3;
  }

  nahravka(klic) {
    const d = this.media.get('hlas/' + klic);
    if (d) return new Blob([d], { type: 'audio/mpeg' });
    const e = this.hlasy.idx[klic];
    if (!e) return null;
    const od = Math.floor(e[0] / 3), s = atob(this.hlasy.b64.substring(od * 4, Math.ceil((e[0] + e[1]) / 3) * 4));
    const u = new Uint8Array(e[1]);
    for (let i = 0, p = e[0] - od * 3; i < e[1]; i++) u[i] = s.charCodeAt(p + i);
    return new Blob([u], { type: 'audio/webm' });
  }

  // dabing rozhovoru
  hlas(klic, text) {
    this.ztichni();
    if (!save.nast.hlasy) return;
    const d = klic && this.nahravka(klic);
    if (d) {
      const a = new window.Audio(URL.createObjectURL(d));
      a.volume = save.nast.hlasitost;
      a.play().catch(() => {});
      this.rec = a;
    } else if (text && 'speechSynthesis' in window) {
      const h = speechSynthesis.getVoices().find((v) => v.lang.startsWith('cs'));
      if (!h) return;
      const u = new SpeechSynthesisUtterance(text.replace(/<[^>]+>/g, ''));
      u.voice = h; u.lang = 'cs-CZ'; u.volume = save.nast.hlasitost;
      speechSynthesis.speak(u);
    }
  }
  ztichni() {
    this.karta = false;
    if (this.rec) { this.rec.pause(); URL.revokeObjectURL(this.rec.src); this.rec = null; }
    if ('speechSynthesis' in window) speechSynthesis.cancel();
  }
  video(jmeno) {
    const d = this.media.get('video/' + jmeno);
    return d ? URL.createObjectURL(new Blob([d], { type: 'video/mp4' })) : null;
  }

  pip(f = 880, delka = 0.08, typ = 'sine', hlas = 0.2) {
    if (!this.ctx) return;
    const o = this.ctx.createOscillator(), g = this.ctx.createGain();
    o.type = typ; o.frequency.value = f;
    g.gain.setValueAtTime(hlas, this.ctx.currentTime);
    g.gain.exponentialRampToValueAtTime(0.001, this.ctx.currentTime + delka);
    o.connect(g).connect(this.hlavni);
    o.start(); o.stop(this.ctx.currentTime + delka + 0.02);
  }
}
