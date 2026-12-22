"""Flicker check for tracked paint-outs: each region is locked to its panel, then compared frame to frame.
python3 qc/flicker.py old.mp4 new.mp4   prints the second difference in time (mean / worst frame) for source, old, new."""
import sys, os, json, cv2, numpy as np
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, H)
import v5_scene2_fx as S2
T = json.load(open(S2.TRACK)); S2._tr = T
def rd(p):
    c = cv2.VideoCapture(p); o = []
    while True:
        ok, f = c.read()
        if not ok: return o
        o.append(f)
V = {"source": S2._read(H + "/src1080/N03_s.mp4", 192, 486)}
for p in sys.argv[1:]: V[os.path.basename(p)] = rd(p)
for k in S2.SEEDS:
    for n, F in V.items():
        c = np.array([cv2.GaussianBlur(cv2.warpAffine(f, S2._mat(k, i + 6), S2.SZ), (0, 0), 2)[60:156, 60:300] for i, f in enumerate(F)], np.float32)
        d = np.abs(c[2:] - 2 * c[1:-1] + c[:-2]).mean((1, 2, 3)); print(k, f"{n:14s} mean {d.mean():.2f}  p95 {np.percentile(d, 95):.2f}  worst {d.max():.2f} at frame {d.argmax() + 1}")
