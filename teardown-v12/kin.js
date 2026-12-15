// V12 kinematics, after the 1991 Honda RA121E (Version 3): a 60° V12, 86.5 mm bore x 49.6 mm stroke, 3,497 cc.
// Sources: global.honda (60° V12, 3,497 cc) and Autosport (86.5 x 49.6 mm from Honda's post-1992 engineering papers).
// NOT published, assumed here and flagged: the rod length (112 mm), the bore pitch (100 mm), the bank stagger (20 mm),
// the compression height (22 mm) and the cylinder numbering. Engine space is millimetres: crank axis on z
// (front = +z), y up, left bank on +x.
export const E = {bore: 86.5, r: 49.6 / 2, rod: 112, compH: 22, pitch: 100, stagger: 20, vee: 60};
export const STROKE = 2 * E.r;
export const DISPLACEMENT_CC = (12 * Math.PI * (E.bore / 2) ** 2 * STROKE) / 1000; // 3,497.6 cc, a hand check
export const DECK = E.r + E.rod + E.compH + 1.2; // crank axis to the deck along the bore

const D2R = Math.PI / 180;
const half = (E.vee / 2) * D2R;
// bank frames in the XY plane: b along the bore (up and out), p across the bank, outboard
export const BANK = {
  L: {b: [Math.sin(half), Math.cos(half)], p: [Math.cos(half), -Math.sin(half)], rotZ: -half, out: 1},
  R: {b: [-Math.sin(half), Math.cos(half)], p: [-Math.cos(half), -Math.sin(half)], rotZ: half, out: -1},
};
// six throws 120° apart, mirrored front to back (1&6, 2&5, 3&4 share a phase): angles clockwise from +y, from the front
export const THROW_PHASE = [0, 120, 240, 240, 120, 0];
export const throwZ = (k) => (2.5 - k) * E.pitch;
// cylinders 1..6 on the left bank, 7..12 on the right; the left bank sits a stagger ahead (two rods share a pin)
export const CYL = Array.from({length: 12}, (_, i) => {
  const bank = i < 6 ? 'L' : 'R';
  const k = i % 6;
  return {c: i + 1, bank, k, z: throwZ(k) + (bank === 'L' ? E.stagger / 2 : -E.stagger / 2)};
});

const mod = (a, m) => ((a % m) + m) % m;
export const pinXY = (k, th) => {
  const a = (th + THROW_PHASE[k]) * D2R;
  return [E.r * Math.sin(a), E.r * Math.cos(a)];
};
/** cylinder i (0-based) at crank angle th: s, the pin distance along the bore; P, the crank pin; rodAng, the rod's lean */
export const piston = (i, th) => {
  const cy = CYL[i];
  const B = BANK[cy.bank];
  const P = pinXY(cy.k, th);
  const pb = P[0] * B.b[0] + P[1] * B.b[1];
  const pp = P[0] * B.p[0] + P[1] * B.p[1];
  const s = pb + Math.sqrt(E.rod * E.rod - pp * pp);
  return {s, P, pp, pb};
};
export const S_TDC = E.r + E.rod;

// TDC of each cylinder: the crank angle where its pin points up its bore. Of each mirrored pair, the rear one fires
// a turn later, so the 12 firing points fall 60° apart over the 720° cycle (an even-firing V12).
const bankDeg = {L: E.vee / 2, R: -E.vee / 2};
export const FIRE = CYL.map((cy) => mod(bankDeg[cy.bank] - THROW_PHASE[cy.k], 360) + (cy.k >= 3 ? 360 : 0));
export const ORDER = CYL.map((cy) => cy.c).sort((a, b) => FIRE[a - 1] - FIRE[b - 1]);
/** degrees after this cylinder's firing TDC, 0..720: 0-180 power, 180-360 exhaust, 360-540 intake, 540-720 compression */
export const psi = (i, th) => mod(th - FIRE[i], 720);
/** 0..1, how hot the charge is: a flash at ignition that fades over the first 90° of the power stroke */
export const burn = (i, th) => {
  const p = psi(i, th);
  return p < 90 ? Math.pow(1 - p / 90, 1.6) : 0;
};

// ------------------------------------------------------------ on-screen crank speed
// Real speed is far beyond a 30 fps frame (13,000 rpm = 2,600° a frame), so the films show the crank slowed down, but
// the slow-down shrinks as the rpm climbs: the on-screen speed keeps rising with the real one, all the way to the
// 120° a frame where the eye still reads a stroke (with motion blur), instead of being held at one capped speed.
const SPD = [[250, 900], [1000, 1300], [4000, 2000], [9000, 2900], [13000, 3600]]; // [rpm, shown °/s]
export const shownDps = (rpm) => {
  if (rpm <= SPD[0][0]) return (rpm / SPD[0][0]) * SPD[0][1];
  for (let k = 0; k < SPD.length - 1; k++) {
    const [r0, d0] = SPD[k];
    const [r1, d1] = SPD[k + 1];
    if (rpm <= r1) return d0 + (d1 - d0) * (Math.log(rpm / r0) / Math.log(r1 / r0));
  }
  return SPD[SPD.length - 1][1] * Math.pow(rpm / SPD[SPD.length - 1][0], 0.6);
};
/** motion-blur sub-frames for a crank turning dps °/s at fps: none below ~28° a frame, then 2, then 3 */
export const blurSamples = (dps, fps = 30) => (dps / fps < 28 ? 1 : dps / fps < 60 ? 2 : 3);
