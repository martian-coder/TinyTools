// The spin-up's clock: rpm, on-screen crank speed and crank angle. The twelve scene imports THETA_END from here so
// its crank picks up exactly where this one stops.
import {shownDps} from '../teardown-v12/kin.js';
import {integrate, keyed, mix} from '../teardown-v12/timing.js';
import TL from './timeline.json';

export {TL};
export const rpmAt = keyed(TL.rpm);
// while a caption explains the strokes the crank turns slowly (at most 420°/s); elsewhere it follows shownDps(),
// which keeps getting faster as the real rpm climbs (fastW blends between the two)
export const fastW = keyed(TL.fastW);
export const rateAt = (t) => mix(Math.min(rpmAt(t) * 6, 420), shownDps(rpmAt(t)), fastW(t));
export const slowAt = (t) => Math.max(1, (rpmAt(t) * 6) / Math.max(1e-6, rateAt(t)));
// cylinder 1 starts just before its firing TDC; the main film stops its crank on the same angle (mod 720)
export const TH0 = 330;
const raw = integrate(rateAt, TL.duration);
export const thetaAt = (t) => TH0 + raw(t);
export const THETA_END = thetaAt(TL.duration);
