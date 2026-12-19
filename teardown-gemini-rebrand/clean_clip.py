"""Clean one Gemini clip for the BYTEFLARE edit.

- Removes the generator sparkle (bottom right) by filling the spot from neighbouring frames,
  motion-aligned, so moving lasers and bolts pass through it cleanly. Inpainting is only the
  fallback for pixels no neighbour can supply (camera standing still).
- Optionally swaps the placeholder badge on the car cover for a tracked BYTEFLARE decal.
  The badge is locked with template matching from a reference frame in both directions; the
  decal fades with the match score, so it only shows while the badge itself is visible.

usage: python3 clean_clip.py <in.mp4> <out.mp4> [--decal REF_T X0 Y0 X1 Y1 T_START T_END] [--preview f1,f2,... DIR]
"""

import argparse
import subprocess

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ap = argparse.ArgumentParser()
ap.add_argument("src")
ap.add_argument("out")
ap.add_argument("--decal", nargs=7, type=float)
ap.add_argument("--preview", nargs=2)
args = ap.parse_args()
FONT = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
RED = (227, 23, 44)

cap = cv2.VideoCapture(args.src)
FPS = cap.get(cv2.CAP_PROP_FPS)
frames = []
while True:
    ok, f = cap.read()
    if not ok:
        break
    frames.append(f)
N = len(frames)
H, W = frames[0].shape[:2]
orig_gray = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in frames]

# ---------------- sparkle mask (static bright shape in the corner median)
x0, y0, cw, ch = W - 200, H - 180, 200, 180
med = np.median(np.array([orig_gray[i][y0:y0 + ch, x0:x0 + cw] for i in range(0, N, max(1, N // 60))]), 0)
# the sparkle always sits at the same spot (about x 1136-1183, y 576-623 at 1280x720); threshold
# relative to its own surroundings so dim and bright versions are both caught
sx0, sy0, sx1, sy1 = int(W * 1126 / 1280) - x0, int(H * 566 / 720) - y0, int(W * 1194 / 1280) - x0, int(H * 634 / 720) - y0
sub = med[sy0:sy1, sx0:sx1]
thr = np.median(sub) + 0.45 * (sub.max() - np.median(sub))
core = np.zeros_like(med, np.uint8)
core[sy0:sy1, sx0:sx1] = (sub > thr)
hole = np.zeros((H, W), np.uint8)
hole[y0:y0 + ch, x0:x0 + cw] = cv2.dilate(core, np.ones((7, 7), np.uint8))
ys, xs = np.where(hole > 0)
M = 70  # margin of the work box around the hole
BX0, BY0, BX1, BY1 = max(0, xs.min() - M), max(0, ys.min() - M), min(W, xs.max() + M + 1), min(H, ys.max() + M + 1)
BW, BH = BX1 - BX0, BY1 - BY0
hole_box = hole[BY0:BY1, BX0:BX1]
ring = (cv2.dilate(hole_box, np.ones((61, 61), np.uint8)) > 0) & (hole_box == 0)
OFFS = [2, -2, 4, -4, 7, -7, 11, -11, 16, -16, 22, -22, 30, -30, 40, -40]


def box_gray(i):
    return orig_gray[i][BY0:BY1, BX0:BX1]


def motion(i, j):
    """affine mapping box coords of frame j -> frame i, from features around the hole"""
    gi, gj = box_gray(i), box_gray(j)
    pts = cv2.goodFeaturesToTrack(gj, 200, 0.01, 4, mask=ring.astype(np.uint8) * 255)
    if pts is None or len(pts) < 8:
        return None
    p1, st, _ = cv2.calcOpticalFlowPyrLK(gj, gi, pts, None, winSize=(21, 21), maxLevel=3)
    ok = st[:, 0] == 1
    if ok.sum() < 8:
        return None
    A, inl = cv2.estimateAffinePartial2D(pts[ok], p1[ok], method=cv2.RANSAC, ransacReprojThreshold=1.0)
    if A is None or inl.sum() < 8:
        return None
    # check it explains the ring well (rejects frames across a cut or with big parallax)
    warped = cv2.warpAffine(gj, A, (BW, BH), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    err = np.abs(warped.astype(np.float32) - gi.astype(np.float32))[ring].mean()
    return A, err


def unspark(i):
    img = frames[i]
    roi = img[BY0:BY1, BX0:BX1].astype(np.float32)
    cands, weights = [], []
    for o in OFFS:
        j = i + o
        if j < 0 or j >= N:
            continue
        r = motion(i, j)
        if r is None:
            continue
        A, err = r
        if err > 6.0:
            continue
        src = frames[j][BY0:BY1, BX0:BX1]
        w = cv2.warpAffine(src, A, (BW, BH), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
        # where did the hole of frame j land? those pixels are not valid
        hj = cv2.warpAffine(hole_box, A, (BW, BH), flags=cv2.INTER_NEAREST, borderValue=1)
        valid = (hj == 0)
        # small per-candidate brightness match on the ring
        gain = (roi[ring].mean() + 1) / (w[ring].mean() + 1)
        cands.append(np.where(valid[..., None], w * gain, np.nan))
        weights.append(err)
        if len(cands) >= 6:
            break
    fill = None
    if cands:
        stack = np.array(cands)
        fill = np.nanmedian(stack, axis=0)
    tel = cv2.inpaint(img[BY0:BY1, BX0:BX1], hole_box, 7, cv2.INPAINT_TELEA).astype(np.float32)
    if fill is None:
        fill = tel
    else:
        miss = ~np.isfinite(fill[..., 0])
        fill[miss] = tel[miss]
    soft = cv2.GaussianBlur(hole_box.astype(np.float32), (0, 0), 2.0)[..., None]
    soft = np.clip(soft * 1.7, 0, 1)
    out = roi * (1 - soft) + fill * soft
    img[BY0:BY1, BX0:BX1] = np.clip(out, 0, 255).astype(np.uint8)


# ---------------- decal
dec = None
if args.decal:
    ref_t, dx0, dy0, dx1, dy1, t0, t1 = args.decal
    REF = int(round(ref_t * FPS))
    F0, F1 = max(0, int(round(t0 * FPS))), min(N - 1, int(round(t1 * FPS)))
    OLD = np.float32([[dx0, dy0], [dx1, dy0], [dx1, dy1], [dx0, dy1]])
    PADT = 6
    tx0, ty0, tx1, ty1 = int(dx0) - PADT, int(dy0) - PADT, int(dx1) + PADT, int(dy1) + PADT
    TPL = orig_gray[REF][ty0:ty1, tx0:tx1].astype(np.float32)
    SCALES = np.linspace(0.7, 1.4, 29)
    rc = ((tx0 + tx1) / 2, (ty0 + ty1) / 2)

    def locate(i, guess, s_guess):
        g = orig_gray[i].astype(np.float32)
        best = (-2, None, None)
        for s in SCALES[np.abs(SCALES - s_guess) <= 0.06]:
            t = cv2.resize(TPL, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
            th, tw = t.shape
            gx, gy = guess
            sx0, sy0 = int(max(0, gx - tw / 2 - 40)), int(max(0, gy - th / 2 - 40))
            win = g[sy0:int(min(H, gy + th / 2 + 40)), sx0:int(min(W, gx + tw / 2 + 40))]
            if win.shape[0] <= th or win.shape[1] <= tw:
                continue
            r = cv2.matchTemplate(win, t, cv2.TM_CCOEFF_NORMED)
            _, mv, _, ml = cv2.minMaxLoc(r)
            if mv > best[0]:
                best = (mv, (sx0 + ml[0] + tw / 2, sy0 + ml[1] + th / 2), s)
        return best

    pos = {REF: (rc, 1.0, 1.0)}
    for rng in (range(REF + 1, F1 + 1), range(REF - 1, F0 - 1, -1)):
        prev = REF
        for i in rng:
            sc, c, s = locate(i, pos[prev][0], pos[prev][1])
            if c is None or sc < 0.45:  # badge lost: keep last pose, mark invisible
                pos[i] = (pos[prev][0], pos[prev][1], max(sc, -1))
            else:
                pos[i] = (c, s, sc)
            prev = i
    keys = sorted(pos)
    arr = np.array([[pos[k][0][0], pos[k][0][1], pos[k][1], pos[k][2]] for k in keys])
    kern = np.array([1, 4, 6, 4, 1], np.float32) / 16
    pad = np.pad(arr, ((2, 2), (0, 0)), mode="edge")
    sm = np.array([np.convolve(pad[:, j], kern, mode="valid") for j in range(4)]).T
    vis = np.clip((arr[:, 3] - 0.45) / 0.2, 0, 1)  # visibility from match score (raw, not smoothed)
    vis = np.convolve(np.pad(vis, 3, mode="edge"), np.ones(7) / 7, mode="valid")
    A = {}
    for n, kk in enumerate(keys):
        cxk, cyk, sk, _ = sm[n]
        A[kk] = (np.float32([[sk, 0, cxk - sk * rc[0]], [0, sk, cyk - sk * rc[1]]]), vis[n])
    print("decal: frames %d-%d, min score %.2f, visible frames %d" % (F0, F1, arr[:, 3].min(), int((vis > 0.5).sum())))

    S = 4
    dw = (dx1 - dx0) * 1.2
    dh = dw * 30 / 112
    aw, ah = int(round(dw * S)), int(round(dh * S))
    art = Image.new("RGBA", (aw, ah), (0, 0, 0, 0))
    d = ImageDraw.Draw(art)
    f = ImageFont.truetype(FONT, int(ah * 17 / 30))
    word, trk = "BYTEFLARE", ah * 1.2 / 30
    ws = [f.getbbox(c)[2] for c in word]
    tw = sum(ws) + trk * (len(word) - 1)
    x = (aw - tw) / 2
    for c, w_ in zip(word, ws):
        d.text((x, ah / 30), c, font=f, fill=(238, 238, 238, 255))
        x += w_ + trk
    u = ah / 30
    d.polygon([(8 * u, 23 * u), (aw - 14 * u, 23 * u), (aw - 18 * u, 26.5 * u), (4 * u, 26.5 * u)], fill=RED + (255,))
    art = np.array(art)
    cx, cy = (dx0 + dx1) / 2, (dy0 + dy1) / 2 + 1
    P = np.float32([[1 / S, 0, cx - dw / 2], [0, 1 / S, cy - dh / 2]])

    def comp(m, n):
        return (np.vstack([m, [0, 0, 1]]) @ np.vstack([n, [0, 0, 1]]))[:2]

    def redecal(i):
        if i not in A:
            return
        Ai, v = A[i]
        if v <= 0.01:
            return
        img = frames[i]
        q = cv2.transform(OLD[None], Ai)[0]
        m = np.zeros((H, W), np.uint8)
        cv2.fillConvexPoly(m, q.astype(np.int32), 255)
        m = cv2.dilate(m, np.ones((5, 5), np.uint8))
        x_, y_, w_, h_ = cv2.boundingRect(m)
        x_, y_ = max(0, x_ - 20), max(0, y_ - 20)
        sl = (slice(y_, y_ + h_ + 40), slice(x_, x_ + w_ + 40))
        clean = img.copy()
        clean[sl] = cv2.inpaint(img[sl], m[sl], 9, cv2.INPAINT_TELEA)
        Mi = comp(Ai, P)
        rgba = cv2.warpAffine(art, Mi, (W, H), flags=cv2.INTER_AREA if Mi[0, 0] < 1 else cv2.INTER_LINEAR)
        a = rgba[..., 3:4].astype(np.float32) / 255 * 0.9
        a = cv2.GaussianBlur(a, (0, 0), 0.45)[..., None]
        col = rgba[..., [2, 1, 0]].astype(np.float32)
        rg = cv2.dilate(m, np.ones((25, 25), np.uint8)) & ~cv2.dilate(m, np.ones((9, 9), np.uint8))
        lum = float(cv2.cvtColor(clean, cv2.COLOR_BGR2GRAY)[rg > 0].mean())
        shade = np.clip(0.62 + lum / 140, 0.62, 1.0)
        new = clean * (1 - a) + col * shade * a
        img[:] = np.clip(img * (1 - v) + new * v, 0, 255).astype(np.uint8)

    dec = redecal


def process(i):
    unspark(i)
    if dec:
        dec(i)
    return frames[i]


if args.preview:
    import os
    idx = [int(v) for v in args.preview[0].split(",")]
    os.makedirs(args.preview[1], exist_ok=True)
    for i in idx:
        cv2.imwrite(f"{args.preview[1]}/p_{i:04d}.png", process(i))
    raise SystemExit

enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                        "-i", args.src, "-map", "0:v", "-map", "1:a?", "-c:v", "libx264", "-preset", "medium", "-crf", "12",
                        "-pix_fmt", "yuv420p", "-c:a", "copy", "-shortest", args.out], stdin=subprocess.PIPE)
for i in range(N):
    enc.stdin.write(process(i).tobytes())
enc.stdin.close()
enc.wait()
print("wrote", args.out, N)
