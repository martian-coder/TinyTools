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
ap.add_argument("--erase", nargs=7, type=float, action="append", help="REF_T X0 Y0 X1 Y1 T_START T_END of a badge to paint out")
ap.add_argument("--preview", nargs=2)
ap.add_argument("--decal-text", default="BYTEFLARE")
ap.add_argument("--no-spark", action="store_true", help="skip the sparkle fill (for a second pass on an already-clean clip)")
ap.add_argument("--decal-plain", action="store_true", help="plain white BYTEFLARE wordmark filling the box (no red underline), e.g. on a rear wing")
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
# the mark has a grey drop shadow offset down-right that is dimmer than the threshold: cover it too
sh = max(1, int(round(W / 1280)))
core_s = core.copy()
for k in range(1, 8):
    core_s[k * sh:, k * sh:] |= core[:-k * sh, :-k * sh]
hole = np.zeros((H, W), np.uint8)
hole[y0:y0 + ch, x0:x0 + cw] = cv2.dilate(core_s, np.ones((7, 7), np.uint8))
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


# texture source offsets for the exemplar fill (pixels, at 1280x720); the one whose border best
# matches the hole's border is used, with hysteresis so the choice doesn't flicker
EX_OFFS = [(-90, 0), (-130, 0), (0, -90), (-70, -70), (-110, -50), (0, -130), (-60, 40), (-160, 0)]
hole_dil = cv2.dilate(hole_box, np.ones((9, 9), np.uint8))
band = (cv2.dilate(hole_dil, np.ones((13, 13), np.uint8)) > 0) & (hole_dil == 0)
hy, hx = np.where(hole_dil > 0)
HC = (int((hx.min() + hx.max()) / 2), int((hy.min() + hy.max()) / 2))
hb = (hx.min() - 8, hy.min() - 8, hx.max() + 9, hy.max() + 9)  # patch box in work-box coords
state = {"ex": None, "ex_err": 1e9}


def exemplar(img_box):
    """copy real texture from a nearby offset patch and blend it in with Poisson cloning"""
    best = None
    for (dx, dy) in EX_OFFS:
        ys_ = slice(hb[1] + dy, hb[3] + dy)
        xs_ = slice(hb[0] + dx, hb[2] + dx)
        if hb[1] + dy < 0 or hb[0] + dx < 0 or hb[3] + dy > BH or hb[2] + dx > BW:
            continue
        shifted = np.zeros_like(img_box)
        shifted[hb[1]:hb[3], hb[0]:hb[2]] = img_box[ys_, xs_]
        e = np.abs(shifted.astype(np.float32) - img_box.astype(np.float32))[band].mean()
        if best is None or e < best[0]:
            best = (e, (dx, dy), shifted)
    if best is None:
        return None
    cur = state["ex"]
    if cur is not None and cur != best[1]:
        # keep the previous offset unless the new one is clearly better
        dx, dy = cur
        shifted = np.zeros_like(img_box)
        shifted[hb[1]:hb[3], hb[0]:hb[2]] = img_box[hb[1] + dy:hb[3] + dy, hb[0] + dx:hb[2] + dx]
        e = np.abs(shifted.astype(np.float32) - img_box.astype(np.float32))[band].mean()
        if e < best[0] * 1.35:
            best = (e, cur, shifted)
    state["ex"] = best[1]
    src = best[2]
    mask = (hole_dil > 0).astype(np.uint8) * 255
    try:
        return cv2.seamlessClone(src, img_box, mask, HC, cv2.NORMAL_CLONE).astype(np.float32)
    except cv2.error:
        return None


def unspark(i):
    img = frames[i]
    box = img[BY0:BY1, BX0:BX1].copy()
    roi = box.astype(np.float32)
    best = None
    # 1) a single motion-aligned neighbour that fully sees behind the sparkle (sharp, moves right)
    for o in OFFS:
        j = i + o
        if j < 0 or j >= N:
            continue
        r = motion(i, j)
        if r is None:
            continue
        A, err = r
        if err > 4.0:
            continue
        hj = cv2.warpAffine(hole_box, A, (BW, BH), flags=cv2.INTER_NEAREST, borderValue=1)
        if (hj[hole_dil > 0] > 0).any():
            continue
        if best is None or err < best[0]:
            w = cv2.warpAffine(frames[j][BY0:BY1, BX0:BX1], A, (BW, BH), flags=cv2.INTER_CUBIC,
                               borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
            gain = (roi[band].mean() + 1) / (w[band].mean() + 1)
            best = (err, w * gain)
            if err < 2.0:
                break
    if best is not None:
        fill = best[1]
    else:
        # 2) camera (nearly) still: synthesise from nearby real texture
        fill = exemplar(box)
        if fill is None:
            fill = cv2.inpaint(box, hole_box, 7, cv2.INPAINT_TELEA).astype(np.float32)
    soft = cv2.GaussianBlur(hole_dil.astype(np.float32), (0, 0), 2.5)[..., None]
    soft = np.clip(soft * 1.4, 0, 1)
    out = roi * (1 - soft) + fill * soft
    img[BY0:BY1, BX0:BX1] = np.clip(out, 0, 255).astype(np.uint8)


# ---------------- tracking (shared by the decal and the badge paint-outs)
def gsmooth(x, sigma):
    if sigma <= 0 or len(x) < 3:
        return x
    r = int(3 * sigma)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    return np.convolve(np.pad(x, r, mode="edge"), k, mode="valid")


def track(ref_t, box, t0, t1, name):
    """lock onto a badge with template matching; returns ({frame: (affine REF->frame, visibility)}, OLD quad)"""
    dx0, dy0, dx1, dy1 = box
    REF = int(round(ref_t * FPS))
    F0, F1 = max(0, int(round(t0 * FPS))), min(N - 1, int(round(t1 * FPS)))
    OLD = np.float32([[dx0, dy0], [dx1, dy0], [dx1, dy1], [dx0, dy1]])
    PADT = 6
    tx0, ty0, tx1, ty1 = max(0, int(dx0) - PADT), max(0, int(dy0) - PADT), min(W, int(dx1) + PADT), min(H, int(dy1) + PADT)
    TPL = orig_gray[REF][ty0:ty1, tx0:tx1].astype(np.float32)
    SCALES = np.linspace(0.6, 1.6, 41)
    rc = ((tx0 + tx1) / 2, (ty0 + ty1) / 2)

    tpl_state = {}

    def locate(i, guess, s_guess, tpl):
        g = orig_gray[i].astype(np.float32)
        best = (-2, None, None)
        for sc_ in SCALES[np.abs(SCALES - s_guess) <= 0.05]:
            t = cv2.resize(tpl, None, fx=sc_, fy=sc_, interpolation=cv2.INTER_AREA)
            th, tw = t.shape
            gx, gy = guess
            sx0, sy0 = int(max(0, gx - tw / 2 - 30)), int(max(0, gy - th / 2 - 30))
            win = g[sy0:int(min(H, gy + th / 2 + 30)), sx0:int(min(W, gx + tw / 2 + 30))]
            if win.shape[0] <= th or win.shape[1] <= tw:
                continue
            r = cv2.matchTemplate(win, t, cv2.TM_CCOEFF_NORMED)
            _, mv, _, ml = cv2.minMaxLoc(r)
            if mv > best[0]:
                best = (mv, (sx0 + ml[0] + tw / 2, sy0 + ml[1] + th / 2), sc_)
        return best

    pos = {REF: (rc, 1.0, 1.0, True)}
    for rng in (range(REF + 1, F1 + 1), range(REF - 1, F0 - 1, -1)):
        prev = REF
        tpl = TPL.copy()
        for i in rng:
            pc, ps = pos[prev][0], pos[prev][1]
            sc, c, s_ = locate(i, pc, ps, tpl)
            if c is not None and sc >= 0.8:
                # adaptive template: follow gradual perspective change, blended to limit drift
                th_, tw_ = TPL.shape
                cw_, ch_ = tw_ * s_, th_ * s_
                xa, ya = int(round(c[0] - cw_ / 2)), int(round(c[1] - ch_ / 2))
                cur = orig_gray[i][max(0, ya):ya + int(round(ch_)), max(0, xa):xa + int(round(cw_))]
                if cur.shape[0] > 4 and cur.shape[1] > 4:
                    cur = cv2.resize(cur.astype(np.float32), (tw_, th_), interpolation=cv2.INTER_AREA)
                    tpl = 0.6 * tpl + 0.4 * cur
            good = c is not None and sc >= 0.55
            # a weak match that jumps away from the last pose is a false lock, not motion
            if good and sc < 0.7 and np.hypot(c[0] - pc[0], c[1] - pc[1]) > 5:
                good = False
            pos[i] = (c, s_, sc, True) if good else (pc, ps, max(sc, -1), False)
            prev = i
    keys = sorted(pos)
    ok = np.array([pos[k][3] for k in keys])
    cx_ = np.array([pos[k][0][0] for k in keys], float)
    cy_ = np.array([pos[k][0][1] for k in keys], float)
    s_a = np.array([pos[k][1] for k in keys], float)
    # bridge short losses by interpolation; only long losses fade the overlay out
    idxs = np.arange(len(keys))
    if ok.sum() >= 2:
        for arr_ in (cx_, cy_, s_a):
            arr_[~ok] = np.interp(idxs[~ok], idxs[ok], arr_[ok])
    vis = ok.astype(float)
    run = 0
    for n in range(len(vis) + 1):
        if n < len(vis) and not ok[n]:
            run += 1
            continue
        if 0 < run <= 14:
            vis[n - run:n] = 1.0
        run = 0
    vis = gsmooth(vis, 2.0)
    cx_, cy_ = gsmooth(cx_, 1.6), gsmooth(cy_, 1.6)
    s_a = gsmooth(s_a, 5.0)
    A = {}
    for n, kk in enumerate(keys):
        sk = s_a[n]
        A[kk] = (np.float32([[sk, 0, cx_[n] - sk * rc[0]], [0, sk, cy_[n] - sk * rc[1]]]), float(np.clip(vis[n], 0, 1)))
    print("%s: frames %d-%d, locked %d/%d, visible %d" % (name, F0, F1, int(ok.sum()), len(ok), int((vis > 0.5).sum())))
    return A, OLD


def paint_out(img, Ai, OLD, v, grow=5):
    q = cv2.transform(OLD[None], Ai)[0]
    m = np.zeros((H, W), np.uint8)
    cv2.fillConvexPoly(m, q.astype(np.int32), 255)
    m = cv2.dilate(m, np.ones((grow, grow), np.uint8))
    x_, y_, w_, h_ = cv2.boundingRect(m)
    x_, y_ = max(0, x_ - 20), max(0, y_ - 20)
    sl = (slice(y_, y_ + h_ + 40), slice(x_, x_ + w_ + 40))
    clean = img.copy()
    # paint out only the lettering inside the box (pixels that stand out from the smoothed local
    # surface), so bodywork shading survives and there is no blurry rectangle
    g = cv2.cvtColor(img[sl], cv2.COLOR_BGR2GRAY).astype(np.int16)
    bg = cv2.medianBlur(g.astype(np.uint8), 21).astype(np.int16)
    glyph = ((np.abs(g - bg) > 16) & (m[sl] > 0)).astype(np.uint8) * 255
    if glyph.sum() == 0:
        glyph = m[sl].copy()
    glyph = cv2.dilate(glyph, np.ones((5, 5), np.uint8)) & cv2.dilate(m[sl], np.ones((9, 9), np.uint8))
    filled = cv2.inpaint(img[sl], glyph, 5, cv2.INPAINT_TELEA).astype(np.float32)
    # put back fine grain so the fill isn't plastic
    rng = np.random.default_rng(len(erasers) * 7919 + int(q[0, 0]))
    filled += rng.normal(0, 2.2, filled.shape[:2])[..., None] * (glyph[..., None] > 0)
    clean[sl] = np.clip(filled, 0, 255).astype(np.uint8)
    m = np.zeros((H, W), np.uint8)
    m[sl] = glyph
    soft = cv2.GaussianBlur(m.astype(np.float32) / 255, (0, 0), 1.2)[..., None] * v
    return clean, m, soft


erasers = []
for k, e in enumerate(args.erase or []):
    ref_t, ex0, ey0, ex1, ey1, t0, t1 = e
    Ae, OLDe = track(ref_t, (ex0, ey0, ex1, ey1), t0, t1, f"erase{k}")
    erasers.append((Ae, OLDe))


def erase_all(i):
    img = frames[i]
    for Ae, OLDe in erasers:
        if i not in Ae or Ae[i][1] <= 0.01:
            continue
        clean, m, soft = paint_out(img, Ae[i][0], OLDe, Ae[i][1], grow=7)
        img[:] = np.clip(img * (1 - soft) + clean * soft, 0, 255).astype(np.uint8)


# ---------------- decal
dec = None
if args.decal:
    ref_t, dx0, dy0, dx1, dy1, t0, t1 = args.decal
    A, OLD = track(ref_t, (dx0, dy0, dx1, dy1), t0, t1, "decal")

    S = 4
    dw = (dx1 - dx0) * 1.2
    dh = dw * 30 / 112
    if args.decal_plain:
        dw, dh = (dx1 - dx0) * 1.02, (dy1 - dy0) * 1.0
    aw, ah = int(round(dw * S)), int(round(dh * S))
    art = Image.new("RGBA", (aw, ah), (0, 0, 0, 0))
    d = ImageDraw.Draw(art)
    f = ImageFont.truetype(FONT, int(ah * 17 / 30))
    word, trk = args.decal_text, ah * 1.2 / 30
    ws = [f.getbbox(c)[2] for c in word]
    tw = sum(ws) + trk * (len(word) - 1)
    x = (aw - tw) / 2
    for c, w_ in zip(word, ws):
        d.text((x, ah / 30), c, font=f, fill=(238, 238, 238, 255))
        x += w_ + trk
    u = ah / 30
    if args.decal_plain:
        # heavy wordmark at full height, squeezed to the box width (reads like the reference livery)
        f = ImageFont.truetype(FONT, int(ah * 1.15))
        bb = f.getbbox(word); trk = int(ah * 0.06)
        ws = [f.getbbox(c)[2] - f.getbbox(c)[0] for c in word]
        tw = sum(ws) + trk * (len(word) - 1)
        tmp = Image.new("RGBA", (tw + 8, ah), (0, 0, 0, 0)); dt = ImageDraw.Draw(tmp)
        hb = f.getbbox("B"); y = (ah - (hb[3] - hb[1])) / 2 - hb[1]; x = 4
        for c, w_ in zip(word, ws):
            dt.text((x - f.getbbox(c)[0], y), c, font=f, fill=(240, 240, 240, 255)); x += w_ + trk
        art = tmp.resize((aw, ah), Image.LANCZOS)
    else:
      d.polygon([(8 * u, 23 * u), (aw - 14 * u, 23 * u), (aw - 18 * u, 26.5 * u), (4 * u, 26.5 * u)], fill=RED + (255,))
    art = np.array(art)
    cx, cy = (dx0 + dx1) / 2, (dy0 + dy1) / 2 + 1
    P = np.float32([[1 / S, 0, cx - dw / 2], [0, 1 / S, cy - dh / 2]])

    def comp(m, n):
        return (np.vstack([m, [0, 0, 1]]) @ np.vstack([n, [0, 0, 1]]))[:2]

    shade_state = {}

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
        # ease lighting changes over ~8 frames so passing lasers don't make the decal pop
        prev_shade = shade_state.get('v')
        if prev_shade is not None and shade_state.get('i') == i - 1:
            shade = prev_shade + (shade - prev_shade) * 0.12
        shade_state.update(v=shade, i=i)
        new = clean * (1 - a) + col * shade * a
        img[:] = np.clip(img * (1 - v) + new * v, 0, 255).astype(np.uint8)

    dec = redecal


def process(i):
    if not args.no_spark:
        unspark(i)
    erase_all(i)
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
