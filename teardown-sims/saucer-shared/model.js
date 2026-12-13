// Halo SD-1 (rev B), a mechanical flying saucer that hovers, built from code in millimetres (the root is scaled to
// metres). y up, z toward the sensor eye (the front), the equator at y = 0. A cross-braced truss frame with planetary
// gear sets under two tiers of bolted armour; a floating halo ring on bearing struts; a gyroscope of three nested
// gimbal rings under the glass dome; four vectored lift nacelles in gimbal yokes; a rim of thruster modules; a
// stacked, counter-rotating gravity drive underneath. update(ex) pulls every assembly apart along its own direction.
import * as THREE from 'three';
import {MAT, V3, Kit, geo, rbox, cylX, cylY, cylZ, gearX, gearServo, drum, rivets, limb, taperTube} from './parts.js';

const D = Math.PI / 180;
const darkDS = new THREE.MeshStandardMaterial({color: '#232427', roughness: 0.55, metalness: 0.3, envMapIntensity: 0.5, side: THREE.DoubleSide});
const blackDS = new THREE.MeshStandardMaterial({color: '#121315', roughness: 0.45, metalness: 0.25, envMapIntensity: 0.6, side: THREE.DoubleSide});

export const SD = {
  R: 352, // rim radius
  rIn: 150, // dome collar radius
  halo: 400, // the outer halo ring
  fanPhi: [45, 135, 225, 315],
  fanR: 250,
  lift: 500, // hover height of the equator, mm
};
const glow = new THREE.MeshStandardMaterial({color: '#ff7a48', emissive: '#ff4d1a', emissiveIntensity: 2.4, roughness: 0.3});
const glowSoft = new THREE.MeshStandardMaterial({color: '#ffd2bd', emissive: '#ff6a32', emissiveIntensity: 1.2, roughness: 0.3, transparent: true, opacity: 0.85});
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
  g.userData.ex = new V3(0, 190, 0);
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
  g.userData.ex = new V3(0, 335, 0);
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
  g.userData.ex = new V3(0, 385, 0);
  return g;
}


/** a toothed ring (teeth outward, a hole of radius rin), axis along y */
const toothRingY = (R, rin, n, t) =>
  geo(`tr${R}/${rin}/${n}/${t}`, () => {
    const s = new THREE.Shape();
    const ri = R * 0.9;
    for (let i = 0; i < n; i++) {
      const a0 = (i / n) * Math.PI * 2;
      const da = (Math.PI * 2) / n;
      [[ri, a0], [R, a0 + da * 0.2], [R, a0 + da * 0.48], [ri, a0 + da * 0.68]].forEach(([r, a], j) =>
        i === 0 && j === 0 ? s.moveTo(r * Math.cos(a), r * Math.sin(a)) : s.lineTo(r * Math.cos(a), r * Math.sin(a)));
    }
    s.closePath();
    const h = new THREE.Path();
    h.absarc(0, 0, rin, 0, Math.PI * 2, true);
    s.holes.push(h);
    return new THREE.ExtrudeGeometry(s, {depth: t, bevelEnabled: false, curveSegments: 48}).translate(0, 0, -t / 2).rotateX(Math.PI / 2);
  });
const hexY = (r, h) => cylY(r, h, 6);
/** a thin rod between two points */
const rod = (k, a, b, r, mat) => link(k, a, b, Math.abs(b[1] - a[1]) > 0.9 * Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]) ? new V3(1, 0, 0) : new V3(0, 1, 0), (L) => k.add(cylZ(r, L, 10), mat, 0, 0, L / 2));
const polar = (phi, r, y) => [Math.sin(phi * D) * r, y, Math.cos(phi * D) * r];

// ------------------------------------------------------------------ armour: an inner tier of 12 petals, an outer tier of 24 plates
function lathePlate(k, top, phi0, dphi, r0, r1, lift, mat) {
  const f = top ? yTop : yBot;
  const sg = top ? 1 : -1;
  const outer = [];
  const inner = [];
  for (let j = 0; j <= 10; j++) {
    const r = r0 + ((r1 - r0) * j) / 10;
    outer.push([r, f(r) + sg * (1 + lift)]);
    inner.push([r, f(r) + sg * (lift - 5)]);
  }
  k.add(sector(`lp${top}/${r0}/${r1}/${lift}`, [...outer, ...inner.reverse(), outer[0]], phi0, dphi, 10), mat);
}
function innerPetal(top, i) {
  const k = new Kit();
  const span = 30;
  const phi0 = i * span + 0.65 + (top ? 0 : 15);
  const dphi = span - 1.3;
  const pc = phi0 + dphi / 2;
  const r0 = top ? 178 : 172;
  const r1 = 294;
  lathePlate(k, top, phi0, dphi, r0, r1, 0, top ? MAT.panel : MAT.panel2);
  const S = 1.8;
  const fanHere = top && SD.fanPhi.some((p) => Math.abs(((pc - p + 540) % 360) - 180) < 16);
  if (top && !fanHere && i % 3 !== 1) {
    // a hex-cell panel: a field of raised hexagonal plates
    for (let r = 206; r <= 276; r += 10)
      for (let a = -8; a <= 8; a += 3.2) onHull(k, top, pc + a + ((r / 10) % 2) * 1.6, r, () => k.add(hexY(4.3, 2.2), (r + a) % 3 < 1 ? MAT.shell2 : MAT.white, 0, 1.6, 0));
  } else {
    onHull(k, top, pc, 226, () => {
      k.add(rbox(44, 2.4, 30, 3), top ? MAT.shell2 : MAT.white, 0, 1.4, 0);
      k.add(rbox(44.6, 1.0, 1.2, 0.4), MAT.black, 0, 2.4, 15);
      k.add(rbox(44.6, 1.0, 1.2, 0.4), MAT.black, 0, 2.4, -15);
      for (const x of [-18, 18]) for (const z of [-11, 11]) k.add(cylY(1.5, 2, 8), MAT.black, x, 3, z);
      k.add(rbox(10, 1.4, 3, 0.5), MAT.black, -12, 3, 4);
    });
    onHull(k, top, pc + 4, 272, () => {
      k.add(rbox(26, 1.4, 16, 1), MAT.dark, 0, 0.9, 0);
      for (let j = 0; j < 5; j++) k.add(rbox(22, 1.8, 1.5, 0.4), MAT.black, 0, 1.6, -6 + j * 3);
    });
  }
  if (top && i % 2 === 0) onHull(k, top, pc - 9, 250, () => k.add(rbox(3.5, 1.6, 34, 0.8), MAT.orange, 0, S, 0, 0, 0.45, 0));
  if (!top) {
    onHull(k, top, pc, 236, () => {
      for (let j = 0; j < 6; j++) k.add(rbox(30, 1.8, 1.6, 0.4), MAT.black, 0, 1.6, -9 + j * 3.6);
      k.add(rbox(36, 1.2, 26, 1), MAT.dark, 0, 0.8, 0);
    });
  }
  for (const e of [phi0 + 1.3, phi0 + dphi - 1.3]) for (let r = r0 + 10; r < r1 - 4; r += 18) onHull(k, top, e, r, () => k.add(cylY(1.4, 2.2, 8), MAT.black, 0, S, 0));
  const g = k.bake();
  g.userData.ex = new V3(Math.sin(pc * D), 0, Math.cos(pc * D)).multiplyScalar(top ? 110 : 60).add(new V3(0, top ? 150 : -70, 0));
  return g;
}
function outerPlate(top, i) {
  const k = new Kit();
  const span = 15;
  const phi0 = i * span + 0.6 + (top ? 7.5 : 0);
  const dphi = span - 1.2;
  const pc = phi0 + dphi / 2;
  lathePlate(k, top, phi0, dphi, 298, 338, 3, i % 4 === 1 ? MAT.panel2 : MAT.panel);
  const S = 4.8;
  onHull(k, top, pc, 318, () => {
    k.add(rbox(14, 1.6, 3, 0.6), MAT.black, -3, S, -6);
    k.add(rbox(8, 1.6, 3, 0.6), MAT.black, 6, S, 2);
    if (i % 3 === 0) k.add(rbox(3, 1.6, 18, 0.6), MAT.orange, 8, S, 0, 0, 0.3, 0);
    for (const x of [-12, 12]) for (const z of [-15, 15]) k.add(cylY(1.3, 2, 8), MAT.black, x * 0.9, S, z);
  });
  const g = k.bake();
  g.userData.ex = new V3(Math.sin(pc * D), 0, Math.cos(pc * D)).multiplyScalar(top ? 170 : 110).add(new V3(0, top ? 80 : -40, 0));
  return g;
}
/** gear servos sunk in the seam between the tiers, and seam actuators */
function buildSeam() {
  const k = new Kit();
  for (let i = 0; i < 12; i++) {
    const phi = i * 30;
    onHull(k, true, phi, 296, () => {
      k.push(0, 2, 0, 0, Math.PI / 2, 0);
      gearServo(k, 7, 10);
      k.pop();
    });
    onHull(k, true, phi + 15, 296, () => {
      k.add(cylX(3.6, 22, 12), MAT.black, 0, 2, 0);
      k.add(cylX(1.8, 14, 8), MAT.steel, 14, 2, 0);
      k.add(cylX(4, 2.5, 12), MAT.orange, -6, 2, 0);
    });
  }
  k.add(ringY('seam', rectProf(292, 300, yTop(296) - 6, yTop(296) - 1)), MAT.black);
  return k.bake();
}

// ------------------------------------------------------------------ the frame: a cross-braced truss, planetary gear sets, cells
function buildFrame() {
  const k = new Kit();
  k.add(cylY(62, 46, 40), MAT.dark, 0, 0, 0);
  k.add(cylY(66, 6, 40), MAT.orange, 0, 14, 0);
  for (const [r, y] of [[200, 12], [200, -12], [326, 12], [326, -12], [146, 16], [146, -16]]) k.add(ringY(`beam${r}/${y}`, rectProf(r - 6, r + 6, y - 4, y + 4)), MAT.black);
  for (let i = 0; i < 12; i++) {
    const phi = i * 30;
    k.push(0, 0, 0, 0, phi * D, 0);
    k.add(rbox(4, 26, 270, 1), MAT.black, 0, 0, 200);
    k.add(rbox(12, 3, 270, 1), MAT.dark, 0, 13, 200);
    k.add(rbox(12, 3, 270, 1), MAT.dark, 0, -13, 200);
    for (let j = 0; j < 5; j++) k.add(cylX(6, 5, 16), MAT.grey, 0, 0, 110 + j * 44);
    // a harness along the spoke
    for (const [x, m] of [[-9, MAT.orange], [-12.5, MAT.black], [9, MAT.dark]]) k.add(cylZ(1.8, 230, 8), m, x, 15, 200);
    k.pop();
    // cross bracing between the ring beams, both faces
    for (const s of [1, -1]) {
      rod(k, polar(phi, 200, 12 * s), polar(phi + 15, 326, -12 * s), 2.2, MAT.dark);
      rod(k, polar(phi + 15, 200, -12 * s), polar(phi + 30, 326, 12 * s), 2.2, MAT.dark);
      rod(k, polar(phi, 146, 16 * s), polar(phi + 15, 200, -12 * s), 2, MAT.dark);
    }
    for (const r of [200, 326]) rod(k, polar(phi + 15, r, -12), polar(phi + 15, r, 12), 2.4, MAT.grey);
    // ribs under the petal seams
    for (const top of [true, false]) {
      const p = top ? phi : phi + 15;
      for (let r = 180; r <= 334; r += 22) onHull(k, top, p, r, () => k.add(rbox(10, 6, 23, 1.5), MAT.black, 0, -4, 0));
    }
    // between the spokes: a planetary gear set, or a power cell
    k.push(0, 0, 0, 0, (phi + 15) * D, 0);
    if (i % 2 === 0) {
      k.push(0, 16, 262);
      k.add(toothRingY(34, 27, 40, 6), MAT.black);
      k.add(gearY(10, 12, 6), MAT.orange);
      for (let j = 0; j < 3; j++) {
        const a = (j * 120 + 15) * D;
        k.add(gearY(9, 11, 6), MAT.grey, Math.cos(a) * 18, 0, Math.sin(a) * 18);
        k.add(cylY(2.4, 8, 8), MAT.black, Math.cos(a) * 18, 1, Math.sin(a) * 18);
      }
      k.add(rbox(52, 3, 8, 1), MAT.dark, 0, 4, 0, 0, 0.4, 0);
      k.pop();
    } else {
      k.add(rbox(42, 28, 54, 4), MAT.white, 0, 0, 262);
      k.add(rbox(43, 6, 18, 1.5), MAT.orange, 0, 0, 262);
      k.add(rbox(30, 1.4, 4, 0.5), MAT.black, 0, 14.5, 246);
      for (const x of [-12, 12]) k.add(cylY(4, 8, 12), MAT.black, x, 15, 282);
      k.add(cylY(4, 8, 12), MAT.orange, 0, 15, 282);
    }
    k.pop();
  }
  // gearboxes under each nacelle, fed by cables from the hub
  for (const phi of SD.fanPhi) {
    k.push(0, 0, 0, 0, phi * D, 0);
    for (const x of [-7, 0, 7]) {
      const c = new THREE.QuadraticBezierCurve3(new V3(x, 20, 64), new V3(x, 44, 150), new V3(x, 30, SD.fanR - 40));
      k.add(geo(`cab${x}`, () => taperTube(c, 2.6, 2.6, 20, 8)), x < 0 ? MAT.orange : x > 0 ? MAT.black : MAT.dark);
    }
    k.add(cylY(36, 26, 32), MAT.dark, 0, 18, SD.fanR);
    k.add(gearY(30, 24, 5), MAT.orange, 0, 34, SD.fanR);
    k.add(gearY(14, 14, 5), MAT.black, 30, 34, SD.fanR - 30);
    k.pop();
  }
  return k.bake();
}

// ------------------------------------------------------------------ vectored lift nacelles in gimbal yokes
function buildNacelle(phi, tilt) {
  const k = new Kit();
  const y0 = yTop(SD.fanR);
  k.push(0, 0, 0, 0, phi * D, 0).push(0, y0, SD.fanR);
  // a geared turntable on the hull and the yoke
  k.add(toothRingY(58, 40, 56, 6), MAT.orange, 0, 4, 0);
  k.add(cylY(44, 10, 40), MAT.dark, 0, 2, 0);
  k.add(cylY(38, 4, 40), MAT.black, 0, 9, 0);
  for (let j = 0; j < 12; j++) {
    const a = (j / 12) * Math.PI * 2;
    k.add(cylY(1.4, 2, 8), MAT.grey, Math.cos(a) * 32, 11.5, Math.sin(a) * 32);
  }
  const P = 38; // pivot height
  for (const s of [-1, 1]) {
    k.add(rbox(10, P + 6, 26, 3), MAT.black, s * 80, P / 2 + 4, 0);
    k.add(rbox(4, P - 8, 18, 1.5), MAT.white, s * 85.5, P / 2 + 6, 0);
    k.add(rbox(84, 8, 22, 3), MAT.dark, s * 40, 8, 0);
    rivets(k, 3, s * 88, P * 0.3, -6, 6, 'x', 1.2);
  }
  // the tilting duct
  k.push(0, P, 0, tilt * D, 0, 0);
  for (const s of [-1, 1]) {
    k.push(s * 76, 0, 0);
    drum(k, 13, 16);
    k.pop();
  }
  k.push(-82, 0, 0, 0, 0, 0);
  gearServo(k, 15, 8);
  k.pop();
  const top = 16;
  const bot = -16;
  k.add(ringY('ncowl', [[54, bot], [66, bot], [72, bot + 10], [72, top - 8], [66, top], [56, top], [56, bot + 4]], 56), MAT.panel);
  k.add(ringY('nlip', rectProf(57, 64, top, top + 2.5), 56), MAT.orange);
  k.add(ringY('nduct', [[54, top + 1], [54, bot]], 56), blackDS);
  k.add(ringY('nband', rectProf(71, 73.5, bot + 14, bot + 22), 56), MAT.black);
  for (let j = 0; j < 12; j++) {
    k.push(0, 0, 0, 0, (j * 30 + 15) * D, 0);
    k.add(rbox(7, 22, 5, 1.5), MAT.dark, 0, 0, 72.5);
    k.add(rbox(3, 3, 1.4, 0.5), MAT.orange, 0, 8, 75.4);
    k.pop();
  }
  // two counter-rotating rotors, a stator between them, a spinner
  for (const [y, tw, m, n] of [[top - 8, 0.5, MAT.black, 13], [top - 22, -0.5, MAT.grey, 11]])
    for (let j = 0; j < n; j++) {
      k.push(0, y, 0, 0, ((j * 360) / n) * D, 0);
      k.add(rbox(12, 1.8, 38, 0.8), m, 0, 0, 32, 0, 0, tw);
      k.pop();
    }
  for (let j = 0; j < 9; j++) {
    k.push(0, top - 18, 0, 0, ((j * 40) + 8) * D, 0);
    k.add(rbox(2, 7, 38, 0.6), MAT.dark, 0, 0, 32);
    k.pop();
  }
  k.add(cylY(16, 28, 28), MAT.dark, 0, top - 18, 0);
  k.add(geo('spinner', () => new THREE.SphereGeometry(15, 24, 10, 0, Math.PI * 2, 0, Math.PI / 2).scale(1, 0.8, 1)), MAT.orange, 0, top - 5, 0);
  k.add(cylY(4, 4, 12), MAT.black, 0, top + 7, 0);
  // the iris nozzle under the duct: sixteen overlapping plates
  for (let j = 0; j < 16; j++) {
    k.push(0, bot, 0, 0, (j * 22.5) * D, 0);
    k.add(rbox(22, 2, 18, 1), j % 2 ? MAT.white : MAT.shell2, 0, -5, 58, -0.45, 0, 0);
    k.add(cylY(1.2, 2, 6), MAT.black, 0, -4.4, 60);
    k.pop();
  }
  k.add(geo('ngrill', () => new THREE.TorusGeometry(40, 1, 6, 48).rotateX(Math.PI / 2)), MAT.dark, 0, top - 1, 0);
  k.pop();
  k.pop().pop();
  const g = k.bake();
  g.userData.ex = new V3(Math.sin(phi * D) * 150, 270, Math.cos(phi * D) * 150);
  return g;
}

// ------------------------------------------------------------------ the halo: a floating outer ring on bearing struts
function buildHalo() {
  const k = new Kit();
  const H = SD.halo;
  k.add(ringY('halo', [[H - 10, -6], [H + 6, -6], [H + 10, -2], [H + 10, 2], [H + 6, 6], [H - 10, 6], [H - 10, -6]], 128), MAT.black);
  k.add(toothRingY(H - 9, H - 16, 160, 5), MAT.dark, 0, 0, 0);
  for (let i = 0; i < 48; i++) {
    const phi = i * 7.5 + 3.75;
    k.push(0, 0, 0, 0, phi * D, 0);
    k.add(rbox(44, 9, 16, 2.5), i % 6 === 0 ? MAT.shell2 : MAT.white, 0, 8, H, 0, 0, 0);
    k.add(rbox(1.2, 9.5, 16.4, 0.4), MAT.black, 22, 8, H);
    if (i % 4 === 0) k.add(rbox(14, 1.4, 3, 0.5), MAT.orange, -8, 12.8, H + 2);
    else k.add(rbox(10, 1.4, 2.4, 0.5), MAT.black, -6, 12.8, H + 2);
    k.add(cylY(1.2, 2, 6), MAT.black, 14, 12.8, H - 4);
    k.add(rbox(40, 4, 6, 1), MAT.dark, 0, -8, H + 6);
    k.pop();
  }
  // twelve struts from the rim to the halo, a bearing drum at each end, a light at each node
  for (let i = 0; i < 12; i++) {
    const phi = i * 30;
    k.push(0, 0, 0, 0, phi * D, 0);
    k.add(rbox(10, 8, H - 360, 2), MAT.black, 0, -18, (H + 360) / 2);
    k.add(rbox(4, 3, H - 370, 1), MAT.orange, 0, -13.5, (H + 360) / 2);
    k.push(0, -18, H - 8, 0, Math.PI / 2, 0);
    drum(k, 9, 18);
    k.pop();
    k.add(cylY(4, 4, 12), glow, 0, -21, H);
    k.pop();
  }
  const g = k.bake();
  g.userData.ex = new V3(0, -60, 0);
  return g;
}

// ------------------------------------------------------------------ the gyroscope under the dome
function buildGyroBase() {
  const k = new Kit();
  const y0 = yTop(150) - 6;
  k.add(cylY(124, 10, 64), MAT.dark, 0, y0, 0);
  k.add(ringY('coreDeck', rectProf(60, 118, y0 + 5, y0 + 7)), MAT.grey);
  k.add(cylY(34, 16, 32), MAT.black, 0, y0 + 12, 0);
  k.add(toothRingY(40, 30, 36, 5), MAT.orange, 0, y0 + 16, 0);
  // the support yoke for the outer gimbal
  for (const s of [-1, 1]) {
    k.add(rbox(8, 40, 14, 3), MAT.black, s * 60, y0 + 26, 0);
    k.add(rbox(3, 30, 9, 1.2), MAT.white, s * 64.5, y0 + 24, 0);
  }
  for (let i = 0; i < 6; i++) {
    const a = (i * 60 + 30) * D;
    const x = Math.sin(a) * 100;
    const z = Math.cos(a) * 100;
    k.add(cylY(11, 30, 18), MAT.white, x, y0 + 20, z);
    k.add(cylY(11.6, 4, 18), MAT.orange, x, y0 + 26, z);
    k.add(cylY(12, 5, 18), MAT.black, x, y0 + 36, z);
    const c = new THREE.QuadraticBezierCurve3(new V3(x, y0 + 38, z), new V3(x * 0.55, y0 + 46, z * 0.55), new V3(x * 0.3, y0 + 22, z * 0.3));
    k.add(geo(`gyPipe${i}`, () => taperTube(c, 2.2, 2.2, 14, 8)), i % 2 ? MAT.black : MAT.orange);
  }
  const g = k.bake();
  g.userData.ex = new V3(0, 120, 0);
  return g;
}
function buildGyro() {
  const k = new Kit();
  const c = yTop(150) + 30;
  k.push(0, c, 0);
  // outer gimbal: a black toothed ring, pivots on x
  k.push(0, 0, 0, 0, 0, Math.PI / 2);
  k.add(toothRingY(50, 42, 56, 6), MAT.black);
  k.add(ringY('g1w', rectProf(42, 45, -4, 4), 64), MAT.white);
  k.pop();
  for (const s of [-1, 1]) {
    k.push(s * 52, 0, 0);
    drum(k, 6, 8);
    k.pop();
  }
  // middle gimbal: white, riveted, pivots on z, tilted
  k.push(0, 0, 0, 0.5, 0, 0);
  k.add(ringY('g2', rectProf(31, 37, -4, 4), 64), MAT.white);
  for (let j = 0; j < 16; j++) {
    const a = (j / 16) * Math.PI * 2;
    k.add(cylY(1.1, 9, 6), MAT.black, Math.cos(a) * 34, 0, Math.sin(a) * 34);
  }
  for (const s of [-1, 1]) k.add(cylZ(3.4, 10, 12), MAT.orange, 0, 0, s * 40);
  // inner gimbal: orange, at a third angle
  k.push(0, 0, 0, 0, 0.9, 1.1);
  k.add(ringY('g3', rectProf(22, 27, -3, 3), 56), MAT.orange);
  k.add(cylX(2.6, 56, 10), MAT.steel);
  // the rotor: a banded sphere
  k.add(geo('gsph', () => new THREE.SphereGeometry(17, 32, 16)), MAT.black);
  k.add(geo('gband', () => new THREE.TorusGeometry(17.2, 2.6, 10, 48)), MAT.orange, 0, 0, 0, Math.PI / 2, 0, 0);
  k.add(geo('gband2', () => new THREE.TorusGeometry(17.2, 1.2, 8, 48)), MAT.white);
  k.pop().pop().pop();
  const g = k.bake();
  g.userData.ex = new V3(0, 235, 0);
  return g;
}

// ------------------------------------------------------------------ the gravity drive: a stack of counter-rotating rings
function driveRing(n) {
  const k = new Kit();
  const y0 = yBot(150);
  if (n === 0) {
    // the housing: white, 24 radial black vanes, struts and pistons up into the belly
    k.add(ringY('dr0', [[112, y0 + 6], [158, y0 + 6], [158, y0 - 4], [134, y0 - 14], [112, y0 - 14], [112, y0 + 6]]), MAT.white);
    k.add(ringY('dr0b', rectProf(122, 136, y0 - 15.5, y0 - 13.5)), MAT.orange);
    for (let j = 0; j < 24; j++) {
      k.push(0, 0, 0, 0, (j * 15) * D, 0);
      k.add(rbox(2.2, 10, 30, 0.6), MAT.black, 0, y0 + 10, 140);
      k.add(cylY(1.4, 2, 6), MAT.black, 0, y0 - 14.8, 116);
      k.pop();
    }
    for (let j = 0; j < 8; j++) {
      const phi = j * 45 + 22.5;
      k.push(0, 0, 0, 0, phi * D, 0);
      link(k, [0, yBot(230) - 2, 230], [0, y0 - 6, 156], new V3(1, 0, 0), (L) => {
        k.add(cylZ(5, L * 0.6, 12), MAT.black, 0, 0, L * 0.3);
        k.add(cylZ(2.6, L * 0.5, 10), MAT.steel, 0, 0, L * 0.72);
        k.add(cylZ(5.6, 2.4, 12), MAT.orange, 0, 0, L * 0.55);
      });
      k.add(rbox(12, 8, 12, 2), MAT.dark, 0, yBot(230) + 1, 230);
      k.pop();
    }
  } else if (n === 1) {
    // a black gear ring, an orange face, turbine fins
    const y = y0 - 26;
    k.add(toothRingY(118, 84, 96, 10), MAT.black, 0, y, 0);
    k.add(ringY('dr1o', rectProf(88, 108, y + 5, y + 6.5)), MAT.orange);
    for (let j = 0; j < 36; j++) {
      k.push(0, y - 9, 0, 0, (j * 10) * D, 0);
      k.add(rbox(1.6, 10, 24, 0.5), MAT.dark, 0, 0, 98, 0, 0.5, 0);
      k.pop();
    }
    k.add(ringY('dr1i', rectProf(84, 90, y - 15, y + 5)), MAT.dark);
  } else if (n === 2) {
    // the field coil ring: segmented white coils on a black core, glowing gaps
    const y = y0 - 50;
    k.add(ringY('dr2c', rectProf(56, 92, y - 6, y + 6)), MAT.black);
    for (let j = 0; j < 18; j++) {
      k.push(0, y, 0, 0, (j * 20) * D, 0);
      k.add(rbox(14, 16, 30, 3), MAT.white, 0, 0, 74);
      k.add(rbox(14.4, 3, 30.4, 1), MAT.orange, 0, 0, 74);
      k.add(rbox(3, 10, 32, 1), glow, 10, 0, 74);
      k.pop();
    }
  } else {
    // the core spindle: stacked discs, a glowing lens, a sensor pod
    const y = y0 - 64;
    for (let j = 0; j < 6; j++) k.add(cylY(46 - j * 5, 5, 40), j % 2 ? MAT.orange : MAT.black, 0, y0 - 6 - j * 7, 0);
    k.add(cylY(34, 6, 40), MAT.dark, 0, y, 0);
    k.add(geo('lensG', () => new THREE.SphereGeometry(26, 32, 12, 0, Math.PI * 2, Math.PI / 2, Math.PI / 2).scale(1, 0.5, 1)), glow, 0, y - 3, 0);
    k.add(geo('lensR', () => new THREE.TorusGeometry(27, 3, 10, 48).rotateX(Math.PI / 2)), MAT.black, 0, y - 3, 0);
    k.add(cylY(6, 24, 12), MAT.black, 0, y - 22, 0);
    k.add(geo('pod', () => new THREE.SphereGeometry(10, 20, 12)), MAT.white, 0, y - 36, 0);
    k.add(cylZ(4, 4, 12), MAT.lens, 0, y - 36, 9);
  }
  const g = k.bake();
  g.userData.ex = new V3(0, [-50, -140, -220, -290][n], 0);
  return g;
}
/** three sensor turrets on the belly */
function buildTurrets() {
  const k = new Kit();
  for (let i = 0; i < 3; i++) {
    const phi = i * 120 + 60;
    onHull(k, false, phi, 262, () => {
      k.add(cylY(16, 8, 28), MAT.dark, 0, 4, 0);
      k.add(toothRingY(17, 12, 30, 3), MAT.orange, 0, 8, 0);
      k.add(geo('turret', () => new THREE.SphereGeometry(13, 24, 12, 0, Math.PI * 2, 0, Math.PI / 2)), MAT.white, 0, 9, 0);
      k.add(cylZ(4, 16, 12), MAT.black, 0, 15, 12);
      k.add(cylZ(2.4, 2, 10), MAT.lens, 0, 15, 20.5);
    });
  }
  const g = k.bake();
  g.userData.ex = new V3(0, -60, 0);
  return g;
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
  add(buildSeam());
  for (let i = 0; i < 12; i++) add(innerPetal(true, i)), add(innerPetal(false, i));
  for (let i = 0; i < 24; i++) add(outerPlate(true, i)), add(outerPlate(false, i));
  for (let i = 0; i < 16; i++) if (i !== 0 && i !== 15) add(rimModule(i));
  add(buildEye());
  add(buildHalo());
  SD.fanPhi.forEach((p, i) => add(buildNacelle(p, [10, -8, 12, -6][i])));
  add(buildCollar());
  add(buildGyroBase());
  add(buildGyro());
  add(buildDome());
  add(buildMast());
  for (let n = 0; n < 4; n++) add(driveRing(n));
  add(buildTurrets());
  const update = (ex = 0) => {
    for (const g of parts) g.position.copy(g.userData.ex).multiplyScalar(ex);
  };
  return {root, update};
}
