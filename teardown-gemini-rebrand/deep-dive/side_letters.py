"""The garage side view for the end card: grey blobs on the letters retouched on one clean plate, locked to the body; the soft patch beside the intake rebuilt.
    python3 side_letters.py [second ...]     (seconds given: stills to $S/q; none: src1080/SIDE_card.mp4)"""
import os, sys, subprocess, cv2, numpy as np
from scipy.signal import savgol_filter
HERE = os.path.dirname(os.path.abspath(__file__)); W, H = 1920, 1080; REF, T0 = 100, 56      # the shot starts after the fast part of the camera move
c = cv2.VideoCapture(HERE + "/src1080/SIDE.mp4"); F = []
while True:
    ok, f = c.read()
    if not ok: break
    F.append(f)
F = F[T0:]; REF -= T0
G = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in F]; sift = cv2.SIFT_create(6000, contrastThreshold=.01)
body = np.zeros((H, W), np.uint8); cv2.fillPoly(body, [np.int32([[430, 330], [900, 270], [1330, 340], [1330, 600], [1250, 640], [430, 640]])], 255)
kr, dr = sift.detectAndCompute(G[REF], body); pr = np.float32([k.pt for k in kr])
def link(i, j, H0):      # frame i to frame j, from features on the car around the word; both are seen through what is known of i
    m = cv2.warpPerspective(body, H0, (W, H)); k1, d1 = sift.detectAndCompute(G[i], m); k2, d2 = sift.detectAndCompute(G[j], cv2.dilate(m, np.ones((61, 121)))); g = [a for a, b in cv2.BFMatcher().knnMatch(d1, d2, k=2) if a.distance < .75 * b.distance]
    A_, inl = cv2.findHomography(np.float32([k1[a.queryIdx].pt for a in g]), np.float32([k2[a.trainIdx].pt for a in g]), cv2.RANSAC, 2.); return A_ @ H0, int(inl.sum())
def settle(i, M):      # against REF itself, near where the chain says, so nothing drifts
    z = cv2.warpPerspective(G[i], M, (W, H), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP); k, d = sift.detectAndCompute(z, body); g = [a for a, b in cv2.BFMatcher().knnMatch(dr, d, k=2) if a.distance < .8 * b.distance]; p, q = pr[[a.queryIdx for a in g]], np.float32([k[a.trainIdx].pt for a in g]); ok = np.linalg.norm(p - q, axis=1) < 14
    if ok.sum() < 25: return M, int(ok.sum())
    R, inl = cv2.findHomography(p[ok], q[ok], cv2.RANSAC, 2.); return M @ R, int(inl.sum())
P0 = np.float32([[500, 260], [1330, 260], [1330, 660], [500, 660]])[None]; Ms = {REF: np.eye(3)}; n_ = []
for seq, d_ in ((range(REF + 1, len(F)), -1), (range(REF - 1, -1, -1), 1)):
    for i in seq: M, a = link(i + d_, i, Ms[i + d_]); Ms[i], b_ = settle(i, M); n_ += [a, b_]
T = [cv2.perspectiveTransform(P0, Ms[i])[0] for i in range(len(F))]
T = np.array(T); raw = T.copy(); T = np.stack([savgol_filter(T[:, a, b], 9, 3) for a in range(4) for b in range(2)], 1).reshape(-1, 4, 2)
if len(sys.argv) > 1: print(np.round(T[:4, 0] - raw[:4, 0], 1).tolist())
print("matches at least", min(n_), "smoothing moved at most", round(float(np.abs(T - raw).max()), 2), "px"); Hs = [cv2.getPerspectiveTransform(P0[0], np.float32(t)) for t in T]
B60 = np.linalg.inv(Hs[60 - T0])
def fill(z, m, s):      # smooth fill from the paint around the mask, fine scales first
    out = z.copy(); w0 = 1 - m; done = w0.copy()
    for k in s:
        a = cv2.GaussianBlur(z * w0[..., None], (0, 0), k); b = cv2.GaussianBlur(w0, (0, 0), k); v = np.clip(b / .06, 0, 1) * (1 - done); out += (a / np.maximum(b, 1e-4)[..., None] - out) * (v / np.maximum(v + done, 1e-4))[..., None] * (m > 0)[..., None]; done = np.clip(done + v, 0, 1)
    return out
# the soft patch, rebuilt once in REF: dark paint above, the bright band's edge carried straight across it
g6 = lambda p: np.int32([[(880 + x / 6) * 16, (250 + y / 6) * 16] for x, y in p])
def poly(p): m = np.zeros((H, W), np.uint8); cv2.fillPoly(m, [g6(p)], 255, cv2.LINE_AA, 4); return m.astype(np.float32) / 255
edge = [(470, 750), (520, 738), (570, 700), (620, 652), (680, 604), (750, 566), (820, 544), (900, 535)]
HOLE = poly([(380, 330), (600, 170), (770, 300), (900, 470), (900, 545), (860, 650), (790, 760), (600, 790), (470, 756), (530, 600), (380, 570)]); PINK = poly(edge + [(1500, 535), (1500, 960), (300, 960), (300, 735)])
r = F[60 - T0].astype(np.float32); hard = (HOLE > 0).astype(np.float32); up, dn = [fill(r, np.maximum(hard, (q > .02).astype(np.float32)), [5, 10, 20, 40]) for q in (PINK, 1 - PINK)]; up, dn = [cv2.GaussianBlur(q, (0, 0), 3) for q in (up, dn)]
PL = (up + (dn - up) * cv2.GaussianBlur(PINK, (0, 0), .8)[..., None]).clip(0, 255).astype(np.uint8); FEATH = cv2.GaussianBlur(HOLE, (0, 0), 1.6)
PL = np.where(FEATH[..., None] > 0, F[60 - T0] + (PL - F[60 - T0].astype(np.float32)) * FEATH[..., None], F[60 - T0]).astype(np.float32)
a = lambda p: [(590 + x / 5, 480 + y / 5) for x, y in p]; b = lambda p: [(800 + x / 4, 460 + y / 4) for x, y in p]
def pol(p): m = np.zeros((H, W), np.uint8); cv2.fillPoly(m, [np.int32(np.round((np.float32(p) - .5) * 16))], 255, cv2.LINE_AA, 4); return m.astype(np.float32) / 255
rect = lambda x0, y0, x1, y1: [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
SPOTS = [(a(rect(683, 112, 1022, 212)), [a([(640, 130), (746, 131), (690, 219), (590, 219)]), a([(752, 133), (1070, 137), (1067, 217), (752, 215)]), a([(859, 200), (956, 200), (956, 300), (859, 300)])]), (a(rect(1630, 300, 1728, 418)), [a([(1535, 308), (1689, 311), (1689, 386), (1535, 387)])]),
         (b(rect(610, 338, 678, 440)), [b([(565, 200), (641.5, 202), (641.5, 446), (565, 446)])]), (b(rect(772, 450, 906, 542)), [b([(817, 432), (894, 432), (863, 515), (786, 514)])]),
         (b(rect(1268, 450, 1396, 542)), [b([(1253, 445), (1328, 445), (1366, 517), (1287, 516)])]), (b(rect(1424, 474, 1527, 538)), [b([(1398, 455), (1608, 458), (1607, 518.5), (1400, 518.5)])])]      # a blob, and what stood there
ltr = ((PL[..., 1] > .78 * PL[..., 2]) & (PL[..., 1] > 34)).astype(np.uint8); far = 1 - cv2.dilate(ltr, np.ones((5, 5))); near = cv2.erode(ltr, np.ones((5, 5))); holes = sum(pol(h) for h, _ in SPOTS) > 0; grain = np.random.default_rng(2).normal(0, 1.6, (H, W, 1)).astype(np.float32); W0 = PL.copy()
for h, ls in SPOTS:
    k = pol(h); x, y, w, q = cv2.boundingRect((k > 0).astype(np.uint8)); sl = np.s_[y - 60:y + q + 60, x - 60:x + w + 60]
    lt = fill(W0[sl], 1 - (near * (1 - holes))[sl].astype(np.float32), [2, 4, 8, 16]); bg = fill(W0[sl], 1 - (far * (1 - holes))[sl].astype(np.float32), [2, 4, 8, 16]); m = np.clip(sum(pol(l) for l in ls), 0, 1)[sl][..., None]; m = cv2.GaussianBlur(m, (0, 0), .8)[..., None]
    PL[sl] += (bg + (lt - bg) * m + grain[sl] - PL[sl]) * cv2.GaussianBlur(k, (0, 0), 1.)[sl][..., None]
if os.environ.get("PLATE"): cv2.imwrite(os.environ["PLATE"], np.clip(PL, 0, 255).astype(np.uint8)); sys.exit()
AREA = cv2.GaussianBlur(np.maximum(cv2.erode(pol([(596, 492), (1212, 498), (1218, 604), (596, 594)]), np.ones((9, 9))), cv2.dilate(HOLE, np.ones((5, 5)))), (0, 0), 3)
def do(i):
    M = Hs[i] @ B60; z = F[i].astype(np.float32); z += (cv2.warpPerspective(PL, M, (W, H), flags=cv2.INTER_CUBIC) - z) * cv2.warpPerspective(AREA, M, (W, H))[..., None]
    z[0:24, 48:84] = cv2.GaussianBlur(cv2.medianBlur(np.clip(z[0:24, 48:84], 0, 255).astype(np.uint8), 21), (0, 0), 3)      # a white speck in the corner
    return np.clip(z, 0, 255).astype(np.uint8)
if len(sys.argv) > 1:
    for x in sys.argv[1:]: cv2.imwrite(f"{os.environ['S']}/q/sl_{x}.png", do(int(float(x) * 24) - T0))
    sys.exit()
p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "1920x1080", "-r", "24", "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "12", "-pix_fmt", "yuv420p", "-vf", "scale=out_color_matrix=bt709", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", HERE + "/src1080/SIDE_card.mp4"], stdin=subprocess.PIPE)
for i in range(len(F)): p.stdin.write(do(i).tobytes())
p.stdin.close(); p.wait(); print("done", len(F))
