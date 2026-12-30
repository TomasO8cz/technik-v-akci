// Hráč: chůze, běh, skok, řízení auta, nastupování.
import { input, osaX, osaY, stisk, drzi } from '../core/input.js';
import { save } from '../core/save.js';
import { Fyzika } from './cars.js';

export class Hrac {
  constructor(G) {
    this.G = G;
    this.x = 0; this.y = 0; this.z = 0; this.yaw = 0;
    this.vy = 0; this.naZemi = true;
    this.rychlost = 0;
    this.rezim = 'pesky';           // pesky | auto | mhd
    this.vozidlo = null;
    this.gesto = null;              // jednorázová animace
    this.krok = 0;
  }
  async skin(id) {
    const p = await this.G.postavy.vytvor(id);
    if (this.p) this.p.zrus();
    this.p = p;
    this.G.scene.add(p.root);
    p.root.position.set(this.x, this.y, this.z);
    p.yaw = this.yaw;
  }
  postav(x, z, yaw = this.yaw) {
    this.x = x; this.z = z; this.yaw = yaw; this.vy = 0; this.naZemi = true;
    this.y = this.G.world.povrch(x, z);
    this.G.kamera.yaw = yaw;
  }
  animuj(jmeno, delka) {
    const t = delka ?? this.p?.trvani(jmeno) ?? 1;
    this.gesto = { jmeno, t };
    this.p?.hraj(jmeno, 0.2, { jednou: true });
  }

  update(dt) {
    if (this.rezim === 'pesky') this.chuze(dt);
    else if (this.rezim === 'auto') this.rizeni(dt);
    this.p?.update(dt);
  }

  chuze(dt) {
    const G = this.G, kam = G.kamera;
    let mx = osaX(), my = osaY();
    const L = Math.hypot(mx, my);
    if (L > 1) { mx /= L; my /= L; }
    const beh = drzi('shift') || (input.dotyk && L > 0.92);
    const vmax = beh ? 6.2 : 2.1;
    const cil = Math.min(1, L) * (L > 0.05 ? vmax : 0);
    this.rychlost += (cil - this.rychlost) * Math.min(1, dt * 8);
    if (L > 0.05) {
      const smer = kam.yaw + Math.atan2(mx, my);
      const r = Math.atan2(Math.sin(smer - this.yaw), Math.cos(smer - this.yaw));
      this.yaw += r * Math.min(1, dt * 12);
      this.gesto = null;
    }
    if (this.rychlost > 0.02) {
      let x = this.x + Math.cos(this.yaw) * this.rychlost * dt;
      let z = this.z + Math.sin(this.yaw) * this.rychlost * dt;
      const h = G.world.kolize(x, z, 0.32, this.y);
      if (h) { x = h.x; z = h.z; }
      for (const v of G.prekazky) {
        const q = v.vytlac(x, z, 0.32);
        if (q) { x = q.x; z = q.z; }
      }
      this.x = x; this.z = z;
    }
    const zem = G.world.povrch(this.x, this.z, this.y, 0.6);
    if (stisk('space') && this.naZemi && !input.zamceno) { this.vy = 4.3; this.naZemi = false; this.animuj('JumpStart', 0.25); }
    if (!this.naZemi) {
      this.vy -= 9.81 * dt;
      this.y += this.vy * dt;
      if (this.y <= zem) { this.y = zem; this.vy = 0; this.naZemi = true; this.animuj('JumpLand', 0.25); }
    } else if (zem < this.y - 0.7) { this.naZemi = false; this.vy = 0; }
    else this.y += (zem - this.y) * Math.min(1, dt * 14);

    const p = this.p;
    if (!p) return;
    p.root.visible = kam.pohled === 0;
    p.root.position.set(this.x, this.y, this.z);
    p.yaw = this.yaw;
    if (this.gesto) { this.gesto.t -= dt; if (this.gesto.t <= 0) this.gesto = null; }
    if (!this.gesto) {
      if (!this.naZemi) p.hraj('JumpLoop');
      else if (this.rychlost > 4.6) p.hraj('Sprint', 0.2, { rychlost: this.rychlost / 6 });
      else if (this.rychlost > 2.7) p.hraj('Run', 0.2, { rychlost: this.rychlost / 3.6 });
      else if (this.rychlost > 0.2) p.hraj('Walk', 0.2, { rychlost: Math.max(0.6, this.rychlost / 1.4) });
      else p.hraj('Idle');
    }
    // kroky
    if (this.naZemi && this.rychlost > 0.5) {
      this.krok += this.rychlost * dt;
      if (this.krok > 0.75) {
        this.krok = 0;
        G.audio.hraj(`mesto/krok_dlazba_${1 + ((Math.random() * 6) | 0)}`, { hlas: beh ? 0.9 : 0.6 });
      }
    }
  }

  // ------------------------------------------------------------ auto
  nastupAuto(v) {
    this.rezim = 'auto';
    this.vozidlo = v;
    v.obsazeno = true;
    if (!v.fyz) {
      v.fyz = new Fyzika(v.auto, this.G.world);
      v.fyz.postav(v.x, v.z, v.yaw);
    }
    this.G.audio.hraj('auto/dvere_zavrit');
    this.G.audio.hraj('auto/start', { hlas: 0.8 });
    const p = this.p;
    if (p) {
      v.auto.root.add(p.root);
      const [rx, ry, rz] = v.auto.info.ridic;
      p.root.position.set(rx, ry - 0.95, rz);
      p.root.rotation.set(0, 0, 0);
      p.hraj('Drive', 0);
      p.root.visible = true;
    }
    this.G.kamera.yaw = v.fyz.yaw;
    this.G.hud.zprava(input.dotyk ? 'Jeď joystickem, E vystoupit' : 'W/S plyn a brzda, A/D zatáčení, mezerník ruční brzda, E vystoupit', 5);
  }
  vystupAuto() {
    const v = this.vozidlo, f = v.fyz;
    if (Math.abs(f.v) > 2.5) { this.G.hud.zprava('Nejdřív zastav.', 1.5); return; }
    this.G.audio.ticho('auto:');
    this.G.audio.hraj('auto/dvere_otevrit');
    f.v = 0; f.bok = 0; f.w = 0;
    v.x = f.x; v.z = f.z; v.yaw = f.yaw;
    v.obsazeno = false;
    this.rezim = 'pesky';
    this.vozidlo = null;
    const c = Math.cos(f.yaw), s = Math.sin(f.yaw);
    const w = v.auto.info.sirka / 2 + 0.55;
    let x = f.x + s * w + c * 0.3, z = f.z - c * w + s * 0.3;
    if (this.G.world.kolize(x, z, 0.3, f.y)) { x = f.x - s * w; z = f.z + c * w; }
    this.x = x; this.z = z; this.y = this.G.world.povrch(x, z, f.y + 0.5);
    this.yaw = f.yaw;
    if (this.p) { this.G.scene.add(this.p.root); this.p.root.rotation.set(0, 0, 0); this.p.hraj('Idle', 0); }
  }
  rizeni(dt) {
    const G = this.G, v = this.vozidlo, f = v.fyz;
    const plyn = osaY(), smer = osaX();
    const naraz = f.krok(dt, plyn, smer, drzi('space'), v.vmax || 44);
    this.x = f.x; this.y = f.y; this.z = f.z; this.yaw = f.yaw;
    // srážky s ostatními vozidly
    for (const q of G.prekazky) {
      if (q.vlastnik === v) continue;
      const c = Math.cos(f.yaw), s = Math.sin(f.yaw), r = v.auto.info.sirka / 2, d = v.auto.info.delka / 2 - r;
      for (const k of [d, -d]) {
        const px = f.x + c * k, pz = f.z + s * k;
        const h = q.vytlac(px, pz, r);
        if (!h) continue;
        f.x += h.x - px; f.z += h.z - pz;
        const rychl = Math.abs(f.v);
        f.v *= 0.35;
        if (rychl > 3) this.naraz(rychl);
        q.naraz?.(rychl);
      }
    }
    if (naraz > 2) this.naraz(naraz);
    // motor podle otáček a převodů
    const kmh = Math.abs(f.v) * 3.6;
    const stupne = [0, 22, 42, 68, 96, 130, 400];
    let g = 1;
    while (kmh > stupne[g] && g < 6) g++;
    const podil = (kmh - stupne[g - 1]) / (stupne[g] - stupne[g - 1]);
    const rpm = Math.max(850, (g === 1 ? 850 : 1400) + Math.min(1, podil) * 1900 + Math.abs(plyn) * 250);
    this.rpm = this.rpm ? this.rpm + (rpm - this.rpm) * Math.min(1, dt * 6) : rpm;
    for (const [n, kl] of [[820, 'auto/motor_0820'], [1500, 'auto/motor_1500'], [2300, 'auto/motor_2300'], [3200, 'auto/motor_3200']]) {
      const vzd = Math.abs(this.rpm - n) / 800;
      G.audio.smycka('auto:' + n, kl, Math.max(0, 1 - vzd) * (0.55 + Math.abs(plyn) * 0.45), this.rpm / n);
    }
    G.audio.smycka('auto:valeni', 'auto/valeni', Math.min(1, kmh / 70));
    G.audio.smycka('auto:smyk', 'auto/smyk', Math.abs(f.bok) > 2.2 ? Math.min(1, (Math.abs(f.bok) - 2.2) / 4) : 0);
    G.audio.smycka('auto:klakson', 'auto/klakson_smycka', drzi('h') ? 1 : 0);
    if (v.auto.majak) v.auto.majak.material.emissiveIntensity = 0.4;
    if (this.p) this.p.hraj(smer < -0.3 ? 'DriveLeft' : smer > 0.3 ? 'DriveRight' : 'Drive');
    if (this.p) this.p.root.visible = G.kamera.pohled === 0;
  }
  naraz(sila) {
    const t = this.G.cas.t;
    if (t - (this.poslNaraz || 0) < 0.4) return;
    this.poslNaraz = t;
    this.G.stat?.naraz();
    this.G.audio.hraj(`auto/naraz_${sila > 11 ? 'tezky' : sila > 5 ? 'stredni' : 'lehky'}`);
  }

  oci() {
    if (this.rezim === 'auto') {
      const v = this.vozidlo, f = v.fyz, [rx, ry, rz] = v.auto.info.oko;          // oči řidiče podle kabiny modelu
      const c = Math.cos(f.yaw), s = Math.sin(f.yaw);
      return { x: f.x + c * rx - s * rz, y: f.y + ry, z: f.z + s * rx + c * rz };
    }
    return { x: this.x + Math.cos(this.yaw) * 0.15, y: this.y + 1.65, z: this.z + Math.sin(this.yaw) * 0.15 };
  }
  uloz() { save.poloha = [Math.round(this.x), Math.round(this.z), +this.yaw.toFixed(2)]; }
}
