// V12 teardown, the vertical Short (9:16, 110 s). Same coded engine as ../teardown-v12; every beat, camera key, caption
// and the rpm curve live in timeline.json, which the engine sound (sound.py) reads too. A pure function of t.
import {runSim} from 'teardown-kit/runtime.js';
import * as THREE from 'three';
import {ORDER, CYL, blurSamples, shownDps} from '../teardown-v12/kin.js';
import {createStage} from '../teardown-v12/stage.js';
import TL from './timeline.json';

const W = 720;
const H = 1280;
const DEFAULTS = {duration: TL.duration, fps: 30, theme: 'light', hud: {enabled: false, title: 'v12s', subtitle: ''}, director: {enabled: false}, watermark: ''};
const D2R = Math.PI / 180;
const clamp01 = (x) => Math.min(1, Math.max(0, x));
const smoother = (x) => {
  const u = clamp01(x);
  return u * u * u * (u * (u * 6 - 15) + 10);
};
const expoOut = (x) => (x >= 1 ? 1 : 1 - Math.pow(2, -10 * clamp01(x)));
// a little overshoot for parts flying off: easeOutBack
const backOut = (x) => {
  const u = clamp01(x);
  const c = 1.4;
  return 1 + (c + 1) * Math.pow(u - 1, 3) + c * Math.pow(u - 1, 2);
};
const mix = (a, b, k) => a + (b - a) * k;

// ------------------------------------------------------------ rpm and crank angle, tabulated once (pure lookups)
const rpmAt = (t) => {
  const K = TL.rpm;
  if (t <= K[0][0]) return K[0][1];
  for (let i = 0; i < K.length - 1; i++) {
    const [t0, r0] = K[i];
    const [t1, r1] = K[i + 1];
    if (t <= t1) return mix(r0, r1, smoother((t - t0) / (t1 - t0)));
  }
  return K[K.length - 1][1];
};
// the picture runs the crank 100x slowed: 4,000 rpm turns 240° a second on screen, 13,000 rpm 780°
const SLOW = 100;
const DT = 1 / 600;
const THETA = new Float64Array(Math.ceil((TL.duration + 1) / DT) + 2);
// in the 13,000 rpm finale (fastW) the on-screen speed follows shownDps() instead, so it visibly runs away with the revs
const fastW = (t) => {
  const K = TL.fastW;
  if (t <= K[0][0]) return K[0][1];
  for (let i = 0; i < K.length - 1; i++) if (t <= K[i + 1][0]) return mix(K[i][1], K[i + 1][1], smoother((t - K[i][0]) / (K[i + 1][0] - K[i][0])));
  return K[K.length - 1][1];
};
const rateAt = (t) => mix((rpmAt(t) * 6) / SLOW, shownDps(rpmAt(t)), fastW(t));
for (let i = 1; i < THETA.length; i++) THETA[i] = THETA[i - 1] + rateAt((i - 0.5) * DT) * DT;
const thetaAt = (t) => {
  const x = Math.max(0, t) / DT;
  const i = Math.min(THETA.length - 2, Math.floor(x));
  return 30 + mix(THETA[i], THETA[i + 1], x - i);
};

// ------------------------------------------------------------ explode, section
const explodeAt = (t) => {
  const o = {};
  for (const k of Object.keys(TL.explode)) {
    const out = backOut((t - TL.explode[k]) / TL.partDur);
    // going back on: ease-in, so the part arrives with speed and the seat clunk has something to stop
    const back = clamp01((t - TL.assemble[k]) / (TL.partDur * 0.8)) ** 2;
    o[k] = t < TL.explode[k] ? 0 : out * (1 - back);
  }
  // the bores scene: heads, covers and intake fly higher so the camera can look down on the deck
  const [b0, b1, b2, b3] = TL.boost;
  const boost = smoother((t - b0) / (b1 - b0)) * (1 - smoother((t - b2) / (b3 - b2)));
  o.head += 3.2 * boost;
  o.cover += 1.9 * boost;
  o.intake += 5.5 * boost;
  return o;
};
const cutAt = (t) => {
  const on = smoother((t - TL.cut[0]) / (TL.cut[1] - TL.cut[0]));
  const off = smoother((t - TL.uncut[0]) / (TL.uncut[1] - TL.uncut[0]));
  const k = on * (1 - off);
  return k < 0.001 ? 5000 : mix(700, 130, k);
};

// ------------------------------------------------------------ camera: eased between keys, a shake at full revs
const camAt = (t) => {
  const K = TL.cams;
  let i = 0;
  while (i < K.length - 2 && t >= K[i + 1].t) i++;
  const a = K[i];
  const b = K[i + 1];
  const k = b.t - a.t < 0.05 ? (t >= b.t ? 1 : 0) : smoother((t - a.t) / (b.t - a.t));
  const o = {};
  for (const key of ['tx', 'ty', 'tz', 'az', 'el', 'd']) o[key] = mix(a[key], b[key], k);
  // at high rpm a small deterministic shake, scaled by how far above 9,000 rpm the engine is
  const sh = clamp01((rpmAt(t) - 9000) / 4000) * 0.35;
  o.az += sh * (Math.sin(t * 61.3) * 0.6 + Math.sin(t * 37.1) * 0.4);
  o.el += sh * (Math.sin(t * 53.7) * 0.6 + Math.sin(t * 29.3) * 0.4);
  o.az *= D2R;
  o.el *= D2R;
  // portrait framing: back off so the engine sits between the caption block (top) and the info row (bottom)
  o.d *= 1.28;
  o.sy = 70;
  return o;
};

// ------------------------------------------------------------ overlay: captions, part counter, firing chips
const CSS = `
.sv{position:absolute;left:0;top:0;width:${W}px;height:${H}px;transform-origin:0 0;pointer-events:none;color:#151515;font-family:Inter,sans-serif}
.sv .band{position:absolute;left:0;top:0;width:100%;height:470px;background:linear-gradient(rgba(236,237,239,.94) 0%,rgba(236,237,239,.86) 55%,rgba(236,237,239,0) 100%)}
.sv .cap{position:absolute;left:48px;right:48px;top:150px;text-align:left}
.sv .cap .m.sm{font-size:50px}
.sv .cap .k{font:600 24px 'JetBrains Mono',monospace;letter-spacing:.18em;color:#e3172c}
.sv .cap .m{font-weight:800;font-size:62px;line-height:1.02;letter-spacing:-.015em;margin-top:10px}
.sv .cap .bar{width:56px;height:5px;background:#e3172c;margin-bottom:18px}
.sv .part{position:absolute;left:48px;top:900px;display:flex;align-items:baseline;gap:16px}
.sv .part .n{font:700 64px 'JetBrains Mono',monospace;color:#e3172c}
.sv .part .l{font:700 30px 'JetBrains Mono',monospace;letter-spacing:.1em}
.sv .chips{position:absolute;left:48px;top:900px}
.sv .chips .h{font:600 23px 'JetBrains Mono',monospace;letter-spacing:.16em;color:rgba(21,21,21,.55);margin-bottom:12px}
.sv .chips .row{display:flex;gap:5px}
.sv .chips .c{width:40px;height:40px;border-radius:50%;border:2px solid rgba(21,21,21,.3);display:flex;align-items:center;justify-content:center;font:700 19px 'JetBrains Mono',monospace;background:rgba(243,242,238,.92)}
.sv .chips .c.on{background:#e3172c;border-color:#e3172c;color:#fff}
.sv .rpm{position:absolute;left:48px;top:860px;text-align:left}
.sv .rpm .v{font:800 76px Inter,sans-serif;letter-spacing:-.02em;font-variant-numeric:tabular-nums}
.sv .rpm .u{font:600 23px 'JetBrains Mono',monospace;letter-spacing:.18em;color:rgba(21,21,21,.55)}
.sv .rpm .bar{height:6px;background:rgba(21,21,21,.12);margin-top:10px;width:420px}
.sv .rpm .fill{height:6px;background:#e3172c}
`;
function createOverlay(app) {
  const st = document.createElement('style');
  st.textContent = CSS;
  document.head.appendChild(st);
  const ov = document.createElement('div');
  ov.className = 'sv';
  ov.innerHTML = `<div class="band"></div><div class="cap"><div class="bar"></div><div class="k"></div><div class="m"></div></div>
    <div class="part"><div class="n"></div><div class="l"></div></div>
    <div class="chips"><div class="h">FIRING ORDER</div><div class="row">${ORDER.map((c) => `<div class="c" data-c="${c}">${c}</div>`).join('')}</div></div>
    <div class="rpm"><div class="v"></div><div class="u">RPM · CRANK SHOWN <span class="sl">100</span>× SLOWER</div><div class="bar"><div class="fill"></div></div></div>`;
  app.appendChild(ov);
  const fit = () => (ov.style.transform = `scale(${innerWidth / W})`);
  addEventListener('resize', fit);
  fit();
  const q = (s) => ov.querySelector(s);
  return {band: q('.band'), cap: q('.cap'), k: q('.cap .k'), m: q('.cap .m'), part: q('.part'), pn: q('.part .n'), pl: q('.part .l'), chips: q('.chips'), chip: [...ov.querySelectorAll('.chips .c')], rpm: q('.rpm'), sl: q('.rpm .sl'), rv: q('.rpm .v'), rf: q('.rpm .fill')};
}
// entrance 0.45 s expo-out rising 28 px; exit 0.22 s
const showAt = (t, a, b) => {
  if (t < a || t > b) return {op: 0, y: 0};
  const inn = expoOut((t - a) / 0.45);
  const out = clamp01((b - t) / 0.22);
  return {op: Math.min(inn, out), y: (1 - inn) * 28};
};

export function makeShort() {
  return async ({canvas, capture}) => {
    const st = createStage({canvas, fov: 34});
    const resize = () => st.resize(W, H, capture ? devicePixelRatio || 1 : Math.min(devicePixelRatio || 1, 2));
    resize();
    const ui = createOverlay(document.getElementById('app'));
    const eng = st.eng;
    return {
      resize,
      render(t) {
        const th = thetaAt(t);
        // motion blur only where the pistons show (the section) and the crank runs fast
        const nb = cutAt(t) < 5e3 && fastW(t) > 0.01 ? blurSamples(rateAt(t)) : 1;
        st.blur(nb, (f) => st.frame(thetaAt(t - f * 0.5 / 30), explodeAt(t), cutAt(t), camAt(t)));
        // caption
        const c = TL.captions.find(([a, b]) => t >= a && t <= b);
        if (c) {
          const s = showAt(t, c[0], c[1]);
          ui.k.textContent = c[2];
          ui.m.textContent = c[3];
          ui.m.classList.toggle('sm', c[3].length > 24);
          ui.cap.style.opacity = s.op;
          ui.cap.style.transform = `translateY(${s.y}px)`;
          ui.band.style.opacity = s.op;
        } else {
          ui.cap.style.opacity = 0;
          ui.band.style.opacity = 0;
        }
        // the part counter while the assemblies come off
        const p = [...TL.parts].reverse().find(([a]) => t >= a && t < TL.parts[TL.parts.length - 1][0] + 1.6);
        if (p) {
          const s = showAt(t, TL.parts[0][0], TL.parts[TL.parts.length - 1][0] + 1.6);
          ui.pn.textContent = p[1];
          ui.pl.textContent = p[2];
          ui.part.style.opacity = s.op;
        } else ui.part.style.opacity = 0;
        // firing chips during the section, lit from the same glow that lights the cylinder
        const chipsOn = showAt(t, TL.cut[1] + 0.2, 94.4);
        ui.chips.style.opacity = chipsOn.op;
        const lit = CYL.map((_, i) => i).filter((i) => eng.cyl[i].glow.visible && eng.cyl[i].glow.material.opacity > 0.35).map((i) => i + 1);
        ui.chip.forEach((el) => el.classList.toggle('on', lit.includes(Number(el.dataset.c))));
        // the rev counter in the hook and the rev-up (never alongside the chips: it sits in the same place)
        const r = rpmAt(t);
        const rOn = showAt(t, 94.6, 102.2).op;
        ui.rpm.style.opacity = rOn;
        ui.rv.textContent = (Math.round(r / 50) * 50).toLocaleString('en-US');
        ui.rf.style.width = `${clamp01(r / 13000) * 100}%`;
        ui.sl.textContent = Math.round((r * 6) / rateAt(t));
        void THREE;
        return {};
      },
    };
  };
}

runSim(DEFAULTS, makeShort());
