"""Crank journal close-up (owner's simulator clip, 5.75 s on): takes the cursor, target rings, dashed arc and garbled engraving off, frame by frame.
Strokes are found by their thinness inside regions that follow the camera; on the shaft the fill comes from the same metal further along its axis."""
import cv2, numpy as np
KF = [0, 14, 30, 45, 58, 72, 86, 101]
DRUM = [[(222,322),(285,296),(312,325),(332,365),(340,402),(300,418),(245,425)], [(215,262),(280,235),(312,262),(332,300),(340,335),(300,352),(240,365)], [(200,262),(275,228),(305,262),(328,300),(336,335),(300,355),(228,372)],
        [(196,236),(245,215),(290,250),(312,300),(318,350),(312,395),(210,415)], [(148,222),(230,196),(285,225),(305,290),(305,345),(285,400),(178,420)], [(118,192),(215,178),(270,210),(295,265),(298,330),(275,395),(150,415)],
        [(104,190),(200,170),(255,205),(283,265),(288,330),(270,395),(130,425)], [(70,165),(195,145),(250,190),(283,255),(290,330),(275,400),(95,440)]]
ANG = [-11.3, -11, -9.5, -8, -6.5, -6, -5.5, -5]
CUR_K = [0, 14, 30, 40, 45, 58, 72, 101]; CUR = [(498,256,40), (494,193,40), (499,197,40), (527,256,42), (535,306,46), (545,255,24), (530,190,28), (530,190,1)]
ARC_K = [22, 30, 45, 58, 72, 86]; ARC = [[(440,115),(470,112),(500,118),(520,125),(535,135),(545,150),(550,165)], [(445,103),(480,102),(520,112),(550,133),(575,165),(590,200),(600,240)], [(450,84),(505,92),(560,130),(607,200),(622,290),(604,360),(545,410)],
        [(440,68),(520,80),(580,125),(628,200),(638,285),(618,355),(562,412)], [(480,48),(560,90),(620,160),(656,250),(655,305),(630,370),(576,422)], [(500,20),(590,80),(640,160),(668,250),(665,310),(640,380),(580,440)]]
TK = [58, 72, 86, 101]; TICK = [[(312,268),(358,268),(432,254),(470,252)], [(308,256),(354,254),(436,241),(478,240)], [(304,238),(352,236),(434,227),(484,226)], [(300,226),(352,224),(430,216),(490,215)]]
def at(K, V, i):
    V = np.array(V, np.float32); f = V.reshape(len(K), -1); return np.array([np.interp(i, K, f[:, c]) for c in range(f.shape[1])]).reshape(V.shape[1:])
def reg(p, sh): m = np.zeros(sh, np.uint8); cv2.fillPoly(m, [np.int32(np.round(p))], 1); return m
el = lambda k: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
def along(z, keep, ang, n):
    """mean of the kept pixels along the shaft's axis"""
    k = np.zeros((n, n), np.float32); a = np.radians(ang); c = n // 2; cv2.line(k, (int(c - c * np.cos(a)), int(c - c * np.sin(a))), (int(c + c * np.cos(a)), int(c + c * np.sin(a))), 1., 1, cv2.LINE_AA)
    w = cv2.filter2D(keep, -1, k, borderType=0); return np.dstack([cv2.filter2D(z[..., c_] * keep, -1, k, borderType=0) for c_ in range(3)]) / np.maximum(w, 1e-3)[..., None], w
def clean(f, i):
    z = f.astype(np.float32); sh = f.shape[:2]; g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY); gold = np.clip(z[..., 2] - z[..., 0], 0, 255).astype(np.uint8)
    bh = cv2.morphologyEx(g, cv2.MORPH_BLACKHAT, el(11)); th = cv2.morphologyEx(gold, cv2.MORPH_TOPHAT, el(11)); rng = np.random.default_rng(i)
    hole = cv2.dilate(cv2.morphologyEx((cv2.morphologyEx(g, cv2.MORPH_BLACKHAT, el(41)) > 45).astype(np.uint8), cv2.MORPH_OPEN, el(13)), el(9))   # drilled holes stay
    def fill(region, strokes, n, grow=5, join=None):
        inner = np.roll(region, 14 if i > 36 else 5, 1) & region if join else region; m = (strokes & (inner > 0) & (hole == 0)).astype(np.uint8)
        if join: m = cv2.morphologyEx(cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones(join, np.uint8)), cv2.MORPH_OPEN, el(3)) & region   # a line of letters becomes one block
        m = cv2.dilate(m, el(grow)); keep = (region * (1 - m)).astype(np.float32); v, w = along(z, keep, np.interp(i, KF, ANG), n); nz = cv2.GaussianBlur((w > 22).astype(np.float32), (0, 0), 4) + 1e-4
        soft = np.dstack([cv2.GaussianBlur(v[..., c_] * (w > 22), (0, 0), 4) / nz for c_ in range(3)]); v = np.where((w > 22)[..., None], v, soft); w = np.maximum(w, (nz > .02) * 1.); a = cv2.GaussianBlur((m * (w > .5)).astype(np.float32), (0, 0), 1.)[..., None]
        z[:] = z * (1 - a) + (v + rng.normal(0, 2.2, sh)[..., None]) * a
    d = reg(at(KF, DRUM, i), sh); fill(d, (bh > 9) | (th > 7), 171, 7, (9, 17))
    x, y, r = at(CUR_K, CUR, i)
    if r > 5: c = np.zeros(sh, np.uint8); cv2.rectangle(c, (int(x) - 20, int(y) - (23 if i < 38 else 34)), (int(x) + 32, int(y) + 38), 1, -1); fill(c, (bh > 8) | (cv2.morphologyEx(g, cv2.MORPH_TOPHAT, el(7)) > 16), 81)
    thin = np.zeros(sh, np.uint8)
    if i >= 20 and i <= 90: b = np.zeros(sh, np.uint8); q = cv2.approxPolyDP; P = at(ARC_K, ARC, i); t = np.linspace(0, 6, 60); cv2.polylines(b, [np.int32(np.c_[np.interp(t, range(7), P[:, 0]), np.interp(t, range(7), P[:, 1])])], False, 1, 34); thin |= ((cv2.morphologyEx(gold, cv2.MORPH_TOPHAT, el(9)) > 7) & (b > 0)).astype(np.uint8)
    if i >= 46: b = np.zeros(sh, np.uint8); P = at(TK, TICK, max(i, 58)).astype(int).tolist(); cv2.line(b, P[0], P[1], 1, 16 if i > 57 else 26); cv2.line(b, P[2], P[3], 1, 14); thin |= ((cv2.morphologyEx(gold, cv2.MORPH_TOPHAT, np.ones((9, 1), np.uint8)) > 7) & (b > 0)).astype(np.uint8)
    o = np.clip(z, 0, 255).astype(np.uint8)
    if thin.any(): o = cv2.inpaint(o, cv2.dilate(thin, el(5)), 3, cv2.INPAINT_TELEA)
    if 36 <= i <= 80:   # target drawn on the empty backdrop
        b = np.zeros(sh, np.uint8); b[:200, :int(np.interp(i, [45, 52, 58, 72], [172, 125, 118, 100]))] = 1; m = cv2.dilate(((cv2.morphologyEx(o.max(2), cv2.MORPH_TOPHAT, el(13)) > 6) & (b > 0)).astype(np.uint8), el(7)); k = ((1 - m) * b).astype(np.float32); w = cv2.GaussianBlur(k, (0, 0), 12) + 1e-4; v = np.dstack([cv2.GaussianBlur(o[..., c] * k, (0, 0), 12) / w for c in range(3)]); a = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 1.)[..., None]; o = np.clip(o * (1 - a) + (v + rng.normal(0, 1.2, sh)[..., None]) * a, 0, 255).astype(np.uint8)
    return o
