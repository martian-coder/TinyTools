"""Scene 2 (garage walk-around, N03_s 8-20.3 s): paint out two garbled generator 'words' on the garage car.

A: a garbled 'BYTE ...' strip on the black carbon behind the sidepod.
B: a garbled small 'BYTFLARE' on the red bodywork below the halo.
Each is tracked (LK optical flow + partial-affine fit around the patch, seeded at 14.0 s) and its light glyph pixels
are inpainted away, so the panel reads as clean paint / carbon. Track cached in v5_scene2_track.json.
"""
import os, json
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__))
TRACK = os.path.join(HERE, "v5_scene2_track.json")
SEED_T = 14.0
SEEDS = {"A": [1476, 410, 1604, 450], "B": [1146, 455, 1230, 490]}
T0, T1, FPS = 8.0, 20.35, 24
_track = None

def _frames(src):
    cap = cv2.VideoCapture(src)
    cap.set(cv2.CAP_PROP_POS_MSEC, T0 * 1000)
    out = []
    while True:
        ok, f = cap.read()
        t = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000 - 1 / FPS
        if not ok or t > T1: break
        out.append((round(t, 4), cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)))
    return out

def _step(g0, g1, box):
    """LK flow of corner features inside the patch only (the glyphs themselves), similarity fit with RANSAC"""
    x0, y0, x1, y1 = box; P = 4
    m = np.zeros_like(g0); m[max(0, int(y0 - P)):int(y1 + P), max(0, int(x0 - P)):int(x1 + P)] = 255
    p0 = cv2.goodFeaturesToTrack(g0, 80, 0.02, 3, mask=m)
    if p0 is None or len(p0) < 5: return box
    p1, st, err = cv2.calcOpticalFlowPyrLK(g0, g1, p0, None, winSize=(21, 21), maxLevel=4)
    pb, stb, _ = cv2.calcOpticalFlowPyrLK(g1, g0, p1, None, winSize=(21, 21), maxLevel=4)
    ok = (st.ravel() == 1) & (stb.ravel() == 1) & (np.linalg.norm((pb - p0).reshape(-1, 2), axis=1) < 0.7)
    if ok.sum() < 5: return box
    M, _ = cv2.estimateAffinePartial2D(p0[ok], p1[ok], method=cv2.RANSAC, ransacReprojThreshold=1.0)
    if M is None: return box
    c = np.array([[x0, y0, 1], [x1, y1, 1]], np.float64) @ M.T
    return [float(c[0, 0]), float(c[0, 1]), float(c[1, 0]), float(c[1, 1])]

def build_track(src):
    fr = _frames(src)
    ts = [t for t, _ in fr]
    i0 = int(np.argmin([abs(t - SEED_T) for t in ts]))
    res = {}
    for k, seed in SEEDS.items():
        boxes = [None] * len(fr); boxes[i0] = seed
        for i in range(i0 + 1, len(fr)): boxes[i] = _step(fr[i - 1][1], fr[i][1], boxes[i - 1])
        for i in range(i0 - 1, -1, -1): boxes[i] = _step(fr[i + 1][1], fr[i][1], boxes[i + 1])
        res[k] = boxes
    json.dump(dict(t=ts, boxes=res), open(TRACK, "w"))

def _box(k, ts):
    t = _track["t"]; b = _track["boxes"][k]
    i = int(np.clip(np.searchsorted(t, ts), 1, len(t) - 1))
    u = float(np.clip((ts - t[i - 1]) / max(1e-6, t[i] - t[i - 1]), 0, 1))
    return [b[i - 1][j] * (1 - u) + b[i][j] * u for j in range(4)]

def erase_glyphs(fr, box, pad=10):
    H, W = fr.shape[:2]
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    X0, Y0, X1, Y1 = max(0, x0 - 30), max(0, y0 - 30), min(W, x1 + 30), min(H, y1 + 30)
    if X1 - X0 < 8 or Y1 - Y0 < 8: return
    win = fr[Y0:Y1, X0:X1]
    g = cv2.cvtColor(win, cv2.COLOR_BGR2GRAY)
    th = cv2.morphologyEx(g, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
    m = (th > 28).astype(np.uint8) * 255
    roi = np.zeros_like(m); roi[max(0, y0 - pad - Y0):y1 + pad - Y0, max(0, x0 - pad - X0):x1 + pad - X0] = 255
    m = cv2.dilate(m & roi, np.ones((5, 5), np.uint8))
    if m.any():
        fixed = cv2.inpaint(win, m, 6, cv2.INPAINT_TELEA)
        a = cv2.GaussianBlur(m.astype(np.float32) / 255, (0, 0), 1.5)[:, :, None]
        win[:] = (win * (1 - a) + fixed * a).astype(np.uint8)

def fix_scene2(fr, ts, src):
    global _track
    if not (T0 <= ts <= T1): return fr
    if _track is None:
        if not os.path.exists(TRACK): build_track(src)
        _track = json.load(open(TRACK))
    for k in SEEDS: erase_glyphs(fr, _box(k, ts))
    return fr
