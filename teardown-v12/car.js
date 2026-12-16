// A Formula 1 car round the V12, for the intro: an original design (not any team's car), in the BYTEFLARE livery of
// the engine cover: gloss black bodywork, red accents, white lettering. Built in metres round the engine (engine
// space origin, front = +z), on the studio floor. Every body assembly is its own group with a direction to fly in,
// so the intro can split the car apart round the engine.
import * as THREE from 'three';
import {buildCover} from './cover.js';

const V3 = THREE.Vector3;
const GROUND = -0.245; // the stage's floor
const RIDE = 0.04;

/** a closed superellipse ring (CCW seen from +z): centre, half-width, half-height, exponent */
const ring = (cx, cy, a, b, n = 4, m = 56) =>
  Array.from({length: m}, (_, j) => {
    const ph = (2 * Math.PI * j) / m - Math.PI / 2;
    const c = Math.cos(ph);
    const s = Math.sin(ph);
    return [cx + a * Math.sign(c) * Math.abs(c) ** (2 / n), cy + b * Math.sign(s) * Math.abs(s) ** (2 / n)];
  });
/** loft rings along z (each ring at its own z) into a closed-sided mesh, capped at both ends */
function loft(sections) {
  const m = sections[0].pts.length;
  const pos = [];
  for (const s of sections) for (const [x, y] of s.pts) pos.push(x, y, s.z);
  const idx = [];
  for (let i = 0; i < sections.length - 1; i++)
    for (let j = 0; j < m; j++) {
      const a = i * m + j;
      const b = i * m + ((j + 1) % m);
      const c = a + m;
      const d = b + m;
      // z decreasing along the sections (front to back): this winding faces outward
      idx.push(a, c, b, b, c, d);
    }
  // caps: a fan to each end's centre
  const capAt = (i, flip) => {
    const s = sections[i];
    const cx = s.pts.reduce((q, p) => q + p[0], 0) / m;
    const cy = s.pts.reduce((q, p) => q + p[1], 0) / m;
    const ci = pos.length / 3;
    pos.push(cx, cy, s.z);
    for (let j = 0; j < m; j++) {
      const a = i * m + j;
      const b = i * m + ((j + 1) % m);
      if (flip) idx.push(ci, a, b);
      else idx.push(ci, b, a);
    }
  };
  capAt(0, true);
  capAt(sections.length - 1, false);
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setIndex(idx);
  g.computeVertexNormals();
  return g;
}

async function decal(text, {w = 1024, h = 256, color = '#f4f4f2', bg = null, font = '800 170px Inter', mirror = false} = {}) {
  try {
    await document.fonts.load(font);
  } catch (e) {
    void e;
  }
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  const g = c.getContext('2d');
  if (bg) {
    g.fillStyle = bg;
    g.fillRect(0, 0, w, h);
  }
  g.translate(mirror ? w : 0, 0);
  g.scale(mirror ? -1 : 1, 1);
  g.font = font;
  g.fillStyle = color;
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  const tw = g.measureText(text).width;
  const k = Math.min(1, (w * 0.92) / tw);
  g.translate(w / 2, h / 2);
  g.scale(k, k);
  g.fillText(text, 0, 0);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  return tex;
}

export async function buildCar(brand = 'BYTEFLARE') {
  const M = {
    paint: new THREE.MeshPhysicalMaterial({color: '#111316', roughness: 0.3, metalness: 0.15, clearcoat: 1, clearcoatRoughness: 0.07}),
    red: new THREE.MeshPhysicalMaterial({color: '#c8102e', roughness: 0.3, metalness: 0.1, clearcoat: 1, clearcoatRoughness: 0.08}),
    carbon: new THREE.MeshPhysicalMaterial({color: '#1a1b1e', roughness: 0.5, metalness: 0.3, clearcoat: 0.6, clearcoatRoughness: 0.25}),
    rubber: new THREE.MeshStandardMaterial({color: '#141414', roughness: 0.85, metalness: 0}),
    rim: new THREE.MeshStandardMaterial({color: '#2b2d31', roughness: 0.3, metalness: 0.9}),
    dark: new THREE.MeshBasicMaterial({color: '#050506'}),
    white: new THREE.MeshPhysicalMaterial({color: '#f1f1ef', roughness: 0.3, clearcoat: 1}),
    visor: new THREE.MeshPhysicalMaterial({color: '#0b0c0e', roughness: 0.05, metalness: 0.6, clearcoat: 1}),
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
  const label = async (parent, text, w, h, pos, rotY, opts = {}) => {
    const tex = await decal(text, opts);
    const p = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({map: tex, transparent: true, depthWrite: false, toneMapped: false}));
    p.position.copy(pos);
    p.rotation.y = rotY;
    if (opts.rotX) p.rotation.x = opts.rotX;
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
  const yFloor = GROUND + RIDE; // underside of the floor

  // ------------------------------------------------------------ engine cover (the intro's livery body), on the pods
  const cover = await buildCover(brand, {yb: (yFloor + 0.02) * 1000});
  cover.scale.setScalar(0.001);
  part('cover', [0, 0.95, -0.15], [-0.12, 0, 0]).add(cover);

  // ------------------------------------------------------------ the tub: monocoque, cockpit, halo, helmet
  const tub = part('tub', [0, 0.55, 0.85], [0.05, 0, 0]);
  {
    const S = [];
    for (let i = 0; i <= 12; i++) {
      const u = i / 12; // 0 at the bulkhead behind the cockpit, 1 at the nose joint
      const z = 0.46 + 1.9 * u;
      const top = 0.39 - 0.1 * u * u;
      const a = 0.36 - 0.13 * u;
      S.push({z, pts: ring(0, (top + yFloor + 0.02) / 2, a, (top - yFloor - 0.02) / 2, 4.2)});
    }
    mesh(tub, loft(S.reverse()), M.paint);
    // the cockpit opening, with a red rim
    const open = mesh(tub, new THREE.CircleGeometry(1, 48), M.dark, false);
    open.scale.set(0.22, 0.42, 1);
    open.rotation.x = -Math.PI / 2;
    open.position.set(0, 0.392, 0.98);
    const rimR = mesh(tub, new THREE.TorusGeometry(1, 0.06, 10, 48), M.red);
    rimR.scale.set(0.23, 0.43, 0.23);
    rimR.rotation.x = -Math.PI / 2;
    rimR.position.set(0, 0.39, 0.98);
    // the driver's helmet: red, a black visor band
    const hel = mesh(tub, new THREE.SphereGeometry(0.125, 40, 28), M.red);
    hel.position.set(0, 0.47, 0.86);
    const vis = mesh(tub, new THREE.SphereGeometry(0.127, 40, 28, -0.9, 1.8, 1.15, 0.45), M.visor);
    vis.position.copy(hel.position);
    // the halo
    const hp = [[-0.25, 0.39, 0.66], [-0.25, 0.58, 0.8], [-0.17, 0.64, 1.05], [0, 0.63, 1.2], [0.17, 0.64, 1.05], [0.25, 0.58, 0.8], [0.25, 0.39, 0.66]].map((p) => new V3(...p));
    mesh(tub, new THREE.TubeGeometry(new THREE.CatmullRomCurve3(hp), 64, 0.022, 12), M.paint);
    mesh(tub, new THREE.TubeGeometry(new THREE.CatmullRomCurve3([new V3(0, 0.63, 1.2), new V3(0, 0.55, 1.36), new V3(0, 0.36, 1.48)]), 24, 0.024, 12), M.paint);
    // a red stripe down the spine and the name on top, ahead of the cockpit
    box(tub, 0.07, 0.006, 0.9, 0, 0.378, 1.85, M.red);
    await label(tub, brand, 0.5, 0.11, new V3(0, 0.35, 1.9), Math.PI / 2, {rotX: -Math.PI / 2 + 0.08});
  }

  // ------------------------------------------------------------ nose and front wing
  const nose = part('nose', [0, 0.35, 1.5], [-0.12, 0, 0]);
  {
    const S = [];
    for (let i = 0; i <= 10; i++) {
      const u = i / 10;
      const z = 2.36 + 0.98 * u;
      const a = 0.23 * (1 - 0.82 * u ** 0.9);
      const b = 0.19 * (1 - 0.78 * u ** 0.9);
      const cy = 0.11 - 0.2 * u ** 1.4;
      S.push({z, pts: ring(0, cy, a, b, 3)});
    }
    mesh(nose, loft(S.reverse()), M.paint);
    box(nose, 0.05, 0.004, 0.8, 0, 0.29 - 0.0, 2.6, M.red).rotation.x = 0.17;
    const wy = yFloor + 0.08;
    box(nose, 1.78, 0.016, 0.3, 0, wy, 3.2, M.carbon);
    const flap = box(nose, 1.5, 0.012, 0.2, 0, wy + 0.06, 3.03, M.red);
    flap.rotation.x = 0.32;
    const flap2 = box(nose, 1.4, 0.01, 0.14, 0, wy + 0.11, 2.92, M.carbon);
    flap2.rotation.x = 0.5;
    for (const s of [1, -1]) {
      box(nose, 0.012, 0.22, 0.46, s * 0.89, wy + 0.08, 3.1, M.paint);
      await label(nose, brand, 0.36, 0.07, new V3(s * 0.897, wy + 0.1, 3.1), s > 0 ? Math.PI / 2 : -Math.PI / 2, {font: '800 160px Inter'});
      box(nose, 0.01, 0.18, 0.12, s * 0.12, wy + 0.13, 3.12, M.carbon); // pillars from the nose to the wing
    }
  }

  // ------------------------------------------------------------ sidepods
  for (const s of [1, -1]) {
    const pod = part(s > 0 ? 'podL' : 'podR', [s * 0.9, 0.18, 0.15], [0, 0, -s * 0.18]);
    const S = [];
    for (let i = 0; i <= 12; i++) {
      const u = i / 12; // 0 at the inlet, 1 at the rear
      const z = 1.28 - 1.65 * u;
      const a = 0.19 * (1 - 0.62 * u ** 1.3);
      const top = 0.2 - 0.12 * u;
      const cx = s * (0.37 + a);
      S.push({z, pts: ring(cx, (top + yFloor + 0.02) / 2, a, (top - yFloor - 0.02) / 2, 3.6)});
    }
    mesh(pod, loft(S), M.paint);
    const inlet = mesh(pod, new THREE.PlaneGeometry(0.3, 0.22), M.dark, false);
    inlet.position.set(s * 0.56, 0.06, 1.285);
    box(pod, 0.31, 0.02, 0.02, s * 0.56, 0.18, 1.285, M.red);
    box(pod, 0.005, 0.03, 1.1, s * 0.752, -0.08, 0.68, M.red).rotation.y = -s * 0.06;
    await label(pod, brand, 0.62, 0.12, new V3(s * 0.758, 0.03, 0.66), s > 0 ? Math.PI / 2 : -Math.PI / 2);
  }

  // ------------------------------------------------------------ floor, diffuser, gearbox
  const floor = part('floor', [0, -0.42, 0.1]);
  box(floor, 1.56, 0.016, 2.7, 0, yFloor + 0.008, 0.26, M.carbon);
  const dif = box(floor, 1.0, 0.012, 0.36, 0, yFloor + 0.06, -1.25, M.carbon);
  dif.rotation.x = -0.35;
  const gear = part('gearbox', [0, -0.05, -0.75], [0.1, 0, 0]);
  {
    const S = [];
    for (let i = 0; i <= 6; i++) {
      const u = i / 6;
      const z = -0.58 - 0.72 * u;
      S.push({z, pts: ring(0, -0.05 + 0.02 * u, 0.13 - 0.05 * u, 0.12 - 0.04 * u, 4)});
    }
    mesh(gear, loft(S), M.carbon);
    const light = box(gear, 0.08, 0.04, 0.02, 0, -0.03, -1.31, new THREE.MeshBasicMaterial({color: '#ff1a1a', toneMapped: false}));
    void light;
  }

  // ------------------------------------------------------------ rear wing
  const wing = part('wing', [0, 0.75, -1.05], [0.25, 0, 0]);
  {
    const zc = -1.5;
    for (const s of [1, -1]) {
      box(wing, 0.012, 0.58, 0.56, s * 0.5, 0.46, zc, M.paint);
      await label(wing, brand, 0.5, 0.1, new V3(s * 0.507, 0.52, zc), s > 0 ? Math.PI / 2 : -Math.PI / 2);
      box(wing, 0.014, 0.05, 0.56, s * 0.5, 0.735, zc, M.red);
    }
    const main = box(wing, 1.0, 0.014, 0.34, 0, 0.58, zc + 0.04, M.red);
    main.rotation.x = 0.12;
    const fl = box(wing, 1.0, 0.012, 0.2, 0, 0.68, zc - 0.13, M.paint);
    fl.rotation.x = 0.45;
    await label(wing, brand, 0.9, 0.2, new V3(0, 0.595, zc + 0.04), 0, {rotX: -Math.PI / 2 + 0.12});
    box(wing, 0.03, 0.62, 0.08, 0, 0.27, -1.36, M.carbon); // the pylon down to the gearbox
  }

  // ------------------------------------------------------------ wheels and suspension
  const tireGeo = (w, R, r) => {
    const pts = [];
    const n = 20;
    for (let i = 0; i <= n; i++) {
      const a = Math.PI * (i / n);
      // a rounded tread profile: flat-ish crown, rounded shoulders
      const y = (-w / 2) * Math.cos(a);
      const rad = r + (R - r) * Math.pow(Math.sin(a), 0.25);
      pts.push(new THREE.Vector2(rad, y));
    }
    const g = new THREE.LatheGeometry(pts, 64);
    g.rotateZ(Math.PI / 2); // axle along x
    return g;
  };
  const WHEELS = [['wFL', 0.72, 2.55, 0.3], ['wFR', -0.72, 2.55, 0.3], ['wRL', 0.7, -1.0, 0.38], ['wRR', -0.7, -1.0, 0.38]];
  const R = 0.33;
  for (const [name, x, z, w] of WHEELS) {
    const s = Math.sign(x);
    const wg = part(name, [s * 1.05, 0.2, z > 0 ? 0.45 : -0.4], [0.6, 0, s * 0.35]);
    const y = GROUND + R;
    const t = mesh(wg, tireGeo(w, R, 0.2), M.rubber);
    t.position.set(x, y, z);
    const rimM = mesh(wg, new THREE.CylinderGeometry(0.2, 0.2, w * 0.86, 40), M.rim);
    rimM.rotation.z = Math.PI / 2;
    rimM.position.set(x, y, z);
    const lip = mesh(wg, new THREE.TorusGeometry(0.2, 0.012, 8, 48), M.red);
    lip.rotation.y = Math.PI / 2;
    lip.position.set(x + s * w * 0.43, y, z);
    const hub = mesh(wg, new THREE.CylinderGeometry(0.06, 0.06, w * 0.9, 20), M.paint);
    hub.rotation.z = Math.PI / 2;
    hub.position.set(x + s * 0.01, y, z);
    // wishbones: upper and lower, from the hub to the body
    const inner = z > 0 ? 0.2 : 0.18;
    for (const [dy, dz] of [[0.1, 0.18], [0.1, -0.18], [-0.08, 0.2], [-0.08, -0.2]]) {
      const a = new V3(x - s * w * 0.4, y + dy * 0.6, z);
      const b = new V3(s * inner, y + dy, z + dz);
      mesh(wg, new THREE.TubeGeometry(new THREE.LineCurve3(a, b), 1, 0.011, 8), M.carbon);
    }
  }
  return {root, parts};
}
