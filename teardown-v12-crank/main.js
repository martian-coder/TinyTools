// V12 spin-up, a 24 s insert for the vertical Short: one cylinder of the coded engine (piston, rod, crank throw) in a
// glass bore, seen along the crank with the bore upright. The starter turns it, it catches, idles through its four
// strokes, then revs to 13,000 rpm. The picture slows the crank once it gets too fast to see (and says by how much);
// every readout uses the real speed. timeline.json drives the picture and sound.py. A pure function of t.
import {runSim} from 'teardown-kit/runtime.js';
import * as THREE from 'three';
import {BANK, CYL, DECK, E, psi, blurSamples, shownDps} from '../teardown-v12/kin.js';
import {createStage} from '../teardown-v12/stage.js';
import TL from './timeline.json';

const W = 720;
const H = 1280;
const DEFAULTS = {duration: TL.duration, fps: 30, theme: 'light', hud: {enabled: false, title: 'v12c', subtitle: ''}, director: {enabled: false}, watermark: ''};
const D2R = Math.PI / 180;
const V3 = THREE.Vector3;
const clamp01 = (x) => Math.min(1, Math.max(0, x));
const smoother = (x) => {
  const u = clamp01(x);
  return u * u * u * (u * (u * 6 - 15) + 10);
};
const expoOut = (x) => (x >= 1 ? 1 : 1 - Math.pow(2, -10 * clamp01(x)));
const mix = (a, b, k) => a + (b - a) * k;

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
// on-screen crank speed: while a caption explains the strokes it turns slowly (at most 420°/s, 70 rpm); elsewhere
// it follows shownDps(), which keeps getting faster as the real rpm climbs (fastW blends between the two)
const fastW = (t) => {
  const K = TL.fastW;
  if (t <= K[0][0]) return K[0][1];
  for (let i = 0; i < K.length - 1; i++) if (t <= K[i + 1][0]) return mix(K[i][1], K[i + 1][1], smoother((t - K[i][0]) / (K[i + 1][0] - K[i][0])));
  return K[K.length - 1][1];
};
const rateAt = (t) => {
  const rpm = rpmAt(t);
  return mix(Math.min(rpm * 6, 420), shownDps(rpm), fastW(t));
};
const slowAt = (t) => Math.max(1, (rpmAt(t) * 6) / Math.max(1e-6, rateAt(t)));
const DT = 1 / 600;
const THETA = new Float64Array(Math.ceil((TL.duration + 1) / DT) + 2);
for (let i = 1; i < THETA.length; i++) {
  const tm = (i - 0.5) * DT;
  THETA[i] = THETA[i - 1] + rateAt(tm) * DT;
}
const TH0 = 330; // cylinder 1 starts just before its firing TDC (its pin points up the bore at 30°)
const thetaAt = (t) => {
  const x = Math.max(0, t) / DT;
  const i = Math.min(THETA.length - 2, Math.floor(x));
  return TH0 + mix(THETA[i], THETA[i + 1], x - i);
};

// ------------------------------------------------------------ camera: along the crank, bore upright, a slow push
const cy1 = CYL[0];
const B = BANK.L;
const camAt = (t) => {
  const push = smoother(t / 6);
  const sh = clamp01((rpmAt(t) - 9000) / 4000) * 0.25;
  const d = mix(1.32, 1.08, push);
  // aim at the middle of the stroke, up the bore
  const mid = (E.r + E.rod) * 0.75;
  return {
    tx: mid * B.b[0] * 0.001,
    ty: mid * B.b[1] * 0.001,
    tz: cy1.z * 0.001,
    az: (mix(34, 26, push) + sh * Math.sin(t * 61.3)) * D2R,
    el: (mix(12, 6, push) + sh * Math.sin(t * 47.9)) * D2R,
    d,
    sy: -85,
  };
};

// ------------------------------------------------------------ overlay
const CSS = `
.cv{position:absolute;left:0;top:0;width:${W}px;height:${H}px;transform-origin:0 0;pointer-events:none;color:#151515;font-family:Inter,sans-serif}
.cv .band{position:absolute;left:0;top:0;width:100%;height:430px;background:linear-gradient(rgba(236,237,239,.94) 0%,rgba(236,237,239,.86) 55%,rgba(236,237,239,0) 100%)}
.cv .cap{position:absolute;left:48px;right:48px;top:150px;text-align:left}
.cv .cap .bar{width:56px;height:5px;background:#e3172c;margin-bottom:18px}
.cv .cap .k{font:600 24px 'JetBrains Mono',monospace;letter-spacing:.16em;color:#e3172c}
.cv .cap .m{font-weight:800;font-size:58px;line-height:1.04;letter-spacing:-.015em;margin-top:10px}
.cv .cap .m.sm{font-size:48px}
.cv .stk{position:absolute;right:52px;top:560px;text-align:right;font:800 40px Inter,sans-serif;letter-spacing:.02em}
.cv .stk i{display:block;font:600 23px 'JetBrains Mono',monospace;font-style:normal;color:rgba(21,21,21,.55);letter-spacing:.14em;margin-top:6px}
.cv .pan{position:absolute;left:48px;right:96px;top:880px;text-align:left}
.cv .rpm{font:800 84px Inter,sans-serif;letter-spacing:-.02em;font-variant-numeric:tabular-nums;line-height:1}
.cv .lab{font:600 23px 'JetBrains Mono',monospace;letter-spacing:.14em;color:rgba(21,21,21,.6)}
.cv .meter{height:7px;background:rgba(21,21,21,.12);margin:10px 0 16px;width:100%}
.cv .meter div{height:7px;background:#e3172c}
.cv .row{display:flex;gap:26px}
.cv .row .v{font:800 34px Inter,sans-serif;font-variant-numeric:tabular-nums}
.cv .slow{position:absolute;left:48px;top:830px;font:700 23px 'JetBrains Mono',monospace;letter-spacing:.14em;color:#e3172c}
`;
function createOverlay(app) {
  const st = document.createElement('style');
  st.textContent = CSS;
  document.head.appendChild(st);
  const ov = document.createElement('div');
  ov.className = 'cv';
  ov.innerHTML = `<div class="band"></div><div class="cap"><div class="bar"></div><div class="k"></div><div class="m"></div></div>
    <div class="stk"><span></span><i></i></div>
    <div class="slow"></div>
    <div class="pan"><div class="rpm">0</div><div class="lab">RPM</div><div class="meter"><div></div></div>
      <div class="row"><div><div class="v" data-k="v"></div><div class="lab">PISTON M/S</div></div><div><div class="v" data-k="r"></div><div class="lab">REVERSALS/S</div></div></div></div>`;
  app.appendChild(ov);
  const fit = () => (ov.style.transform = `scale(${innerWidth / W})`);
  addEventListener('resize', fit);
  fit();
  const q = (s) => ov.querySelector(s);
  return {band: q('.band'), cap: q('.cap'), k: q('.cap .k'), m: q('.cap .m'), stk: q('.stk'), stkName: q('.stk span'), stkSub: q('.stk i'), slow: q('.slow'), rpm: q('.rpm'), meter: q('.meter div'), v: q('[data-k=v]'), r: q('[data-k=r]')};
}
const showAt = (t, a, b) => {
  if (t < a || t > b) return {op: 0, y: 0};
  const inn = expoOut((t - a) / 0.45);
  return {op: Math.min(smoother((t - a) / 0.3), clamp01((b - t) / 0.22)), y: (1 - inn) * 28};
};
const STROKE_NAME = [['POWER', 'BANG'], ['EXHAUST', 'BLOW'], ['INTAKE', 'SUCK'], ['COMPRESSION', 'SQUEEZE']];

export function makeCrank() {
  return async ({canvas, capture}) => {
    const st = createStage({canvas, fov: 34});
    const resize = () => st.resize(W, H, capture ? devicePixelRatio || 1 : Math.min(devicePixelRatio || 1, 2));
    resize();
    const eng = st.eng;
    // keep cylinder 1's piston and rod, the front crank throw and its two mains; hide the rest of the engine
    for (const b of Object.values(eng.banks)) for (const o of [b.blk, b.head, b.cover, b.intake, b.exhaust]) o.visible = false;
    for (const o of Object.values(eng.parts)) o.visible = false;
    eng.cyl.forEach((c, i) => {
      if (i === 0) return;
      c.pst.visible = false;
      c.rod.visible = false;
    });
    eng.crank.children.forEach((o, i) => (o.visible = i === 7)); // the front throw only: two webs and the pin
    st.scene.traverse((o) => {
      if (o.material && o.material.isShadowMaterial) o.position.y = -100; // the floor reads wrong with the bore upright (the stage re-shows it each frame, so move it away)
    });
    // the glass bore, a head outline and a plug for cylinder 1
    const glass = new THREE.MeshPhysicalMaterial({color: '#ffffff', roughness: 0.05, metalness: 0, transparent: true, opacity: 0.18, depthWrite: false, side: THREE.DoubleSide, envMapIntensity: 1.6});
    const ink = new THREE.MeshPhysicalMaterial({color: '#16171a', roughness: 0.42, metalness: 0.25, clearcoat: 0.55});
    const g = eng.cyl[0].g;
    const liner = new THREE.Mesh(new THREE.CylinderGeometry(E.bore / 2 + 2.5, E.bore / 2 + 2.5, 112, 64, 1, true), glass);
    liner.position.y = DECK - 56;
    liner.renderOrder = 3;
    g.add(liner);
    for (const y of [DECK - 112, DECK]) {
      const ring = new THREE.Mesh(new THREE.TorusGeometry(E.bore / 2 + 3.5, 2.6, 12, 64), ink);
      ring.rotation.x = Math.PI / 2;
      ring.position.y = y;
      g.add(ring);
    }
    const dome = new THREE.Mesh(new THREE.CylinderGeometry(E.bore / 2 + 3, E.bore / 2 + 3, 14, 64), ink);
    dome.position.y = DECK + 7;
    g.add(dome);
    const plug = new THREE.Mesh(new THREE.CylinderGeometry(6, 6, 34, 20), new THREE.MeshPhysicalMaterial({color: '#f3f0ea', roughness: 0.35, clearcoat: 0.6}));
    plug.position.y = DECK + 30;
    g.add(plug);
    // the bore upright on screen: the camera's up is the bank axis
    st.camera.up.set(B.b[0], B.b[1], 0);

    const ui = createOverlay(document.getElementById('app'));
    return {
      resize,
      render(t) {
        const th = thetaAt(t);
        const rpm = rpmAt(t);
        // cut plane far away (4 m): nothing is clipped, but the engine treats it as the section and lets the burn glow
        // the glow only after the engine has caught (update() sets visibility, so gate it by scale before drawing)
        eng.cyl[0].glow.scale.setScalar(t >= TL.catch ? 1 : 1e-6);
        st.blur(blurSamples(rateAt(t)), (f) => st.frame(thetaAt(t - f * 0.5 / 30), 0, 4000, camAt(t)));
        // caption
        const c = TL.captions.find(([a, b]) => t >= a && t <= b);
        if (c) {
          const s = showAt(t, c[0], c[1]);
          ui.k.textContent = c[2];
          ui.m.textContent = c[3];
          ui.m.classList.toggle('sm', c[3].length > 22);
          ui.cap.style.opacity = s.op;
          ui.band.style.opacity = s.op;
          ui.cap.style.transform = `translateY(${s.y}px)`;
        } else {
          ui.cap.style.opacity = 0;
          ui.band.style.opacity = 0;
        }
        // the stroke name beside the bore while it idles slowly enough to follow
        const so = showAt(t, TL.strokes[0], TL.strokes[1]).op;
        const p = psi(0, th);
        const [nm, sub] = STROKE_NAME[Math.floor(p / 180) % 4];
        ui.stkName.textContent = nm;
        ui.stkSub.textContent = sub;
        ui.stk.style.opacity = so;
        ui.stk.style.color = nm === 'POWER' ? '#e3172c' : '#151515';
        // readouts: real speed
        const w = (rpm / 60) * 2 * Math.PI;
        const a = ((th - 30) * D2R) % (2 * Math.PI);
        const v = (E.r / 1000) * w * Math.abs(Math.sin(a) + (E.r / (2 * E.rod)) * Math.sin(2 * a));
        ui.rpm.textContent = (Math.round(rpm / 50) * 50).toLocaleString('en-US');
        ui.meter.style.width = `${clamp01(rpm / 13000) * 100}%`;
        ui.v.textContent = v.toFixed(1);
        ui.r.textContent = Math.round((2 * rpm) / 60).toLocaleString('en-US');
        const slow = slowAt(t);
        ui.slow.textContent = slow < 1.05 ? 'REAL SPEED' : `SHOWN ${Math.round(slow)}× SLOWER`;
        return {};
      },
    };
  };
}

runSim(DEFAULTS, makeCrank());
