// Kamera za hráčem/vozidlem: otáčení myší, přiblížení kolečkem, neprochází zdmi.
import * as THREE from 'three';
import { input, stisk } from '../core/input.js';
import { save } from '../core/save.js';

export class Kamera {
  constructor(camera, world) {
    this.c = camera;
    this.world = world;
    this.yaw = 0; this.pitch = 0.22;
    this.zoom = 1;
    this.ticho = 0;
    this.d = 5;
    this.cil = new THREE.Vector3();
    this.pohled = 0;                       // 0 za zády, 1 z očí / od volantu
  }
  vstup(dt) {
    if (!input.zamceno) {
      const s = 0.0045 * save.nast.citlivost * (this.veVozidle ? save.nast.kamCit : 1);
      if (input.dx || input.dy) this.ticho = 2.5;
      this.yaw += input.dx * s;
      this.pitch = Math.max(-0.45, Math.min(1.35, this.pitch + input.dy * s));
      if (input.kolecko) this.zoom = Math.max(0.45, Math.min(3, this.zoom * Math.exp(input.kolecko * 0.001)));
      if (stisk('v')) this.pohled = (this.pohled + 1) % 2;
    }
    input.dx = input.dy = input.kolecko = 0;
    this.ticho -= dt;
  }
  // pěšky: kamera se pomalu stočí za směr chůze (myš nebo prst má přednost)
  zaChuzi(dt, yaw, rychlost) {
    if (this.ticho > 0 || rychlost < 0.6 || this.pohled) return;
    const r = Math.atan2(Math.sin(yaw - this.yaw), Math.cos(yaw - this.yaw));
    if (Math.abs(r) > 2.4) return;                 // chůze proti kameře (dozadu) obraz neotáčí
    this.yaw += r * Math.min(1, dt * Math.min(1.3, rychlost * 0.35) * Math.max(0.35, Math.cos(r)));
  }
  // cíl {x,y,z}, základní vzdálenost, směr jízdy (kamera se za něj sama vrací), rychlost
  sleduj(dt, x, y, z, vzdalenost, smer, rychlost, oci) {
    const V = this.veVozidle ? save.nast : null;                    // nastavení kamery ve vozidle
    if (V) {
      if (V.kamUhel !== this.uhelMinule) { this.uhelMinule = V.kamUhel; this.pitch = V.kamUhel; }   // po nastupu a po zmene
    } else this.uhelMinule = undefined;
    if (smer !== undefined && this.ticho <= 0 && Math.abs(rychlost) > 1 && (!V || V.kamOtaceni)) {
      const cil = rychlost < -1 ? smer + Math.PI : smer;
      let r = Math.atan2(Math.sin(cil - this.yaw), Math.cos(cil - this.yaw));
      this.yaw += r * Math.min(1, dt * Math.min(3, 0.6 + Math.abs(rychlost) * 0.15));
      this.pitch += ((V ? V.kamUhel : 0.2) - this.pitch) * Math.min(1, dt * 0.8);
    }
    const c = Math.cos(this.yaw), s = Math.sin(this.yaw);
    if (this.pohled === 1 && oci) {
      let { x: ex, y: ey, z: ez } = oci;
      if (V) {                                                      // posun hlavy v kabině vůči směru vozu
        const fx = Math.cos(this.smerVozu), fz = Math.sin(this.smerVozu);
        ex += fx * V.kabVpred - fz * V.kabStranou; ez += fz * V.kabVpred + fx * V.kabStranou; ey += V.kabVyska;
      }
      this.c.position.set(ex, ey, ez);
      this.cil.set(ex + c * Math.cos(this.pitch), ey - Math.sin(this.pitch - 0.15), ez + s * Math.cos(this.pitch));
      this.c.lookAt(this.cil);
      this.zorny(72 + (V ? V.kamFov : 0));
      return;
    }
    this.zorny(58 + (V ? V.kamFov : 0));
    const D = vzdalenost * this.zoom * (V ? V.kamVzd : 1), nad = V ? V.kamVyska : 0;
    y += nad * 0.4;
    const h = Math.cos(this.pitch) * D, v = Math.sin(this.pitch) * D + nad * 0.6;
    const px = x - c * h, pz = z - s * h, py = y + v;
    // neprojít zdí
    let f = this.world.paprsek(x, z, y, px, pz, py);
    const cilD = Math.max(0.6, D * f - (f < 1 ? 0.35 : 0));
    this.d = cilD < this.d ? cilD : this.d + (cilD - this.d) * Math.min(1, dt * 4);
    const k = this.d / D;
    let ky = y + v * k;
    const zem = this.world.povrch(x - c * h * k, z - s * h * k, ky, 0.5);
    if (ky < zem + 0.35) ky = zem + 0.35;
    this.c.position.set(x - c * h * k, ky, z - s * h * k);
    this.c.lookAt(x, y + Math.min(0.4, this.d * 0.08), z);
  }
  zorny(f) { if (Math.abs(this.c.fov - f) > 0.5) { this.c.fov = f; this.c.updateProjectionMatrix(); } }
}
