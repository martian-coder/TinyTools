import os
"""Corner telemetry for the deep-dive documentary (v3).

Small, quiet, broadcast-style readouts that sit only in the corners and only while the engine is running:
- bottom-left: RPM dial with the number and gear
- bottom-right: oil / water temperature and a throttle bar
- thin corner brackets (as on the reference title images)
Everything is drawn at 1920x1080 as an RGBA numpy array, PIL channel order.
"""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 1920, 1080
FD = os.environ.get("BF_FD", "/usr/share/fonts/opentype/inter/")
MONO = os.environ.get("BF_MONO", "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-")
if not os.path.isdir(FD):   # no system fonts (Windows): the copies in the repo
    _here = os.path.dirname(os.path.abspath(__file__))
    FD, MONO = _here + "/assets/fonts/inter/", _here + "/assets/fonts/jbm/JetBrainsMono-"
RED = (227, 23, 44); WH = (240, 240, 240); GOLD = (217, 164, 65); CY = (79, 216, 255); GREY = (150, 152, 156)
_fc = {}


def font(n, s):
    k = (n, s)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(MONO + n.split(":")[1] + ".ttf", s) if n.startswith("mono:") else ImageFont.truetype(FD + n, s)
    return _fc[k]


def brackets(d, a):
    """thin L-shaped corner marks, like a camera frame guide"""
    A = int(150 * a); L = 46; m = 36
    c = WH + (A,)
    for (x, y, sx, sy) in [(m, m, 1, 1), (W - m, m, -1, 1), (m, H - m, 1, -1), (W - m, H - m, -1, -1)]:
        d.line([(x, y), (x + sx * L, y)], fill=c, width=2)
        d.line([(x, y), (x, y + sy * L)], fill=c, width=2)


def hud(rpm, gear=None, oil=None, water=None, thr=None, a=1.0, label="ENGINE LIVE"):
    """rpm: number; a: overall opacity 0..1 (fade in/out). Returns RGBA uint8 array (H, W, 4)."""
    L = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if a <= 0:
        return np.array(L)
    d = ImageDraw.Draw(L)
    brackets(d, a)
    A = lambda v: int(v * a)
    # ---------------- bottom-left: dial
    cx, cy, r = 196, 914, 92
    d.ellipse([cx - r - 14, cy - r - 14, cx + r + 14, cy + r + 14], fill=(8, 9, 11, A(150)))
    a0, a1 = 135, 405                       # 270-degree sweep
    d.arc([cx - r, cy - r, cx + r, cy + r], a0, a1, fill=(70, 74, 80, A(255)), width=7)
    frac = max(0.0, min(1.0, rpm / 14000.0))
    end = a0 + (a1 - a0) * frac
    redline = a0 + (a1 - a0) * (12500 / 14000)
    d.arc([cx - r, cy - r, cx + r, cy + r], a0, min(end, redline), fill=WH + (A(255),), width=7)
    if end > redline:
        d.arc([cx - r, cy - r, cx + r, cy + r], redline, end, fill=RED + (A(255),), width=7)
    for k in range(0, 15, 2):                # ticks every 2,000
        ang = math.radians(a0 + (a1 - a0) * k / 14)
        x0, y0 = cx + (r - 16) * math.cos(ang), cy + (r - 16) * math.sin(ang)
        x1, y1 = cx + (r - 9) * math.cos(ang), cy + (r - 9) * math.sin(ang)
        d.line([(x0, y0), (x1, y1)], fill=(200, 200, 200, A(200)), width=2)
    t = f"{int(round(rpm / 10.0) * 10):,}"
    f = font("mono:Bold", 30); tw = d.textlength(t, font=f)
    d.text((cx - tw / 2, cy - 26), t, font=f, fill=WH + (A(255),))
    f2 = font("Inter-SemiBold.otf", 15); t2 = "RPM"; d.text((cx - d.textlength(t2, font=f2) / 2, cy + 10), t2, font=f2, fill=GREY + (A(255),))
    if gear is not None:
        g = str(gear); fg = font("InterDisplay-Black.otf", 34)
        d.text((cx - d.textlength(g, font=fg) / 2, cy + 36), g, font=fg, fill=GOLD + (A(255),))
    fl_ = font("Inter-SemiBold.otf", 16); lw_ = d.textlength(label, font=fl_)
    lx_, ly_ = cx - (lw_ + 16) / 2, cy - r - 44          # above the dial, clear of the lower-third captions
    d.ellipse([lx_, ly_ + 6, lx_ + 8, ly_ + 14], fill=RED + (A(255),))
    d.text((lx_ + 16, ly_), label, font=fl_, fill=RED + (A(255),))
    # ---------------- bottom-right: temps + throttle
    if oil is not None or water is not None or thr is not None:
        x1 = W - 70; y = 880
        rows = []
        if water is not None: rows.append(("WATER", f"{water:.0f}°C", CY))
        if oil is not None: rows.append(("OIL", f"{oil:.0f}°C", GOLD))
        fl, fv = font("Inter-SemiBold.otf", 15), font("mono:Bold", 26)
        for i, (lab, val, c) in enumerate(rows):
            yy = y + i * 46
            vw = d.textlength(val, font=fv)
            d.text((x1 - vw, yy), val, font=fv, fill=WH + (A(255),))
            lw = d.textlength(lab, font=fl)
            d.text((x1 - vw - 14 - lw, yy + 8), lab, font=fl, fill=GREY + (A(255),))
            d.rectangle([x1 - vw - 14 - lw - 14, yy + 9, x1 - vw - 14 - lw - 10, yy + 25], fill=c + (A(255),))
        if thr is not None:
            yy = y + len(rows) * 46 + 6
            bw = 220
            d.text((x1 - bw - 70, yy - 4), "THR", font=fl, fill=GREY + (A(255),))
            d.rectangle([x1 - bw, yy, x1, yy + 10], fill=(60, 64, 70, A(220)))
            d.rectangle([x1 - bw, yy, x1 - bw + bw * max(0, min(1, thr)), yy + 10], fill=(70, 205, 100, A(255)))
    return np.array(L)


if __name__ == "__main__":
    import sys
    bg = Image.open(sys.argv[1]).convert("RGB").resize((W, H))
    o = Image.alpha_composite(bg.convert("RGBA"), Image.fromarray(hud(11850, 6, 118, 96, 0.92)))
    o.convert("RGB").save(sys.argv[2])
