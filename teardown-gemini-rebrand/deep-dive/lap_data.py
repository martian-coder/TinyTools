"""python3 lap_data.py: writes cg/lap.json, the path, speeds and driving line that cg/lap.html drives (all from maths_v12.lap())."""
import json, os, numpy as np, maths_v12 as M
Z = M.lap(); n = len(Z["k"]); ds = Z["ds"]
def g(x, s): f = np.fft.fftfreq(n, ds); return np.fft.ifft(np.fft.fft(x) * np.exp(-2 * (np.pi * f * s) ** 2)).real
off = np.clip((g(Z["k"], 22) - 1.15 * g(Z["k"], 95)) * 520, -4.6, 4.6); off = g(off, 14)            # wide in, across the inside, wide out
xy = Z["xy"]; t = np.roll(xy, -1, 0) - np.roll(xy, 1, 0); t /= np.linalg.norm(t, axis=1)[:, None]
r = lambda a, d=5: [round(float(v), d) for v in a]
json.dump(dict(ds=ds, T=Z["T"], x=r(xy[:, 0], 3), y=r(xy[:, 1], 3), tx=r(t[:, 0], 6), ty=r(t[:, 1], 6), k=r(g(Z["k"], 5), 6), t=r(Z["t"]), v=r(g(Z["v"], 3), 3), off=r(off, 4), yaw=r(np.gradient(off) / ds), gx=r(g(Z["gx"], 7), 4), gy=r(g(Z["gy"], 5), 4)), open(os.path.dirname(os.path.abspath(__file__)) + "/cg/lap.json", "w"))
print(n, "points", np.abs(off).max())
