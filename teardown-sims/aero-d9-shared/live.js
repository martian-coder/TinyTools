// AERO-D9 as a page you drive: the film's disc, studio and console in real time. Every button appends an event to
// the page's own operation log and kin.program() reads that log exactly as the film reads timeline.json, so the live
// page and the film cannot disagree. ASSEMBLIES isolate CORE, HULL, COILS or THRUSTERS (the rest ghost; click again to
// release), DISPLAY toggles labels, the hydraulic cutaway, the 7-layer exploded view and a turntable, the play button
// pauses the clock, the operation log scrubs the tour. Orbit with a drag, zoom on the wheel. Left alone it plays the
// film's script as an auto tour with the operator's cursor, looped; any click, drag, wheel or key hands control to the
// visitor and 25 s of quiet hands it back.
import {warmComposer} from '../kit/warm.js';
import {ASSY, createConsole, DISPLAY} from './console.js';
import {camAt, DURATION, EVENTS, frameState, makeCallouts, makeCursor, opLine} from './film.js';
import {isolateAt, toggleK} from './kin.js';
import {createDiscStage} from './stage.js';

const W = 1600;
const H = 900;
const IDLE = 25;
const D2R = Math.PI / 180;
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const smoother = (x) => {
  const u = clamp(x, 0, 1);
  return u * u * u * (u * (u * 6 - 15) + 10);
};
const ss = (a, b, t) => smoother((t - a) / (b - a));
const wrap = (d) => ((((d + 180) % 360) + 360) % 360) - 180;

const CSS = (top) => `
html,body{background:#F6F4EF;overflow:hidden}
#app{position:absolute!important;inset:auto!important;left:0;top:0;width:${W}px;height:${H}px;transform-origin:0 0}
#gl{touch-action:none;cursor:grab}
#gl.drag{cursor:grabbing}
.bt{pointer-events:auto;cursor:pointer}
.bt:hover{filter:brightness(.96)}
.hit{position:absolute;pointer-events:auto;cursor:ew-resize}
.tourchip{position:absolute;right:41px;top:150px;display:flex;align-items:center;gap:7px;height:22px;padding:0 11px;border:1px solid #d6d3cc;border-radius:4px;background:rgba(250,249,246,.95);color:#1e1f22;font:600 9.6px Inter,sans-serif;letter-spacing:1.3px;white-space:nowrap;cursor:pointer;pointer-events:auto}
.tourchip i{display:block;width:6px;height:6px;border-radius:50%;background:#F2542D}
.tourchip.on i{animation:blink 1.2s steps(2) infinite}
@keyframes blink{50%{opacity:.15}}
.keys{position:absolute;left:800px;top:786px;transform:translateX(-50%);font:500 9px Inter,sans-serif;letter-spacing:1.2px;color:#a9a59d;white-space:nowrap}
.turn{position:fixed;left:0;right:0;bottom:18px;text-align:center;font:600 12px/1.4 'JetBrains Mono',monospace;letter-spacing:1px;color:#8b8a86;text-transform:uppercase;display:none}
@media (orientation:portrait) and (max-width:820px){.turn{display:block}}
@media (prefers-reduced-motion:reduce){.tourchip.on i{animation:none}}
`;

export function runLive() {
  const top = Number(document.body.dataset.top || 0);
  const style = document.createElement('style');
  style.textContent = CSS(top);
  document.head.appendChild(style);
  const app = document.getElementById('app');
  const canvas = document.createElement('canvas');
  canvas.id = 'gl';
  app.appendChild(canvas);
  const st = createDiscStage({canvas});
  const ui = createConsole(app);
  ui.btn.play.classList.add('bt');
  ui.btn.play.style.position = 'absolute';
  const tourCursor = makeCursor(ui, EVENTS);
  const callouts = makeCallouts(st);

  // ------------------------------------------------------------ quality tiers (integrated GPUs drop down a tier)
  const TIERS = [
    {samples: 8, ao: true, shadow: 4096, pr: 2},
    {samples: 4, ao: false, shadow: 2048, pr: 1.5},
    {samples: 2, ao: false, shadow: 1024, pr: 1},
  ];
  const light = matchMedia('(pointer: coarse)').matches || Math.min(innerWidth, innerHeight) < 700;
  let tier = light ? 2 : 0;
  let scale = 1;
  const fit = () => {
    const h = innerHeight - top;
    scale = Math.min(innerWidth / W, h / H);
    app.style.transform = `translate(${(innerWidth - W * scale) / 2}px, ${top + (h - H * scale) / 2}px) scale(${scale})`;
    st.resize(W, H, clamp((devicePixelRatio || 1) * scale, 0.75, TIERS[tier].pr));
  };
  const applyTier = () => {
    const {pr, ...q} = TIERS[tier];
    st.setQuality(q);
    fit();
  };
  applyTier();
  addEventListener('resize', fit);
  const toStage = (cx, cy) => {
    const r = app.getBoundingClientRect();
    return [(cx - r.left) / scale, (cy - r.top) / scale];
  };
  const tourChip = document.createElement('div');
  tourChip.className = 'tourchip';
  ui.root.appendChild(tourChip);
  const keys = document.createElement('div');
  keys.className = 'keys';
  keys.textContent = 'DRAG TO ORBIT · SCROLL TO ZOOM · 1–4 ASSEMBLIES · C CUTAWAY · E EXPLODE · L LABELS · T TURNTABLE · SPACE PAUSE · H HIDES THE CONSOLE';
  ui.root.appendChild(keys);
  const note = document.createElement('div');
  note.className = 'turn';
  note.textContent = 'Turn your phone sideways for the full console';
  document.body.appendChild(note);

  // ------------------------------------------------------------ state: one program clock, one event log
  let T = 0; // wall time
  let Tp = 0; // the program clock: stops while paused
  let ev = [];
  let paused = false;
  let hidden = false;
  const off = {az: 0, el: 0, k: 1};
  let cam = null;
  let ring = {t: -9, x: 0, y: 0};
  const pulse = (k) => (ring = {t: T, x: ui.spots[k][0], y: ui.spots[k][1]});

  // ------------------------------------------------------------ the tour: the film's events, replayed on the clock
  const AP = {on: true, t0: 0};
  let lastInput = -99;
  const tourEvents = (t0) => EVENTS.map((e) => ({...e, t: e.t + t0}));
  const startTour = (at = 0) => {
    AP.on = true;
    AP.t0 = Tp - at;
    ev = tourEvents(AP.t0);
    paused = false;
    Object.assign(off, {az: 0, el: 0, k: 1});
  };
  const takeOver = () => {
    lastInput = T;
    if (!AP.on) return;
    AP.on = false;
    // keep everything the tour has done so far, so the hand-over does not jump
    ev = ev.filter((e) => e.t <= Tp);
  };
  tourChip.addEventListener('pointerdown', (e) => {
    e.stopPropagation();
    lastInput = T;
    if (AP.on) takeOver();
    else startTour();
  });
  addEventListener('pointerdown', (e) => {
    if (e.target !== tourChip && !e.target.classList.contains('hit')) takeOver();
  });

  // ------------------------------------------------------------ controls: each one is an event in the log
  const push = (op, a) => ev.push({t: Tp, op, a});
  for (const a of ASSY)
    ui.btn[a].addEventListener('click', () => {
      takeOver();
      pulse(a);
      push('isolate', isolateAt(Tp, ev).a === a ? 'hero' : a);
    });
  for (const k of DISPLAY)
    ui.btn[k].addEventListener('click', () => {
      takeOver();
      pulse(k);
      push('display', k);
    });
  ui.btn.play.addEventListener('click', () => {
    takeOver();
    pulse('play');
    paused = !paused;
  });
  // the operation log scrubs the tour: drag it and the tour jumps there and carries on
  {
    const {x: x0, w} = ui.TL;
    const d = document.createElement('div');
    d.className = 'hit';
    Object.assign(d.style, {left: `${x0 - 8}px`, top: `${ui.timeline(0)[1] - 12}px`, width: `${w + 16}px`, height: '24px'});
    const move = (e) => {
      const [x] = toStage(e.clientX, e.clientY);
      startTour(clamp((x - x0) / w, 0, 0.999) * DURATION);
      lastInput = T;
    };
    d.addEventListener('pointerdown', (e) => {
      d.setPointerCapture(e.pointerId);
      const up = () => {
        removeEventListener('pointermove', move);
        removeEventListener('pointerup', up);
      };
      addEventListener('pointermove', move);
      addEventListener('pointerup', up);
      move(e);
    });
    ui.root.appendChild(d);
  }
  addEventListener('keydown', (e) => {
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    const key = e.key.toLowerCase();
    const a = ASSY[Number(key) - 1];
    if (a) ui.btn[a].click();
    else if (key === ' ') ui.btn.play.click();
    else if (key === 'c') ui.btn.cutaway.click();
    else if (key === 'e') ui.btn.exploded.click();
    else if (key === 'l') ui.btn.labels.click();
    else if (key === 't') ui.btn.turntable.click();
    else if (key === 'h') {
      takeOver();
      hidden = !hidden;
    } else return;
    e.preventDefault();
  });
  let drag = null;
  canvas.addEventListener('pointerdown', (e) => {
    drag = {x: e.clientX, y: e.clientY};
    canvas.setPointerCapture(e.pointerId);
    canvas.classList.add('drag');
  });
  canvas.addEventListener('pointermove', (e) => {
    if (!drag) return;
    off.az -= ((e.clientX - drag.x) / scale) * 0.3;
    off.el = clamp(off.el + ((e.clientY - drag.y) / scale) * 0.2, -25, 60);
    drag = {x: e.clientX, y: e.clientY};
    lastInput = T;
  });
  const endDrag = () => {
    drag = null;
    canvas.classList.remove('drag');
  };
  canvas.addEventListener('pointerup', endDrag);
  canvas.addEventListener('pointercancel', endDrag);
  canvas.addEventListener(
    'wheel',
    (e) => {
      e.preventDefault();
      takeOver();
      off.k = clamp(off.k * Math.exp(e.deltaY * 0.0012), 0.45, 2.4);
    },
    {passive: false},
  );

  // ------------------------------------------------------------ the frame
  startTour();
  let last = performance.now();
  const perf = {n: 0, sum: 0, slow: 0, age: 0};
  const frame = (now) => {
    const dt = Math.min(0.1, Math.max(0, (now - last) / 1000));
    last = now;
    T += dt;
    if (tier < TIERS.length - 1) {
      perf.age += dt;
      if (perf.age > 0.6) {
        perf.sum += dt;
        perf.n++;
        if (perf.sum >= 0.5 && perf.n >= 6) {
          perf.slow = perf.sum / perf.n > 0.022 ? perf.slow + 1 : 0;
          perf.sum = 0;
          perf.n = 0;
          if (perf.slow >= (perf.age < 6 ? 1 : 2)) {
            tier++;
            applyTier();
            Object.assign(perf, {age: 0, slow: 0});
          }
        }
      }
    }
    const step = paused ? 0 : dt;
    Tp += step;
    let cursor;
    let cyc = 0;
    if (AP.on) {
      cyc = Tp - AP.t0;
      if (cyc >= DURATION) {
        AP.t0 += DURATION;
        cyc -= DURATION;
        ev = tourEvents(AP.t0);
      }
      cursor = tourCursor(cyc);
    } else {
      if (T - lastInput > IDLE) startTour();
      const rk = Math.max(0, 1 - (T - ring.t) / 0.55);
      cursor = {x: -99, y: -99, press: false, ring: rk, ringX: ring.x, ringY: ring.y};
    }
    const iso = isolateAt(Tp, ev);

    const tgt = camAt(Tp, ev, AP.on ? null : off);
    if (!cam) cam = {...tgt};
    const k = 1 - Math.exp(-dt / (AP.on ? 0.12 : 0.3));
    cam.az += wrap(tgt.az - cam.az) * k;
    for (const key of ['tx', 'ty', 'tz', 'el', 'd', 'sx', 'sy']) cam[key] += (tgt[key] - cam[key]) * k;
    const camR = {...cam, az: cam.az * D2R, el: cam.el * D2R};
    ui.root.style.display = hidden ? 'none' : '';
    // the operation log: the tour's script and where it is, or the visitor's own last 26 s
    const win = Tp - DURATION;
    const lastEv = ev.filter((e) => e.t <= Tp).pop();
    const evOn = lastEv && lastEv.op === 'display' ? {...lastEv, on: toggleK(lastEv.a, lastEv.t + 1e-6, ev.filter((e) => e.t <= lastEv.t)).on} : lastEv;
    const fs = frameState(Tp, ev, {
      clock: AP.on ? cyc : Tp,
      dur: AP.on ? DURATION : Tp,
      prog: AP.on ? cyc / DURATION : 1,
      ticks: AP.on ? EVENTS.map((e) => e.t / DURATION) : ev.filter((e) => e.t > win && e.t <= Tp).map((e) => (e.t - win) / DURATION),
      opText: AP.on || lastEv ? opLine(evOn) : 'OPERATOR · STANDING BY',
      paused,
      cursor,
    });
    st.frame(camR, fs.ch);
    fs.callouts = callouts(Tp, ev, fs.ch, cam);
    ui.update(fs);
    if (tourChip.classList.contains('on') !== AP.on || !tourChip.firstChild) {
      tourChip.classList.toggle('on', AP.on);
      tourChip.innerHTML = AP.on ? '<i></i>AUTO TOUR · CLICK TO TAKE OVER' : '▶ RESUME TOUR';
    }
    if (!window.SIM_SHOWN) {
      window.SIM_SHOWN = true;
      dispatchEvent(new Event('simframe'));
    }
    requestAnimationFrame(frame);
  };
  // every shader compiles at once before the first frame (kit/warm.js)
  warmComposer(st.renderer, st.composer, st.scene, st.camera).then(() => requestAnimationFrame(frame));
  window.LIVE = {
    st,
    startTour,
    takeOver,
    get tier() {
      return tier;
    },
    get ev() {
      return ev;
    },
  };
}
