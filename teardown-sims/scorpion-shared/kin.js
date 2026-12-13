// Telson SC-8 kinematics: pure math, no three.js. Body space is millimetres: x to the robot's left, y up, z forward
// (the sensor head at +z), origin at the body centre, the ground at y = -SC.bodyH.
//
// One master input: the operation clock. The operator's actions (timeline.json beats, or the live page's clicks) are
// a list of events; program(t, events) turns them into channels (gait phase, walk level, claw aperture, leg lift,
// tail strike, how far each assembly is pulled apart), and pose(channels) turns the channels into every joint and
// every number the console shows. Nothing is keyframed by hand.

export const SC = {
  mass: 4.2, // kg, the whole robot
  bodyH: 100, // hip height above the ground
  hipX: 62, // hips sit this far either side of the spine
  hipZ: [70, 26, -18, -62], // legs 1..4, front to back
  coxa: 30,
  femur: 84,
  tibia: 150,
  reach: [162, 152, 154, 172], // nominal foot distance from the hip, horizontal
  yaw0: [52, 18, -16, -48], // nominal leg direction, degrees from straight out toward the head
  stride: 72, // foot travel per step at full walk
  lift: 40, // foot clearance in swing
  duty: 0.6, // fraction of a cycle each foot is on the ground
  freq: 1.3, // strides per second at full walk
  kneeStall: 1.5, // N·m, knee servo stall torque
  tailBase: [0, 26, -212],
  tailLen: [84, 80, 76, 72, 68],
  tailRest: [46, 34, 34, 34, 30], // joint pitch, degrees; the sum is the curl
  tailStrike: [64, -6, -20, -24, -30], // added at a full strike: the base swings forward, the tip straightens out over the head
  tailMass: [0.16, 0.15, 0.14, 0.13, 0.12],
  telsonMass: 0.18,
  telson: 58,
  sting: 46,
  clawBase: [44, 8, 150],
  clawLen: [72, 86, 104],
  finger: 78,
  apertureMax: 34, // degrees
  gripMax: 26, // N: 0.9 N·m servo × 2.4 gear × 0.85 / 70 mm finger lever
};
// alternating tetrapod: L1 R2 L3 R4 step together, then R1 L2 R3 L4
export const LEGS = [];
for (const s of [1, -1]) for (let i = 0; i < 4; i++) LEGS.push({id: `${s > 0 ? 'L' : 'R'}${i + 1}`, s, i, off: ((i + (s > 0 ? 0 : 1)) % 2) * 0.5});
export const ASSEMBLIES = ['hero', 'clawL', 'tail', 'legL2', 'carapace', 'sensors', 'strike'];
export const G = 9.81;
const D2R = Math.PI / 180;
const mod1 = (x) => x - Math.floor(x);
const smoother = (x) => {
  const u = Math.min(1, Math.max(0, x));
  return u * u * u * (u * (u * 6 - 15) + 10);
};
const ss = (a, b, t) => smoother((t - a) / (b - a));
const add = (a, b, k = 1) => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k];
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const len = (a) => Math.hypot(a[0], a[1], a[2]);
const norm = (a) => {
  const l = len(a) || 1;
  return [a[0] / l, a[1] / l, a[2] / l];
};

// ------------------------------------------------------------ the program: events → channels
/** the assembly isolated at t (the last isolate event), and when it came on */
export const isolateAt = (t, ev) => {
  const e = ev.filter((x) => x.op === 'isolate' && x.t <= t).pop();
  return e ? {a: e.a, t: e.t} : {a: 'hero', t: -9};
};
/** 0..1, eased: how far assembly a is isolated at t (in over 0.9 s, out over 0.6 s) */
export const isoK = (a, t, ev) => {
  const list = ev.filter((x) => x.op === 'isolate');
  let cur = null;
  let t0 = -9;
  for (const e of list) {
    if (e.t > t) break;
    cur = e.a;
    t0 = e.t;
  }
  if (cur === a) return ss(t0, t0 + 0.9, t);
  // it was on before the current one: fade out from when it was replaced
  const idx = list.findIndex((e) => e.t === t0);
  if (idx > 0 && list[idx - 1].a === a) return 1 - ss(t0, t0 + 0.6, t);
  return 0;
};
/** a display toggle (labels, exploded, turntable, trace): on/off and its eased 0..1 */
export const toggleK = (key, t, ev, dur = 0.8) => {
  let on = 0;
  let last = -9;
  for (const e of ev) if (e.op === 'display' && e.a === key && e.t <= t) (on = 1 - on), (last = e.t);
  const k = ss(last, last + dur, t);
  return {on, k: on ? k : 1 - k, since: t - last};
};
export const walkK = (t, ev) => {
  let on = 0;
  let last = -9;
  for (const e of ev) if (e.op === 'walk' && e.t <= t) (on = e.a === 'on' ? 1 : 0), (last = e.t);
  const k = ss(last, last + 1.2, t);
  return on ? k : 1 - k;
};
/** the strike: a wind-up (the tail curls tighter), a fast stab forward, a hold, the recovery. -0.35..1 */
export const strikeProfile = (u) => {
  if (u < 0 || u > 2.2) return 0;
  if (u < 0.6) return -0.35 * ss(0, 0.6, u);
  if (u < 0.85) return -0.35 + 1.35 * ss(0.6, 0.85, u);
  if (u < 1.4) return 1;
  return 1 - ss(1.4, 2.2, u);
};
export const strikeAt = (t, ev) => {
  let s = 0;
  for (const e of ev) if (e.op === 'isolate' && e.a === 'strike' && e.t <= t) s = strikeProfile(t - e.t - 0.5);
  return s;
};
/** gait phase: the integral of the stride rate, tabulated once for a fixed event list (the film) */
export function phaseTable(ev, dur, dt = 1 / 240) {
  const P = [0];
  for (let t = 0; t <= dur + 1; t += dt) P.push(P[P.length - 1] + SC.freq * walkK(t + dt / 2, ev) * dt);
  return (t) => {
    const u = Math.max(0, Math.min(P.length - 2, t / dt));
    const i = Math.floor(u);
    return P[i] + (P[i + 1] - P[i]) * (u - i);
  };
}
/** every channel at clock t; phase comes from the table (film) or the caller's own integral (live page) */
export function program(t, ev, phase) {
  const ex = toggleK('exploded', t, ev, 1.0).k;
  return {
    phase,
    walk: walkK(t, ev),
    aperture: SC.apertureMax * isoK('clawL', t, ev),
    raise: isoK('clawL', t, ev),
    liftL2: isoK('legL2', t, ev),
    strike: strikeAt(t, ev),
    apart: {
      clawL: Math.max(isoK('clawL', t, ev) * 0.6, ex),
      tail: Math.max(isoK('tail', t, ev), ex),
      legL2: Math.max(isoK('legL2', t, ev) * 0.7, ex),
      carapace: Math.max(isoK('carapace', t, ev), ex),
      sensors: Math.max(isoK('sensors', t, ev), ex),
      all: ex,
    },
  };
}

// ------------------------------------------------------------ pose: channels → joints
/** a chain of points pulled apart: every segment slides gap mm further along its own direction */
export const apart = (pts, gap) => {
  const out = [pts[0]];
  let shift = [0, 0, 0];
  for (let i = 1; i < pts.length; i++) {
    shift = add(shift, norm(sub(pts[i], pts[i - 1])), gap);
    out.push(add(pts[i], shift));
  }
  return out;
};
/** the foot target of one leg in body space: its gait cycle, the single-leg lift */
export function footOf(L, ch) {
  const a = SC.yaw0[L.i] * D2R;
  const hip = [L.s * SC.hipX, 0, SC.hipZ[L.i]];
  const R = SC.reach[L.i];
  let foot = [hip[0] + L.s * Math.cos(a) * R, -SC.bodyH, hip[2] + Math.sin(a) * R];
  const u = mod1(ch.phase + L.off);
  const S = SC.stride * ch.walk;
  let dz;
  let dy = 0;
  let stance = true;
  if (u < SC.duty) dz = S * (0.5 - u / SC.duty);
  else {
    const w = (u - SC.duty) / (1 - SC.duty);
    dz = S * (-0.5 + smoother(w));
    dy = SC.lift * ch.walk * Math.sin(Math.PI * w);
    stance = dy < 2;
  }
  foot = add(foot, [0, dy, dz]);
  if (L.id === 'L2' && ch.liftL2 > 0) {
    const k = ch.liftL2;
    foot = add(foot, [-L.s * 10 * k, 140 * k, 40 * k]);
    if (k > 0.05) stance = false;
  }
  return {hip, foot, stance, lifted: dy};
}
/** two-link leg IK, knee up: hip yaw, coxa end, knee, foot, and the joint angles in degrees */
export function legIK(L, hip, foot) {
  const v = sub(foot, hip);
  const yaw = Math.atan2(v[2], L.s * v[0]);
  const dir = [L.s * Math.cos(yaw), 0, Math.sin(yaw)];
  const c = add(hip, dir, SC.coxa);
  const r = Math.hypot(v[0], v[2]) - SC.coxa;
  const dy = v[1];
  const D = Math.min(SC.femur + SC.tibia - 0.5, Math.hypot(r, dy));
  const A = Math.acos(Math.min(1, (SC.femur ** 2 + D * D - SC.tibia ** 2) / (2 * SC.femur * D)));
  const fp = Math.atan2(dy, r) + A;
  const knee = add(add(c, dir, SC.femur * Math.cos(fp)), [0, SC.femur * Math.sin(fp), 0]);
  const kneeAng = Math.acos(Math.min(1, (SC.femur ** 2 + SC.tibia ** 2 - D * D) / (2 * SC.femur * SC.tibia)));
  return {yaw: yaw / D2R, femurPitch: fp / D2R, knee: kneeAng / D2R, pts: [hip, c, knee, foot], dir};
}
export function clawOf(s, ch) {
  const raise = s > 0 ? ch.raise : 0;
  const ang = [
    [s * (58 + 8 * raise), 14 + 16 * raise],
    [-s * (52 + 10 * raise), -8 + 2 * raise],
    [-s * 18, -12 - 8 * raise],
  ];
  const base = [s * SC.clawBase[0], SC.clawBase[1], SC.clawBase[2]];
  const pts = [base];
  let yaw = 0;
  let pitch = 0;
  for (let i = 0; i < 3; i++) {
    yaw += ang[i][0];
    pitch += ang[i][1];
    const d = [Math.sin(yaw * D2R) * Math.cos(pitch * D2R), Math.sin(pitch * D2R), Math.cos(yaw * D2R) * Math.cos(pitch * D2R)];
    pts.push(add(pts[i], d, SC.clawLen[i]));
  }
  const ap = s > 0 ? ch.aperture : 12;
  return {pts, yaw, pitch, aperture: ap};
}
export function tailOf(ch) {
  const ang = SC.tailRest.map((a, i) => a + SC.tailStrike[i] * ch.strike);
  const pts = [SC.tailBase];
  let cum = 0;
  const dirs = [];
  for (let i = 0; i < 5; i++) {
    cum += ang[i];
    const d = [0, Math.sin(cum * D2R), -Math.cos(cum * D2R)];
    dirs.push(d);
    pts.push(add(pts[i], d, SC.tailLen[i]));
  }
  // the telson bulb continues the curl, the stinger hooks down from it
  const tAng = cum + 26;
  const td = [0, Math.sin(tAng * D2R), -Math.cos(tAng * D2R)];
  const bulb = add(pts[5], td, SC.telson);
  const sAng = tAng + 52;
  const tip = add(bulb, [0, Math.sin(sAng * D2R), -Math.cos(sAng * D2R)], SC.sting);
  return {ang, curl: cum, pts: [...pts, bulb, tip], dirs, stinger: sAng};
}

/** the whole robot for one set of channels, with every number the console reads */
export function pose(ch) {
  const legs = LEGS.map((L) => {
    const f = footOf(L, ch);
    const ik = legIK(L, f.hip, f.foot);
    return {...L, ...f, ...ik};
  });
  const onGround = legs.filter((l) => l.stance);
  const n = Math.max(1, onGround.length);
  const load = (SC.mass * G) / n; // N per foot in stance, shared evenly
  for (const l of legs) {
    // knee torque: the foot's load times its horizontal lever about the knee
    const lever = Math.hypot(l.pts[3][0] - l.pts[2][0], l.pts[3][2] - l.pts[2][2]) / 1000;
    const swing = 0.11 * 9.81 * 0.06; // an unloaded leg holds its own weight only
    l.torque = l.stance ? load * lever : swing;
    l.servo = Math.min(1, l.torque / SC.kneeStall);
  }
  const clawL = clawOf(1, ch);
  const clawR = clawOf(-1, ch);
  const tail = tailOf(ch);
  // tail base torque from gravity: each link's mass at its centre, levered fore and aft of the base joint
  let tq = 0;
  for (let i = 0; i < 5; i++) tq += SC.tailMass[i] * G * Math.abs((tail.pts[i][2] + tail.pts[i + 1][2]) / 2 - SC.tailBase[2]) / 1000;
  tq += SC.telsonMass * G * Math.abs(tail.pts[6][2] - SC.tailBase[2]) / 1000;
  const grip = SC.gripMax * (1 - ch.aperture / SC.apertureMax);
  const speed = SC.stride * SC.freq * ch.walk / SC.duty; // mm/s over the ground
  const driveLoad = legs.reduce((a, l) => a + l.servo, 0) / 8 * (1 + 0.7 * ch.walk) + 0.18 * Math.abs(ch.strike);
  return {legs, clawL, clawR, tail, onGround: onGround.length, load, tailTorque: tq, grip, speed, stride: SC.freq * ch.walk, driveLoad: Math.min(1, driveLoad)};
}

/** the operation mode line the console shows, from the clock and the events */
export function modeAt(t, ev, ch) {
  if (toggleK('exploded', t, ev).on) return ['EXPLODED', 'ALL ASSEMBLIES · 100% APART'];
  const iso = isolateAt(t, ev).a;
  if (iso === 'strike' && Math.abs(ch.strike) > 0.02) return ['STRIKE', ch.strike < 0 ? 'TAIL · WIND-UP' : 'TAIL · STINGER OUT'];
  if (ch.walk > 0.05) return ['WALKING', `TETRAPOD GAIT · ${Math.round(ch.walk * 100)}% STRIDE`];
  const pct = (k) => `${Math.round(k * 100)}% APART`;
  if (iso === 'clawL') return ['CLAW L OPEN', `CLAW L · ${pct(ch.apart.clawL / 0.6)}`];
  if (iso === 'tail') return ['TAIL APART', `TAIL · ${pct(ch.apart.tail)}`];
  if (iso === 'legL2') return ['LEG L2 LIFT', `LEG L2 · ${Math.round(ch.liftL2 * 140)} MM UP`];
  if (iso === 'carapace') return ['CARAPACE OPEN', `PLATES · ${pct(ch.apart.carapace)}`];
  if (iso === 'sensors') return ['SENSOR HEAD', `HEAD · ${pct(ch.apart.sensors)}`];
  return ['STANDING', '8 FEET · LOAD SHARED'];
}
