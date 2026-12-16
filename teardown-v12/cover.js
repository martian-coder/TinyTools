// The F1 engine cover for the intro: a lofted body over the whole engine (low at the gearbox end, rising to the
// airbox behind the driver's head), gloss black with a red spine and side stripes and the BYTEFLARE V12 livery,
// painted on a canvas and mapped by arc length so the lettering keeps its proportions. Engine-space millimetres.
import * as THREE from 'three';

const lerpKeys = (K, u) => {
  if (u <= K[0][0]) return K[0][1];
  for (let i = 0; i < K.length - 1; i++)
    if (u <= K[i + 1][0]) {
      const k = (u - K[i][0]) / (K[i + 1][0] - K[i][0]);
      const s = k * k * (3 - 2 * k);
      return K[i][1] + (K[i + 1][1] - K[i][1]) * s;
    }
  return K[K.length - 1][1];
};

const Z0 = -640; // gearbox end
const Z1 = 540; // front, behind the driver
let YB = -128; // bottom edge, at the floor (lower when the cover sits on a car's sidepods)
const WK = [[0, 255], [0.12, 300], [0.3, 345], [1, 345]];
const HK = [[0, 235], [0.14, 330], [0.3, 495], [0.88, 515], [1, 515]];

function profile(u) {
  let W = lerpKeys(WK, u);
  let H = lerpKeys(HK, u);
  // round both ends off: the ring shrinks to a point toward its centre
  let f = 1;
  if (u > 0.93) f *= Math.sqrt(Math.max(0, 1 - ((u - 0.93) / 0.07) ** 2));
  if (u < 0.04) f *= Math.sqrt(Math.max(0, 1 - ((0.04 - u) / 0.04) ** 2));
  const yc = YB + (H - YB) * 0.3;
  const n = 2.7;
  const pts = [];
  for (let i = 0; i <= 400; i++) {
    const ph = (Math.PI * i) / 400;
    const c = Math.cos(ph);
    const s = Math.sin(ph);
    const x0 = W * Math.sign(c) * Math.abs(c) ** (2 / n);
    const y0 = YB + (H - YB) * Math.abs(s) ** (2 / n);
    pts.push([x0 * f, yc + (y0 - yc) * f]);
  }
  // resample by arc length so v runs evenly round the section
  const L = [0];
  for (let i = 1; i < pts.length; i++) L.push(L[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
  return {pts, L, H};
}

async function livery(brand) {
  try {
    await Promise.all([document.fonts.load("800 200px Inter"), document.fonts.load("700 80px 'JetBrains Mono'")]);
  } catch (e) {
    void e;
  }
  const S = 2048;
  const c = document.createElement('canvas');
  c.width = S;
  c.height = S;
  const g = c.getContext('2d');
  g.fillStyle = '#111316';
  g.fillRect(0, 0, S, S);
  // canvas x = u (rear 0 to front 1); canvas y = 1 - v (v: 0 the +x bottom, 0.5 the spine, 1 the -x bottom)
  const Y = (v) => (1 - v) * S;
  const VS = 0.8; // a canvas pixel is taller (in mm) round the section than along it: squash lettering to match
  // the spine: a red band with grey pinlines
  g.fillStyle = '#c8102e';
  g.fillRect(0, Y(0.53), S, Y(0.47) - Y(0.53));
  g.fillStyle = '#6f747b';
  g.fillRect(0, Y(0.545), S, 5);
  g.fillRect(0, Y(0.455) - 5, S, 5);
  // the side stripes: a red wedge that widens toward the front, a grey pinline above it
  for (const side of [1, -1]) {
    const v = (x) => (side > 0 ? x : 1 - x);
    g.fillStyle = '#c8102e';
    g.beginPath();
    g.moveTo(0.06 * S, Y(v(0.1)));
    g.lineTo(0.96 * S, Y(v(0.07)));
    g.lineTo(0.96 * S, Y(v(0.2)));
    g.lineTo(0.06 * S, Y(v(0.125)));
    g.closePath();
    g.fill();
    g.fillStyle = '#6f747b';
    g.beginPath();
    g.moveTo(0.06 * S, Y(v(0.137)));
    g.lineTo(0.96 * S, Y(v(0.218)));
    g.lineTo(0.96 * S, Y(v(0.224)));
    g.lineTo(0.06 * S, Y(v(0.141)));
    g.closePath();
    g.fill();
  }
  // lettering: +x side reads front to back (mirrored in u), -x side is upside down in v
  const text = (str, font, color, u, v, side, maxW) => {
    g.save();
    g.translate(u * S, Y(v));
    g.scale(side > 0 ? -1 : 1, side > 0 ? VS : -VS);
    g.font = font;
    g.fillStyle = color;
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    const w = g.measureText(str).width;
    if (maxW && w > maxW) g.scale(maxW / w, maxW / w);
    g.fillText(str, 0, 0);
    g.restore();
  };
  for (const side of [1, -1]) {
    const v = (x) => (side > 0 ? x : 1 - x);
    text(brand, '800 230px Inter', '#f4f4f2', 0.44, v(0.285), side, 880);
    text('3.5 L  ·  60° V12  ·  13,000 RPM', "700 60px 'JetBrains Mono'", '#9aa0a7', 0.44, v(0.228), side, 780);
    text('V12', '800 270px Inter', '#c8102e', 0.79, v(0.355), side);
  }
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  return tex;
}

export async function buildCover(brand = 'BYTEFLARE', {yb = -128} = {}) {
  YB = yb;
  const group = new THREE.Group();
  const I = 90;
  const J = 96;
  const pos = [];
  const uv = [];
  for (let i = 0; i <= I; i++) {
    const u = i / I;
    const z = Z0 + (Z1 - Z0) * u;
    const {pts, L} = profile(u);
    const tot = L[L.length - 1] || 1;
    let k = 0;
    for (let j = 0; j <= J; j++) {
      const target = (tot * j) / J;
      while (k < L.length - 2 && L[k + 1] < target) k++;
      const f = L[k + 1] > L[k] ? (target - L[k]) / (L[k + 1] - L[k]) : 0;
      const x = pts[k][0] + (pts[k + 1][0] - pts[k][0]) * f;
      const y = pts[k][1] + (pts[k + 1][1] - pts[k][1]) * f;
      pos.push(x, y, z);
      uv.push(u, j / J);
    }
  }
  const idx = [];
  for (let i = 0; i < I; i++)
    for (let j = 0; j < J; j++) {
      const a = i * (J + 1) + j;
      const b = a + J + 1;
      idx.push(a, a + 1, b, b, a + 1, b + 1); // outward-facing, or the AO pass sees the engine through it
    }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  geo.setIndex(idx);
  geo.computeVertexNormals();
  const paint = new THREE.MeshPhysicalMaterial({map: await livery(brand), roughness: 0.3, metalness: 0.15, clearcoat: 1, clearcoatRoughness: 0.07, side: THREE.DoubleSide});
  const body = new THREE.Mesh(geo, paint);
  body.castShadow = true;
  body.receiveShadow = true;
  group.add(body);

  // the airbox above the front: a duct that rises out of the spine, its mouth facing forward
  const black = new THREE.MeshPhysicalMaterial({color: '#121316', roughness: 0.3, metalness: 0.15, clearcoat: 1, clearcoatRoughness: 0.07});
  const red = new THREE.MeshPhysicalMaterial({color: '#c8102e', roughness: 0.3, metalness: 0.1, clearcoat: 0.9, clearcoatRoughness: 0.1});
  const ZM = 380;
  const ZE = -180;
  const topAt = (z) => profile((z - Z0) / (Z1 - Z0)).H;
  const A = 78;
  const Bh = 92;
  const ring = (w) => {
    const z = ZM + (ZE - ZM) * w;
    const sz = Math.pow(1 - w, 0.8);
    const cy = topAt(z) - 20 + (Bh + 20) * sz;
    return {z, a: A * sz, b: Bh * sz, cy};
  };
  const ap = [];
  const NI = 40;
  const NJ = 48;
  for (let i = 0; i <= NI; i++) {
    const r = ring(i / NI);
    for (let j = 0; j <= NJ; j++) {
      const ph = (2 * Math.PI * j) / NJ;
      const c = Math.cos(ph);
      const s = Math.sin(ph);
      // a rounded triangle, wider at the bottom
      const n = 2.4;
      const x = r.a * Math.sign(c) * Math.abs(c) ** (2 / n) * (1 - 0.18 * s);
      const y = r.cy + r.b * Math.sign(s) * Math.abs(s) ** (2 / n);
      ap.push(x, y, r.z);
    }
  }
  const ai = [];
  for (let i = 0; i < NI; i++)
    for (let j = 0; j < NJ; j++) {
      const a = i * (NJ + 1) + j;
      const b = a + NJ + 1;
      ai.push(a, a + 1, b, b, a + 1, b + 1);
    }
  const ageo = new THREE.BufferGeometry();
  ageo.setAttribute('position', new THREE.Float32BufferAttribute(ap, 3));
  ageo.setIndex(ai);
  ageo.computeVertexNormals();
  const box = new THREE.Mesh(ageo, black);
  box.castShadow = true;
  group.add(box);
  const m0 = ring(0);
  const mouth = new THREE.Mesh(new THREE.CircleGeometry(1, 48), new THREE.MeshBasicMaterial({color: '#050506'}));
  mouth.scale.set(m0.a * 0.9, m0.b * 0.9, 1);
  mouth.position.set(0, m0.cy, m0.z - 6);
  group.add(mouth);
  const lip = new THREE.Mesh(new THREE.TorusGeometry(1, 0.075, 12, 64), red);
  lip.scale.set(m0.a * 0.97, m0.b * 0.97, m0.a * 0.97);
  lip.position.set(0, m0.cy, m0.z + 1);
  group.add(lip);
  return group;
}
