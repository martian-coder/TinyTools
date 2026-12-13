// Shared machine-part kit for the Halo SD-1 saucer (lifted from the SC-8 v2 model): materials, cached primitives,
// a Kit that collects primitives under nested frames and bakes one mesh per material, and the detail components
// (gear servos, drum joints, bolted panels, limbs, rivets, tapered tubes).
import * as THREE from 'three';
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';

export const V3 = THREE.Vector3;
export const std = (color, roughness, metalness, env = 0.55) => new THREE.MeshStandardMaterial({color, roughness, metalness, envMapIntensity: env});
export const MAT = {
  white: std('#f2f0ec', 0.42, 0, 0.6),
  shell2: std('#dedbd5', 0.5, 0, 0.5),
  dark: std('#2b2c30', 0.5, 0.3, 0.55),
  black: std('#121315', 0.42, 0.25, 0.6),
  orange: std('#e8512a', 0.42, 0.05, 0.6),
  steel: std('#a9adb3', 0.35, 0.8, 0.6),
  grey: std('#8d8f93', 0.4, 0.5, 0.5),
  lens: std('#0b0c0e', 0.12, 0.5, 1.0),
  panel: new THREE.MeshStandardMaterial({color: '#f2f0ec', roughness: 0.42, metalness: 0, envMapIntensity: 0.6, side: THREE.DoubleSide}),
  panel2: new THREE.MeshStandardMaterial({color: '#e2dfd9', roughness: 0.5, metalness: 0, envMapIntensity: 0.5, side: THREE.DoubleSide}),
  glass: new THREE.MeshStandardMaterial({color: '#dfe6ea', roughness: 0.06, metalness: 0.1, transparent: true, opacity: 0.32, envMapIntensity: 1.2, depthWrite: false}),
};

// ------------------------------------------------------------------ shared geometry
export const GEO = new Map();
export const geo = (key, make) => {
  if (!GEO.has(key)) GEO.set(key, make());
  return GEO.get(key);
};
export const rbox = (w, h, d, r = 3) => geo(`rb${w}/${h}/${d}/${r}`, () => new RoundedBoxGeometry(w, h, d, 2, Math.min(r, w / 2 - 0.01, h / 2 - 0.01, d / 2 - 0.01)));
/** cylinder, axis along x */
export const cylX = (r, h, seg = 24) => geo(`cx${r}/${h}/${seg}`, () => new THREE.CylinderGeometry(r, r, h, seg).rotateZ(Math.PI / 2));
/** cylinder, axis along z */
export const cylZ = (r, h, seg = 24, r2 = r) => geo(`cz${r}/${h}/${seg}/${r2}`, () => new THREE.CylinderGeometry(r2, r, h, seg).rotateX(Math.PI / 2));
/** cylinder, axis along y */
export const cylY = (r, h, seg = 24) => geo(`cy${r}/${h}/${seg}`, () => new THREE.CylinderGeometry(r, r, h, seg));
/** a flat ring (annulus), axis along x */
export const ringX = (R, r, t, seg = 40) =>
  geo(`rg${R}/${r}/${t}`, () => {
    const s = new THREE.Shape();
    s.absarc(0, 0, R, 0, Math.PI * 2, false);
    const h = new THREE.Path();
    h.absarc(0, 0, r, 0, Math.PI * 2, true);
    s.holes.push(h);
    return new THREE.ExtrudeGeometry(s, {depth: t, bevelEnabled: false, curveSegments: seg}).translate(0, 0, -t / 2).rotateY(Math.PI / 2);
  });
/** a spur gear, axis along x, n teeth */
export const gearX = (R, n, t) =>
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
export class Kit {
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
export function gearServo(k, R, w) {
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
export function drum(k, r, w, band = 0.18) {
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
export function rivets(k, n, x, y, z0, z1, ax = 'x', r = 1.4) {
  const g = ax === 'x' ? cylX(r, 2, 8) : ax === 'y' ? cylY(r, 2, 8) : cylZ(r, 2, 8);
  for (let i = 0; i < n; i++) k.add(g, MAT.black, x, y, n === 1 ? (z0 + z1) / 2 : z0 + ((z1 - z0) * i) / (n - 1));
}
/** a bolted white armour plate on the side face at x (outward sign s), h tall, l long, centred at (y, z) */
export function sidePanel(k, s, x, y, z, h, l) {
  k.add(rbox(5, h, l, 2), MAT.white, x + s * 2.5, y, z);
  // two machined slots and a step line
  k.add(rbox(1.2, 3, l * 0.46, 0.5), MAT.black, x + s * 5.2, y + h * 0.16, z - l * 0.08);
  k.add(rbox(1.2, 3, l * 0.3, 0.5), MAT.black, x + s * 5.2, y - h * 0.12, z - l * 0.16);
  k.add(rbox(1.0, h * 0.84, 1.2, 0.4), MAT.shell2, x + s * 5.1, y, z + l * 0.32);
  for (const dy of [-1, 1]) for (const dz of [-1, 1]) k.add(cylX(1.5, 2, 8), MAT.black, x + s * 5.4, y + dy * (h / 2 - 4), z + dz * (l / 2 - 4));
}
/** a white square-section limb box between z0 and z1, with black bands and a side slot */
export function limb(k, w, h, z0, z1, bands = []) {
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
export function taperTube(curve, r0, r1, segs = 32, radial = 14) {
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
export const fingerGeo = (L, c, t) =>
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
export const fingerInner = (L, c, u) => {
  const v = 1 - u;
  const P0 = [L, c * 9];
  const P1 = [L * 0.55, c * 1];
  const P2 = [0, c * 10];
  return [v * v * P0[0] + 2 * v * u * P1[0] + u * u * P2[0], v * v * P0[1] + 2 * v * u * P1[1] + u * u * P2[1]];
};

