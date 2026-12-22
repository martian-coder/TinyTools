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
        if glow: cv2.circle(s.g, (int(x / 4), int(y / 4)), max(1, int(r / 3)), [float(v) * a * s.a * glow for v in c[::-1]], -1)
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
    h.axes(x0, y0, x1, y1, "one turn of the crank", "force on the piston, g", a, 0); h.line([(x0, Y(0)), (x1, Y(0))], WH, 1, .35 * a); h.text(x0 - 14, Y(0) - 15, "0", GR, 22, REG, a, "r"); d = np.arange(0, 360.1, 1.); g = -M.piston(d)[1] / 9.80665; now = th % 360; curve(h, d, g, X, Y, now, OR, 5, a)
    h.text(x1, y0 - 44, num(abs(np.interp(now, d, g)) // 50 * 50) + " g", WH, 34, BOLD, a, "r"); h.text(X(180), Y(0) - 42, "the bottom: stop and turn", GR, 23, REG, a, "m")
    x = 130; h.head(x, 610, "STOP, TURN, GO: 433 TIMES A SECOND", E(t, 1.6)); h.text(x, 652, "g-force  =  crank radius  \u00d7  spin\u00b2  \u00d7  rod factor", WH, 34, REG, E(t, 2.4)); h.text(x, 704, "25.1 mm  \u00d7  1,361\u00b2  \u00d7  1.23", WH, 34, REG, E(t, 4.))
    h.text(x, 752, num(5800 * E(t, 5., 1.2)) + " g", WH, 92, BOLD, E(t, 4.9)); h.text(x + 370, 776, "a 300 gram piston", GOLD, 34, SEMI, E(t, 6.6)); h.text(x + 370, 818, "pulls like 1.7 tonnes", GOLD, 34, SEMI, E(t, 6.6)); h.text(x, 890, "a fighter pilot pulls about 9", WH, 34, REG, E(t, 8.4)); h.note("shown 600 times slower than real")
def duo(h, t, D):
    for x, n, sub, c, v in ((764, "ORDINARY CAR", "2.0 litre, four cylinders", WH, ("6,000", num(M.ROAD["mean"], 1), num(round(M.ROAD["g"], -1)), num(M.ROAD["hp"] / M.ROAD["litres"]))), (1562, "THIS V12", "3.5 litre, twelve cylinders", GOLD, ("13,000", "21.8", "5,800", "234"))):
        a = E(t, .6); h.line([(x - 26, 200), (x - 26, 200 + 640 * a)], RED if c is GOLD else GR, 3, .9 * a); h.text(x, 190, n, c, 36, BOLD, a); h.text(x, 236, sub, GR, 26, REG, a)
        for i, (k, u) in enumerate((("revs a minute", ""), ("piston speed", " m/s"), ("force on the piston", " g"), ("power from each litre", " hp"))):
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
    x0, x1 = 210, 1790; X = lambda a: x0 + (x1 - x0) * a / 2; q = np.linspace(0, 2, 1400); sh = lambda d: np.exp(-(d / .034) ** 2 / 2); lvl = [E(t, WAVE_T0(k), .5) for k in range(12)]; a = E(t, .4)
    for k in range(12):
        y = 236 + k * 29; h.line([(x0, y), (x1, y)], WH, 1, .10 * a); b = lvl[k] * sh(q - (k + .5) / 6); m = b > .004; h.text(x0 - 22, y - 16, str(k + 1), WH if lvl[k] > .5 else GR, 21, SEMI, a, "r")
        if m.sum() > 2: h.line(np.c_[X(q[m]), y - 46 * b[m]], OR if k % 2 else CY, 4, lvl[k], .5)
    s = sum(lvl[k % 12] * sh(q - (k + .5) / 6) for k in range(-2, 14)); full = E(t, WAVE_T0(12), .5); h.line(np.c_[X(q), 800 - 130 * (s - .42 * full)], WH, 5, a, .45)
    h.text(x0, 140, "EACH CYLINDER IN TURN: TWO TURNS OF THE CRANK, 9 THOUSANDTHS OF A SECOND", GOLD, 25, SEMI, a, tr=2); h.text(x0, 612, "WHAT YOU HEAR", GOLD, 25, SEMI, a, tr=2); n = sum(v > .5 for v in lvl); h.text(x1, 606, f"{round(108.33 * n):,} pulses a second", WH, 34, BOLD, E(t, 1.6), "r")
    h.head(112, 916, "TWELVE PULSES BECOME ONE NOTE", E(t, 9.4)); h.text(112, 954, "13,000  \u00f7  60  \u00d7  6 fires a turn  =  1,300 Hz,  close to a high E", WH, 38, REG, E(t, 10.))
def tone(h, t, D):
    for y, f, n, sub, c, t0, t1 in ((330, 200, "ORDINARY FOUR-CYLINDER", "6,000 rpm: 200 pulses a second", WH, .8, 5.2), (650, 1300, "THIS V12", "13,000 rpm: 1,300 pulses a second", GOLD, 5.4, 11.)):
        a = E(t, t0 if t0 > 1 else .3); on = E(t, t0, .3) * (1 - E(t, t1, .4)); x = np.linspace(210, 1790, 1800); u = (x - 210) / 1580 * .02 + t * .004; h.text(210, y - 170, n, c, 36, BOLD, a); h.text(210, y - 124, sub, GR, 28, REG, a)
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
    h.text(x0, 176, "force shaking the whole engine up and down", GR, 26, REG, E(t, .5)); h.head(112, 880, "TWELVE CANCEL OUT TO ZERO", E(t, 6.)); h.text(112, 918, "a big four shakes itself with 2.7 tonnes, 300 times a second. The V12 stands still", WH, 38, REG, E(t, 6.6))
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
    h.text(120, 230, num(k) + " km/h", WH, 84, BOLD, a); h.text(120, 340, num(float(M.DOWN(k)) / 9.80665) + " kg", CY, 84, BOLD, a); h.text(120, 450, "of air on its back", GR, 32, REG, a); h.text(120, 570, "above 206 km/h", GOLD, 40, SEMI, E(t, 6.4)); h.text(120, 622, "it could drive on the ceiling", GOLD, 40, SEMI, E(t, 6.4)); h.head(112, 880, "WINGS THAT PUSH DOWN", a); h.text(112, 918, "\u00bd  \u00d7  air density  \u00d7  3 m\u00b2 of wing and floor  \u00d7  speed\u00b2", WH, 38, REG, E(t, 1.4))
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
    y = roomy(y); y = y / max(1e-6, np.percentile(np.abs(y), 99.7)) * .42 + hum; y = np.tanh(y * 1.1) * .8; f = np.clip(np.minimum(t / .15, (D - t) / .35), 0, 1); y *= f; return np.stack([y, .96 * y + .04 * np.roll(y, 300)], 1)

RAW = dict(press=("press", 14), accel=("accel", 12), duo=("duo", 13), v12=("v12", 14), gear=("gear", 14), runup=(None, 12.8), drag=(None, 13), sankey=("142d8910", 13), wave=("511b75a7", 14), tone=("511b75a7", 12),
    bores=("7bfe3e21", 13), power=("7bfe3e21", 14), shake=("7bfe3e21", 13), cost=("7bfe3e21", 13), lift=(None, 13), corner=("2fe9e65f", 13), brake=(None, 10))
def base(raw, n, D, idx=None):
    src = RAW[n][0]; N = round(D * FPS); idx = range(N) if idx is None else idx
    if n == "runup": yield from (road(max(0, i / FPS - .8), None) for i in idx); return
    if n in ("drag", "lift", "brake"):
        f = {"drag": drag_v, "lift": lambda t: 340 * E(t, 1., 7.), "brake": lambda t: BR[0][min(len(BR[0]) - 1, int(max(0, t - 1.6) * 240)), 2]}[n]; v = np.array([f(i / FPS) / 3.6 for i in range(N)]); q = np.cumsum(v) / FPS; yield from (road(0, (v[i], q[i])) for i in idx); return
    if len(src) == 8 and src[0].isdigit():   # the owner's clip, far out of focus behind the figures
        c = cv2.VideoCapture(glob.glob(f"{UP}/{src}*")[0]); a, b = {"sankey": (34.5, 39.5), "wave": (32.6, 40.), "tone": (36, 40.8), "corner": (5.6, 9.8)}.get(n, (15.8, 19.8)); c.set(1, int(a * 24)); fr = []
        for _ in range(int((b - a) * 24) + 2):
            ok, f = c.read()
            if ok: fr.append(cv2.GaussianBlur(cv2.resize(f, (320, 180), interpolation=cv2.INTER_AREA), (0, 0), 4).astype(np.float32))
        for i in idx: p = (len(fr) - 1.01) * i / N; k = int(p); yield cv2.resize(fr[k] * (1 - p + k) + fr[k + 1] * (p - k), (W, H), interpolation=cv2.INTER_CUBIC) * (.55 if src == "7bfe3e21" else .30)
        return
    c = cv2.VideoCapture(f"{raw}/{src}.mp4")
    for i in range(max(idx) + 1):
        ok, f = c.read()
        if not ok: return
        if i in idx: yield f
def comp(n, f, t, D):
    h = Hud(f, min(1, E(D - t, 0, .5))); globals()[n](h, t, D); r = np.random.default_rng(int(t * 24) % 97); g = r.normal(0, 1.3, (H // 2, W // 2, 1)).astype(np.float32); o = h.out().astype(np.float32) + cv2.resize(g, (W, H))[..., None]; return np.clip(o, 0, 255).astype(np.uint8)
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
