"""Scene 2 (teardown) livery, matched to the opening car: heavy slanted BYTEFLARE on the sidepod, BYTEFLARE / RACING on the
red of the engine cover, 01 behind it. Tracks are precomputed (python3 v5_livery2.py) and smooth by construction:
  side   pinned to the panel itself: its seam on the left, the red/carbon border on the right
  cover  affine optical-flow track of the engine cover, both smoothed over about a quarter second
"""
import os, sys, json
import numpy as np, cv2
import v5_scene1_fx as X
import v5_scene2_fx as S2
HERE = os.path.dirname(os.path.abspath(__file__)); TRACK = HERE + "/v5_livery2_track.json"
N, REF, YC = 231, 144, 262.0          # frames 0-230, reference frame, height of the side lettering in it
SEAM = [(0, 863), (16, 864), (32, 860), (48, 839), (64, 836), (80, 837), (96, 832), (112, 828), (128, 803), (144, 799), (160, 795), (176, 795), (230, 793)]
COVER = [[1062, 84], [1250, 84], [1062, 142]]    # cover region in the reference frame: three corners
_t = None

def smooth(A, sd):
    A = np.asarray(A, float).reshape(len(A), -1); r = int(3 * sd); w = np.exp(-.5 * (np.arange(-r, r + 1) / sd) ** 2); w /= w.sum()
    P = np.pad(A, ((r, r), (0, 0)), mode="reflect", reflect_type="odd"); return np.stack([np.convolve(P[:, c], w, "valid") for c in range(A.shape[1])], 1)

def build(src):
    F = list(S2._frames(src, 0, N - 1)); D = X._data()["side1"]
    s = np.float64([[792, 241, 1], [1040, 241, 1], [1040, 279, 1], [792, 279, 1]])
    A = smooth([np.linalg.lstsq(s, cv2.perspectiveTransform(s[None, :, :2], np.float64(D[str(i)]))[0], rcond=None)[0].T.ravel() for i in range(N)], 4).reshape(N, 2, 3)
    R = []
    for i, f in enumerate(F):      # the red/carbon border along the lettering's row
        xs = np.arange(940, 1180, 1.0); p = np.stack([xs, np.full_like(xs, YC), np.ones_like(xs)]); b = []
        for dy in (-6, 0, 6):
            q = A[i] @ (p + np.float64([[0], [dy], [0]])); m = cv2.remap(f, np.float32(q[0])[None], np.float32(q[1])[None], cv2.INTER_LINEAR)[0].astype(float)
            red = m[:, 2] - m[:, :2].max(1); red = np.convolve(np.pad(red, 4, mode="edge"), np.ones(9) / 9, "valid")
            k = np.flatnonzero(red > max(10, .45 * np.percentile(red, 85))); b.append(xs[k[-1]] if len(k) else np.nan)
        R.append(np.nanmedian(b))
    R = np.array(R); med = np.array([np.nanmedian(R[max(0, i - 7):i + 8]) for i in range(N)]); R = smooth(med, 6)[:, 0]
    L = smooth(np.interp(np.arange(N), *zip(*SEAM)), 8)[:, 0]
    side = []
    for i in range(N):
        pl, pr = A[i] @ [L[i], YC, 1], A[i] @ [R[i], YC, 1]; side.append([*pl, *pr, float(np.hypot(*A[i][:, 1]))])
    g = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in F]; Q = [None] * N; Q[REF] = np.float32(COVER); lost = 0
    for rng, d in ((range(REF + 1, N), 1), (range(REF - 1, -1, -1), -1)):
        for i in rng:
            q = S2._step(g[i - d], g[i], Q[i - d], 1.25, True); lost += q is None; Q[i] = Q[i - d] if q is None else q
    print("cover frames without a fit:", lost, " border:", R[::20].round())
    json.dump({"side": smooth(side, 3).round(3).tolist(), "cover": smooth(np.array(Q), 4).round(3).tolist()}, open(TRACK, "w"))

_a = {}
def _art(name):
    """alpha art at high resolution: (alpha, width, height)"""
    if name in _a: return _a[name]
    from PIL import Image, ImageDraw, ImageFont
    fd = os.path.join(HERE, "assets/fonts/inter/"); ft = lambda n, s: ImageFont.truetype(fd + n, s)
    def word(t, font, w, h, slant=0.0):
        L = Image.new("L", (3000, 500)); ImageDraw.Draw(L).text((40, 40), t, font=font, fill=255); a = np.array(L.crop(L.getbbox()))
        a = cv2.resize(a, (w, h), interpolation=cv2.INTER_AREA)
        if slant:
            k = int(slant * h); a = cv2.warpAffine(np.pad(a, ((0, 0), (0, k))), np.float32([[1, -slant, k], [0, 1, 0]]), (w + k, h))
        return a
    if name == "side": a = word("BYTEFLARE", ft("Inter-ExtraBold.otf", 300), 1120, 205, .30)
    elif name == "01": a = word("01", ft("Inter-Bold.otf", 300), 190, 150, .12)
    else:
        a = np.zeros((300, 800), np.uint8); a[0:165, 0:800] = word("BYTEFLARE", ft("Inter-ExtraBold.otf", 300), 800, 165)
        a[215:290, 470:780] = word("RACING", ft("Inter-Medium.otf", 300), 310, 75); a[250:261, 90:420] = 255
    a = np.pad(a, 24).astype(np.float32) / 255; _a[name] = a; return a

def _paint(fr, name, o, ux, vy):
    """art with its top left at o, full width ux, full height vy (frame px vectors), lit by the paint it sits on"""
    a = _art(name); h, w = a.shape[0] - 48, a.shape[1] - 48
    M = np.float64([[ux[0] / w, vy[0] / h, 0], [ux[1] / w, vy[1] / h, 0]]); M[:, 2] = np.float64(o) - M[:, :2] @ [24, 24]
    c = np.float64([[0, 0, 1], [w + 48, 0, 1], [0, h + 48, 1], [w + 48, h + 48, 1]]) @ M.T
    x0, y0 = np.maximum(np.floor(c.min(0)).astype(int), 0); x1, y1 = min(X.W, int(c[:, 0].max()) + 2), min(X.H, int(c[:, 1].max()) + 2)
    if x1 - x0 < 4 or y1 - y0 < 4: return
    z = 1 / np.sqrt(abs(np.linalg.det(M[:, :2]))); a = cv2.GaussianBlur(a, (0, 0), .42 * z)   # filtered down, so no jagged or crawling edges
    M[:, 2] -= [x0, y0]; al = cv2.warpAffine(a, M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR)[:, :, None] * .95
    s = fr[y0:y1, x0:x1].astype(np.float32)
    lit = cv2.GaussianBlur(s.max(2), (0, 0), 9); k = np.clip(.50 + .62 * (lit / 255) ** .7, 0, 1.05)[:, :, None]   # light on the panel, broad shapes only
    fr[y0:y1, x0:x1] = np.clip(s * (1 - al) + (np.float32([206, 212, 216]) * k + .10 * s) * al, 0, 255).astype(np.uint8)

def paint(fr, i):
    global _t
    if _t is None: _t = json.load(open(TRACK))
    if not 0 <= i < N: return fr
    lx, ly, rx, ry, sc = _t["side"][i]; p, r = np.float64([lx, ly]), np.float64([rx, ry]); u = (r - p) * .80
    h = 41 * sc; _paint(fr, "side", p + (r - p) * .07 - [0, h / 2], u, np.float64([0, h]))
    q = np.float64(_t["cover"][i]).reshape(3, 2); ex, ey = (q[1] - q[0]) / 188, (q[2] - q[0]) / 58     # one reference pixel along each side
    at = lambda x, y: q[0] + ex * (x - 1062) + ey * (y - 84)
    _paint(fr, "cover", at(1068, 99), ex * 86, ey * 32); _paint(fr, "01", at(1200, 104), ex * 36, ey * 28)
    return fr

if __name__ == "__main__": build(HERE + "/../renders/byteflare-v12-teardown-master-v2.mp4")
