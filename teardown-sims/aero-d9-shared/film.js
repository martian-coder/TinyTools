// AERO-D9, the field-simulator film: the disc (model.js) on the studio (stage.js) under the console (console.js).
// The operator's actions are the beats in ../aero-d9-film/timeline.json: hover (0 to 5 s), hydraulic cutaway and a push
// into the copper core (5 to 12 s), isolate CORE and then COILS while the stator spins (12 to 18 s), the full 7-layer
// exploded teardown with leader labels (18 to 26 s), then reassembly to the hero pose (26 to 30 s). render(t) is a pure
// function of t.
import {runSim} from '../kit/runtime.js';
import TL from '../aero-d9-film/timeline.json';
import {ASSY_LABEL, createConsole, DISPLAY, DISPLAY_LABEL} from './console.js';
import {AD, isolateAt, modeAt, program, readouts, ss, tempBars, toggleK, wave} from './kin.js';
import {createDiscStage} from './stage.js';

export const EVENTS = TL.beats;
export const DURATION = TL.duration;
export const DEFAULTS = {duration: DURATION, fps: 60, theme: 'light', hud: {enabled: false, title: 'aero-d9', subtitle: ''}, director: {enabled: false}, watermark: ''};
const D2R = Math.PI / 180;
const lerpView = (a, b, k) => {
  const o = {};
  for (const key in a) o[key] = a[key] + ((b[key] ?? a[key]) - a[key]) * k;
  return o;
};

// ------------------------------------------------------------ camera: a view per isolated assembly, then the cutaway
// push-in and the exploded pull-back layered on top. u = seconds since that view came on.
export const VIEW_FN = {
  hero: (u) => ({tx: 0, ty: 0.29, tz: 0, az: 18 + 2.4 * u, el: 21, d: 1.55, sx: 0, sy: 10}),
  core: (u) => ({tx: 0, ty: 0.32, tz: 0.01, az: 4 + 2.2 * u, el: 52, d: 1.22, sx: 0, sy: 20}),
  coils: (u) => ({tx: 0, ty: 0.32, tz: 0.02, az: 14 + 2.4 * u, el: 40, d: 1.22, sx: 0, sy: 18}),
  hull: (u) => ({tx: 0, ty: 0.32, tz: 0, az: 30 + 2.4 * u, el: 30, d: 1.5, sx: 0, sy: 8}),
  thrusters: (u) => ({tx: 0, ty: 0.3, tz: 0.02, az: 10 + 2.4 * u, el: 22, d: 1.55, sx: 0, sy: 10}),
};
// the cutaway frame: at 8 s (u = 3) it matches ref 01's framing, then pushes into the copper core until 12 s
const CUT_VIEW = (u) => ({tx: 0, ty: 0.32, tz: 0.02 * ss(3.2, 7, u), az: 6 - 0.5 * u, el: 34 + 12 * ss(3.2, 7, u), d: 1.64 - 0.3 * ss(3.2, 7, u), sx: 0, sy: 8 + 14 * ss(3.2, 7, u)});
const EX_VIEW = (u) => ({tx: 0, ty: 0.75, tz: 0, az: 16 + 1.2 * u, el: 17, d: 3.1, sx: 0, sy: -8});

/** the azimuth the turntable has added: 14°/s while on, unwound over 2.6 s after it goes off */
export function turnAz(t, ev) {
  let on = null;
  let acc = 0;
  let offAt = null;
  for (const e of ev) {
    if (e.t > t) break;
    if (e.op !== 'display' || e.a !== 'turntable') continue;
    if (on === null) on = e.t;
    else {
      acc += 14 * (e.t - on);
      offAt = e.t;
      on = null;
    }
  }
  if (on !== null) return acc + 14 * (t - on);
  return offAt === null ? 0 : acc * (1 - ss(offAt, offAt + 2.6, t));
}
/** the camera for a clock t and an event list */
export const camAt = (t, ev, off = null) => {
  const isos = ev.filter((e) => e.op === 'isolate' && e.t <= t);
  const cur = isos.length ? isos[isos.length - 1] : {a: 'hero', t: 0};
  const prev = isos.length > 1 ? isos[isos.length - 2] : {a: 'hero', t: 0};
  const view = (iso, u) => {
    let v = VIEW_FN[iso](u);
    if (iso === 'hero') {
      const c = toggleK('cutaway', t, ev, 2.4);
      if (c.k > 0) v = lerpView(v, CUT_VIEW(c.on ? c.since : 6), c.k);
    }
    return v;
  };
  let o = view(cur.a, t - cur.t);
  const k = ss(cur.t, cur.t + 1.6, t);
  if (k < 1 && isos.length) o = lerpView(view(prev.a, t - prev.t), o, k);
  const ex = toggleK('exploded', t, ev, 2.6);
  if (ex.k > 0) o = lerpView(o, EX_VIEW(ex.on ? ex.since : 8), ss(0, 1, ex.k));
  o.az += turnAz(t, ev);
  if (off) {
    o.az += off.az;
    o.el = Math.min(80, Math.max(-5, o.el + off.el));
    o.d *= off.k;
  }
  return o;
};

// ------------------------------------------------------------ the operator's pointer
const REST = [[800, 470], [760, 420], [880, 520], [820, 380]];
export function spotOf(ui, e, ev) {
  if (e.op === 'isolate' && e.a === 'hero') {
    const prev = ev.filter((x) => x.op === 'isolate' && x.t < e.t && x.a !== 'hero').pop();
    return ui.spots[prev ? prev.a : 'core'];
  }
  return ui.spots[e.a];
}
export function makeCursor(ui, ev) {
  const WP = [[0, 880, 560]];
  ev.forEach((e, i) => {
    const sp = spotOf(ui, e, ev);
    WP.push([e.t - 0.16, ...sp], [e.t + 0.22, ...sp], [e.t + 1.3, ...REST[i % REST.length]]);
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
        [rx, ry] = spotOf(ui, e, ev);
      }
    }
    return {x: x0 + (x1 - x0) * k + (len ? (-(y1 - y0) / len) * bow : 0), y: y0 + (y1 - y0) * k + (len ? ((x1 - x0) / len) * bow : 0), press, ring, ringX: rx, ringY: ry};
  };
}

// ------------------------------------------------------------ callouts
// Cutaway (ref 01): hairline leaders to fixed label spots, the reference's positions x 1.5625. Anchors in layer mm.
const pol = (deg, r, y) => [Math.sin(deg * D2R) * r, y, Math.cos(deg * D2R) * r];
const CUT_LABELS = [
  {name: 'UPPER CARAPACE', at: [0, 136, 30], layer: 'crown', label: [992, 140], for: ['hero']},
  {name: 'INDUCTION CORE', at: [0, 56, 12], layer: 'core', label: [1074, 202], for: ['hero', 'core', 'coils']},
  {name: 'STATOR MATRIX', at: pol(58, 205, 38), layer: 'stator', label: [1128, 262], for: ['hero', 'core']},
  {name: 'GYROSCOPIC RING', at: pol(40, 158, 54), layer: 'stator', label: [1104, 678], for: ['hero', 'core']},
  {name: 'RADIAL THRUST VENT', at: [-12, 11, 309], layer: 'manifold', label: [994, 738], for: ['hero']},
  {name: 'FIELD COILS', at: pol(-37, 120, 50), layer: 'core', label: [520, 738], right: true, for: ['hero', 'coils']},
];
const textW = (s, px = 11.5, ls = 1) => s.length * (px * 0.64 + ls);
export function makeCallouts(st) {
  return (t, ev, ch, cam) => {
    const out = [];
    const iso = isolateAt(t, ev).a;
    const lab = ch.labels;
    // cutaway labels
    const kc = lab * ss(0.55, 0.95, ch.cut) * (1 - ss(0.0, 0.25, ch.ex));
    if (kc > 0.01)
      for (const c of CUT_LABELS) {
        const isoK = c.for.includes(iso) || ch.focus < 0.5 ? 1 : 0;
        const o = kc * isoK;
        if (o < 0.01) continue;
        const at = st.project(c.at, c.layer);
        const w = textW(c.name);
        out.push({kind: 'c', name: c.name, at, label: c.right ? [c.label[0] - w, c.label[1]] : c.label, w, o});
      }
    // exploded labels (ref 03): numbered, left and right of the stack, each level with its layer
    const ke = lab * ss(0.75, 1, ch.ex);
    if (ke > 0.01) {
      const az = cam.az * D2R;
      const side = (s, r, y) => [Math.cos(az) * r * s, y, -Math.sin(az) * r * s];
      const L = [
        ['01', 0, 1, 112, 118],
        ['02', 1, 1, 296, 70],
        ['03', 2, -1, 258, 30],
        ['04', 3, -1, 160, 40],
        ['05', 4, 1, 308, 12],
        ['06', 5, 1, 304, -12],
        ['07', 6, -1, 252, -126],
      ];
      const cols = {'-1': [], 1: []};
      for (const [n, i, s, r, y] of L) {
        const lay = AD.layers[i];
        const at = st.project(side(s, r, y), lay.id);
        if (!at) continue;
        const name = lay.id === 'turret' ? 'OPTICAL TURRET<br>& LANDING STRUTS' : lay.name;
        const w = Math.max(...name.split('<br>').map((x) => textW(x, 12.4))) + 24;
        cols[s].push({kind: 'x', n, name, sub: lay.sub, at, w, o: ke});
      }
      for (const s of [-1, 1]) {
        const col = cols[s].sort((a, b) => a.at[1] - b.at[1]);
        let y = 118;
        for (const c of col) {
          y = Math.max(y, Math.min(760, c.at[1] - 22));
          c.label = [s > 0 ? Math.max(c.at[0] + 46, 960) : Math.min(c.at[0] - 46, 560) - c.w, y];
          y += c.name.includes('<br>') ? 56 : 44;
          out.push(c);
        }
      }
    }
    return out;
  };
}

// ------------------------------------------------------------ the console's data for one frame
export const opLine = (e) => {
  if (!e) return 'OPERATOR · STANDING BY';
  if (e.op === 'isolate') return e.a === 'hero' ? 'OPERATOR · RELEASE ISOLATION' : `OPERATOR · ISOLATE ${ASSY_LABEL[e.a]} ASSEMBLIES`;
  return `OPERATOR · ${DISPLAY_LABEL[e.a]} ${e.on ? 'ON' : 'OFF'}`;
};
export const displayOf = (t, ev) => Object.fromEntries(DISPLAY.map((k) => [k, toggleK(k, t, ev).on]));
/** toggles carry their state so the log can say ON or OFF */
export const withState = (ev) => ev.map((e, i) => (e.op === 'display' ? {...e, on: toggleK(e.a, e.t + 1e-6, ev.slice(0, i + 1)).on} : e));

/** everything one frame needs: the channels, the camera, the console's state */
export function frameState(t, ev, opts) {
  const ch = program(t, ev);
  const iso = isolateAt(t, ev).a;
  return {
    ch,
    iso,
    read: readouts(ch),
    mode: modeAt(t, ev, ch),
    display: displayOf(t, ev),
    wave: (x) => wave(t, x),
    bars: tempBars(t, ev),
    ...opts,
  };
}

export function makeFilm() {
  return async ({canvas, capture}) => {
    const st = createDiscStage({canvas});
    const resize = () => st.resize(1600, 900, capture ? devicePixelRatio || 1 : Math.min(devicePixelRatio || 1, 2));
    resize();
    const ui = createConsole(document.getElementById('app'));
    const cursorAt = makeCursor(ui, EVENTS);
    const callouts = makeCallouts(st);
    const ticks = EVENTS.map((e) => e.t / DURATION);
    const evs = withState(EVENTS);
    window.AD9 = st;
    return {
      resize,
      render(t) {
        const cam = camAt(t, EVENTS);
        const s = frameState(t, EVENTS, {clock: t, dur: DURATION, prog: t / DURATION, ticks, paused: false, opText: opLine(evs.filter((e) => e.t <= t).pop()), cursor: cursorAt(t)});
        st.frame({...cam, az: cam.az * D2R, el: cam.el * D2R}, s.ch);
        s.callouts = callouts(t, EVENTS, s.ch, cam);
        ui.update(s);
        return {};
      },
    };
  };
}

export const run = () => runSim(DEFAULTS, makeFilm());
