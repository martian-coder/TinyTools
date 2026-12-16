// V12 "all twelve together", a 20 s insert for the vertical Short, cut in right after the one-cylinder spin-up. It
// opens on cylinder 1 alone in its glass bore (the spin-up's last framing), pulls back to the whole bottom end, then
// the other eleven cylinders join one at a time in firing order at 4,000 rpm, and all twelve rev to 13,000.
// The picture slows the crank once it is too fast to see and says by how much; every readout uses the real speed.
// timeline.json drives the picture and twelve_sound.py. A pure function of t.
import {runSim} from 'teardown-kit/runtime.js';
import * as THREE from 'three';
import {BANK, CYL, DECK, E, ORDER, blurSamples} from '../teardown-v12/kin.js';
import {makeFader} from '../teardown-v12/fade.js';
import {SPLIT, camAt as mainCamAt, cutAt as mainCutAt} from '../teardown-v12-short/timing.js';
import {createStage} from '../teardown-v12/stage.js';
import {TL, rateAt, rpmAt, slowAt, thetaAt} from './timing.js';

const W = 720;
const H = 1280;
const DEFAULTS = {duration: TL.duration, fps: 30, theme: 'light', hud: {enabled: false, title: 'v12t', subtitle: ''}, director: {enabled: false}, watermark: ''};
const D2R = Math.PI / 180;
const V3 = THREE.Vector3;
const clamp01 = (x) => Math.min(1, Math.max(0, x));
const smoother = (x) => {
  const u = clamp01(x);
  return u * u * u * (u * (u * 6 - 15) + 10);
};
const expoOut = (x) => (x >= 1 ? 1 : 1 - Math.pow(2, -10 * clamp01(x)));
const mix = (a, b, k) => a + (b - a) * k;

// ------------------------------------------------------------ who is firing: cylinder 1 from the start, then ORDER
// join time of each cylinder (index 0..11); ORDER[0] is cylinder 1
const JOIN = new Array(12).fill(0);
ORDER.forEach((c, j) => (JOIN[c - 1] = j === 0 ? -1 : TL.joinStart + (j - 1) * TL.joinGap));
const ghostAt = (t) => smoother((t - 0.7) / 1.5); // 0 at the cut (cylinder 1 alone), ghosts in by 2.2 s
const activeAt = (i, t) => (JOIN[i] < 0 ? 1 : smoother((t - JOIN[i]) / TL.joinRamp));
const firingCount = (t) => JOIN.filter((j) => j < 0 || t >= j + TL.joinRamp * 0.5).length;

// ------------------------------------------------------------ camera
const cy1 = CYL[0];
const B = BANK.L;
const mid = (E.r + E.rod) * 0.75;
// the spin-up's last framing (its camAt at t=24: push 1, no shake)
const OPEN = {tx: mid * B.b[0] * 0.001, ty: mid * B.b[1] * 0.001, tz: cy1.z * 0.001, az: 26, el: 6, d: 1.08, sy: -85, up: [B.b[0], B.b[1], 0]};
const KEYS = [
  {t: 2.6, tx: 0, ty: 0.085, tz: 0, az: 34, el: 24, d: 2.35, sy: -40, up: [0, 1, 0]},
  {t: 11.0, tx: 0, ty: 0.085, tz: 0, az: 50, el: 20, d: 2.3, sy: -40, up: [0, 1, 0]},
  {t: 15.0, tx: 0, ty: 0.09, tz: 0.02, az: 44, el: 15, d: 1.85, sy: -40, up: [0, 1, 0]},
  {t: 17.2, tx: 0, ty: 0.09, tz: 0.02, az: 40, el: 14, d: 1.8, sy: -40, up: [0, 1, 0]},
  {t: 20.0, tx: 0, ty: 0.085, tz: 0, az: 36, el: 18, d: 2.2, sy: -40, up: [0, 1, 0]},
  {t: 22.0, tx: 0, ty: 0.085, tz: 0, az: 34, el: 18, d: 2.2, sy: -40, up: [0, 1, 0]},
];
const lerpKey = (a, b, k) => {
  const o = {};
  for (const key of ['tx', 'ty', 'tz', 'az', 'el', 'd', 'sy']) o[key] = mix(a[key], b[key], k);
  o.up = [0, 1, 2].map((j) => mix(a.up[j], b.up[j], k));
  return o;
};
const camAt = (t) => {
  let o;
  if (t < KEYS[0].t) o = lerpKey(OPEN, KEYS[0], smoother((t - TL.pullback[0]) / (TL.pullback[1] - TL.pullback[0])));
  else {
    let i = 0;
    while (i < KEYS.length - 2 && t >= KEYS[i + 1].t) i++;
    o = lerpKey(KEYS[i], KEYS[i + 1], smoother((t - KEYS[i].t) / (KEYS[i + 1].t - KEYS[i].t)));
  }
  const sh = clamp01((rpmAt(t) - 9000) / 4000) * 0.3;
  o.az = (o.az + sh * (Math.sin(t * 61.3) * 0.6 + Math.sin(t * 37.1) * 0.4)) * D2R;
  o.el = (o.el + sh * (Math.sin(t * 53.7) * 0.6 + Math.sin(t * 29.3) * 0.4)) * D2R;
  // the rebuild: fly to the main film's camera at the split, where the main film takes over
  const k = smoother((t - TL.rebuild[0]) / (TL.rebuild[1] - TL.rebuild[0]));
  if (k > 0) {
    for (const key of ['tx', 'ty', 'tz', 'az', 'el', 'd', 'sy']) o[key] = mix(o[key], MAIN[key], k);
    o.up = [0, 1, 2].map((j) => mix(o.up[j], MAIN.up[j], k));
  }
  return o;
};
const MAIN = mainCamAt(SPLIT);
const CUT = mainCutAt(SPLIT);

// ------------------------------------------------------------ overlay (the spin-up's style)
const CSS = `
.tv{position:absolute;left:0;top:0;width:${W}px;height:${H}px;transform-origin:0 0;pointer-events:none;color:#151515;font-family:Inter,sans-serif;text-align:left}
.tv .band{position:absolute;left:0;top:0;width:100%;height:430px;background:linear-gradient(rgba(236,237,239,.94) 0%,rgba(236,237,239,.86) 55%,rgba(236,237,239,0) 100%)}
.tv .cap{position:absolute;left:48px;right:48px;top:150px;text-align:left}
.tv .cap .bar{width:56px;height:5px;background:#e3172c;margin-bottom:18px}
.tv .cap .k{font:600 24px 'JetBrains Mono',monospace;letter-spacing:.16em;color:#e3172c}
.tv .cap .m{font-weight:800;font-size:58px;line-height:1.04;letter-spacing:-.015em;margin-top:10px}
.tv .cap .m.sm{font-size:48px}
.tv .slow{position:absolute;left:48px;top:892px;font:700 23px 'JetBrains Mono',monospace;letter-spacing:.14em;color:#e3172c}
.tv .pan{position:absolute;left:48px;right:96px;top:938px;text-align:left}
.tv .big{font:800 84px Inter,sans-serif;letter-spacing:-.02em;font-variant-numeric:tabular-nums;line-height:1}
.tv .lab{font:600 23px 'JetBrains Mono',monospace;letter-spacing:.14em;color:rgba(21,21,21,.6)}
.tv .meter{height:7px;background:rgba(21,21,21,.12);margin:10px 0 16px;width:100%}
.tv .meter div{height:7px;background:#e3172c}
.tv .row{display:flex;gap:26px}
.tv .row .v{font:800 34px Inter,sans-serif;font-variant-numeric:tabular-nums}
`;
function createOverlay(app) {
  const st = document.createElement('style');
  st.textContent = CSS;
  document.head.appendChild(st);
  const ov = document.createElement('div');
  ov.className = 'tv';
  ov.innerHTML = `<div class="band"></div><div class="cap"><div class="bar"></div><div class="k"></div><div class="m"></div></div>
    <div class="slow"></div>
    <div class="pan"><div class="big" data-k="b">0</div><div class="lab">BANGS PER SECOND</div><div class="meter"><div></div></div>
      <div class="row"><div><div class="v" data-k="n"></div><div class="lab">CYLINDERS FIRING</div></div><div><div class="v" data-k="r"></div><div class="lab">RPM</div></div></div></div>`;
  app.appendChild(ov);
  const fit = () => (ov.style.transform = `scale(${innerWidth / W})`);
  addEventListener('resize', fit);
  fit();
  const q = (s) => ov.querySelector(s);
  return {band: q('.band'), cap: q('.cap'), k: q('.cap .k'), m: q('.cap .m'), slow: q('.slow'), pan: q('.pan'), b: q('[data-k=b]'), meter: q('.meter div'), n: q('[data-k=n]'), r: q('[data-k=r]')};
}
// captions: 0.3 s smoother fade in (or none, for the one carried over the cut), 0.22 s out; a 28 px expo-out rise
const showAt = (t, a, b, noIn = false) => {
  if (t < a || t > b) return {op: 0, y: 0};
  const inn = noIn ? 1 : expoOut((t - a) / 0.45);
  const fin = noIn ? 1 : smoother((t - a) / 0.3);
  return {op: Math.min(fin, clamp01((b - t) / 0.22)), y: (1 - inn) * 28};
};

export function makeTwelve() {
  return async ({canvas, capture}) => {
    const st = createStage({canvas, fov: 34});
    const resize = () => st.resize(W, H, capture ? devicePixelRatio || 1 : Math.min(devicePixelRatio || 1, 2));
    resize();
    const eng = st.eng;
    // the bottom end only: pistons, rods, the whole crank; block, heads, covers, intake, exhaust, sump, front hidden
    const bankParts = Object.values(eng.banks).flatMap((b) => [b.blk, b.head, b.cover, b.intake, b.exhaust]);
    const fadeShell = makeFader([...bankParts, ...Object.values(eng.parts)]);
    let shade = null;
    st.scene.traverse((o) => {
      if (o.material && o.material.isShadowMaterial) shade = o;
    });
    // every cylinder gets its own materials so it can be ghosted until it joins; plus a glass bore, rings and a cap
    const glassBase = 0.18;
    const ink = new THREE.MeshPhysicalMaterial({color: '#16171a', roughness: 0.42, metalness: 0.25, clearcoat: 0.55});
    const cyl = eng.cyl.map((c) => {
      const mats = [];
      const own = (mesh) => {
        if (!mesh.material) return;
        mesh.material = mesh.material.clone();
        mats.push(mesh.material);
      };
      const solids = [];
      c.pst.traverse((o) => {
        if (o !== c.glow && o.material) {
          own(o);
          solids.push(o);
        }
      });
      own(c.rod);
      solids.push(c.rod);
      const glass = new THREE.MeshPhysicalMaterial({color: '#ffffff', roughness: 0.05, metalness: 0, transparent: true, opacity: glassBase, depthWrite: false, side: THREE.DoubleSide, envMapIntensity: 1.6});
      const liner = new THREE.Mesh(new THREE.CylinderGeometry(E.bore / 2 + 2.5, E.bore / 2 + 2.5, 112, 48, 1, true), glass);
      liner.position.y = DECK - 56;
      liner.renderOrder = 3;
      c.g.add(liner);
      const inkM = ink.clone();
      const parts = [];
      for (const y of [DECK - 112, DECK]) {
        const ring = new THREE.Mesh(new THREE.TorusGeometry(E.bore / 2 + 3.5, 2.6, 10, 48), inkM);
        ring.rotation.x = Math.PI / 2;
        ring.position.y = y;
        c.g.add(ring);
        parts.push(ring);
      }
      mats.push(inkM);
      return {c, mats, glass, ink: inkM, rings: parts, liner, all: [...parts, liner, ...solids]};
    });
    // ghost a cylinder: its solid parts fade to 12% (transparent only while fading, so it sorts as solid when on)
    const setActive = (k, a, gh) => {
      const o = mix(0.12 * gh, 1, a);
      for (const m of k.mats) {
        const tr = o < 0.995;
        if (m.transparent !== tr) {
          m.transparent = tr;
          m.depthWrite = !tr;
          m.needsUpdate = true;
        }
        m.opacity = o;
      }
      k.glass.opacity = glassBase * mix(0.25 * gh, 1, a);
      for (const m of k.all) m.visible = o > 0.004;
    };
    // cylinder 1's head cap and plug, as the spin-up ended
    const domeMat = new THREE.MeshPhysicalMaterial({color: '#16171a', roughness: 0.42, metalness: 0.25, clearcoat: 0.55, transparent: false});
    const dome1 = new THREE.Group();
    const dm = new THREE.Mesh(new THREE.CylinderGeometry(E.bore / 2 + 3, E.bore / 2 + 3, 14, 48), domeMat);
    dm.position.y = DECK + 7;
    const pl = new THREE.Mesh(new THREE.CylinderGeometry(6, 6, 34, 20), domeMat);
    pl.position.y = DECK + 30;
    dome1.add(dm, pl);
    eng.cyl[0].g.add(dome1);
    // the spin-up ended with only the front crank throw: the rest of the crank fades in with the ghosts
    const crankFade = [];
    eng.crank.children.forEach((ch, i) => {
      if (i === 7) return; // the front throw stays solid
      ch.traverse((o) => {
        if (!o.material) return;
        o.material = o.material.clone();
        crankFade.push(o);
      });
    });
    const upV = new V3();
    const ui = createOverlay(document.getElementById('app'));
    return {
      resize,
      render(t) {
        const th = thetaAt(t);
        const rpm = rpmAt(t);
        const cam = camAt(t);
        st.camera.up.copy(upV.set(cam.up[0], cam.up[1], cam.up[2]).normalize());
        const gh = ghostAt(t);
        cyl.forEach((k, i) => setActive(k, activeAt(i, t), gh));
        // the rebuild into the main film: the glass bores go, the engine comes back round the running bottom end
        const kb = smoother((t - TL.rebuild[0]) / (TL.rebuild[1] - TL.rebuild[0]));
        const kShell = smoother((t - TL.rebuild[0] - 0.3) / (TL.rebuild[1] - TL.rebuild[0] - 0.3));
        if (kb > 0)
          for (const k of cyl) {
            k.glass.opacity *= 1 - kb;
            k.liner.visible = kb < 0.99;
            k.ink.transparent = true;
            k.ink.opacity = 1 - kb;
            for (const r of k.rings) r.visible = kb < 0.99;
          }
        fadeShell(kShell);
        if (shade) shade.material.opacity = 0.3 * kShell;
        const back = (1 - smoother((t - TL.rebuild[0]) / (TL.rebuild[1] - TL.rebuild[0] - 0.15))) * 0.9;
        const ex = {head: back, cover: back, intake: back, exhaust: back, sump: back, front: back};
        const cf = smoother((t - 0.5) / 1.3);
        for (const o of crankFade) {
          const tr = cf < 0.995;
          if (o.material.transparent !== tr) {
            o.material.transparent = tr;
            o.material.depthWrite = !tr;
            o.material.needsUpdate = true;
          }
          o.material.opacity = cf;
          o.visible = cf > 0.004;
        }
        // a cylinder that is not firing yet must not glow: the engine re-decides visibility inside frame(), so
        // collapse its glow tube before the render instead
        eng.cyl.forEach((c, i) => c.glow.scale.setScalar(activeAt(i, t) > 0.5 ? 1 : 1e-4));
        // cylinder 1's head cap (the spin-up's look) fades away during the pullback so the crowns read from above
        domeMat.opacity = 1 - smoother((t - 0.6) / 1.4);
        domeMat.transparent = domeMat.opacity < 0.995;
        dome1.visible = domeMat.opacity > 0.004;
        // cut plane 4 m away: nothing clipped, but the engine counts it as the section and lets the firing glow
        st.blur(blurSamples(rateAt(t)), (f) => st.frame(thetaAt(t - (f * 0.5) / 30), ex, CUT, cam));
        const panOp = smoother(t / 0.35) * (1 - smoother((t - TL.rebuild[0]) / 0.5));
        ui.pan.style.opacity = panOp;
        ui.slow.style.opacity = panOp;
        // caption
        const c = TL.captions.find(([a, b]) => t >= a && t <= b);
        if (c) {
          const s = showAt(t, c[0], c[1], !!c[4]);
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
        // readouts: real numbers. A four-stroke cylinder fires once every two turns: rpm / 120 bangs a second
        const n = firingCount(t);
        const bangs = (n * rpm) / 120;
        ui.b.textContent = Math.round(bangs).toLocaleString('en-US');
        ui.meter.style.width = `${clamp01(bangs / 1300) * 100}%`;
        ui.n.textContent = `${n} / 12`;
        ui.r.textContent = (Math.round(rpm / 50) * 50).toLocaleString('en-US');
        const slow = slowAt(t);
        ui.slow.textContent = slow < 1.05 ? 'REAL SPEED' : `SHOWN ${Math.round(slow)}× SLOWER`;
        return {};
      },
    };
  };
}

runSim(DEFAULTS, makeTwelve());
