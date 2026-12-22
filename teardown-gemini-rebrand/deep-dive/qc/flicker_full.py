"""Whole-frame blink check of scene 1 against its source clip: python3 qc/flicker_full.py scene01.mp4
Blink = the middle frame differs from BOTH neighbours in the same direction, by more than the source does there
(plain movement mostly drops out; thin lettering in motion still shows a little, so look at the frames it names)."""
import sys, cv2, numpy as np
a, b = cv2.VideoCapture(sys.argv[1]), cv2.VideoCapture("src1080/N03_s.mp4"); a.set(1, 54); b.set(1, 55)
def rd(c): ok, f = c.read(); return cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.float32) if ok else None
def blink(z):
    p, n = z[1] - z[0], z[1] - z[2]
    return cv2.resize(np.minimum(abs(p), abs(n)) * (np.sign(p) == np.sign(n)), (80, 45), interpolation=cv2.INTER_AREA)
A, B, out = [], [], {}
for i in range(54, 383):
    x, y = rd(a), rd(b)
    if x is None or y is None: break
    A, B = (A + [x])[-3:], (B + [y])[-3:]
    if len(A) < 3: continue
    d = blink(A) - blink(B)
    for r, c in zip(*np.where(d > 3)): out.setdefault((int(c) * 24 // 96 * 96, int(r) * 24 // 96 * 96), []).append((round(float(d[r, c]), 1), i - 1))
for k, v in sorted(out.items(), key=lambda t: -max(t[1])[0]): print("at", k, "tiles:", len(v), "worst (excess, frame):", max(v))
