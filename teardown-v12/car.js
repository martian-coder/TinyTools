// A Formula 1 car round the V12, for the intro: an original design (not any team's car) with the generic proportions
// of a current-regulation car (5.5 m long, 2.0 m wide, 3.6 m wheelbase, 18-inch wheels on 720 mm tyres, 305 mm front
// and 405 mm rear treads, a rear wing top about 0.95 m off the ground), in the BYTEFLARE livery of the engine cover:
// gloss black bodywork, red accents, white lettering. Built in metres round the engine (engine space origin,
// front = +z, y up), on the studio floor. Every body assembly is its own group with a direction to fly in, so the
// intro can split the car apart round the engine.
import * as THREE from 'three';
import {buildCover} from './cover.js';

const V3 = THREE.Vector3;
const GROUND = -0.245; // the stage's floor
const RIDE = 0.035;
const YF = GROUND + RIDE; // underside of the floor
const YFT = YF + 0.016; // top of the floor plank
const clamp01 = (x) => Math.min(1, Math.max(0, x));
const sstep = (a, b, x) => {
  const t = clamp01((x - a) / (b - a));
  return t * t * (3 - 2 * t);
};
/** piecewise smooth interpolation through keys [[x, value], ...] (x ascending) */
const keys = (K, x) => {
  if (x <= K[0][0]) return K[0][1];
  for (let i = 0; i < K.length - 1; i++)
    if (x <= K[i + 1][0]) {
      const t = (x - K[i][0]) / (K[i + 1][0] - K[i][0]);
      return K[i][1] + (K[i + 1][1] - K[i][1]) * t * t * (3 - 2 * t);
    }
  return K[K.length - 1][1];
};

/** a closed section ring round (cx, cy): half-width a, half-height b, superellipse exponent n; the sides lean in by
 * top above the centre line and und below it (an undercut), as fractions of the half-width */
const sect = (cx, cy, a, b, {n = 3.5, top = 0, und = 0, m = 48} = {}) =>
  Array.from({length: m}, (_, j) => {
    const ph = (2 * Math.PI * j) / m - Math.PI / 2;
    const c = Math.cos(ph);
    const s = Math.sin(ph);
    const sy = Math.sign(s) * Math.abs(s) ** (2 / n);
    let k = 1;
    if (sy > 0) k -= top * sy * sy;
    else k -= und * Math.abs(sy) ** 1.3;
    return [cx + a * k * Math.sign(c) * Math.abs(c) ** (2 / n), cy + b * sy];
  });

/** rows of points (each row a closed ring of V3-like [x,y,z]) into a closed, capped mesh, wound outward (checked by
 * the signed volume, so it never depends on which way the rows or rings run) */
function gridMesh(rows, {caps = true} = {}) {
  const m = rows[0].length;
  const pos = [];
  for (const r of rows) for (const p of r) pos.push(p[0], p[1], p[2]);
  const idx = [];
  for (let i = 0; i < rows.length - 1; i++)
    for (let j = 0; j < m; j++) {
      const a = i * m + j;
      const b = i * m + ((j + 1) % m);
      idx.push(a, a + m, b, b, a + m, b + m);
    }
  if (caps)
    for (const [i, flip] of [[0, true], [rows.length - 1, false]]) {
      const r = rows[i];
      const c = r.reduce((q, p) => [q[0] + p[0] / m, q[1] + p[1] / m, q[2] + p[2] / m], [0, 0, 0]);
      const ci = pos.length / 3;
      pos.push(...c);
      for (let j = 0; j < m; j++) {
        const a = i * m + j;
        const b = i * m + ((j + 1) % m);
        if (flip) idx.push(ci, a, b);
        else idx.push(ci, b, a);
      }
    }
  // signed volume: negative means the faces point inward, which breaks the AO pass (it then sees through the skin)
  let vol = 0;
  const P = (k) => [pos[3 * k], pos[3 * k + 1], pos[3 * k + 2]];
  for (let t = 0; t < idx.length; t += 3) {
    const [a, b, c] = [P(idx[t]), P(idx[t + 1]), P(idx[t + 2])];
    vol += a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0]);
  }
  if (vol < 0) for (let t = 0; t < idx.length; t += 3) [idx[t + 1], idx[t + 2]] = [idx[t + 2], idx[t + 1]];
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setIndex(idx);
  g.computeVertexNormals();
  return g;
}
/** loft 2D sections along z: [{z, pts: [[x, y], ...]}] */
const loft = (S) => gridMesh(S.map((s) => s.pts.map(([x, y]) => [x, y, s.z])));

/** a cambered airfoil ring (chord units): s along the chord 0 (leading edge) to 1, t up; inverted camber (downforce) */
const FOIL = (() => {
  const n = 14;
  const up = [];
  const lo = [];
  for (let i = 0; i <= n; i++) {
    const s = (1 - Math.cos((Math.PI * i) / n)) / 2;
    const th = 5 * 0.1 * (0.2969 * Math.sqrt(s) - 0.126 * s - 0.3516 * s * s + 0.2843 * s ** 3 - 0.1036 * s ** 4) + 0.004;
    const cam = -0.05 * 4 * s * (1 - s);
    up.push([s, cam + th]);
    lo.push([s, cam - th]);
  }
  return [...up.reverse(), ...lo.slice(1, -1)];
})();
/** a wing element swept along x: stations [{x, z (leading edge), y, c (chord), p (pitch: trailing edge up), t}] */
const foil = (st) =>
  gridMesh(
    st.map(({x, z, y, c, p, t = 1}) =>
      FOIL.map(([s, h]) => {
        const hs = h * t;
        return [x, y + c * (s * Math.sin(p) + hs * Math.cos(p)), z - c * (s * Math.cos(p) - hs * Math.sin(p))];
      }),
    ),
  );

/** a flat plate in the side (z, y) plane, extruded along x: outline [[z, y], ...] */
function sidePlate(outline, thick, x) {
  const sh = new THREE.Shape();
  outline.forEach(([z, y], i) => (i ? sh.lineTo(z, y) : sh.moveTo(z, y)));
  const g = new THREE.ExtrudeGeometry(sh, {depth: thick, bevelEnabled: true, bevelThickness: thick * 0.3, bevelSize: thick * 0.3, bevelSegments: 2, curveSegments: 12});
  g.rotateY(-Math.PI / 2); // shape x to world z, extrusion to world -x
  g.translate(x + thick / 2, 0, 0);
  g.computeVertexNormals();
  return g;
}
/** a smooth closed outline through control points (Catmull-Rom), for plates */
const smoothOutline = (pts, n = 80) => new THREE.CatmullRomCurve3(pts.map(([a, b]) => new V3(a, b, 0)), true, 'centripetal', 0.5).getPoints(n).map((p) => [p.x, p.y]);

async function fonts() {
  try {
    await Promise.all([document.fonts.load('800 170px Inter'), document.fonts.load("700 60px 'JetBrains Mono'")]);
  } catch (e) {
    void e;
  }
}
async function decal(text, {w = 1024, h = 256, color = '#f4f4f2', bg = null, font = '800 170px Inter', italic = false} = {}) {
  await fonts();
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  const g = c.getContext('2d');
  if (bg) {
    g.fillStyle = bg;
    g.fillRect(0, 0, w, h);
  }
  g.font = font;
  g.fillStyle = color;
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  const tw = g.measureText(text).width;
  const k = Math.min(1, (w * 0.92) / tw);
  g.translate(w / 2, h / 2);
  if (italic) g.transform(1, 0, -0.18, 1, 0, 0);
  g.scale(k, k);
  g.fillText(text, 0, 0);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  return tex;
}
/** the tyre's sidewall lettering, round a ring (planar UVs on a RingGeometry) */
async function tyreText(brand) {
  await fonts();
  const S = 1024;
  const c = document.createElement('canvas');
  c.width = S;
  c.height = S;
  const g = c.getContext('2d');
  g.translate(S / 2, S / 2);
  const words = [`${brand}`, 'RACING SLICK', `${brand}`, '18"  ·  F1'];
  g.fillStyle = '#e9e9e6';
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  const R = S * 0.437; // the ring runs 0.68..1.0 of the canvas half-size; the lettering sits at its middle
  words.forEach((wd, q) => {
    const big = q % 2 === 0;
    g.font = big ? '800 50px Inter' : "700 30px 'JetBrains Mono'";
    const a0 = (q * Math.PI) / 2 - Math.PI / 2;
    const chars = [...wd];
    const ws = chars.map((ch) => g.measureText(ch).width + (big ? 4 : 3));
    const tot = ws.reduce((a, b) => a + b, 0);
    let a = a0 - tot / R / 2;
    chars.forEach((ch, i) => {
      a += ws[i] / R / 2;
      g.save();
      g.rotate(a + Math.PI / 2);
      g.fillText(ch, 0, -R);
      g.restore();
      a += ws[i] / R / 2;
    });
  });
  // a red band at the rim edge
  g.strokeStyle = '#c8102e';
  g.lineWidth = 10;
  g.beginPath();
  g.arc(0, 0, S * 0.3725, 0, 2 * Math.PI);
  g.stroke();
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  return tex;
}

export async function buildCar(brand = 'BYTEFLARE') {
  const M = {
    paint: new THREE.MeshPhysicalMaterial({color: '#111316', roughness: 0.28, metalness: 0.15, clearcoat: 1, clearcoatRoughness: 0.06}),
    red: new THREE.MeshPhysicalMaterial({color: '#c8102e', roughness: 0.3, metalness: 0.1, clearcoat: 1, clearcoatRoughness: 0.08}),
    carbon: new THREE.MeshPhysicalMaterial({color: '#1b1c1f', roughness: 0.42, metalness: 0.35, clearcoat: 0.8, clearcoatRoughness: 0.2}),
    carbonS: new THREE.MeshPhysicalMaterial({color: '#1b1c1f', roughness: 0.42, metalness: 0.35, clearcoat: 0.8, clearcoatRoughness: 0.2, side: THREE.DoubleSide}),
    rubber: new THREE.MeshStandardMaterial({color: '#151516', roughness: 0.82, metalness: 0}),
    rim: new THREE.MeshStandardMaterial({color: '#2b2d31', roughness: 0.3, metalness: 0.9}),
    rimS: new THREE.MeshStandardMaterial({color: '#2b2d31', roughness: 0.3, metalness: 0.9, side: THREE.DoubleSide}),
    alu: new THREE.MeshStandardMaterial({color: '#c9ccd1', roughness: 0.25, metalness: 1}),
    dark: new THREE.MeshBasicMaterial({color: '#050506'}),
    darkS: new THREE.MeshBasicMaterial({color: '#050506', side: THREE.DoubleSide}),
    white: new THREE.MeshPhysicalMaterial({color: '#f1f1ef', roughness: 0.3, clearcoat: 1}),
    visor: new THREE.MeshPhysicalMaterial({color: '#0b0c0e', roughness: 0.05, metalness: 0.6, clearcoat: 1}),
    glass: new THREE.MeshStandardMaterial({color: '#aab3bd', roughness: 0.05, metalness: 1}),
    lamp: new THREE.MeshBasicMaterial({color: '#ff1a1a', toneMapped: false}),
  };
  const mesh = (parent, geo, mat, cast = true) => {
    const m = new THREE.Mesh(geo, mat);
    m.castShadow = cast;
    m.receiveShadow = true;
    parent.add(m);
    return m;
  };
  const box = (parent, w, h, d, x, y, z, mat) => {
    const m = mesh(parent, new THREE.BoxGeometry(w, h, d), mat);
    m.position.set(x, y, z);
    return m;
  };
  const rod = (parent, a, b, r, mat, flat = 1) => {
    const A = new V3(...a);
    const B = new V3(...b);
    const g = new THREE.CylinderGeometry(r, r, A.distanceTo(B), 8, 1);
    g.scale(1, 1, flat); // a streamlined (flattened) wishbone
    const m = mesh(parent, g, mat);
    m.position.copy(A).add(B).multiplyScalar(0.5);
    m.quaternion.setFromUnitVectors(new V3(0, 1, 0), B.clone().sub(A).normalize());
    return m;
  };
  /** a thin raised stripe along the centre line of a body whose top is topFn(z) */
  const spine = (parent, z0, z1, topFn, hw, mat) => {
    const rows = [];
    for (let i = 0; i <= 30; i++) {
      const z = z1 - ((z1 - z0) * i) / 30;
      const y = topFn(z);
      rows.push([[-hw, y + 0.003, z], [hw, y + 0.003, z], [hw, y - 0.02, z], [-hw, y - 0.02, z]]);
    }
    return mesh(parent, gridMesh(rows), mat, false);
  };
  const label = async (parent, text, w, h, pos, rotY, opts = {}) => {
    const tex = await decal(text, opts);
    const p = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({map: tex, transparent: true, depthWrite: false, toneMapped: false, polygonOffset: true, polygonOffsetFactor: -2}));
    p.position.copy(pos);
    p.rotation.order = 'YXZ';
    p.rotation.y = rotY;
    if (opts.rotX) p.rotation.x = opts.rotX;
    if (opts.rotZ) p.rotation.z = opts.rotZ;
    p.renderOrder = 4;
    parent.add(p);
    return p;
  };
  const root = new THREE.Group();
  const parts = [];
  const part = (name, dir, rot = [0, 0, 0]) => {
    const g = new THREE.Group();
    root.add(g);
    parts.push({name, obj: g, dir: new V3(...dir), rot});
    return g;
  };

  // ------------------------------------------------------------ engine cover: livery body, airbox, shark fin
  const cover = await buildCover(brand, {yb: (YFT + 0.004) * 1000});
  cover.scale.setScalar(0.001);
  part('cover', [0, 0.95, -0.15], [-0.12, 0, 0]).add(cover);

  // ------------------------------------------------------------ the tub: monocoque, cockpit, halo, driver, mirrors
  const tub = part('tub', [0, 0.55, 0.85], [0.05, 0, 0]);
  const TZ0 = 0.42;
  const TZ1 = 2.3;
  const tubTop = (z) => keys([[TZ0, 0.36], [0.7, 0.37], [1.25, 0.385], [1.5, 0.375], [2.3, 0.29]], z);
  const tubHW = (z) => keys([[TZ0, 0.33], [0.62, 0.31], [1.4, 0.27], [1.9, 0.2], [2.3, 0.155]], z);
  const tubBot = (z) => keys([[TZ0, YFT], [1.6, YFT], [2.3, YFT + 0.04]], z);
  {
    const S = [];
    for (let i = 0; i <= 40; i++) {
      const z = TZ1 - ((TZ1 - TZ0) * i) / 40;
      const top = tubTop(z);
      const bot = tubBot(z);
      S.push({z, pts: sect(0, (top + bot) / 2, tubHW(z), (top - bot) / 2, {n: 3.2, top: 0.32, und: 0.3, m: 56})});
    }
    mesh(tub, loft(S), M.paint);
    // the cockpit: a dark opening with a padded rim and a red headrest
    const CZ = 0.98;
    const open = mesh(tub, new THREE.CircleGeometry(1, 48), M.dark, false);
    open.scale.set(0.2, 0.36, 1);
    open.rotation.x = -Math.PI / 2;
    open.position.set(0, tubTop(CZ) + 0.004, CZ);
    const rimR = mesh(tub, new THREE.TorusGeometry(1, 0.075, 10, 64), M.carbon);
    rimR.scale.set(0.205, 0.365, 0.24);
    rimR.rotation.x = -Math.PI / 2;
    rimR.position.set(0, tubTop(CZ) + 0.005, CZ);
    for (const s of [1, -1]) {
      const pad = mesh(tub, new THREE.CapsuleGeometry(0.04, 0.2, 6, 12), M.paint);
      pad.rotation.x = Math.PI / 2;
      pad.scale.set(1, 1, 0.7);
      pad.position.set(s * 0.15, tubTop(0.72) + 0.012, 0.74);
    }
    // the driver's helmet: red, a black visor band, a white stripe
    const hel = mesh(tub, new THREE.SphereGeometry(0.128, 40, 28), M.red);
    hel.scale.set(1, 1, 1.08);
    hel.position.set(0, 0.465, 0.8);
    const vis = mesh(tub, new THREE.SphereGeometry(0.131, 40, 28, -0.95, 1.9, 1.1, 0.42), M.visor);
    vis.scale.copy(hel.scale);
    vis.position.copy(hel.position);
    const strp = mesh(tub, new THREE.TorusGeometry(0.129, 0.008, 8, 48, Math.PI), M.white);
    strp.rotation.set(0, Math.PI / 2, 0);
    strp.position.copy(hel.position);
    // the steering wheel's top just over the rim
    const sw = mesh(tub, new THREE.TorusGeometry(0.11, 0.014, 8, 32, Math.PI), M.carbon);
    sw.position.set(0, tubTop(1.28) + 0.02, 1.26);
    sw.rotation.x = -0.35;
    // the halo: a titanium hoop round the head on a central pillar, faired, in body black
    const hp = [[-0.245, 0.375, 0.64], [-0.24, 0.52, 0.72], [-0.215, 0.6, 0.86], [-0.13, 0.63, 1.04], [0, 0.635, 1.1], [0.13, 0.63, 1.04], [0.215, 0.6, 0.86], [0.24, 0.52, 0.72], [0.245, 0.375, 0.64]].map((p) => new V3(...p));
    const halo = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(hp, false, 'centripetal'), 80, 0.026, 14);
    mesh(tub, halo, M.paint);
    mesh(tub, new THREE.TubeGeometry(new THREE.CatmullRomCurve3([new V3(0, 0.632, 1.1), new V3(0, 0.6, 1.2), new V3(0, 0.5, 1.3), new V3(0, tubTop(1.38) - 0.01, 1.38)], false, 'centripetal'), 32, 0.024, 12), M.paint);
    await label(tub, brand, 0.2, 0.045, new V3(0, 0.664, 1.0), 0, {rotX: -Math.PI / 2 + 0.25});
    // mirrors on stalks from the cockpit sides
    for (const s of [1, -1]) {
      const z = 1.32;
      rod(tub, [s * (tubHW(z) - 0.04), tubTop(z) - 0.02, z], [s * 0.45, 0.44, z - 0.02], 0.012, M.paint, 0.4);
      const mh = mesh(tub, new THREE.CapsuleGeometry(0.03, 0.1, 6, 12), M.paint);
      mh.rotation.z = Math.PI / 2;
      mh.scale.set(1, 1, 0.8);
      mh.position.set(s * 0.5, 0.445, z - 0.03);
      const gl = mesh(tub, new THREE.PlaneGeometry(0.12, 0.045), M.glass, false);
      gl.rotation.y = Math.PI;
      gl.position.set(s * 0.5, 0.445, z - 0.057);
    }
    // a red stripe down the spine and the name on top, ahead of the cockpit
    spine(tub, 1.42, 2.28, tubTop, 0.035, M.red);
    await label(tub, brand, 0.46, 0.1, new V3(0, tubTop(1.75) + 0.004, 1.75), Math.PI / 2, {rotX: -Math.PI / 2 + 0.12, rotZ: 0});
  }

  // ------------------------------------------------------------ nose and the four-element front wing
  const nose = part('nose', [0, 0.35, 1.5], [-0.12, 0, 0]);
  const NZ1 = 3.62;
  {
    const S = [];
    for (let i = 0; i <= 36; i++) {
      const u = i / 36;
      const z = NZ1 - (NZ1 - TZ1 + 0.02) * u; // front to back
      const v = 1 - u; // 0 at the joint, 1 at the tip
      const top = tubTop(TZ1) - 0.32 * v ** 1.25;
      const bot = YFT + 0.04 + 0.03 * v;
      const tipR = v > 0.96 ? Math.sqrt(Math.max(0, 1 - ((v - 0.96) / 0.04) ** 2)) * 0.9 + 0.1 : 1; // the rounded tip
      const hh = Math.max(0.03, (top - bot) / 2) * tipR;
      const hw = (0.155 - 0.09 * v ** 0.8) * tipR;
      S.push({z, pts: sect(0, top - (top - bot) / 2, hw, hh, {n: 2.6, top: 0.25, und: 0.15, m: 40})});
    }
    mesh(nose, loft(S), M.paint);
    // a red blade down the nose and the name on its flank
    for (const s of [1, -1]) await label(nose, brand, 0.36, 0.06, new V3(s * 0.112, 0.06, 2.95), s > 0 ? Math.PI / 2 - 0.07 : -Math.PI / 2 + 0.07, {font: '800 160px Inter'});
    const tipTop = (z) => tubTop(TZ1) - 0.32 * clamp01((z - TZ1) / (NZ1 - TZ1)) ** 1.25;
    spine(nose, TZ1, NZ1 - 0.08, tipTop, 0.022, M.red);
    // the wing: four elements, low and flat under the nose, sweeping up into the endplates at the tips
    const span = 0.965;
    const EL = [
      {z: 3.74, y: YF + 0.055, c: 0.3, p: 0.07, rz: -0.06, ry: 0.03, rp: 0.15, mat: M.carbon},
      {z: 3.47, y: YF + 0.085, c: 0.2, p: 0.33, rz: -0.03, ry: 0.08, rp: 0.3, mat: M.carbon},
      {z: 3.31, y: YF + 0.13, c: 0.155, p: 0.58, rz: -0.01, ry: 0.12, rp: 0.32, mat: M.paint},
      {z: 3.19, y: YF + 0.195, c: 0.125, p: 0.84, rz: 0.0, ry: 0.15, rp: 0.3, mat: M.red},
    ];
    EL.forEach((e, k) => {
      const st = [];
      const N = 36;
      for (let i = 0; i <= N; i++) {
        const x = -span + (2 * span * i) / N;
        const ax = Math.abs(x);
        const o = sstep(0.55, span, ax);
        // the upper flaps dive under the nose; the outboard part of every element climbs into the endplate
        const dip = k ? 0.04 * (1 - sstep(0.12, 0.3, ax)) : 0;
        st.push({x, z: e.z + e.rz * o - 0.03 * k * (1 - o) * sstep(0, 0.5, ax), y: e.y + e.ry * o * o - dip, c: e.c * (1 - 0.15 * o), p: e.p + e.rp * o, t: 0.9});
      }
      mesh(nose, foil(st), e.mat);
    });
    // endplates: curved-top plates, the name on their outer faces
    for (const s of [1, -1]) {
      const outline = smoothOutline([[3.78, YF + 0.03], [3.76, YF + 0.12], [3.55, YF + 0.2], [3.32, YF + 0.33], [3.1, YF + 0.38], [3.04, YF + 0.33], [3.06, YF + 0.03], [3.4, YF + 0.015]]);
      mesh(nose, sidePlate(outline, 0.012, s * (span + 0.004)), M.paint);
      await label(nose, brand, 0.32, 0.06, new V3(s * (span + 0.012), YF + 0.15, 3.42), s > 0 ? Math.PI / 2 : -Math.PI / 2, {font: '800 160px Inter', rotZ: s > 0 ? 0.16 : -0.16});
      const lip = mesh(nose, sidePlate(smoothOutline([[3.78, YF + 0.03], [3.06, YF + 0.03], [3.06, YF + 0.06], [3.78, YF + 0.06]], 20), 0.016, s * (span + 0.002)), M.red);
      void lip;
    }
  }

  // ------------------------------------------------------------ sidepods: undercut inlets, a downwash ramp to the floor
  const POD = [
    // z, inner x, outer x, top y, undercut
    [1.46, 0.22, 0.68, 0.29, 0.7],
    [1.4, 0.22, 0.72, 0.305, 0.75],
    [1.2, 0.22, 0.745, 0.31, 0.78],
    [0.9, 0.22, 0.74, 0.3, 0.75],
    [0.5, 0.22, 0.7, 0.26, 0.66],
    [0.1, 0.22, 0.61, 0.18, 0.55],
    [-0.25, 0.22, 0.5, 0.08, 0.45],
    [-0.5, 0.22, 0.41, 0.0, 0.38],
    [-0.7, 0.22, 0.33, -0.1, 0.3],
    [-0.76, 0.22, 0.3, -0.13, 0.25],
  ];
  const podAt = (z) => {
    const K = (c) => POD.map((r) => [r[0], r[c]]).reverse();
    return {xi: keys(K(1), z), xo: keys(K(2), z), top: keys(K(3), z), und: keys(K(4), z)};
  };
  for (const s of [1, -1]) {
    const pod = part(s > 0 ? 'podL' : 'podR', [s * 0.9, 0.18, 0.15], [0, 0, -s * 0.18]);
    const S = [];
    for (let i = 0; i <= 44; i++) {
      const z = 1.46 - (2.22 * i) / 44;
      const {xi, xo, top, und} = podAt(z);
      const bot = YFT + 0.002;
      const a = (xo - xi) / 2;
      // the leading edge is rounded off: the first few rings shrink toward the inlet's centre
      const lead = i < 3 ? 0.88 + 0.04 * i : 1;
      const cy = (top + bot) / 2;
      const pts = sect(s * (xi + a), cy, a, ((top - bot) / 2) * lead, {n: 3.4, top: 0.18, und, m: 48}).map(([x, y]) => [x, y]);
      S.push({z, pts});
    }
    mesh(pod, loft(S), M.paint);
    // the inlet: a wide rounded letterbox high on the pod's face, edged in red
    {
      const {xi, xo, top} = podAt(1.46);
      const a = (xo - xi) / 2;
      const inlet = (k, mat, dz) => {
        const pts = sect(s * (xi + a + 0.01), top - 0.085, a * 0.86 * k, 0.06 * k + 0.01 * (k - 1) * 4, {n: 3.2, top: 0.1, m: 40});
        const sh = new THREE.Shape(pts.map(([x, y]) => new THREE.Vector2(x, y)));
        const m = mesh(pod, new THREE.ShapeGeometry(sh), mat, false);
        m.position.z = 1.46 + dz;
        return m;
      };
      inlet(1.1, M.red, 0.003);
      inlet(1, M.dark, 0.006);
    }
    // the name on the flank
    await label(pod, brand, 0.66, 0.13, new V3(s * 0.758, 0.205, 0.86), s > 0 ? Math.PI / 2 - 0.03 : -Math.PI / 2 + 0.03, {italic: true});
    await label(pod, '3.5 L  ·  V12', 0.3, 0.04, new V3(s * 0.758, 0.13, 0.98), s > 0 ? Math.PI / 2 - 0.03 : -Math.PI / 2 + 0.03, {font: "700 120px 'JetBrains Mono'", color: '#c8102e'});
  }

  // ------------------------------------------------------------ floor: plank, edge wings, diffuser
  const floor = part('floor', [0, -0.42, 0.1]);
  {
    const R = [[0.2, 2.12], [0.4, 2.08], [0.5, 1.95], [0.62, 1.86], [0.84, 1.7], [0.88, 1.5], [0.885, 0.05], [0.86, -0.22], [0.72, -0.4], [0.58, -0.54], [0.53, -0.62]];
    const sh = new THREE.Shape();
    sh.moveTo(-0.53, 0.62);
    for (const [x, z] of [...R].reverse().map(([x, z]) => [-x, -z])) sh.lineTo(x, z);
    for (const [x, z] of R.map(([x, z]) => [x, -z])) sh.lineTo(x, z);
    sh.lineTo(0.53, 0.62);
    // the shape's y is -z: rotate it flat (shape y to world z) with the extrusion going down
    const g = new THREE.ExtrudeGeometry(sh, {depth: 0.016, bevelEnabled: false, curveSegments: 4});
    g.rotateX(-Math.PI / 2); // shape y (= -z) to world z, the extrusion up
    g.translate(0, YF, 0);
    g.computeVertexNormals();
    mesh(floor, g, M.carbonS);
    // edge wings along the floor's outer edge, and a red pinstripe
    for (const s of [1, -1]) {
      // the edge wing: a thin upturned blade above the floor's outer edge
      const ew = box(floor, 0.1, 0.008, 1.2, s * 0.83, YFT + 0.06, 0.75, M.carbon);
      ew.rotation.z = s * 0.45;
      box(floor, 0.012, 0.012, 1.5, s * 0.878, YFT + 0.006, 0.75, M.red);
      // fence along the edge
      mesh(floor, sidePlate([[1.45, YFT], [1.4, YFT + 0.055], [0.0, YFT + 0.075], [-0.1, YFT]], 0.008, s * 0.855), M.carbon);
    }
    // the diffuser: a ramp rising from the rear axle line to the exit, with fences and strakes
    const DZ0 = -0.52;
    const DZ1 = -1.38;
    const dy = (z) => YF + 0.33 * sstep(0, 1, (DZ0 - z) / (DZ0 - DZ1)) ** 1.1;
    const rows = [];
    for (let i = 0; i <= 16; i++) {
      const z = DZ0 + ((DZ1 - DZ0) * i) / 16;
      const hw = 0.53 - 0.03 * (i / 16);
      const y = dy(z);
      rows.push([[-hw, y + 0.012, z], [hw, y + 0.012, z], [hw, y, z], [-hw, y, z]]);
    }
    mesh(floor, gridMesh(rows), M.carbon);
    for (const x of [-0.52, -0.3, 0, 0.3, 0.52]) {
      const out = [];
      for (let i = 0; i <= 16; i++) {
        const z = DZ0 + ((DZ1 - DZ0) * i) / 16;
        out.push([z, dy(z) - 0.001]);
      }
      const h = Math.abs(x) > 0.5 ? 0.05 : 0.03;
      for (let i = 16; i >= 0; i--) {
        const z = DZ0 + ((DZ1 - DZ0) * i) / 16;
        out.push([z, Math.max(YF, dy(z) - h - 0.12 * (i / 16))]);
      }
      mesh(floor, sidePlate(out, 0.008, x), M.carbon);
    }
  }

  // ------------------------------------------------------------ gearbox and crash structure, the rain light
  const gear = part('gearbox', [0, -0.05, -0.75], [0.1, 0, 0]);
  {
    const S = [];
    for (let i = 0; i <= 16; i++) {
      const u = i / 16;
      const z = -0.5 - 1.1 * u;
      const hw = 0.19 - 0.12 * u ** 0.8;
      const hh = 0.13 - 0.08 * u ** 0.9;
      S.push({z, pts: sect(0, -0.03 + 0.03 * u, hw, hh, {n: 3.2, top: 0.15, m: 32})});
    }
    mesh(gear, loft(S), M.carbon);
    box(gear, 0.09, 0.05, 0.02, 0, 0.0, -1.6, M.lamp);
    box(gear, 0.11, 0.07, 0.02, 0, 0.0, -1.595, M.paint);
  }

  // ------------------------------------------------------------ rear wing: rolled-tip endplates, two elements, beam wing
  const wing = part('wing', [0, 0.75, -1.05], [0.25, 0, 0]);
  {
    const HS = 0.49; // half-span to the endplates
    // endplates: a sweeping profile with a rolled top-front corner; the beam wing hangs off their lower ends
    for (const s of [1, -1]) {
      const outline = smoothOutline([[-1.42, 0.2], [-1.4, 0.48], [-1.45, 0.62], [-1.58, 0.705], [-1.8, 0.715], [-1.9, 0.69], [-1.89, 0.3], [-1.82, 0.06], [-1.62, 0.04], [-1.5, 0.1]], 120);
      mesh(wing, sidePlate(outline, 0.012, s * (HS + 0.006)), M.paint);
      await label(wing, brand, 0.4, 0.085, new V3(s * (HS + 0.0135), 0.43, -1.66), s > 0 ? Math.PI / 2 : -Math.PI / 2, {italic: true});
      // a red top band on the endplate
      const band = smoothOutline([[-1.45, 0.62], [-1.58, 0.705], [-1.8, 0.715], [-1.9, 0.69], [-1.9, 0.64], [-1.8, 0.665], [-1.6, 0.655], [-1.48, 0.585]], 60);
      mesh(wing, sidePlate(band, 0.016, s * (HS + 0.004)), M.red);
    }
    const st = (z, y, c, p, spoon, tipUp) => {
      const out = [];
      const N = 40;
      for (let i = 0; i <= N; i++) {
        const x = -HS + (2 * HS * i) / N;
        const ax = Math.abs(x) / HS;
        const tip = sstep(0.82, 1, ax);
        out.push({x, z: z - 0.02 * tip, y: y - spoon * (1 - ax * ax) + tipUp * tip * tip, c, p: p + 0.25 * tip, t: 0.9});
      }
      return out;
    };
    const main = mesh(wing, foil(st(-1.46, 0.53, 0.3, 0.24, 0.025, 0.07)), M.red);
    void main;
    mesh(wing, foil(st(-1.7, 0.625, 0.19, 0.6, 0.012, 0.03)), M.paint);
    await label(wing, brand, 0.8, 0.16, new V3(0, 0.538 + 0.3 * Math.sin(0.24) * 0.5 + 0.022, -1.46 - 0.15), 0, {rotX: -Math.PI / 2 + 0.24});
    // the beam wing, low, over the diffuser exit
    mesh(wing, foil(st(-1.5, 0.13, 0.14, 0.28, 0.0, 0)), M.carbon);
    mesh(wing, foil(st(-1.62, 0.17, 0.12, 0.62, 0.0, 0)), M.carbon);
    // the central pylon from the crash structure up to the mainplane, and the DRS actuator pod
    mesh(wing, sidePlate([[-1.32, 0.02], [-1.42, 0.2], [-1.55, 0.5], [-1.68, 0.53], [-1.6, 0.2], [-1.5, 0.02]], 0.012, 0), M.carbon);
    const drs = mesh(wing, new THREE.CapsuleGeometry(0.022, 0.12, 6, 12), M.paint);
    drs.rotation.x = Math.PI / 2 - 0.3;
    drs.position.set(0, 0.6, -1.68);
  }

  // ------------------------------------------------------------ wheels: 18-inch rims, low-profile tyres, wheel covers
  const R = 0.36; // 720 mm tyre
  const RR = 0.229; // 18-inch rim
  const tyreTex = await tyreText(brand);
  const tyreMat = new THREE.MeshStandardMaterial({map: tyreTex, transparent: true, depthWrite: false, roughness: 0.7, polygonOffset: true, polygonOffsetFactor: -2});
  const tireGeo = (w) => {
    const pts = [];
    const n = 32;
    for (let i = 0; i <= n; i++) {
      const a = Math.PI * (i / n);
      const c = Math.cos(a);
      const sn = Math.sin(a);
      const y = (-w / 2) * Math.sign(c) * Math.abs(c) ** (2 / 4.5);
      const r = RR + (R - RR) * sn ** (2 / 4.5);
      pts.push(new THREE.Vector2(r, y));
    }
    const g = new THREE.LatheGeometry(pts, 96);
    g.rotateZ(Math.PI / 2); // axle along x
    return g;
  };
  // a shallow dish: the wheel cover over the rim's outer face
  const dish = (r, depth) => {
    const pts = [];
    for (let i = 0; i <= 10; i++) {
      const u = i / 10;
      pts.push(new THREE.Vector2(r * u, -depth * (1 - u * u)));
    }
    const g = new THREE.LatheGeometry(pts, 64);
    return g;
  };
  // tyre-centre x, z, tread width, half-track inboard pickups
  const WHEELS = [['wFL', 0.85, 2.62, 0.305], ['wFR', -0.85, 2.62, 0.305], ['wRL', 0.8, -1.0, 0.405], ['wRR', -0.8, -1.0, 0.405]];
  for (const [name, x, z, w] of WHEELS) {
    const s = Math.sign(x);
    const front = z > 0;
    const wg = part(name, [s * 1.05, 0.2, front ? 0.45 : -0.4], [0.6, 0, s * 0.35]);
    const y = GROUND + R;
    const t = mesh(wg, tireGeo(w), M.rubber);
    t.position.set(x, y, z);
    // the rim barrel, and covers on both faces
    const bar = mesh(wg, new THREE.CylinderGeometry(RR, RR, w * 0.97, 48, 1, true), M.rim);
    bar.rotation.z = Math.PI / 2;
    bar.position.set(x, y, z);
    for (const side of [1, -1]) {
      const d = mesh(wg, dish(RR + 0.004, 0.018), side === s ? M.carbonS : M.rimS);
      d.rotation.z = side > 0 ? -Math.PI / 2 : Math.PI / 2; // the dish's +y axis to point outward along +-x
      d.position.set(x + side * (w / 2 - 0.004), y, z);
    }
    const ring = mesh(wg, new THREE.TorusGeometry(RR - 0.012, 0.008, 8, 64), M.red);
    ring.rotation.y = Math.PI / 2;
    ring.position.set(x + s * (w / 2 - 0.003), y, z);
    const nut = mesh(wg, new THREE.CylinderGeometry(0.035, 0.04, 0.03, 6), M.red);
    nut.rotation.z = Math.PI / 2;
    nut.position.set(x + s * (w / 2 - 0.004), y, z);
    // sidewall lettering
    const lt = mesh(wg, new THREE.RingGeometry(0.245, 0.36 * 0.94, 96, 1), tyreMat, false);
    // planar UVs of a RingGeometry span the outer radius: scale the canvas ring to match
    {
      const uv = lt.geometry.attributes.uv;
      const p = lt.geometry.attributes.position;
      const ro = 0.36 * 0.94;
      for (let i = 0; i < uv.count; i++) uv.setXY(i, 0.5 + (p.getX(i) / ro) * 0.5, 0.5 + (p.getY(i) / ro) * 0.5);
      uv.needsUpdate = true;
    }
    lt.rotation.y = s > 0 ? Math.PI / 2 : -Math.PI / 2;
    lt.position.set(x + s * (w / 2 + 0.003), y, z);
    lt.renderOrder = 4;
    // front wheels: the wheel-wake winglet over the tyre
    if (front) {
      const wl = mesh(wg, new THREE.CylinderGeometry(R + 0.035, R + 0.035, 0.1, 16, 1, true, 0.45, 0.7), M.carbonS);
      wl.rotation.z = Math.PI / 2;
      wl.position.set(x - s * 0.07, y, z);
    }
    // the upright inside the rim and the brake duct drum
    const dr = mesh(wg, new THREE.CylinderGeometry(0.12, 0.14, 0.1, 24), M.carbon);
    dr.rotation.z = Math.PI / 2;
    dr.position.set(x - s * (w / 2 + 0.03), y, z);
    // suspension: upper and lower wishbones, a push or pull rod, the track rod
    const ox = x - s * (w / 2 + 0.06);
    const ix = front ? s * 0.13 : s * 0.14;
    const up = y + (front ? 0.17 : 0.18);
    const lo = y - (front ? 0.13 : 0.15);
    const iu = front ? 0.2 : 0.12;
    const il = front ? -0.02 : -0.07;
    for (const dz of [0.22, -0.2]) {
      rod(wg, [ox, up, z], [ix, iu, z + dz * (front ? 1 : 0.9)], 0.013, M.carbon, 0.45);
      rod(wg, [ox, lo, z], [ix, il, z + dz * (front ? 1.1 : 1)], 0.013, M.carbon, 0.45);
    }
    rod(wg, [ox + s * 0.01, front ? lo + 0.02 : up - 0.02, z - 0.02], [s * 0.18, front ? iu + 0.02 : il + 0.04, z - 0.04], 0.011, M.carbon, 0.6);
    rod(wg, [ox, y + 0.02, z - (front ? 0.1 : 0.12)], [ix, y + 0.0, z - (front ? 0.12 : 0.14)], 0.009, M.carbon, 0.6);
  }
  return {root, parts};
}
