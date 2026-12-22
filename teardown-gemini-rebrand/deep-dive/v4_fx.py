import os
"""BYTEFLARE deep dive v4: documentary-style overlays and clean-up helpers.

- soft_caption: quiet lower third (thin red rule, light type, soft shadow); fades and rises in, never a solid box
- chapter_layer: small chapter title laid over moving footage (no freeze frame, no slam)
- Explainer: the shot keeps playing slowly behind a dimmed frame, the part is spotlit with a glow outline,
  and a side panel shows a live zoomed cut-out of it with its name and the maths, line by line
- fixes: tracked clean-up of real-brand marks (yellow badges recoloured to the paint around them,
  tyre sidewall lettering melted into the rubber, garbled text softened as depth of field)
"""
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

W, H = 1920, 1080
FD = os.environ.get("BF_FD", "/usr/share/fonts/opentype/inter/")
MONO = os.environ.get("BF_MONO", "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-")
if not os.path.isdir(FD):   # no system fonts (Windows): the copies in the repo
    _here = os.path.dirname(os.path.abspath(__file__))
    FD, MONO = _here + "/assets/fonts/inter/", _here + "/assets/fonts/jbm/JetBrainsMono-"
RED = (227, 23, 44); WH = (242, 242, 242); GOLD = (217, 164, 65); GREY = (178, 180, 184)
_fc = {}
def font(n, s):
    k = (n, s)
    if k not in _fc:
        _fc[k] = ImageFont.truetype((MONO + n[5:] + ".ttf") if n.startswith("mono:") else FD + n, s)
    return _fc[k]
def ease(x): x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)
def tw(d, t, f, sp): return sum(d.textlength(c, font=f) + sp for c in t) - sp if t else 0
def track(d, xy, t, f, fill, sp):
    x, y = xy
    for c in t: d.text((x, y), c, font=f, fill=fill); x += d.textlength(c, font=f) + sp

def blend(frame, layer, a=1.0):
    if a <= 0: return
    al = layer[:, :, 3:4].astype(np.float32) * (a / 255.0)
    ys, xs = np.nonzero(layer[:, :, 3])
    if len(ys) == 0: return
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    f = frame[y0:y1, x0:x1].astype(np.float32); l = layer[y0:y1, x0:x1]
    al = al[y0:y1, x0:x1]
    frame[y0:y1, x0:x1] = (f * (1 - al) + l[:, :, 2::-1].astype(np.float32) * al).astype(np.uint8)

def shadowed(L, blur=6, strength=0.75):
    """add a soft drop shadow under everything drawn on an RGBA layer (keeps type readable without a box)"""
    a = L[:, :, 3].astype(np.float32)
    sh = cv2.GaussianBlur(a, (0, 0), blur) * strength
    sh = np.roll(np.roll(sh, 2, 0), 2, 1)
    out = np.zeros_like(L)
    out[:, :, 3] = np.clip(sh, 0, 255).astype(np.uint8)
    af = a[:, :, None] / 255.0
    out[:, :, :3] = (L[:, :, :3] * af).astype(np.uint8)
    out[:, :, 3] = np.maximum(out[:, :, 3], L[:, :, 3])
    return out

# ---------------------------------------------------------------- captions
def soft_caption(title, sub, x=112, rule=1.0):
    L = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
    ft, fs = font("Inter-SemiBold.otf", 30), font("Inter-Regular.otf", 23)
    y = 902
    d.rectangle([x, y - 16, x + int(46 * rule), y - 14], fill=RED + (255,))
    track(d, (x, y), title, ft, WH + (255,), 3)
    if sub: d.text((x, y + 44), sub, font=fs, fill=GREY + (255,))
    return shadowed(np.array(L))

def bottom_vignette():
    """faint dark gradient at the bottom left, only while a caption is up"""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    v = np.clip((yy - 700) / 380, 0, 1) ** 1.6 * np.clip(1 - xx / 1300, 0, 1) ** 1.2 * 120
    L = np.zeros((H, W, 4), np.uint8); L[:, :, 3] = v.astype(np.uint8)
    return L
VIG = None

def caption_alpha(ts, c0, c1, t_item, T_item, guard=1.1):
    """caption on screen only well inside the shot: never during the dissolves at either end"""
    a = ease((ts - c0) / 0.8) * ease((c1 - ts) / 0.6)
    a *= ease((t_item - guard) / 0.5) * ease((T_item - guard - t_item) / 0.5)
    return a

def maths_caption(title, sub, x, rule=1.0, y=890):
    """a working line you can actually read: gold name, the sum large and white under it"""
    L = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
    d.rectangle([x, y, x + int(48 * rule), y + 2], fill=RED + (255,))
    track(d, (x, y + 18), title, font("Inter-SemiBold.otf", 26), GOLD + (255,), 4)
    for k, ln in enumerate(sub.split("\n")): d.text((x, y + 60 + 52 * k), ln, font=font("Inter-Medium.otf", 40), fill=WH + (255,))
    return shadowed(np.array(L), blur=9, strength=0.9)

def draw_caption(fr, title, sub, a, cache, x=112, big=False, at=None):
    global VIG
    if a <= 0: return
    if VIG is None: VIG = bottom_vignette()
    if at: x = at[0]          # placed elsewhere in the picture: no darkening along the bottom
    else: blend(fr, VIG, a)
    q = round(a * 20) / 20   # 21 fade levels per caption (unbounded keys ran the render out of memory)
    key = (title, sub, x, big, at, q if q < 1 else 1.0)
    if key not in cache:
        L = (maths_caption if big else soft_caption)(title, sub, x, rule=ease(a * 1.4), **(dict(y=at[1]) if at else {}))
        if q < 1: L = np.roll(L, int(14 * (1 - a)), axis=0)
        cache[key] = L
    blend(fr, cache[key], a)

# ---------------------------------------------------------------- chapter titles over moving footage
def chapter_layer(num, kicker, title, y=300, x=120):
    L = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
    fk, fn, ft = font("Inter-SemiBold.otf", 22), font("Inter-Light.otf", 30), font("Inter-Bold.otf", 70)
    track(d, (x, y), f"{num}", fn, RED + (255,), 2)
    track(d, (x + 56, y + 6), kicker, fk, GOLD + (255,), 6)
    track(d, (x - 3, y + 44), title, ft, WH + (255,), 1)
    d.rectangle([x, y + 136, x + min(360, int(d.textlength(title, font=ft))), y + 137], fill=RED + (230,))
    return shadowed(np.array(L), blur=9, strength=0.85)

def left_vignette():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    v = np.clip(1 - xx / 1150, 0, 1) ** 1.5 * np.clip(1 - np.abs(yy - 390) / 470, 0, 1) ** 0.7 * 150
    L = np.zeros((H, W, 4), np.uint8); L[:, :, 3] = v.astype(np.uint8)
    return L
LVIG = None
def draw_chapter(fr, layer, t, t0=1.0, hold=4.2):
    global LVIG
    a = ease((t - t0) / 1.1) * ease((t0 + hold - t) / 1.1)
    if a <= 0: return
    if LVIG is None: LVIG = left_vignette()
    blend(fr, LVIG, a); blend(fr, layer, a)

# ---------------------------------------------------------------- explainer panels
def lerp_box(b0, b1, u):
    u = min(1.0, max(0.0, u)); return [b0[i] + (b1[i] - b0[i]) * u for i in range(4)]

class Explainer:
    """fr: current background frame (already decoded, slow); box: part's box in this frame"""
    PW, PH = 660, 760
    def __init__(self, title, lines, kicker="HOW IT WORKS", side=None, box=None, pw=None):
        self.title, self.lines, self.kicker = title, lines, kicker
        if pw: self.PW = pw   # a narrower panel where the part fills the middle of the frame
        cx = (box[0] + box[2]) / 2 if box else W / 2
        self.side = side or ("left" if cx > W / 2 else "right")
        m = 70 if self.PW >= 660 else 40
        self.px = m if self.side == "left" else W - self.PW - m
        self.py = 150
        self._text = {}

    def text_layer(self, nshow, frac):
        key = (nshow, round(frac, 1))
        if key in self._text: return self._text[key]
        L = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
        x, y = self.px + 34, self.py + 34 + 372
        track(d, (x, y), self.kicker, font("Inter-SemiBold.otf", 19), GOLD + (255,), 5)
        d.text((x - 2, y + 30), self.title, font=font("Inter-Bold.otf", 40), fill=WH + (255,))
        d.rectangle([x, y + 88, x + 64, y + 90], fill=RED + (255,))
        yy = y + 112
        for i, ln in enumerate(self.lines[:nshow + 1]):
            a = 255 if i < nshow else int(255 * frac)
            mono = any(ch in ln for ch in "=×÷≈/") and len(ln) < 44
            f = font("mono:Regular", 24) if mono else font("Inter-Regular.otf", 25)
            col = (WH if mono else GREY) + (a,)
            d.text((x, yy), ln, font=f, fill=col); yy += 44
        arr = np.array(L); self._text[key] = arr
        return arr

    def render(self, fr, box, t, T):
        a_in = ease(t / 1.0) * ease((T - t) / 1.2)          # spotlight
        a_pn = ease((t - 0.6) / 0.9) * ease((T - 0.2 - t) / 1.0)  # panel
        x0, y0, x1, y1 = [int(round(v)) for v in box]
        pad = 18; x0, y0, x1, y1 = max(0, x0 - pad), max(0, y0 - pad), min(W, x1 + pad), min(H, y1 + pad)
        live = fr.copy()
        # dim and cool the frame except the part
        dim = (fr.astype(np.float32) * 0.42)
        g = dim.mean(axis=2, keepdims=True); dim = dim * 0.75 + g * 0.25
        m = np.zeros((H, W), np.float32); cv2.rectangle(m, (x0 - 14, y0 - 14), (x1 + 14, y1 + 14), 1.0, -1)
        m = cv2.GaussianBlur(m, (0, 0), 16); m = np.clip(m / max(1e-3, m.max()) * 1.35, 0, 1)
        k = (1 - m)[:, :, None] * a_in
        out = fr.astype(np.float32) * (1 - k) + dim * k
        # glow outline, gently pulsing
        pulse = 0.75 + 0.25 * np.sin(t * 2 * np.pi / 2.4)
        ol = np.zeros((H, W), np.float32)
        cv2.rectangle(ol, (x0, y0), (x1, y1), 1.0, 2, cv2.LINE_AA)
        glow = cv2.GaussianBlur(ol, (0, 0), 9) * 3.0 + ol
        glow = np.clip(glow, 0, 1)[:, :, None] * a_in * pulse
        col = np.array([60, 70, 240], np.float32)  # warm red-orange in BGR
        out = out * (1 - glow * 0.6) + col * glow * 0.6 + glow * 60
        fr[:] = np.clip(out, 0, 255).astype(np.uint8)
        if a_pn <= 0: return
        # panel
        px, py, PW, PH = self.px, self.py, self.PW, self.PH
        sl = int((1 - a_pn) * (40 if self.side == "right" else -40))
        px += sl
        reg = fr[py:py + PH, px:px + PW].astype(np.float32)
        reg = cv2.GaussianBlur(reg, (0, 0), 14) * 0.35 + 8
        fr[py:py + PH, px:px + PW] = (fr[py:py + PH, px:px + PW] * (1 - a_pn) + reg * a_pn).astype(np.uint8)
        cv2.rectangle(fr, (px, py), (px + PW, py + PH), tuple(int(c * a_pn) for c in (90, 90, 90)), 1, cv2.LINE_AA)
        # live cut-out of the part, scaled to fit the top of the panel
        cw, ch = PW - 68, 330
        crop = live[y0:y1, x0:x1]
        if crop.size:
            s = min(cw / crop.shape[1], ch / crop.shape[0])
            zw, zh = max(1, int(crop.shape[1] * s)), max(1, int(crop.shape[0] * s))
            z = cv2.resize(crop, (zw, zh), interpolation=cv2.INTER_LANCZOS4)
            z = cv2.addWeighted(z, 1.25, cv2.GaussianBlur(z, (0, 0), 2), -0.25, 0)
            zx, zy = px + 34 + (cw - zw) // 2, py + 34 + (ch - zh) // 2
            sub = fr[zy:zy + zh, zx:zx + zw]
            sub[:] = (sub * (1 - a_pn) + z * a_pn).astype(np.uint8)
            cv2.rectangle(fr, (zx - 1, zy - 1), (zx + zw, zy + zh), tuple(int(c * a_pn) for c in (44, 23, 227)), 2, cv2.LINE_AA)
            # leader line from the panel to the part
            ax = px + PW if self.side == "left" else px
            ay = zy + zh // 2
            bx = x0 if self.side == "left" else x1
            by = (y0 + y1) // 2
            ov = fr.copy(); cv2.line(ov, (ax, ay), (int(bx), int(by)), (235, 235, 235), 1, cv2.LINE_AA)
            cv2.circle(ov, (int(bx), int(by)), 5, (44, 23, 227), -1, cv2.LINE_AA)
            fr[:] = cv2.addWeighted(ov, 0.8 * a_pn, fr, 1 - 0.8 * a_pn, 0)
        # text, line by line
        t0l = min(1.8, 0.25 * T)   # short explainers (over footage at real speed) bring their lines in sooner
        tl = t - t0l
        if tl > 0:
            step = min(1.6, max(0.5, (0.55 * T - t0l) / max(1, len(self.lines) - 1)))
            nshow = min(len(self.lines) - 1, int(tl / step))
            frac = min(1.0, (tl - nshow * step) / 0.6)
            if nshow >= len(self.lines) - 1: frac = 1.0
            L = self.text_layer(nshow, frac)
            blend(fr, L, a_pn)
        else:   # title block only, as soon as the panel is in
            blend(fr, self.text_layer(0, 0.0), a_pn)

# ---------------------------------------------------------------- tracked clean-up
def recolour_yellow(fr, box, to="red"):
    """turn yellow badge pixels inside box into the paint around them (red bodywork or black carbon). No blur."""
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x1 <= x0 or y1 <= y0: return fr
    win = fr[y0:y1, x0:x1]
    hsv = cv2.cvtColor(win, cv2.COLOR_BGR2HSV)
    yel = ((hsv[:, :, 0] >= 9) & (hsv[:, :, 0] <= 40) & (hsv[:, :, 1] > 45) & (hsv[:, :, 2] > 55)).astype(np.float32)
    # also the dark emblem drawn inside the shield (horse) when it sits within yellow
    yd = cv2.dilate(yel, np.ones((7, 7), np.uint8))
    inner = ((yd > 0) & (cv2.erode(yd, np.ones((15, 15), np.uint8)) > 0)).astype(np.float32)
    m = np.clip(cv2.GaussianBlur(np.maximum(yel, inner), (0, 0), 1.3) * 1.2, 0, 1)
    if to == "red":
        rep = hsv.copy(); rep[:, :, 0] = 177; rep[:, :, 1] = np.maximum(hsv[:, :, 1], 175)
        rep[:, :, 2] = np.clip(cv2.medianBlur(hsv[:, :, 2], 9) * 0.85, 0, 255).astype(np.uint8)
        rb = cv2.cvtColor(rep, cv2.COLOR_HSV2BGR).astype(np.float32)
    else:   # black carbon: take the surrounding non-yellow colour
        bg = win.copy(); bg[yel > 0] = 0
        cnt = cv2.blur((yel == 0).astype(np.float32), (31, 31)) + 1e-3
        rb = cv2.blur(bg.astype(np.float32), (31, 31)) / cnt[:, :, None]
    win[:] = np.clip(win * (1 - m[:, :, None]) + rb * m[:, :, None], 0, 255).astype(np.uint8)
    return fr

def melt_sidewall(fr, box):
    """thin light lettering on dark tyre rubber: grey opening removes strokes narrower than the kernel,
    only where the result is darker and the pixel is unsaturated (so red bodywork is never touched)"""
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x1 <= x0 or y1 <= y0: return fr
    win = fr[y0:y1, x0:x1]
    op = cv2.morphologyEx(win, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    op = cv2.GaussianBlur(op, (0, 0), 1.2)
    sat = cv2.cvtColor(win, cv2.COLOR_BGR2HSV)[:, :, 1].astype(np.float32)
    satl = cv2.blur(sat, (25, 25))
    k = np.clip((60 - satl) / 25, 0, 1)                # skip red/coloured areas
    # feather the box edge so nothing reads as a patch
    hh, ww = win.shape[:2]
    fy = np.minimum(np.arange(hh), np.arange(hh)[::-1])[:, None]; fx = np.minimum(np.arange(ww), np.arange(ww)[::-1])[None, :]
    k *= np.clip(np.minimum(fx, fy) / 14.0, 0, 1)
    k = k[:, :, None]
    win[:] = np.clip(win * (1 - k) + np.minimum(win, op) * k, 0, 255).astype(np.uint8)
    return fr

def soften(fr, box, sigma=6):
    """garbled AI lettering: a soft focus fall-off on just that area"""
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    P = 30; X0, Y0, X1, Y1 = max(0, x0 - P), max(0, y0 - P), min(W, x1 + P), min(H, y1 + P)
    if X1 <= X0 or Y1 <= Y0: return fr
    win = fr[Y0:Y1, X0:X1]
    m = np.zeros(win.shape[:2], np.float32); cv2.rectangle(m, (x0 - X0, y0 - Y0), (x1 - X0, y1 - Y0), 1.0, -1)
    m = cv2.GaussianBlur(m, (0, 0), 10)[:, :, None]
    bl = cv2.GaussianBlur(win, (0, 0), sigma)
    win[:] = (win * (1 - m) + bl * m).astype(np.uint8)
    return fr

def track_box(keys, ts):
    """keys: [(t, [x0,y0,x1,y1]), ...] sorted by t -> interpolated box at ts (clamped)"""
    if ts <= keys[0][0]: return keys[0][1]
    for (ta, ba), (tb, bb) in zip(keys, keys[1:]):
        if ta <= ts <= tb: return lerp_box(ba, bb, (ts - ta) / max(1e-6, tb - ta))
    return keys[-1][1]

# ---------------------------------------------------------------- shield + sponsor text -> BYTEFLARE decal
def find_shield(fr, zone=None, amin=60, smin=110, vmin=90):
    """largest saturated-yellow blob (the badge) -> [x0,y0,x1,y1] or None"""
    z = zone or [0, 0, W, H]
    x0, y0, x1, y1 = [int(v) for v in z]
    hsv = cv2.cvtColor(fr[y0:y1, x0:x1], cv2.COLOR_BGR2HSV)
    m = ((hsv[:, :, 0] >= 16) & (hsv[:, :, 0] <= 36) & (hsv[:, :, 1] > smin) & (hsv[:, :, 2] > vmin)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17)))   # bridge the horse
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    best = None
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if a < amin or w > 400 or h > 400: continue
        fill = a / float(w * h)
        if fill < 0.35 or not (0.45 < w / float(h) < 1.6): continue
        if best is None or a > best[4]: best = (x, y, w, h, a)
    if best is None: return None
    x, y, w, h, _ = best
    return [x0 + x, y0 + y, x0 + x + w, y0 + y + h]

def decal_layer(w, h, text="BYTEFLARE"):
    w, h = max(8, int(w)), max(6, int(h))
    f = None
    for s in range(int(h * 1.4), 6, -1):
        f = font("Inter-ExtraBold.otf", s)
        L = Image.new("L", (1, 1)); d = ImageDraw.Draw(L)
        if tw(d, text, f, s * 0.12) <= w * 0.96: break
    L = Image.new("L", (w, h), 0); d = ImageDraw.Draw(L)
    sp = f.size * 0.12; t_w = tw(d, text, f, sp)
    bb = d.textbbox((0, 0), "B", font=f)
    track(d, ((w - t_w) / 2, (h - (bb[3] - bb[1])) / 2 - bb[1]), text, f, 255, sp)
    return np.array(L).astype(np.float32) / 255.0

class ShieldToDecal:
    """per source, sequential frames: find the yellow badge, paint out badge + the sponsor text to its left,
    and lay a BYTEFLARE decal in that place, shaded by the bodywork's own light. The box is smoothed over time."""
    def __init__(self, text_left=3.3, smin=110, vmin=90):
        self.box = None; self.text_left = text_left; self.miss = 0; self.sv = (smin, vmin)
    def __call__(self, fr, zone=None, on="red"):
        b = find_shield(fr, zone, smin=self.sv[0], vmin=self.sv[1])
        if b is None:
            self.miss += 1
            if self.box is None or self.miss > 6: self.box = None; return fr
            b = self.box
        else:
            self.miss = 0
            if self.box is not None and b[0] > 4 and self.box[0] > 4: b = [0.6 * p + 0.4 * c for p, c in zip(self.box, b)]   # no lag while it slides in from the edge
        self.box = b
        return self.paint(fr, b, on)

    def paint(self, fr, b, on="red", decal_alpha=1.0, fit=False):
        sx0, sy0, sx1, sy1 = b; sw, sh = sx1 - sx0, sy1 - sy0
        rx0, ry0 = int(max(0, sx0 - self.text_left * sw)), int(max(0, sy0 - 0.32 * sh))
        rx1, ry1 = int(min(W, sx1 + 0.12 * sw)), int(min(H, sy1 + 0.12 * sh))
        if rx1 - rx0 < 10 or ry1 - ry0 < 6: return fr
        P = 12; X0, Y0, X1, Y1 = max(0, rx0 - P), max(0, ry0 - P), min(W, rx1 + P), min(H, ry1 + P)
        win = fr[Y0:Y1, X0:X1]
        m = np.zeros(win.shape[:2], np.uint8); cv2.rectangle(m, (rx0 - X0, ry0 - Y0), (rx1 - X0, ry1 - Y0), 255, -1)
        hsv_w = cv2.cvtColor(win, cv2.COLOR_BGR2HSV)
        occl = ((hsv_w[:, :, 2] < 60) & (hsv_w[:, :, 1] < 90)).astype(np.uint8) if on == "red" else np.zeros(win.shape[:2], np.uint8)
        occl = cv2.morphologyEx(occl, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        m[occl > 0] = 0
        base = cv2.inpaint(win, m, 9, cv2.INPAINT_TELEA)
        base = cv2.GaussianBlur(base, (0, 0), 2.0)
        if fit and on == "red":   # fill drawn from the red paint only: grey rods and dark gaps beside the decal are no source
            hw = hsv_w
            notpaint = ~((((hw[:, :, 0] <= 10) | (hw[:, :, 0] >= 165)) & (hw[:, :, 1] > 90) & (hw[:, :, 2] > 40)))
            src_mask = np.maximum(m, (cv2.dilate(notpaint.astype(np.uint8), np.ones((5, 5), np.uint8)) * 255))
            if (src_mask == 0).sum() > 200:
                base = cv2.GaussianBlur(cv2.inpaint(win, src_mask.astype(np.uint8), 15, cv2.INPAINT_TELEA), (0, 0), 3.0)
        mk = cv2.GaussianBlur(m.astype(np.float32) / 255, (0, 0), 3)[:, :, None]
        out = win.astype(np.float32) * (1 - mk) + base.astype(np.float32) * mk
        if decal_alpha <= 0:   # paint-out only
            win[:] = np.clip(out, 0, 255).astype(np.uint8); return fr
        # decal: white BYTEFLARE, height ~ 0.5 of the badge, shaded by the paint's brightness
        dh = int((ry1 - ry0) * 0.55); dw = int(rx1 - rx0)
        D = decal_layer(dw, dh)
        dy = ry0 - Y0 + ((ry1 - ry0) - dh) // 2; dx = rx0 - X0
        lum = cv2.cvtColor(base, cv2.COLOR_BGR2GRAY).astype(np.float32)
        shade = np.clip(lum[dy:dy + dh, dx:dx + dw] / max(1.0, float(np.percentile(lum, 90))) * 1.15 + 0.25, 0.45, 1.0)
        D = cv2.GaussianBlur(D, (0, 0), 0.7)[:shade.shape[0], :shade.shape[1]]
        oc = occl[dy:dy + D.shape[0], dx:dx + D.shape[1]].astype(np.float32)
        oc = cv2.GaussianBlur(oc, (0, 0), 1.5) if oc.size else oc
        a = (D * 0.93 * decal_alpha * (1 - np.clip(oc * 1.5, 0, 1)))[:, :, None]
        col = np.array([236, 236, 236], np.float32) * shade[:D.shape[0], :D.shape[1], None]
        reg = out[dy:dy + D.shape[0], dx:dx + D.shape[1]]
        reg[:] = reg * (1 - a) + col * a
        win[:] = np.clip(out, 0, 255).astype(np.uint8)
        return fr

def clean_sidewall(fr, ell, r_in=0.5, r_out=1.14, k=17, maxlen=70, top_only=False):
    """tyre-maker lettering on the sidewall ring: find the letter strokes (light, thin, short shapes) inside the ring
    and fill only those pixels from the rubber around them. The long painted stripe is kept."""
    cx, cy, ax, ay = ell
    x0, y0 = int(max(0, cx - ax * r_out - 10)), int(max(0, cy - ay * r_out - 10))
    x1, y1 = int(min(W, cx + ax * r_out + 10)), int(min(H, cy + ay * r_out + 10))
    if x1 <= x0 or y1 <= y0: return fr
    win = fr[y0:y1, x0:x1]
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    r = np.sqrt(((xx - cx) / ax) ** 2 + ((yy - cy) / ay) ** 2)
    ring = (r > r_in) & (r < r_out)
    if top_only: ring &= (yy < cy - 0.25 * ay)   # the rim lettering band over the hub only: spokes and hub untouched
    g = cv2.cvtColor(win, cv2.COLOR_BGR2GRAY)
    th = cv2.morphologyEx(g, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    sat = cv2.cvtColor(win, cv2.COLOR_BGR2HSV)[:, :, 1]
    cand = ((th > 16) & (sat < 80) & ring).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(cand)
    m = np.zeros_like(cand)
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if a < 6 or max(w, h) > maxlen: continue          # long arcs = the painted stripe / rim edge: keep
        m[lab == i] = 1
    if m.sum() < 20: return fr
    m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    op = cv2.morphologyEx(win, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k - 2, k - 2)))
    op = cv2.GaussianBlur(op, (0, 0), 2.0)
    k = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 1.3)[:, :, None]
    win[:] = np.clip(win * (1 - k) + np.minimum(win, op) * k, 0, 255).astype(np.uint8)
    return fr

def clean_dark_glyphs(fr, box, dark=70):
    """light glyph-sized marks sitting on dark rubber inside box (a tyre whose ring isn't tracked): fill from the rubber"""
    x0, y0, x1, y1 = [int(v) for v in box]
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    win = fr[y0:y1, x0:x1]
    g = cv2.cvtColor(win, cv2.COLOR_BGR2GRAY)
    th = cv2.morphologyEx(g, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (19, 19)))
    hsv = cv2.cvtColor(win, cv2.COLOR_BGR2HSV)
    op = cv2.morphologyEx(win, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17)))
    local = cv2.cvtColor(op, cv2.COLOR_BGR2GRAY)
    satl = cv2.blur(hsv[:, :, 1].astype(np.float32), (41, 41))
    cand = ((th > 18) & (hsv[:, :, 1] < 80) & (satl < 55) & (cv2.blur(local, (31, 31)) < dark)).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(cand)
    m = np.zeros_like(cand)
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if 8 <= a <= 1400 and max(w, h) <= 60: m[lab == i] = 1
    if m.sum() < 20: return fr
    m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    k = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 1.3)[:, :, None]
    win[:] = np.clip(win * (1 - k) + np.minimum(win, cv2.GaussianBlur(op, (0, 0), 2)) * k, 0, 255).astype(np.uint8)
    return fr


def find_shields(fr, zone, smin=70, vmin=40, amin=150):
    """every badge-like yellow blob in zone: shield shape with the dark horse inside (floor glints have none)"""
    x0, y0, x1, y1 = [int(v) for v in zone]
    hsv = cv2.cvtColor(fr[y0:y1, x0:x1], cv2.COLOR_BGR2HSV)
    m = ((hsv[:, :, 0] >= 16) & (hsv[:, :, 0] <= 36) & (hsv[:, :, 1] > smin) & (hsv[:, :, 2] > vmin)).astype(np.uint8)
    raw = m.copy()
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17)))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    out = []
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if a < amin or w > 300 or h > 300 or not (0.45 < w / float(h) < 1.4) or a / float(w * h) < 0.4: continue
        inner = hsv[y + h // 5:y + h - h // 5, x + w // 5:x + w - w // 5, 2]
        if inner.size == 0: continue
        yv = hsv[y:y + h, x:x + w, 2][raw[y:y + h, x:x + w] > 0]
        dark = float((inner < 0.55 * (np.median(yv) if yv.size else 140)).mean())   # the horse, relative to the badge's own light
        if not (0.04 < dark < 0.55): continue
        if raw[y:y + h, x:x + w].mean() < 0.42 or hsv[y:y + h, x:x + w, 1].mean() < 110: continue   # solid, saturated badge
        out.append([x0 + x, y0 + y, x0 + x + w, y0 + y + h])
    return out

class MultiShield:
    """tracks every badge in the shot; each gets the BYTEFLARE decal on the paint (red) or the carbon (black)"""
    def __init__(self, **kw):
        self.tracks = []; self.kw = kw
    def __call__(self, fr, zone):
        dets = find_shields(fr, zone)   # normal light, then deep shadow; keep the shadow finds that are new
        z2 = list(zone); z2[3] = min(z2[3], 760)   # shadow pass: bodywork height only (the tyres below carry yellow marks)
        for d in find_shields(fr, z2, **self.kw):
            if all(min(d[2], e[2]) - max(d[0], e[0]) <= 0 or min(d[3], e[3]) - max(d[1], e[1]) <= 0 for e in dets): dets.append(d)
        for tr in self.tracks: tr["hit"] = None
        for d in dets:
            c = ((d[0] + d[2]) / 2, (d[1] + d[3]) / 2)
            best = None
            for tr in self.tracks:
                b = tr["obj"].box; cb = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
                dist = abs(c[0] - cb[0]) + abs(c[1] - cb[1])
                if dist < 120 and tr["hit"] is None and (best is None or dist < best[0]): best = (dist, tr)
            if best: best[1]["hit"] = d
            else:
                o = ShieldToDecal(); o.box = d; self.tracks.append(dict(obj=o, hit=d, miss=0, age=0))
        keep = []
        for tr in self.tracks:
            o = tr["obj"]
            if tr["hit"] is not None:
                d = tr["hit"]; tr["miss"] = 0
                fast = max(abs(p - q) for p, q in zip(o.box, d)) > 8   # bodywork lifting quickly: follow it exactly
                o.box = d if (fast or d[0] <= 4 or o.box[0] <= 4) else [0.6 * p + 0.4 * q for p, q in zip(o.box, d)]
            else:
                tr["miss"] += 1
                if tr["miss"] > 12: continue
            tr["age"] += 1
            keep.append(tr)
        self.tracks = keep
        for tr in self.tracks:
            b = tr["obj"].box
            bx = [int(max(0, b[0] - 16)), int(max(0, b[1] - 16)), int(min(W, b[2] + 16)), int(min(H, b[3] + 16))]
            hsv = cv2.cvtColor(fr[bx[1]:bx[3], bx[0]:bx[2]], cv2.COLOR_BGR2HSV)
            ring = np.ones(hsv.shape[:2], bool); ring[16:-16, 16:-16] = False   # the paint all round the badge
            rr = hsv[ring]
            red = rr.size > 0 and float(((rr[:, 1] > 110) & ((rr[:, 0] < 10) | (rr[:, 0] > 165))).mean()) > 0.5
            if b[2] - b[0] < 30:   # tiny badge: too small to carry lettering, just take its yellow out
                recolour_yellow(fr, [b[0] - 6, b[1] - 6, b[2] + 6, b[3] + 6], "red" if red else "black")
            else:
                # on the red paint the badge becomes a BYTEFLARE decal that fades in; on black carbon it is just painted out
                tr["obj"].paint(fr, b, "red" if red else "black", min(1.0, tr["age"] / 10.0) if red else 0.0)
        return fr


def residual_yellow(fr, zone, amin=60):
    """badge yellow the tracker missed (half hidden behind moving bodywork): take it back to the paint round it"""
    x0, y0, x1, y1 = [int(v) for v in zone]
    hsv = cv2.cvtColor(fr[y0:y1, x0:x1], cv2.COLOR_BGR2HSV)
    m = ((hsv[:, :, 0] >= 16) & (hsv[:, :, 0] <= 36) & (hsv[:, :, 1] > 110) & (hsv[:, :, 2] > 60)).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)))
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if a < amin or w > 160 or h > 160: continue
        b = [x0 + x - 8, y0 + y - 8, x0 + x + w + 8, y0 + y + h + 8]
        rg = hsv[max(0, y - 14):y + h + 14, max(0, x - 14):x + w + 14]
        red = float(((rg[:, :, 1] > 110) & ((rg[:, :, 0] < 10) | (rg[:, :, 0] > 165))).mean()) > 0.25
        recolour_yellow(fr, b, "red" if red else "black")


def erase_yellow_marks(fr, zone, smin=115, vmin=30, amin=100, amax=6000, hmin=14):
    """strongly yellow marks (a badge on a post or bracket) painted out from the surface around them"""
    x0, y0, x1, y1 = [int(v) for v in zone]
    sub = fr[y0:y1, x0:x1]
    hsv = cv2.cvtColor(sub, cv2.COLOR_BGR2HSV)
    m = ((hsv[:, :, 0] >= hmin) & (hsv[:, :, 0] <= 38) & (hsv[:, :, 1] > smin) & (hsv[:, :, 2] > vmin)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    keep = np.zeros_like(m)
    for i in range(1, n):
        if amin <= st[i][4] <= amax: keep[lab == i] = 1
    if not keep.any(): return fr
    keep = cv2.dilate(keep, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13)))   # the horse and the rim of the badge too
    sub[:] = cv2.inpaint(sub, keep * 255, 7, cv2.INPAINT_TELEA)
    return fr


class PanelBadgeEraser:  # noqa
    """A yellow badge on black carbon with garbled AI lettering (and a small tricolour) to its left: paint the badge,
    the lettering and the stripe out as plain panel. The badge is found by its yellow; the patch to clean spans from the
    frame's left edge to just past the badge, from a little above it to its foot. Inside that patch every pixel that
    stands out from the dark panel (light text, colour) is masked and inpainted, then panel grain is laid back."""
    def __init__(self, smin=90, vmin=30, keep=12, edge_x=None, left_w=None, jump=None):
        self.smin, self.vmin, self.keep, self.edge_x = smin, vmin, keep, edge_x   # edge_x: the badge hugs the frame's left edge
        self.left_w, self.jump = left_w, jump   # left_w: patch reaches this many badge widths left (else to the frame edge); jump: max move per frame
        self.box, self.miss = None, 0

    def __call__(self, fr, zone):
        x0, y0, x1, y1 = [int(v) for v in zone]
        sub = fr[y0:y1, x0:x1]
        hsv = cv2.cvtColor(sub, cv2.COLOR_BGR2HSV)
        m = ((hsv[:, :, 0] >= 14) & (hsv[:, :, 0] <= 38) & (hsv[:, :, 1] > self.smin) & (hsv[:, :, 2] > self.vmin)).astype(np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
        n, lab, st, _ = cv2.connectedComponentsWithStats(m)
        def on_carbon(i):   # the ring around the badge must be dark and not red paint
            bx_, by_, bw_, bh_ = st[i][:4]
            r0, r1 = max(0, by_ - 14), min(sub.shape[0], by_ + bh_ + 14); c0, c1 = max(0, bx_ - 14), min(sub.shape[1], bx_ + bw_ + 14)
            hr = hsv[r0:r1, c0:c1]; inside = (lab[r0:r1, c0:c1] == i)
            ring = cv2.dilate(inside.astype(np.uint8), np.ones((15, 15), np.uint8)).astype(bool) & ~inside
            if not ring.any(): return False
            red = (((hr[:, :, 0] <= 10) | (hr[:, :, 0] >= 168)) & (hr[:, :, 1] > 90))[ring].mean()
            return red < 0.25 and np.median(hr[:, :, 2][ring]) < 70
        def badge_like(i):   # shield-sized and shield-shaped, strongly yellow (the beige floor is not)
            bx_, by_, bw_, bh_, a_ = st[i]
            if self.edge_x is not None and self.box is None and bx_ + x0 > self.edge_x: return False   # first find only
            cut = bx_ + x0 <= 2   # entering from the left edge: only part of it in frame
            return a_ <= 14000 and (0.02 if cut else 0.4) < bw_ / max(1, bh_) < 1.4 and float(hsv[:, :, 1][lab == i].mean()) > 100
        cands = [i for i in range(1, n) if st[i][4] >= (15 if st[i][0] + x0 <= 2 else 300) and badge_like(i) and on_carbon(i)]
        if self.jump is not None and self.box is None and self.edge_x is None:   # first find: never a blob cut by the frame's left edge
            cands = [i for i in cands if st[i][0] + x0 > 40]
        if self.jump is not None and self.box is not None:   # a blob far from the tracked badge is something else
            pb = self.box; pc = (pb[0] + pb[2] / 2, pb[1] + pb[3] / 2)
            cands = [i for i in cands if abs(st[i][0] + x0 + st[i][2] / 2 - pc[0]) + abs(st[i][1] + y0 + st[i][3] / 2 - pc[1]) < self.jump]
        best = max(cands, key=lambda i: st[i][4], default=None)
        if best is not None:
            bx, by, bw, bh = st[best][:4]
            self.box, self.miss = (bx + x0, by + y0, bw, bh), 0
        else:
            self.miss += 1
            if self.box is not None and self.miss > self.keep: self.box = None   # lost: find it afresh, never hold a stale place
            if self.box is None: return fr
        bx, by, bw, bh = self.box
        iX0, iY0 = (0 if self.left_w is None else int(max(0, bx - self.left_w * bw))), int(by - 0.35 * bh); iX1, iY1 = int(bx + bw + 0.15 * bw), int(by + bh + 0.1 * bh)
        M = 40   # margin around the patch so the blend fades out inside the window, never at its edge
        X0, Y0 = max(0, iX0 - M), max(0, iY0 - M); X1, Y1 = min(fr.shape[1], iX1 + M), min(fr.shape[0], iY1 + M)
        if iX1 - iX0 < 20 or iY1 - iY0 < 20 or X1 <= X0 or Y1 <= Y0: return fr
        P = fr[Y0:Y1, X0:X1]
        g = cv2.cvtColor(P, cv2.COLOR_BGR2GRAY).astype(np.float32)
        bg = cv2.medianBlur(np.clip(g, 0, 255).astype(np.uint8), 31).astype(np.float32)
        ph = cv2.cvtColor(P, cv2.COLOR_BGR2HSV)
        notred = (ph[:, :, 0] > 10) & (ph[:, :, 0] < 165)   # red bodywork nearby is never touched
        mk = (((g - bg > (9 if self.left_w is not None else 18)) & (ph[:, :, 1] < 90)) | ((ph[:, :, 1] > 70) & (ph[:, :, 2] > 35) & notred)).astype(np.uint8)
        yy = np.arange(P.shape[0])[:, None]; xx = np.arange(P.shape[1])[None, :]
        inner = (xx >= iX0 - X0) & (xx < iX1 - X0) & (yy >= iY0 - Y0) & (yy < iY1 - Y0)
        inbadge = inner & (xx >= bx - X0 - 0.1 * bw) & (yy >= by - Y0 - 0.05 * bh)
        mk[~inner] = 0
        mk[inbadge] = 1   # the whole badge, horse and rim included
        mk = cv2.dilate(mk, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
        if mk.sum() == 0: return fr
        fill = cv2.inpaint(P, mk * 255, 9, cv2.INPAINT_TELEA).astype(np.float32)
        # smooth the fill so the inpaint streaks don't show, then lay back fine grain from the clean panel
        fill = cv2.GaussianBlur(fill, (0, 0), 3)
        rng = np.random.default_rng(int(by * 7 + bx))
        clean = P.astype(np.float32)[mk == 0]
        sd = float(np.clip(np.std(clean - cv2.GaussianBlur(P.astype(np.float32), (0, 0), 2)[mk == 0]) if clean.size else 2.0, 1.0, 4.0))
        fill += rng.normal(0, sd, fill.shape[:2]).astype(np.float32)[:, :, None]
        mk2 = cv2.dilate(mk, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25)))
        edge = np.ones_like(mk, np.float32)   # alpha forced to 0 on the window's inner sides (not at the frame edge)
        if Y0 > 0: edge[:12] = 0
        if X1 < fr.shape[1]: edge[:, -12:] = 0
        if Y1 < fr.shape[0]: edge[-12:] = 0
        ring = (mk2 > 0) & (mk == 0)
        if ring.any():   # match the fill's tone to the panel right around it, so no patch edge shows
            fill += (P.astype(np.float32)[ring].mean(0) - fill[ring].mean(0))[None, None, :] * 0.8
        a = cv2.GaussianBlur(mk2.astype(np.float32), (0, 0), 7)[:, :, None]
        a = np.maximum(a, cv2.GaussianBlur(mk.astype(np.float32), (0, 0), 2)[:, :, None]) * edge[:, :, None]
        P[:] = np.clip(P * (1 - a) + fill * a, 0, 255).astype(np.uint8)
        return fr


def erase_marks_on_red(fr, core, pad=40):
    """the badge and its lettering (the tracked `core` box) on red paint, replaced by plain paint. The paint inside is a
    smooth colour surface (quadratic in x, y) fitted to clean red pixels around the core only, so neither the tyre
    nor the white letters can feed it; tyre and shadow pixels inside the core are left as they are; grain laid back."""
    x0, y0, x1, y1 = [int(v) for v in core]
    X0, Y0, X1, Y1 = max(0, x0 - pad), max(0, y0 - pad), min(W, x1 + pad), min(H, y1 + pad)
    if X1 - X0 < 16 or Y1 - Y0 < 16: return fr
    win = fr[Y0:Y1, X0:X1]
    f = win.astype(np.float32)
    hsv = cv2.cvtColor(win, cv2.COLOR_BGR2HSV)
    red = ((hsv[:, :, 0] <= 10) | (hsv[:, :, 0] >= 168)) & (hsv[:, :, 1] > 90) & (hsv[:, :, 2] > 40)
    yy, xx = np.mgrid[Y0:Y1, X0:X1].astype(np.float32)
    inside = (xx >= x0) & (xx < x1) & (yy >= y0) & (yy < y1)
    # what to replace: the marks themselves (yellow shield, white letters, dark horse) where the paint encloses them,
    # merged into solid blobs; the tyre and shadows beside the badge are never part of it
    paintish = red | (((hsv[:, :, 0] >= 12) & (hsv[:, :, 0] <= 40)) & (hsv[:, :, 1] > 90))
    encl = cv2.blur(paintish.astype(np.float32), (25, 25)) > 0.55
    vloc = cv2.blur(np.where(red, hsv[:, :, 2], 0).astype(np.float32), (31, 31)) / (cv2.blur(red.astype(np.float32), (31, 31)) + 1e-3)
    marks = (((hsv[:, :, 0] >= 12) & (hsv[:, :, 0] <= 40) & (hsv[:, :, 1] > 90) & (hsv[:, :, 2] > 50)) |
             ((hsv[:, :, 1] < 70) & (hsv[:, :, 2] > 120)) | (hsv[:, :, 2] < 0.6 * vloc)) & encl & inside
    mk = cv2.morphologyEx(marks.astype(np.uint8), cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13)))
    mk = cv2.dilate(mk, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))) & cv2.dilate(encl.astype(np.uint8), np.ones((5, 5), np.uint8))
    m = mk.astype(np.float32)
    if m.sum() < 30: return fr
    # the paint surface: fitted to clean red in a ring just around the marks (local shading, no tyre, no letters)
    ring = cv2.dilate(mk, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (41, 41))).astype(bool) & ~cv2.dilate(mk, np.ones((7, 7), np.uint8)).astype(bool)
    fit = red & ring & ~((hsv[:, :, 1] < 70) & (hsv[:, :, 2] > 120))
    if fit.sum() < 150: return fr
    u, v = (xx - (X0 + X1) / 2) / 100.0, (yy - (Y0 + Y1) / 2) / 100.0
    A = np.stack([np.ones_like(u), u, v, u * u, u * v, v * v], -1)
    coef, *_ = np.linalg.lstsq(A[fit], f[fit], rcond=None)
    surf = A @ coef                                  # H x W x 3 smooth paint
    if m.sum() < 30: return fr
    hp = f - cv2.GaussianBlur(f, (0, 0), 1.5)
    sd = float(np.clip(np.std(hp[fit]) * 0.35, 0.3, 1.5))
    nz = cv2.GaussianBlur(np.random.default_rng(x0 * 3 + y0).normal(0, 1, surf.shape[:2]).astype(np.float32), (0, 0), 0.7)
    surf += (nz * sd / (nz.std() + 1e-6))[:, :, None]
    a = cv2.GaussianBlur(m, (0, 0), 2.5)[:, :, None]
    win[:] = np.clip(f * (1 - a) + surf * a, 0, 255).astype(np.uint8)
    return fr


def flatten_rim_band(fr, ell, r_in=0.25, r_out=0.56, k=13, top=0.05, vmin=105):
    """the rim lettering just above the hub: its strokes are bright white while the spokes and rim are dark grey, so
    only bright pixels in that band are replaced by the band's morphological opening (feathered), the same way on
    every frame, so nothing strobes and the spokes stay"""
    cx, cy, ax, ay = ell
    x0, y0 = int(max(0, cx - ax * r_out - 12)), int(max(0, cy - ay * r_out - 12))
    x1, y1 = int(min(W, cx + ax * r_out + 12)), int(min(H, cy + ay * r_out + 12))
    if x1 - x0 < 10 or y1 - y0 < 10: return fr
    win = fr[y0:y1, x0:x1]
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    r = np.sqrt(((xx - cx) / ax) ** 2 + ((yy - cy) / ay) ** 2)
    band = (r > r_in) & (r < r_out) & (yy < cy - top * ay)
    hsv = cv2.cvtColor(win, cv2.COLOR_BGR2HSV)
    med = cv2.medianBlur(hsv[:, :, 2], 31).astype(np.int16)
    bright = (hsv[:, :, 2] > np.maximum(70, np.minimum(vmin, med + 30))) & (hsv[:, :, 1] < 70) & band
    if bright.sum() < 8: return fr
    m = cv2.dilate(bright.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))).astype(np.float32)
    op = cv2.morphologyEx(win, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    op = cv2.GaussianBlur(op, (0, 0), 1.2)
    a_ = cv2.GaussianBlur(m, (0, 0), 1.2)[:, :, None]
    win[:] = np.clip(win * (1 - a_) + np.minimum(win, op) * a_, 0, 255).astype(np.uint8)
    return fr


def flatten_white_text(fr, box, dmax=75):
    """light lettering on a dark tyre: pixels much brighter than the dark rubber around them are painted out"""
    x0, y0, x1, y1 = [int(v) for v in box]
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x1 - x0 < 10 or y1 - y0 < 10: return fr
    sub = fr[y0:y1, x0:x1]; hsv = cv2.cvtColor(sub, cv2.COLOR_BGR2HSV); v = hsv[:, :, 2]
    med = cv2.medianBlur(v, 31)
    m = ((v.astype(np.int16) > med.astype(np.int16) + 30) & (hsv[:, :, 1] < 70) & (med < dmax)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    if m.sum() < 20: return fr
    m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    fill = cv2.inpaint(sub, m * 255, 6, cv2.INPAINT_TELEA)
    a = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 1.5)[..., None]
    sub[:] = (sub * (1 - a) + fill * a).astype(np.uint8)
    return fr


def kill_tyre_letters(fr, ell, side=(0.72, 1.03), rim=(0.25, 0.72), dv=22, seed=0):
    """Erase tyre-maker text on a wheel: light, unsaturated marks in two fixed zones
    of the tracked ellipse, the sidewall below the hub (r side) and the rim ring above it (r rim).
    The side arcs, where the white compound stripe runs, are left alone, so the result is the
    same on every frame. Red bodywork and its BYTEFLARE lettering are never touched."""
    cx, cy, ax, ay = ell
    ro = side[1] + 0.04
    x0, y0 = int(max(0, cx - ax * ro - 14)), int(max(0, cy - ay * ro - 14))
    x1, y1 = int(min(W, cx + ax * ro + 14)), int(min(H, cy + ay * ro + 14))
    if x1 - x0 < 20 or y1 - y0 < 20: return fr
    win = fr[y0:y1, x0:x1]
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    r = np.sqrt(((xx - cx) / ax) ** 2 + ((yy - cy) / ay) ** 2)
    hsv = cv2.cvtColor(win, cv2.COLOR_BGR2HSV)
    v = hsv[:, :, 2].astype(np.int16); s = hsv[:, :, 1]
    red = cv2.blur(((s > 90) & (v > 50)).astype(np.float32), (31, 31)) > 0.12   # red paint nearby: hands off
    med = cv2.medianBlur(hsv[:, :, 2], 21).astype(np.int16)
    dark = cv2.blur(hsv[:, :, 2], (35, 35)) < 80   # letters sit on dark rubber / a dark rim; the grey front wing and its lettering do not
    light = (v > med + dv) & (s < 80) & ~red & dark
    # The wheel does not turn in these shots, so each mark keeps its place around the hub: the tyre-maker word sits
    # on the sidewall below the hub, the wheel-maker word on the rim above it, the painted stripe runs down the sides.
    # Everything light in those two zones goes on every frame (no per-frame shape test, so nothing flickers);
    # the sides, where the stripe is, are never touched.
    th = np.degrees(np.arctan2(yy - cy, xx - cx))   # 0 = right, +90 = down (image y)
    low = (th > 48) & (th < 132) & (r > side[0]) & (r < side[1])
    top = (th > -162) & (th < -18) & (r > rim[0]) & (r < rim[1])
    m = (light & (low | top)).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    for i in range(1, n):
        if st[i][4] < 4: m[lab == i] = 0
    if m.sum() < 12: return fr
    m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    filled = cv2.inpaint(win, m * 255, 7, cv2.INPAINT_TELEA).astype(np.float32)
    filled += np.random.default_rng(seed).normal(0, 1.4, filled.shape[:2])[:, :, None]
    k = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 1.4)[:, :, None]
    win[:] = np.clip(win * (1 - k) + np.minimum(win.astype(np.float32), filled) * k, 0, 255).astype(np.uint8)
    return fr
