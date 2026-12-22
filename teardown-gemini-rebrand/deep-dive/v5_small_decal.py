"""Scene 2 (teardown, first clip of the V2 master): take out the small second BYTEFLARE under the engine cover (and the
grey sticker strip below it). It was baked into the master next to where the big sidepod lettering now sits, so the name
stood there twice. Same method as v5_scene2_fx: locked to the panel, filled from the paint round it, smoothed in time."""
import numpy as np, cv2
from concurrent.futures import ThreadPoolExecutor
import v5_scene2_fx as S2

N, SEED, BOX = 232, 130, [1167, 302, 1311, 334]      # frames 0-231; the decal as measured at frame 130
CW, CH, M = 240, 54, 60; SZ = (CW + 2 * M, CH + 2 * M)
_y, _x = np.mgrid[0:SZ[1], 0:SZ[0]].astype(np.float32); U, V = (_x - M) / CW, (_y - M) / CH
_d = {}

def _mat(q): return cv2.getAffineTransform(np.float32(q), np.float32([[M, M], [M + CW, M], [M, M + CH]]))

def _prepare(src):
    g = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in S2._frames(src, 0, N - 1)]; n = len(g)
    Q = [None] * n; Q[SEED] = S2._quad(BOX)
    for rng, d in ((range(SEED + 1, n), 1), (range(SEED - 1, -1, -1), -1)):
        for i in rng:
            q = S2._step(g[i - d], g[i], Q[i - d]); Q[i] = Q[i - d] if q is None else q
    C = [cv2.warpAffine(f, _mat(q), SZ, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) for f, q in zip(S2._frames(src, 0, N - 1), Q)]
    E = S2._E
    def marks(c):
        t = cv2.morphologyEx(cv2.cvtColor(c, cv2.COLOR_BGR2GRAY), cv2.MORPH_TOPHAT, E(31)) > 16
        r = c[:, :, 2].astype(np.int16) - c[:, :, :2].max(2) > 45
        m = (t & (V > -.12) & (V < 1.9) & (U > -.04) & (U < 1.12)) | (r & (V > .6) & (V < 1.2) & (U > -.04) & (U < 1.06))
        return cv2.dilate(m.astype(np.uint8), E(9))
    G = np.array([marks(c) for c in C]); G = np.array([G[max(0, i - 5):i + 6].max(0) for i in range(n)])
    def fill(cm):
        c, m = cm; w = 1 - cv2.dilate(m, E(3)).astype(np.float32) + 1e-6
        w *= np.clip((60 - (c[:, :, 2].astype(np.float32) - c[:, :, :2].max(2))) / 30, 1e-3, 1)   # not the red paint
        h = np.dstack([c.astype(np.float32) * w[:, :, None], w]); a = 0
        for sd, k in ((3, 1.0), (8, .05), (22, .002)): a = a + k * cv2.GaussianBlur(h, (0, 0), sd)
        return a[:, :, :3] / a[:, :, 3:]
    with ThreadPoolExecutor(4) as ex: F = list(ex.map(fill, zip(C, G)))
    A = np.array([cv2.GaussianBlur(cv2.dilate(m, E(5)).astype(np.float32), (0, 0), 1.6) for m in G])
    _d.update(Q=Q, F=S2._tsmooth(np.array(F, np.float32), 2.0), A=np.clip(S2._tsmooth(A, 2.0) * 1.15, 0, 1))

def erase(fr, ts, src):
    i = int(round(ts * 24))
    if not 0 <= i < N: return fr
    if not _d: _prepare(src)
    H, W = fr.shape[:2]; q = _d["Q"][i]; g = .6 * np.ptp(q[:, 0])
    x0, x1 = int(max(0, q[:, 0].min() - g)), int(min(W, q[:, 0].max() + g)); y0, y1 = int(max(0, q[:, 1].min() - g)), int(min(H, q[:, 1].max() + g))
    m = _mat(q); m[:, 2] += m[:, :2] @ np.float64([x0, y0]); fl = cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP; sz = (x1 - x0, y1 - y0)
    f = cv2.warpAffine(_d["F"][i], m, sz, flags=fl, borderMode=cv2.BORDER_REPLICATE); a = cv2.warpAffine(_d["A"][i], m, sz, flags=fl)[:, :, None]
    f += np.random.default_rng(i).normal(0, 1.2, f.shape[:2])[:, :, None]
    fr[y0:y1, x0:x1] = np.clip(fr[y0:y1, x0:x1] * (1 - a) + f * a, 0, 255).astype(np.uint8)
    return fr
