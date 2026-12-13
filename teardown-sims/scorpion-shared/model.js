// Telson SC-8 geometry, built from code in millimetres (the root is scaled to metres): a white armoured shell over a
// dark chassis, orange gear servos at every joint. update(pose, ch) places every part from kin.js's pose; nothing
// here decides where anything goes.
import * as THREE from 'three';
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js';
import {footOf, LEGS, SC, apart} from './kin.js';

const V3 = THREE.Vector3;
export const MAT = {
  white: new THREE.MeshStandardMaterial({color: '#f1efea', roughness: 0.5, metalness: 0, envMapIntensity: 0.55}),
  shell2: new THREE.MeshStandardMaterial({color: '#e4e1db', roughness: 0.52, metalness: 0, envMapIntensity: 0.5}),
  dark: new THREE.MeshStandardMaterial({color: '#2a2b2f', roughness: 0.55, metalness: 0.25, envMapIntensity: 0.5}),
  black: new THREE.MeshStandardMaterial({color: '#141518', roughness: 0.5, metalness: 0.2, envMapIntensity: 0.5}),
  orange: new THREE.MeshStandardMaterial({color: '#e8512a', roughness: 0.48, metalness: 0.05, envMapIntensity: 0.55}),
  steel: new THREE.MeshStandardMaterial({color: '#aeb2b8', roughness: 0.45, metalness: 0.75, envMapIntensity: 0.5}),
  lens: new THREE.MeshStandardMaterial({color: '#0d0e10', roughness: 0.18, metalness: 0.4, envMapIntensity: 0.9}),
};
const GEO = new Map();
const geo = (key, make) => {
  if (!GEO.has(key)) GEO.set(key, make());
  return GEO.get(key);
};
const rbox = (w, h, d, r = 4) => geo(`rb${w}/${h}/${d}/${r}`, () => new RoundedBoxGeometry(w, h, d, 3, r));
/** a spur gear, axis along x, n teeth */
const gearGeo = (R, n, t) =>
  geo(`g${R}/${n}/${t}`, () => {
    const s = new THREE.Shape();
    const ri = R * 0.86;
    for (let i = 0; i < n; i++) {
      const a0 = (i / n) * Math.PI * 2;
      const da = (Math.PI * 2) / n;
      const pts = [[ri, a0], [R, a0 + da * 0.18], [R, a0 + da * 0.5], [ri, a0 + da * 0.68]];
      pts.forEach(([r, a], j) => (i === 0 && j === 0 ? s.moveTo(r * Math.cos(a), r * Math.sin(a)) : s.lineTo(r * Math.cos(a), r * Math.sin(a))));
    }
    s.closePath();
    const hole = new THREE.Path();
    hole.absarc(0, 0, R * 0.42, 0, Math.PI * 2, true);
    s.holes.push(hole);
    const g = new THREE.ExtrudeGeometry(s, {depth: t, bevelEnabled: false, curveSegments: 6});
    g.translate(0, 0, -t / 2);
    g.rotateY(Math.PI / 2);
    return g;
  });
const cyl = (r, h, seg = 28) => geo(`c${r}/${h}`, () => new THREE.CylinderGeometry(r, r, h, seg).rotateZ(Math.PI / 2));
const mesh = (g, m, parent, x = 0, y = 0, z = 0) => {
  const o = new THREE.Mesh(g, m);
  o.position.set(x, y, z);
  o.castShadow = true;
  o.receiveShadow = true;
  parent.add(o);
  return o;
};
/** a servo: an orange gear each side of a dark hub, axis along local x, w apart */
function servo(parent, R, w, x = 0, y = 0, z = 0) {
  const g = new THREE.Group();
  g.position.set(x, y, z);
  mesh(cyl(R * 0.78, w), MAT.dark, g);
  for (const s of [-1, 1]) {
    mesh(gearGeo(R, Math.max(12, Math.round(R * 0.9)), 5), MAT.orange, g, (s * w) / 2, 0, 0);
    mesh(cyl(R * 0.4, 6.5), MAT.black, g, (s * w) / 2, 0, 0);
    mesh(cyl(R * 0.14, 8), MAT.steel, g, (s * (w + 1)) / 2, 0, 0);
  }
  parent.add(g);
  return g;
}

// a link that runs along its local +z from 0 to len; orient() points it from one joint to the next
const Z = new V3(0, 0, 1);
const tmpM = new THREE.Matrix4();
const a = new V3();
const b = new V3();
const up = new V3();
function orient(g, from, to, hinge) {
  a.set(from[0], from[1], from[2]);
  b.set(to[0], to[1], to[2]);
  g.position.copy(a);
  const z = b.clone().sub(a).normalize();
  up.crossVectors(z, hinge).normalize();
  tmpM.lookAt(b, a, up);
  g.quaternion.setFromRotationMatrix(tmpM);
}
const hingeOf = (dir) => new V3(dir[2], 0, -dir[0]).normalize();

function buildLeg(L) {
  const p = {};
  p.hip = new THREE.Group();
  mesh(rbox(34, 36, 34, 5), MAT.dark, p.hip, 0, 0, 0);
  mesh(rbox(8, 26, 26, 3), MAT.orange, p.hip, L.s * 18, 0, 0);
  p.coxa = new THREE.Group();
  servo(p.coxa, 15, 30, 0, 0, SC.coxa);
  p.femur = new THREE.Group();
  mesh(rbox(24, 22, SC.femur - 22, 6), MAT.white, p.femur, 0, 0, SC.femur / 2);
  mesh(rbox(10, 3, SC.femur - 36, 1.4), MAT.orange, p.femur, 0, 11.5, SC.femur / 2);
  mesh(rbox(26, 10, 18, 3), MAT.dark, p.femur, 0, -6, SC.femur / 2);
  servo(p.femur, 15, 30, 0, 0, SC.femur);
  p.tibia = new THREE.Group();
  mesh(rbox(22, 22, 86, 6), MAT.white, p.tibia, 0, 0, 58);
  mesh(rbox(16, 18, 24, 4), MAT.orange, p.tibia, 0, 0, 108);
  mesh(rbox(18, 18, 20, 4), MAT.dark, p.tibia, 0, 0, 128);
  const spike = new THREE.Mesh(geo('spike', () => new THREE.ConeGeometry(6, 26, 14).rotateX(Math.PI / 2)), MAT.black);
  spike.position.set(0, 0, SC.tibia - 11);
  spike.castShadow = true;
  p.tibia.add(spike);
  p.root = new THREE.Group();
  p.root.add(p.hip, p.coxa, p.femur, p.tibia);
  return p;
}

function buildClaw(s) {
  const c = {segs: []};
  c.root = new THREE.Group();
  const widths = [26, 30];
  for (let i = 0; i < 2; i++) {
    const g = new THREE.Group();
    servo(g, 15, widths[i] + 8, 0, 0, 0);
    mesh(rbox(widths[i], 24, SC.clawLen[i] - 24, 6), MAT.white, g, 0, 0, SC.clawLen[i] / 2);
    mesh(rbox(8, 3, SC.clawLen[i] - 40, 1.4), MAT.orange, g, 0, 12.5, SC.clawLen[i] / 2);
    c.segs.push(g);
    c.root.add(g);
  }
  // the hand: a big armoured chela, the gear train inside, the fixed and the movable finger at its end
  const h = new THREE.Group();
  servo(h, 17, 42, 0, 0, 0);
  mesh(rbox(54, 46, SC.clawLen[2] - 18, 12), MAT.white, h, 0, 2, SC.clawLen[2] / 2 + 4);
  mesh(rbox(56, 8, 40, 3), MAT.orange, h, 0, 20, SC.clawLen[2] / 2 + 14);
  mesh(rbox(40, 30, 26, 6), MAT.dark, h, 0, -10, SC.clawLen[2] - 6);
  servo(h, 12, 50, 0, 6, SC.clawLen[2] - 12);
  const fixed = new THREE.Group();
  fixed.position.set(-s * 12, -4, SC.clawLen[2]);
  mesh(geo('finger', () => new THREE.ConeGeometry(11, SC.finger, 4).rotateX(Math.PI / 2).rotateZ(Math.PI / 4).translate(0, 0, SC.finger / 2)), MAT.dark, fixed);
  mesh(rbox(14, 6, 30, 2), MAT.orange, fixed, 0, 7, 16);
  const mov = new THREE.Group();
  mov.position.set(s * 14, -4, SC.clawLen[2] - 6);
  mesh(geo('finger', null), MAT.orange, mov);
  mesh(rbox(14, 6, 30, 2), MAT.dark, mov, 0, 7, 16);
  h.add(fixed, mov);
  c.hand = h;
  c.mov = mov;
  c.root.add(h);
  return c;
}

function buildTail() {
  const t = {links: []};
  t.root = new THREE.Group();
  SC.tailLen.forEach((Lk, i) => {
    const g = new THREE.Group();
    const w = 64 - i * 4;
    const R = 26 - i * 1.5;
    servo(g, R, w + 6, 0, 0, 0);
    mesh(rbox(w, 44 - i * 2, Lk - 30, 8), MAT.white, g, 0, 4, Lk / 2 + 2);
    mesh(rbox(w * 0.62, 50 - i * 2, 14, 4), MAT.dark, g, 0, 2, Lk / 2 + 2);
    mesh(rbox(w + 2, 6, Lk - 44, 2), MAT.orange, g, 0, 24 - i, Lk / 2 + 2);
    mesh(rbox(w * 0.5, 16, Lk - 20, 4), MAT.dark, g, 0, -16, Lk / 2);
    t.links.push(g);
    t.root.add(g);
  });
  const bulb = new THREE.Group();
  servo(bulb, 18, 40, 0, 0, 0);
  const prof = [[0.1, 6], [20, 10], [28, 26], [26, 44], [14, 56], [6, 60]].map(([r, z]) => new THREE.Vector2(r, z));
  const lathe = geo('bulb', () => new THREE.LatheGeometry(prof, 32).rotateX(Math.PI / 2));
  mesh(lathe, MAT.white, bulb);
  mesh(geo('bulbband', () => new THREE.CylinderGeometry(28.5, 28.5, 9, 32).rotateX(Math.PI / 2)), MAT.orange, bulb, 0, 0, 26);
  t.bulb = bulb;
  const sting = new THREE.Group();
  mesh(geo('sting', () => new THREE.ConeGeometry(9, SC.sting + 8, 18).rotateX(Math.PI / 2).translate(0, 0, (SC.sting + 8) / 2 - 4)), MAT.black, sting);
  t.sting = sting;
  t.root.add(bulb, sting);
  return t;
}

function buildBody() {
  const B = {plates: [], root: new THREE.Group()};
  // the chassis: a dark core the full length, where every hip and the tail servo mount
  mesh(rbox(98, 44, 330, 10), MAT.dark, B.root, 0, -6, -24);
  for (const s of [-1, 1]) mesh(rbox(10, 30, 180, 4), MAT.black, B.root, s * 50, -6, 4);
  // the carapace front shell over the prosoma
  B.head = new THREE.Group();
  mesh(rbox(132, 40, 112, 16), MAT.white, B.head, 0, 24, 100);
  mesh(rbox(20, 6, 100, 2), MAT.orange, B.head, 0, 45, 96);
  for (const s of [-1, 1]) mesh(rbox(6, 4, 70, 1.5), MAT.dark, B.head, s * 38, 44.5, 92);
  B.root.add(B.head);
  // the sensor head: a dark visor, the main optic, two lateral optics
  B.sensor = new THREE.Group();
  mesh(rbox(112, 46, 34, 10), MAT.dark, B.sensor, 0, 8, 166);
  const ring = new THREE.Mesh(geo('ring', () => new THREE.TorusGeometry(19, 5, 14, 40)), MAT.orange);
  ring.position.set(0, 10, 184);
  B.sensor.add(ring);
  mesh(geo('lensS', () => new THREE.SphereGeometry(15, 32, 16)), MAT.lens, B.sensor, 0, 10, 180);
  for (const s of [-1, 1]) {
    mesh(geo('lensL', () => new THREE.SphereGeometry(6.5, 20, 10)), MAT.lens, B.sensor, s * 42, 14, 183);
    mesh(geo('ringL', () => new THREE.TorusGeometry(7.5, 1.8, 8, 24)), MAT.white, B.sensor, s * 42, 14, 184);
  }
  B.root.add(B.sensor);
  // seven mesosoma plates, overlapping like armour, an orange band on every other one
  const W = [150, 156, 156, 150, 140, 126, 110];
  W.forEach((w, i) => {
    const g = new THREE.Group();
    const z = 40 - i * 34 - 17;
    g.userData.z = z;
    mesh(rbox(w, 26, 40, 9), MAT.white, g, 0, 0, 0);
    mesh(rbox(w - 16, 8, 30, 3), MAT.shell2, g, 0, 13, -2);
    if (i % 2 === 0) mesh(rbox(w + 2, 7, 10, 2), MAT.orange, g, 0, 6, 8);
    for (const s of [-1, 1]) mesh(cyl(3.2, 4, 10), MAT.dark, g, s * (w / 2 - 1), 4, -6);
    g.position.set(0, 30, z);
    B.plates.push(g);
    B.root.add(g);
  });
  // the tail mount
  servo(B.root, 24, 70, 0, SC.tailBase[1], SC.tailBase[2]);
  return B;
}

export function buildScorpion() {
  const root = new THREE.Group();
  root.scale.setScalar(0.001);
  root.position.y = SC.bodyH * 0.001;
  const body = buildBody();
  const legs = LEGS.map(buildLeg);
  const clawL = buildClaw(1);
  const clawR = buildClaw(-1);
  const tail = buildTail();
  root.add(body.root, clawL.root, clawR.root, tail.root, ...legs.map((l) => l.root));

  // the gait trace: every foot's loop in body space at full stride
  const traceMat = new THREE.LineBasicMaterial({color: '#e8512a', transparent: true, opacity: 0, depthWrite: false});
  const trace = new THREE.Group();
  for (const L of LEGS) {
    const pts = [];
    for (let k = 0; k <= 80; k++) {
      const f = footOf(L, {phase: k / 80 - L.off, walk: 1, liftL2: 0}).foot;
      pts.push(new V3(f[0], f[1] + 1, f[2]));
    }
    trace.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), traceMat));
  }
  root.add(trace);

  const update = (P, ch, opts = {}) => {
    const all = ch.apart.all;
    // legs: hip block, coxa, femur, tibia between the IK joints, pulled apart when isolated or exploded
    P.legs.forEach((l, i) => {
      const g = legs[i];
      const gap = 26 * (l.id === 'L2' ? ch.apart.legL2 : all);
      const pts = apart(l.pts, gap);
      const hinge = hingeOf(l.dir);
      const out = [l.s * all * 30, 0, 0];
      const q = pts.map((p) => [p[0] + out[0], p[1], p[2]]);
      g.hip.position.set(q[0][0], q[0][1], q[0][2]);
      g.hip.rotation.y = Math.atan2(l.dir[0], l.dir[2]);
      orient(g.coxa, q[0], q[1], hinge);
      orient(g.femur, q[1], q[2], hinge);
      orient(g.tibia, q[2], q[3], hinge);
    });
    // claws
    for (const [c, k, s] of [[clawL, P.clawL, 1], [clawR, P.clawR, -1]]) {
      const gap = 24 * (s > 0 ? ch.apart.clawL : all);
      const pts = apart(k.pts, gap).map((p) => [p[0] + s * all * 20, p[1], p[2] + all * 40]);
      for (let i = 0; i < 2; i++) orient(c.segs[i], pts[i], pts[i + 1], new V3(0, 1, 0).cross(new V3(...pts[i + 1]).sub(new V3(...pts[i])).normalize()).normalize());
      const d = [pts[3][0] - pts[2][0], pts[3][1] - pts[2][1], pts[3][2] - pts[2][2]];
      orient(c.hand, pts[2], pts[3], hingeOf(d));
      c.mov.rotation.y = (s * k.aperture * Math.PI) / 180;
    }
    // tail: five links, the bulb, the stinger
    {
      const gap = 30 * ch.apart.tail;
      const pts = apart(P.tail.pts, gap).map((p) => [p[0], p[1] + all * 30, p[2] - all * 40]);
      const X = new V3(1, 0, 0);
      for (let i = 0; i < 5; i++) orient(tail.links[i], pts[i], pts[i + 1], X);
      orient(tail.bulb, pts[5], pts[6], X);
      orient(tail.sting, pts[6], pts[7], X);
    }
    // body: the plates rise in a fan, the head shell lifts, the sensor head slides forward
    const ca = Math.max(ch.apart.carapace, all);
    body.plates.forEach((g, i) => {
      g.position.y = 30 + ca * (34 + 10 * i);
      g.rotation.x = -ca * 0.12 * (i - 3);
    });
    body.head.position.set(0, ca * 44, ca * 10);
    const sa = Math.max(ch.apart.sensors, all);
    body.sensor.position.set(0, sa * 16, sa * 70);
    traceMat.opacity = 0.85 * (opts.trace ?? 0);
    trace.visible = traceMat.opacity > 0.01;
  };
  return {root, update, parts: {body, legs, clawL, clawR, tail}};
}
