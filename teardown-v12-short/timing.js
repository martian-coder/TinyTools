// The main film's clock and camera, shared with the inserts: the spin-up opens on this film's camera at the split and
// the twelve scene ends on it. Segment A (0 to split) stops the crank on the spin-up's first angle; segment B (from the
// split) carries on from the twelve scene's last angle.
import {THETA_END as TWELVE_END} from '../teardown-v12-twelve/timing.js';
import {shownDps} from '../teardown-v12/kin.js';
import {clamp01, integrate, keyed, mix, mod, smoother} from '../teardown-v12/timing.js';
import TL from './timeline.json';

export {TL};
const D2R = Math.PI / 180;
export const SPLIT = TL.split;
export const rpmAt = keyed(TL.rpm);
// the picture runs the crank 100x slowed; in the 13,000 rpm finale (fastW) it follows shownDps() instead
const SLOW = 100;
export const fastW = keyed(TL.fastW);
export const rateAt = (t) => mix((rpmAt(t) * 6) / SLOW, shownDps(rpmAt(t)), fastW(t));
const raw = integrate(rateAt, TL.duration);
const OFF_A = mod(330 - 30 - raw(SPLIT), 720);
/** crank angle; side = which segment a blur sub-frame belongs to (defaults to t's own) */
export const thetaAt = (t, side = t >= SPLIT) => (side ? TWELVE_END + raw(t) - raw(SPLIT) : 30 + OFF_A + raw(Math.min(t, SPLIT)));

const backOut = (x) => {
  const u = clamp01(x);
  const c = 1.4;
  return 1 + (c + 1) * Math.pow(u - 1, 3) + c * Math.pow(u - 1, 2);
};
export const explodeAt = (t) => {
  const o = {};
  for (const k of Object.keys(TL.explode)) {
    const out = backOut((t - TL.explode[k]) / TL.partDur);
    // going back on: ease-in, so the part arrives with speed and the seat clunk has something to stop
    const back = clamp01((t - TL.assemble[k]) / (TL.partDur * 0.8)) ** 2;
    o[k] = t < TL.explode[k] ? 0 : out * (1 - back);
  }
  // the bores scene: heads, covers and intake fly higher so the camera can look down on the deck
  const [b0, b1, b2, b3] = TL.boost;
  const boost = smoother((t - b0) / (b1 - b0)) * (1 - smoother((t - b2) / (b3 - b2)));
  o.head += 3.2 * boost;
  o.cover += 1.9 * boost;
  o.intake += 5.5 * boost;
  return o;
};
export const cutAt = (t) => {
  const on = smoother((t - TL.cut[0]) / (TL.cut[1] - TL.cut[0]));
  const off = smoother((t - TL.uncut[0]) / (TL.uncut[1] - TL.uncut[0]));
  const k = on * (1 - off);
  return k < 0.001 ? 5000 : mix(700, 130, k);
};
/** camera: eased between keys, a shake at full revs; az/el in radians, d already scaled for the portrait frame */
export const camAt = (t) => {
  const K = TL.cams;
  let i = 0;
  while (i < K.length - 2 && t >= K[i + 1].t) i++;
  const a = K[i];
  const b = K[i + 1];
  const k = b.t - a.t < 0.05 ? (t >= b.t ? 1 : 0) : smoother((t - a.t) / (b.t - a.t));
  const o = {};
  for (const key of ['tx', 'ty', 'tz', 'az', 'el', 'd']) o[key] = mix(a[key], b[key], k);
  const sh = clamp01((rpmAt(t) - 9000) / 4000) * 0.35;
  o.az += sh * (Math.sin(t * 61.3) * 0.6 + Math.sin(t * 37.1) * 0.4);
  o.el += sh * (Math.sin(t * 53.7) * 0.6 + Math.sin(t * 29.3) * 0.4);
  o.az *= D2R;
  o.el *= D2R;
  // portrait framing: back off so the engine sits between the caption block (top) and the info row (bottom)
  o.d *= 1.28;
  o.sy = 70;
  o.up = [0, 1, 0];
  return o;
};
