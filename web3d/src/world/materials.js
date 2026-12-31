// Materiály světa. Fasády (okna, večer svítí), vozovky se značením a koleje se kreslí v shaderu.
import * as THREE from 'three';
import { USPORNE } from '../core/vykon.js';

export const U = { noc: { value: 0 }, mokro: { value: 0 }, jas: { value: 1 } };
// bez grafické karty se nepočítá osvětlení: barvy se jen ztmaví podle denní doby
const Matny = USPORNE ? THREE.MeshBasicMaterial : THREE.MeshLambertMaterial;

const HS = 'float hs(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453);}\n';

function uprav(mat, { atributy = '', varying = '', prirazeni = '', fragment = '', barva = '', emise = '', uniform = {}, steny = false }) {
  if (USPORNE) {
    // místo světel: jas podle dne, u domů ještě podle směru stěny; svítící okna se přičtou k barvě
    uniform = { ...uniform, uJas: U.jas };
    fragment += '\nuniform float uJas;\n';
    barva += steny ? '\n  diffuseColor.rgb *= uJas * vStin; diffuseColor.rgb += emis;' : '\n  diffuseColor.rgb *= uJas;';
    if (steny) { atributy += '\n#define STENY'; varying += ' varying float vStin;'; prirazeni += ' vStin = 0.78 + 0.22 * abs(normal.x * 0.8 + normal.y * 0.9 + normal.z * 0.3);'; }
    emise = '';
  }
  mat.onBeforeCompile = (s) => {
    Object.assign(s.uniforms, uniform);
    s.vertexShader = s.vertexShader
      .replace('#include <common>', `#include <common>\n${atributy}\n${varying}`)
      .replace('#include <begin_vertex>', `#include <begin_vertex>\n${prirazeni}`);
    s.fragmentShader = s.fragmentShader
      .replace('#include <common>', `#include <common>\n${varying}\n${fragment}`)
      .replace('#include <color_fragment>', `#include <color_fragment>\n${barva}`)
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>\n${emise}`);
  };
  mat.customProgramCacheKey = () => barva + emise + atributy;
  return mat;
}

export const domy = uprav(new Matny({ vertexColors: true, side: THREE.DoubleSide }), {
  steny: true,
  atributy: 'attribute vec4 auv; attribute vec2 ast;',
  varying: 'varying vec4 vAuv; varying vec2 vAst; varying vec3 vW;',
  prirazeni: 'vAuv = auv; vAst = ast; vW = (modelMatrix * vec4(position,1.0)).xyz;',
  fragment: 'uniform float uNoc;\n' + HS,
  uniform: { uNoc: U.noc },
  barva: `
  vec3 emis = vec3(0.0);
  float st = vAst.x;
  float sid = floor(vAst.y * 4096.0 + 0.5) / 4096.0;   // zaokrouhlené, jinak v softwarovém kreslení zrní
  if (st > -0.5) {
    float u = vAuv.x, v = vAuv.y, L = vAuv.z, H = vAuv.w;
    float fh = 3.1, sp = 2.7; vec2 mn = vec2(0.27, 0.32), mx = vec2(0.73, 0.80);
    if (st > 3.5) { fh = 3.6; sp = 2.3; mn = vec2(0.26, 0.24); mx = vec2(0.74, 0.82); }
    else if (st > 2.5) { sp = 0.0; }
    else if (st > 1.5) { fh = 5.5; sp = 4.5; mn = vec2(0.2, 0.48); mx = vec2(0.8, 0.82); }
    else if (st > 0.5) { fh = 2.8; sp = 3.0; mn = vec2(0.16, 0.34); mx = vec2(0.84, 0.78); }
    diffuseColor.rgb *= 0.93 + 0.1 * hs(vec2(floor(sid * 977.0), 3.0));
    if (sp > 0.0 && L > 2.2) {
      float n = max(1.0, floor((L - 0.5) / sp));
      float cu = clamp(u / L, 0.0, 0.9999) * n; float iu = floor(cu); float fu = fract(cu);
      float cv = v / fh; float iv = floor(cv); float fv = fract(cv);
      if (v > 0.0 && (iv + mx.y) * fh < H - 0.1) {
        vec2 lo = mn, hi = mx;
        float dvere = 0.0;
        if (iv < 0.5) {
          if (st > 3.5) { lo = vec2(0.08, 0.05); hi = vec2(0.92, 0.74); }
          else if (st < 1.5 && hs(vec2(iu, sid * 91.0)) < 0.13) { lo = vec2(0.3, 0.0); hi = vec2(0.7, 0.74); dvere = 1.0; }
        }
        float fw = fwidth(cu) * 0.7 + 1e-4, fwv = fwidth(cv) * 0.7 + 1e-4;
        float win = smoothstep(lo.x - fw, lo.x + fw, fu) * (1.0 - smoothstep(hi.x - fw, hi.x + fw, fu))
                  * smoothstep(lo.y - fwv, lo.y + fwv, fv) * (1.0 - smoothstep(hi.y - fwv, hi.y + fwv, fv));
        float ram = smoothstep(lo.x - 0.05 - fw, lo.x - 0.05 + fw, fu) * (1.0 - smoothstep(hi.x + 0.05 - fw, hi.x + 0.05 + fw, fu))
                  * smoothstep(lo.y - 0.05 - fwv, lo.y - 0.05 + fwv, fv) * (1.0 - smoothstep(hi.y + 0.05 - fwv, hi.y + 0.05 + fwv, fv));
        float dal = clamp((max(fw, fwv) - 0.22) * 3.0, 0.0, 1.0);
        float r = hs(vec2(iu + sid * 37.0, iv + sid * 11.0));
        vec3 sklo = mix(vec3(0.09, 0.12, 0.17), vec3(0.32, 0.43, 0.58), clamp(fv * 0.6 + r * 0.45 - 0.15, 0.0, 1.0));
        if (abs(fu - (lo.x + hi.x) * 0.5) < 0.014 && dal < 0.3) sklo = vec3(0.8, 0.8, 0.78);
        if (dvere > 0.5) sklo = mix(vec3(0.22, 0.13, 0.08), vec3(0.16, 0.2, 0.24), step(0.5, hs(vec2(iu, sid))));
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.83, 0.82, 0.78), max(ram - win, 0.0) * (1.0 - dal));
        diffuseColor.rgb = mix(diffuseColor.rgb, sklo, mix(win, (hi.x - lo.x) * (hi.y - lo.y), dal));
        float sviti = step(0.6, r) * uNoc;
        if (iv < 0.5 && st > 3.5) sviti = uNoc * step(0.25, r);
        emis = mix(vec3(1.0, 0.74, 0.4), vec3(0.75, 0.85, 1.0), step(0.93, r)) * mix(win, 0.25, dal) * sviti * (1.0 - dvere) * 0.85;
      } else if (st < 1.5 || st > 3.5) {
        float rimsa = 1.0 - smoothstep(0.02, 0.05, abs(fv - 0.02));
        diffuseColor.rgb *= 1.0 + rimsa * 0.12;
      }
    }
    if (v < 0.55) diffuseColor.rgb *= 0.72;
  } else {
    vec2 t = vec2(vW.x + vW.z, vW.y * 2.6);
    float taska = smoothstep(0.0, 0.12, fract(t.y)) ;
    if (abs(normalize(cross(dFdx(vW), dFdy(vW))).y) < 0.97) diffuseColor.rgb *= 0.86 + 0.14 * taska;
    diffuseColor.rgb *= 0.92 + 0.16 * hs(floor(vW.xz * 1.5));
  }`,
  emise: 'totalEmissiveRadiance += emis;',
});

const UVK = { atributy: 'attribute vec4 kind;', varying: 'varying vec2 vU2; varying vec4 vKind;', prirazeni: 'vU2 = uv; vKind = kind;' };
const povrch = (barva, extra = {}) => {
  const m = uprav(new Matny({ color: 0xffffff }), { ...UVK, fragment: HS, barva, ...extra });
  m.polygonOffset = true; m.polygonOffsetFactor = -1; m.polygonOffsetUnits = -1;
  return m;
};

export const silnice = povrch(`
  float cls = vKind.x, fl = vKind.y, ln = vKind.z, w = vKind.w, x = vU2.x, y = vU2.y;
  float dlazba = step(0.5, mod(floor(fl / 8.0), 2.0));
  float hlina = step(0.5, mod(floor(fl / 16.0), 2.0));
  vec3 c = vec3(0.125, 0.128, 0.134);
  float z = hs(floor(vec2(x, y) * 14.0)), z2 = hs(floor(vec2(x * 0.7, y * 0.13)));
  c *= 0.82 + 0.3 * z + 0.12 * z2;
  if (dlazba > 0.5) {
    vec2 q = vec2(x, y) / vec2(0.22, 0.18); q.x += step(1.0, mod(q.y, 2.0)) * 0.5;
    vec2 f = fract(q);
    c = vec3(0.17, 0.155, 0.14) * (0.75 + 0.5 * hs(floor(q)));
    float fade = clamp(1.0 - (fwidth(q.x) - 0.3) * 2.0, 0.0, 1.0);
    if ((f.x < 0.09 || f.y < 0.11)) c *= 1.0 - 0.45 * fade;
  } else if (hlina > 0.5 || cls > 9.5 && cls < 10.5) {
    c = vec3(0.27, 0.19, 0.11) * (0.85 + 0.25 * z + 0.1 * z2);
  }
  if (cls > 6.5 && cls < 9.5) c = vec3(0.36, 0.34, 0.29) * (0.92 + 0.14 * z);
  // vodorovné značení: čáry mizí před křižovatkou a přechodem (vMez)
  if (cls < 5.5 && hlina < 0.5 && w > 4.4) {
    float aw = fwidth(x) * 0.6 + 1e-4;
    float jedno = step(0.5, mod(floor(fl / 4.0), 2.0));
    float cara = 0.0;
    float useky = step(fract(y / 6.0), 0.55);
    float volno = step(0.0, vMez);
    if (jedno < 0.5) {
      // obousměrná: středová čára, na hlavních před křižovatkou a na širokých plná
      if (cls < 1.5 && ln > 3.5) cara = 1.0 - smoothstep(0.075 - aw, 0.075 + aw, abs(abs(x) - 0.12));
      else cara = (1.0 - smoothstep(0.075 - aw, 0.075 + aw, abs(x))) * (cls < 3.5 && vMez < 6.0 ? 1.0 : useky);
      if (ln > 3.5) cara = max(cara, (1.0 - smoothstep(0.07 - aw, 0.07 + aw, abs(abs(x) - w * 0.25))) * useky);
    } else {
      // jednosměrka: čáry mezi pruhy
      float n = ln > 1.5 ? ln : floor(w / 3.2);
      if (n > 1.5) {
        float p = w / n; float d = abs(mod(x + w * 0.5 + p * 0.5, p) - p * 0.5);
        if (abs(x) < w * 0.5 - p * 0.5) cara = (1.0 - smoothstep(0.07 - aw, 0.07 + aw, d)) * useky;
      }
    }
    // vodicí čáry u krajů
    if (cls < 4.5 && w > 5.4) cara = max(cara, (1.0 - smoothstep(0.065 - aw, 0.065 + aw, abs(abs(x) - (w * 0.5 - 0.3)))) * (cls < 3.5 ? 1.0 : useky));
    c = mix(c, vec3(0.72, 0.72, 0.68) * (0.92 + 0.14 * z), cara * volno);
  }
  if (abs(x) > w * 0.5 - 0.18 && cls < 6.5) c *= 0.72;
  diffuseColor.rgb = c;`, {
  atributy: 'attribute vec4 kind; attribute float mez;',
  varying: 'varying vec2 vU2; varying vec4 vKind; varying float vMez;',
  prirazeni: 'vU2 = uv; vKind = kind; vMez = mez;',
});

// obrubník (0 čelo, 1 horní hrana), dlažba chodníku (2) a jeho vnější okraj (3)
export const chodnik = uprav(new Matny({ color: 0xffffff }), {
  atributy: 'attribute float druh;',
  varying: 'varying vec2 vCh; varying float vDruh;',
  prirazeni: 'vCh = uv; vDruh = druh;',
  fragment: HS,
  barva: `
  float u = vCh.x, v = vCh.y;
  vec3 c;
  if (vDruh < 1.5) {
    c = vDruh < 0.5 ? vec3(0.27, 0.265, 0.25) : vec3(0.55, 0.53, 0.49);
    c *= 0.9 + 0.18 * hs(vec2(floor(u), 3.0));
    if (fract(u) < 0.03) c *= 0.6;
  } else if (vDruh < 2.5) {
    vec2 q = vec2(u, v) / 0.4; q.x += step(1.0, mod(q.y, 2.0)) * 0.5;
    vec2 f = fract(q);
    c = vec3(0.34, 0.31, 0.27) * (0.88 + 0.22 * hs(floor(q)));
    float fade = clamp(1.0 - (fwidth(q.x) - 0.2) * 2.5, 0.0, 1.0);
    if (f.x < 0.06 || f.y < 0.06) c *= 1.0 - 0.3 * fade;
  } else c = vec3(0.2, 0.19, 0.17);
  diffuseColor.rgb = c;`,
});
chodnik.polygonOffset = true; chodnik.polygonOffsetFactor = -2; chodnik.polygonOffsetUnits = -2;

export const prechody = povrch(`
  if (fract(vU2.y / 1.0) > 0.5) discard;
  diffuseColor.rgb = vec3(0.88, 0.88, 0.85) * (0.88 + 0.12 * hs(floor(vU2 * 12.0)));`);
prechody.polygonOffsetFactor = -3; prechody.polygonOffsetUnits = -3;

export const vlaky = povrch(`
  float x = vU2.x, y = vU2.y;
  vec3 c = vec3(0.4, 0.37, 0.33) * (0.75 + 0.5 * hs(floor(vec2(x, y) * 9.0)));
  if (abs(x) < 1.3 && fract(y / 0.62) < 0.4) c = vec3(0.23, 0.18, 0.14);
  float d = abs(abs(x) - 0.7175);
  if (d < 0.055) c = d < 0.025 ? vec3(0.62, 0.62, 0.64) : vec3(0.3, 0.22, 0.18);
  diffuseColor.rgb = c;`);

export const kolejnice = povrch(`
  float d = abs(abs(vU2.x) - 0.7175);
  float aw = fwidth(vU2.x) * 0.5;
  if (d > max(0.075, aw)) discard;
  diffuseColor.rgb = d < 0.03 ? vec3(0.7, 0.71, 0.73) : vec3(0.16, 0.15, 0.15);`);
kolejnice.polygonOffsetFactor = -4; kolejnice.polygonOffsetUnits = -4;

export const luzko = povrch(`
  float x = vU2.x, y = vU2.y;
  vec3 c = vec3(0.5, 0.49, 0.46) * (0.85 + 0.3 * hs(floor(vec2(x, y) * 7.0)));
  if (fract(y / 0.65) < 0.32) c *= 0.78;
  diffuseColor.rgb = c;`);
luzko.polygonOffsetFactor = 0; luzko.polygonOffsetUnits = 0;

export const stavba = uprav(new Matny({ vertexColors: true, side: THREE.DoubleSide }), {});

export const plot = uprav(new Matny({ vertexColors: true, side: THREE.DoubleSide }), {
  atributy: '', varying: 'varying vec2 vU3;', prirazeni: 'vU3 = uv;',
  barva: `
  float a = fract(vU3.x * 7.0), b = vU3.y;
  if (!(a < 0.16 || abs(b - 0.92) < 0.04 || abs(b - 0.12) < 0.04 || fract(vU3.x * 0.4) < 0.035)) discard;`,
});

export function teren(textura) {
  const m = uprav(new Matny({ map: textura }), {
    varying: 'varying vec3 vW;', prirazeni: 'vW = (modelMatrix * vec4(position,1.0)).xyz;', fragment: HS,
    barva: `
    float z = hs(floor(vW.xz * 6.0)) + hs(floor(vW.xz * 1.3));
    diffuseColor.rgb *= 0.9 + 0.1 * z;`,
  });
  return m;
}
