// V12 teardown, a 10-second film. The engine runs on the pale studio from the first frame; at 3 s it comes apart
// along its own axes with a label on every assembly, closes up again, and the section plane sweeps in so the pistons,
// rods and crank are seen working, each cylinder flashing as it fires. A pure function of t.
import {runSim} from 'teardown-kit/runtime.js';
import * as THREE from 'three';
import {BANK, CYL, DECK, DISPLACEMENT_CC, E, ORDER, throwZ} from './kin.js';
import {bankPt} from './engine.js';
import {createStage} from './stage.js';

export const DURATION = 10;
const DEFAULTS = {duration: DURATION, fps: 60, theme: 'light', hud: {enabled: false, title: 'v12', subtitle: ''}, director: {enabled: false}, watermark: ''};
const D2R = Math.PI / 180;
const V3 = THREE.Vector3;
const clamp01 = (x) => Math.min(1, Math.max(0, x));
// cubic-bezier(0.65, 0, 0.35, 1) for state to state, close enough as a smootherstep
const inout = (x) => {
  const u = clamp01(x);
  return u * u * u * (u * (u * 6 - 15) + 10);
};
// cubic-bezier(0.16, 1, 0.3, 1) for entrances, as an expo-out
const enter = (x) => (x >= 1 ? 1 : 1 - Math.pow(2, -10 * clamp01(x)));
const ramp = (a, b, t) => inout((t - a) / (b - a));
const mix = (a, b, k) => a + (b - a) * k;

// ------------------------------------------------------------ the script
const BEAT = {explode: [3.0, 4.6], hold: 5.5, close: [5.5, 6.6], cut: [6.3, 7.4]};
// crank: 240° a second on screen (a slowed 12,000 rpm would only blur)
const thetaAt = (t) => 30 + 240 * t;
const explodeAt = (t) => ramp(...BEAT.explode, t) * (1 - ramp(...BEAT.close, t));
const cutAt = (t) => mix(5000, 130, ramp(...BEAT.cut, t)); // plane z in mm; 5000 = off
// camera keys: hero 3/4 front-left (the reference photo's angle) -> wider for the explode -> close on the section
const KEYS = [
  {t: 0, tx: 0, ty: 0.1, tz: -0.04, az: 38, el: 15, d: 2.15},
  {t: 3.0, tx: 0, ty: 0.1, tz: -0.04, az: 31, el: 16, d: 2.0},
  {t: 4.6, tx: 0, ty: 0.12, tz: -0.04, az: 44, el: 22, d: 2.75},
  {t: 6.0, tx: 0, ty: 0.12, tz: -0.04, az: 44, el: 21, d: 2.7},
  {t: 7.6, tx: 0.02, ty: 0.15, tz: -0.02, az: 30, el: 14, d: 2.0},
  {t: 10, tx: 0.02, ty: 0.15, tz: -0.02, az: 24, el: 12, d: 1.88},
];
const camAt = (t) => {
  let i = 0;
  while (i < KEYS.length - 2 && t >= KEYS[i + 1].t) i++;
  const a = KEYS[i];
  const b = KEYS[i + 1];
  // the hold segments drift linearly, the moves ease
  const u = clamp01((t - a.t) / (b.t - a.t));
  const k = i === 0 || i === KEYS.length - 2 ? u : inout(u);
  const o = {};
  for (const key of ['tx', 'ty', 'tz', 'az', 'el', 'd']) o[key] = mix(a[key], b[key], k);
  o.az *= D2R;
  o.el *= D2R;
  return o;
};

// ------------------------------------------------------------ overlay
const CSS = `
.ov{position:absolute;left:0;top:0;width:1600px;height:900px;transform-origin:0 0;pointer-events:none;font-family:Inter,sans-serif;color:#151515}
.ov .t1{position:absolute;left:64px;top:52px;font-size:46px;font-weight:700;letter-spacing:-0.01em}
.ov .t1 b{color:#e3172c;font-weight:700}
.ov .t2{position:absolute;left:66px;top:112px;font:500 15px 'JetBrains Mono',monospace;letter-spacing:0.14em;color:rgba(21,21,21,.6)}
.ov .bar{position:absolute;left:64px;top:38px;width:44px;height:4px;background:#e3172c}
.ov .lab{position:absolute;font:600 15px 'JetBrains Mono',monospace;letter-spacing:0.12em;white-space:nowrap;background:rgba(243,242,238,.92);padding:7px 11px;border-left:3px solid #151515}
.ov .lab i{display:block;font-style:normal;font-weight:500;font-size:12.5px;color:rgba(21,21,21,.55);letter-spacing:.1em;margin-top:3px}
.ov .lab.hot{border-left-color:#e3172c}
.ov svg{position:absolute;left:0;top:0}
.ov .fo{position:absolute;right:64px;bottom:56px;text-align:right;font:500 13px 'JetBrains Mono',monospace;letter-spacing:.14em;color:rgba(21,21,21,.55)}
.ov .fo .row{margin-top:10px;display:flex;gap:7px;justify-content:flex-end}
.ov .fo .c{width:30px;height:30px;border-radius:50%;border:1.5px solid rgba(21,21,21,.35);display:flex;align-items:center;justify-content:center;font:600 12px 'JetBrains Mono',monospace;color:#151515;background:rgba(243,242,238,.9)}
.ov .fo .c.on{background:#e3172c;border-color:#e3172c;color:#fff}
`;
function createOverlay(app) {
  const st = document.createElement('style');
  st.textContent = CSS;
  document.head.appendChild(st);
  const ov = document.createElement('div');
  ov.className = 'ov';
  ov.innerHTML = `<div class="bar"></div><div class="t1">V12 <b>·</b> 60° <b>·</b> ${Math.round(DISPLACEMENT_CC).toLocaleString('en-US')} cc</div>
    <div class="t2">BORE ${E.bore} × STROKE ${E.r * 2} MM · AFTER HONDA RA121E, 1991</div>
    <svg width="1600" height="900"></svg>
    <div class="fo"><div>FIRING ORDER · ONE POWER STROKE EVERY 60°</div><div class="row">${ORDER.map((c) => `<div class="c" data-c="${c}">${c}</div>`).join('')}</div></div>`;
  app.appendChild(ov);
  const svg = ov.querySelector('svg');
  const fo = ov.querySelector('.fo');
  const chips = [...fo.querySelectorAll('.c')];
  const labels = [];
  const label = (title, sub, hot = false) => {
    const el = document.createElement('div');
    el.className = 'lab' + (hot ? ' hot' : '');
    el.innerHTML = `${title}${sub ? `<i>${sub}</i>` : ''}`;
    ov.appendChild(el);
    const line = document.createElementNS('http://www.w3.org/2000/svg', 'polyline');
    line.setAttribute('fill', 'none');
    line.setAttribute('stroke', hot ? '#e3172c' : '#151515');
    line.setAttribute('stroke-width', '1.4');
    const dot = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
    dot.setAttribute('r', '4');
    dot.setAttribute('fill', hot ? '#e3172c' : '#151515');
    svg.append(line, dot);
    const L = {el, line, dot};
    labels.push(L);
    return L;
  };
  const fit = () => (ov.style.transform = `scale(${innerWidth / 1600})`);
  addEventListener('resize', fit);
  fit();
  // place a label at (lx, ly) with a leader to the anchor pixel; op 0..1
  const place = (L, anchor, lx, ly, op) => {
    const show = anchor && op > 0.01;
    for (const n of [L.el, L.line, L.dot]) n.style.opacity = show ? op : 0;
    if (!show) return;
    L.el.style.left = `${lx}px`;
    L.el.style.top = `${ly}px`;
    const w = L.el.offsetWidth;
    const h = L.el.offsetHeight;
    const ex = anchor[0] < lx ? lx : lx + w;
    const ey = ly + h / 2;
    const kx = ex + (anchor[0] < lx ? -24 : 24);
    L.line.setAttribute('points', `${ex},${ey} ${kx},${ey} ${anchor[0]},${anchor[1]}`);
    L.dot.setAttribute('cx', anchor[0]);
    L.dot.setAttribute('cy', anchor[1]);
  };
  return {svg, chips, fo, label, place};
}

export function makeFilm() {
  return async ({canvas, capture}) => {
    const st = createStage({canvas});
    const resize = () => st.resize(1600, 900, capture ? devicePixelRatio || 1 : Math.min(devicePixelRatio || 1, 2));
    resize();
    const ui = createOverlay(document.getElementById('app'));
    const eng = st.eng;
    // anchors in engine millimetres, read from the posed (exploded) assemblies each frame
    const L = {
      cover: ui.label('CAM COVERS', 'DOHC · 4 VALVES / CYL'),
      trumpet: ui.label('INTAKE TRUMPETS ×12', 'ONE PER CYLINDER'),
      exhaust: ui.label('6-INTO-1 HEADERS', 'ONE COLLECTOR PER BANK'),
      sump: ui.label('DRY SUMP', 'SCAVENGE PUMP STACK'),
      front: ui.label('TIMING COVER', 'GEAR-DRIVEN CAMS'),
      piston: ui.label('PISTON & ROD', `${E.bore} MM BORE · ${E.r * 2} MM STROKE`, true),
      crank: ui.label('SIX-THROW CRANK', 'THROWS 120° APART · 2 RODS PER PIN'),
    };
    const world = (o, p) => o.localToWorld(p.clone().multiplyScalar(1)).divideScalar(0.001);
    return {
      resize,
      render(t) {
        const th = thetaAt(t);
        const ex = explodeAt(t);
        const cut = cutAt(t);
        const cam = camAt(t);
        st.frame(th, ex, cut, cam);
        // labels: the five assemblies during the explode, the internals once the section is in
        const opA = enter((t - BEAT.explode[0] - 0.9) / 0.5) * (1 - ramp(BEAT.close[0] - 0.1, BEAT.close[0] + 0.3, t));
        const opB = enter((t - BEAT.cut[1] + 0.2) / 0.5);
        const bL = eng.banks.L;
        const bR = eng.banks.R;
        const P = (o, x, y, z) => st.project(world(o, new V3(x, y, z)));
        ui.place(L.cover, P(bL.cover, 0, DECK + 112, 120), 1180, 150, opA);
        ui.place(L.trumpet, P(bR.intake, 0, 0, 0) && st.project(world(bR.intake, new V3(-52, DECK + 270, throwZ(1) - 10))), 250, 250, opA);
        ui.place(L.exhaust, P(bL.exhaust, 0, 0, 0) && st.project(world(bL.exhaust, new V3(250, -40, -150))), 1240, 560, opA);
        ui.place(L.sump, P(eng.parts.sump, 0, -112, 100), 360, 760, opA);
        ui.place(L.front, P(eng.parts.front, -60, 120, eng.LEN / 2 + 30), 200, 470, opA);
        // the piston of cylinder 1 and the crank's front throw, in the section
        const c1 = eng.cyl[0];
        ui.place(L.piston, st.project(world(c1.pst, new V3(0, 10, 0))), 1170, 250, opB);
        ui.place(L.crank, st.project(world(eng.crank, new V3(0, 0, throwZ(0)))), 1150, 640, opB);
        // firing order chips: the cylinder in its first 60° after ignition is lit
        const fireNow = ORDER.find((c) => {
          const p = ((th - 0) % 720 + 720) % 720;
          void p;
          return false;
        });
        void fireNow;
        const lit = CYL.map((cy, i) => i).filter((i) => eng.cyl[i].glow.visible && eng.cyl[i].glow.material.opacity > 0.35).map((i) => i + 1);
        ui.chips.forEach((c) => c.classList.toggle('on', lit.includes(Number(c.dataset.c))));
        ui.fo.style.opacity = opB;
        void BANK;
        void bankPt;
        return {};
      },
    };
  };
}

runSim(DEFAULTS, makeFilm());
