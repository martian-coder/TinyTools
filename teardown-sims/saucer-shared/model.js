// Halo SD-1, a mechanical flying saucer, built from code in millimetres (the root is scaled to metres). y up, z toward
// the sensor eye (the front), the equator at y = 0. A black spoked frame under twelve bolted white armour petals on
// top and twelve below; a collar of black gear servos round a glass dome over the core; four ducted lift fans; a rim
// of sixteen thruster modules; a ventral main engine; four articulated landing legs with hydraulic rams.
// update(ex) pulls every assembly apart along its own direction (0 = assembled, 1 = exploded).
import * as THREE from 'three';
import {MAT, V3, Kit, geo, rbox, cylX, cylY, cylZ, gearX, gearServo, drum, rivets, limb, taperTube} from './parts.js';

const D = Math.PI / 180;
const darkDS = new THREE.MeshStandardMaterial({color: '#232427', roughness: 0.55, metalness: 0.3, envMapIntensity: 0.5, side: THREE.DoubleSide});
const blackDS = new THREE.MeshStandardMaterial({color: '#121315', roughness: 0.45, metalness: 0.25, envMapIntensity: 0.6, side: THREE.DoubleSide});

export const SD = {
  R: 352, // rim radius
  rIn: 150, // dome collar radius
  hipR: 228,
  footR: 352,
  footY: -266,
  legPhi: [45, 135, 225, 315],
  fanPhi: [45, 135, 225, 315],
  fanR: 252,
};
SD.lift = -SD.footY + 6; // the root's height: the feet on the floor

// the hull: the top falls from the collar to the rim, the belly rises from the engine to the rim
export const yTop = (r) => 12 + 80 * (1 - Math.pow(Math.min(1, Math.max(0, (r - 150) / 190)), 1.7));
export const yBot = (r) => -(12 + 60 * (1 - Math.pow(Math.min(1, Math.max(0, (r - 150) / 190)), 1.5)));
const slope = (f, r) => (f(r + 1) - f(r - 1)) / 2;

/** a lathe sector: profile [[r, y]...] swept from phi0 through dphi (degrees) round the y axis */
const sector = (key, pts, phi0, dphi, seg = 14) => geo(`sec${key}/${phi0}/${dphi}`, () => new THREE.LatheGeometry(pts.map(([r, y]) => new THREE.Vector2(r, y)), seg, phi0 * D, dphi * D));
const ringY = (key, pts, seg = 96) => geo(`ry${key}`, () => new THREE.LatheGeometry(pts.map(([r, y]) => new THREE.Vector2(r, y)), seg));
/** a closed rectangle profile, for a solid ring round y */
const rectProf = (r0, r1, y0, y1) => [[r0, y0], [r1, y0], [r1, y1], [r0, y1], [r0, y0]];
const gearY = (R, n, t) => geo(`gy${R}/${n}/${t}`, () => gearX(R, n, t).clone().rotateZ(Math.PI / 2));

/** enter the frame of a point on a hull surface: local y the outward normal, z along the surface outward, x tangential */
function onHull(k, top, phi, r, fn) {
  const f = top ? yTop : yBot;
  const s = slope(f, r);
  const tilt = top ? Math.atan(-s) : Math.PI - Math.atan(s);
  k.push(0, 0, 0, 0, phi * D, 0).push(0, f(r), r, tilt, 0, 0);
  fn();
  k.pop().pop();
}
/** a static link from one point to another, local z along it, local x on the hinge */
function link(k, from, to, hinge, fn) {
  const a = new V3(...from);
  const b = new V3(...to);
  const z = b.clone().sub(a).normalize();
  const up = new V3().crossVectors(z, hinge).normalize();
  const m = new THREE.Matrix4().lookAt(b, a, up);
  m.setPosition(a);
  k.pushM(m);
  fn(a.distanceTo(b));
  k.pop();
}

// ------------------------------------------------------------------ the armour petals
function petal(top, i) {
  const k = new Kit();
  const span = 30;
  const gap = 1.3;
  const phi0 = i * span + gap / 2 + (top ? 0 : 15);
  const dphi = span - gap;
  const r0 = top ? 176 : 172;
  const r1 = 337;
  const f = top ? yTop : yBot;
  const n = 12;
  const outer = [];
  const inner = [];
  for (let j = 0; j <= n; j++) {
    const r = r0 + ((r1 - r0) * j) / n;
    outer.push([r, f(r) + (top ? 1 : -1)]);
    inner.push([r, f(r) + (top ? -5 : 5)]);
  }
  const prof = [...outer, ...inner.reverse(), outer[0]];
  k.add(sector(`p${top}`, prof, phi0, dphi), top ? MAT.panel : MAT.panel2);
  const pc = phi0 + dphi / 2;
  // details: machined slots, an access hatch, rivets along both seams, an orange chevron on every other petal
  const S = top ? 1.8 : 1.6;
  onHull(k, top, pc, 300, () => {
    k.add(rbox(34, 1.6, 3, 0.6), MAT.black, 0, S, -6);
    k.add(rbox(22, 1.6, 3, 0.6), MAT.black, -6, S, 4);
  });
  onHull(k, top, pc, 236, () => {
    k.add(rbox(44, 2.4, 30, 3), top ? MAT.shell2 : MAT.white, 0, 1.4, 0);
    k.add(rbox(44.6, 1.0, 1.2, 0.4), MAT.black, 0, 2.4, 15);
    k.add(rbox(44.6, 1.0, 1.2, 0.4), MAT.black, 0, 2.4, -15);
    for (const x of [-18, 18]) for (const z of [-11, 11]) k.add(cylY(1.5, 2, 8), MAT.black, x, 3, z);
    if (top) k.add(rbox(10, 1.4, 3, 0.5), MAT.black, -12, 3, 4);
  });
  // a raised sub-plate with an outline and hex bolts, a vent grille, a radial seam line, a servo pod
  onHull(k, top, pc - 5, 304, () => {
    k.add(rbox(30, 2.6, 26, 2), top ? MAT.white : MAT.shell2, 0, 1.6, 0);
    k.add(rbox(31, 1.2, 1.2, 0.4), MAT.black, 0, 2.8, 13);
    for (const x of [-11, 11]) k.add(cylY(2, 2.4, 6), MAT.dark, x, 3.6, -8);
  });
  onHull(k, top, pc + 6, 204, () => {
    k.add(rbox(26, 1.4, 18, 1), MAT.dark, 0, 0.9, 0);
    for (let j = 0; j < 5; j++) k.add(rbox(22, 1.8, 1.6, 0.4), MAT.black, 0, 1.6, -7 + j * 3.5);
  });
  for (let r = r0 + 8; r < r1 - 6; r += 14) onHull(k, top, pc + 0.5, r, () => k.add(rbox(1.1, 1.6, 9, 0.3), MAT.black, 0, S - 0.3, 0));
  if (top && i % 4 === 2)
    onHull(k, top, pc - 8, 262, () => {
      k.add(rbox(20, 10, 22, 3), MAT.dark, 0, 5, 0);
      k.push(0, 12, 0);
      gearServo(k, 8, 14);
      k.pop();
    });
  if (i % 2 === 0 && top)
    onHull(k, top, pc + 6, 276, () => {
      k.add(rbox(4, 1.6, 40, 0.8), MAT.orange, 0, S, 0, 0, 0.5, 0);
      k.add(rbox(4, 1.6, 22, 0.8), MAT.orange, 8, S, -8, 0, 0.5, 0);
    });
  if (i % 3 === 1)
    onHull(k, top, pc - 7, 318, () => {
      for (let j = 0; j < 4; j++) k.add(rbox(2, 1.6, 9, 0.5), MAT.black, -6 + j * 4, S, 0);
    });
  for (const e of [phi0 + 1.4, phi0 + dphi - 1.4])
    for (let r = r0 + 12; r < r1 - 4; r += 22) onHull(k, top, e, r, () => k.add(cylY(1.45, 2.2, 8), MAT.black, 0, S, 0));
  // a stencilled id plate on the top petals
  if (top) onHull(k, top, pc + 8, 320, () => k.add(rbox(14, 1.6, 6, 0.8), MAT.black, 0, S, 0));
  const g = k.bake();
  const dir = new V3(Math.sin(pc * D), 0, Math.cos(pc * D));
  g.userData.ex = dir.multiplyScalar(top ? 120 : 70).add(new V3(0, top ? 170 : -40, 0));
  return g;
}

// ------------------------------------------------------------------ the frame: hub, spokes, ring beams, packs
function buildFrame() {
  const k = new Kit();
  k.add(cylY(62, 46, 40), MAT.dark, 0, 0, 0);
  k.add(cylY(66, 6, 40), MAT.orange, 0, 14, 0);
  k.add(ringY('beamA', rectProf(194, 206, -10, 10)), MAT.black);
  k.add(ringY('beamB', rectProf(324, 336, -12, 12)), MAT.black);
  k.add(ringY('beamC', rectProf(140, 152, -16, 16)), MAT.black);
  for (let i = 0; i < 12; i++) {
    const phi = i * 30;
    k.push(0, 0, 0, 0, phi * D, 0);
    // a spoke: an I-beam from the hub to the rim, lightening holes along it
    k.add(rbox(4, 26, 270, 1), MAT.black, 0, 0, 200);
    k.add(rbox(12, 3, 270, 1), MAT.dark, 0, 13, 200);
    k.add(rbox(12, 3, 270, 1), MAT.dark, 0, -13, 200);
    for (let j = 0; j < 5; j++) k.add(cylX(6, 5, 16), MAT.grey, 0, 0, 110 + j * 44);
    k.pop();
    // ribs under the petal seams, following the hull, top and bottom
    for (const top of [true, false]) {
      const p = top ? phi : phi + 15;
      for (let r = 180; r <= 334; r += 22) onHull(k, top, p, r, () => k.add(rbox(10, 6, 23, 1.5), MAT.black, 0, top ? -4 : -4, 0));
    }
    // a battery pack between every other spoke; a coolant manifold between the others
    k.push(0, 0, 0, 0, (phi + 15) * D, 0);
    if (i % 2 === 0) {
      k.add(rbox(42, 30, 56, 4), MAT.white, 0, 0, 262);
      k.add(rbox(43, 6, 20, 1.5), MAT.orange, 0, 0, 262);
      k.add(rbox(30, 1.4, 4, 0.5), MAT.black, 0, 15.5, 246);
      for (const x of [-12, 12]) k.add(cylY(4, 8, 12), MAT.black, x, 16, 284);
      k.add(cylY(4, 8, 12), MAT.orange, 0, 16, 284);
    } else {
      k.add(cylX(9, 50, 16), MAT.dark, 0, 0, 262);
      for (const x of [-18, 0, 18]) k.add(cylX(10, 4, 16), MAT.orange, x, 0, 262);
      k.add(gearX(14, 14, 5), MAT.black, -28, 0, 262);
    }
    k.pop();
  }
  // cable runs from the hub to each fan gearbox
  for (const phi of SD.fanPhi) {
    k.push(0, 0, 0, 0, phi * D, 0);
    for (const x of [-7, 7]) {
      const c = new THREE.QuadraticBezierCurve3(new V3(x, 20, 64), new V3(x, 40, 150), new V3(x, 28, SD.fanR - 40));
      k.add(geo(`cab${x}`, () => taperTube(c, 3, 3, 20, 8)), x < 0 ? MAT.orange : MAT.black);
    }
    // the fan gearbox
    k.add(cylY(36, 26, 32), MAT.dark, 0, 18, SD.fanR);
    k.add(gearY(30, 24, 5), MAT.orange, 0, 34, SD.fanR);
    k.add(gearY(14, 14, 5), MAT.black, 30, 34, SD.fanR - 30);
    k.pop();
  }
  return k.bake();
}

// ------------------------------------------------------------------ the ducted lift fans
function buildFan(phi) {
  const k = new Kit();
  const y0 = yTop(SD.fanR);
  k.push(0, 0, 0, 0, phi * D, 0).push(0, 0, SD.fanR);
  const top = y0 + 15;
  // a white skirt down into the hull, the cowling, an orange lip ring, the dark duct
  k.add(ringY('fskirt', [[70, y0 - 40], [72, top - 20], [70, top - 16]], 48), MAT.panel);
  k.add(ringY('fcowl', [[54, top - 30], [56, top], [70, top], [72, top - 18], [70, top - 30]], 48), MAT.panel);
  k.add(ringY('flip', rectProf(56, 62, top, top + 2.5), 48), MAT.orange);
  k.add(ringY('fduct', [[54, top], [54, top - 34]], 48), blackDS);
  k.add(cylY(54, 3, 40), MAT.dark, 0, top - 34, 0);
  // eight black rib blocks round the cowling, a tilt servo outboard
  for (let j = 0; j < 8; j++) {
    k.push(0, 0, 0, 0, (j * 45 + 22.5) * D, 0);
    k.add(rbox(8, 22, 6, 1.5), MAT.black, 0, top - 14, 71);
    k.add(cylZ(1.4, 2, 8), MAT.grey, 0, top - 8, 74.2);
    k.pop();
  }
  k.push(0, top - 14, 78, 0, Math.PI / 2, 0);
  gearServo(k, 13, 14);
  k.pop();
  // stator: four struts to the motor; the rotor: eleven twisted blades round an orange hub
  for (let j = 0; j < 4; j++) {
    k.push(0, top - 8, 0, 0, (j * 90 + 20) * D, 0);
    k.add(rbox(3, 6, 50, 1), MAT.black, 0, 0, 27);
    k.pop();
  }
  for (let j = 0; j < 11; j++) {
    k.push(0, top - 16, 0, 0, (j * 360 / 11) * D, 0);
    k.add(rbox(14, 2, 38, 1), MAT.black, 0, 0, 30, 0, 0, 0.5);
    k.pop();
  }
  k.add(cylY(15, 14, 28), MAT.orange, 0, top - 14, 0);
  k.add(cylY(10, 4, 20), MAT.black, 0, top - 6, 0);
  k.add(cylY(4, 3, 12), MAT.grey, 0, top - 3.5, 0);
  // the grille: two thin rings over the duct
  k.add(geo('grill1', () => new THREE.TorusGeometry(40, 1, 6, 48).rotateX(Math.PI / 2)), MAT.dark, 0, top - 2, 0);
  k.add(geo('grill2', () => new THREE.TorusGeometry(26, 1, 6, 40).rotateX(Math.PI / 2)), MAT.dark, 0, top - 2, 0);
  // bolts round the cowling, a cable gland, an id plate
  for (let j = 0; j < 16; j++) {
    const a = (j / 16) * Math.PI * 2;
    k.add(cylY(1.5, 2, 8), MAT.black, Math.cos(a) * 66, top + 0.8, Math.sin(a) * 66);
  }
  k.add(rbox(16, 10, 10, 2), MAT.dark, 0, top - 22, 72);
  k.add(rbox(12, 3, 1.5, 0.5), MAT.orange, 0, top - 14, 72.3);
  k.pop().pop();
  const g = k.bake();
  g.userData.ex = new V3(Math.sin(phi * D) * 90, 300, Math.cos(phi * D) * 90);
  return g;
}

// ------------------------------------------------------------------ the rim: band, ring gear, thruster modules
function buildRimBand() {
  const k = new Kit();
  k.add(ringY('rim', rectProf(328, 350, -14, 14)), MAT.black);
  k.add(gearY(SD.R + 4, 132, 7), MAT.dark, 0, 0, 0);
  k.add(ringY('rimO1', rectProf(346, 351, 9, 12.5)), MAT.orange);
  k.add(ringY('rimO2', rectProf(346, 351, -12.5, -9)), MAT.grey);
  return k.bake();
}
function rimModule(i) {
  const k = new Kit();
  const phi = i * 22.5 + 11.25;
  k.push(0, 0, 0, 0, phi * D, 0);
  // housing, a black nozzle with an orange band, side vents, a top slot, rivets
  k.add(rbox(48, 30, 26, 5), MAT.white, 0, 0, 352);
  k.add(rbox(50, 6, 27, 2), MAT.black, 0, -9, 352);
  k.add(cylZ(10, 10, 20, 12), MAT.black, -8, 3, 368);
  k.add(cylZ(12.6, 3, 20), MAT.orange, -8, 3, 366);
  k.add(cylZ(6.5, 2, 16), MAT.dark, -8, 3, 373.5);
  for (let j = 0; j < 3; j++) k.add(rbox(1.4, 12, 3, 0.5), MAT.black, 10 + j * 5, 4, 365.2);
  k.add(rbox(22, 1.4, 3, 0.5), MAT.black, 0, 15.5, 352);
  for (const x of [-20, 20]) for (const y of [-5, 10]) k.add(cylZ(1.5, 2, 8), MAT.black, x, y, 365.3);
  k.push(0, 0, 0, 0, 11.25 * D, 0);
  k.add(rbox(10, 12, 16, 2), MAT.dark, 0, -20, 336);
  k.add(cylZ(3, 8, 10), MAT.steel, 0, -20, 346);
  k.pop();
  // the elbow pipe back into the hull
  const c = new THREE.QuadraticBezierCurve3(new V3(18, 0, 340), new V3(26, -14, 330), new V3(16, -16, 318));
  k.add(geo('rimpipe', () => taperTube(c, 3.2, 3.2, 12, 8)), MAT.orange);
  k.pop();
  const g = k.bake();
  g.userData.ex = new V3(Math.sin(phi * D) * 110, 0, Math.cos(phi * D) * 110);
  return g;
}
/** the front sensor module: a big optic in a white housing */
function buildEye() {
  const k = new Kit();
  k.add(rbox(84, 40, 34, 8), MAT.white, 0, 0, 352);
  k.add(rbox(86, 7, 35, 2), MAT.black, 0, -14, 352);
  k.add(cylZ(22, 8, 40), MAT.white, 0, 2, 370);
  k.add(geo('eyeR', () => new THREE.TorusGeometry(16, 5, 14, 40)), MAT.orange, 0, 2, 374);
  k.add(geo('eyeP', () => new THREE.SphereGeometry(13, 28, 14)), MAT.lens, 0, 2, 370);
  k.add(cylZ(3.5, 2, 14), MAT.grey, 4, 6, 382.5);
  for (const s of [-1, 1]) {
    k.add(cylZ(5, 6, 16), MAT.black, s * 32, 6, 370);
    k.add(geo('eyeL', () => new THREE.SphereGeometry(4, 14, 8)), MAT.lens, s * 32, 6, 372);
    k.add(rbox(10, 1.4, 3, 0.5), MAT.black, s * 32, -6, 369.3);
  }
  rivets(k, 4, 42.6, 12, 340, 364, 'x');
  rivets(k, 4, -42.6, 12, 340, 364, 'x');
  const g = k.bake();
  g.userData.ex = new V3(0, 0, 130);
  return g;
}

// ------------------------------------------------------------------ the dome, the core, the gear collar, the mast
function buildCollar() {
  const k = new Kit();
  const y = yTop(152);
  k.add(ringY('collar', [[124, y - 14], [168, y - 14], [172, y - 4], [168, y + 6], [124, y + 6], [124, y - 14]]), MAT.black);
  k.add(ringY('collarO', rectProf(150, 170, y + 6, y + 8.5)), MAT.orange);
  for (let i = 0; i < 10; i++) {
    k.push(0, y + 6, 0, 0, (i * 36 + 18) * D, 0).push(0, 14, 150, 0, Math.PI / 2, 0);
    gearServo(k, 17, 18);
    k.pop().pop();
    k.push(0, y + 6, 0, 0, (i * 36) * D, 0);
    k.add(rbox(14, 12, 20, 2), MAT.dark, 0, 6, 156);
    k.add(cylY(1.5, 2, 8), MAT.grey, 0, 12.8, 156);
    k.pop();
  }
  for (let i = 0; i < 60; i++) {
    k.push(0, 0, 0, 0, (i * 6) * D, 0);
    k.add(rbox(1.6, 9, 12, 0.4), MAT.black, 0, yTop(172) + 2, 172);
    k.pop();
  }
  k.add(ringY('finBase', rectProf(164, 180, yTop(176) - 6, yTop(176) - 1)), MAT.dark);
  const g = k.bake();
  g.userData.ex = new V3(0, 210, 0);
  return g;
}
function buildCore() {
  const k = new Kit();
  const y0 = yTop(150) - 6;
  k.add(cylY(124, 10, 64), MAT.dark, 0, y0, 0);
  k.add(ringY('coreDeck', rectProf(60, 118, y0 + 5, y0 + 7)), MAT.grey);
  // the reactor column: stacked orange coils between black flanges, a white cap
  for (let j = 0; j < 7; j++) k.add(cylY(j % 2 ? 26 : 30, 9, 32), j % 2 ? MAT.black : MAT.orange, 0, y0 + 10 + j * 9, 0);
  k.add(cylY(32, 6, 32), MAT.black, 0, y0 + 76, 0);
  k.add(geo('coreCap', () => new THREE.SphereGeometry(30, 28, 10, 0, Math.PI * 2, 0, Math.PI / 2).scale(1, 0.5, 1)), MAT.white, 0, y0 + 79, 0);
  // six canisters round it, banded, capped, plumbed to the column
  for (let i = 0; i < 6; i++) {
    const a = (i * 60 + 30) * D;
    const x = Math.sin(a) * 76;
    const z = Math.cos(a) * 76;
    k.add(cylY(14, 48, 20), MAT.white, x, y0 + 30, z);
    k.add(cylY(14.6, 5, 20), MAT.orange, x, y0 + 40, z);
    k.add(cylY(15, 6, 20), MAT.black, x, y0 + 56, z);
    k.add(cylY(5, 6, 12), MAT.grey, x, y0 + 61, z);
    const c = new THREE.QuadraticBezierCurve3(new V3(x, y0 + 60, z), new V3(x * 0.6, y0 + 92, z * 0.6), new V3(x * 0.38, y0 + 62, z * 0.38));
    k.add(geo(`corePipe${i}`, () => taperTube(c, 2.6, 2.6, 14, 8)), i % 2 ? MAT.black : MAT.orange);
  }
  // gyros: two gears meshing on the deck
  k.add(gearY(20, 18, 5), MAT.black, 50, y0 + 9, -40);
  k.add(gearY(12, 12, 5), MAT.orange, 76, y0 + 9, -28);
  const g = k.bake();
  g.userData.ex = new V3(0, 140, 0);
  return g;
}
function buildDome() {
  const k = new Kit();
  const y0 = yTop(150) + 2;
  k.add(geo('dome', () => new THREE.SphereGeometry(128, 48, 20, 0, Math.PI * 2, 0, Math.PI / 2).scale(1, 0.66, 1)), MAT.glass, 0, y0, 0);
  // the dome's frame: a base ring and four ribs
  k.add(geo('domeRing', () => new THREE.TorusGeometry(128, 3.2, 8, 72).rotateX(Math.PI / 2)), MAT.black, 0, y0, 0);
  for (let i = 0; i < 4; i++) {
    k.push(0, y0, 0, 0, (i * 90 + 45) * D, 0);
    const pts = [];
    for (let j = 0; j <= 16; j++) {
      const a = (j / 16) * (Math.PI / 2) * 0.86;
      pts.push(new V3(0, Math.sin(a) * 128 * 0.66, Math.cos(a) * 128));
    }
    k.add(geo('domeRib', () => taperTube(new THREE.CatmullRomCurve3(pts), 2.4, 2.4, 24, 6)), MAT.black);
    k.pop();
  }
  k.add(cylY(22, 8, 32), MAT.black, 0, y0 + 84, 0);
  k.add(geo('domeTopR', () => new THREE.TorusGeometry(22, 2, 8, 32).rotateX(Math.PI / 2)), MAT.orange, 0, y0 + 88, 0);
  const g = k.bake();
  g.userData.ex = new V3(0, 300, 0);
  return g;
}
function buildMast() {
  const k = new Kit();
  const y0 = yTop(150) + 92;
  k.add(cylY(6, 70, 14), MAT.black, 0, y0 + 30, 0);
  k.add(cylY(8, 6, 14), MAT.orange, 0, y0 + 18, 0);
  k.add(rbox(26, 16, 20, 4), MAT.white, 0, y0 + 70, 0);
  k.add(rbox(27, 3, 21, 1), MAT.black, 0, y0 + 66, 0);
  k.add(cylZ(5, 4, 14), MAT.lens, 0, y0 + 71, 11);
  for (const s of [-1, 1]) {
    k.add(cylX(2, 18, 8), MAT.black, s * 20, y0 + 72, 0);
    k.push(s * 32, y0 + 72, 0, 0, 0, (-s * Math.PI) / 2);
    k.add(geo('dish', () => new THREE.LatheGeometry([[0.1, 0], [8, 1], [13, 4], [14, 6]].map(([r, y]) => new THREE.Vector2(r, y)), 24)), MAT.panel);
    k.add(cylY(1.2, 10, 6), MAT.black, 0, 5, 0);
    k.pop();
  }
  k.add(geo('beacon', () => new THREE.SphereGeometry(4, 12, 8)), MAT.orange, 0, y0 + 82, 0);
  const g = k.bake();
  g.userData.ex = new V3(0, 340, 0);
  return g;
}

// ------------------------------------------------------------------ the belly: main engine, the landing legs
function buildEngine() {
  const k = new Kit();
  const y0 = yBot(150);
  k.add(ringY('engHouse', [[108, y0 + 6], [150, y0 + 6], [150, y0 - 4], [124, y0 - 12], [108, y0 - 12], [108, y0 + 6]]), MAT.white);
  k.add(ringY('engBand', rectProf(120, 132, y0 - 13, y0 - 11)), MAT.orange);
  for (let j = 0; j < 12; j++) {
    const a = (j / 12) * Math.PI * 2;
    k.add(cylY(1.6, 2, 8), MAT.black, Math.cos(a) * 140, y0 - 6, Math.sin(a) * 140);
  }
  // the bell: black, ribbed with orange cooling bands, vanes inside, a centre spike
  const bell = [[44, y0], [52, y0 - 18], [70, y0 - 40], [96, y0 - 58], [92, y0 - 58], [66, y0 - 40], [48, y0 - 18], [40, y0]];
  k.add(ringY('bell', bell, 64), blackDS);
  for (const [r, y] of [[56, y0 - 24], [78, y0 - 46]]) k.add(geo(`bellR${r}`, () => new THREE.TorusGeometry(r, 3, 8, 56).rotateX(Math.PI / 2)), MAT.orange, 0, y, 0);
  for (let j = 0; j < 8; j++) {
    k.push(0, y0 - 30, 0, 0, (j * 45) * D, 0);
    k.add(rbox(2.4, 40, 34, 1), MAT.dark, 0, 0, 34);
    k.pop();
  }
  k.add(cylY(22, 24, 24), MAT.dark, 0, y0 - 6, 0);
  k.add(geo('spike', () => new THREE.ConeGeometry(16, 40, 24).rotateX(Math.PI)), MAT.grey, 0, y0 - 38, 0);
  const g = k.bake();
  g.userData.ex = new V3(0, -60, 0);
  return g;
}
function buildLeg(phi) {
  const k = new Kit();
  k.push(0, 0, 0, 0, phi * D, 0);
  const X = new V3(1, 0, 0);
  const hip = [0, yBot(SD.hipR) - 8, SD.hipR];
  const knee = [0, -150, 322];
  const foot = [0, SD.footY + 16, SD.footR];
  // the hip mount and its drum
  k.add(rbox(48, 18, 46, 4), MAT.dark, 0, hip[1] + 6, hip[2]);
  for (const s of [-1, 1]) k.add(rbox(6, 26, 30, 2), MAT.black, s * 25, hip[1], hip[2]);
  k.push(...hip);
  drum(k, 16, 40);
  k.pop();
  // the upper strut and the knee drum
  link(k, hip, knee, X, (L) => {
    limb(k, 24, 26, 14, L - 16, [0.14, 0.86]);
    k.add(rbox(3, 4, L * 0.46, 1), MAT.orange, 0, 13.5, L * 0.5);
  });
  k.push(...knee);
  drum(k, 18, 40);
  k.pop();
  // the lower strut, an ankle drum, the shock tube and the foot
  link(k, knee, foot, X, (L) => {
    limb(k, 20, 22, 16, L * 0.6, [0.16, 0.84]);
    k.push(0, 0, L * 0.68);
    drum(k, 12, 28);
    k.pop();
    k.add(cylZ(8, L * 0.2, 20), MAT.black, 0, 0, L * 0.84);
    k.add(cylZ(5, L * 0.1, 16), MAT.steel, 0, 0, L * 0.96);
    k.add(cylZ(8.6, 3, 20), MAT.orange, 0, 0, L * 0.78);
  });
  k.add(cylY(32, 12, 36), MAT.white, foot[0], foot[1] - 11, foot[2]);
  k.add(cylY(33, 4, 36), MAT.black, foot[0], foot[1] - 18, foot[2]);
  k.add(cylY(32.4, 2.4, 36), MAT.orange, foot[0], foot[1] - 12, foot[2]);
  k.add(cylY(26, 3, 36), MAT.dark, foot[0], foot[1] - 4, foot[2]);
  k.add(cylY(12, 8, 20), MAT.dark, foot[0], foot[1] - 4, foot[2]);
  for (let j = 0; j < 6; j++) {
    const a = (j / 6) * Math.PI * 2;
    k.add(cylY(1.5, 2, 8), MAT.black, Math.cos(a) * 24, foot[1] - 6.6, foot[2] + Math.sin(a) * 24);
  }
  // two hydraulic rams from the hull to the knee, either side of the strut
  for (const s of [-1, 1]) {
    const a = [s * 20, yBot(300) - 6, 292];
    const b = [s * 20, -128, 318];
    k.add(rbox(8, 14, 14, 2), MAT.dark, a[0], a[1] + 4, a[2]);
    link(k, a, b, X, (L) => {
      k.add(cylZ(6.5, L * 0.58, 16), MAT.black, 0, 0, L * 0.29);
      k.add(cylZ(7, 3, 16), MAT.orange, 0, 0, L * 0.5);
      k.add(cylZ(3, L * 0.5, 12), MAT.steel, 0, 0, L * 0.74);
    });
  }
  k.pop();
  return k.bake();
}

export function buildSaucer() {
  const root = new THREE.Group();
  root.scale.setScalar(0.001);
  root.position.y = SD.lift * 0.001;
  const parts = [];
  const add = (g) => {
    g.userData.ex ??= new V3();
    root.add(g);
    parts.push(g);
    return g;
  };
  add(buildFrame());
  add(buildRimBand());
  for (let i = 0; i < 12; i++) add(petal(true, i)), add(petal(false, i));
  for (let i = 0; i < 16; i++) if (i !== 0 && i !== 15) add(rimModule(i));
  add(buildEye());
  for (const p of SD.fanPhi) add(buildFan(p));
  add(buildCollar());
  add(buildCore());
  add(buildDome());
  add(buildMast());
  add(buildEngine());
  for (const p of SD.legPhi) add(buildLeg(p));
  const update = (ex = 0) => {
    for (const g of parts) g.position.copy(g.userData.ex).multiplyScalar(ex);
  };
  return {root, update};
}
