// Shared timing helpers for the V12 films: keyed curves (smoother between keys) and the crank angle integrated from an
// on-screen speed, tabulated once so every frame is a pure lookup. Each scene's timing.js builds on these, and the next
// scene imports the previous one's, so the crank angle, its speed and the camera match exactly across every join.
export const clamp01 = (x) => Math.min(1, Math.max(0, x));
export const smoother = (x) => {
  const u = clamp01(x);
  return u * u * u * (u * (u * 6 - 15) + 10);
};
export const mix = (a, b, k) => a + (b - a) * k;
export const mod = (a, m) => ((a % m) + m) % m;
/** [[t, v], ...] -> v(t), smoother between keys */
export const keyed = (K) => (t) => {
  if (t <= K[0][0]) return K[0][1];
  for (let i = 0; i < K.length - 1; i++) {
    const [t0, v0] = K[i];
    const [t1, v1] = K[i + 1];
    if (t <= t1) return t1 - t0 < 1e-9 ? v1 : mix(v0, v1, smoother((t - t0) / (t1 - t0)));
  }
  return K[K.length - 1][1];
};
/** integral of rate (°/s) from 0, tabulated at 600 Hz: returns raw(t) with raw(0) = 0 */
export const integrate = (rate, duration) => {
  const DT = 1 / 600;
  const TH = new Float64Array(Math.ceil((duration + 1) / DT) + 2);
  for (let i = 1; i < TH.length; i++) TH[i] = TH[i - 1] + rate((i - 0.5) * DT) * DT;
  return (t) => {
    const x = Math.max(0, t) / DT;
    const i = Math.min(TH.length - 2, Math.floor(x));
    return mix(TH[i], TH[i + 1], x - i);
  };
};
