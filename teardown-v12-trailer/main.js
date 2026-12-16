// The BYTEFLARE V12 teaser, 55 s, cut like a film trailer: a cold open, title cards on black, a dark stage where a
// moving light bar, a white key, a red rim and a camera-riding fill find the car and the engine; a Matrix bullet-time
// orbit and a top-down of the car in pieces; a hard drop into a fast montage; a hero shot at full revs and the title.
// Reflections come from a black studio with a few bright strips, so black carbon reads as crisp highlight lines.
// Every shot is a pure function of t, so any frame renders on its own.
import {runSim} from 'teardown-kit/runtime.js';
import * as THREE from 'three';
import {RectAreaLightUniformsLib} from 'three/addons/lights/RectAreaLightUniformsLib.js';
import {buildCar} from '../teardown-v12/car.js';
import {blurSamples, shownDps} from '../teardown-v12/kin.js';
import {paintCar} from '../teardown-v12/paint.js';
import {createStage} from '../teardown-v12/stage.js';
import {clamp01, mix, smoother} from '../teardown-v12/timing.js';

const W = 720;
const H = 1280;
const DUR = 55;
const DEFAULTS = {duration: DUR, fps: 30, theme: 'light', hud: {enabled: false, title: 'v12t', subtitle: ''}, director: {enabled: false}, watermark: ''};
const D2R = Math.PI / 180;
const expoOut = (x) => (x >= 1 ? 1 : 1 - Math.pow(2, -10 * clamp01(x)));
const eo = (u) => expoOut(u * 1.6); // snap-and-settle: most of the move in the first third of the shot
const cosE = (u) => 0.5 - 0.5 * Math.cos(Math.PI * clamp01(u));
const lin = (t, a, b) => clamp01((t - a) / (b - a));
// the car's paint: null keeps the gloss black; otherwise a paintCar() option (see teardown-v12/paint.js)
export const PAINT = null;

// ------------------------------------------------------------ the cut
// kind: card (black, text) | car (the whole car, engine inside) | eng (the engine alone)
// each shot: cam(u) (az/el degrees, d metres), key/rim spotlights, bar (light-bar z, or null), rpm, explode, cut;
// keyK/fillK scale the key and the camera fill for the shot
const ENG_T = {tx: 0, ty: 0.12, tz: 0};
const CUT_LIGHT = {keyK: 0.55, fillK: 0.35}; // the section shots: the cut faces would blow out at full light
const SHOTS = [
  {
    // cold open: the nose in the dark, found by the light bar strobing over it
    t: [0, 1.0], kind: 'car', amb: 0.04,
    cam: (u) => ({tx: 0, ty: 0.12, tz: 2.8, az: 8, el: 2, d: mix(2.6, 2.3, u)}),
    key: () => ({p: [2, 2, 5], q: [0, 0.1, 2.8], i: 0, a: 0.3}),
    rim: () => ({p: [-2, 2.4, 0.5], q: [0, 0.1, 2.6], i: 70}),
    bar: (u) => 4.2 - 2.6 * u, barI: (u) => 30 * (0.55 + 0.45 * Math.sign(Math.sin(u * 40))), fillK: 0.4,
  },
  {t: [1.0, 3.0], kind: 'card', k: 'BYTEFLARE', m: 'PRESENTS', size: 58},
  {
    // the car in the dark: the nose toward the lens, the length receding, the light bar running along it
    t: [3.0, 8.0], kind: 'car', amb: 0.1,
    cam: (u) => ({tx: 0, ty: 0.15, tz: 1.4, az: mix(22, 40, smoother(u)), el: mix(2, 6, u), d: mix(7.0, 5.4, smoother(u))}),
    key: (u) => ({p: [3.2, 1.0, mix(4.6, -2.6, u)], q: [0.5, 0.15, mix(3.6, -1.8, u)], i: 220, a: 0.2}),
    rim: () => ({p: [-2.4, 3.0, -3.0], q: [0, 0.2, 0.8], i: 60}),
    bar: (u) => mix(4.5, -3, u),
  },
  {t: [8.0, 9.3], kind: 'card', k: '', m: 'ONE ENGINE.', size: 76},
  {
    // macro down the row of twelve trumpets, raked low so their lips silhouette against black
    t: [9.3, 14.0], kind: 'eng', amb: 0.06, fillK: 0.5,
    cam: (u) => ({tx: 0, ty: 0.36, tz: mix(0.45, -0.35, u), az: 18, el: mix(30, 18, smoother(u)), d: mix(0.62, 0.5, u)}),
    key: (u) => ({p: [0.9, 0.45, mix(0.9, -0.7, u)], q: [0, 0.32, mix(0.3, -0.3, u)], i: 40, a: 0.22}),
    rim: () => ({p: [-1.2, 1.4, -1.4], q: [0, 0.3, 0], i: 55}),
  },
  {t: [14.0, 15.3], kind: 'card', k: '', m: 'TWELVE CYLINDERS.', size: 70},
  {
    // Matrix bullet time: the car frozen mid-burst, still drifting apart, the camera orbiting it
    t: [15.3, 19.8], kind: 'car', amb: 0.12, split: (u) => 0.85 + 0.15 * u,
    cam: (u) => ({tx: 0, ty: 0.3, tz: 0.9, az: mix(-30, 120, cosE(u)), el: mix(8, 20, u), d: mix(8.0, 6.8, u)}),
    key: 'cam+50', keyI: 80,
    rim: () => ({p: [-2, 3.4, -4.2], q: [0, 0.2, 0.6], i: 90}),
    bar: (u) => mix(3.5, -2.5, u), barI: () => 8, fillK: 0.6,
  },
  {
    // the blueprint: straight down on the car in pieces, the nose up the frame, a slow roll
    t: [19.8, 21.8], kind: 'car', amb: 0.1, split: () => 1, top: true,
    cam: (u) => ({tx: 0, ty: 0, tz: 0.9, az: mix(0, 18, u) , el: 88, d: mix(13, 10, smoother(u))}),
    key: () => ({p: [0, 8, 0.9], q: [0, 0, 0.9], i: 120, a: 0.5}),
    rim: () => ({p: [0, 4, -5], q: [0, 0, 0.9], i: 80}),
  },
  {t: [21.8, 23.0], kind: 'card', k: '', m: '13,000 RPM.', size: 84},
  {
    // silence: one cylinder, cut open; it fires once, in slow motion. The combustion glow is the only hot colour.
    t: [23.0, 24.6], kind: 'eng', cut: 130, theta: (u) => 320 + 110 * u, amb: 0.06, fillK: 0,
    cam: (u) => ({tx: 0.06, ty: 0.2, tz: 0.13, az: mix(-8, -2, u), el: mix(4, 8, u), d: mix(0.62, 0.52, u)}),
    key: () => ({p: [0.6, 0.9, 1.4], q: [0.06, 0.2, 0.13], i: 12, a: 0.3}),
    rim: () => ({p: [-1.4, 1.2, -0.8], q: [0, 0.2, 0], i: 45}),
  },
  {t: [24.6, 25.0], kind: 'card', k: '', m: '', size: 10},
  // ---- the drop: a fast montage, every camera snapping in and settling
  {t: [25.0, 26.3], kind: 'eng', rpm: 1600, cut: 130, ...CUT_LIGHT, cam: (u) => ({...ENG_T, ty: 0.02, az: mix(-40, -8, eo(u)), el: mix(-6, 2, u), d: mix(0.9, 0.75, u)}), key: () => ({p: [1, 0.4, 1.4], q: [0, 0, 0], i: 30, a: 0.4}), rim: () => ({p: [-1.4, 1.2, -1], q: [0, 0.1, 0], i: 50})},
  {t: [26.3, 27.4], kind: 'eng', rpm: 9000, ex: (u) => expoOut(u * 1.4), blur: 3, cam: (u) => ({...ENG_T, az: mix(20, 45, eo(u)), el: 20, d: mix(2.0, 2.7, u)}), key: () => ({p: [1.6, 2.4, 2], q: [0, 0.1, 0], i: 60, a: 0.5}), rim: () => ({p: [-1.6, 2, -2], q: [0, 0.1, 0], i: 60})},
  {t: [27.4, 28.6], kind: 'eng', rpm: 13000, cut: 130, ...CUT_LIGHT, cam: (u) => ({...ENG_T, az: mix(4, -14, eo(u)), el: mix(6, 18, eo(u)), d: mix(1.55, 1.4, u)}), key: () => ({p: [0.4, 1.4, 2.2], q: [0, 0.1, 0], i: 50, a: 0.45}), rim: () => ({p: [0, 2, -2], q: [0, 0.1, 0], i: 50})},
  {t: [28.6, 29.6], kind: 'car', amb: 0.12, blur: 3, cam: (u) => ({tx: 0, ty: 0.2, tz: 1.3, az: mix(14, 40, u), el: mix(3, 1, u), d: mix(4.2, 3.2, u)}), key: () => ({p: [2.6, 2.2, 5], q: [0, 0.2, 1.4], i: 220, a: 0.45}), rim: () => ({p: [-2.4, 2.8, -1], q: [0, 0.2, 1], i: 80}), bar: (u) => mix(3.6, 0.5, u)},
  {t: [29.6, 31.0], kind: 'eng', rpm: 1600, cut: 130, ...CUT_LIGHT, cam: (u) => ({tx: 0.06, ty: 0.22, tz: 0.13, az: mix(16, -14, eo(u)), el: 10, d: mix(0.6, 0.5, u)}), key: () => ({p: [0.6, 0.9, 1.4], q: [0.06, 0.2, 0.13], i: 26, a: 0.3}), rim: () => ({p: [-1.4, 1.2, -0.8], q: [0, 0.2, 0], i: 44})},
  {t: [31.0, 32.4], kind: 'eng', rpm: 13000, shake: 1, cam: (u) => ({...ENG_T, ty: 0.3, az: mix(80, 120, eo(u)), el: mix(64, 78, u), d: mix(1.5, 1.3, u)}), key: () => ({p: [1.2, 2.2, 1], q: [0, 0.2, 0], i: 50, a: 0.5}), rim: () => ({p: [-1.4, 1.4, -1.6], q: [0, 0.2, 0], i: 50})},
  {t: [32.4, 33.6], kind: 'eng', rpm: 13000, shake: 1, cam: (u) => ({...ENG_T, az: mix(206, 166, eo(u)), el: 12, d: mix(1.5, 1.35, u)}), key: () => ({p: [-1, 1, -2], q: [0, 0, 0], i: 40, a: 0.5}), rim: () => ({p: [1.4, 1.6, 1.6], q: [0, 0.1, 0], i: 50})},
  {t: [33.6, 35.0], kind: 'eng', rpm: 13000, shake: 1, cut: 130, ...CUT_LIGHT, cam: (u) => ({...ENG_T, az: mix(-46, -6, eo(u)), el: 14, d: mix(1.7, 1.5, u)}), key: () => ({p: [1.2, 1.6, 2], q: [0, 0.1, 0], i: 50, a: 0.45}), rim: () => ({p: [-1.2, 2, -1.6], q: [0, 0.1, 0], i: 50})},
  {t: [35.0, 36.3], kind: 'car', amb: 0.1, cam: (u) => ({tx: 0, ty: 0.7, tz: -1.2, az: mix(160, 185, eo(u)), el: 4, d: 3.0}), key: () => ({p: [-2.6, 3, -5], q: [0, 0.4, -1.6], i: 0, a: 0.45}), rim: () => ({p: [2.4, 2.8, 0.5], q: [0, 0.6, -1.6], i: 130}), bar: (u) => mix(-0.5, -3.2, u)},
  {t: [36.3, 38.0], kind: 'eng', rpm: 9000, ex: (u) => 1 - smoother(lin(u, 0, 0.55)), cam: (u) => ({...ENG_T, az: 34, el: 18, d: mix(2.8, 2.3, u)}), key: () => ({p: [1.6, 2.4, 2], q: [0, 0.1, 0], i: 60, a: 0.5}), rim: () => ({p: [-1.6, 2, -2], q: [0, 0.1, 0], i: 60})},
  {
    // the hero: the whole engine at full revs, a sweeping low orbit, the exhausts glowing hot
    t: [38.0, 45.0], kind: 'eng', rpm: 13000, shake: 0.7, amb: 0.12, glow: (u) => 0.7 * smoother(u * 1.5),
    cam: (u) => ({...ENG_T, az: mix(-70, 30, smoother(u)), el: mix(22, 8, smoother(u)), d: mix(2.6, 1.7, smoother(u))}),
    key: 'cam+60', keyI: 46,
    rim: () => ({p: [-1.4, 2.4, -2.0], q: [0, 0.15, 0], i: 70}),
  },
  {
    // the title over the engine's silhouette: a hard red rim, a kicker from above, a red halo behind
    t: [45.0, 50.0], kind: 'eng', rpm: 4000, title: true, amb: 0.0, fillK: 0, halo: true,
    cam: (u) => ({...ENG_T, az: 0, el: 6, d: mix(2.3, 2.1, u)}),
    key: () => ({p: [0, 3, -1.5], q: [0, 0.15, 0], i: 50, a: 0.35}),
    rim: (u) => ({p: [0, 1.4, -2.2], q: [0, 0.15, 0], i: 160 * smoother(u * 2)}),
  },
  {t: [50.0, 55.0], kind: 'card', k: 'THE FULL TEARDOWN', m: 'COMING SOON', size: 72},
];

const CSS = `
.tv{position:absolute;left:0;top:0;width:${W}px;height:${H}px;transform-origin:0 0;pointer-events:none;font-family:Inter,sans-serif;color:#f2f1ee}
.tv .blk{position:absolute;inset:0;background:#000}
.tv .card{position:absolute;left:0;right:0;top:50%;transform:translateY(-50%);text-align:center}
.tv .card .k{font:600 26px 'JetBrains Mono',monospace;letter-spacing:.42em;color:#e3172c;margin-bottom:18px}
.tv .card .m{font-weight:800;letter-spacing:.16em;line-height:1.05;padding:0 40px}
.tv .ttl{position:absolute;left:0;right:0;top:66%;text-align:center}
.tv .ttl .b{font-weight:900;font-size:92px;letter-spacing:.08em;color:#f4f3f0}
.tv .ttl .v{font-weight:900;font-size:120px;letter-spacing:.04em;color:#e3172c;margin-top:-6px}
.tv .ttl .s{font:600 20px 'JetBrains Mono',monospace;letter-spacing:.38em;color:rgba(242,241,238,.7);margin-top:8px}
`;

/** a black studio with a few bright strips, for reflections that draw crisp lines on black carbon and metal */
function stripEnvironment(renderer) {
  const env = new THREE.Scene();
  env.background = new THREE.Color('#000000');
  const strip = (w, h, d, x, y, z, c, k) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), new THREE.MeshBasicMaterial({color: new THREE.Color(c).multiplyScalar(k)}));
    m.position.set(x, y, z);
    env.add(m);
  };
  strip(14, 0.1, 0.4, 0, 6, 0, '#ffffff', 6); // overhead, across
  strip(0.4, 0.1, 14, 0, 6.2, 0, '#ffffff', 4); // overhead, along
  strip(0.1, 0.5, 10, 8, 2, 0, '#ffffff', 6); // the two side walls
  strip(0.1, 0.5, 10, -8, 2, 0, '#ffffff', 6);
  strip(3, 1.2, 0.1, 0, 2, -9, '#ff2a1a', 0.7); // a red panel behind, faint
  const pm = new THREE.PMREMGenerator(renderer);
  return pm.fromScene(env, 0.01).texture;
}

function haloSprite() {
  const c = document.createElement('canvas');
  c.width = c.height = 256;
  const g = c.getContext('2d');
  const gr = g.createRadialGradient(128, 128, 0, 128, 128, 128);
  gr.addColorStop(0, 'rgba(255,40,30,1)');
  gr.addColorStop(0.35, 'rgba(160,20,16,0.45)');
  gr.addColorStop(1, 'rgba(0,0,0,0)');
  g.fillStyle = gr;
  g.fillRect(0, 0, 256, 256);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return new THREE.Sprite(new THREE.SpriteMaterial({map: tex, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, opacity: 0}));
}

export function makeTrailer() {
  return async ({canvas, capture}) => {
    const st = createStage({canvas, fov: 30});
    const resize = () => st.resize(W, H, capture ? devicePixelRatio || 1 : Math.min(devicePixelRatio || 1, 2));
    resize();
    RectAreaLightUniformsLib.init();
    Object.assign(st.sun.shadow.camera, {left: -4, right: 4, top: 4, bottom: -4, far: 14});
    st.sun.shadow.camera.updateProjectionMatrix();
    const stripEnv = stripEnvironment(st.renderer);
    const car = await buildCar('BYTEFLARE');
    if (PAINT) paintCar(car.root, PAINT);
    st.scene.add(car.root);
    const home = car.parts.map((p) => ({p, pos: p.obj.position.clone()}));
    // spinning wheels: each wheel's meshes move onto a hub pivot at the axle, so the hub can roll about x
    const hubs = [];
    for (const p of car.parts.filter((q) => /^w[FR][LR]$/.test(q.name))) {
      const box = new THREE.Box3().setFromObject(p.obj);
      const c = box.getCenter(new THREE.Vector3());
      const hub = new THREE.Group();
      hub.position.copy(c);
      for (const ch of [...p.obj.children]) {
        ch.position.sub(c);
        hub.add(ch);
      }
      p.obj.add(hub);
      hubs.push(hub);
    }
    // a glossy black floor under the car: it catches the light pool and the reflection strips
    const floor = new THREE.Mesh(new THREE.CircleGeometry(30, 96), new THREE.MeshPhysicalMaterial({color: '#000000', roughness: 0.4, metalness: 0, clearcoat: 0.35, clearcoatRoughness: 0.3, envMapIntensity: 0.25}));
    floor.rotation.x = -Math.PI / 2;
    floor.position.y = -0.247;
    floor.receiveShadow = true;
    st.scene.add(floor);
    // the engine's section faces in a dark cast-iron grey (the light beige blew out on the dark stage), and the
    // exhaust materials, for the hero's glow
    const pipes = [];
    st.eng.root.traverse((o) => {
      if (!o.isMesh || !o.material || !o.material.color) return;
      const h = o.material.color.getHexString();
      if (h === 'cfcac1') o.material.color.set('#4a4744');
      if (o.material.metalness === 1 && (h === 'eceae6' || (h === 'ffffff' && o.material.vertexColors)) && !pipes.includes(o.material)) pipes.push(o.material);
    });
    pipes.forEach((m) => m.emissive.set('#ff3a0a'));
    const key = new THREE.SpotLight('#ffffff', 0, 0, 0.2, 0.7, 2);
    key.castShadow = true;
    key.shadow.mapSize.set(1024, 1024);
    const rim = new THREE.SpotLight('#ff3022', 0, 0, 0.6, 0.8, 2);
    // a soft white beauty light that rides with the camera, up and to one side
    const fill = new THREE.SpotLight('#f2f4ff', 0, 0, 0.5, 1.0, 2);
    // the light bar: a long thin soft box overhead, swept along the car for the classic reveal streak
    const bar = new THREE.RectAreaLight('#ffffff', 0, 6, 0.12);
    const halo = haloSprite();
    halo.scale.set(2.4, 2.4, 1);
    st.scene.add(key, key.target, rim, rim.target, fill, fill.target, bar, halo);
    const css = document.createElement('style');
    css.textContent = CSS;
    document.head.appendChild(css);
    const ov = document.createElement('div');
    ov.className = 'tv';
    ov.innerHTML = '<div class="blk"></div><div class="card"><div class="k"></div><div class="m"></div></div><div class="ttl"><div class="b">BYTEFLARE</div><div class="v">V12</div><div class="s">3.5 L · 60° · 13,000 RPM</div></div>';
    document.getElementById('app').appendChild(ov);
    const fit = () => (ov.style.transform = `scale(${innerWidth / W})`);
    addEventListener('resize', fit);
    fit();
    const q = (s) => ov.querySelector(s);
    const ui = {blk: q('.blk'), card: q('.card'), k: q('.card .k'), m: q('.card .m'), ttl: q('.ttl')};
    const setL = (L, o) => {
      L.position.set(...o.p);
      L.target.position.set(...o.q);
      L.intensity = o.i;
      if (o.a) L.angle = o.a;
    };
    const orbitPos = (c, az, el, d) => [c.tx + d * Math.cos(el) * Math.sin(az), c.ty + d * Math.sin(el), c.tz + d * Math.cos(el) * Math.cos(az)];
    return {
      resize,
      render(t) {
        const s = SHOTS.find((x) => t >= x.t[0] && t < x.t[1]) || SHOTS[SHOTS.length - 1];
        const u = clamp01((t - s.t[0]) / (s.t[1] - s.t[0]));
        if (s.kind === 'card') {
          ui.blk.style.opacity = 1;
          ui.ttl.style.opacity = 0;
          const inn = expoOut((u * (s.t[1] - s.t[0])) / 0.7);
          const op = Math.min(smoother((t - s.t[0]) / 0.35), clamp01((s.t[1] - t) / 0.25));
          ui.k.textContent = s.k;
          ui.m.textContent = s.m;
          ui.m.style.fontSize = `${s.size}px`;
          ui.card.style.opacity = op;
          // the letters arrive large and settle, like a trailer card
          ui.card.style.transform = `translateY(-50%) scale(${1.1 - 0.1 * inn + 0.02 * u})`;
          st.lights(0);
          st.renderer.setClearColor('#000');
          return {};
        }
        ui.blk.style.opacity = 0;
        ui.card.style.opacity = 0;
        ui.ttl.style.opacity = s.title ? smoother(lin(u, 0.15, 0.4)) : 0;
        ui.ttl.style.transform = s.title ? `scale(${1.04 - 0.04 * smoother(u)})` : '';
        const amb = s.amb ?? 0.12;
        st.lights(s.title ? amb : Math.max(amb, 0.12));
        st.scene.backgroundIntensity = 0.012; // the background stays black
        st.scene.environment = stripEnv;
        st.scene.environmentIntensity = s.title ? 0.25 : s.kind === 'car' ? 0.9 : 0.7;
        car.root.visible = s.kind === 'car';
        floor.visible = s.kind === 'car' && !s.split; // the exploded car floats on black
        car.root.traverse((o) => {
          if (o.material && o.material.envMapIntensity !== undefined) o.material.envMapIntensity = 1;
        });
        const sp = s.split ? s.split(u) : 0;
        for (const {p, pos} of home) {
          p.obj.position.copy(pos).addScaledVector(p.dir, sp * 0.9);
          p.obj.rotation.set(p.rot[0] * sp * 0.9, p.rot[1] * sp * 0.9, p.rot[2] * sp * 0.9);
          if (p.name === 'floor') p.obj.visible = sp === 0;
        }
        const rpm = s.rpm || 0;
        const dps = rpm > 0 ? shownDps(rpm) : 0;
        const th0 = s.theta ? s.theta(u) : 330 + dps * (t - s.t[0]);
        const ex = s.ex ? s.ex(u) : 0;
        const cut = s.cut || 5000;
        const cam0 = s.cam(u);
        const sh = (s.shake || 0) * 0.5;
        const cam = {
          ...cam0,
          az: (cam0.az + sh * (Math.sin(t * 61.3) * 0.6 + Math.sin(t * 37.1) * 0.4)) * D2R,
          el: (cam0.el + sh * (Math.sin(t * 53.7) * 0.6 + Math.sin(t * 29.3) * 0.4)) * D2R,
          sy: 0,
          up: s.top ? [0, 0, -1] : [0, 1, 0],
        };
        // key: placed by the shot, or riding with the camera at an offset azimuth
        if (typeof s.key === 'string') {
          const off = Number(s.key.slice(4)) * D2R;
          key.position.set(...orbitPos(cam0, cam.az + off, cam.el + 25 * D2R, cam0.d * 1.1));
          key.target.position.set(cam0.tx, cam0.ty, cam0.tz);
          key.intensity = s.keyI;
          key.angle = 0.45;
        } else setL(key, s.key(u));
        setL(rim, s.rim(u));
        key.intensity *= 1.6 * (s.keyK ?? 1);
        rim.intensity *= s.kind === 'car' ? 0.6 : 1.1; // red stays an accent: on the car the glossy floor doubles it
        {
          const fd = cam0.d * 1.05;
          fill.position.set(...orbitPos(cam0, cam.az + 38 * D2R, Math.min(cam.el + 26 * D2R, 80 * D2R), fd));
          fill.target.position.set(cam0.tx, cam0.ty, cam0.tz);
          fill.intensity = (s.title ? 0 : (s.kind === 'car' ? 4.5 : 6) * fd * fd) * (s.fillK ?? 1);
        }
        // the light bar
        if (s.bar) {
          const z = s.bar(u);
          bar.position.set(0, 2.6, z);
          bar.lookAt(0, 0, z);
          bar.intensity = s.barI ? s.barI(u) : 30;
        } else bar.intensity = 0;
        // the exhausts glowing in the hero, the halo behind the title
        const gl = s.glow ? s.glow(u) : 0;
        pipes.forEach((m) => (m.emissiveIntensity = gl));
        if (s.halo) {
          halo.material.opacity = 0.55 * smoother(u * 2);
          const back = new THREE.Vector3(...orbitPos(cam0, cam.az, cam.el, -1.4));
          halo.position.copy(back);
        } else halo.material.opacity = 0;
        // the rim breathes with the firing at revs
        if (rpm > 5000) rim.intensity *= 0.85 + 0.15 * Math.sin(t * 47);
        const rolling = s.kind === 'car' && !s.split;
        const spin = (tt) => {
          for (const h of hubs) h.rotation.x = (rolling ? 2 * Math.PI * 2.2 : 0) * tt;
        };
        spin(t);
        if (s.blur) {
          const dt = 1 / 30;
          st.blur(s.blur, (f) => {
            spin(t + (f - 0.5) / 30);
            const c2 = s.cam(clamp01((t - dt * 0.5 + f * dt - s.t[0]) / (s.t[1] - s.t[0])));
            st.frame(th0 - (dps * (0.5 - f) * 0.5) / 30, ex, cut, {...cam, tx: c2.tx, ty: c2.ty, tz: c2.tz, az: c2.az * D2R, el: c2.el * D2R, d: c2.d});
          });
        } else if (rolling) {
          // three sub-frames so the tyre lettering smears like a real wheel at speed
          st.blur(3, (f) => {
            spin(t + (f - 0.5) / 30);
            st.frame(th0, ex, cut, cam);
          });
        } else st.blur(blurSamples(dps), (f) => st.frame(th0 - (dps * (0.5 - f) * 0.5) / 30, ex, cut, cam));
        return {};
      },
    };
  };
}

runSim(DEFAULTS, makeTrailer());
