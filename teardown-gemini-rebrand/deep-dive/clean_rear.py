"""Rear-view clip (REAR.mp4, already upscaled): made-up tyre lettering, gold patch and garbled name taken off, pinned to the car's own movement.
Usage: python3 clean_rear.py in.mp4 out.mp4"""
import sys, subprocess, cv2, numpy as np
P = lambda *q: np.float32([(1300 + x / 2.683, 460 + y / 2.683) for x, y in q])   # points read off a 2.683x enlargement of frame 0
BOTTOM = P((168, 930), (215, 950), (262, 972), (292, 940), (306, 935), (298, 985), (262, 1052), (228, 1052), (185, 1012)); GOLD = P((182, 78), (240, 74), (262, 102), (284, 158), (262, 160), (200, 166)); TICK = P((136, 822), (168, 822), (176, 880), (146, 882))
NAME = np.float32([(1061, 484), (1121, 484), (1121, 514), (1061, 514)])
def track(F, box, corr=.35):
    """frame 0 -> frame i, from points inside the box, frame to frame"""
    g = [cv2.cvtColor(f, 6) for f in F]; M = [np.eye(3)]; x0, y0, x1, y1 = box
    for i in range(1, len(F)):
        m = np.zeros(g[0].shape, np.uint8); c = cv2.perspectiveTransform(np.float32([[(x0, y0), (x1, y0), (x1, y1), (x0, y1)]]), M[-1])[0]; cv2.fillConvexPoly(m, np.int32(c), 255)
        p = cv2.goodFeaturesToTrack(g[i - 1], 200, .01, 5, mask=m); q, s, _ = cv2.calcOpticalFlowPyrLK(g[i - 1], g[i], p, None, winSize=(25, 25)); A, inl = cv2.estimateAffinePartial2D(p[s == 1], q[s == 1], ransacReprojThreshold=1.)
        M.append(np.vstack([A if A is not None else np.eye(3)[:2], [0, 0, 1]]) @ M[-1])
    M = np.array(M); k = np.exp(-(np.arange(-4, 5) / 2.) ** 2 / 2); Q = np.pad(M, ((4, 4), (0, 0), (0, 0)), "edge"); w = np.array([(Q[i:i + 9] * k[:, None, None]).sum(0) / k.sum() for i in range(len(M))]); w[0] = np.eye(3); return w
def main(a, b, stop=44):
    c = cv2.VideoCapture(a); F = []
    while 1:
        ok, f = c.read()
        if not ok: break
        F.append(f)
    H, W = F[0].shape[:2]; T = track(F[:stop], (1290, 470, 1420, 860)); N = track(F, (1060, 470, 1330, 560)); f0 = F[0]; hole = np.zeros((H, W), np.uint8)
    for q in (BOTTOM, GOLD, TICK): cv2.fillPoly(hole, [np.int32(q)], 1)
    patch = cv2.inpaint(f0, hole, 7, cv2.INPAINT_TELEA).astype(np.float32); patch = np.where(hole[..., None] > 0, cv2.GaussianBlur(patch, (0, 0), 2) + np.random.default_rng(1).normal(0, 1.5, (H, W, 1)), patch).astype(np.float32); soft = cv2.GaussianBlur(hole.astype(np.float32), (0, 0), 1.5); ring = cv2.dilate(hole, np.ones((9, 9))) - cv2.dilate(hole, np.ones((3, 3)))
    out = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", "24", "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "12", "-pix_fmt", "yuv420p", b], stdin=-1)
    for i, f in enumerate(F):
        z = f.astype(np.float32)
        if i < stop:
            m = T[i][:2]; wp = lambda q: cv2.warpAffine(q, m, (W, H), flags=cv2.INTER_LINEAR); r = wp(ring.astype(np.float32)) > .5; p = wp(patch); g = np.median(z[r].mean(1)) / max(1, np.median(p[r].mean(1))); k = wp(soft)[..., None] * min(1, (stop - i) / 7); z = z * (1 - k) + p * g * k
        # the name: each column is refilled from the paint just above and below it, so shading and smoke carry through
        q = cv2.perspectiveTransform(NAME[None], N[i])[0]; (x0, y0), (x1, y1) = np.int32(np.round(q[0])), np.int32(np.round(q[2])); up = cv2.GaussianBlur(z[y0 - 3:y0, x0:x1].mean(0, keepdims=True), (0, 0), 2); dn = cv2.GaussianBlur(z[y1:y1 + 3, x0:x1].mean(0, keepdims=True), (0, 0), 2)
        v = np.linspace(0, 1, y1 - y0)[:, None, None]; fill = up * (1 - v) + dn * v; e = np.ones((y1 - y0, x1 - x0), np.float32); e[:, 0] = e[:, -1] = .35; e[:, 1] = e[:, -2] = .75; z[y0:y1, x0:x1] = z[y0:y1, x0:x1] * (1 - e[..., None]) + fill * e[..., None]
        out.stdin.write(np.clip(z, 0, 255).astype(np.uint8).tobytes())
    out.stdin.close(); out.wait()
main(*sys.argv[1:3])
