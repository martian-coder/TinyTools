// AERO-D9 orbital disc: pure math, no three.js. Body space is millimetres: y up, z toward the sensor crown's camera
// (the front), x to the disc's left, the equator (the chassis flange) at y = 0.
//
// One master input: the operation clock. The operator's actions (timeline.json beats, or the live page's clicks) are a
// list of events; program(t, events) turns them into channels (cutaway, explode, isolation, turntable, labels) and the
// continuous motion (the stator's counter-rotation, the core's pulse, the hover). readouts(ch) derives every number the
// console shows from the same channels, so nothing on screen can disagree with the motion.

export const AD = {
  R: 300, // hull radius
  // the 7 layers, top to bottom: their name, their sub-line, and how far each travels up (+) or down (-) when exploded
  layers: [
    {id: 'crown', name: 'SENSOR CROWN', sub: 'OPTICAL ARRAY', ex: 600, assy: 'hull'},
    {id: 'hull', name: 'COMPOSITE HULL', sub: 'UPPER SHELL', ex: 430, assy: 'hull'},
    {id: 'stator', name: 'STATOR RING', sub: 'COUNTER-ROTATING', ex: 270, assy: 'core'},
    {id: 'core', name: 'EM PROPULSION CORE', sub: 'COIL ASSEMBLY', ex: 120, assy: 'coils'},
    {id: 'manifold', name: 'THRUSTER MANIFOLD', sub: 'RADIAL ACTUATORS', ex: -20, assy: 'thrusters'},
    {id: 'chassis', name: 'ARMORED CHASSIS', sub: 'LOWER STRUCTURE', ex: -150, assy: 'hull'},
    {id: 'turret', name: 'OPTICAL TURRET & LANDING STRUTS', sub: '', ex: -270, assy: 'hull'},
  ],
  hover: 300, // equator height above the floor, mm (assembled)
  exLift: 300, // the whole stack rises this much when exploded, so the feet stay clear of the floor
  sectors: 8, // upper hull armour sectors, 45° each, centred on 0°, 45°, ...
  // cutaway: how far each sector opens (by its centre angle). 225/270 lift fully on their struts, 90 part-way, and the
  // front sector (0) retracts out along its radius so the core shows (ref 01)
  open: {0: 1, 90: 0.3, 225: 1, 270: 1},
  crownLift: 150, // the upper carapace rises this far in cutaway
  sectorLift: 95,
  sectorOut: 26,
  sectorTilt: 16, // degrees, outer edge up
  statorRpm: 12400, // the stator's real speed; drawn strobed 1 : 800 so the fins read
  strobe: 800,
  coreHz: 400, // induction frequency
  coils: 30, // copper windings in dark titanium slots, 6 orange housings on the outer ring
  housings: 6,
  thrusters: 8,
  massKg: 7.4,
};
export const ASSEMBLIES = ['core', 'hull', 'coils', 'thrusters'];
export const DISPLAY = ['labels', 'cutaway', 'exploded', 'turntable'];
const TAU = Math.PI * 2;
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const smoother = (x) => {
  const u = clamp(x, 0, 1);
  return u * u * u * (u * (u * 6 - 15) + 10);
};
export const ss = (a, b, t) => smoother((t - a) / (b - a));

// ------------------------------------------------------------ the program: events → channels
/** the assembly isolated at t (the last isolate event) and when */
export const isolateAt = (t, ev) => {
  const e = ev.filter((x) => x.op === 'isolate' && x.t <= t).pop();
  return e ? {a: e.a, t: e.t} : {a: 'hero', t: -9};
};
/** 0..1 eased: how far assembly a is the focus at t (in over 0.9 s, out over 0.7 s) */
export const isoK = (a, t, ev) => {
  const list = ev.filter((x) => x.op === 'isolate');
  let cur = null;
  let t0 = -9;
  let prev = null;
  for (const e of list) {
    if (e.t > t) break;
    prev = cur;
    cur = e.a;
    t0 = e.t;
  }
  if (cur === a) return prev === a ? 1 : ss(t0, t0 + 0.9, t);
  if (prev === a) return 1 - ss(t0, t0 + 0.7, t);
  return 0;
};
/** a display toggle: on/off, its eased 0..1, seconds since it last changed */
export const toggleK = (key, t, ev, dur = 1.2) => {
  let on = 0;
  let last = -9;
  for (const e of ev) if (e.op === 'display' && e.a === key && e.t <= t) (on = 1 - on), (last = e.t);
  const k = ss(last, last + dur, t);
  return {on, k: on ? k : 1 - k, since: t - last};
};

export function program(t, ev) {
  const cut = toggleK('cutaway', t, ev, 2.4).k;
  const ex = toggleK('exploded', t, ev, 2.6).k;
  const iso = Object.fromEntries(ASSEMBLIES.map((a) => [a, isoK(a, t, ev)]));
  const focus = Math.max(...Object.values(iso));
  // ghost: how see-through each assembly is (the focus stays solid, the rest fade to a ghost)
  const ghost = Object.fromEntries(ASSEMBLIES.map((a) => [a, clamp(focus - iso[a], 0, 1)]));
  // the stator turns one way, the gyroscopic gear ring the other, both strobed down so they read on screen
  const w = (AD.statorRpm / 60 / AD.strobe) * TAU * (1 - 0.4 * ex);
  return {
    t,
    cut,
    ex,
    iso,
    ghost,
    focus,
    labels: toggleK('labels', t, ev, 0.8).k,
    turn: toggleK('turntable', t, ev),
    stator: -w * t,
    gear: w * 1.6 * t,
    pulse: 0.5 + 0.5 * Math.sin(TAU * 1.1 * t),
    bob: 4 * Math.sin(TAU * 0.35 * t), // the hover's micro-oscillation, mm
    pitch: 1.2 + 0.35 * Math.sin(TAU * 0.22 * t), // degrees
    roll: 0.4 * Math.sin(TAU * 0.17 * t + 1.1),
  };
}

// ------------------------------------------------------------ the pose: where every movable thing is
const D = Math.PI / 180;
export const hullY = (r) => 26 + 62 * (1 - Math.pow(clamp((r - 128) / 172, 0, 1), 1.7));
export const layerOffset = (i, ex) => AD.layers[i].ex * ex;
/** how far upper hull sector i (centred on 45·i degrees) is open, 0..1 */
export const sectorOpen = (i, cut) => (AD.open[(i * 45) % 360] ?? 0) * cut;
/** a sector's opening as a transform: lift, push out, tilt about its tangent at the inner edge */
export function sectorPose(i, cut) {
  const phi = i * 45 * D;
  if (i === 0) {
    const o = smoother(cut);
    return {phi, lift: 24 * o, out: 330 * o, tilt: 0, fade: ss(0.25, 0.85, cut), pivotR: 150, pivotY: hullY(150)};
  }
  const o = smoother(sectorOpen(i, cut));
  return {phi, lift: AD.sectorLift * o, out: AD.sectorOut * o, tilt: -AD.sectorTilt * o * D, fade: 0, pivotR: 150, pivotY: hullY(150)};
}
export const crownLift = (cut) => AD.crownLift * smoother(cut);

// ------------------------------------------------------------ readouts: every number on the console
export function readouts(ch) {
  const force = 92.4 + 0.5 * Math.sin(TAU * 0.5 * ch.t) - 3.2 * ch.ex;
  const thrust = 370 * (force / 100);
  return {
    thrust, // kN
    force, // %
    powerMW: 12.8 + 0.25 * Math.sin(TAU * 0.31 * ch.t) - 2.4 * ch.ex,
    volts: 3.82 + 0.02 * Math.sin(TAU * 0.9 * ch.t),
    powerK: (force - 60) / 40,
    hz: AD.coreHz,
    coreC: 42 + 1.5 * Math.sin(TAU * 0.13 * ch.t) + 6 * ch.cut * ch.pulse,
    rpm: AD.statorRpm * (1 - 0.4 * ch.ex),
    pitch: ch.pitch,
    roll: ch.roll,
    depth: 2.4 + 0.004 * ch.bob,
    heading: (ch.turn.on ? 18 * ch.turn.since : 0) % 360,
    coilLoad: 94 - 2 * ch.ex,
  };
}
/** the waveform the FREQUENCY card draws: the coil current, a 400 Hz carrier shown strobed with its 3rd harmonic */
export const wave = (t, x) => Math.sin(TAU * (x * 3.2 - t * 0.9)) * 0.62 + Math.sin(TAU * (x * 9.6 - t * 2.3)) * 0.22 + Math.sin(TAU * (x * 1.1 + t * 0.4)) * 0.16;
/** the CORE TEMP bars: the last 16 readings of the core temperature, sampled backwards from t */
export const tempBars = (t, ev, n = 16) => Array.from({length: n}, (_, i) => readouts(program(Math.max(0, t - (n - 1 - i) * 0.35), ev)).coreC);

export function modeAt(t, ev, ch) {
  const iso = isolateAt(t, ev).a;
  if (ch.ex > 0.5) return ['EXPLODED VIEW', '7 LAYERS · VERTICAL STACK'];
  if (iso === 'core' && ch.focus > 0.5) return ['CORE ISOLATED', 'INDUCTION CORE · STATOR'];
  if (iso === 'coils' && ch.focus > 0.5) return ['COILS ISOLATED', `${AD.coils} FIELD COILS`];
  if (iso === 'thrusters' && ch.focus > 0.5) return ['THRUSTERS ISOLATED', `${AD.thrusters} RADIAL UNITS`];
  if (iso === 'hull' && ch.focus > 0.5) return ['HULL ISOLATED', '8 ARMOUR SECTORS'];
  if (ch.cut > 0.5) return ['CUTAWAY', 'HYDRAULIC SECTORS OPEN'];
  return ['HOVERING', 'FIELD STABLE'];
}
