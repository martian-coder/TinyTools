// The Short's opening, 12 s: a BYTEFLARE Formula 1 car in a dark studio. A spotlight sweeps its flank, the studio
// lights clunk on in three banks, then time freezes: the car bursts apart round its engine and hangs in the air while
// the camera makes a full 360° bullet-time orbit; the bodywork flies away and the camera settles on the main film's
// first frame (its camera at t = 0, the engine at rest), where the main film takes over. A pure function of t.
import {runSim} from 'teardown-kit/runtime.js';
import * as THREE from 'three';
import {buildCar} from '../teardown-v12/car.js';
import {makeFader} from '../teardown-v12/fade.js';
import {createStage} from '../teardown-v12/stage.js';
import {clamp01, mix, smoother} from '../teardown-v12/timing.js';
import {camAt as mainCamAt, thetaAt as mainThetaAt} from '../teardown-v12-short/timing.js';
import TL from './timeline.json';

const W = 720;
const H = 1280;
const DEFAULTS = {duration: TL.duration, fps: 30, theme: 'light', hud: {enabled: false, title: 'v12i', subtitle: ''}, director: {enabled: false}, watermark: ''};
const D2R = Math.PI / 180;
const expoOut = (x) => (x >= 1 ? 1 : 1 - Math.pow(2, -10 * clamp01(x)));
const lightsAt = (t) => {
  const K = TL.lights; // stepped: banks of studio lights clunking on
  for (let i = K.length - 1; i >= 0; i--) if (t >= K[i][0]) return i === K.length - 1 ? K[i][1] : mix(K[i][1], K[i + 1][1], clamp01((t - K[i][0]) / (K[i + 1][0] - K[i][0])));
  return K[0][1];
};
// the split: a burst (expo-out over its first second) then a slow bullet-time drift; the fly-off throws everything clear
const [S0, SB, SD] = TL.split;
const splitAt = (t) => (t < S0 ? 0 : 0.78 * expoOut((t - S0) / SB) + 0.22 * smoother((t - S0) / SD));
const BOX = new THREE.Box3();
const flyAt = (t) => smoother((t - TL.flyoff[0]) / TL.flyoff[1]);

// ------------------------------------------------------------ camera
const END = mainCamAt(0);
const CAR = {tx: 0, ty: 0.1, tz: 1.05};
const ENG = {tx: 0, ty: 0.2, tz: 0.0};
// bullet time: slow into the turn, very fast through the middle, slow out of it
const orbitEase = (u) => {
  const x = clamp01(u);
  return x < 0.5 ? 0.5 * Math.pow(2 * x, 2.6) : 1 - 0.5 * Math.pow(2 * (1 - x), 2.6);
};
const camAt = (t) => {
  const [o0, o1] = TL.orbit;
  const [s0, s1] = TL.settle;
  let c;
  if (t < o0) {
    // the reveal: a slow push along the front three-quarter
    const k = smoother(t / o0);
    c = {...CAR, az: mix(40, 30, k) * D2R, el: mix(7, 10, k) * D2R, d: mix(9.8, 8.6, k)};
  } else {
    const u = (t - o0) / (o1 - o0);
    const k = orbitEase(u);
    const az = (30 + 360 * k) * D2R;
    const el = (10 + 14 * Math.sin(Math.PI * clamp01(u))) * D2R;
    const m = smoother(u);
    c = {tx: mix(CAR.tx, ENG.tx, m), ty: mix(CAR.ty, ENG.ty, m), tz: mix(CAR.tz, ENG.tz, m), az, el, d: mix(8.6, 3.9, smoother(u))};
  }
  if (t > s0) {
    // settle onto the main film's first camera (same azimuth, one turn on)
    const k = smoother((t - s0) / (s1 - s0));
    const e = {tx: END.tx, ty: END.ty, tz: END.tz, az: END.az + 2 * Math.PI, el: END.el, d: END.d};
    for (const key of ['tx', 'ty', 'tz', 'az', 'el', 'd']) c[key] = mix(c[key], e[key], k);
  }
  return {...c, sy: 70, up: [0, 1, 0]};
};

const CSS = `
.iv{position:absolute;left:0;top:0;width:${W}px;height:${H}px;transform-origin:0 0;pointer-events:none;font-family:Inter,sans-serif}
.iv .band{position:absolute;left:0;top:0;width:100%;height:470px;background:linear-gradient(rgba(236,237,239,.97) 0%,rgba(236,237,239,.93) 58%,rgba(236,237,239,0) 100%)}
.iv .cap{position:absolute;left:48px;right:48px;top:150px;text-align:left}
.iv .cap::before{display:none}
.iv .cap .bar{width:56px;height:5px;background:#e3172c;margin-bottom:18px}
.iv .cap .k{font:600 24px 'JetBrains Mono',monospace;letter-spacing:.18em;color:#e3172c}
.iv .cap .m{font-weight:800;font-size:62px;line-height:1.02;letter-spacing:-.015em;margin-top:10px}
`;

export function makeIntro() {
  return async ({canvas, capture}) => {
    const st = createStage({canvas, fov: 34});
    const resize = () => st.resize(W, H, capture ? devicePixelRatio || 1 : Math.min(devicePixelRatio || 1, 2));
    resize();
    // the car is 5 m long: widen the sun's shadow to cover it
    Object.assign(st.sun.shadow.camera, {left: -4, right: 4, top: 4, bottom: -4, far: 14});
    st.sun.shadow.camera.updateProjectionMatrix();
    const car = await buildCar('BYTEFLARE');
    st.scene.add(car.root);
    const home = car.parts.map((p) => ({p, pos: p.obj.position.clone(), fade: makeFader([p.obj])}));
    // the sweep: a narrow white spot along the flank, and a red rim light from behind and above
    const spot = new THREE.SpotLight('#ffffff', 0, 0, 0.16, 0.75, 2);
    st.scene.add(spot, spot.target);
    const rim = new THREE.SpotLight('#ff3a2a', 0, 0, 0.55, 0.8, 2);
    rim.position.set(-2.2, 3.2, -3.2);
    rim.target.position.set(0.0, 0.1, 0.6);
    st.scene.add(rim, rim.target);
    const st2 = document.createElement('style');
    st2.textContent = CSS;
    document.head.appendChild(st2);
    const ov = document.createElement('div');
    ov.className = 'iv';
    ov.innerHTML = '<div class="band"></div><div class="cap"><div class="bar"></div><div class="k"></div><div class="m"></div></div>';
    document.getElementById('app').appendChild(ov);
    const fit = () => (ov.style.transform = `scale(${innerWidth / W})`);
    addEventListener('resize', fit);
    fit();
    const q = (s) => ov.querySelector(s);
    const ui = {band: q('.band'), cap: q('.cap'), k: q('.k'), m: q('.m')};
    const TH = mainThetaAt(0);
    return {
      resize,
      render(t) {
        const L = lightsAt(t);
        st.lights(L);
        car.root.traverse((o) => {
          if (o.material && o.material.envMapIntensity !== undefined) o.material.envMapIntensity = L; // no reflections in the dark
        });
        const dark = 1 - L;
        const sw = smoother(t / 2.2);
        spot.position.set(2.6, 0.55, mix(3.6, -1.6, sw));
        spot.target.position.set(0.5, 0.05, mix(3.0, -1.2, sw));
        spot.intensity = 60 * dark * smoother(t / 0.4);
        rim.intensity = 40 * dark * smoother((t - 0.2) / 0.8);
        // split the car: each assembly along its own direction, turning a little; the fly-off throws it clear and fades
        const s = splitAt(t);
        const f = flyAt(t);
        st.frame(TH, 0, 5000, camAt(t));
        st.camera.updateMatrixWorld();
        for (const {p, pos, fade} of home) {
          const k = s + 2.6 * f;
          p.obj.position.copy(pos).addScaledVector(p.dir, k);
          p.obj.rotation.set(p.rot[0] * k, p.rot[1] * k, p.rot[2] * k);
          // the floor is a big flat slab: it drops and goes first, so it never fills the bullet-time frame
          let a = p.name === 'floor' ? 1 - smoother((t - S0 - 0.1) / 0.9) : 1 - smoother((t - TL.flyoff[0] - 0.3) / (TL.flyoff[1] - 0.2));
          // the orbit must never pass through a drifting panel: anything near the lens dissolves before the camera reaches it
          if (t > S0) {
            p.obj.updateMatrixWorld(true);
            BOX.setFromObject(p.obj);
            a = Math.min(a, smoother((BOX.distanceToPoint(st.camera.position) - 1.6) / 2.4));
          }
          fade(a);
          p.obj.visible = a > 0.02; // a zero-opacity part would still ghost into the AO pass
        }
        const c = TL.captions.find(([a, b]) => t >= a && t <= b);
        if (c) {
          const inn = expoOut((t - c[0]) / 0.45);
          const op = Math.min(smoother((t - c[0]) / 0.3), clamp01((c[1] - t) / 0.25));
          ui.k.textContent = c[2];
          ui.m.textContent = c[3];
          ui.m.style.color = c[4] === 'dark' ? '#f2f2f0' : '#151515';
          ui.cap.style.opacity = op;
          ui.cap.style.transform = `translateY(${(1 - inn) * 28}px)`;
          ui.band.style.opacity = c[4] === 'dark' ? 0 : op;
        } else {
          ui.cap.style.opacity = 0;
          ui.band.style.opacity = 0;
        }
        return {};
      },
    };
  };
}

runSim(DEFAULTS, makeIntro());
