// AERO-D9 geometry, built from code in millimetres (the root is scaled to metres), seven layers top to bottom:
// 01 sensor crown, 02 composite hull (8 hinged armour sectors on chrome hydraulic struts), 03 stator ring (finned,
// counter-rotating, with the gyroscopic gear ring), 04 EM propulsion core (the glowing induction core in a ring of
// copper-wound coils held by international-orange brackets), 05 thruster manifold (twin radial nozzles, braided pipes,
// chrome actuators), 06 armoured chassis, 07 optical turret and landing struts.
// update(ch) places every layer from kin.js's channels; nothing here decides where anything goes. Each layer has its
// own material set so an isolation can ghost it.
import * as THREE from 'three';
import {AD, crownLift, hullY, layerOffset, sectorPose} from './kin.js';
import {Kit, V3, cylX, cylY, cylZ, geo, rbox, taperTube} from './parts.js';

const D = Math.PI / 180;
export const ORANGE = '#F2542D';

// ------------------------------------------------------------------ materials (one set per layer, for ghosting)
let copperTex = null;
function copperMap() {
  if (copperTex) return copperTex;
  // copper windings: fine stripes of lighter and darker copper, drawn once (deterministic)
  const c = document.createElement('canvas');
  c.width = 8;
  c.height = 128;
  const g = c.getContext('2d');
  for (let y = 0; y < 128; y++) {
    const k = y % 4;
    g.fillStyle = k === 0 ? '#4a220c' : k === 1 ? '#9c5328' : k === 2 ? '#c27642' : '#7a3f1c';
    g.fillRect(0, y, 8, 1);
  }
  copperTex = new THREE.CanvasTexture(c);
  copperTex.colorSpace = THREE.SRGBColorSpace;
  copperTex.wrapS = copperTex.wrapT = THREE.RepeatWrapping;
  copperTex.repeat.set(1, 1.5);
  copperTex.anisotropy = 4;
  return copperTex;
}
const std = (o) => new THREE.MeshStandardMaterial({envMapIntensity: 0.55, ...o});
export function makeMats() {
  return {
    white: std({color: '#e9e9e6', roughness: 0.62, metalness: 0}),
    white2: std({color: '#dcdcd9', roughness: 0.64, metalness: 0}),
    seam: std({color: '#8e8c87', roughness: 0.7, metalness: 0}),
    vent: std({color: '#2a2c30', roughness: 0.6, metalness: 0.4}),
    dark: std({color: '#3a3d42', roughness: 0.5, metalness: 0.72}),
    ti: std({color: '#7e838a', roughness: 0.46, metalness: 0.78}),
    ti2: std({color: '#55595f', roughness: 0.48, metalness: 0.75}),
    chrome: std({color: '#c9ccd1', roughness: 0.45, metalness: 0.92, envMapIntensity: 0.75}),
    copper: std({color: '#ffffff', map: copperMap(), roughness: 0.45, metalness: 0.85, envMapIntensity: 0.7}),
    copperPipe: std({color: '#b8693a', roughness: 0.45, metalness: 0.85}),
    orange: std({color: ORANGE, roughness: 0.5, metalness: 0.15}),
    black: std({color: '#151619', roughness: 0.5, metalness: 0.3}),
    lens: std({color: '#07080a', roughness: 0.14, metalness: 0.6, envMapIntensity: 1.1}),
    glow: new THREE.MeshBasicMaterial({color: '#ffb067', toneMapped: false}),
    glowHot: new THREE.MeshBasicMaterial({color: '#fff0c8', toneMapped: false}),
    alu: std({color: '#b4b7bb', roughness: 0.48, metalness: 0.6}),
    amber: std({color: '#ffb070', emissive: '#ff7a2a', emissiveIntensity: 0.9, roughness: 0.4, metalness: 0}),
  };
}
function ghost(M, g) {
  for (const m of Object.values(M)) {
    const want = g > 0.001;
    if (m.transparent !== want) {
      m.transparent = want;
      m.needsUpdate = true;
    }
    m.opacity = 1 - 0.9 * g;
    m.depthWrite = g < 0.5;
  }
}

// ------------------------------------------------------------------ shared geometry helpers
const ringY = (key, pts, seg = 96) => geo(`ry${key}`, () => new THREE.LatheGeometry(pts.map(([r, y]) => new THREE.Vector2(r, y)), seg));
const rectProf = (r0, r1, y0, y1) => [[r0, y0], [r1, y0], [r1, y1], [r0, y1], [r0, y0]];
const sector = (key, pts, phi0, dphi, seg = 16) => geo(`sec${key}/${phi0}/${dphi}`, () => new THREE.LatheGeometry(pts.map(([r, y]) => new THREE.Vector2(r, y)), seg, phi0 * D, dphi * D));
/** a toothed ring (teeth outward, a hole of radius rin), axis y */
const toothRingY = (R, rin, n, t) =>
  geo(`tr${R}/${rin}/${n}/${t}`, () => {
    const s = new THREE.Shape();
    const ri = R * 0.94;
    for (let i = 0; i < n; i++) {
      const a0 = (i / n) * Math.PI * 2;
      const da = (Math.PI * 2) / n;
      [[ri, a0], [R, a0 + da * 0.22], [R, a0 + da * 0.5], [ri, a0 + da * 0.72]].forEach(([r, a], j) =>
        i === 0 && j === 0 ? s.moveTo(r * Math.cos(a), r * Math.sin(a)) : s.lineTo(r * Math.cos(a), r * Math.sin(a)));
    }
    s.closePath();
    const h = new THREE.Path();
    h.absarc(0, 0, rin, 0, Math.PI * 2, true);
    s.holes.push(h);
    return new THREE.ExtrudeGeometry(s, {depth: t, bevelEnabled: false, curveSegments: 64}).translate(0, 0, -t / 2).rotateX(Math.PI / 2);
  });
const polar = (phi, r, y) => [Math.sin(phi * D) * r, y, Math.cos(phi * D) * r];
/** enter a frame on the upper hull surface at (phi, r): y the outward normal, z down-slope outward, x tangential */
function onHull(k, phi, r, fn, dy = 0) {
  const s = (hullY(r + 1) - hullY(r - 1)) / 2;
  k.push(0, 0, 0, 0, phi * D, 0).push(0, hullY(r) + dy, r, Math.atan(-s), 0, 0);
  fn();
  k.pop().pop();
}
function link(k, from, to, fn) {
  const a = new V3(...from);
  const b = new V3(...to);
  const z = b.clone().sub(a).normalize();
  const hinge = Math.abs(z.y) > 0.9 ? new V3(1, 0, 0) : new V3(0, 1, 0);
  const up = new V3().crossVectors(z, hinge).normalize();
  const m = new THREE.Matrix4().lookAt(b, a, up);
  m.setPosition(a);
  k.pushM(m);
  fn(a.distanceTo(b));
  k.pop();
}
const rivetsArc = (k, M, r, y, phi0, phi1, n, rad = 1.6) => {
  for (let i = 0; i < n; i++) {
    const p = polar(phi0 + ((phi1 - phi0) * i) / Math.max(1, n - 1), r, y);
    k.add(cylY(rad, 2, 8), M.seam, ...p);
  }
};

// ------------------------------------------------------------------ 01 sensor crown
function buildCrown(M) {
  const k = new Kit();
  const y0 = 86;
  // the recessed dark collar the crown sits in, and the crown's own base ring
  k.add(ringY('crCollar', [[108, y0 - 6], [132, y0 - 6], [132, y0 + 2], [116, y0 + 6], [108, y0 + 6], [108, y0 - 6]]), M.ti2);
  k.add(ringY('crBase', rectProf(104, 116, y0 + 4, y0 + 10)), M.dark);
  // the dome: six segments, a concentric seam, a raised top hatch
  const prof = [[0.1, 134], [38, 133.5], [66, 130], [90, 122], [106, 110], [114, 96], [115, y0 + 8]];
  for (let i = 0; i < 6; i++) k.add(sector('crown', [...prof].reverse(), i * 60 + 0.6, 58.8, 14), M.white);
  for (let i = 0; i < 6; i++) {
    const a = i * 60;
    const pts = [];
    for (const [r, y] of prof.slice(1)) pts.push(new V3(Math.sin(a * D) * r, y + 0.3, Math.cos(a * D) * r));
    k.add(geo(`crSeam${i}`, () => taperTube(new THREE.CatmullRomCurve3(pts), 0.9, 0.9, 20, 5)), M.seam);
  }
  k.add(geo('crRing', () => new THREE.TorusGeometry(66, 0.9, 5, 72).rotateX(Math.PI / 2)), M.seam, 0, 130.3, 0);
  k.add(cylY(38, 3, 48), M.white2, 0, 134.5, 0);
  k.add(geo('crHatch', () => new THREE.TorusGeometry(38, 0.9, 5, 48).rotateX(Math.PI / 2)), M.seam, 0, 136, 0);
  k.add(geo('crHatch2', () => new THREE.TorusGeometry(16, 0.8, 5, 32).rotateX(Math.PI / 2)), M.seam, 0, 136, 0);
  rivetsArc(k, M, 104, 112.5, 0, 345, 24, 1.3);
  rivetsArc(k, M, 52, 132.5, 0, 340, 18, 1.1);
  // the front optical array: a dark housing with two lenses and an amber status light
  k.push(0, 112, 104, -0.5, 0, 0);
  k.add(rbox(46, 24, 14, 4), M.dark, 0, 0, 0);
  k.add(rbox(48, 26, 8, 4), M.white2, 0, 0, -6);
  for (const x of [-11, 11]) {
    k.add(cylZ(8.5, 4, 28), M.black, x, 0, 7.5);
    k.add(geo('lensA', () => new THREE.SphereGeometry(6.4, 24, 12, 0, Math.PI * 2, 0, Math.PI / 2).rotateX(Math.PI / 2)), M.lens, x, 0, 9);
    k.add(geo('lensRing', () => new THREE.TorusGeometry(7.2, 1, 8, 28)), M.ti, x, 0, 9.6);
  }
  k.pop();
  k.push(0, 99, 112, -0.85, 0, 0);
  k.add(rbox(14, 3, 3, 1), M.amber, 0, 0, 0);
  k.pop();
  // a lateral lens pod, two micro-antennas, small panel inserts
  for (const [phi, big] of [[72, true], [-72, false]]) {
    k.push(...polar(phi, 108, 106), 0, phi * D, 0);
    k.push(0, 0, 0, -0.35, 0, 0);
    k.add(cylZ(big ? 12 : 9, 10, 28), M.ti, 0, 0, 2);
    k.add(cylZ(big ? 8 : 6, 4, 24), M.black, 0, 0, 7.5);
    k.add(geo('lensB', () => new THREE.SphereGeometry(5.5, 20, 10, 0, Math.PI * 2, 0, Math.PI / 2).rotateX(Math.PI / 2)), M.lens, 0, 0, 9);
    k.pop().pop();
  }
  for (const [phi, h] of [[-38, 46], [-30, 30]]) {
    const [x, y, z] = polar(phi, 92, 118);
    k.add(cylY(1.4, h, 8), M.ti2, x, y + h / 2, z);
    k.add(cylY(3, 4, 12), M.dark, x, y + 1, z);
    k.add(geo('antTip', () => new THREE.SphereGeometry(2, 10, 6)), M.dark, x, y + h, z);
  }
  for (const phi of [140, 200, 250, 30, -110]) {
    k.push(...polar(phi, 96, 121), 0, phi * D, 0);
    k.add(rbox(14, 2, 6, 1), M.vent, 0, 0, 0, -0.55, 0, 0);
    k.pop();
  }
  k.push(...polar(160, 100, 118), 0, 160 * D, 0);
  k.add(rbox(4, 2, 7, 0.8), M.orange, 0, 0, 0, -0.5, 0, 0);
  k.pop();
  return k.bake();
}

// ------------------------------------------------------------------ 02 composite hull: 8 sectors
function buildSector(M, i) {
  const k = new Kit();
  const r0 = 132;
  const r1 = 300;
  const phiC = i * 45;
  const phi0 = phiC - 22.5 + 0.3;
  const dphi = 45 - 0.6;
  // the shell: the top surface, a rounded rim lip, the underside
  const top = [];
  for (let j = 0; j <= 16; j++) {
    const r = r0 + ((r1 - 6 - r0) * j) / 16;
    top.push([r, hullY(r)]);
  }
  const lip = [[r1 - 2, hullY(r1) - 1.5], [r1, hullY(r1) - 5], [r1, hullY(r1) - 9], [r1 - 3, hullY(r1) - 11]];
  const under = top.map(([r, y]) => [r, y - 7]).reverse();
  k.add(sector('hull', [...top, ...lip, ...under, top[0]].reverse(), phi0, dphi, 18), M.white);
  // the inner step ring (part of each sector), the perimeter stripe
  k.add(sector('hullStep', [[r0, hullY(r0) - 7], [r0 + 10, hullY(r0) - 7], [r0 + 10, hullY(r0 + 10) + 2.2], [r0, hullY(r0) + 2.2], [r0, hullY(r0) - 7]], phi0, dphi, 10), M.white2);
  k.add(sector('stripe', [[284, hullY(284) + 0.5], [290, hullY(290) + 0.5], [290, hullY(290) + 1.2], [284, hullY(284) + 1.2], [284, hullY(284) + 0.5]], phi0, dphi, 16), M.orange);
  // concentric seam groove and a mid radial seam
  k.add(sector('seamC', [[212, hullY(212) + 0.2], [214, hullY(214) + 0.2], [214, hullY(214) + 0.8], [212, hullY(212) + 0.8], [212, hullY(212) + 0.2]], phi0, dphi, 16), M.seam);
  if (i % 2 === 0) for (let r = 216; r < 282; r += 11) onHull(k, phiC, r, () => k.add(rbox(1, 1, 11, 0.3), M.seam, 0, 0.4, 0));
  // per-sector details, after the reference: louver vents on the front-flanking sectors, raised hatch plates elsewhere
  const vent = i === 1 || i === 7 || i === 3 || i === 5;
  onHull(k, phiC + (i % 2 ? 0 : 9), 250, () => {
    if (vent) {
      k.add(rbox(58, 1.6, 30, 2), M.seam, 0, 0.2, 0);
      k.add(rbox(54, 1.6, 26, 2), M.vent, 0, 0.3, 0);
      for (let j = 0; j < 7; j++) k.add(rbox(50, 2.4, 1.6, 0.4), M.ti2, 0, 0.8, -10.5 + j * 3.5, 0.5, 0, 0);
    } else {
      k.add(rbox(46, 1.8, 30, 3), M.white2, 0, 0.6, 0);
      k.add(rbox(47, 0.8, 1, 0.3), M.seam, 0, 1.5, 15.2);
      k.add(rbox(14, 0.8, 3, 0.4), M.vent, 0, 1.6, -8);
    }
  });
  onHull(k, phiC - 12, 176, () => {
    k.add(rbox(20, 1.6, 12, 1.5), M.white2, 0, 0.5, 0);
    k.add(rbox(8, 0.8, 3, 0.4), M.vent, 0, 1.3, 0);
  });
  onHull(k, phiC + 14, 182, () => k.add(rbox(10, 1, 4, 0.6), M.vent, 0, 0.5, 0));
  if (i % 3 === 0) onHull(k, phiC - 15, 272, () => k.add(rbox(3, 1, 7, 0.4), M.orange, 0, 0.5, 0));
  if (i === 2) {
    // the round service hatch on the right sector (ref 01)
    onHull(k, phiC, 230, () => {
      k.add(cylY(17, 3, 32), M.white2, 0, 1, 0);
      k.add(cylY(12, 4, 28), M.ti, 0, 2, 0);
      k.add(geo('hatchR', () => new THREE.TorusGeometry(17, 0.8, 5, 32).rotateX(Math.PI / 2)), M.seam, 0, 2.6, 0);
    });
  }
  // rivets along both radial seams and the rim
  for (const e of [phi0 + 1.6, phi0 + dphi - 1.6]) for (let r = r0 + 14; r < r1 - 10; r += 14) onHull(k, e, r, () => k.add(cylY(1.3, 1.6, 8), M.seam, 0, 0.5, 0));
  for (let a = phi0 + 3; a < phi0 + dphi - 2; a += 4.4) onHull(k, a, 279, () => k.add(cylY(1.2, 1.6, 8), M.seam, 0, 0.5, 0));
  // the hydraulic strut lugs under the sector
  for (const da of [-11, 11]) {
    const [x, y, z] = polar(phiC + da, 236, hullY(236) - 9);
    k.add(rbox(10, 6, 10, 2), M.dark, x, y, z);
  }
  const g = k.bake();
  g.matrixAutoUpdate = false;
  return g;
}

// ------------------------------------------------------------------ 03 stator ring (finned, counter-rotating) and gear ring
function buildStator(M) {
  const ring = new Kit();
  ring.add(ringY('stBase', [[160, 8], [252, 8], [258, 12], [258, 30], [252, 34], [246, 30], [166, 30], [160, 26], [160, 8]]), M.ti2);
  ring.add(ringY('stWall', rectProf(244, 258, 26, 42)), M.dark);
  ring.add(ringY('stInner', rectProf(160, 168, 26, 40)), M.dark);
  for (let i = 0; i < 120; i++) {
    ring.push(0, 0, 0, 0, (i * 3) * D, 0);
    ring.add(rbox(1.6, 11, 74, 0.4), M.ti, 0, 35, 206, 0, 0.35, 0);
    ring.pop();
  }
  for (let i = 0; i < 24; i++) {
    ring.push(0, 0, 0, 0, (i * 15) * D, 0);
    ring.add(rbox(18, 16, 6, 1.5), M.ti, 0, 22, 260);
    ring.add(cylZ(1.8, 2, 8), M.black, -5, 22, 263.2);
    ring.add(cylZ(1.8, 2, 8), M.black, 5, 22, 263.2);
    ring.pop();
  }
  const gear = new Kit();
  gear.add(toothRingY(158, 147, 96, 8), M.ti, 0, 52, 0);
  gear.add(ringY('gearHub', rectProf(146, 153, 44, 56)), M.dark);
  for (let i = 0; i < 12; i++) {
    const [x, , z] = polar(i * 30, 150, 0);
    gear.add(cylY(1.6, 2, 8), M.black, x, 56.5, z);
  }
  const g = new THREE.Group();
  const r = ring.bake();
  const gg = gear.bake();
  g.add(r, gg);
  return {g, ring: r, gear: gg};
}

// ------------------------------------------------------------------ 04 EM propulsion core
function buildCore(M, Mc) {
  const k = new Kit();
  // the induction core: a glowing column in a dark cage
  k.add(cylY(36, 44, 40), Mc.glow, 0, 30, 0);
  k.add(cylY(30, 1, 40), Mc.glowHot, 0, 52.4, 0);
  for (const r of [10, 19, 27]) k.add(geo(`cring${r}`, () => new THREE.TorusGeometry(r, 1.4, 6, 48).rotateX(Math.PI / 2)), Mc.dark, 0, 53, 0);
  k.add(cylY(5, 3, 20), Mc.dark, 0, 53.5, 0);
  for (let i = 0; i < 6; i++) k.add(rbox(1.6, 1.6, 26, 0.4), Mc.dark, 0, 53.4, 0, 0, i * 30 * D, 0);
  k.add(ringY('cageT', rectProf(36, 48, 50, 56)), Mc.dark);
  k.add(ringY('cageB', rectProf(36, 48, 4, 10)), Mc.dark);
  for (let i = 0; i < 10; i++) {
    const [x, , z] = polar(i * 36, 41, 0);
    k.add(rbox(4, 42, 6, 1), Mc.ti2, x, 30, z, 0, i * 36 * D, 0);
  }
  k.add(ringY('coreGlowR', rectProf(20, 34, 56, 58)), Mc.glow);
  k.add(ringY('coreHub', rectProf(48, 64, 6, 54)), Mc.ti2);
  // three spokes out to the coil ring, and the inner and outer frame rings
  for (let i = 0; i < 3; i++) {
    k.push(0, 0, 0, 0, (i * 120 + 30) * D, 0);
    k.add(rbox(12, 8, 18, 2), Mc.ti, 0, 52, 70);
    k.pop();
  }
  for (const [r0, r1] of [[70, 78], [136, 143]]) for (const y of [4]) k.add(ringY(`cfr${r0}/${y}`, rectProf(r0, r1, y - 3, y + 3)), M.dark);
  // eight orange bracket housings with round end caps (ref 03), and between each pair three radial pole coils wound in
  // copper, packed tight (ref 01)
  for (let b = 0; b < AD.housings; b++) {
    const phi = b * 45 + 22.5;
    k.push(0, 0, 0, 0, phi * D, 0);
    k.add(rbox(14, 52, 74, 3), M.orange, 0, 29, 112);
    k.add(cylZ(17, 8, 28), M.orange, 0, 29, 151);
    k.add(cylZ(9, 6, 24), M.ti, 0, 29, 156);
    k.add(cylZ(4, 3, 16), M.black, 0, 29, 159);
    for (const y of [12, 46]) k.add(cylX(2, 16, 8), M.ti2, 0, y, 146);
    k.pop();
    for (let j = 1; j <= 3; j++) {
      k.push(0, 0, 0, 0, (phi + j * 11.25) * D, 0);
      k.add(geo('pole', () => new THREE.CylinderGeometry(10, 10, 60, 28, 1, false).rotateX(Math.PI / 2)), M.copper, 0, 29, 112, 0, 0, 0, 0.98, 2.15, 1);
      k.add(rbox(18, 50, 4, 1.2), M.ti2, 0, 29, 80);
      k.add(rbox(16, 46, 4, 1.2), M.dark, 0, 29, 144);
      k.pop();
    }
  }
  // copper and dark feed pipes over the top, between the brackets
  for (let i = 0; i < 6; i++) {
    const a0 = i * 60;
    const p0 = new V3(...polar(a0, 132, 58));
    const p1 = new V3(...polar(a0 + 30, 98, 72));
    const p2 = new V3(...polar(a0 + 60, 132, 58));
    k.add(geo(`cp${i}`, () => taperTube(new THREE.QuadraticBezierCurve3(p0, p1, p2), 2.6, 2.6, 18, 8)), i % 2 ? M.copperPipe : M.dark);
  }
  return k.bake();
}

// ------------------------------------------------------------------ 05 thruster manifold
const bellGeo = () => geo('bell', () => new THREE.LatheGeometry([[6, 0], [7.4, 5], [9.4, 14], [10.2, 18], [8.8, 18], [8, 14], [6.2, 5], [5, 0]].map(([r, y]) => new THREE.Vector2(r, y)), 28).rotateX(Math.PI / 2));
function buildManifold(M) {
  const k = new Kit();
  k.add(ringY('mfA', rectProf(262, 278, 2, 8)), M.ti);
  k.add(ringY('mfB', rectProf(266, 274, 16, 20)), M.ti2);
  for (let i = 0; i < AD.thrusters; i++) {
    const phi = i * 45;
    k.push(0, 0, 0, 0, phi * D, 0);
    // the housing, two nozzles side by side, an inner grille
    k.add(rbox(58, 22, 34, 3), M.dark, 0, 11, 280);
    k.add(rbox(60, 4, 35, 1.2), M.ti, 0, 22, 280);
    k.add(rbox(20, 14, 14, 2), M.ti, 0, 30, 270);
    for (const x of [-12, 12]) {
      k.add(bellGeo(), M.ti2, x, 11, 290);
      k.add(cylZ(6, 2, 20), M.black, x, 11, 292);
      k.add(cylZ(10.6, 2.4, 24), M.dark, x, 11, 307);
    }
    // the chrome actuator from the ring to the housing
    for (const s of [-1, 1]) {
      link(k, [s * 30, 4, 262], [s * 22, 15, 276], (L) => {
        k.add(cylZ(3.4, L * 0.6, 12), M.dark, 0, 0, L * 0.3);
        k.add(cylZ(1.8, L * 0.6, 10), M.chrome, 0, 0, L * 0.72);
      });
    }
    k.add(rbox(10, 10, 8, 2), M.ti, 0, 10, 266);
    k.pop();
    // braided pipes along the ring to the next unit
    for (const [dy, dr, m] of [[6, -4, M.copperPipe], [14, 0, M.dark], [10, 6, M.ti2]]) {
      const p0 = new V3(...polar(phi + 6, 268 + dr, dy));
      const p1 = new V3(...polar(phi + 22.5, 262 + dr, dy + 4));
      const p2 = new V3(...polar(phi + 39, 268 + dr, dy));
      k.add(geo(`mp${i}/${dy}`, () => taperTube(new THREE.QuadraticBezierCurve3(p0, p1, p2), 2.2, 2.2, 16, 8)), m);
    }
  }
  return k.bake();
}

// ------------------------------------------------------------------ 06 armoured chassis
function buildChassis(M) {
  const k = new Kit();
  // the bowl: a light ceramic underside, a heavy top flange, a dark perimeter trim with amber lights
  k.add(ringY('chBowl', [[118, -54], [160, -52], [232, -40], [282, -22], [302, -6], [303, 0], [296, 2], [282, 2], [282, -8], [230, -22], [160, -36], [118, -38], [118, -54]]), M.alu);
  k.add(ringY('chDeck', rectProf(126, 282, -36, -31)), M.ti2);
  k.add(ringY('chDeck2', rectProf(150, 170, -30, -26)), M.ti2);
  k.add(ringY('chDeck3', rectProf(236, 252, -30, -26)), M.ti2);
  k.add(ringY('chFlange', rectProf(276, 302, -2, 3)), M.ti);
  k.add(ringY('chTrim', [[302, -6], [304, -3], [304, -1], [302, 0], [300, -3], [302, -6]]), M.dark);
  for (let i = 0; i < 16; i++) {
    const phi = i * 22.5 + 11.25;
    k.push(0, 0, 0, 0, phi * D, 0);
    if (i % 2 === 0) k.add(rbox(14, 2.6, 2, 0.8), M.amber, 0, -3.2, 303.6);
    k.pop();
  }
  // recessed technical bays round the bowl
  for (let i = 0; i < 8; i++) {
    const phi = i * 45 + 22.5;
    k.push(0, 0, 0, 0, phi * D, 0).push(0, -31, 258, 0.36, 0, 0);
    k.add(rbox(52, 3, 22, 2), M.vent, 0, -1, 0);
    k.add(rbox(56, 2, 26, 2), M.seam, 0, -0.4, 0);
    for (const x of [-16, 0, 16]) k.add(cylY(4.6, 3, 16), M.ti2, x, -1.8, 0);
    k.pop().pop();
    k.push(0, 0, 0, 0, (phi + 22.5) * D, 0).push(0, -45, 196, 0.17, 0, 0);
    k.add(rbox(30, 2, 14, 1.5), M.vent, 0, -0.6, 0);
    k.pop().pop();
  }
  // the inside: radial ribs, an inner wall, a floor ring with bays (seen when exploded)
  k.add(ringY('chIn', rectProf(118, 126, -38, -10)), M.ti2);
  for (let i = 0; i < 12; i++) {
    k.push(0, 0, 0, 0, (i * 30) * D, 0);
    k.add(rbox(4, 6, 150, 1), M.ti, 0, -28, 200, 0, 0, 0);
    k.pop();
  }
  for (let i = 0; i < 4; i++) {
    const [x, , z] = polar(i * 90 + 45, 196, 0);
    k.add(cylY(26, 10, 28), M.dark, x, -28, z);
    k.add(ringY('chBay', rectProf(18, 26, -22, -18), 28), M.ti, x, 0, z);
  }
  for (let i = 0; i < 48; i++) {
    const [x, , z] = polar(i * 7.5, 292, 0);
    k.add(cylY(1.3, 1.6, 8), M.seam, x, 3.2, z);
  }
  return k.bake();
}

// ------------------------------------------------------------------ 07 optical turret and landing struts
function buildTurret(M) {
  const k = new Kit();
  k.add(cylY(46, 8, 40), M.ti, 0, -58, 0);
  k.add(cylY(38, 6, 40), M.dark, 0, -64, 0);
  // the gimbal yoke and the camera ball with its lens cluster
  for (const s of [-1, 1]) k.add(rbox(6, 34, 18, 2), M.ti2, s * 30, -80, 0);
  k.add(cylX(4, 66, 12), M.ti, 0, -90, 0);
  k.add(geo('tball', () => new THREE.SphereGeometry(25, 32, 18)), M.white2, 0, -92, 0);
  k.push(0, -94, 0, 0.35, 0, 0);
  k.add(rbox(34, 24, 12, 4), M.dark, 0, 0, 20);
  k.add(cylZ(8.5, 4, 28), M.black, -7, 1, 26.5);
  k.add(geo('tlens', () => new THREE.SphereGeometry(7, 24, 12, 0, Math.PI * 2, 0, Math.PI / 2).rotateX(Math.PI / 2)), M.lens, -7, 1, 27.5);
  for (const [x, y] of [[9, 5], [9, -5]]) {
    k.add(cylZ(4, 4, 16), M.black, x, y, 26.5);
    k.add(geo('tlens2', () => new THREE.SphereGeometry(3.2, 16, 8, 0, Math.PI * 2, 0, Math.PI / 2).rotateX(Math.PI / 2)), M.lens, x, y, 27.5);
  }
  k.pop();
  // four angled landing legs: hip bracket, main strut, brace, knee, lower strut, footpad
  for (let i = 0; i < 4; i++) {
    const phi = i * 90 + 45;
    k.push(0, 0, 0, 0, phi * D, 0);
    const hip = [0, -44, 214];
    const knee = [0, -88, 246];
    const foot = [0, -114, 256];
    const brace = [0, -50, 176];
    k.add(rbox(26, 10, 22, 2), M.dark, 0, -44, 210);
    for (const s of [-1, 1]) {
      link(k, [s * 8, hip[1], hip[2]], [s * 6, knee[1], knee[2]], (L) => k.add(rbox(5, 7, L, 1.5), M.ti, 0, 0, L / 2));
      link(k, [s * 7, brace[1], brace[2]], [s * 5, knee[1] + 6, knee[2] - 4], (L) => {
        k.add(cylZ(3.2, L * 0.55, 10), M.dark, 0, 0, L * 0.28);
        k.add(cylZ(1.8, L * 0.5, 8), M.chrome, 0, 0, L * 0.74);
      });
    }
    k.add(cylX(6, 22, 16), M.dark, ...knee);
    link(k, knee, foot, (L) => k.add(rbox(8, 8, L, 2), M.ti2, 0, 0, L / 2));
    k.add(cylY(16, 5, 24), M.ti, foot[0], foot[1] - 2, foot[2]);
    k.add(cylY(12, 3, 24), M.dark, foot[0], foot[1] + 2, foot[2]);
    k.pop();
  }
  return k.bake();
}

// ------------------------------------------------------------------ hydraulic struts (posed every frame)
function makeStrut(M, parent, rBarrel = 4.4, rRod = 2.3, lBarrel = 46) {
  const barrel = new THREE.Mesh(geo('stBarrel', () => new THREE.CylinderGeometry(1, 1, 1, 14).rotateX(Math.PI / 2).translate(0, 0, 0.5)), M.dark);
  const rod = new THREE.Mesh(geo('stRod', () => new THREE.CylinderGeometry(1, 1, 1, 12).rotateX(Math.PI / 2).translate(0, 0, 0.5)), M.chrome);
  const eyeA = new THREE.Mesh(geo('stEye', () => new THREE.SphereGeometry(1, 12, 8)), M.ti);
  const eyeB = eyeA.clone();
  for (const m of [barrel, rod, eyeA, eyeB]) {
    m.castShadow = true;
    parent.add(m);
  }
  const a = new V3();
  const b = new V3();
  return (pa, pb, show) => {
    for (const m of [barrel, rod, eyeA, eyeB]) m.visible = show;
    if (!show) return;
    a.set(...pa);
    b.set(...pb);
    const L = a.distanceTo(b);
    for (const [m, r, l] of [[barrel, rBarrel, Math.min(lBarrel, L)], [rod, rRod, L]]) {
      m.position.copy(a);
      m.lookAt(b);
      m.scale.set(r, r, l);
    }
    eyeA.position.copy(a);
    eyeB.position.copy(b);
    eyeA.scale.setScalar(rBarrel * 1.3);
    eyeB.scale.setScalar(rRod * 1.7);
  };
}

export function buildDisc() {
  const root = new THREE.Group();
  root.scale.setScalar(0.001);
  const body = new THREE.Group(); // hover bob and attitude
  root.add(body);
  const L = {};
  const mats = {};
  const layer = (id) => {
    const g = new THREE.Group();
    g.name = id;
    body.add(g);
    L[id] = g;
    mats[id] = makeMats();
    return mats[id];
  };
  let M = layer('crown');
  const crown = buildCrown(M);
  L.crown.add(crown);
  M = layer('hull');
  mats.hull0 = makeMats();
  const sectors = Array.from({length: AD.sectors}, (_, i) => {
    const s = buildSector(i ? M : mats.hull0, i);
    L.hull.add(s);
    return s;
  });
  const sectorStruts = sectors.map(() => [makeStrut(M, L.hull), makeStrut(M, L.hull)]);
  const crownStruts = [0, 1, 2, 3].map(() => makeStrut(M, L.hull, 4.8, 2.6, 60));
  M = layer('stator');
  const stator = buildStator(M);
  L.stator.add(stator.g);
  M = layer('core');
  mats.coreIn = makeMats();
  L.core.add(buildCore(M, mats.coreIn));
  M = layer('manifold');
  L.manifold.add(buildManifold(M));
  M = layer('chassis');
  L.chassis.add(buildChassis(M));
  M = layer('turret');
  L.turret.add(buildTurret(M));

  // dashed alignment guides for the exploded view: the centre axis and two side guides
  const guideMat = new THREE.LineDashedMaterial({color: '#9b968e', dashSize: 9, gapSize: 7, transparent: true, opacity: 0, depthWrite: false});
  const guides = new THREE.Group();
  for (const [x, z] of [[0, 0], [-236, 0], [236, 0]]) {
    const g = new THREE.BufferGeometry().setFromPoints([new V3(x, -420, z), new V3(x, 900, z)]);
    const l = new THREE.Line(g, guideMat);
    l.computeLineDistances();
    guides.add(l);
  }
  body.add(guides);

  const ids = AD.layers.map((l) => l.id);
  const m4 = new THREE.Matrix4();
  const T1 = new THREE.Matrix4();
  const R1 = new THREE.Matrix4();
  const T2 = new THREE.Matrix4();
  const tv = new V3();
  /** a point on a sector (body mm, closed) → where it is with the sector's current transform */
  const onSector = (i, p) => tv.set(...p).applyMatrix4(sectors[i].matrix).toArray();
  const update = (ch) => {
    // hover: the whole disc rises with the explode so the stack clears the floor; a slow bob and attitude
    root.position.y = (AD.hover + AD.exLift * ch.ex + ch.bob) * 0.001;
    body.rotation.set(ch.pitch * D * 0.6, 0, ch.roll * D);
    ids.forEach((id, i) => (L[id].position.y = layerOffset(i, ch.ex)));
    // ghosting by assembly
    AD.layers.forEach((l) => ghost(mats[l.id], ch.ghost[l.assy] ?? 0));
    ghost(mats.stator, Math.min(ch.ghost.core, ch.ghost.coils));
    const p0 = sectorPose(0, ch.cut);
    ghost(mats.hull0, Math.max(ch.ghost.hull ?? 0, p0.fade));
    sectors[0].visible = p0.fade < 0.995;
    // the stator and the gear ring counter-rotate
    stator.ring.rotation.y = ch.stator;
    stator.gear.rotation.y = ch.gear;
    // the core's pulse
    ghost(mats.coreIn, ch.ghost.core);
    const gm = mats.coreIn.glow;
    gm.emissiveIntensity = 0.75 + 0.3 * ch.pulse;
    // cutaway: sectors lift on their struts, the crown rises on its own
    sectors.forEach((s, i) => {
      const p = sectorPose(i, ch.cut);
      const piv = new V3(Math.sin(p.phi) * p.pivotR, p.pivotY, Math.cos(p.phi) * p.pivotR);
      const axis = new V3(Math.cos(p.phi), 0, -Math.sin(p.phi));
      T1.makeTranslation(-piv.x, -piv.y, -piv.z);
      R1.makeRotationAxis(axis, p.tilt);
      T2.makeTranslation(piv.x + Math.sin(p.phi) * p.out, piv.y + p.lift, piv.z + Math.cos(p.phi) * p.out);
      s.matrix.copy(T2).multiply(R1).multiply(T1);
      s.matrixWorldNeedsUpdate = true;
      const show = p.lift > 3 && i !== 0;
      const deg = i * 45;
      sectorStruts[i].forEach((strut, j) => {
        const da = j ? 11 : -11;
        strut(polar(deg + da, 252, 20), onSector(i, polar(deg + da, 236, hullY(236) - 12)), show);
      });
    });
    const cl = crownLift(ch.cut);
    const back = -70 * (cl / AD.crownLift);
    L.crown.position.y += cl;
    L.crown.position.z = back;
    L.crown.rotation.x = -0.16 * (cl / AD.crownLift);
    crownStruts.forEach((strut, j) => {
      const phi = j * 90 + 45;
      strut(polar(phi, 92, 58), [polar(phi, 100, 0)[0], 80 + cl - 0.16 * (cl / AD.crownLift) * polar(phi, 100, 0)[2] * -1, polar(phi, 100, 0)[2] + back], cl > 4);
    });
    guideMat.opacity = 0.7 * Math.max(0, ch.ex - 0.2) / 0.8;
    guides.visible = guideMat.opacity > 0.01;
  };
  return {root, update, layers: L, mats};
}
