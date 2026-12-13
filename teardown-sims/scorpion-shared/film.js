// Telson SC-8, the field-simulator film: the robot (model.js) on the studio (stage.js) under the console (console.js).
// The operator's actions are the beats in ../scorpion-film/timeline.json: open the left claw, pull the tail apart,
// lift leg L2, walk with the gait trace on, strike, explode everything and put it back. render(t) is a pure function
// of t: the gait phase and the distance walked are tabulated once at load.
import {runSim} from '../kit/runtime.js';
import TL from '../scorpion-film/timeline.json';
import {ASSY_LABEL, createConsole, DISPLAY, DISPLAY_LABEL} from './console.js';
import {apart, footOf, isolateAt, LEGS, modeAt, phaseTable, pose, program, SC, tailOf, toggleK, walkK} from './kin.js';
import {createScorpionStage} from './stage.js';

export const EVENTS = TL.beats;
export const DURATION = TL.duration;
export const DEFAULTS = {duration: DURATION, fps: 60, theme: 'light', hud: {enabled: false, title: 'telson', subtitle: ''}, director: {enabled: false}, watermark: ''};
const D2R = Math.PI / 180;
const smoother = (x) => {
  const u = Math.min(1, Math.max(0, x));
  return u * u * u * (u * (u * 6 - 15) + 10);
};
const ss = (a, b, t) => smoother((t - a) / (b - a));

// ------------------------------------------------------------ views: one per assembly, u = seconds since it came on
export const VIEW_FN = {
  hero: (u) => ({tx: 0, ty: 0.15, tz: 0.02, az: -52 + 2 * u, el: 22, d: 1.95, sx: 0, sy: 18}),
  clawL: (u) => ({tx: 0.08, ty: 0.18, tz: 0.18, az: 38 + 2 * u, el: 20, d: 1.75, sx: 0, sy: 20}),
  tail: (u) => ({tx: 0, ty: 0.2, tz: -0.1, az: 82 - 2 * u, el: 10, d: 2.2, sx: 0, sy: 30}),
  legL2: (u) => ({tx: 0.12, ty: 0.16, tz: 0.04, az: 34 + 2 * u, el: 26, d: 1.75, sx: 0, sy: 26}),
  carapace: (u) => ({tx: 0, ty: 0.18, tz: -0.04, az: -36 + 2 * u, el: 46, d: 1.85, sx: 0, sy: 14}),
  sensors: (u) => ({tx: 0, ty: 0.12, tz: 0.16, az: 18 + 2 * u, el: 12, d: 1.35, sx: 0, sy: 12}),
  strike: (u) => ({tx: 0, ty: 0.2, tz: -0.02, az: 96 - 1.5 * u, el: 9, d: 2.15, sx: 0, sy: 20}),
};
const blend = (a, b, k) => {
  const o = {};
  for (const key in b) o[key] = key === 'az' ? a.az + ((((b.az - a.az + 540) % 360) - 180) * k) : a[key] + (b[key] - a[key]) * k;
  const swing = Math.min(1, Math.abs(((b.az - a.az + 540) % 360) - 180) / 90);
  o.d += Math.max(0, Math.max(a.d, b.d) + 0.35 * swing - o.d) * Math.sin(Math.PI * k);
  return o;
};
/** the camera for a clock t and an event list: the isolated assembly's view, eased from the last one */
export const camAt = (t, ev, off = null) => {
  const isos = ev.filter((e) => e.op === 'isolate' && e.t <= t);
  const cur = isos.length ? isos[isos.length - 1] : {a: 'hero', t: 0};
  const prev = isos.length > 1 ? isos[isos.length - 2] : {a: 'hero', t: 0};
  let o = VIEW_FN[cur.a](t - cur.t);
  const k = ss(cur.t, cur.t + 1.5, t);
  if (k < 1 && isos.length) o = blend(VIEW_FN[prev.a](t - prev.t), o, k);
  const ex = toggleK('exploded', t, ev, 1.0).k;
  o.d *= 1 + 0.22 * ex;
  const tt = toggleK('turntable', t, ev);
  if (tt.on) o.az += 16 * tt.since;
  if (off) {
    o.az += off.az;
    o.el = Math.min(80, Math.max(-5, o.el + off.el));
    o.d *= off.k;
  }
  return o;
};

// ------------------------------------------------------------ the operator's pointer
const REST = [[820, 470], [740, 400], [900, 520], [800, 360]];
const spotOf = (ui, e) => ui.spots[e.op === 'walk' ? 'walk' : e.a];
export function makeCursor(ui, ev) {
  const WP = [[0, 900, 560]];
  ev.forEach((e, i) => {
    const sp = spotOf(ui, e);
    WP.push([e.t - 0.16, ...sp], [e.t + 0.22, ...sp], [e.t + 1.4, ...REST[i % REST.length]]);
  });
  WP.sort((a, b) => a[0] - b[0]);
  return (t) => {
    let i = 0;
    while (i < WP.length - 2 && t > WP[i + 1][0]) i++;
    const [t0, x0, y0] = WP[i];
    const [t1, x1, y1] = WP[i + 1];
    const k = ss(t0, t1, t);
    const len = Math.hypot(x1 - x0, y1 - y0);
    const bow = Math.sin(Math.PI * k) * Math.min(24, len * 0.07);
    let press = false;
    let ring = 0;
    let rx = 0;
    let ry = 0;
    for (const e of ev) {
      if (t >= e.t - 0.07 && t < e.t + 0.09) press = true;
      if (t >= e.t && t < e.t + 0.55) {
        ring = 1 - (t - e.t) / 0.55;
        [rx, ry] = spotOf(ui, e);
      }
    }
    return {x: x0 + (x1 - x0) * k + (len ? (-(y1 - y0) / len) * bow : 0), y: y0 + (y1 - y0) * k + (len ? ((x1 - x0) / len) * bow : 0), press, ring, ringX: rx, ringY: ry};
  };
}

// ------------------------------------------------------------ labels: anchors in body millimetres, from the pose
const LABELS = {
  hero: (P) => [
    ['SENSOR HEAD', '1 MAIN + 2 LATERAL OPTICS', [0, 18, 190]],
    ['CLAW L', `${Math.round(P.grip)} N GRIP · ${Math.round(P.clawL.aperture)}° OPEN`, P.clawL.pts[3]],
    ['TAIL SERVO T1', `${SC.tailRest[0]}° · BASE JOINT`, P.tail.pts[0]],
    ['TELSON BULB', 'RESERVOIR · PUMP', P.tail.pts[6]],
    ['KNEE SERVO R1', `${SC.kneeStall} N·M STALL`, P.legs[4].pts[2]],
  ],
  clawL: (P, ch) => {
    const q = apart(P.clawL.pts, 24 * ch.apart.clawL);
    return [
      ['SHOULDER SERVO', 'YAW + PITCH', q[0]],
      ['ELBOW SERVO', `${SC.clawLen[1]} MM LINK`, q[1]],
      ['WRIST · GEAR TRAIN', '4 GEARS · 2.4 : 1', q[2]],
      ['CHELA HAND', `${SC.clawLen[2]} MM`, [(q[2][0] + q[3][0]) / 2, (q[2][1] + q[3][1]) / 2 + 20, (q[2][2] + q[3][2]) / 2]],
      ['MOVABLE FINGER', `${Math.round(P.clawL.aperture)}° OPEN`, [q[3][0] + 18, q[3][1] - 4, q[3][2] + 40]],
    ];
  },
  tail: (P, ch) => {
    const q = apart(P.tail.pts, 30 * ch.apart.tail);
    return [
      ['TAIL SERVO T1', `${Math.round(P.tail.ang[0])}° · FREE SPIN`, q[0]],
      ['TAIL LINK', '5 SEGMENTS', q[2]],
      ['TAIL SERVO T4', `${Math.round(P.tail.ang[3])}° · 18 TEETH`, q[3]],
      ['TELSON BULB', 'RESERVOIR · PUMP', q[6]],
      ['STINGER BLADE', 'LOCKED · 360°', q[7]],
    ];
  },
  legL2: (P, ch) => {
    const l = P.legs[1];
    const q = apart(l.pts, 26 * ch.apart.legL2);
    return [
      ['HIP YAW SERVO', `${Math.round(l.yaw)}° FROM ABEAM`, q[0]],
      ['FEMUR SERVO', `${Math.round(l.femurPitch)}° · ${SC.femur} MM`, q[1]],
      ['KNEE SERVO', `${Math.round(l.knee)}° · ${SC.tibia} MM TIBIA`, q[2]],
      ['TARSUS SPIKE', `${Math.round(l.foot[1] + SC.bodyH)} MM OFF THE FLOOR`, q[3]],
    ];
  },
  carapace: (P, ch) => [
    ['CARAPACE PLATE 1', 'FRONT SHELL', [0, 70 + 44 * ch.apart.carapace, 100]],
    ['MESOSOMA PLATES', '7 · OVERLAPPING', [0, 60 + 70 * ch.apart.carapace, -80]],
    ['CORE CHASSIS', 'SEALED · ALL SERVOS MOUNT', [50, -10, -40]],
  ],
  sensors: (P, ch) => [
    ['MAIN OPTIC', 'STEREO · 30 FPS', [0, 10 + 16 * ch.apart.sensors, 186 + 70 * ch.apart.sensors]],
    ['LATERAL OPTIC', 'LEFT + RIGHT', [42, 14 + 16 * ch.apart.sensors, 184 + 70 * ch.apart.sensors]],
  ],
  strike: (P) => [
    ['TAIL SERVO T1', `${Math.round(P.tail.ang[0])}°`, P.tail.pts[0]],
    ['TELSON BULB', 'PUMP PRIMED', P.tail.pts[6]],
    ['STINGER BLADE', P.tail.ang[0] > SC.tailRest[0] + 5 ? 'OUT' : 'WIND-UP', P.tail.pts[7]],
  ],
};
export function makeLabels(st) {
  return (iso, P, ch, o) => {
    if (o < 0.02) return [];
    const pts = (LABELS[iso] || LABELS.hero)(P, ch)
      .map(([name, sub, at]) => ({name, sub, at: st.project(at)}))
      .filter((x) => x.at && x.at[0] > 340 && x.at[0] < 1260 && x.at[1] > 120 && x.at[1] < 740);
    const L = pts.filter((x) => x.at[0] < 800).sort((a, b) => a.at[1] - b.at[1]);
    const R = pts.filter((x) => x.at[0] >= 800).sort((a, b) => a.at[1] - b.at[1]);
    const out = [];
    const stack = (col, x, w) => {
      let y = 140;
      for (const c of col) {
        y = Math.max(y, Math.min(620, c.at[1] - 8));
        out.push({name: c.name, sub: c.sub, at: c.at, label: [x, y], w, o});
        y += 36;
      }
    };
    stack(L, 352, 160);
    stack(R, 1100, 160);
    return out;
  };
}

// ------------------------------------------------------------ the console's data for one frame
export const opLine = (e) => {
  if (!e) return 'OPERATOR · STANDING BY';
  if (e.op === 'isolate') return e.a === 'strike' ? 'OPERATOR · TAIL STRIKE' : `OPERATOR · ISOLATE ${ASSY_LABEL[e.a]}`;
  if (e.op === 'walk') return e.a === 'on' ? 'OPERATOR · WALK' : 'OPERATOR · HALT';
  return `OPERATOR · ${DISPLAY_LABEL[e.a]} ${e.on ? 'ON' : 'OFF'}`;
};
/** the gait and grip histories, sampled from the same pure functions over the last few seconds */
export function histories(t, ev, phaseAt) {
  const gait = [];
  for (let k = 0; k < 64; k++) {
    const tt = t - 4 + (k / 63) * 4;
    const ch = {phase: phaseAt(Math.max(0, tt)), walk: walkK(tt, ev), liftL2: program(tt, ev, 0).liftL2};
    gait.push(LEGS.map((L) => (footOf(L, ch).stance ? 1 : 0)));
  }
  const grip = [];
  for (let k = 0; k < 40; k++) {
    const tt = t - 6 + (k / 39) * 6;
    grip.push(SC.gripMax * (1 - program(tt, ev, 0).aperture / SC.apertureMax));
  }
  return {gait, grip};
}
export const tailVelAt = (t, ev) => (tailOf(program(t + 1 / 120, ev, 0)).curl - tailOf(program(t - 1 / 120, ev, 0)).curl) * 60;

export function displayOf(t, ev) {
  const d = Object.fromEntries(DISPLAY.map((k) => [k, k === 'walk' ? (walkK(t, ev) > 0.5 ? 1 : 0) : toggleK(k, t, ev).on]));
  return d;
}

export function makeFilm() {
  return async ({canvas, capture}) => {
    const st = createScorpionStage({canvas});
    const resize = () => st.resize(1600, 900, capture ? devicePixelRatio || 1 : Math.min(devicePixelRatio || 1, 2));
    resize();
    const ui = createConsole(document.getElementById('app'));
    const cursorAt = makeCursor(ui, EVENTS);
    const labels = makeLabels(st);
    const phaseAt = phaseTable(EVENTS, DURATION);
    // the distance walked: the integral of the ground speed, for the floor under the robot
    const DT = 1 / 240;
    const DIST = [0];
    for (let i = 1; i * DT <= DURATION + 1; i++) DIST.push(DIST[i - 1] + ((SC.stride * SC.freq) / SC.duty) * walkK((i - 0.5) * DT, EVENTS) * DT);
    const distAt = (t) => {
      const u = Math.max(0, Math.min(DIST.length - 2, t / DT));
      const i = Math.floor(u);
      return DIST[i] + (DIST[i + 1] - DIST[i]) * (u - i);
    };
    const ticks = EVENTS.map((e) => e.t / DURATION);
    // toggles carry their state so the log can say ON or OFF
    const evs = EVENTS.map((e, i) => (e.op === 'display' ? {...e, on: toggleK(e.a, e.t + 1e-6, EVENTS.slice(0, i + 1)).on} : e));
    window.SC8 = st;
    return {
      resize,
      render(t) {
        const ch = program(t, EVENTS, phaseAt(t));
        const P = pose(ch);
        const iso = isolateAt(t, EVENTS);
        const cam = camAt(t, EVENTS);
        const disp = displayOf(t, EVENTS);
        st.frame(P, ch, {...cam, az: cam.az * D2R, el: cam.el * D2R}, {dist: distAt(t), trace: toggleK('trace', t, EVENTS).k});
        const H = histories(t, EVENTS, phaseAt);
        const lab = toggleK('labels', t, EVENTS).k * ss(iso.t + 1.0, iso.t + 1.6, t) * (1 - toggleK('exploded', t, EVENTS).k);
        ui.update({
          pose: P,
          ch,
          mode: modeAt(t, EVENTS, ch),
          iso: iso.a,
          display: disp,
          runtime: t,
          clock: t,
          dur: DURATION,
          prog: t / DURATION,
          ticks,
          opText: opLine(evs.filter((e) => e.t <= t).pop()),
          paused: false,
          gaitHist: H.gait,
          gripHist: H.grip,
          tailVel: tailVelAt(t, EVENTS),
          callouts: labels(iso.a, P, ch, lab),
          cursor: cursorAt(t),
        });
        return {};
      },
    };
  };
}

export const run = () => runSim(DEFAULTS, makeFilm());
