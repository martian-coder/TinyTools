"""The maths shots of BYTEFLARE v5: our own animation with live graphs and equations on top, each with its own synthesised sound.
    python3 cg_shots.py <folder of raw cg renders> <shot> [second ...]     (seconds given: stills into the folder; none: src1080/CG_<shot>.mp4 + .wav)
Raw moving shots come from cg/shot.js (commands in cg/README.md). Every number shown is computed in maths_v12.py."""
import sys, os, subprocess, glob
import cv2, numpy as np
from PIL import Image, ImageDraw
import v4_fx as fx, maths_v12 as M
HERE = os.path.dirname(os.path.abspath(__file__)); W, H, FPS, SR = 1920, 1080, 24, 48000
UP = os.environ.get("UPLOADS", "/root/.claude/uploads/3c22eb68-44ea-5ca6-86f4-bcbe2fe62fe0")
GOLD, WH, RED = fx.GOLD[:3], fx.WH[:3], fx.RED[:3]; CY, OR, GR = (92, 225, 240), (255, 150, 60), (150, 156, 164)
REG, SEMI, BOLD = "Inter-Medium.otf", "Inter-SemiBold.otf", "Inter-Bold.otf"
E = lambda t, t0=0., d=.6: float(np.clip((t - t0) / d, 0, 1) ** 2 * (3 - 2 * np.clip((t - t0) / d, 0, 1)))
_sp = {}
def sprite(s, c, z, f, tr=0):
    k = (s, c, z, f, tr)
    if k not in _sp:
        ft = fx.font(f, z); w = int(ft.getlength(s) + tr * len(s)) + 24; I = Image.new("L", (w, int(z * 1.5) + 16), 0); d = ImageDraw.Draw(I); x = 8
        if tr:
            for ch in s: d.text((x, 6), ch, font=ft, fill=255); x += ft.getlength(ch) + tr
        else: d.text((x, 6), s, font=ft, fill=255)
        if len(_sp) > 900: _sp.clear()
        a = np.array(I).astype(np.float32) / 255; _sp[k] = (a, cv2.GaussianBlur(a, (0, 0), 5))
    return _sp[k]
class Hud:
    def __init__(s, fr, a=1.): s.f = fr.astype(np.float32); s.a = a; s.g = np.zeros((H // 4, W // 4, 3), np.float32)
    def text(s, x, y, t, c=WH, z=34, f=REG, a=1., anchor="l", tr=0):
        a *= s.a
        if a <= .004: return
        m, sh = sprite(t, c, z, f, tr); h, w = m.shape; x = int(round(x - 8 - {"l": 0, "m": (w - 24) / 2, "r": w - 24}[anchor])); y = int(round(y - 6))
        x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
        if x1 <= x0 or y1 <= y0: return
        r = s.f[y0:y1, x0:x1]; q = (slice(y0 - y, y1 - y), slice(x0 - x, x1 - x)); r *= 1 - (sh[q] * .7 * a)[..., None]; k = (m[q] * a)[..., None]; r[:] = r * (1 - k) + np.float32(c[::-1]) * k
    def line(s, p, c=WH, w=3, a=1., glow=0.):
        a *= s.a; p = np.float32(p)
        if a <= .004 or len(p) < 2: return
        pad = w + 3; x0, y0 = np.maximum(0, np.floor(p.min(0) - pad)).astype(int); x1, y1 = np.minimum((W, H), np.ceil(p.max(0) + pad)).astype(int)
        if x1 <= x0 or y1 <= y0: return
        m = np.zeros((y1 - y0, x1 - x0), np.uint8); q = np.round((p - (x0, y0)) * 16).astype(np.int32)[None]
        if w < 1: a *= w; w = 1
        cv2.polylines(m, q, False, 255, int(round(w)), cv2.LINE_AA, 4); k = m[..., None].astype(np.float32) / 255 * a; r = s.f[y0:y1, x0:x1]; r[:] = r * (1 - k) + np.float32(c[::-1]) * k
        if glow: cv2.polylines(s.g, np.round(p * 4).astype(np.int32)[None], False, [float(v) * a * glow for v in c[::-1]], max(1, int(w // 3)), cv2.LINE_AA, 4)
    def poly(s, p, c, a):
        a *= s.a; p = np.float32(p); x0, y0 = np.maximum(0, np.floor(p.min(0) - 2)).astype(int); x1, y1 = np.minimum((W, H), np.ceil(p.max(0) + 2)).astype(int)
        if a <= .004 or x1 <= x0 or y1 <= y0: return
        m = np.zeros((y1 - y0, x1 - x0), np.uint8); cv2.fillPoly(m, np.round((p - (x0, y0)) * 16).astype(np.int32)[None], 255, cv2.LINE_AA, 4); k = m[..., None].astype(np.float32) / 255 * a; r = s.f[y0:y1, x0:x1]; r[:] = r * (1 - k) + np.float32(c[::-1]) * k
    def dot(s, x, y, r, c, a=1., glow=0.):
        q = np.linspace(0, 2 * np.pi, 28); s.poly(np.c_[x + r * np.cos(q), y + r * np.sin(q)], c, a)
        if glow: cv2.circle(s.g, (int(x / 4), int(y / 4)), max(1, int(r / 3)), [float(v) * a * s.a * glow * .4 for v in c[::-1]], -1)
    def shade(s, x0, y0, x1, y1, a, soft=60):
        m = np.zeros((H // 8, W // 8), np.float32); cv2.rectangle(m, (int(x0 / 8), int(y0 / 8)), (int(x1 / 8), int(y1 / 8)), 1., -1); m = cv2.resize(cv2.GaussianBlur(m, (0, 0), soft / 8), (W, H)); s.f *= (1 - m * a * s.a)[..., None]
    def out(s):
        s.f += cv2.resize(cv2.GaussianBlur(s.g, (0, 0), 4), (W, H)); return np.clip(s.f, 0, 255).astype(np.uint8)
    # -- blocks
    def head(s, x, y, t, a=1.): s.line([(x, y - 14), (x + 48 * a, y - 14)], RED, 3, a); s.text(x, y, t, GOLD, 27, SEMI, a, tr=5)
    def note(s, t): s.text(112, 1012, t, GR, 22, REG)
    def axes(s, x0, y0, x1, y1, xl, yl, a=1., grid=4):
        for k in range(1, grid + 1): y = y0 + (y1 - y0) * k / (grid + 1); s.line([(x0, y), (x1, y)], WH, 1, .10 * a)
        s.line([(x0, y0), (x0, y1), (x1, y1)], WH, 1, .55 * a); s.text(x0, y0 - 44, yl, GR, 25, REG, a); s.text(x1, y1 + 14, xl, GR, 25, REG, a, "r")
def curve(h, xs, ys, X, Y, k, c, w=5, a=1., glow=.5):
    """a whole curve drawn faint, with the part up to index k bright and a dot riding on its end"""
    p = np.c_[X(xs), Y(ys)]; h.line(p, GR, 2, .45 * a); k = int(np.clip(k, 0, len(p) - 1))
    if k > 0: h.line(p[:k + 1], c, w, a, glow)
    h.dot(*p[k], 9, WH, a, glow)
num = lambda v, d=0: f"{v:,.{d}f}"

# ---------------------------------------------------------------- the owner's footage: sharp behind the figures, and the real part in its own window
SRC = HERE + "/src1080/"
class Play:
    """clips one after another at their own speed (24 fps, never stretched), a short dissolve between them: (file, start s, length s, crop x y w h)"""
    def __init__(s, segs, size, fade): s.g = segs; s.z = size; s.fd = fade; s.c = {}; s.at = {}; s.last = {}
    def _get(s, j, k):
        n, a, d, cr = s.g[j]; want = int(round(a * FPS)) + k
        if j not in s.c: s.c[j] = cv2.VideoCapture(SRC + n + ".mp4"); s.at[j] = 0
        if want < s.at[j] or want > s.at[j] + 40: s.c[j].set(1, want); s.at[j] = want
        while s.at[j] <= want:
            ok, f = s.c[j].read(); s.at[j] += 1
            if not ok: break
            s.last[j] = f
        f = s.last[j]
        if cr: x, y, w, h = cr; f = f[y:y + h, x:x + w]
        return cv2.resize(f, s.z, interpolation=cv2.INTER_AREA if s.z[0] < f.shape[1] else cv2.INTER_CUBIC).astype(np.float32) if f.shape[1::-1] != s.z else f.astype(np.float32)
    def frame(s, i):
        t0 = 0; o = None
        for j, (n, a, d, cr) in enumerate(s.g):
            L = int(round(d * FPS)); last = j == len(s.g) - 1
            if t0 <= i < t0 + L or (last and i >= t0):
                assert i < t0 + L + 2, f"footage too short: {n}"
                f = s._get(j, min(i - t0, L - 1)); o = f if o is None else o * (1 - min(1, (i - t0 + 1) / s.fd)) + f * min(1, (i - t0 + 1) / s.fd)
            t0 += L - s.fd
        return o
FULL = None; BAY = (420, 400, 1180, 664)      # the engine bay alone, below the lifted bodywork and clear of the mark in the corner
# shot: (brightness, [footage], [darker patches under the figures: x0 y0 x1 y1 amount])
PLATE = dict(
    sankey=(.80, [("N00_fire", 0, 10.8, FULL), ("N14_fire", 0, 3.4, FULL)], [(100, 850, 1300, 1010, .55), (1660, 210, 1900, 760, .45), (130, 220, 700, 720, .4)]),
    wave=(.80, [("TOP", 0, 4.6, FULL), ("N05_air", 0, 5.2, FULL), ("V2_tear", 4.4, 5.3, BAY)], [(130, 110, 1330, 1000, .55)]),
    tone=(.80, [("N00_crank", 0, 13.2, FULL)], [(130, 130, 1330, 1000, .5), (1330, 860, 1700, 1000, .5)]),
    bores=(.80, [("TOP", 0, 4.6, FULL), ("V2_tear", 4.6, 5., BAY), ("N00_fire", 0, 5., FULL)], [(90, 120, 1830, 1000, .42)]),
    power=(.80, [("V2_tear", 4.4, 5.2, BAY), ("N00_fire", 0, 10.6, FULL)], [(90, 150, 1230, 1000, .5), (1300, 200, 1840, 720, .5)]),
    shake=(.80, [("N00_crank", 0, 13.2, FULL)], [(90, 200, 1830, 1000, .48)]),
    cost=(.80, [("N05_air", 0, 5.2, FULL), ("N14_journal", 0, 4.2, FULL), ("N05_valve", 0, 3.6, FULL), ("N14_fire", 2.6, 2.4, FULL)], [(90, 140, 1830, 1000, .55)]),
    corner=(.70, [("SIDE", 0, 8., FULL), ("TRK", 0, 4.4, FULL), ("REAR", 0, 3.4, FULL)], [(240, 150, 880, 800, .4), (1010, 150, 1860, 800, .88), (90, 850, 1330, 1000, .5)]),
    fling=(.75, [("TRK", 0, 4.4, FULL), ("SIDE", 0, 8., FULL)], [(1020, 170, 1860, 800, .82)]), fill=(1., [("SIDE", 0, 8., FULL)], []),
    perkm=(.80, [("N05_air", 0, 5.2, FULL), ("N14_fire", 0, 5., FULL), ("N05_valve", 0, 3.6, FULL)], [(90, 130, 1830, 1000, .55)]),
    airmass=(.80, [("N05_air", 1.4, 3.8, FULL), ("TOP", 0, 4.6, FULL), ("V2_tear", 4.8, 4.8, BAY)], [(90, 130, 1830, 1000, .45)]),
    skin=(.92, [("N14_fire", 0, 5., FULL), ("N14_journal", 0, 4.2, FULL), ("N14_fire", 0, 4.6, FULL)], [(960, 120, 1900, 1010, .62)]),
    fatigue=(.85, [("N00_crank", 0, 13.2, FULL)], []), cut=(.72, [("N00_crank", 0, 13.2, FULL)], [(90, 150, 1290, 1000, .55)]), heart=(.62, [("SIDE", 0, 8., FULL), ("REAR", 0, 3.4, FULL), ("WHEEL", 0, 3.4, FULL)], [(90, 130, 1830, 1000, .5), (0, 0, 260, 90, 1.), (0, 110, 820, 240, 1.)]),
    sums=(.62, [("TOP", 0, 4.6, FULL), ("N00_diff", 0, 4.8, FULL), ("N14_journal", 0, 4.2, FULL), ("REAR", 0, 3.4, FULL)], [(90, 130, 1830, 1000, .5)]), second=(1., [(n, a, 2.6, FULL) for n, a in (("N00_crank", 1.6), ("N00_fire", 5.6), ("N05_air", 1.3), ("N14_fire", 0.), ("TRK", 0.), ("REAR", .2))], []), grow=(.80, [("N00_fire", 0, 10.8, FULL), ("N14_fire", 0, 2., FULL)], []))
# shot: x, y, width, label, [footage]
_cyl, _crank, _box, _pipe, _trump, _pist = (330, 60, 1120, 630), (330, 380, 1120, 630), (700, 250, 1120, 630), (1040, 420, 800, 450), (480, 0, 960, 540), (300, 90, 1280, 720)
INSET = dict(
    press=(50, 440, 340, "a real cylinder firing", [("N00_fire", 0, 10.8, _cyl), ("N14_fire", 0, 4., _pist)]),
    accel=(1492, 200, 372, "the real crankshaft", [("N00_crank", 0, 12.4, _crank)]),
    duo=(30, 470, 330, "this engine, running", [("N00_fire", 0, 10.8, _cyl), ("N00_crank", 3, 3., _crank)]),
    v12=(1530, 300, 340, "the real engine", [("TOP", 0, 4.6, FULL), ("N00_fire", 0, 10.4, FULL)]),
    gear=(1484, 812, 380, "the real gears", [("N00_crank", 8.8, 4.4, _box), ("N00_diff", 0, 4.7, FULL), ("N00_crank", 7.4, 6., _box)]),
    runup=(1520, 800, 350, "the car this drives", [("TRK", 0, 4.4, FULL), ("SIDE", 0, 8., FULL)]),
    drag=(120, 790, 400, "the shape that meets the air", [("SIDE", 0, 6., FULL), ("TRK", 0, 4.4, FULL), ("REAR", 0, 3.4, FULL)]),
    sankey=(1500, 812, 364, "the third you can use", [("N00_crank", 0, 13.2, _crank)]),
    wave=(1384, 250, 480, "the real exhaust", [("N00_fire", 0, 10.8, _pipe), ("N00_crank", 0, 3.8, _pipe)]),
    tone=(1384, 250, 480, "the trumpets that sing", [("TOP", 0, 4.6, _trump), ("N05_air", 0, 5.2, FULL), ("V2_tear", 7., 2.7, (780, 400, 560, 315))]),
    bores=(1424, 762, 440, "inside the real engine", [("N14_fire", 0, 5., _pist), ("N00_crank", 0, 8.6, _crank)]),
    power=(1460, 790, 404, "twelve of these, taking turns", [("N14_fire", 0, 5., _pist), ("N05_valve", 0, 3.6, FULL), ("N05_air", 0, 5.2, FULL), ("TOP", 0, 1.5, FULL)]),
    shake=(1470, 776, 394, "a partner for every piston", [("N00_fire", 0, 10.8, _cyl), ("N14_fire", 0, 3., _pist)]),
    cost=(1424, 668, 400, "three times as many parts", [("N05_valve", 0, 3.6, FULL), ("N00_crank", 0, 10., _crank)]),
    lift=(1424, 846, 340, "wings, front and rear", [("TRK", 0, 4.4, FULL), ("REAR", 0, 3.4, FULL), ("SIDE", 0, 6., FULL)]),
    corner=(1424, 786, 420, "what holds it to the road", [("REAR", 0, 3.4, (1040, 440, 520, 292)), ("TRK", 0, 4.4, (560, 420, 960, 540)), ("SIDE", 0, 6., (1200, 330, 720, 405))]),
    brake=(1424, 206, 420, "this car", [("TRK", 0, 4.4, FULL), ("SIDE", 0, 6., FULL)]),
    perkm=(1330, 690, 480, "where every drop goes", [("N00_fire", 0, 10.8, _cyl)]), weight=(1430, 806, 380, "the same car", [("TRK", 0, 4.4, FULL), ("SIDE", 0, 8., FULL)]),
    airmass=(1330, 170, 480, "twelve ways in", [("TOP", 0, 4.6, _trump), ("N05_air", 0, 5.2, FULL), ("TOP", 0, 2., _trump)]), fatigue=(1330, 720, 480, "every one of these, every turn", [("N00_fire", 0, 10.8, _cyl), ("N14_fire", 0, 1.5, _pist)]),
    grow=(1330, 690, 480, "the real pipes, glowing", [("N00_fire", 0, 10.8, _pipe)]),
    cut=(1330, 250, 480, "inside the gearbox", [("N00_crank", 10.8, 2.4, _box)] * 7),
    heart=(1330, 726, 480, "the engine, meanwhile", [("N00_fire", 0, 10.8, _cyl), ("N00_fire", 0, 3., _cyl)]))
_pl = {}
def inset(h, n, t):
    if n not in INSET: return
    x, y, w, lab, segs = INSET[n]; hh = int(w * 9 / 16); q = 1 - (1 - np.clip((t - .7) / .55, 0, 1)) ** 3; a = h.a
    if q <= 0: return
    if n not in _pl: _pl[n] = Play(segs, (w, hh), 6)
    f = _pl[n].frame(int(round(max(0, t - .7) * FPS))) * 1.08; k = max(2, int(w * q)); f = f.copy(); g = np.linspace(0, 1, 46)[:, None, None]; f[-46:] *= 1 - .72 * g
    h.shade(x - 6, y - 6, x + k + 6, y + hh + 6, .55 * q, 34); r = h.f[y:y + hh, x:x + k]; r[:] = r * (1 - a) + f[:, :k] * a
    h.line([(x, y), (x + k, y), (x + k, y + hh), (x, y + hh), (x, y)], WH, 2, .5); h.line([(x, y + 22), (x, y), (x + 34, y)], RED, 4, 1.); h.text(x + 14, y + hh - 38, lab, WH, 24, SEMI, E(t, 1.2, .4))

# ---------------------------------------------------------------- the shots: draw(h, t, dur)
def press(h, t, D):
    th = -200 + 110 * t; x0, y0, x1, y1 = 1010, 190, 1790, 500; a = E(t, .5); X = lambda d: x0 + (x1 - x0) * (np.asarray(d) + 180) / 720; Y = lambda p: y1 - (y1 - y0) * np.asarray(p) / 112
    h.axes(x0, y0, x1, y1, "", "pressure in the cylinder, bar", a); d = np.arange(-180, 540.1, 1.5); p = M.pressure(np.where(d > 360, d - 720, d)) / 1e5; p = p * 100 / p.max()
    now = (th + 180) % 720 - 180; curve(h, d, p, X, Y, (now + 180) / 1.5, OR, 5, a)
    for d0, n in ((-90, "squeeze"), (90, "burn"), (270, "out"), (450, "in")): h.text(X(d0), y1 + 14 if d0 != 450 else y1 + 14, n, WH if d0 - 90 <= now < d0 + 90 else GR, 25, SEMI, a, "m")
    h.text(x1, y0 - 44, num(float(np.interp(now, d, p))) + " bar", WH, 34, BOLD, a, "r")
    x = 1010; h.head(x, 610, "PRESSURE \u00d7 AREA = FORCE", E(t, 2.2)); h.text(x, 652, "area of the piston:  \u03c0 \u00f7 4 \u00d7 (86 mm)\u00b2  =  58.1 cm\u00b2", WH, 34, REG, E(t, 3.)); h.text(x, 704, "100 bar  \u00d7  58.1 cm\u00b2", WH, 34, REG, E(t, 4.6))
    h.text(x, 752, num(58 * E(t, 5.6, 1.2)) + " kN", WH, 92, BOLD, E(t, 5.5)); h.text(x + 330, 776, "nearly six tonnes,", GOLD, 34, SEMI, E(t, 7.2)); h.text(x + 330, 818, "on a piston 86 mm wide", GOLD, 34, SEMI, E(t, 7.2)); h.text(x, 890, "and again 108 times every second", WH, 34, REG, E(t, 9.4))
    h.note("shown 700 times slower than real")
def accel(h, t, D):
    h.shade(0, 560, 880, 1080, .5)
    th = 130 * t; x0, y0, x1, y1 = 130, 200, 850, 500; a = E(t, .5); X = lambda d: x0 + (x1 - x0) * np.asarray(d) / 360; Y = lambda g: y1 - (y1 - y0) * (np.asarray(g) + 4600) / 11300
    h.axes(x0, y0, x1, y1, "one turn of the crank", "piston acceleration, g", a, 0); h.line([(x0, Y(0)), (x1, Y(0))], WH, 1, .35 * a); h.text(x0 - 14, Y(0) - 15, "0", GR, 22, REG, a, "r"); d = np.arange(0, 360.1, 1.); g = -M.piston(d)[1] / 9.80665; now = th % 360; curve(h, d, g, X, Y, now, OR, 5, a)
    h.text(x1, y0 - 44, num(abs(np.interp(now, d, g)) // 50 * 50) + " g", WH, 34, BOLD, a, "r"); h.text(X(180), Y(0) - 42, "the bottom: stop and turn", GR, 23, REG, a, "m")
    x = 130; h.head(x, 610, "STOP, TURN, GO: 433 TIMES A SECOND", E(t, 1.6)); h.text(x, 652, "g-force  =  crank radius  \u00d7  spin\u00b2  \u00d7  rod factor", WH, 34, REG, E(t, 2.4)); h.text(x, 704, "25.1 mm  \u00d7  1,361\u00b2  \u00d7  1.23", WH, 34, REG, E(t, 4.))
    h.text(x, 752, num(5800 * E(t, 5., 1.2)) + " g", WH, 92, BOLD, E(t, 4.9)); h.text(x + 370, 776, "a 300 gram piston", GOLD, 34, SEMI, E(t, 6.6)); h.text(x + 370, 818, "pulls like 1.7 tonnes", GOLD, 34, SEMI, E(t, 6.6)); h.text(x, 890, "a fighter pilot pulls about 9", WH, 34, REG, E(t, 8.4)); h.note("shown 600 times slower than real")
def duo(h, t, D):
    for x, n, sub, c, v in ((764, "ORDINARY CAR", "2.0 litre, four cylinders", WH, ("6,000", num(M.ROAD["mean"], 1), num(round(M.ROAD["g"], -1)), num(M.ROAD["hp"] / M.ROAD["litres"]))), (1562, "THIS V12", "3.5 litre, twelve cylinders", GOLD, ("13,000", "21.8", "5,800", "234"))):
        a = E(t, .6); h.line([(x - 26, 200), (x - 26, 200 + 640 * a)], RED if c is GOLD else GR, 3, .9 * a); h.text(x, 190, n, c, 36, BOLD, a); h.text(x, 236, sub, GR, 26, REG, a)
        for i, (k, u) in enumerate((("revs a minute", ""), ("piston speed", " m/s"), ("piston acceleration", " g"), ("power from each litre", " hp"))):
            q = E(t, 1.8 + 2.1 * i); y = 306 + i * 136; h.text(x, y, k, GR, 26, REG, q); h.text(x, y + 30, v[i] + u, c, 60, BOLD, q)
    h.head(112, 904, "SAME WIDTH OF PISTON, A SHORTER STROKE", E(t, 9.8)); h.text(112, 940, "less distance to travel means it can turn more than twice as fast", WH, 32, REG, E(t, 10.2))
def v12(h, t, D):
    th = 140 * t; x0, y0, x1, y1 = 1060, 700, 1790, 960; a = E(t, .8); X = lambda d: x0 + (x1 - x0) * np.asarray(d) / 720; Y = lambda q: y1 - (y1 - y0) * (np.asarray(q) + 520) / 2300
    h.shade(980, 640, 1920, 1080, .55); h.axes(x0, y0, x1, y1, "two turns of the crank", "push on the crank", a, 0); d = np.arange(0, 720.1, 2.); h.line([(x0, Y(0)), (x1, Y(0))], WH, 1, .3 * a)
    b = E(t, 6.6); h.line(np.c_[X(d), Y(M.FOUR(d))], GR, 3, .9 * b); q = M.TOTAL(d); k = int((th % 720) / 2)
    for i, f in enumerate(M.FIRE): h.line(np.c_[X(d), Y(np.maximum(-60, M.ONE(d, f)))], OR, 1, .5 * a * (1 - .6 * b))
    curve(h, d, q, X, Y, k, WH, 4, a); h.text(x1, y0 - 44, "four cylinders", GR, 25, SEMI, b, "r"); h.text(x1 - 210, y0 - 44, "V12", WH, 25, BOLD, b, "r")
    h.shade(60, 740, 900, 1000, .5); h.head(112, 800, "TWELVE PULSES, ONE PUSH", E(t, 1.4)); h.text(112, 838, "720\u00b0  \u00f7  12  =  a power stroke every 60\u00b0", WH, 38, REG, E(t, 2.2)); h.text(112, 892, "each one starts before the last has finished", WH, 34, REG, E(t, 4.))
    h.text(112, 944, "a four-cylinder drops to nothing between pushes", GOLD, 34, SEMI, E(t, 7.4)); h.note("shown 550 times slower than real")
def gear(h, t, D):
    for i, (n, v, tq, c, q) in enumerate((("ENGINE", "13,000 rpm", "450 N\u00b7m", WH, E(t, 1.)), ("WHEEL", num(13000 - (13000 - 2733) * E(t, 3.4, 1.6)) + " rpm", num(450 + 1691 * E(t, 5.6, 1.6)) + " N\u00b7m", GOLD, E(t, 3.)))):
        y = 230 + i * 250; h.line([(1296, y), (1296, y + 176 * q)], RED, 3, q); h.text(1324, y - 4, n, GR, 27, SEMI, q, tr=4); h.text(1324, y + 34, v, c, 64, BOLD, q); h.text(1324, y + 116, tq, c, 46, SEMI, q if i == 0 else E(t, 5.4))
    h.text(1324, 730, "\u00f7 4.76 speed    \u00d7 4.76 torque", WH, 34, SEMI, E(t, 7.6)); h.head(112, 880, "GEARS TRADE SPEED FOR TURNING FORCE", E(t, 8.6)); h.text(112, 918, "2,141 N\u00b7m  \u00f7  0.33 m tyre radius  =  6,490 N pushing the car, in top gear", WH, 38, REG, E(t, 9.2))
RUN = M.run()
def road(t, v, seed=4):
    """light streaks rushing past over a dark wet floor, at the car's own speed"""
    global _st
    if "_st" not in globals(): r = np.random.default_rng(seed); n = 520; s = r.random((n, 4)); _st = np.c_[np.where(s[:, 0] < .5, -1, 1) * (3 + 13 * s[:, 1]), np.where(s[:, 2] < .45, 0, 1.5 + 6 * s[:, 2]), s[:, 3] * 120, r.random(n)]
    f = np.zeros((H, W, 3), np.float32); yy = np.linspace(0, 1, H)[:, None, None]; f += np.float32([13, 10, 8]) * np.clip((yy - .46) * 2.6, 0, 1) + np.float32([26, 18, 12]) * np.exp(-((yy - .46) / .05) ** 2)
    dist = np.interp(t, RUN[:, 0], np.cumsum(RUN[:, 1]) / 240) if v is None else v[1]; sp = np.interp(t, RUN[:, 0], RUN[:, 1]) if v is None else v[0]; g = np.zeros((H // 2, W // 2, 3), np.float32); ln = .4 + sp * .055
    for X_, Y_, Z_, c in _st:
        z = (Z_ - dist) % 120 + 1.2; z2 = z + ln; F = 900; P = lambda q: (int((W / 2 + X_ * F / q) * 8), int((H * .46 + (1.4 - Y_) * F / q) * 8)); a = min(1, 26 / z) * min(1, (121 - z) / 25) * (.35 + .65 * c); col = (70, 90, 255) if c > .86 else ((255, 225, 190) if c > .3 else (120, 190, 255))
        cv2.line(g, P(z), P(z2), [k * a for k in col], 2 if z < 9 else 1, cv2.LINE_AA, 4)
    f += cv2.resize(g, (W, H)) * .8 + cv2.resize(cv2.GaussianBlur(cv2.resize(g, (W // 8, H // 8), interpolation=cv2.INTER_AREA), (0, 0), 5), (W, H)) * 1.5; return np.clip(f, 0, 255)
def runup(h, t, D):
    t = max(0, t - .8); i = min(len(RUN) - 1, int(t * 240)); _, v, g, rpm = RUN[i]; k = RUN[:i + 1, 1].max() * 3.6; g = int(g);   # the reading never drops back in a gear change
    h.shade(60, 250, 1860, 830, .62, 110)
    d = num(k)
    for j, ch in enumerate(d): h.text(226 + 168 * (j + 3 - len(d)), 320, ch, WH, 260, BOLD, 1, "m")   # fixed places, so no sideways jitter
    h.text(668, 512, "km/h", GR, 48, SEMI); h.text(140, 634, f"GEAR {g}", GOLD, 46, BOLD); h.text(400, 634, num(rpm // 50 * 50) + " rpm", WH, 46, SEMI)
    for j in range(40): h.poly([(140 + j * 14, 706), (150 + j * 14, 706), (150 + j * 14, 740), (140 + j * 14, 740)], RED if j > 33 else (OR if j > 26 else WH), .95 if j / 40 < rpm / 13400 else .13)
    x0, y0, x1, y1 = 1010, 330, 1790, 740; X = lambda q: x0 + (x1 - x0) * np.asarray(q) / 350; Y = lambda q: y1 - (y1 - y0) * (np.asarray(q) - 5000) / 8600; h.axes(x0, y0, x1, y1, "km/h", "engine revs in each gear", 1.)
    for j, top in enumerate(M.TOP): q = np.array([5200 / 13000 * top, top]); h.line(np.c_[X(q), Y(q / top * 13000)], GOLD if j + 1 == g else GR, 4 if j + 1 == g else 2, 1 if j + 1 == g else .5); h.text(X(top), y0 - 4, str(j + 1), GOLD if j + 1 == g else GR, 25, SEMI, 1, "m")
    h.dot(X(k), Y(max(5200, rpm)), 11, WH, 1, .8); h.head(140, 880, "FROM REST, IN REAL TIME", 1.); h.text(140, 918, f"{num(rpm * k / max(v * 3.6, 1))} rpm  \u00f7  {M.GEARS[g-1]:.2f} gearing  \u00d7  2.07 m of tyre  \u00d7  60 minutes  =  {num(k)} km/h" if rpm > 6501 else "away from rest the tyres are the limit: grip, not power", WH, 38)
    for tt, s in ((M_100, "100"), (M_200, "200"), (M_300, "300")): 
        if t >= tt: j = int(s[0]) - 1; h.text(140 + j * 270, 230, f"{s} in {tt:.1f} s", WH, 32, SEMI, E(t, tt, .3))
_at = lambda k: RUN[np.argmax(RUN[:, 1] * 3.6 >= k), 0]; M_100, M_200, M_300 = _at(100), _at(200), _at(300)
def drag_v(t): return 340 * E(t, 2.6, 6.4)
def drag(h, t, D):
    k = drag_v(t); x0, y0, x1, y1 = 900, 200, 1780, 800; X = lambda q: x0 + (x1 - x0) * np.asarray(q) / 370; Y = lambda p: y1 - (y1 - y0) * np.asarray(p) / 760; h.shade(60, 160, 1860, 960, .62, 110); a = E(t, .4); h.axes(x0, y0, x1, y1, "km/h", "power needed to push the air aside, kW", a, 0)
    for q in (100, 200, 300): h.text(X(q), y1 + 14, str(q), GR, 25, REG, a, "m")
    h.line([(x0, Y(612)), (x1, Y(612))], RED, 3, a); h.text(x0 + 16, Y(612) - 42, "all this engine has: 612 kW", WH, 28, SEMI, a); v = np.arange(0, 341.); curve(h, v, M.P_AT(v) / 1e3, X, Y, k, CY, 6, a, .7)
    b = E(t, 9.6); r = np.arange(0, 217.); h.line(np.c_[X(r), Y(M.P_ROAD(r) / 1e3)], GR, 4, b); h.dot(X(216), Y(M.P_ROAD(216) / 1e3), 8, GR, b); h.text(X(216) + 22, Y(100) + 6, "ordinary 150 hp car: stops near 215", GR, 26, SEMI, b)
    c = E(t, 8.9, .4); h.dot(X(340), Y(612), 13, GOLD, c, 1.); h.text(X(340), Y(612) - 82, "340", GOLD, 60, BOLD, c, "m")
    h.head(120, 220, "WHY IT STOPS AT 340", a); h.text(120, 262, "push of the air  =  \u00bd \u00d7 density \u00d7 size \u00d7 speed\u00b2", WH, 31, REG, E(t, 1.)); h.text(120, 308, "power  =  push \u00d7 speed,  so speed\u00b3", WH, 31, REG, E(t, 2.))
    h.text(120, 400, num(k) + " km/h", WH, 84, BOLD, E(t, 2.4)); h.text(120, 510, num(min(612, float(M.P_AT(k)) / 1e3)) + " kW", CY, 84, BOLD, E(t, 2.4)); h.text(120, 650, "twice the speed", GOLD, 38, SEMI, E(t, 7.)); h.text(120, 700, "needs eight times the power", GOLD, 38, SEMI, E(t, 7.))
def sankey(h, t, D):
    x0, xm, x1, tot, top = 160, 720, 1440, 460, 250; q = E(t, .6, 1.2); yy = top; rng = np.random.default_rng(2)
    g = np.linspace(0, 1, xm - x0)[None, :, None]; g = (.05 + .5 * g) * np.clip((q * 1.1 - g) * 10, 0, 1) * h.a; z = h.f[top:top + tot, x0:xm]; z[:] = z * (1 - g) + np.float32(OR[::-1]) * g
    S = lambda u: u * u * (3 - 2 * u); parts = (("EXHAUST", "about 0.8 MW", .42, OR, -60, 3.2), ("WATER, OIL, AIR", "about 0.5 MW", .26, CY, 10, 4.8), ("CRANKSHAFT", "612 kW", .32, GOLD, 80, 6.4))
    for nme, val, fr, c, off, t0 in parts:
        hh = tot * fr; e = E(t, t0, 1.3); u = np.linspace(0, max(.001, e), 50); xs = xm + (x1 - xm) * u; ys = yy + off * S(u); h.poly(np.r_[np.c_[xs, ys], np.c_[xs, ys + hh - 5][::-1]], c, .5 if e > 0 else 0)
        for j in range(26):
            z, w0, sp = rng.random(3); z = (z + t * (.22 + .1 * sp)) % 1
            if z < e: h.dot(xm + (x1 - xm) * z, yy + off * S(z) + 8 + (hh - 20) * w0, 3.2, WH, .55 * min(1, 8 * z, 8 * (1 - z)), .35)
        b = E(t, t0 + .9); h.text(x1 + 28, yy + off + hh / 2 - 48, nme, c, 27, SEMI, b, tr=2); h.text(x1 + 28, yy + off + hh / 2 - 12, val, WH, 46, BOLD, b); yy += hh
    for j in range(40): z, w0, sp = rng.random(3); z = (z + t * (.25 + .1 * sp)) % 1; h.dot(x0 + (xm - x0) * z, top + 10 + (tot - 20) * w0, 3.2, WH, .5 * z * q, .35)
    h.text(x0 + 30, top + 130, "PETROL", WH, 32, SEMI, q, tr=4); h.text(x0 + 30, top + 172, "1.9 MW", WH, 92, BOLD, q); h.text(x0 + 30, top + 292, "45 grams a second", WH, 32, REG, q)
    h.head(112, 868, "WHERE THE PETROL GOES", E(t, 1.4)); h.text(112, 906, "45 g/s  \u00d7  43 MJ/kg  =  1.9 MW in,  612 kW out:  about one third moves the car", WH, 36, REG, E(t, 7.4)); h.text(112, 958, "an ordinary engine wastes a similar share, but burns only about 8 grams a second", GOLD, 34, SEMI, E(t, 9.4))
WAVE_T0 = lambda k: 1.6 + k * .62
def wave(h, t, D):
    x0, x1 = 210, 1290; X = lambda a: x0 + (x1 - x0) * a / 2; q = np.linspace(0, 2, 1400); sh = lambda d: np.exp(-(d / .034) ** 2 / 2); lvl = [E(t, WAVE_T0(k), .5) for k in range(12)]; a = E(t, .4)
    for k in range(12):
        y = 236 + k * 29; h.line([(x0, y), (x1, y)], WH, 1, .10 * a); b = lvl[k] * sh(q - (k + .5) / 6); m = b > .004; h.text(x0 - 22, y - 16, str(k + 1), WH if lvl[k] > .5 else GR, 21, SEMI, a, "r")
        if m.sum() > 2: h.line(np.c_[X(q[m]), y - 46 * b[m]], OR if k % 2 else CY, 4, lvl[k], .5)
    s = sum(lvl[k % 12] * sh(q - (k + .5) / 6) for k in range(-2, 14)); full = E(t, WAVE_T0(12), .5); h.line(np.c_[X(q), 800 - 130 * (s - .42 * full)], WH, 5, a, .45)
    h.text(x0, 140, "EACH CYLINDER IN TURN: TWO TURNS OF THE CRANK, 9 THOUSANDTHS OF A SECOND", GOLD, 25, SEMI, a, tr=2); h.text(x0, 612, "WHAT YOU HEAR", GOLD, 25, SEMI, a, tr=2); n = sum(v > .5 for v in lvl); h.text(x1, 606, f"{round(108.33 * n):,} pulses a second", WH, 34, BOLD, E(t, 1.6), "r")
    h.head(112, 916, "TWELVE PULSES BECOME ONE NOTE", E(t, 9.4)); h.text(112, 954, "13,000  \u00f7  60  \u00d7  6 fires a turn  =  1,300 Hz,  close to a high E", WH, 38, REG, E(t, 10.))
def tone(h, t, D):
    for y, f, n, sub, c, t0, t1 in ((330, 200, "ORDINARY FOUR-CYLINDER", "6,000 rpm: 200 pulses a second", WH, .8, 5.2), (650, 1300, "THIS V12", "13,000 rpm: 1,300 pulses a second", GOLD, 5.4, 11.)):
        a = E(t, t0 if t0 > 1 else .3); on = E(t, t0, .3) * (1 - E(t, t1, .4)); x = np.linspace(210, 1290, 1800); u = (x - 210) / 1080 * .02 + t * .004; h.text(210, y - 170, n, c, 36, BOLD, a); h.text(210, y - 124, sub, GR, 28, REG, a)
        h.line(np.c_[x, y - (18 + 52 * on) * np.sin(2 * np.pi * f * u)], c, 5 if f < 500 else 4, a * (.45 + .55 * on), .6 * on)
    h.head(112, 868, "WHY IT HOWLS", E(t, 6.6)); h.text(112, 906, "1,300  \u00f7  200  =  six and a half times as many pulses: nearly three octaves higher", WH, 38, REG, E(t, 7.2)); h.text(112, 962, "the same slice of time, one fiftieth of a second", GR, 28, REG, E(t, 1.))

# ---- scene 8: why twelve
_pi = {}
def piston_top(h, x, y, r, a, glow=0.):
    """a piston crown seen from above: turned metal, four valve pockets, a dark bore round it"""
    k = int(r)
    if k not in _pi:
        n = k + 16; yy, xx = np.mgrid[-n:n + 1, -n:n + 1].astype(np.float32); d = np.hypot(xx, yy); q = np.arctan2(yy, xx); m = 104 + 46 * np.cos(2 * q - .9) ** 2 + 34 * np.cos(q * 2 + 2.1) ** 8 + 5 * np.sin(d * 1.9); m = np.where(d > r * .955, 38, m); m = np.where(np.abs(d - r * .985) < 2, 175, m)
        for sx in (-1, 1):
            for sy in (-1, 1): z = np.hypot(xx - sx * r * .38, yy - sy * r * .38); m = np.where(z < r * .30, m * .62 + 8 * (yy - sy * r * .38) / r, m); m = np.where(np.abs(z - r * .30) < 1.6, 190, m)
        al = np.clip(r + 8 - d, 0, 1); m = np.where(d > r + 1, 58 + 20 * np.cos(q * 2), m); _pi[k] = (np.clip(m, 0, 235)[..., None] * np.float32([1.02, 1., .97]), al)
    c, al = _pi[k]; n = c.shape[0] // 2; x, y = int(x), int(y); r_ = h.f[y - n:y + n + 1, x - n:x + n + 1]; w = (al * a * h.a)[..., None]; r_[:] = r_ * (1 - w) + c * w
    if glow > .01: g = np.clip(1 - np.hypot(*np.mgrid[-n:n + 1, -n:n + 1]) / r, 0, 1)[..., None] ** .6 * glow * h.a; r_ += np.float32([30, 120, 255]) * g; cv2.circle(h.g, (x // 4, y // 4), int(r / 4), (float(12 * glow), float(50 * glow), float(110 * glow)), -1)
def bores(h, t, D):
    r = 86 * .80; R = r * 3 ** (1 / 3); q = E(t, 2.2)
    for k in range(4): piston_top(h, 230 + (k % 2) * 230, 330 + (k // 2) * 230, R, E(t, .5), .8 * max(0, 1 - 6 * abs(((t * 1.1 + k / 4) % 1) - .1)) * (t > 7))
    for k in range(12): piston_top(h, 880 + (k % 6) * 168, 362 + (k // 6) * 168, r, E(t, 2.2 + .09 * k), .8 * max(0, 1 - 12 * abs(((t * 1.6 + (k * 5 % 12) / 12) % 1) - .05)) * (t > 7))
    h.text(130, 150, "FOUR BIG CYLINDERS", WH, 34, BOLD, E(t, .5)); h.text(810, 150, "TWELVE SMALL ONES", GOLD, 34, BOLD, q); h.text(1790, 150, "both hold 3.5 litres", GR, 28, REG, E(t, 3.6), "r")
    for x, c, a, v in ((130, WH, E(t, 4.6), ("124 \u00d7 72 mm", "9,000 rpm", "483 cm\u00b2 of piston")), (810, GOLD, E(t, 5.6), ("86 \u00d7 50 mm", "13,000 rpm", "697 cm\u00b2 of piston"))):
        for j, k in enumerate(v): h.text(x + (0 if x < 500 else j * 330), 690 + (j * 48 if x < 500 else 0), k, c, 36, SEMI, a)
    h.head(112, 880, "SMALLER PARTS CAN SPIN FASTER", E(t, 7.4)); h.text(112, 918, "same piston speed, shorter stroke:  9,000  \u00d7  \u00b3\u221a3  =  13,000 rpm", WH, 38, REG, E(t, 8.))
def power(h, t, D):
    k = 13000 * E(t, 1.2, 6.5); x0, y0, x1, y1 = 150, 210, 1160, 780; X = lambda q: x0 + (x1 - x0) * np.asarray(q) / 14000; Y = lambda q: y1 - (y1 - y0) * np.asarray(q) / 900; a = E(t, .4); h.axes(x0, y0, x1, y1, "engine speed, rpm", "power, hp", a)
    v = np.linspace(0, 13000, 200); f = lambda q, m, top: top * np.asarray(q) / m * (1.12 - .12 * (np.asarray(q) / m) ** 2 * 1.0); u = np.linspace(0, 9014, 160); curve(h, u, f(u, 9014, 570), X, Y, min(k, 9014) / 9014 * 159, WH, 5, a); curve(h, v, f(v, 13000, 820), X, Y, k / 13000 * 199, OR, 6, a, .8)
    q = E(t, 5.6); h.text(X(9014) + 14, Y(570) + 44, "four cylinders stop here:", WH, 27, SEMI, q); h.text(X(9014) + 14, Y(570) + 80, "the pistons are at their limit", WH, 27, REG, q); h.text(1330, 230, "FOUR CYLINDERS", WH, 28, SEMI, q, tr=3); h.text(1330, 268, "570 hp", WH, 92, BOLD, q); q = E(t, 7.8); h.text(1330, 440, "TWELVE CYLINDERS", GOLD, 28, SEMI, q, tr=3); h.text(1330, 478, "820 hp", GOLD, 92, BOLD, q); h.text(1330, 640, "same size, same pressure,", WH, 34, REG, E(t, 9.)); h.text(1330, 684, "44% more power", WH, 34, SEMI, E(t, 9.))
    h.head(112, 880, "WHERE THE EXTRA 250 HP COMES FROM", E(t, 9.6)); h.text(112, 918, "power  =  turning force  \u00d7  spin:  the same push, 1.44 times as often", WH, 38, REG, E(t, 10.))
def shake(h, t, D):
    d = np.arange(0, 720.1, 3.); now = (150 * t) % 720; x0, x1 = 760, 1790
    for y, n, sub, c, v, a in ((350, "FOUR CYLINDERS", "all four pistons slow down together, twice a turn", WH, M.shake4, E(t, .5)), (690, "V12", "every piston has a partner doing the opposite", GOLD, lambda q: M.shake(q, 12), E(t, 3.4))):
        f = v(d) / 9806.65; now_v = float(v(now)) / 9806.65; Y = lambda q, y=y: y - np.asarray(q) * 42; h.line([(x0, y), (x1, y)], WH, 1, .25 * a); curve(h, d, f, lambda q: x0 + (x1 - x0) * np.asarray(q) / 720, Y, now / 3, OR if c is WH else CY, 5, a)
        h.text(112, y - 120, n, c, 40, BOLD, a); h.text(112, y - 68, f"{abs(now_v):.1f} tonnes", c, 84, BOLD, a); h.text(112, y + 40, sub, GR, 27, REG, a)
    h.text(x0, 176, "force shaking the whole engine up and down", GR, 26, REG, E(t, .5)); h.head(112, 880, "TWELVE CANCEL OUT TO ZERO", E(t, 6.)); h.text(112, 918, "a big four shakes with 2.7 tonnes, 300 times a second: the V12, zero", WH, 38, REG, E(t, 6.6))
def cost(h, t, D):
    h.text(1010, 176, "FOUR", WH, 34, BOLD, E(t, .4), "r"); h.text(1330, 176, "TWELVE", GOLD, 34, BOLD, E(t, .4), "r")
    for i, (n, a_, b_) in enumerate((("pistons, rods and spark plugs", 12, 36), ("valves and springs", 32, 96), ("rings rubbing on cylinder walls", 12, 36), ("bearings on the rods", 4, 12))):
        q = E(t, .9 + 1.3 * i); y = 250 + i * 96; u = E(t, 1.1 + 1.3 * i, 1.); h.line([(150, y + 70), (1790, y + 70)], WH, 1, .14 * q); h.text(150, y + 8, n, WH, 38, REG, q); h.text(1010, y - 6, num(a_ * u), WH, 60, BOLD, q, "r"); h.text(1330, y - 6, num(b_ * u), GOLD, 60, BOLD, q, "r"); h.poly([(1390, y + 14), (1390 + 400 * b_ / 96 * u, y + 14), (1390 + 400 * b_ / 96 * u, y + 44), (1390, y + 44)], GOLD, .8 * q); h.poly([(1390, y + 14), (1390 + 400 * a_ / 96 * u, y + 14), (1390 + 400 * a_ / 96 * u, y + 44), (1390, y + 44)], WH, .9 * q)
    h.text(150, 672, "THIRST AT FULL POWER", GR, 27, SEMI, E(t, 6.4), tr=3); h.text(150, 708, "one litre of petrol every 17 seconds", WH, 54, BOLD, E(t, 6.4)); h.head(112, 880, "WHY YOUR CAR DOES NOT HAVE ONE", E(t, 8.)); h.text(112, 918, "three times the parts, more rubbing, more fuel: worth it only when power is everything", WH, 38, REG, E(t, 8.6))
# ---- scene 9: grip
def lift(h, t, D):
    k = 340 * E(t, 1., 7.); x0, y0, x1, y1 = 860, 210, 1790, 790; h.shade(60, 160, 1860, 960, .62, 110); a = E(t, .4); X = lambda q: x0 + (x1 - x0) * np.asarray(q) / 360; Y = lambda q: y1 - (y1 - y0) * np.asarray(q) / 1800; h.axes(x0, y0, x1, y1, "km/h", "air pressing the car down, kg", a, 0); v = np.arange(0, 341.); kg = M.DOWN(v) / 9.80665
    for q in (100, 200, 300): h.text(X(q), y1 + 14, str(q), GR, 25, REG, a, "m")
    h.line([(x0, Y(600)), (x1, Y(600))], RED, 3, a); h.text(x0 + 16, Y(600) - 42, "weight of the car and driver: 600 kg", WH, 28, SEMI, a); curve(h, v, kg, X, Y, k, CY, 6, a, .7); h.dot(X(M.CEIL), Y(600), 12, GOLD, E(t, 5.4), 1.); h.text(X(M.CEIL) + 24, Y(600) + 14, "206 km/h", GOLD, 40, BOLD, E(t, 5.4))
    h.text(120, 230, num(k) + " km/h", WH, 84, BOLD, a); h.text(120, 340, num(float(M.DOWN(k)) / 9.80665) + " kg", CY, 84, BOLD, a); h.text(120, 450, "of air on its back", GR, 32, REG, a); h.text(120, 570, "above 206 km/h", GOLD, 40, SEMI, E(t, 6.4)); h.text(120, 622, "it could drive on the ceiling", GOLD, 40, SEMI, E(t, 6.4)); h.head(112, 880, "WINGS THAT PUSH DOWN", a); h.text(112, 918, "\u00bd  \u00d7  air density  \u00d7  3 m\u00b2 downforce area  \u00d7  speed\u00b2", WH, 38, REG, E(t, 1.4))
def corner(h, t, D):
    k = 60 + 240 * E(t, 1.4, 7.); g = float(M.CORNER(k)); cx, cy, u = 560, 470, 58.; a = E(t, .4)
    for j in range(1, 6): z = np.linspace(0, 2 * np.pi, 120); h.line(np.c_[cx + u * j * np.cos(z), cy + u * j * np.sin(z)], WH, 1, (.45 if j % 2 else .2) * a); h.text(cx + 8, cy - u * j - 28, f"{j}", GR, 21, REG, a)
    z = np.linspace(0, 2 * np.pi, 160); h.poly(np.c_[cx + u * g * np.cos(z), cy + u * g * np.sin(z)], OR, .16 * a); h.line(np.c_[cx + u * g * np.cos(z), cy + u * g * np.sin(z)], OR, 5, a, .7); h.poly(np.c_[cx + u * np.cos(z), cy + u * np.sin(z)], WH, .55 * a); b = np.radians(-35 + 20 * np.sin(t * .9)); h.line([(cx, cy), (cx + u * g * np.cos(b), cy + u * g * np.sin(b))], WH, 4, a, .5); h.dot(cx + u * g * np.cos(b), cy + u * g * np.sin(b), 11, WH, a, .8)
    h.text(1080, 200, num(k) + " km/h", WH, 84, BOLD, a); h.text(1080, 312, f"{g:.1f} g", OR, 130, BOLD, a); h.text(1080, 480, "sideways, in a corner", GR, 32, REG, a); h.text(1080, 580, "ORDINARY CAR", WH, 28, SEMI, E(t, 4.), tr=3); h.text(1080, 616, "1.0 g at any speed", WH, 50, BOLD, E(t, 4.)); h.text(1080, 700, "the white circle, and it never grows", GR, 30, REG, E(t, 4.8)); h.head(112, 880, "MORE SPEED, MORE GRIP", E(t, 6.4)); h.text(112, 918, "1.7 tyre friction  \u00d7  (600 kg of car  +  air on its back)  \u00f7  600 kg", WH, 38, REG, E(t, 7.))
BR = (M.brake(200, True), M.brake(200, False))
def brake(h, t, D):
    u = max(0, t - 1.6); a = E(t, .4); x0 = 200; L = lambda m: x0 + 1560 * m / 200; h.shade(60, 160, 1860, 960, .62, 110)
    for m in range(0, 201, 20): h.line([(L(m), 250), (L(m), 700)], WH, 1, .13 * a); h.text(L(m), 712, f"{m} m", GR, 24, REG, a, "m")
    for y, n, b, c in ((340, "THIS CAR", BR[0], GOLD), (560, "ORDINARY CAR", BR[1], WH)):
        i = min(len(b) - 1, int(u * 240)); x, v = b[i, 1], b[i, 2]; h.text(x0, y - 84, n, c, 32, BOLD, a); h.poly([(x0, y - 22), (L(x), y - 22), (L(x), y + 22), (x0, y + 22)], c, .5 * a); h.dot(L(x), y, 24, c, a, .8); h.text(L(x) + 40, y - 34, f"{v:.0f} km/h" if v > 0 else f"{x:.0f} m, {b[-1, 0]:.1f} s", c, 46, BOLD, a)
    h.head(112, 880, "BRAKING FROM 200, IN REAL TIME", a); h.text(112, 918, "energy to lose  =  \u00bd \u00d7 600 kg \u00d7 (55.6 m/s)\u00b2  =  0.93 megajoules, turned into heat in the discs", WH, 36, REG, E(t, 3.4))

# ---- scene 10: tyres
def stones(x, seed=3):
    """height 0..1 of a rough road, x in millimetres"""
    r = np.random.default_rng(seed); y = np.zeros_like(x)
    for k in range(-2, 90): c = k * 3. + r.uniform(-.5, .5); hh = r.uniform(.55, 1.); w = r.uniform(1.0, 1.35); y = np.maximum(y, hh * np.clip(1 - ((x - c) / w) ** 2, 0, 1) ** .6)
    return y + .02 * np.sin(x * 9.1) + .015 * np.sin(x * 23.7)
def magnifier(h, x0, y0, x1, y1, a, lab):
    h.shade(x0 - 10, y0 - 10, x1 + 10, y1 + 10, .75 * a, 40); h.line([(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)], WH, 2, .5 * a); h.line([(x0, y0 + 24), (x0, y0), (x0 + 38, y0)], RED, 4, a); h.text(x0, y0 - 44, lab, GR, 26, SEMI, a)
def contact(h, x0, y0, x1, y1, mm, scroll, a, lag, arrows=0.):
    """the road (stone) and the tread (rubber) in section, pressed together; lag: how slowly the rubber springs back behind each stone"""
    n = x1 - x0; x = np.linspace(0, mm, n); y = stones(x + scroll); lvl = .74; rub = np.maximum(y, lvl - .10); sm = cv2.GaussianBlur(rub[None].astype(np.float32), (0, 0), n / mm * .16)[0]
    if lag:   # the road runs right to left under the tread: behind a stone (left of it) the rubber is still up
        out = sm.copy(); k = np.exp(-mm / n / lag); g = lvl - .13
        for i in range(n - 2, -1, -1): out[i] = max(sm[i], g + (out[i + 1] - g) * k)
        sm = out
    sm = np.maximum(sm, y); hh = y1 - y0; Yp = lambda v: y1 - 18 - v * hh * .50; X = np.arange(x0, x1); q = E(1 if a > .99 else a, 0, 1)
    h.poly(np.r_[np.c_[X, Yp(sm)], [(x1, y0 + 2), (x0, y0 + 2)]], (38, 40, 46), .96 * q); h.poly(np.r_[np.c_[X, Yp(y)], [(x1, y1 - 2), (x0, y1 - 2)]], (104, 108, 114), .96 * q); h.line(np.c_[X, Yp(y)], (190, 196, 204), 2, .8 * q); h.line(np.c_[X, Yp(sm)], (120, 124, 134), 2, .7 * q)
    on = (sm - y) < .012; e = np.flatnonzero(np.diff(np.r_[0, on.astype(int), 0])); spans = [(i, j) for i, j in zip(e[::2], e[1::2]) if j - i > 3]
    for i, j in spans:
        p = np.c_[X[i:j], Yp(y[i:j])]; h.line(p, OR, 7, q, .9)
    if arrows:   # one set for each stone, square to its face: the leading face (right) is pressed hardest, the back hardly at all
        ys = cv2.GaussianBlur(y[None].astype(np.float32), (0, 0), 14)[0]; gr = np.gradient(ys) * hh * .5; mm_ = 3 * n / mm; done = -99
        for i, j in sorted(spans, key=lambda q: q[0] - q[1]):
            c = (i + j) / 2
            if j - i < 26 or c < 90 or c > n - 110 or (np.abs(np.array(done) - c) < mm_ * .6).any(): continue
            done = np.r_[done, c]
            for u, L in ((.86, 1.), (.40, .45)):
                k = int(i + (j - i) * u); nx, ny = -gr[k], -1.; z = np.hypot(nx, ny); nx, ny = nx / z, ny / z; px, py = X[k], Yp(sm[k]) - 4; ln = 96 * L * arrows; tx, ty = px + nx * ln, py + ny * ln; h.line([(px, py), (tx, ty)], GOLD, 5, q * arrows); h.poly([(px - nx * 4 , py - ny * 4 + 4), (px + nx * 16 - ny * 8, py + ny * 16 + nx * 8), (px + nx * 16 + ny * 8, py + ny * 16 - nx * 8)], GOLD, q * arrows)
    return sum(j - i for i, j in spans) / n
def touch(h, t, D):
    a = E(t, .5); x0, y0, x1, y1 = 1010, 170, 1810, 440; magnifier(h, x0, y0, x1, y1, a, "the footprint, magnified: rubber above, road below"); contact(h, x0, y0, x1, y1, 22, 3.2 * t, a, 0)
    x = 1010; h.shade(980, 500, 1850, 1000, .45, 80); h.head(x, 540, "ALMOST NOTHING TOUCHES", E(t, 2.)); h.text(x, 580, "footprint of one tyre:  30 cm \u00d7 15 cm  =  450 cm\u00b2", WH, 34, REG, E(t, 2.8)); h.text(x, 632, "only the tips of the stones touch:  \u00d7 1%", WH, 34, REG, E(t, 4.6))
    k = 450 - 445.5 * E(t, 6., 1.8); h.text(x, 690, (num(k) if k > 20 else f"{k:.1f}") + " cm\u00b2", OR, 104, BOLD, E(t, 5.9)); h.text(x, 836, "about one postage stamp for each wheel", GOLD, 34, SEMI, E(t, 8.2)); h.text(x, 884, "that is what steers, stops and pushes the car", WH, 34, REG, E(t, 9.4))
FADE_R = np.clip((900 - np.arange(W)) / 240., .05, 1).astype(np.float32)[None, :, None] ** 1.3      # the wheel sinks into the dark before it reaches the figures
def hyst(h, t, D):
    a = E(t, .4); x0, y0, x1, y1 = 880, 170, 1810, 530; h.f *= FADE_R; magnifier(h, x0, y0, x1, y1, a, "tread sliding over the stones, pressed hardest on their front faces"); contact(h, x0, y0, x1, y1, 13, 120 - 6. * t, a, 1.5, E(t, 2.4))
    x = 880; h.shade(850, 580, 1850, 1010, .45, 80); h.head(x, 620, "RUBBER IS SLOW TO SPRING BACK", E(t, 1.6)); h.text(x, 660, "behind each stone it closes late and barely pushes", WH, 32, REG, E(t, 3.)); h.text(x, 706, "that difference in push is grip", GOLD, 34, SEMI, E(t, 4.4))
    h.text(x, 780, "3 m/s of slip  \u00f7  3 mm between stones", WH, 36, REG, E(t, 6.)); h.text(x, 832, num(1000 * E(t, 7., 1.2)) + " squeezes a second", OR, 72, BOLD, E(t, 6.9)); h.text(x, 936, "and every squeeze turns into heat", WH, 34, REG, E(t, 8.8)); h.text(x, 990, "example, shown 500 times slower than real", GR, 26, REG)
def window_T(t): return 92 + 13 * E(t, 1.6, 3.4) + 17 * E(t, 6.4, 2.6) - 17 * E(t, 9.8, 1.6)
def window(h, t, D):
    a = E(t, .4); T = window_T(t); x0, y0, x1, y1 = 1050, 210, 1810, 600; X = lambda q: x0 + (x1 - x0) * (np.asarray(q) - 90) / 35; Y = lambda q: y1 - (y1 - y0) * (np.asarray(q) - .90) / .108
    h.shade(960, 150, 1860, 1010, .5, 90); h.poly([(X(100), y0), (X(115), y0), (X(115), y1), (X(100), y1)], GOLD, .13 * E(t, 3.)); h.axes(x0, y0, x1, y1, "", "grip", a, 3); q = np.linspace(90, 125, 200); curve(h, q, M.temp_grip(q), X, Y, (T - 90) / 35 * 199, OR, 6, a, .8)
    for k in (90, 100, 110, 120): h.text(X(k) + (36 if k == 90 else 0), y1 + 14, f"{k} \u00b0C", GR, 26, REG, a, "m")
    h.text(X(107.5), y1 - 52, "the window", GOLD, 28, SEMI, E(t, 3.4), "m"); h.text(x0, 664, f"{T:.0f} \u00b0C", OR if T < 116 else (255, 90, 60), 92, BOLD, a); s = "too cold: it skates" if T < 99 else ("just right: it sticks" if T < 116 else "too hot: it blisters"); h.text(x0 + 330, 706, s, WH, 38, SEMI, a)
    h.head(x0, 806, "A WINDOW 15 DEGREES WIDE", E(t, 4.6)); h.text(x0, 846, "1% less grip  =  about 0.3 seconds lost every lap", WH, 34, REG, E(t, 7.6)); h.text(x0, 896, "over 60 laps, 18 seconds: a whole pit stop", GOLD, 34, SEMI, E(t, 9.2)); h.text(x0, 956, "a modern racing slick, simplified curve", GR, 26, REG, a)
def fling(h, t, D):
    a = E(t, .4); cx, cy, R = 560, 500, 300; k = E(t, .8, 5.6); w = 2 * np.pi * M.TURNS * k; ph = 2 * np.pi * M.TURNS * (np.clip(t - .8, 0, 5.6) / 5.6 * 0 + np.trapezoid([E(z, .8, 5.6) for z in np.linspace(0, t, 160)], np.linspace(0, t, 160)))
    h.shade(180, 130, 940, 880, .72, 80); c = np.linspace(0, 2 * np.pi, 160); ring = lambda r, col, wd, al, gl=0.: h.line(np.c_[cx + r * np.cos(c), cy + r * np.sin(c)], col, wd, al * a, gl); ring(R - 30, (46, 48, 54), 60, .95); ring(R, (150, 156, 164), 3, .9); ring(R - 62, (120, 126, 134), 4, .8); ring(60, (120, 126, 134), 4, .8)
    sm = w / FPS * .5   # half a frame of real motion: at full speed the spokes become a blur, as a camera sees it
    n = 48; u = float(np.clip((sm - .30) / .55, 0, 1)); u = u * u * (3 - 2 * u)
    if u < 1:
        for j in range(5):
            for i in range(n if sm > .02 else 1): z = ph + j * 2 * np.pi / 5 + sm * i / n; al = min(.75, .75 * 12 / max(12, sm * 150) * 12 / n * 1.6) if sm > .02 else .75; h.line([(cx + 64 * np.cos(z), cy + 64 * np.sin(z)), (cx + (R - 66) * np.cos(z), cy + (R - 66) * np.sin(z))], (170, 176, 184), 12, a * al * (1 - u))
    if u > 0:      # five spokes at 46 turns a second: an even grey disc, as the eye sees it
        yy, xx = np.mgrid[cy - R:cy + R, cx - R:cx + R]; d = np.hypot(xx - cx, yy - cy); al = (.42 * u * a * h.a * (62 / np.maximum(d, 62)) ** .8 * np.clip((d - 61) / 2, 0, 1) * np.clip((R - 63 - d) / 2, 0, 1))[..., None]; q = h.f[cy - R:cy + R, cx - R:cx + R]; q[:] = q * (1 - al) + 172. * al
    b = -.62; g = M.TREAD_G * k * k; L = 40 + 170 * k * k; u = np.array([np.cos(b), np.sin(b)]); v = np.array([-u[1], u[0]]); o = np.array([cx, cy]); h.poly([o + u * (R - 52) - v * 30, o + u * (R - 2) - v * 32, o + u * (R - 2) + v * 32, o + u * (R - 52) + v * 30], OR, a)
    p, q = o + u * (R + 8), o + u * (R + 8 + L); h.line([p, q], OR, 8, a, .8); h.poly([q + u * 26, q - v * 18, q + v * 18], OR, a); h.line([(cx, cy), o + u * (R - 60)], GOLD, 3, .8 * a); h.text(cx + 78, cy - 34, "0.33 m", GOLD, 28, SEMI, a)
    x = 1080; h.shade(1040, 160, 1860, 1000, .5, 90); h.head(x, 220, "THE TREAD TRIES TO LEAVE", a); h.text(x, 262, num(340 * k) + " km/h", WH, 84, BOLD, a); h.text(x, 376, f"{M.TURNS * k:.0f} turns a second", WH, 40, SEMI, a); h.text(x, 470, "speed\u00b2  \u00f7  radius  =  94.4\u00b2  \u00f7  0.33", WH, 36, REG, E(t, 3.4)); h.text(x, 524, num(g) + " g", OR, 130, BOLD, E(t, 1.2))
    h.text(x, 706, "one gram of rubber pulls like 2.8 kg", GOLD, 38, SEMI, E(t, 7.)); h.text(x, 760, "only the bond to the carcass holds it on", WH, 34, REG, E(t, 8.4)); h.note("the wheel turns at its real speed")
# ---- scene 11: fuel
_tk = {}
def fill(h, t, D):
    """the owner's side view, with the tank drawn where it sits: behind the driver, ahead of the engine"""
    if "ref" not in _tk or t < _tk["t"]: _tk["ref"] = None
    _tk["t"] = t; g = cv2.cvtColor(np.clip(h.f, 0, 255).astype(np.uint8), 6)[::2, ::2]
    if _tk["ref"] is None and t >= FILL_T0 - .02: _tk["ref"] = g[120:260, 380:520].copy()      # the air intake, followed as the camera settles
    q = E(t, FILL_T0, .8); k = E(t, FILL_T0 + .6, 2.8)
    if _tk["ref"] is not None and q > 0:
        r = cv2.matchTemplate(g[90:290, 340:560], _tk["ref"], cv2.TM_CCOEFF_NORMED); _, _, _, m = cv2.minMaxLoc(r); dx, dy = (m[0] + 340 - 380) * 2, (m[1] + 90 - 120) * 2; _tk["d"] = np.array([dx, dy]) if "d" not in _tk or t < FILL_T0 + .1 else _tk["d"] * .7 + np.array([dx, dy]) * .3; d = _tk["d"]
        P = np.float32([(742, 398), (812, 372), (884, 384), (902, 636), (728, 636), (722, 470)]) + d; yb, yt = P[:, 1].max(), P[:, 1].min(); y = yb - (yb - yt) * .96 * k; mk = np.zeros((H, W), np.uint8); cv2.fillPoly(mk, [np.int32(P)], 255); X = np.arange(int(P[:, 0].min()), int(P[:, 0].max())); s = y + 5 * np.sin(X / 26 + t * 5) * (1 - k * .7) + 3 * np.sin(X / 11 - t * 7) * (1 - k * .7)
        lq = np.zeros((H, W), np.uint8); cv2.fillPoly(lq, [np.int32(np.r_[np.c_[X, s], [(X[-1], yb + 4), (X[0], yb + 4)]])], 255); lq &= mk; z = cv2.GaussianBlur(lq.astype(np.float32) / 255, (0, 0), 1)[..., None] * h.a * q; gl = np.linspace(1.15, .8, H)[:, None, None]; h.f[:] = h.f * (1 - .62 * z) + np.float32([40, 140, 255]) * gl * .62 * z
        z = cv2.GaussianBlur(mk.astype(np.float32) / 255, (0, 0), 1)[..., None] * h.a * q; h.f[:] = h.f * (1 - .18 * z); h.line(np.r_[P, P[:1]], GOLD, 3, q, .8); sel = (s > yt + 8); inside = [i for i in range(len(X)) if sel[i] and 0 <= int(s[i]) < H and mk[int(s[i]), X[i]]]
        if len(inside) > 2: h.line(np.c_[X[inside], s[inside]], (255, 214, 150), 4, q, .7)
        e = E(t, FILL_T0 + .4, .5); p0 = np.float32([852, 372]) + d; h.line([p0, p0 + (120, -150) , p0 + (690, -150)], WH, 2, .8 * e); h.text(p0[0] + 126, p0[1] - 196, "the tank: a rubber bag behind the driver", WH, 28, SEMI, e)
    h.shade(80, 830, 1840, 1040, .5 * E(t, FILL_T0), 60); h.text(112, 852, num(210 * k) + " litres", GOLD, 76, BOLD, q); h.text(560, 852, num(156 * k) + " kg", WH, 76, BOLD, q); h.text(112, 956, "210 L  \u00d7  0.745 kg/L  =  156 kg: about what a race took in 1991", WH, 34, REG, E(t, FILL_T0 + 2.9))
FILL_T0 = 2.7
def perkm(h, t, D):
    k = E(t, 1.2, 7.4); a = E(t, .4); x0, x1, y = 160, 1760, 330; L = lambda q: x0 + (x1 - x0) * q; h.head(112, 170, "ONE RACE, NO REFUELLING", a); h.line([(x0, y), (x1, y)], GR, 6, .6 * a); h.line([(x0, y), (L(k), y)], OR, 8, a, .7)
    for j in range(0, 6): h.line([(L(j / 6.1), y - 16), (L(j / 6.1), y + 16)], WH, 2, .6 * a); h.text(L(j / 6.1), y + 28, f"{j * 50} km", GR, 26, REG, a, "m")
    h.dot(L(k), y, 15, WH, a, .9); h.text(x0, 440, num(305 * k) + " km", WH, 92, BOLD, a); w = 760; h.line([(980, 470), (980 + w, 470), (980 + w, 540), (980, 540), (980, 470)], GOLD, 3, a); rem = 1 - .97 * k; h.poly([(985, 475), (985 + (w - 10) * rem, 475), (985 + (w - 10) * rem, 535), (985, 535)], OR, .85 * a); h.text(980, 556, num(210 * rem) + " litres left", GOLD, 38, SEMI, a)
    h.text(112, 690, "210 L  \u00f7  305 km", WH, 38, REG, E(t, 4.)); h.text(112, 740, "0.69 L a kilometre", OR, 84, BOLD, E(t, 5.)); h.text(112, 880, "ten times what an ordinary car drinks", GOLD, 38, SEMI, E(t, 7.4)); h.text(112, 934, "run dry on the last lap and you lose the race", WH, 34, REG, E(t, 8.8))
_sp2 = (M.sprint(M.MASS), M.sprint(M.MASS + M.LOAD))
def weight_v(t): e = _sp2[0]; return float(np.interp(t - 2., e[:, 0], e[:, 1]))
def weight(h, t, D):
    u = max(0, t - 2.); a = E(t, .4); x0, x1 = 200, 1760; L = lambda v: x0 + (x1 - x0) * (v - 200) / 100; h.shade(60, 160, 1860, 1000, .62, 110); h.head(112, 200, "FULL AGAINST EMPTY, IN REAL TIME", a)
    for v in range(200, 301, 20): h.line([(L(v), 290), (L(v), 690)], WH, 1, .14 * a); h.text(L(v), 702, f"{v}", GR, 26, REG, a, "m")
    for y, n, s, c, m in ((400, "EMPTY: 600 kg", _sp2[0], GOLD, "last lap"), (590, "FULL: 756 kg", _sp2[1], OR, "first lap")):
        v = float(np.interp(u, s[:, 0], s[:, 1])); dn = u >= s[-1, 0]; h.text(x0, y - 82, n, c, 32, BOLD, a); h.text(x0 + 290, y - 78, m, GR, 28, REG, a); h.poly([(x0, y - 22), (L(v), y - 22), (L(v), y + 22), (x0, y + 22)], c, .5 * a); h.dot(L(v), y, 24, c, a, .8)
        if dn: h.text(x1, y - 92, f"300 in {s[-1, 0]:.1f} s", c, 46, BOLD, E(u, s[-1, 0], .3), "r")
        else: h.text(L(v), y - 92, f"{v:.0f}", c, 46, BOLD, a * E(u, .35, .3), "r") if L(v) > x0 + 560 else h.text(L(v) + 40, y - 26, f"{v:.0f}", c, 46, BOLD, a)
    h.text(x1, 744, "km/h", GR, 26, REG, a, "r"); h.head(112, 830, "SAME ENGINE, MORE TO PUSH", E(t, 7.2)); h.text(112, 868, "acceleration  =  force \u00f7 mass:   600 \u00f7 756  =  0.79", WH, 38, REG, E(t, 7.6)); h.text(112, 924, "a full car gives away a fifth of its acceleration", GOLD, 36, SEMI, E(t, 8.8))
def airmass(h, t, D):
    a = E(t, .4); base = 780; h.head(112, 170, "THE HEAVIER HALF OF THE FIRE", a); S_ = .285
    for x, n, m, c, t0, lab in ((230, "PETROL", 156, OR, 1., "156 kg"), (560, "THE CAR", 600, WH, 2.6, "600 kg"), (890, "AIR", 1909, CY, 4.2, "1,900 kg")):
        k = E(t, t0, 2.2 if m > 700 else 1.2); hh = m * S_ * k; h.poly([(x, base - hh), (x + 210, base - hh), (x + 210, base), (x, base)], c, .42 * a); h.line([(x, base), (x, base - hh), (x + 210, base - hh), (x + 210, base)], c, 3, a * min(1, k * 4), .4); h.text(x + 105, base + 16, n, GR, 28, SEMI, E(t, t0), "m"); h.text(x + 105, base - hh - 62, lab, c, 44, BOLD, E(t, t0 + .8), "m")
        if m > 700:
            g = np.random.default_rng(4)
            for j in range(70): z = g.random(3); yy = (z[1] + t * (.12 + .1 * z[2])) % 1; h.dot(x + 12 + 186 * z[0], base - 6 - (hh - 12) * yy, 3, WH, .5 * a * k, .3)
    x = 1250; h.text(x, 500, "156 kg of petrol", WH, 36, REG, E(t, 3.4)); h.text(x, 548, "\u00d7 12.2 of air to burn it", WH, 36, REG, E(t, 4.6)); h.text(x, 604, "1,900 kg", CY, 96, BOLD, E(t, 5.8)); h.text(112, 880, "three times the weight of the car, all of it through twelve trumpets", GOLD, 38, SEMI, E(t, 7.6)); h.text(112, 934, "that is why an engine is really an air pump", WH, 34, REG, E(t, 8.8))
# ---- scene 12: materials
def rods(h, t, D):
    a = E(t, 3.); x = 1130; h.shade(1090, 150, 1860, 1010, .35, 90)
    for i, (n, sub, c, s, d, q) in enumerate((("STEEL", "strong but heavy", WH, "1,517", "7.85", 193), ("TITANIUM", "a little weaker, far lighter", GOLD, "1,250", "4.43", 282))):
        y = 200 + i * 250; b = E(t, 3. + 2. * i); h.line([(x - 26, y), (x - 26, y + 196 * b)], RED, 3, b); h.text(x, y - 4, n, c, 36, BOLD, b, tr=3); h.text(x + 260, y + 2, sub, GR, 28, REG, b); h.text(x, y + 48, f"{s} MPa  \u00f7  {d} g/cm\u00b3", WH, 34, REG, E(t, 3.6 + 2 * i)); h.text(x, y + 96, num(q * E(t, 4. + 2 * i, 1.)), c, 92, BOLD, E(t, 4. + 2 * i))
    h.head(x, 720, "STRENGTH FOR ITS WEIGHT", E(t, 7.4)); h.text(x, 760, "282  \u00f7  193  =  46% better", WH, 38, REG, E(t, 8.)); h.text(x, 818, "at 5,800 g every gram saved at the piston", GOLD, 32, SEMI, E(t, 9.6)); h.text(x, 860, "is 5.8 kg less pull on the rod", GOLD, 32, SEMI, E(t, 9.6))
    b = E(t, 3.4) * (1 - E(t, D - .6, .4)); h.text(395, 966, "steel", WH, 30, SEMI, b, "m"); h.text(872, 966, "titanium", GOLD, 30, SEMI, b, "m")
def skin(h, t, D):
    a = E(t, .4); x0, y0, x1, y1 = 1000, 210, 1800, 620; h.shade(960, 150, 1860, 1010, .5, 90); X = lambda q: x0 + (x1 - x0) * np.asarray(q); Y = lambda q: y1 - (y1 - y0) * np.asarray(q); h.axes(x0, y0, x1, y1, "", "heat inside the piston crown, by depth", a, 3); d = np.linspace(0, 1, 240); ph = 2 * np.pi * (t * .42) ; dl = np.sqrt(M.DIFF / (np.pi * M.FIRES / 12)) * 1e3
    w = np.exp(-d / dl) * np.cos(ph - d / dl); env = np.exp(-d / dl); h.line(np.c_[X(d), Y(.5 + .46 * env)], GR, 2, .6 * a); h.line(np.c_[X(d), Y(.5 - .46 * env)], GR, 2, .6 * a); h.line(np.c_[X(d), Y(.5 + .46 * w)], OR, 6, a, .8)
    for q in (.25, .5, .75, 1.): h.text(X(q), y1 + 14, f"{q:g} mm", GR, 26, REG, a, "m")
    b = E(t, 5.4); h.line([(X(.21), y0), (X(.21), y1)], GOLD, 3, b); h.text(X(.21) + 14, y0 + 6, "0.2 mm", GOLD, 40, BOLD, b)
    x = x0; h.head(x, 716, "THE FIRE HAS NO TIME TO SOAK IN", E(t, 1.4)); h.text(x, 756, "one burn lasts 0.77 thousandths of a second", WH, 34, REG, E(t, 2.4)); h.text(x, 806, "depth  =  \u221a( 60 mm\u00b2/s  \u00d7  0.00077 s )  =  0.21 mm", WH, 34, REG, E(t, 4.)); h.text(x, 862, "0.2 mm: two sheets of paper", GOLD, 40, SEMI, E(t, 6.4)); h.text(x, 922, "then cool air and an oil jet carry the heat away", WH, 34, REG, E(t, 8.4)); h.note("shown 250 times slower than real, simplified")
def fatigue(h, t, D):
    u = max(0, t - .6); real = 13000 / 60 * u; f = E(t, 6., 3.2); n = real if f <= 0 else real + (1.17e6 - real) * f ** 3; a = E(t, .4); h.shade(80, 150, 1100, 1010, .5, 90); h.head(112, 200, "PULLED AND PUSHED EVERY TURN", a); h.text(112, 246, num(n), WH, 170, BOLD, a); h.text(112, 452, "turns, counted in real time" if t < 6. else "turns: one flat-out race", GR, 34, SEMI, a)
    x0, y0, x1, y1 = 150, 560, 1040, 790; q = np.linspace(0, 1, 500); p = 2 * np.pi * (q * 2.5 + t * 1.2); lam = M.r / M.ROD; w = (np.cos(p) + lam * np.cos(2 * p)) / (1 + lam); y = (y0 + y1) / 2; h.line([(x0, y), (x1, y)], WH, 1, .4 * a); h.line(np.c_[x0 + (x1 - x0) * q, y - 95 * w], OR, 5, a, .6); h.text(x0, y0 - 44, "pull on the rod: 1.7 tonnes at every peak", GR, 27, REG, a)
    h.text(112, 850, "13,000 turns a minute  \u00d7  90 minutes  =  1.17 million", WH, 36, REG, E(t, 6.6)); h.text(112, 906, "one scratch can grow into a crack: every part is polished and checked", GOLD, 32, SEMI, E(t, 9.))
def grow(h, t, D):
    a = E(t, .4); k = E(t, 1.4, 4.6); x0 = 170; L0 = 1080; h.shade(80, 150, 1860, 1010, .5, 90); h.head(112, 190, "THE EXHAUST GETS LONGER", a); h.text(112, 228, "same pipe, cold and at full power", GR, 32, REG, a)
    for y, e, lab in ((360, 0., "cold"), (520, k, "running")):
        x1 = x0 + L0 + 230 * e; c = np.float32([(120, 126, 134), (255, 120, 40)]); col = tuple(c[0] * (1 - e) + c[1] * e); h.poly([(x0, y - 34), (x1, y - 34), (x1, y + 34), (x0, y + 34)], col, .85 * a)
        for d, al in ((-24, .22), (-14, .35), (22, .0)): h.line([(x0, y + d), (x1, y + d)], WH, 7, al * a)
        h.line([(x1, y - 34), (x1, y + 34)], col, 8, a, 1.1 * e); h.text(x0 + 20, y - 18, lab, WH, 32, SEMI, a)
    xa = x0 + L0; h.line([(xa, 300), (xa, 600)], WH, 2, .7 * a); h.line([(xa + 230 * k, 440), (xa + 230 * k, 600)], GOLD, 3, E(t, 1.6)); h.text(xa + 250, 566, f"+ {7.7 * k:.1f} mm", GOLD, 60, BOLD, E(t, 1.8)); h.text(xa + 250, 640, "growth drawn 17 times larger", GR, 24, REG, a)
    h.text(112, 700, "growth  =  15 millionths  \u00d7  0.6 m of pipe  \u00d7  850 degrees hotter", WH, 38, REG, E(t, 3.6)); h.text(112, 752, "7.7 mm", OR, 100, BOLD, E(t, 5.)); h.text(112, 890, "bolt it down solid and it tears itself apart, so the joints are made to slide", GOLD, 34, SEMI, E(t, 7.)); h.note("example pipe")

# ---- scene 13: brakes
STOPS = int(np.count_nonzero((np.diff((M.lap()["gx"] < -2.5).astype(int)) == 1)))      # heavy braking zones in one lap of our circuit
def disc_T(t, cam):      # the same curve as window.DISCF in cg.html
    b, T0, dT = (1.6, 560, 440) if cam == 2 else (4.2, 460, 500); u = float(np.clip((t - b) / 2.09, 0, 1)); Tp = T0 + dT * u * (2 - u); return Tp if t < b + 2.09 else T0 + dT * np.exp(-(t - b - 2.09) / 9.5)
def disc(h, t, D):
    x = 1090; u = max(0, t - 4.2); S = M.STOP; i = min(len(S) - 1, int(u * 480)); a = E(t, 3.0); h.shade(1040, 130, 1880, 1010, .35, 90); h.head(x, 190, "340 TO 80, IN REAL TIME", a)
    h.text(x, 230, num(S[i, 2]), WH, 150, BOLD, a); h.text(x + 306, 330, "km/h", GR, 36, SEMI, a); h.text(x + 456, 262, num(S[i, 1]) + " m", WH, 52, BOLD, a); h.text(x + 456, 330, f"{min(u, S[-1, 0]):.1f} s", GR, 36, SEMI, a)
    h.text(x + 640, 262, f"{(S[i, 3] if 0 < u < S[-1, 0] else 0):.1f} g", OR, 52, BOLD, a); h.text(x + 640, 332, "braking", GR, 32, REG, a)
    h.head(x, 470, "SPEED TURNED INTO HEAT", E(t, 7.)); h.text(x, 510, "\u00bd  \u00d7  600 kg  \u00d7  ( 94.4\u00b2  \u2212  22.2\u00b2 )", WH, 38, REG, E(t, 7.6)); h.text(x, 566, "2.5 million joules", OR, 72, BOLD, E(t, 8.4)); h.text(x, 680, "\u00f7  2.1 s  =  1.2 megawatts", WH, 38, REG, E(t, 9.6)); h.text(x, 734, "twice the power of the engine", GOLD, 38, SEMI, E(t, 10.4)); h.text(x, 826, "it would boil 7.5 litres of cold water", WH, 34, REG, E(t, 11.6)); h.text(x, 960, "the disc turns 60 times slower than real", GR, 24, REG, a)
def disc2(h, t, D):
    x0, y0, x1, y1 = 1110, 210, 1810, 590; a = E(t, .5); h.shade(1060, 140, 1890, 1010, .5, 90); X = lambda q: x0 + (x1 - x0) * np.asarray(q) / 13; Y = lambda q: y1 - (y1 - y0) * (np.asarray(q) - 200) / 950; h.poly([(x0, Y(1000)), (x1, Y(1000)), (x1, Y(400)), (x0, Y(400))], GOLD, .10 * E(t, 4.4)); h.axes(x0, y0, x1, y1, "", "temperature of the rubbing face", a, 0)
    for q in (400, 1000): h.line([(x0, Y(q)), (x1, Y(q))], GOLD, 2, .5 * E(t, 4.4)); h.text(x0 + 14, Y(q) - 40, f"{q:,} \u00b0C", GOLD, 26, SEMI, E(t, 4.4))
    q = np.linspace(0, 13, 312); curve(h, q[:int(max(2, t * 24))], np.array([disc_T(z, 2) for z in q[:int(max(2, t * 24))]]), X, Y, 10 ** 6, OR, 6, a, .8); h.text(x1, y0 - 58, f"{disc_T(t, 2):,.0f} \u00b0C", OR, 56, BOLD, a, "r"); h.text(X(6.6), Y(660), "carbon grips best in here", GOLD, 28, SEMI, E(t, 5.2))
    x = x0; h.head(x, 680, "ONE STOP, ONE FRONT DISC", E(t, 2.6)); h.text(x, 720, "0.67 MJ  \u00f7  ( 1.3 kg  \u00d7  1.7 kJ/kg\u00b7K )", WH, 36, REG, E(t, 3.2)); h.text(x, 772, "the whole disc: 300 \u00b0C hotter", OR, 48, BOLD, E(t, 4.)); h.text(x, 848, "the rubbing face climbs even more", WH, 34, REG, E(t, 6.4)); h.text(x, 900, "cold carbon hardly bites at all", WH, 34, REG, E(t, 8.4)); h.text(x, 960, "the disc turns 60 times slower than real", GR, 24, REG, a)
def pair(h, t, D):
    h.shade(200, 740, 1720, 1080, .55, 70); h.head(112, 62, "THE SAME DISC, TWO MATERIALS", E(t, .6))
    for x, n, kg, T, c, t0 in ((620, "CARBON", M.DISC["m"], "still works at 1,000 \u00b0C", GOLD, 1.4), (1300, "STEEL", M.STEEL_DISC, "loses its bite above about 650 \u00b0C", WH, 2.4)):
        a = E(t, t0); h.text(x, 742, n, c, 34, BOLD, a, "m", 0); h.text(x, 782, f"{kg * E(t, t0 + .3, 1.):.1f} kg", c, 88, BOLD, a, "m"); h.text(x, 896, T, WH, 32, REG, E(t, 6.6), "m")
    h.text(960, 960, "four times lighter, on a part that has to spin and stop with the wheel", GOLD, 36, SEMI, E(t, 8.6), "m")
# ---- scene 14: a gear change
def dogs_rpm(t): return M.RPM + (M.DROP - M.RPM) * E(t, 5.6, 3.4)
def dogs(h, t, D):
    x = 1210; a = E(t, 2.8); ms = float(np.clip((t - 5.) / 4.6, 0, 1)) * 50; h.shade(1170, 130, 1890, 1010, .45, 90); h.head(x, 190, "FIFTH TO SIXTH, AT 290", a); h.text(x, 226, num(ms), WH, 150, BOLD, a); h.text(x + 218, 322, "thousandths of a second", GR, 34, SEMI, a)
    h.text(x, 420, num(round(dogs_rpm(t) / 10) * 10) + " rpm", OR, 64, BOLD, a); s, c = ("locked in fifth: full power", WH) if t < 5. else (("the ring slides out: no drive", GOLD) if t < 6. else (("the engine slows to match", GOLD) if t < 8.6 else (("the ring slides into sixth", GOLD) if t < 9.6 else ("locked in sixth: full power", WH)))); h.text(x, 502, s, c, 38, SEMI, a)
    h.head(x, 610, "THE NEXT GEAR TURNS SLOWER", E(t, 6.4)); h.text(x, 650, "13,000  \u00d7  290  \u00f7  340  =  11,090 rpm", WH, 36, REG, E(t, 7.)); h.head(x, 766, "SIX SMALL TEETH CARRY IT ALL", E(t, 10.2)); h.text(x, 806, "450 N\u00b7m  \u00f7  35 mm  =  12.9 kN", WH, 36, REG, E(t, 10.8)); h.text(x, 860, "1.3 tonnes of push", GOLD, 40, SEMI, E(t, 11.6)); h.text(x, 960, "shown about 100 times slower than real; shafts slower still", GR, 24, REG, a)
def cut(h, t, D):
    x0, y0, x1, y1 = 150, 250, 1250, 700; a = E(t, .5); X = lambda q: x0 + (x1 - x0) * (np.asarray(q) + 15) / 90; Y = lambda q: y1 - (y1 - y0) * np.asarray(q); h.axes(x0, y0, x1, y1, "", "one gear change, fifth to sixth", a, 0); q = np.linspace(-15, 75, 361)
    push = 1 - np.clip(q / 5, 0, 1) + np.clip((q - 45) / 5, 0, 1) * .97; rv = .92 - .30 * (lambda z: z * z * (3 - 2 * z))(np.clip((q - 6) / 37, 0, 1)); now = -15 + 90 * float(np.clip((t - 1.) / 7.2, 0, 1)); k = int((now + 15) / 90 * 360)
    h.poly([(X(0), y0), (X(50), y0), (X(50), y1), (X(0), y1)], GOLD, .12 * E(t, 2.)); curve(h, q, rv, X, Y, k, WH, 5, a, .3); curve(h, q, push * .5, X, Y, k, OR, 6, a, .8)
    for m in (0, 50): h.text(X(m), y1 + 14, f"{m} ms" if m else "0", GR, 26, REG, a, "m")
    h.text(X(-13), Y(.92) + 14, "revs", WH, 28, SEMI, a); h.text(X(-13), Y(.5) - 44, "push", OR, 28, SEMI, a); h.text(X(25), y0 + 14, "50 ms", GOLD, 44, BOLD, E(t, 5.), "m"); h.text(X(25), Y(.12), "spark cut, ring across, spark back", GOLD, 28, SEMI, E(t, 5.4), "m")
    h.head(112, 800, "A SHIFT YOU CANNOT SEE", E(t, 7.4)); h.text(112, 840, "a blink lasts 200 thousandths of a second", WH, 38, REG, E(t, 8.)); h.text(112, 894, "four gear changes fit inside it", GOLD, 40, SEMI, E(t, 9.4))
LAPG = M.lap(); CHANGES = int(np.count_nonzero(np.diff(LAPG["gear"])))
def clutch(h, t, D):
    h.shade(60, 130, 1860, 1010, .5, 110); a = E(t, .4); h.head(112, 170, "NO PUSH FROM THE ENGINE, IN REAL TIME", a); h.text(1808, 158, "shown at the same speed, 290 km/h", GR, 30, REG, a, "r"); x0, x1 = 160, 1760; L = lambda m: x0 + (x1 - x0) * m / 110; v = 290 / 3.6; per = 3.2; u = (t - 1.4) % per if t > 1.4 else 0.; cyc = int((t - 1.4) // per) if t > 1.4 else -1
    for y, n, s_, c, lab in ((360, "THIS CAR", M.SHIFT, GOLD, "0.05 s"), (580, "ORDINARY CAR, WITH A CLUTCH", M.SHIFT_ROAD, WH, "1 s")):
        h.text(x0, y - 92, n, c, 32, BOLD, a); h.line([(x0, y), (x1, y)], WH, 2, .3 * a); m = v * u; g0, g1 = 16, 16 + v * s_; e = min(max(m, g0), g1); done = cyc > 0 or m >= g1
        if m > g0 or cyc > 0: h.line([(L(g0), y), (L(g1 if cyc > 0 else e), y)], RED, 14, a, .8)
        if m < 110 and t > 1.4: h.dot(L(m), y, 17, c, a, .8)
        h.text(L(g0), y + 26, f"{lab}:  {v * s_:.0f} metres with no push", WH, 34, SEMI, a * (1. if done and cyc >= 0 else 0.))
    h.head(112, 760, f"{CHANGES} GEAR CHANGES EVERY LAP", E(t, 7.4)); h.text(112, 800, f"{CHANGES}  \u00d7  0.05 s  =  {CHANGES * .05:.0f} seconds without power", WH, 38, REG, E(t, 8.)); h.text(112, 854, f"at a second each it would be a whole minute", GOLD, 38, SEMI, E(t, 9.4))
# ---- scene 15: the driver
def neck_g(t): return 5.3 * E(t, 4.6, 1.1) * (1 - E(t, 8.6, .9)) - 5.3 * E(t, 10., 1.) * (1 - E(t, 13.4, .9))
def helmet(h, t, D):
    x = 1200; g = abs(neck_g(t)); a = E(t, 3.0); h.shade(1160, 130, 1890, 1010, .35, 90); h.head(x, 190, "A CORNER AT 300", a); h.text(x, 228, f"{g:.1f} g", OR, 150, BOLD, a); h.text(x + 392, 324, "sideways", GR, 38, SEMI, a)
    h.text(x, 440, num(round(M.HEAD * g)) + " kg", WH, 110, BOLD, E(t, 4.4)); h.text(x + 330, 500, "pulling at the neck", GR, 38, SEMI, E(t, 4.4)); h.head(x, 650, "WHAT A HEAD WEIGHS IN HERE", E(t, 6.)); h.text(x, 690, "5 kg of head  +  1.5 kg of helmet", WH, 38, REG, E(t, 6.6)); h.text(x, 744, "6.5 kg  \u00d7  5.3  =  34 kg", WH, 38, REG, E(t, 7.6)); h.text(x, 826, "like holding a ten-year-old child", GOLD, 36, SEMI, E(t, 9.)); h.text(x, 874, "by the side of your helmet", GOLD, 36, SEMI, E(t, 9.))
BL = (4.2, 8.4)      # when the eyes shut
def lids(t):
    for b in BL:
        if b <= t < b + .2: return 1.
        if b - .09 <= t < b: return (t - b + .09) / .09
        if b + .2 <= t < b + .32: return 1 - (t - b - .2) / .12
    return 0.
def blink(h, t, D):
    k = lids(t)
    if k > 0: e = 560 * k * k * (3 - 2 * k); yy = np.arange(H)[:, None]; cv = 70 * (1 - ((np.arange(W) - W / 2) / (W / 2)) ** 2)[None]; m = np.clip((e - cv * (1 - k) - np.minimum(yy, H - yy)) / 60, 0, 1)[..., None]; h.f *= 1 - m
    a = E(t, .5); h.shade(60, 560, 1860, 1010, .5, 90); h.head(112, 160, "THE DRIVER BLINKS", a); n = sum(t >= b for b in BL); s = 0. if not n else min(.2, t - BL[n - 1]); h.text(112, 200, f"{94.4 * s:.0f} m", WH, 170, BOLD, a); h.text(112 + 420, 318, "driven with both eyes shut", GR, 40, SEMI, a)
    x0, x1, y = 160, 1760, 660; L = lambda m: x0 + (x1 - x0) * m / 40; h.line([(x0, y), (x1, y)], WH, 2, .5 * a)
    for m in range(0, 41, 10): h.line([(L(m), y - 9), (L(m), y + 9)], WH, 2, .6 * a); h.text(L(m), y + 18, f"{m} m", GR, 26, REG, a, "m")
    h.line([(x0, y - 40), (L(max(.01, 94.4 * s)), y - 40)], OR, 16, a * (n > 0), .8); h.text(L(19.4), y - 62, "340 km/h", OR, 30, SEMI, E(t, 5.), "l"); b = E(t, 6.4); h.line([(x0, y - 100), (L(5.6), y - 100)], WH, 16, b); h.text(L(6.1), y - 122, "the same blink at 100 km/h", WH, 30, SEMI, b)
    h.head(112, 780, "TWO TENTHS OF A SECOND", E(t, 5.2)); h.text(112, 820, "94.4 m/s  \u00d7  0.2 s  =  19 metres", WH, 40, REG, E(t, 5.8)); h.text(112, 880, "seeing a light change and moving a foot takes about the same again", GOLD, 34, SEMI, E(t, 9.8))
def ecg(p):
    g = lambda c, w, q: q * np.exp(-((p - c) / w) ** 2 / 2); return g(.18, .025, .10) + g(.285, .008, -.13) + g(.31, .010, 1.) + g(.338, .009, -.24) + g(.55, .04, .22)
def heart(h, t, D):
    f = M.BPM / 60; x0, x1, y = 112, 1808, 400; a = E(t, .4); h.shade(60, 130, 1860, 1010, .55, 110); h.head(112, 170, "THE DRIVER'S HEART, IN REAL TIME", a); q = np.linspace(0, 1, 5000); span = 4.; tt = t - (1 - q) * span; w = np.where(tt > .4, ecg((tt * f) % 1), 0); p = np.c_[x0 + (x1 - x0) * q, y + 60 - 170 * w]; h.line(p, (255, 70, 80), 4, a, .7); h.dot(*p[-1], 9, WH, a, .8)
    h.text(112, 560, "170", WH, 150, BOLD, E(t, 1.2)); h.text(400, 656, "beats a minute", GR, 40, SEMI, E(t, 1.2)); h.text(760, 640, "for an hour and a half", WH, 44, SEMI, E(t, 2.4)); h.text(1250, 646, "sitting still, yours is near 70", GR, 32, REG, E(t, 3.6))
    h.head(112, 780, "BETWEEN TWO HEARTBEATS", E(t, 5.)); h.text(112, 820, "13,000  \u00f7  170  =  76 turns of the engine", WH, 42, REG, E(t, 5.6)); h.text(112, 880, "459 power strokes for every beat of the heart", GOLD, 40, SEMI, E(t, 7.4)); h.text(112, 940, "the cockpit is close to 50 \u00b0C: up to three litres are lost as sweat", WH, 34, REG, E(t, 9.4))
LAPS = round(M.RACE * 1000 / LAPG["L"])
def pedal(h, t, D):
    n = STOPS * LAPS; h.shade(0, 60, 1920, 1080, .78, 110); a = E(t, .4); h.head(112, 170, "ONE LEG, NO HELP FROM THE ENGINE", a); h.text(112, 210, "100 kg", WH, 150, BOLD, a); h.text(660, 306, "on the pedal, every heavy stop", GR, 40, SEMI, a); u = float(np.clip((t - 2.) / 5., 0, 1)); m = int(n * u ** 1.6); cols = LAPS; dx = 1690 / cols; al = E(t, 1.4)
    for i in range(n):
        x, y = 124 + (i // STOPS) * dx, 440 + (i % STOPS) * 30
        if i < m: h.dot(x, y, 8.5, OR if i % STOPS else GOLD, .95 * al)
        else: h.dot(x, y, 5, GR, .35 * al)
    y = 440 + STOPS * 30 + 16; h.text(124, y, "one column is one lap", GR, 28, REG, al); h.text(1808, y - 6, num(m) + " stops", OR, 44, BOLD, al, "r"); h.head(112, 850, "ONE RACE", E(t, 6.6)); h.text(112, 888, f"{STOPS} stops  \u00d7  {LAPS} laps  \u00d7  100 kg  =  {n * .1:.0f} tonnes, pushed with one leg", WH, 40, REG, E(t, 7.))
# ---- scene 17: one lap
LEAD = 2.; _XY = LAPG["xy"]; _lo, _hi = _XY.min(0), _XY.max(0); _ms = 430 / (_hi[0] - _lo[0]); MAPP = lambda p: np.c_[1420 + (p[:, 0] - _lo[0]) * _ms, 110 + (_hi[1] - p[:, 1]) * _ms]; _MP = MAPP(np.r_[_XY, _XY[:1]])[::6]
def lap_at(tt, k): T = LAPG["T"]; return float(np.interp(tt % T, np.r_[LAPG["t"], T], np.r_[LAPG[k], LAPG[k][:1]]))
CAPS = [(5.2, 8.7, "THE AIR", "at 340, nearly all 820 horsepower goes into pushing it aside"), (9.0, 14.5, "BRAKES", "340 to 117 km/h in about 120 metres: discs near 1,000 \u00b0C"), (17.0, 22.5, "TITANIUM RODS", "at 13,000 rpm each piston stops and starts 433 times a second"), (24.0, 29.0, "GRIP", "at 250 km/h, nearly 900 kg of air holds it down"), (36.0, 40.2, "THE DRIVER", "34 kg pulling at the neck through this bend"), (47.5, 53.0, "TYRES", "four footprints, about 18 cm\u00b2 of rubber truly touching"), (55.0, 60.5, "FIRE", "at 13,000 rpm, 1,300 power strokes every second"), (62.5, 68.0, "GEARS", f"{CHANGES} changes this lap, 50 thousandths of a second each"), (71.5, 77.5, "FUEL", f"{LAPG['L'] / 1e3 * M.PER_KM:.1f} litres burned in this one lap")]
def lapd(h, t, D):
    tt = t - LEAD; T = LAPG["T"]; g = lambda k: lap_at(tt, k); v, rpm, gx, gy = g("v"), g("rpm"), g("gx"), g("gy"); gr = int(LAPG["gear"][int(np.searchsorted(LAPG["t"], tt % T, "right") - 1)]); rpm = v / 3.6 / M.RW * 60 / 2 / np.pi * M.GEARS[gr - 1]; a = E(t, 1.)
    h.shade(0, 700, 560, 1080, .55, 80); h.shade(1500, -80, 2000, 84, .8, 26); h.shade(1380, 60, 1960, 400, .5, 60); h.shade(1470, 700, 1920, 1080, .72, 70)
    d = num(v)
    for j, ch in enumerate(d): h.text(130 + 78 * (j + 3 - len(d)), 768, ch, WH, 124, BOLD, a, "m")
    h.text(340, 846, "km/h", GR, 36, SEMI, a); h.text(94, 912, f"GEAR {gr}", GOLD, 36, BOLD, a); h.text(256, 918, num(rpm // 50 * 50) + " rpm", WH, 28, SEMI, a)
    for j in range(30): h.poly([(94 + j * 10, 972), (101.5 + j * 10, 972), (101.5 + j * 10, 996), (94 + j * 10, 996)], RED if j > 25 else (OR if j > 20 else WH), a * (.95 if j / 30 < (rpm - 5000) / 8100 else .13))
    s = min(max(tt, 0), T); mm, ss_ = divmod(s, 60); h.text(94, 690, f"{int(mm)}:{ss_:04.1f}", WH, 48, BOLD, a * E(t, 3.2)); done = E(tt, T, .3); h.text(250, 700, "lap complete" if done else "", GOLD, 34, SEMI, done)
    h.line(_MP, WH, 5, .55 * a); p = MAPP(np.array([[g_ for g_ in (np.interp(tt % T, np.r_[LAPG["t"], T], np.r_[_XY[:, i], _XY[0, i]]) for i in (0, 1))]]))[0]; h.dot(*p, 10, RED, a, 1.); q = MAPP(_XY[:1])[0]; h.line([(q[0], q[1] - 11), (q[0], q[1] + 11)], WH, 3, a)
    cx, cy, R = 1768, 880, 92; c = np.linspace(0, 2 * np.pi, 90)
    for k in (2, 4, 6): h.line(np.c_[cx + R * k / 6 * np.cos(c), cy + R * k / 6 * np.sin(c)], WH, 1, .35 * a)
    e = (cx + R * gy / 6, cy + R * gx / 6); h.line([(cx, cy), e], OR, 4, a, .5); h.dot(*e, 10, OR, a, .8); h.text(1650, 780, f"{np.hypot(gx, gy):.1f} g", OR, 54, BOLD, a, "r"); h.text(1650, 846, "on the driver", GR, 26, REG, a, "r"); h.text(1650, 906, f"{max(0, min(1, tt / T)) * LAPG['L'] / 1e3 * M.PER_KM:.2f} L", GOLD, 44, BOLD, a, "r"); h.text(1650, 962, "burned", GR, 26, REG, a, "r")
    for t0, t1, n, l in CAPS:
        q = E(t, t0, .5) * (1 - E(t, t1 - .5, .5))
        if q > 0: h.shade(40, 90, 1290, 290, .74 * q, 60); h.head(94, 160, n, q); h.text(94, 200, l, WH, 40, SEMI, q)
# ---- scene 18: the sum
SEC = [("N00_crank", 1.6, "217", "turns of the crankshaft in one second", 217), ("N00_fire", 5.6, "1,300", "power strokes", 1300), ("N05_air", 1.3, "379", "litres of air", 379), ("N14_fire", 0., "45", "grams of petrol", 45), ("TRK", 0., "94", "metres of track", 94), ("REAR", .2, "612", "kilojoules: enough to lift the whole car 104 metres", 612)]
def second(h, t, D):
    L = 2.6 - 14 / 24; i = min(len(SEC) - 1, int(t / L)); u = t - i * L; h.shade(0, 640, 1500, 1080, .75, 110); h.shade(60, 100, 900, 220, .5, 60); h.head(112, 150, "ONE SECOND AT FULL POWER", E(t, 3.4)); a = E(u, .15, .35) * (1 - (E(u, L - .25, .25) if i < len(SEC) - 1 else 0)); n = SEC[i][4] * float(np.clip((u - .35) / 1., 0, 1)); h.text(112, 690, num(n), WH, 190, BOLD, a); h.text(118, 910, SEC[i][3], GOLD, 46, SEMI, a)
def sums(h, t, D):
    h.shade(60, 100, 1860, 1010, .5, 110); a = E(t, .4); h.head(112, 170, "TWELVE CYLINDERS AGAINST FOUR", a); h.text(1120, 158, "ORDINARY CAR", WH, 32, BOLD, a, "r"); h.text(1700, 158, "THIS V12", GOLD, 32, BOLD, a, "r")
    for i, (n, o, v) in enumerate((("power", "150 hp", "820 hp"), ("top speed", "215 km/h", "340 km/h"), ("cornering at 300", "\u2013", "5.3 g"), ("200 to 0", "157 m", "61 m"), ("petrol for a kilometre", "0.07 L", "0.69 L"), ("how long it lasts", "5,000 hours", "one race"))):
        b = E(t, 1. + 1.1 * i); y = 236 + 98 * i
        if n == "cornering at 300": n, o = "grip in a fast corner", "1.0 g"
        h.line([(112, y + 82), (1808, y + 82)], WH, 1, .16 * b); h.text(112, y + 20, n, GR, 38, REG, b); h.text(1120, y + 8, o, WH, 54, BOLD, b, "r"); h.text(1700, y + 8, v, GOLD, 54, BOLD, b, "r")
    h.text(112, 880, "nothing here makes sense for the road", WH, 44, SEMI, E(t, 8.6)); h.text(112, 940, "every part of it makes sense for ninety minutes", GOLD, 44, SEMI, E(t, 10.))

# ---------------------------------------------------------------- sound: all synthesised here
rng = np.random.default_rng(11)
def lp(x, f, n=1):
    F = np.fft.rfft(x); q = np.fft.rfftfreq(len(x), 1 / SR); return np.fft.irfft(F / (1 + (q / f) ** (2 * n)), len(x))
def bp(x, a, b): return lp(x, b, 2) - lp(x, a, 2)
def thump(f0=62, d=.55, bright=.35):
    t = np.arange(int(d * SR)) / SR; b = np.sin(2 * np.pi * (f0 * t + f0 * .5 * (1 - np.exp(-t * 22)) / 11)) * np.exp(-t * 7); n = lp(rng.normal(0, 1, len(t)), 900) * np.exp(-t * 14) * bright * 3; return (b + n) * np.minimum(1, t / .004)
def hits(D, times, **k):
    y = np.zeros(int(D * SR) + SR)
    for i, x in enumerate(times):
        if 0 <= x < D: h_ = thump(**{a: (b[i % len(b)] if isinstance(b, (list, tuple)) else b) for a, b in k.items()}); i0 = int(x * SR); y[i0:i0 + len(h_)] += h_
    return y[:int(D * SR)]
def engine(rpm, cyl=12, bright=1.):
    """an engine note at a changing rpm: harmonics of the firing rate over the half-order rumble, a little rough, rolled off"""
    ph = 2 * np.pi * np.cumsum(rpm / 60) / SR; f = cyl / 2; r = lp(rng.normal(0, 1, len(ph)), 30); r = r / r.std() * .05; y = 0
    for o, a in ((f / 4, .30), (f / 2, .55), (f, 1.), (f * 1.5, .22), (f * 2, .42 * bright), (f * 3, .16 * bright)): y = y + a * np.sin(o * ph * 1. + r * o + o)
    return np.tanh(y * .9) + bp(rng.normal(0, 1, len(ph)), 300, 2500) * .10
def air(D, lo, hi, env): return bp(rng.normal(0, 1, int(D * SR)), lo, hi) * env
QUIET = ("disc", "disc2", "pair", "dogs", "cut", "clutch", "helmet", "blink", "heart", "pedal", "lapd", "second", "sums", "end")
def sound(n, D):
    N = int(D * SR); t = np.arange(N) / SR; roomy = lambda y: y + .25 * np.roll(y, int(.031 * SR)) * (t > .031) + .16 * np.roll(y, int(.047 * SR)) * (t > .047); hum = lp(np.sin(2 * np.pi * 41 * t) + .6 * np.sin(2 * np.pi * 61.7 * t), 200) * .10
    if n == "press": y = hits(D, [(200 + 720 * k) / 110 for k in range(4)], f0=48, d=.9) * 1. + air(D, 200, 1800, .12 * np.clip(np.sin(np.radians(110 * t - 200)), 0, 1))
    if n == "accel": y = hits(D, [180 * k / 130 for k in range(12)], f0=[60, 46], d=.5, bright=[.3, .15]) * .7 + air(D, 150, 1400, .28 * np.abs(np.sin(np.radians(130 * t))))
    if n == "duo": y = .8 * hits(D, [(60 + 720 * k) / 200 for k in range(5)], f0=66, d=.6) + .8 * hits(D, [(60 * 13 / 6 * 6 / 13 + 720 * k) / (200 * 6 / 13) for k in range(3)], f0=42, d=.9) + air(D, 150, 1200, .14 * np.abs(np.sin(np.radians(200 * t))))
    if n == "v12": y = hits(D, [60 * k / 140 for k in range(40)], f0=[52, 58, 49, 62], d=.5) * .75
    if n == "gear": y = lp(np.sin(2 * np.pi * 96 * t + .8 * np.sin(2 * np.pi * 4.25 * t)), 400) * .25 + air(D, 300, 2600, .10 * (.5 + .5 * np.sign(np.sin(2 * np.pi * 4.25 * t))))
    if n == "runup": r = np.interp(np.maximum(0, t - .8), RUN[:, 0], RUN[:, 3]); r[t < .8] = 6500; cut = np.interp(np.maximum(0, t - .8), RUN[:, 0], np.r_[0, np.abs(np.diff(RUN[:, 3])) > 800].astype(float)); y = lp(engine(lp(r, 60)), 3200) * (.55 + .45 * np.clip(t / 1.5, 0, 1)) + air(D, 200, 3000, .16 * np.interp(np.maximum(0, t - .8), RUN[:, 0], RUN[:, 1] / 90))
    if n == "drag": k = np.array([drag_v(x) for x in np.arange(0, D, .02)]) / 340; e = np.interp(t, np.arange(0, D, .02), k); y = air(D, 120, 700, .5 * e ** 1.5) + air(D, 700, 4000, .22 * e ** 2.5)
    if n == "sankey": y = air(D, 60, 500, .55 * (.8 + .2 * np.sin(2 * np.pi * .7 * t)) * np.clip(t / 1.5, 0, 1)) + hits(D, [.7, 3.4, 5., 6.6], f0=50, d=.8) * .5
    if n == "wave":
        y = np.zeros(N); p = .0022; per = 1 / 108.333
        for k in range(12): g = np.clip((t - WAVE_T0(k)) / .4, 0, 1); d = ((t + k * per / 12) % per); d = np.minimum(d, per - d); y += g * np.exp(-(d / .00030) ** 2 / 2)
        y = lp(y - lp(y, 40), 2600, 1); y *= 1 - .45 * np.clip((t - WAVE_T0(8)) / 3, 0, 1)
    if n == "tone": k = np.ones(N); y = engine(k * 6000, 4) * np.clip((t - .8) / .3, 0, 1) * np.clip((5.2 - t) / .4, 0, 1) + lp(engine(k * 13000, 12), 3000) * .8 * np.clip((t - 5.4) / .3, 0, 1) * np.clip((11.2 - t) / .8, 0, 1)
    if n == "bores": y = .6 * hits(D, [2.2 + .09 * k for k in range(12)], f0=90, d=.25, bright=.15) + (t > 7) * (.8 * hits(D, [7 + ((.1 - k / 4) % 1) / 1.1 + j / 1.1 for k in range(4) for j in range(6)], f0=44, d=.6) + .5 * hits(D, [7 + j / 19.2 for j in range(110)], f0=78, d=.2, bright=.15))
    if n == "power": g = np.clip((t - 1.2) / 6.5, 0, 1); g = g * g * (3 - 2 * g); y = lp(engine(np.maximum(900, 13000 * g)), 2800) * (.35 + .65 * g) * np.clip((D - 3.5 - t) / 2.5, .12, 1)
    if n == "shake": q = np.radians(150 * t); y = 1.2 * np.sin(2 * np.pi * 46 * t) * np.maximum(0, np.cos(2 * q)) ** 2 + air(D, 60, 400, .5 * np.maximum(0, np.cos(2 * q)) ** 2)
    if n == "cost": y = hits(D, [.9 + 1.3 * k for k in range(4)] + [6.4, 8.], f0=[70, 66, 62, 58, 46, 46], d=.6) + air(D, 200, 1500, .10)
    if n == "lift": g = np.clip((t - 1) / 7, 0, 1); g = g * g * (3 - 2 * g); y = air(D, 90, 600, .6 * g ** 1.4) + air(D, 700, 3500, .2 * g ** 2) + hits(D, [5.4], f0=48, d=.9) * .5
    if n == "corner": g = np.clip((t - 1.4) / 7, 0, 1); g = g * g * (3 - 2 * g); y = air(D, 120, 900, .25 + .4 * g) + lp(engine(6500 + 5500 * g), 2200) * .35 * np.clip(t, 0, 1)
    if n == "brake": v = np.interp(np.maximum(0, t - 1.6), BR[0][:, 0], BR[0][:, 2]) / 200; v2 = np.interp(np.maximum(0, t - 1.6), BR[1][:, 0], BR[1][:, 2]) / 200; y = air(D, 120, 900, .5 * v2) + (t > 1.6) * air(D, 900, 2600, .25 * v ** .5 * (v > 0)) + hits(D, [1.6, 1.6 + BR[0][-1, 0], 1.6 + BR[1][-1, 0]], f0=50, d=.8) * .6
    if n in ("touch", "hyst", "window"): y = air(D, 70, 420, .45 * (.75 + .25 * np.sin(2 * np.pi * .8 * t))) + air(D, 900, 2400, .05 + .05 * np.sin(2 * np.pi * 2 * t) ** 8) + .55 * hits(D, dict(touch=[2., 4.6, 6.1], hyst=[2.4, 6.9], window=[3.4, 7.6])[n], f0=50, d=.8)
    if n == "window": y = y + air(D, 1200, 3200, .30 * np.array([1 - M.temp_grip(window_T(x)) for x in np.arange(0, D, .02)])[np.minimum((t / .02).astype(int), int(D / .02) - 1)] / .03)
    if n == "fling": g = np.clip((t - .8) / 5.6, 0, 1); g = g * g * (3 - 2 * g); q = 2 * np.pi * np.cumsum(M.TURNS * g) / SR; y = air(D, 90, 800, .5 * g ** 1.3) + lp(np.sin(q * 2) + .5 * np.sin(q * 5), 500) * .5 * g
    if n == "fill": b = np.clip((t - FILL_T0 - .5) / .5, 0, 1) * np.clip((FILL_T0 + 4.4 - t) / .5, 0, 1); y = air(D, 180, 900, b * (.35 + .25 * lp(rng.normal(0, 1, N), 9) * 30)) + .7 * hits(D, [FILL_T0, FILL_T0 + 4.3], f0=[58, 44], d=.8)
    if n == "perkm": y = lp(engine(9500 + 3300 * np.abs(((t * .42) % 1) * 2 - 1) ** 1.5), 1800) * .5 + .5 * hits(D, [5., 7.4], f0=50, d=.8)
    if n == "weight": v = np.interp(t - 2, _sp2[0][:, 0], _sp2[0][:, 1]) / 300; y = air(D, 120, 900, .45 * v) + lp(engine(lp(9800 + 3000 * ((np.maximum(0, t - 2) / 1.9) % 1) * (t < 6.9), 40)), 2600) * .6 * np.clip((8.2 - t) / 1.6, .15, 1) + .7 * hits(D, [2., 2 + _sp2[0][-1, 0], 2 + _sp2[1][-1, 0]], f0=50, d=.7)
    if n == "airmass": y = air(D, 120, 1100, .20 + .5 * np.clip((t - 4.2) / 2.2, 0, 1) * np.clip((9.5 - t) / 3, .4, 1)) + .7 * hits(D, [1., 2.6, 4.2, 5.8], f0=[66, 54, 44, 44], d=.8)
    if n == "rods": y = hits(D, [3., 4., 5., 6., 7.4], f0=[52, 46, 58, 50, 44], d=.8) * .8 + lp(np.sin(2 * np.pi * 73 * t) + .4 * np.sin(2 * np.pi * 110.3 * t), 300) * .18
    if n == "skin": y = air(D, 80, 700, .5 * np.maximum(0, np.cos(2 * np.pi * .42 * t)) ** 3) + .8 * hits(D, [k / .42 for k in range(6)], f0=46, d=.9)
    if n == "fatigue": y = lp(engine(np.full(N, 13000.)), 1700) * .5 * np.clip(t / .8, 0, 1) * np.clip((7 - t) / 2, .22, 1) + .7 * hits(D, [9.2], f0=42, d=1.)
    if n == "grow": g = np.clip((t - 1.4) / 4.6, 0, 1); y = air(D, 80, 900, .2 + .4 * g) + .5 * hits(D, [1.4, 2.3, 3.1, 3.7, 4.4, 5.], f0=[180, 210, 170, 230, 190, 46], d=.3, bright=.1)
    # scenes 13 to 18 stay quiet between events: a stop, a shift, a heartbeat, not a constant bed
    ev = lambda T_, **k: hits(D, T_, **k)
    if n == "disc": u = np.clip((t - 4.2) / 2.09, 0, 1); on = (t > 4.2) * (t < 6.29); y = air(D, 120, 900, .22 * np.clip(t / 2, 0, 1) * (1 - .9 * u)) + air(D, 1400, 3200, .35 * lp(on.astype(float), 12) * (1 - .5 * u)) + ev([4.2, 8.4], f0=[46, 44], d=.9)
    if n == "disc2": y = air(D, 1400, 3200, .30 * lp(((t > 1.6) * (t < 3.7)).astype(float), 12)) + ev([1.6, 4.], f0=46, d=.9) * .8 + air(D, 2500, 6000, .05 * np.clip((t - 4) / 2, 0, 1) * lp(rng.normal(0, 1, N), 14) * 25)
    if n == "pair": y = ev([1.4, 2.4, 4.2, 8.6], f0=[66, 44, 40, 48], d=.9)
    if n == "dogs": y = lp(np.sin(2 * np.pi * 64 * t + 2 * np.sin(2 * np.pi * 1.1 * t)), 300) * .10 + ev([5., 9.5, 11.6], f0=[90, 44, 50], d=.8)
    if n == "cut": y = lp(engine(np.where(t < 2.2, 13000., np.where(t < 6.2, 13000 - 1900 * np.clip((t - 2.2) / 3.4, 0, 1), 11090.))), 1500) * .30 * np.where((t > 2.2) & (t < 6.2), .25, 1) * np.clip((9 - t) / 3, 0, 1) + ev([2.2, 6.2], f0=[80, 46], d=.7)
    if n == "clutch":
        y = np.zeros(N)
        for k_ in range(4): q0 = 1.4 + 3.2 * k_; y += ev([q0 + 16 / 80.6, q0 + 16 / 80.6 + 1.], f0=[84, 48], d=.4) * (.8 if k_ < 2 else (.4 if k_ < 3 else 0))
        y += air(D, 120, 900, .10)
    if n == "helmet": g_ = np.abs(np.interp(t, np.arange(0, D, .02), [neck_g(z) for z in np.arange(0, D, .02)])) / 5.3; y = air(D, 90, 600, .45 * g_) + lp(engine(8000 + 3500 * g_), 900) * .22 * g_ + ev([4.7, 10.1], f0=44, d=.9) * .6
    if n == "blink": k_ = np.interp(t, np.arange(0, D, .01), [lids(z) for z in np.arange(0, D, .01)]); y = air(D, 120, 900, .22 * (1 - .92 * lp(k_, 20))) + ev([b for b in BL], f0=42, d=1.) * .8
    if n == "heart": y = ev([.4 + (.31 + j) * 60 / M.BPM - .4 % (60 / M.BPM) for j in range(40)], f0=50, d=.28, bright=.05) * np.interp(t, [0, 5, 8, D], [1, 1, .35, .35]) + .5 * ev([.4 + (.31 + j) * 60 / M.BPM - .4 % (60 / M.BPM) + .13 for j in range(40)], f0=62, d=.2, bright=.03) * np.interp(t, [0, 5, 8, D], [1, 1, .35, .35])
    if n == "pedal": y = ev([.4] + list(2 + 5 * (np.arange(1, 13) / 12) ** (1 / 1.6)), f0=[44, 72, 68, 70], d=.3, bright=.12) * .7 + ev([7.], f0=42, d=1.)
    if n == "lapd":
        tq = (t - LEAD) % LAPG["T"]; tk = np.r_[LAPG["t"], LAPG["T"]]; w_ = lambda k: np.interp(tq, tk, np.r_[LAPG[k], LAPG[k][:1]]); gi = LAPG["gear"][np.clip(np.searchsorted(LAPG["t"], tq, "right") - 1, 0, len(LAPG["t"]) - 1)]; v = w_("v"); rp = v / 3.6 / M.RW * 60 / 2 / np.pi * np.array(M.GEARS)[gi - 1]; ld = np.clip(.45 + w_("gx") * .5, .22, 1.); sh = np.r_[0, (np.diff(gi) != 0).astype(float)]; ct = np.clip(1 - .8 * np.convolve(sh, np.ones(int(.05 * SR)), "same"), .1, 1)
        y = lp(engine(lp(rp, 60)) * lp(ld * ct, 40), 2600) * .8 + air(D, 150, 2200, .16 * (v / 340) ** 2) + air(D, 1500, 3000, .10 * np.clip((np.abs(w_("gy")) - 3) / 2.5, 0, 1))
    if n == "second": y = ev([k_ * (2.6 - 14 / 24) + .35 for k_ in range(6)] + [k_ * (2.6 - 14 / 24) + 1.35 for k_ in range(6)], f0=[56] * 6 + [42] * 6, d=.7)
    if n == "sums": y = ev([1. + 1.1 * k_ for k_ in range(6)] + [8.6, 10.], f0=[60, 58, 56, 54, 52, 50, 44, 40], d=.8)
    if n == "end": y = ev([1.4], f0=40, d=1.6) + lp(sum(np.sin(2 * np.pi * f_ * t) / f_ for f_ in (55, 82.4, 110, 138.6, 164.8)) * 30, 900) * .5 * np.clip((t - 1.2) / 1.4, 0, 1) * np.clip((D - t) / 2.5, 0, 1) + air(D, 120, 700, .06)
    y = roomy(y); y = y / max(1e-6, np.percentile(np.abs(y), 99.7)) * .42 + hum * (.25 if n in QUIET else 1); y = np.tanh(y * 1.1) * .8; f = np.clip(np.minimum(t / .15, (D - t) / .35), 0, 1); y *= f; return np.stack([y, .96 * y + .04 * np.roll(y, 300)], 1)

RAW = dict(press=("press", 14), accel=("accel", 12), duo=("duo", 13), v12=("v12", 14), gear=("gear", 14), runup=(None, 12.8), drag=(None, 13), sankey=("142d8910", 13), wave=("511b75a7", 14), tone=("511b75a7", 12),
    bores=("7bfe3e21", 13), power=("7bfe3e21", 14), shake=("7bfe3e21", 13), cost=("7bfe3e21", 13), lift=(None, 13), corner=("2fe9e65f", 13), brake=(None, 10),
    touch=("tyre", 12.5), hyst=("tyre2", 12), window=("tyre3", 12.5), fling=(None, 11.5), fill=(None, 8.), perkm=(None, 11.5), weight=(None, 12), airmass=(None, 11.5),
    rods=("rods", 13), disc=("disc", 14.5), disc2=("disc2", 13), pair=("pair", 12.5), dogs=("dogs", 15), cut=(None, 13), clutch=(None, 12.5), helmet=("helmet", 14.5), blink=(None, 13), heart=(None, 13), pedal=("disc2", 11), lapd=("lap", 85.5), second=(None, 12.6), sums=(None, 13.5), skin=(None, 12), fatigue=(None, 12), grow=(None, 11.5))
def base(raw, n, D, idx=None):
    src = RAW[n][0]; N = round(D * FPS); idx = range(N) if idx is None else idx
    if n in PLATE:
        b, segs, sh = PLATE[n]; p = Play(segs, (W, H), 14); m = np.ones((H // 8, W // 8), np.float32)
        for x0, y0, x1, y1, a in sh: q = np.zeros_like(m); cv2.rectangle(q, (x0 // 8, y0 // 8), (x1 // 8, y1 // 8), 1., -1); m *= 1 - a * cv2.GaussianBlur(q, (0, 0), 8)
        m = cv2.resize(m, (W, H))[..., None]
        for i in idx: k = E(i / FPS, .1, .8); yield p.frame(i) * (1 - k + k * b * m)
        return
    if n == "runup": yield from (road(max(0, i / FPS - .8), None) for i in idx); return
    if n in ("drag", "lift", "brake", "weight", "clutch", "blink"):
        f = {"clutch": lambda t: 290, "blink": lambda t: 340, "drag": drag_v, "lift": lambda t: 340 * E(t, 1., 7.), "weight": weight_v, "brake": lambda t: BR[0][min(len(BR[0]) - 1, int(max(0, t - 1.6) * 240)), 2]}[n]; v = np.array([f(i / FPS) / 3.6 for i in range(N)]); q = np.cumsum(v) / FPS; yield from (road(0, (v[i], q[i])) for i in idx); return
    c = cv2.VideoCapture(f"{raw}/{src}.mp4")
    for i in range(max(idx) + 1):
        ok, f = c.read()
        if not ok: return
        if i in idx: yield 255 * (f / 255.) ** (.78 if n in ('press', 'accel', 'duo', 'gear', 'rods') else (1. if n in ('disc', 'disc2', 'pair', 'dogs', 'helmet', 'lapd') else (1.5 if n == 'pedal' else .9)))      # opens up the shadows of the dark steel
def comp(n, f, t, D):
    h = Hud(f, min(1, E(D - t, 0, .5))); globals()[n](h, t, D); inset(h, n, t); r = np.random.default_rng(int(t * 24) % 97); g = r.normal(0, 1.3, (H // 2, W // 2, 1)).astype(np.float32); o = h.out().astype(np.float32) + cv2.resize(g, (W, H))[..., None]; return np.clip(o, 0, 255).astype(np.uint8)
if __name__ == "__main__":
    raw, n = sys.argv[1:3]; D = RAW[n][1]; at = [float(x) for x in sys.argv[3:]]
    if at:
        for x, f in zip(at, base(raw, n, D, [int(x * FPS) for x in at])): cv2.imwrite(f"{raw}/still_{n}_{x:g}.png", comp(n, f, x, D))
        sys.exit()
    import wave as wv
    y = (sound(n, D) * 32000).astype(np.int16)
    with wv.open(f"{HERE}/src1080/CG_{n}.wav", "wb") as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(y.tobytes())
    p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "1920x1080", "-r", "24", "-i", "-", "-c:v", "libx264", "-preset", "fast", "-crf", "12", "-pix_fmt", "yuv420p", "-vf", "scale=out_color_matrix=bt709", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", f"{HERE}/src1080/CG_{n}.mp4"], stdin=subprocess.PIPE)
    for i, f in enumerate(base(raw, n, D)): p.stdin.write(comp(n, f, i / FPS, D).tobytes())
    p.stdin.close(); p.wait(); print(n, "done", flush=True)
