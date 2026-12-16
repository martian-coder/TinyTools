// The twelve scene's clock. It starts on the spin-up's last crank angle and speed, and ends on the main film's slowed
// speed (100x, endW) so the main film can take over without a jump.
import {THETA_END as CRANK_END} from '../teardown-v12-crank/timing.js';
import {shownDps} from '../teardown-v12/kin.js';
import {integrate, keyed, mix} from '../teardown-v12/timing.js';
import TL from './timeline.json';

export {TL};
export const rpmAt = keyed(TL.rpm);
export const fastW = keyed(TL.fastW);
export const endW = keyed(TL.endW);
export const rateAt = (t) => {
  const rpm = rpmAt(t);
  return mix(mix(Math.min(rpm * 6, 420), shownDps(rpm), fastW(t)), (rpm * 6) / 100, endW(t));
};
export const slowAt = (t) => Math.max(1, (rpmAt(t) * 6) / Math.max(1e-6, rateAt(t)));
const raw = integrate(rateAt, TL.duration);
export const TH0 = CRANK_END;
export const thetaAt = (t) => TH0 + raw(t);
export const THETA_END = thetaAt(TL.duration);
