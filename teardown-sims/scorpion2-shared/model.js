// Telson SC-8 (v2) geometry, built from code in millimetres (the root is scaled to metres). A black frame under bolted
// white armour: black toothed gear servos with orange ring faces on the tail, black drum joints with an orange band on
// the legs and claws, slotted and riveted plates everywhere. update(pose, ch) places every part from kin.js's pose;
// nothing here decides where anything goes. Each rigid part is baked into one mesh per material (few draw calls).
import * as THREE from 'three';
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';
import {footOf, LEGS, SC, apart} from './kin.js';

const V3 = THREE.Vector3;
const std = (color, roughness, metalness, env = 0.55) => new THREE.MeshStandardMaterial({color, roughness, metalness, envMapIntensity: env});
export const MAT = {
  white: std('#f2f0ec', 0.42, 0, 0.6),
  shell2: std('#dedbd5', 0.5, 0, 0.5),
  dark: std('#2b2c30', 0.5, 0.3, 0.55),
  black: std('#121315', 0.42, 0.25, 0.6),
  orange: std('#e8512a', 0.42, 0.05, 0.6),
  steel: std('#a9adb3', 0.35, 0.8, 0.6),
  grey: std('#8d8f93', 0.4, 0.5, 0.5),
  lens: std('#0b0c0e', 0.12, 0.5, 1.0),
  glass: new THREE.MeshStandardMaterial({color: '#dfe6ea', roughness: 0.06, metalness: 0.1, transparent: true, opacity: 0.32, envMapIntensity: 1.2, depthWrite: false}),
};

// ------------------------------------------------------------------ shared geometry
const GEO = new Map();
const geo = (key, make) => {
  if (!GEO.has(key)) GEO.set(key, make());
  return GEO.get(key);
};
const rbox = (w, h, d, r = 3) => geo(`rb${w}/${h}/${d}/${r}`, () => new RoundedBoxGeometry(w, h, d, 2, Math.min(r, w / 2 - 0.01, h / 2 - 0.01, d / 2 - 0.01)));
/** cylinder, axis along x */
const cylX = (r, h, seg = 24) => geo(`cx${r}/${h}/${seg}`, () => new THREE.CylinderGeometry(r, r, h, seg).rotateZ(Math.PI / 2));
/** cylinder, axis along z */
const cylZ = (r, h, seg = 24, r2 = r) => geo(`cz${r}/${h}/${seg}/${r2}`, () => new THREE.CylinderGeometry(r2, r, h, seg).rotateX(Math.PI / 2));
/** cylinder, axis along y */
const cylY = (r, h, seg = 24) => geo(`cy${r}/${h}/${seg}`, () => new THREE.CylinderGeometry(r, r, h, seg));
/** a flat ring (annulus), axis along x */
const ringX = (R, r, t, seg = 40) =>
  geo(`rg${R}/${r}/${t}`, () => {
    const s = new THREE.Shape();
    s.absarc(0, 0, R, 0, Math.PI * 2, false);
    const h = new THREE.Path();
    h.absarc(0, 0, r, 0, Math.PI * 2, true);
    s.holes.push(h);
    return new THREE.ExtrudeGeometry(s, {depth: t, bevelEnabled: false, curveSegments: seg}).translate(0, 0, -t / 2).rotateY(Math.PI / 2);
  });
/** a spur gear, axis along x, n teeth */
const gearX = (R, n, t) =>
  geo(`g${R}/${n}/${t}`, () => {
    const s = new THREE.Shape();
    const ri = R * 0.87;
    for (let i = 0; i < n; i++) {
      const a0 = (i / n) * Math.PI * 2;
      const da = (Math.PI * 2) / n;
      const pts = [[ri, a0], [R, a0 + da * 0.2], [R, a0 + da * 0.48], [ri, a0 + da * 0.68]];
      pts.forEach(([r, a], j) => (i === 0 && j === 0 ? s.moveTo(r * Math.cos(a), r * Math.sin(a)) : s.lineTo(r * Math.cos(a), r * Math.sin(a))));
    }
    s.closePath();
    return new THREE.ExtrudeGeometry(s, {depth: t, bevelEnabled: false}).translate(0, 0, -t / 2).rotateY(Math.PI / 2);
  });

// ------------------------------------------------------------------ the kit: collect primitives, bake per material
const _q = new THREE.Quaternion();
const _e = new THREE.Euler();
const _s = new V3();
const _p = new V3();
class Kit {
  constructor() {
    this.items = new Map();
    this.stack = [new THREE.Matrix4()];
  }
  get M() {
    return this.stack[this.stack.length - 1];
  }
  /** enter a local frame: translate, then rotate (xyz euler) */
  push(x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0) {
    const m = new THREE.Matrix4().compose(_p.set(x, y, z), _q.setFromEuler(_e.set(rx, ry, rz)), _s.set(1, 1, 1));
    this.stack.push(this.M.clone().multiply(m));
    return this;
  }
  pushM(m) {
    this.stack.push(this.M.clone().multiply(m));
    return this;
  }
  pop() {
    this.stack.pop();
    return this;
  }
  add(g, mat, x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0, sx = 1, sy = 1, sz = 1) {
    const m = new THREE.Matrix4().compose(_p.set(x, y, z), _q.setFromEuler(_e.set(rx, ry, rz)), _s.set(sx, sy, sz));
    if (!this.items.has(mat)) this.items.set(mat, []);
    this.items.get(mat).push([g, this.M.clone().multiply(m)]);
    return this;
  }
  bake(group = new THREE.Group()) {
    for (const [mat, list] of this.items) {
      const geos = list.map(([g, m]) => {
        const c = g.index ? g.toNonIndexed() : g.clone();
        for (const k of Object.keys(c.attributes)) if (!['position', 'normal', 'uv'].includes(k)) c.deleteAttribute(k);
        c.clearGroups();
        c.applyMatrix4(m);
        return c;
      });
      const o = new THREE.Mesh(mergeGeometries(geos), mat);
      o.castShadow = mat !== MAT.glass;
      o.receiveShadow = true;
      group.add(o);
    }
    return group;
  }
}

// ------------------------------------------------------------------ components (axis conventions: links run along +z, hinges along x)
/** tail servo: a black toothed gear each side, an orange ring face, a black hub, a grey cap, hub bolts */
function gearServo(k, R, w) {
  k.add(cylX(R * 0.74, w), MAT.dark);
  for (const s of [-1, 1]) {
    const x = (s * w) / 2;
    k.add(gearX(R, Math.max(14, Math.round(R * 0.62)), 7), MAT.black, x);
    k.add(ringX(R * 0.84, R * 0.56, 3), MAT.orange, x + s * 4.5);
    k.add(cylX(R * 0.56, 5), MAT.black, x + s * 4);
    k.add(cylX(R * 0.2, 4), MAT.grey, x + s * 6.5);
    k.add(cylX(R * 0.08, 3), MAT.white, x + s * 8.3);
    for (let i = 0; i < 6; i++) {
      const a = (i / 6) * Math.PI * 2;
      k.add(cylX(R * 0.045 + 0.6, 2, 8), MAT.grey, x + s * 6.8, Math.cos(a) * R * 0.38, Math.sin(a) * R * 0.38);
    }
  }
}
/** leg/claw joint: a black drum, an orange band round its middle, dotted end faces */
function drum(k, r, w, band = 0.18) {
  k.add(cylX(r, w, 28), MAT.black);
  k.add(cylX(r * 1.035, w * band, 28), MAT.orange);
  for (const s of [-1, 1]) {
    k.add(cylX(r * 0.78, 1.6, 24), MAT.dark, (s * w) / 2 + s * 0.6);
    k.add(cylX(r * 0.2, 2.4, 14), MAT.grey, (s * w) / 2 + s * 1);
    for (let i = 0; i < 6; i++) {
      const a = (i / 6) * Math.PI * 2 + 0.3;
      k.add(cylX(r * 0.085 + 0.4, 2, 8), MAT.black, (s * w) / 2 + s * 1.1, Math.cos(a) * r * 0.52, Math.sin(a) * r * 0.52);
    }
  }
}
/** rivets in a row along z on a face at (x, y), axis of the rivet along ax */
function rivets(k, n, x, y, z0, z1, ax = 'x', r = 1.4) {
  const g = ax === 'x' ? cylX(r, 2, 8) : ax === 'y' ? cylY(r, 2, 8) : cylZ(r, 2, 8);
  for (let i = 0; i < n; i++) k.add(g, MAT.black, x, y, n === 1 ? (z0 + z1) / 2 : z0 + ((z1 - z0) * i) / (n - 1));
}
/** a bolted white armour plate on the side face at x (outward sign s), h tall, l long, centred at (y, z) */
function sidePanel(k, s, x, y, z, h, l) {
  k.add(rbox(5, h, l, 2), MAT.white, x + s * 2.5, y, z);
  // two machined slots and a step line
  k.add(rbox(1.2, 3, l * 0.46, 0.5), MAT.black, x + s * 5.2, y + h * 0.16, z - l * 0.08);
  k.add(rbox(1.2, 3, l * 0.3, 0.5), MAT.black, x + s * 5.2, y - h * 0.12, z - l * 0.16);
  k.add(rbox(1.0, h * 0.84, 1.2, 0.4), MAT.shell2, x + s * 5.1, y, z + l * 0.32);
  for (const dy of [-1, 1]) for (const dz of [-1, 1]) k.add(cylX(1.5, 2, 8), MAT.black, x + s * 5.4, y + dy * (h / 2 - 4), z + dz * (l / 2 - 4));
}
/** a white square-section limb box between z0 and z1, with black bands and a side slot */
function limb(k, w, h, z0, z1, bands = []) {
  const l = z1 - z0;
  k.add(rbox(w, h, l, 3), MAT.white, 0, 0, (z0 + z1) / 2);
  for (const b of bands) k.add(rbox(w + 1.6, h + 1.6, 4.5, 1.2), MAT.black, 0, 0, z0 + l * b);
  for (const s of [-1, 1]) {
    k.add(rbox(1.2, 2.4, l * 0.36, 0.5), MAT.black, (s * w) / 2 + s * 0.5, h * 0.18, z0 + l * 0.55);
    k.add(cylX(1.3, 2, 8), MAT.black, (s * w) / 2 + s * 0.6, -h * 0.25, z0 + l * 0.22);
    k.add(cylX(1.3, 2, 8), MAT.black, (s * w) / 2 + s * 0.6, -h * 0.25, z0 + l * 0.82);
  }
}
/** a tapered tube along a curve: r0 at the start, r1 at the end */
function taperTube(curve, r0, r1, segs = 32, radial = 14) {
  const pos = [];
  const idx = [];
  const frames = curve.computeFrenetFrames(segs, false);
  for (let i = 0; i <= segs; i++) {
    const u = i / segs;
    const c = curve.getPointAt(u);
    const r = r0 + (r1 - r0) * Math.pow(u, 0.9);
    for (let j = 0; j <= radial; j++) {
      const a = (j / radial) * Math.PI * 2;
      const n = frames.normals[i].clone().multiplyScalar(Math.cos(a)).add(frames.binormals[i].clone().multiplyScalar(Math.sin(a)));
      pos.push(c.x + n.x * r, c.y + n.y * r, c.z + n.z * r);
    }
  }
  for (let i = 0; i < segs; i++)
    for (let j = 0; j < radial; j++) {
      const a = i * (radial + 1) + j;
      const b = a + radial + 1;
      idx.push(a, b, a + 1, b, b + 1, a + 1);
    }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(new Array((pos.length / 3) * 2).fill(0), 2));
  g.setIndex(idx);
  g.computeVertexNormals();
  return g;
}
/** a curved hooked finger lying in the x–z plane, curling toward +x·c, extruded t thick along y */
const fingerGeo = (L, c, t) =>
  geo(`fg${L}/${c}/${t}`, () => {
    const s = new THREE.Shape();
    s.moveTo(0, -c * 9);
    s.quadraticCurveTo(L * 0.62, -c * 13, L, c * 9);
    s.quadraticCurveTo(L * 0.55, c * 1, 0, c * 10);
    s.closePath();
    const g = new THREE.ExtrudeGeometry(s, {depth: t, bevelEnabled: true, bevelThickness: 1.6, bevelSize: 1.6, bevelSegments: 1, curveSegments: 14});
    g.translate(0, 0, -t / 2);
    // shape x → z (along the finger), shape y → x (sideways), extrusion → y
    g.applyMatrix4(new THREE.Matrix4().makeBasis(new V3(0, 0, 1), new V3(1, 0, 0), new V3(0, 1, 0)));
    return g;
  });
/** a point on the finger's inner edge at u (0..1), for its serrations */
const fingerInner = (L, c, u) => {
  const v = 1 - u;
  const P0 = [L, c * 9];
  const P1 = [L * 0.55, c * 1];
  const P2 = [0, c * 10];
  return [v * v * P0[0] + 2 * v * u * P1[0] + u * u * P2[0], v * v * P0[1] + 2 * v * u * P1[1] + u * u * P2[1]];
};

// ------------------------------------------------------------------ orientation helpers
// a link runs along its local +z from 0 to len; orient() points it from one joint to the next, local x on the hinge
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

// ------------------------------------------------------------------ assemblies
function buildLeg(L) {
  const p = {};
  // hip: a yaw drum standing upright on a dark mount, a white shoulder cap
  let k = new Kit();
  k.add(rbox(30, 30, 30, 5), MAT.dark, 0, -4, 0);
  k.push(0, 6, 0, 0, 0, Math.PI / 2);
  drum(k, 15, 30);
  k.pop();
  k.add(rbox(26, 8, 22, 3), MAT.white, 0, 24, 0);
  rivets(k, 2, 0, 28.5, -6, 6, 'y');
  p.hip = k.bake();
  // coxa: a short dark knuckle, the femur pitch drum at its end
  k = new Kit();
  k.add(rbox(18, 20, SC.coxa, 3), MAT.dark, 0, 0, SC.coxa / 2);
  k.push(0, 0, SC.coxa);
  drum(k, 16, 34);
  k.pop();
  p.coxa = k.bake();
  // femur: a white square box with black bands, the knee drum at the top of the arch
  k = new Kit();
  limb(k, 22, 24, 14, SC.femur - 14, [0.12, 0.88]);
  k.add(rbox(3, 4, SC.femur * 0.4, 1), MAT.orange, 0, 12.5, SC.femur * 0.5);
  k.push(0, 0, SC.femur);
  drum(k, 17, 36);
  k.pop();
  p.femur = k.bake();
  // tibia: the long white shank, an ankle drum, a short lower shank, a collar and the spike
  k = new Kit();
  const T = SC.tibia;
  limb(k, 20, 22, 15, T * 0.6, [0.15, 0.85]);
  k.push(0, 0, T * 0.66);
  drum(k, 12, 26);
  k.pop();
  limb(k, 14, 15, T * 0.66 + 10, T * 0.85, [0.5]);
  k.add(cylZ(8.5, 6, 20), MAT.black, 0, 0, T * 0.86);
  k.add(cylZ(8.8, 3.5, 20), MAT.orange, 0, 0, T * 0.885);
  k.add(cylZ(7.5, T * 0.11, 18, 1.4), MAT.black, 0, 0, T * 0.9 + (T * 0.11) / 2);
  k.add(cylZ(1.6, 5, 10, 0.2), MAT.orange, 0, 0, T - 2.5);
  p.tibia = k.bake();
  p.root = new THREE.Group();
  p.root.add(p.hip, p.coxa, p.femur, p.tibia);
  return p;
}

function buildClaw(s) {
  const c = {segs: []};
  c.root = new THREE.Group();
  // two arm links: a drum at the joint, a white box with an orange edge
  for (let i = 0; i < 2; i++) {
    const k = new Kit();
    const L = SC.clawLen[i];
    drum(k, 15, 34);
    limb(k, 24 + i * 4, 22, 14, L - 4, [0.2, 0.86]);
    k.add(rbox(2.4, 4, L * 0.5, 0.8), MAT.orange, s * (13 + i * 2), 6, L * 0.55);
    rivets(k, 3, 0, 12, L * 0.3, L * 0.7, 'y');
    const g = k.bake();
    c.segs.push(g);
    c.root.add(g);
  }
  // the hand: a drum, a long capsule shell with orange edge stripes, a glass window over the gear train
  const k = new Kit();
  const H = SC.clawLen[2];
  drum(k, 18, 44);
  const prof = [[0.1, 0], [16, 3], [24, 12], [27, 28], [27, 62], [24, 82], [17, 94], [10, 99]].map(([r, z]) => new THREE.Vector2(r, z));
  const shell = geo('palm', () => new THREE.LatheGeometry(prof, 30).rotateX(Math.PI / 2));
  k.add(shell, MAT.white, 0, 0, 6, 0, 0, 0, 1.12, 0.86, 1);
  k.add(rbox(3, 5, 66, 1.2), MAT.orange, s * 29.5, 4, 52);
  k.add(rbox(3, 3, 40, 1), MAT.orange, -s * 29.5, 6, 60);
  k.add(rbox(18, 3, 30, 1.2), MAT.black, -s * 6, 23.5, 40);
  k.add(rbox(20, 4, 34, 2), MAT.dark, s * 8, 22.5, 56);
  k.add(gearX(7, 12, 3), MAT.orange, s * 8, 24.5, 50, 0, 0, Math.PI / 2);
  k.add(gearX(5, 10, 3), MAT.grey, s * 8, 24.5, 62, 0, 0, Math.PI / 2);
  rivets(k, 5, s * 22, 12, 24, 86, 'x', 1.3);
  rivets(k, 5, -s * 22, 12, 24, 86, 'x', 1.3);
  k.add(rbox(38, 26, 14, 5), MAT.dark, 0, -6, H - 4);
  k.push(0, -4, H - 8);
  drum(k, 11, 46);
  k.pop();
  c.hand = k.bake();
  // the fixed finger: a black hook curling inward; the movable finger: a black hook with an orange serrated edge
  const F = SC.finger;
  const fk = new Kit();
  fk.add(fingerGeo(F, s, 13), MAT.black);
  fk.add(rbox(14, 15, 16, 3), MAT.dark, -s * 1, 0, 6);
  const fixed = fk.bake();
  fixed.position.set(-s * 14, -4, H);
  const mk = new Kit();
  mk.add(fingerGeo(F, -s, 14), MAT.black);
  for (let i = 1; i <= 7; i++) {
    const [u, v] = fingerInner(F, -s, 0.12 + i * 0.1);
    mk.add(rbox(3, 15, 3.2, 0.6), MAT.orange, v + s * 0.6, 0, u, 0, 0.5 * s, 0);
  }
  mk.add(rbox(14, 16, 16, 3), MAT.dark, s * 1, 0, 6);
  const mov = mk.bake();
  mov.position.set(s * 14, -4, H - 4);
  c.hand.add(fixed, mov);
  c.mov = mov;
  c.root.add(c.hand);
  return c;
}

function buildTail() {
  const t = {links: []};
  t.root = new THREE.Group();
  SC.tailLen.forEach((Lk, i) => {
    const k = new Kit();
    const w = 54 - i * 3.5; // frame width
    const h = 44 - i * 3; // frame height
    const R = Math.min(34, Lk * 0.33); // servo radius
    gearServo(k, R, w + 4);
    // the black frame: two side rails and a spine, a gear train visible between them
    for (const s of [-1, 1]) k.add(rbox(6, h, Lk - 8, 2), MAT.black, (s * (w - 6)) / 2, 0, Lk / 2);
    k.add(rbox(w - 12, h * 0.5, Lk - 20, 3), MAT.dark, 0, -h * 0.12, Lk / 2);
    k.add(gearX(h * 0.26, 12, 4), MAT.orange, 0, h * 0.2, Lk * 0.42);
    k.add(gearX(h * 0.18, 10, 4), MAT.dark, 0, h * 0.24, Lk * 0.62);
    // bolted white armour: two side plates, a top cover, a belly plate
    const pl = Lk * 0.56;
    const pz = R * 0.95 + pl / 2 + 2;
    for (const s of [-1, 1]) sidePanel(k, s, w / 2, 1, Math.min(pz, Lk - pl / 2 - 2), h * 0.9, pl);
    k.add(rbox(w * 0.78, 5, Lk * 0.48, 2), MAT.white, 0, h / 2 + 2, Lk * 0.56);
    k.add(rbox(w * 0.3, 1.2, Lk * 0.3, 0.5), MAT.black, 0, h / 2 + 4.7, Lk * 0.56);
    rivets(k, 2, w * 0.3, h / 2 + 4.8, Lk * 0.4, Lk * 0.72, 'y', 1.3);
    rivets(k, 2, -w * 0.3, h / 2 + 4.8, Lk * 0.4, Lk * 0.72, 'y', 1.3);
    k.add(rbox(w * 0.66, 5, Lk * 0.4, 2), MAT.shell2, 0, -h / 2 - 2, Lk * 0.55);
    const g = k.bake();
    t.links.push(g);
    t.root.add(g);
  });
  // the telson: a servo, a white housing with a glass inspection window, an orange ribbed collar
  {
    const k = new Kit();
    const T = SC.telson;
    gearServo(k, 22, 38);
    k.add(rbox(40, 40, T * 0.62, 8), MAT.white, 0, 0, T * 0.45);
    for (const s of [-1, 1]) {
      k.add(rbox(2, 20, T * 0.34, 1), MAT.glass, s * 20.5, 2, T * 0.48);
      k.add(gearX(7, 10, 2), MAT.orange, s * 18.5, 2, T * 0.48);
      rivets(k, 2, s * 20.8, -14, T * 0.3, T * 0.66, 'x', 1.3);
    }
    k.add(rbox(28, 1.2, T * 0.3, 0.5), MAT.black, 0, 20.4, T * 0.45);
    for (let i = 0; i < 5; i++) k.add(cylZ(15 - i * 0.9, 3.2, 26), i % 2 ? MAT.black : MAT.orange, 0, 0, T * 0.8 + i * 3.4);
    t.bulb = k.bake();
  }
  // the stinger: a long curved black horn from an orange flared cup, an orange edge stripe
  {
    const k = new Kit();
    const S = SC.sting;
    k.add(cylZ(15, 10, 26, 10), MAT.orange, 0, 0, 3);
    const curve = new THREE.QuadraticBezierCurve3(new V3(0, 0, 0), new V3(0, S * 0.36, S * 0.46), new V3(0, 0, S));
    k.add(geo('horn', () => taperTube(curve, 10, 0.6, 36, 16)), MAT.black);
    const curve2 = new THREE.QuadraticBezierCurve3(new V3(0, -3.2, 8), new V3(0, S * 0.36 - 6.2, S * 0.46), new V3(0, -2.6, S * 0.62));
    k.add(geo('hornstripe', () => taperTube(curve2, 3.2, 1.2, 20, 8)), MAT.orange);
    t.sting = k.bake();
  }
  t.root.add(t.bulb, t.sting);
  return t;
}

// the mesosoma: ten arched plates, overlapping, front to back
const PLATES = Array.from({length: 10}, (_, i) => ({z: 34 - i * 24, w: [104, 112, 116, 118, 118, 116, 112, 106, 98, 90][i]}));
function arch(k, R, L, theta) {
  // a solid sector of a cylinder (axis z), the arc on top
  k.add(geo(`arch${R}/${L}/${theta}`, () => new THREE.CylinderGeometry(R, R, L, 30, 1, false, -theta / 2, theta).rotateX(Math.PI / 2).rotateZ(Math.PI)), MAT.white);
}
function buildBody() {
  const B = {plates: [], root: new THREE.Group()};
  let k = new Kit();
  // the chassis: a dark core, black side rails, the gear trains between them
  k.add(rbox(84, 40, 330, 8), MAT.dark, 0, -8, -40);
  for (const s of [-1, 1]) {
    k.add(rbox(8, 26, 300, 3), MAT.black, s * 46, -8, -40);
    for (let i = 0; i < 6; i++) k.add(gearX(9, 12, 3), i % 2 ? MAT.orange : MAT.grey, s * 41, 10, 40 - i * 44);
    rivets(k, 9, s * 50.5, -14, 60, -180, 'x', 1.4);
  }
  k.add(rbox(60, 14, 300, 4), MAT.black, 0, -30, -40);
  // the bellows up to the tail base: orange and black ribs
  for (let i = 0; i < 6; i++) k.add(cylY(24 - Math.abs(i - 2.5) * 1.2, 5, 28), i % 2 ? MAT.black : MAT.orange, 0, 16 + i * 6, SC.tailBase[2] + 4);
  k.add(rbox(70, 30, 34, 8), MAT.dark, 0, 10, SC.tailBase[2] + 8);
  k.bake(B.root);
  // the prosoma shell: a white front carapace, a glass canopy over the wiring, slots and rivets
  k = new Kit();
  k.add(rbox(118, 30, 92, 14), MAT.white, 0, 18, 104);
  k.add(rbox(88, 6, 70, 3), MAT.shell2, 0, 34, 100);
  for (const s of [-1, 1]) {
    k.add(rbox(4, 3, 40, 1), MAT.orange, s * 36, 35.5, 104, 0, s * 0.25, 0);
    for (let j = 0; j < 3; j++) k.add(rbox(10, 1.4, 2.6, 0.5), MAT.black, s * 48, 33.5, 80 + j * 8);
    rivets(k, 4, s * 56, 24, 70, 136, 'x', 1.4);
  }
  k.add(geo('canopy', () => new THREE.SphereGeometry(30, 28, 14, 0, Math.PI * 2, 0, Math.PI / 2).scale(1, 0.55, 1.25)), MAT.glass, 0, 36, 98);
  k.add(rbox(52, 4, 62, 2), MAT.dark, 0, 37, 98);
  for (const s of [-1, 1]) k.add(cylZ(1.8, 50, 8), MAT.orange, s * 10, 39.5, 98);
  k.add(gearX(9, 12, 3), MAT.grey, 0, 40, 98, 0, 0, Math.PI / 2);
  B.head = k.bake();
  B.root.add(B.head);
  // the sensor head: a dark visor, the main optic (white bezel, orange ring, black pupil), 2 median + 4 lateral optics
  k = new Kit();
  k.add(rbox(100, 44, 30, 10), MAT.dark, 0, 8, 160);
  k.add(cylZ(25, 8, 36), MAT.white, 0, 9, 176);
  k.add(geo('eyering', () => new THREE.TorusGeometry(18, 5.5, 14, 40)), MAT.orange, 0, 9, 181);
  k.add(geo('pupil', () => new THREE.SphereGeometry(14, 28, 14)), MAT.lens, 0, 9, 176);
  k.add(cylZ(4, 2, 16), MAT.grey, 4, 13, 189.5);
  for (const s of [-1, 1]) {
    k.add(cylZ(8, 8, 20), MAT.black, s * 15, 34, 160);
    k.add(geo('ringM', () => new THREE.TorusGeometry(6.5, 2, 8, 24)), MAT.orange, s * 15, 34, 164);
    k.add(geo('lensM', () => new THREE.SphereGeometry(5, 16, 10)), MAT.lens, s * 15, 34, 162);
    for (const j of [0, 1]) {
      k.add(geo('lensL', () => new THREE.SphereGeometry(4.2, 14, 8)), MAT.lens, s * (38 + j * 9), 16 - j * 10, 175 - j * 3);
      k.add(geo('ringL', () => new THREE.TorusGeometry(5, 1.4, 8, 20)), MAT.white, s * (38 + j * 9), 16 - j * 10, 176 - j * 3);
    }
  }
  B.sensor = k.bake();
  B.root.add(B.sensor);
  // ten arched mesosoma plates: slotted, riveted, an orange diagonal accent on every other one
  PLATES.forEach((P, i) => {
    const k = new Kit();
    const R = P.w * 0.6;
    const th = 2 * Math.asin(P.w / 2 / R);
    k.push(0, -R + 22, 0);
    arch(k, R, 30, th);
    // details on the arc: a point at angle a from the top
    const onArc = (ang, dz, g, mat) => {
      k.push(Math.sin(ang) * (R + 0.3), Math.cos(ang) * (R + 0.3), dz, 0, 0, -ang);
      k.add(g, mat);
      k.pop();
    };
    for (const ang of [-0.62, -0.38, 0.38, 0.62]) onArc(ang, -4, rbox(7, 1.6, 2.6, 0.5), MAT.black);
    for (const ang of [-0.8, -0.5, -0.2, 0.2, 0.5, 0.8]) onArc(ang, -12.5, cylY(1.4, 1.6, 8), MAT.black);
    if (i % 2 === 0) onArc(0.12, 2, rbox(4, 1.6, 22, 0.8), MAT.orange);
    if (i % 3 === 1) onArc(-0.12, 2, rbox(3, 1.6, 16, 0.6), MAT.orange);
    k.pop();
    // side skirt
    for (const s of [-1, 1]) k.add(rbox(4, 14, 26, 1.5), MAT.shell2, s * (P.w / 2 - 4), 2, 0, 0, 0, s * 0.25);
    const g = k.bake();
    g.position.set(0, 18, P.z);
    g.rotation.x = 0.06;
    B.plates.push(g);
    B.root.add(g);
  });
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

  const X = new V3(1, 0, 0);
  const update = (P, ch, opts = {}) => {
    const all = ch.apart.all;
    P.legs.forEach((l, i) => {
      const g = legs[i];
      const gap = 26 * (l.id === 'L2' ? ch.apart.legL2 : all);
      const pts = apart(l.pts, gap);
      const hinge = hingeOf(l.dir);
      const q = pts.map((p) => [p[0] + l.s * all * 30, p[1], p[2]]);
      g.hip.position.set(q[0][0], q[0][1], q[0][2]);
      g.hip.rotation.y = Math.atan2(l.dir[0], l.dir[2]);
      orient(g.coxa, q[0], q[1], hinge);
      orient(g.femur, q[1], q[2], hinge);
      orient(g.tibia, q[2], q[3], hinge);
    });
    for (const [c, k, s] of [[clawL, P.clawL, 1], [clawR, P.clawR, -1]]) {
      const gap = 24 * (s > 0 ? ch.apart.clawL : all);
      const pts = apart(k.pts, gap).map((p) => [p[0] + s * all * 20, p[1], p[2] + all * 40]);
      for (let i = 0; i < 2; i++) orient(c.segs[i], pts[i], pts[i + 1], new V3(0, 1, 0).cross(new V3(...pts[i + 1]).sub(new V3(...pts[i])).normalize()).normalize());
      const d = [pts[3][0] - pts[2][0], pts[3][1] - pts[2][1], pts[3][2] - pts[2][2]];
      orient(c.hand, pts[2], pts[3], hingeOf(d));
      c.mov.rotation.y = (s * k.aperture * Math.PI) / 180;
    }
    {
      const gap = 30 * ch.apart.tail;
      const pts = apart(P.tail.pts, gap).map((p) => [p[0], p[1] + all * 30, p[2] - all * 40]);
      for (let i = 0; i < 5; i++) orient(tail.links[i], pts[i], pts[i + 1], X);
      orient(tail.bulb, pts[5], pts[6], X);
      orient(tail.sting, pts[6], pts[7], X);
    }
    const ca = Math.max(ch.apart.carapace, all);
    const n = body.plates.length;
    body.plates.forEach((g, i) => {
      g.position.y = 18 + ca * (30 + 8 * i);
      g.rotation.x = 0.06 - ca * 0.1 * (i - n / 2);
    });
    body.head.position.set(0, ca * 44, ca * 10);
    const sa = Math.max(ch.apart.sensors, all);
    body.sensor.position.set(0, sa * 16, sa * 70);
    traceMat.opacity = 0.85 * (opts.trace ?? 0);
    trace.visible = traceMat.opacity > 0.01;
  };
  return {root, update, parts: {body, legs, clawL, clawR, tail}};
}
