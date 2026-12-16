// V12 spin-up, a 24 s insert for the vertical Short: one cylinder of the coded engine (piston, rod, crank throw) in a
// glass bore, seen along the crank with the bore upright. The starter turns it, it catches, idles through its four
// strokes, then revs to 13,000 rpm. The picture slows the crank once it gets too fast to see (and says by how much);
// every readout uses the real speed. timeline.json drives the picture and sound.py. A pure function of t.
import {runSim} from 'teardown-kit/runtime.js';
import * as THREE from 'three';
import {BANK, CYL, DECK, E, psi, blurSamples} from '../teardown-v12/kin.js';
import {makeFader} from '../teardown-v12/fade.js';
import {SPLIT, camAt as mainCamAt, cutAt as mainCutAt} from '../teardown-v12-short/timing.js';
import {createStage} from '../teardown-v12/stage.js';
import {TL, rateAt, rpmAt, slowAt, thetaAt} from './timing.js';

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

// ------------------------------------------------------------ camera: along the crank, bore upright, a slow push
const cy1 = CYL[0];
const B = BANK.L;
const S0 = TL.dissolve[0];
const S1 = TL.dissolve[1];
const boreCam = (t) => {
  const u = t - 1.2; // the push and its timing as before the dissolve was added in front
  const push = smoother(u / 6);
  const sh = clamp01((rpmAt(t) - 9000) / 4000) * 0.25;
  const mid = (E.r + E.rod) * 0.75; // aim at the middle of the stroke, up the bore
  return {
    tx: mid * B.b[0] * 0.001,
    ty: mid * B.b[1] * 0.001,
    tz: cy1.z * 0.001,
    az: (mix(34, 26, push) + sh * Math.sin(t * 61.3)) * D2R,
    el: (mix(12, 6, push) + sh * Math.sin(t * 47.9)) * D2R,
    d: mix(1.32, 1.08, push),
    sy: -85,
    up: [B.b[0], B.b[1], 0],
  };
};
const MAIN = mainCamAt(SPLIT);
const camAt = (t) => {
  const b = boreCam(t);
  const k = smoother((t - S0) / (S1 + 0.4 - S0));
  if (k >= 1) return b;
  const o = {};
  for (const key of ['tx', 'ty', 'tz', 'az', 'el', 'd', 'sy']) o[key] = mix(MAIN[key], b[key], k);
  o.up = [0, 1, 2].map((j) => mix(MAIN.up[j], b.up[j], k));
  return o;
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
.cv .pan{position:absolute;left:48px;right:96px;top:938px;text-align:left}
.cv .rpm{font:800 84px Inter,sans-serif;letter-spacing:-.02em;font-variant-numeric:tabular-nums;line-height:1}
.cv .lab{font:600 23px 'JetBrains Mono',monospace;letter-spacing:.14em;color:rgba(21,21,21,.6)}
.cv .meter{height:7px;background:rgba(21,21,21,.12);margin:10px 0 16px;width:100%}
.cv .meter div{height:7px;background:#e3172c}
.cv .row{display:flex;gap:26px}
.cv .row .v{font:800 34px Inter,sans-serif;font-variant-numeric:tabular-nums}
.cv .slow{position:absolute;left:48px;top:892px;font:700 23px 'JetBrains Mono',monospace;letter-spacing:.14em;color:#e3172c}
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
      <div class="row"><div><div class="v" data-k="v"></div><div class="lab">MEAN PISTON M/S</div></div><div><div class="v" data-k="r"></div><div class="lab">REVERSALS/S</div></div></div></div>`;
  app.appendChild(ov);
  const fit = () => (ov.style.transform = `scale(${innerWidth / W})`);
  addEventListener('resize', fit);
  fit();
  const q = (s) => ov.querySelector(s);
  return {band: q('.band'), cap: q('.cap'), k: q('.cap .k'), m: q('.cap .m'), stk: q('.stk'), stkName: q('.stk span'), stkSub: q('.stk i'), slow: q('.slow'), pan: q('.pan'), rpm: q('.rpm'), meter: q('.meter div'), v: q('[data-k=v]'), r: q('[data-k=r]')};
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
    // the scene opens on the main film's last frame (the whole engine cut open, stopped) and dissolves to cylinder 1:
    // everything else fades out while the assemblies drift off, and a glass bore, rings and a head cap fade in
    const bankParts = Object.values(eng.banks).flatMap((b) => [b.blk, b.head, b.cover, b.intake, b.exhaust]);
    const fadeShell = makeFader([...bankParts, ...Object.values(eng.parts)]);
    const others = eng.cyl.filter((_, i) => i > 0);
    const fadeOthers = makeFader(others.flatMap((c) => [c.pst, c.rod]), (o) => others.some((c) => c.glow === o));
    const fadeCrank = makeFader(eng.crank.children.filter((_, i) => i !== 7)); // the front throw stays
    // gunmetal webs here: in the close-up a near-black counterweight blurs into a hole behind the glass bore
    // (they go back to black over the last seconds, to match the all-twelve scene that follows)
    const webs = [];
    const WEB_LIGHT = new THREE.Color('#6b6f76');
    const WEB_DARK = new THREE.Color('#202227');
    eng.crank.traverse((o) => {
      if (o.isMesh && o.material.color && o.material.color.getHexString() === '202227') {
        o.material = o.material.clone();
        o.material.color.copy(WEB_LIGHT);
        webs.push(o.material);
      }
    });
    let shade = null;
    st.scene.traverse((o) => {
      if (o.material && o.material.isShadowMaterial) shade = o;
    });
    const glass = new THREE.MeshPhysicalMaterial({color: '#ffffff', roughness: 0.05, metalness: 0, transparent: true, opacity: 0.18, depthWrite: false, side: THREE.DoubleSide, envMapIntensity: 1.6});
    const ink = new THREE.MeshPhysicalMaterial({color: '#16171a', roughness: 0.42, metalness: 0.25, clearcoat: 0.55});
    const g = eng.cyl[0].g;
    const bore = new THREE.Group();
    g.add(bore);
    const liner = new THREE.Mesh(new THREE.CylinderGeometry(E.bore / 2 + 2.5, E.bore / 2 + 2.5, 112, 64, 1, true), glass);
    liner.position.y = DECK - 56;
    liner.renderOrder = 3;
    bore.add(liner);
    for (const y of [DECK - 112, DECK]) {
      const ring = new THREE.Mesh(new THREE.TorusGeometry(E.bore / 2 + 3.5, 2.6, 12, 64), ink);
      ring.rotation.x = Math.PI / 2;
      ring.position.y = y;
      bore.add(ring);
    }
    const dome = new THREE.Mesh(new THREE.CylinderGeometry(E.bore / 2 + 3, E.bore / 2 + 3, 14, 64), ink);
    dome.position.y = DECK + 7;
    bore.add(dome);
    const plug = new THREE.Mesh(new THREE.CylinderGeometry(6, 6, 34, 20), new THREE.MeshPhysicalMaterial({color: '#f3f0ea', roughness: 0.35, clearcoat: 0.6}));
    plug.position.y = DECK + 30;
    bore.add(plug);
    const fadeBore = makeFader([bore]);
    const CUT = mainCutAt(SPLIT); // the main film's section plane at the split

    const ui = createOverlay(document.getElementById('app'));
    return {
      resize,
      render(t) {
        const th = thetaAt(t);
        const rpm = rpmAt(t);
        // the dissolve: out goes everything but cylinder 1, in comes its glass bore
        const kOut = smoother((t - S0 - 0.3) / (S1 - S0 - 0.6));
        const kIn = smoother((t - S0 - 1.2) / (S1 - S0 - 1.0));
        fadeShell(1 - kOut);
        fadeOthers(1 - kOut);
        fadeCrank(1 - smoother((t - S0 - 0.6) / (S1 - S0 - 0.6)));
        fadeBore(kIn);
        if (shade) shade.material.opacity = 0.3 * (1 - kOut);
        const drift = smoother((t - S0 - 0.2) / (S1 - S0)) * 0.9;
        const ex = {head: drift, cover: drift, intake: drift, exhaust: drift, sump: drift, front: drift};
        // the charges: the other eleven fade with their cylinders; cylinder 1's fades too and comes back when it catches
        others.forEach((c) => (c.gain = 1 - kOut));
        eng.cyl[0].gain = t >= TL.catch ? 1 : 1 - kOut;
        // a charge at zero opacity still lands in the AO pass as a ghost: collapse it once it is gone
        eng.cyl.forEach((c) => c.glow.scale.setScalar(c.gain > 0.01 ? 1 : 1e-6));
        st.blur(blurSamples(rateAt(t)), (f) => st.frame(thetaAt(t - (f * 0.5) / 30), ex, CUT, camAt(t)));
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
        const wk = smoother((t - TL.duration + 1.8) / 1.6);
        for (const m of webs) m.color.lerpColors(WEB_LIGHT, WEB_DARK, wk);
        const panOp = smoother((t - S1 + 1.2) / 0.6) * (1 - smoother((t - TL.duration + 0.35) / 0.35));
        ui.pan.style.opacity = panOp;
        ui.slow.style.opacity = panOp;
        const p = psi(0, th);
        const [nm, sub] = STROKE_NAME[Math.floor(p / 180) % 4];
        ui.stkName.textContent = nm;
        ui.stkSub.textContent = sub;
        ui.stk.style.opacity = so;
        ui.stk.style.color = nm === 'POWER' ? '#e3172c' : '#151515';
        // readouts: real speed
        // mean piston speed: two strokes a turn (a steady number, unlike the instantaneous one at 13,000 rpm)
        const v = (2 * 2 * E.r * rpm) / 60 / 1000;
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
