"""SIDE and WHEEL (one take in the source): the made-up round badge beside the air intake is painted back to plain red.
    python3 clean_side.py          works on src1080/SIDE.mp4 and src1080/WHEEL.mp4 in place"""
import subprocess, os, cv2, numpy as np
H = os.path.dirname(os.path.abspath(__file__)) + "/src1080/"; X, Y, R = 922, 336, 27      # where it sits 8 s into SIDE
def read(p):
    c = cv2.VideoCapture(p); o = []
    while 1:
        ok, f = c.read()
        if not ok: return o
        o.append(f)
def write(p, F):
    q = p[:-4] + ".part.mp4"; h, w = F[0].shape[:2]; e = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", "24", "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "12", "-pix_fmt", "yuv420p", "-vf", "scale=out_color_matrix=bt709", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", q], stdin=-1)
    for f in F: e.stdin.write(f.tobytes())
    e.stdin.close(); e.wait(); os.replace(q, p)
S, W = read(H + "SIDE.mp4"), read(H + "WHEEL.mp4"); A = W[:84] + S; n0 = 84; i0 = n0 + 192; pos = {i0: (X, Y)}
for step in (-1, 1):
    i, (x, y) = i0, pos[i0]
    while 0 <= i + step < len(A):
        r = 44; t = A[i][y - r:y + r, x - r:x + r]; s = 60; j = i + step; a, b = max(0, y - r - s), max(0, x - r - s); m = cv2.matchTemplate(A[j][a:y + r + s, b:x + r + s], t, cv2.TM_CCOEFF_NORMED); _, v, _, p = cv2.minMaxLoc(m)
        if v < .80: break
        x, y, i = b + p[0] + r, a + p[1] + r, j
        if not (r < x < 1920 - r and r < y < 1080 - r): break
        pos[i] = (x, y)
P = {}
for i, (x, y) in pos.items():      # the ring itself says where its centre is and how big it has become
    w = A[i][max(0, y - 50):y + 50, max(0, x - 50):x + 50].astype(np.float32); g = w[..., :2].min(2); z = (g > max(60, np.percentile(g, 90) * .8)) * 1.; yy, xx = np.nonzero(z); d = np.hypot(xx - min(50, x), yy - min(50, y)) < 44; P[i] = (x, y, len(xx))
    if d.sum() > 60: xx, yy = xx[d], yy[d]; cx, cy = np.median(xx), np.median(yy); q = np.hypot(xx - cx, yy - cy) < 40; P[i] = (max(0, x - 50) + (xx[q].min() + xx[q].max()) / 2, max(0, y - 50) + (yy[q].min() + yy[q].max()) / 2, max(np.ptp(xx[q]), np.ptp(yy[q])) / 2)
K = sorted(P); Q = np.array([P[i] for i in K]); med = lambda v, n: np.array([np.median(v[max(0, j - n):j + n + 1]) for j in range(len(v))])
for c, n in ((0, 3), (1, 3), (2, 8)): Q[:, c] = cv2.GaussianBlur(med(Q[:, c], n)[None].astype(np.float32), (0, 0), 1.5, borderType=cv2.BORDER_REPLICATE)[0]
for i, (x, y, r) in zip(K, Q):
    f = A[i]; r = int(np.clip(r + 7, 24, 42)); x, y = int(round(x)), int(round(y)); w = f[y - 70:y + 70, x - 70:x + 70]
    if w.shape[:2] != (140, 140): continue
    k = np.zeros((140, 140), np.uint8); cv2.circle(k, (70, 70), r, 255, -1); g = cv2.inpaint(w, k, 7, cv2.INPAINT_TELEA); g = cv2.GaussianBlur(g, (0, 0), 3).astype(np.float32); a = cv2.GaussianBlur(k, (0, 0), 2)[..., None] / 255.; w[:] = np.clip(w * (1 - a) + g * a, 0, 255).astype(np.uint8)
write(H + "SIDE.mp4", A[84:]); write(H + "WHEEL.mp4", A[:84]); print("badge followed over frames", min(pos), "to", max(pos), "of", len(A), "ends at", pos[min(pos)])
