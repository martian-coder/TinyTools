// The SC-8 as a page you drive: the film's robot, studio and console in real time. Every button appends an event to
// the page's own operation log and kin.program() reads that log exactly as the film reads timeline.json, so the live
// page and the film cannot disagree. Assemblies isolate a part (the camera goes to it, it comes apart, the labels
// name it), DISPLAY toggles labels, the exploded view, a turntable, the gait trace and walking, the play button
// pauses the clock, the operation log scrubs the tour. Orbit with a drag, zoom on the wheel. Left alone it plays the
// film's script as an auto tour with the operator's cursor, looped; any click, drag, wheel or key hands control to the
// visitor and 25 s of quiet hands it back.
import {warmComposer} from '../kit/warm.js';
import {ASSY, createConsole, DISPLAY} from './console.js';
import {camAt, DURATION, EVENTS, makeCursor, makeLabels, opLine} from './film.js';
import {isolateAt, LEGS, modeAt, pose, program, SC, toggleK, walkK, footOf} from './kin.js';
import {createScorpionStage} from './stage.js';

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
html,body{background:#f4f1ec;overflow:hidden}
#app{position:absolute!important;inset:auto!important;left:0;top:0;width:${W}px;height:${H}px;transform-origin:0 0}
#gl{touch-action:none;cursor:grab}
#gl.drag{cursor:grabbing}
.bt{pointer-events:auto;cursor:pointer}
.bt:hover{filter:brightness(.96)}
.hit{position:absolute;pointer-events:auto;cursor:ew-resize}
.tourchip{position:absolute;left:800px;top:122px;transform:translateX(-50%);display:flex;align-items:center;gap:7px;height:22px;padding:0 11px;border:1px solid #e9e5de;border-radius:4px;background:rgba(253,252,250,.95);color:#1d1c1a;font:700 9px 'JetBrains Mono',monospace;letter-spacing:1.3px;white-space:nowrap;cursor:pointer;pointer-events:auto}
.tourchip i{display:block;width:6px;height:6px;border-radius:50%;background:#e8512a}
.tourchip.on i{animation:blink 1.2s steps(2) infinite}
@keyframes blink{50%{opacity:.15}}
.keys{position:absolute;left:800px;top:740px;transform:translateX(-50%);font:500 8.6px 'JetBrains Mono',monospace;letter-spacing:1.4px;color:#b3ada4;white-space:nowrap}
.turn{position:fixed;left:0;right:0;bottom:18px;text-align:center;font:600 12px/1.4 'JetBrains Mono',monospace;letter-spacing:1px;color:#9a948b;text-transform:uppercase;display:none}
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
  const st = createScorpionStage({canvas});
  const ui = createConsole(app);
  const tourCursor = makeCursor(ui, EVENTS);
  const labels = makeLabels(st);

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
  keys.textContent = 'DRAG TO ORBIT · SCROLL TO ZOOM · 1–7 ASSEMBLIES · W WALK · E EXPLODE · SPACE PAUSE · H HIDES THE CONSOLE';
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
  let phase = 0;
  let dist = 0;
  let hidden = false;
  const off = {az: 0, el: 0, k: 1};
  let cam = null;
  let ring = {t: -9, x: 0, y: 0};
  const pulse = (k) => (ring = {t: T, x: ui.spots[k][0], y: ui.spots[k][1]});
  const gaitHist = Array.from({length: 64}, () => LEGS.map(() => 1));
  const gripHist = Array.from({length: 40}, () => SC.gripMax);
  let histAt = 0;
  let gripAt = 0;
  let lastCurl = null;
  let tailVel = 0;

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
      push('isolate', a);
    });
  for (const k of DISPLAY)
    ui.btn[k].addEventListener('click', () => {
      takeOver();
      pulse(k);
      if (k === 'walk') push('walk', walkK(Tp, ev) > 0.5 ? 'off' : 'on');
      else push('display', k);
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
    Object.assign(d.style, {left: `${x0 - 8}px`, top: '806px', width: `${w + 16}px`, height: '22px'});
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
    else if (key === 'w') ui.btn.walk.click();
    else if (key === 'e') ui.btn.exploded.click();
    else if (key === 'l') ui.btn.labels.click();
    else if (key === 't') ui.btn.turntable.click();
    else if (key === 'g') ui.btn.trace.click();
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
    // the gait phase and the distance walked, integrated on the program clock
    const wk = walkK(Tp, ev);
    phase += SC.freq * wk * step;
    dist += ((SC.stride * SC.freq) / SC.duty) * wk * step;
    const ch = program(Tp, ev, phase);
    const P = pose(ch);
    const iso = isolateAt(Tp, ev);

    const tgt = camAt(Tp, ev, AP.on ? null : off);
    if (!cam) cam = {...tgt};
    const k = 1 - Math.exp(-dt / (AP.on ? 0.12 : 0.3));
    cam.az += wrap(tgt.az - cam.az) * k;
    for (const key of ['tx', 'ty', 'tz', 'el', 'd', 'sx', 'sy']) cam[key] += (tgt[key] - cam[key]) * k;
    st.frame(P, ch, {...cam, az: cam.az * D2R, el: cam.el * D2R}, {dist, trace: toggleK('trace', Tp, ev).k});

    // histories for the gait chart, the grip sparkline and the tail's velocity
    if (Tp - histAt >= 4 / 64 || Tp < histAt) {
      histAt = Tp;
      gaitHist.shift();
      gaitHist.push(LEGS.map((L) => (footOf(L, ch).stance ? 1 : 0)));
    }
    if (Tp - gripAt >= 6 / 40 || Tp < gripAt) {
      gripAt = Tp;
      gripHist.shift();
      gripHist.push(P.grip);
    }
    if (lastCurl !== null && dt > 0) tailVel += ((step ? (P.tail.curl - lastCurl) / dt : 0) - tailVel) * 0.3;
    lastCurl = P.tail.curl;

    ui.root.style.display = hidden ? 'none' : '';
    const display = Object.fromEntries(DISPLAY.map((x) => [x, x === 'walk' ? (wk > 0.5 ? 1 : 0) : toggleK(x, Tp, ev).on]));
    const lab = toggleK('labels', Tp, ev).k * ss(iso.t + 1.0, iso.t + 1.6, Tp) * (1 - toggleK('exploded', Tp, ev).k);
    // the operation log: the tour's script and where it is, or the visitor's own last 26 s
    const win = Tp - DURATION;
    const lastEv = ev.filter((e) => e.t <= Tp).pop();
    const evOn = lastEv && lastEv.op === 'display' ? {...lastEv, on: toggleK(lastEv.a, lastEv.t + 1e-6, ev.filter((e) => e.t <= lastEv.t)).on} : lastEv;
    ui.update({
      pose: P,
      ch,
      mode: modeAt(Tp, ev, ch),
      iso: iso.a,
      display,
      runtime: T,
      clock: AP.on ? cyc : Tp,
      dur: AP.on ? DURATION : Tp,
      prog: AP.on ? cyc / DURATION : 1,
      ticks: AP.on ? EVENTS.map((e) => e.t / DURATION) : ev.filter((e) => e.t > win && e.t <= Tp).map((e) => (e.t - win) / DURATION),
      opText: AP.on || lastEv ? opLine(evOn) : 'OPERATOR · STANDING BY',
      paused,
      gaitHist,
      gripHist,
      tailVel,
      callouts: labels(iso.a, P, ch, lab),
      cursor,
    });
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
