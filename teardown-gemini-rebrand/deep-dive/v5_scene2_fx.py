"""Scene 2 (garage arrival and walk-around, N03_s 2.2-16.6 s): remove the generator's garbled words and pseudo-badges, flicker-free.

Each region is a parallelogram locked to its panel (features tracked frame to frame, path smoothed over time). It is
unwarped to a fixed small canvas, the marks are replaced under a mask that never changes, by a smooth fill taken from the
paint around them, and the fill is averaged over neighbouring frames before it is warped back. Nothing is decided per
frame, so nothing can pulse. Tracks: v5_scene2_track.json (built once with  python3 v5_scene2_fx.py).
  A  garbled strip on the black carbon behind the sidepod     B  garbled word on the red paint below the halo
  S  lettering and shield on the nose side, behind the front tyre at first; carries one BYTEFLARE decal all through
  C  faint garbled word on the sidepod top
  G  engine-cover block BYTEFLARE / RACING: misspelt until the camera comes in, so its own clean state (frame 336) is used
  T  four unreadable tags along the sidepod's lower edge     R, Q  tyre-maker and wheel-maker words on the far rear wheel     W, X  the same on the near front wheel
"""
import os, json
from concurrent.futures import ThreadPoolExecutor
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__))
TRACK = os.path.join(HERE, "v5_scene2_track.json")
F0, F1, SEED = 54, 398, 336                    # source frames; the regions are measured at frame 336 (14.0 s)
SEEDS = {"A": [1474, 408, 1606, 452], "B": [1144, 454, 1234, 491], "S": [672, 560, 896, 632], "C": [1150, 516, 1224, 536]}
# later regions: k: (frame it was measured on, three corners: top left, top right, bottom left)
SEEDS.update({"G": (336, [[1256, 357], [1424, 334], [1256, 412]]), "T": (336, [[1338, 672], [1510, 606], [1338, 700]]),
              "R": (300, [[1749, 669], [1818, 669], [1749, 717]]), "Q": (300, [[1754, 551], [1808, 551], [1754, 580]])})
# the same two words on the near front wheel
SEEDS.update({"W": (260, [[864, 779], [976, 779], [864, 838]]), "X": (260, [[873, 625], [951, 625], [873, 665]])})
GROW = {"W": 1.7, "X": 1.9, "C": 2.4, "R": 2.6, "Q": 3.0}   # smooth or tiny regions look wider for detail to follow
CW, CH, M = 240, 96, 60                         # canvas of the region, and the margin of paint kept around it
_tr = None; _fill = {}; _light = []; _block = {}

def _read(src, a=F0, b=F1):
    cap = cv2.VideoCapture(src); cap.set(cv2.CAP_PROP_POS_FRAMES, a); out = []
    for _ in range(a, b + 1):
        ok, f = cap.read()
        if not ok: break
        out.append(f)
    return out

def _frames(src, a=F0, b=F1):
    """the same frames one at a time, so a whole stretch of 1080p never sits in memory"""
    cap = cv2.VideoCapture(src); cap.set(cv2.CAP_PROP_POS_FRAMES, a)
    for _ in range(a, b + 1):
        ok, f = cap.read()
        if not ok: return
        yield f

def _quad(b): return np.float32([[b[0], b[1]], [b[2], b[1]], [b[0], b[3]]])   # three corners define the affine

def _step(g0, g1, q, grow=1.12, full_affine=False):
    full = np.float32([q[0], q[1], q[1] + q[2] - q[0], q[2]])
    c = full.mean(0); m = np.zeros_like(g0); cv2.fillConvexPoly(m, np.int32((full - c) * grow + c), 255)
    p0 = cv2.goodFeaturesToTrack(g0, 120, 0.01, 3, mask=m)
    if p0 is None or len(p0) < 8: return None
    p1, s1, _ = cv2.calcOpticalFlowPyrLK(g0, g1, p0, None, winSize=(21, 21), maxLevel=4)
    p2, s2, _ = cv2.calcOpticalFlowPyrLK(g1, g0, p1, None, winSize=(21, 21), maxLevel=4)
    ok = (s1.ravel() == 1) & (s2.ravel() == 1) & (np.linalg.norm((p2 - p0).reshape(-1, 2), axis=1) < 0.6)
    if ok.sum() < 6: return None
    A, inl = (cv2.estimateAffine2D if full_affine and ok.sum() > 14 else cv2.estimateAffinePartial2D)(p0[ok], p1[ok], method=cv2.RANSAC, ransacReprojThreshold=1.0)
    return None if A is None else np.float32(q @ A[:, :2].T + A[:, 2])

def build(src):
    g = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in _frames(src)]; res, raw = {}, {}
    for k, b in SEEDS.items():
        n = len(g); Q = [None] * n; sf, q0 = b if isinstance(b, tuple) else (SEED, _quad(b)); i0 = sf - F0; Q[i0] = np.float32(q0); lost = 0
        for rng, d in ((range(i0 + 1, n), 1), (range(i0 - 1, -1, -1), -1)):
            for i in rng:
                q = _step(g[i - d], g[i], Q[i - d], GROW.get(k, 1.12), k in "GTWX")   # G, T: panels that turn towards the camera
                if q is None:   # nothing to hold on to (or out of frame): move with the carbon panel
                    lost += 1; q = Q[i - d]
                    if "A" in raw: q = np.float32(cv2.transform(q[None], cv2.getAffineTransform(raw["A"][i - d], raw["A"][i]))[0])
                Q[i] = q
        raw[k] = Q; Q = np.array(Q); w = np.exp(-0.5 * (np.arange(-6, 7) / 2.0) ** 2); w /= w.sum()
        P = np.pad(Q.reshape(n, -1), ((6, 6), (0, 0)), mode="reflect", reflect_type="odd")
        res[k] = np.stack([np.convolve(P[:, c], w, "valid") for c in range(6)], 1).round(3).tolist()
        print(k, "frames without a fit:", lost)
    json.dump(res, open(TRACK, "w"))

def _mat(k, i):
    q = np.float32(_tr[k][i]).reshape(3, 2)
    return cv2.getAffineTransform(q, np.float32([[M, M], [M + CW, M], [M, M + CH]]))

SZ = (CW + 2 * M, CH + 2 * M)
_y, _x = np.mgrid[0:SZ[1], 0:SZ[0]].astype(np.float32)
_u, _v = (_x - M) / CW, (_y - M) / CH                       # position inside the region, 0..1
ZONE = {"A": (_u > .06) & (_u < 1.04) & (_v > .02) & (_v < 1.12), "B": (_u > .02) & (_u < 1.04) & (_v > .02) & (_v < 1.0),
        "S": (_u > .40) & (_u < 1.12) & (_v > -.12) & (_v < 1.10), "C": None,
        "G": (_u > -.05) & (_u < 1.05) & (_v > -.07) & (_v < 1.0) & ~((_u < .12) & (_v > .86)) & ~((_u > .93) & (_v < .02)), "T": (_u > -.02) & (_u < 1.02) & (_v > -.12) & (_v < 1.1),
        "R": (_u > -.02) & (_u < .80) & (_v > -.02) & (_v < 1.02), "W": (_u > -.03) & (_u < 1.05) & (_v > np.interp(_u, [.55, .82], [.40, -.04])) & (_v < 1.06), "X": (_u > -.02) & (_u < 1.02) & (_v > -.02) & (_v < 1.02), "Q": (_u > -.02) & (_u < 1.02) & (_v > -.02) & (_v < 1.02)}
_E = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n))

def _marks(k, c):
    """pixels of the lettering / badge in the region's canvas"""
    if k == "C": return ((((_u - .5) / .54) ** 4 + ((_v - .5) / .56) ** 4) < 1).astype(np.uint8)
    if k == "B":   # white word on a white reflection: no edge to find, so the whole word area is one fixed patch
        return ((((_u - .53) / .50) ** 4 + ((_v - .55) / .43) ** 4) < 1).astype(np.uint8)
    g = cv2.GaussianBlur(cv2.cvtColor(c, cv2.COLOR_BGR2GRAY), (0, 0), .8)
    m = cv2.morphologyEx(g, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_RECT, (71, 81)) if k == "T" else _E(27)) > {"S": 16, "R": 11, "Q": 11, "T": 9, "W": 11, "X": 11}.get(k, 14)
    if k == "S":
        h = cv2.cvtColor(c, cv2.COLOR_BGR2HSV)
        y = ((h[:, :, 0] > 17) & (h[:, :, 0] < 42) & (h[:, :, 1] > 90) & (h[:, :, 2] > 45) & (_u > .6)).astype(np.uint8)
        y = cv2.morphologyEx(cv2.morphologyEx(y, cv2.MORPH_OPEN, _E(3)), cv2.MORPH_CLOSE, _E(31))
        m = (m & (_v < .75)) | (cv2.dilate(y, _E(7)) > 0)
    m = (m & ZONE[k]).astype(np.uint8)
    if k in "RW": return cv2.dilate(m, _E(5))
    return cv2.dilate(cv2.morphologyEx(m, cv2.MORPH_CLOSE, _E(9)), _E(9))

def _tsmooth(F, sd):
    r = int(3 * sd); w = np.exp(-0.5 * (np.arange(-r, r + 1) / sd) ** 2); w /= w.sum()
    P = np.pad(F, ((r, r),) + ((0, 0),) * (F.ndim - 1), mode="edge")
    return sum(w[j] * P[j:j + len(F)] for j in range(2 * r + 1)).astype(np.float32)

def _prepare(src):
    global _tr
    src = HERE + "/src1080/N03_s.mp4"   # tracks and fills belong to the 1080p master
    if not os.path.exists(TRACK): build(src)
    _tr = json.load(open(TRACK)); canv = {k: [] for k in SEEDS}
    for i, f in enumerate(_frames(src)):
        for k in SEEDS: canv[k].append(cv2.warpAffine(f, _mat(k, i), SZ, flags=cv2.INTER_AREA, borderMode=cv2.BORDER_REPLICATE))
    for k in SEEDS:
        C = canv.pop(k)
        R = 3 if k in "RW" else 6
        G = np.array([_marks(k, c) for c in C]); n = len(G)
        if k == "S": G[:300 - F0] *= ((_u > .68) & (_v > .0)).astype(np.uint8)   # until then only the badge shows, not the word
        G = np.array([G[max(0, i - R):i + R + 1].max(0) for i in range(n)])   # any mark seen within 6 frames stays covered
        def fill(cm, k=k):
            c, m = cm
            w = 1 - cv2.dilate(m, _E(3)).astype(np.float32) + 1e-6
            if k in "BSCG": w *= np.clip((c[:, :, 2].astype(np.float32) - c[:, :, :2].max(2) - 14) / 20, 1e-4, 1)      # red paint only
            if k in "BC": w *= np.clip((95 - c.min(2).astype(np.float32)) / 40, 1e-3, 1)                             # not the reflection
            h = np.dstack([c.astype(np.float32) * w[:, :, None], w]); acc = 0
            for sd, g in (((6, 1.0), (16, .05), (40, .002)) if k in "BC" else ((3, 1.0), (8, .05), (22, .002), (60, 1e-4))):
                if sd < 10: acc = acc + g * cv2.GaussianBlur(h, (0, 0), sd)
                else: acc = acc + g * cv2.resize(cv2.GaussianBlur(cv2.resize(h, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA), (0, 0), sd / 4), SZ)
            return acc[:, :, :3] / acc[:, :, 3:]
        with ThreadPoolExecutor(4) as ex: F = list(ex.map(fill, zip(C, G)))
        a = np.array([cv2.GaussianBlur(cv2.dilate(m, _E(5)).astype(np.float32), (0, 0), 1.6) for m in G])
        if k == "S":   # how brightly the panel is lit, against the frame the decal was matched on (the lamps come on at 4-7 s)
            v = _tsmooth(np.array([f[M:M + CH, M + CW // 2:M + CW].mean() for f in F], np.float32), 2.0)
            _light[:] = [float(np.clip((z / v[SEED - F0]) ** .8, .12, 1.08)) for z in v]
        if k == "G":   # the block's own lettering, lifted once from the frame where it reads right
            c = C[SEED - F0].astype(np.float32); al = np.clip((c.min(2) - 78) / 70, 0, 1) * cv2.GaussianBlur(ZONE["G"].astype(np.float32), (0, 0), 1.5)
            z = ZONE["G"] & (_u < .7) & (_v < .8)   # as bright as the lettering it replaces, frame by frame, smoothed
            v = _tsmooth(np.array([np.percentile(f.min(2)[z], 92) for f in C], np.float32), 3.0)
            _block.update(a=al, c=np.float32([198, 208, 214]), l=[float(np.clip(x / 198, .3, 1.1)) for x in v])
        _fill[k] = (_tsmooth(np.array(F, np.float32), 2.5).astype(np.float16), np.clip(_tsmooth(a, 2.0) * 1.15, 0, 1))

# first frames in which a mark is really there: before that the paint is clean (or something stands in front) and is left alone
SHOWS = {"S": (166, 174), "C": (301, 309), "B": (70, 74)}
# right-hand edge of the mirror (frame, px from the middle of region B): it stands in front of B
MIRROR = [(66, 29), (76, 8), (86, 5), (96, .6), (110, -7), (130, -14), (150, -20.5), (170, -35), (200, -45)]
# outline of the near front tyre (frame, cx, cy, rx, ry): it stands in front of region S until frame 322
TYRE = [(192, 907, 698, 128, 138), (222, 889, 698, 128, 137), (252, 887, 698, 130, 137), (282, 855, 703, 136, 145),
        (295, 832, 714, 141, 151), (307, 800, 730, 145, 156), (322, 745, 776, 160, 171)]
_decal = None
def _decal_canvas():
    """BYTEFLARE lettering, once, in region S's canvas at 3x"""
    global _decal
    if _decal is None:
        from PIL import Image, ImageDraw, ImageFont
        fd = os.environ.get("BF_FD", os.path.join(HERE, "assets/fonts/inter/"))
        f = ImageFont.truetype(os.path.join(fd, "Inter-ExtraBold.otf"), 60 * 3)
        L = Image.new("L", (1200, 300)); d = ImageDraw.Draw(L); d.text((20, 20), "BYTEFLARE", font=f, fill=255)
        t = np.array(L.crop(L.getbbox())); w, h = int(.56 * CW * 3), int(.225 * CH * 3)
        _decal = np.zeros((SZ[1] * 3, SZ[0] * 3), np.float32)
        x, y = int((M + .40 * CW) * 3), int((M + .30 * CH) * 3)
        _decal[y:y + h, x:x + w] = cv2.resize(t, (w, h), interpolation=cv2.INTER_AREA) / 255.0
        _decal = cv2.GaussianBlur(_decal, (0, 0), 1.5)
    return _decal

def _smooth(x): x = float(np.clip(x, 0, 1)); return x * x * (3 - 2 * x)

def fix_scene2(fr, ts, src):
    n = int(round(ts * 24)); i = n - F0
    if not (0 <= i <= F1 - F0): return fr
    if _tr is None: _prepare(src)
    H, W = fr.shape[:2]; inv = cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP
    for k in SEEDS:
        m = _mat(k, i); q = np.float32(_tr[k][i]).reshape(3, 2); c = np.float32([q[0], q[1], q[2], q[1] + q[2] - q[0]])
        g = 0.75 * max(np.ptp(c[:, 0]), np.ptp(c[:, 1]))
        x0, x1 = int(max(0, c[:, 0].min() - g)), int(min(W, c[:, 0].max() + g)); y0, y1 = int(max(0, c[:, 1].min() - g)), int(min(H, c[:, 1].max() + g))
        if x1 - x0 < 2 or y1 - y0 < 2: continue
        m = m.copy(); m[:, 2] += m[:, :2] @ np.float64([x0, y0]); sz = (x1 - x0, y1 - y0)
        fill = cv2.warpAffine(_fill[k][0][i].astype(np.float32), m, sz, flags=inv, borderMode=cv2.BORDER_REPLICATE)
        a = cv2.warpAffine(_fill[k][1][i], m, sz, flags=inv)
        fill += np.random.default_rng(1000 * i + ord(k)).normal(0, 1.3, a.shape)[:, :, None]
        s = np.s_[y0:y1, x0:x1]; front = 1.0
        if k == "S" and n < 322:
            t = [np.interp(n, [z[0] for z in TYRE], [z[j] for z in TYRE]) for j in range(1, 5)]
            if n < TYRE[0][0]:   # before the first key the camera only closes in: carry the outline along with the panel
                a_ = cv2.getAffineTransform(np.float32(_tr["S"][TYRE[0][0] - F0]).reshape(3, 2), q); z_ = np.sqrt(abs(np.linalg.det(a_[:, :2])))
                t[:2] = a_[:, :2] @ np.float64(t[:2]) + a_[:, 2]; t[2] *= z_; t[3] *= z_
            yy, xx = np.mgrid[y0:y1, x0:x1]
            e = np.sqrt(((xx - t[0]) / t[2]) ** 2 + ((yy - t[1]) / t[3]) ** 2)
            front = np.clip((e - 1) * min(t[2], t[3]) / 2.0, 0, 1).astype(np.float32)
        if k in SHOWS: a = a * float(np.clip((n - SHOWS[k][0]) / (SHOWS[k][1] - SHOWS[k][0]), 0, 1))
        if k == "B" and n < 200:
            e = (q[1, 0] + q[2, 0]) / 2 + np.interp(n, [z[0] for z in MIRROR], [z[1] for z in MIRROR])
            front = np.clip((np.arange(x0, x1, dtype=np.float32) - e + 2.0) / 2.5, 0, 1)[None]
        a = (a * front)[:, :, None]; reg = fr[s].astype(np.float32) * (1 - a) + fill * a
        if k == "S":
            m3 = m * 3; d = cv2.warpAffine(_decal_canvas(), m3, sz, flags=inv)
            d = (d * front * .86 * _smooth((n - 160) / 45))[:, :, None]; reg = reg * (1 - d) + (np.float32([196, 201, 206]) * _light[i] + .25 * (reg.mean(2, keepdims=True) - 45)) * d
        if k == "G":
            z = np.sqrt(abs(np.linalg.det(m[:, :2])))   # canvas px per picture px: soften first, or small letters go jagged
            al = cv2.GaussianBlur(_block["a"], (0, 0), .42 * z) if z > 1.2 else _block["a"]
            d = cv2.warpAffine(al, m, sz, flags=inv)[:, :, None] * .93
            reg = reg * (1 - d) + _block["c"] * _block["l"][i] * d
        fr[s] = np.clip(reg, 0, 255).astype(np.uint8)
    return fr

if __name__ == "__main__": build(HERE + "/src1080/N03_s.mp4")
