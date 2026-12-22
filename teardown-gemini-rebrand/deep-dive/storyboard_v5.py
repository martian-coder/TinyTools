"""stills of scenes 5-7 for the owner to approve before anything is rendered: python3 storyboard_v5.py <stills dir> <out dir>"""
import sys, os
IN, OUT = sys.argv[1], sys.argv[2]; sys.argv = ["x", "/tmp/x.mp4", "--scene", "1"]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cv2, numpy as np, build_v5 as V, v4_fx as fx, maths_v12 as M
from PIL import Image, ImageDraw
B = V.B; W, H = 1920, 1080; GOLD, WH, RED = fx.GOLD, fx.WH, fx.RED; CY = (92, 225, 240); OR = (255, 150, 60); GR = (150, 156, 164)
F = lambda n, s: fx.font(n, s)
def img(n, dim=1., blur=0):
    f = cv2.imread(f"{IN}/{n}.png")
    if blur: f = cv2.GaussianBlur(f, (0, 0), blur)
    return np.clip(f * dim, 0, 255).astype(np.uint8)
class Lay:
    def __init__(s): s.S = 2; s.i = Image.new("RGBA", (W * 2, H * 2), (0, 0, 0, 0)); s.d = ImageDraw.Draw(s.i)
    def line(s, p, c, w=3, a=255): s.d.line([(x * 2, y * 2) for x, y in p], fill=c + (a,), width=int(w * 2), joint="curve")
    def poly(s, p, c, a): s.d.polygon([(x * 2, y * 2) for x, y in p], fill=c + (a,))
    def dot(s, x, y, r, c, a=255): s.d.ellipse([(x - r) * 2, (y - r) * 2, (x + r) * 2, (y + r) * 2], fill=c + (a,))
    def text(s, x, y, t, c=WH, z=30, f="Inter-Medium.otf", anchor="la", a=255): s.d.text((x * 2, y * 2), t, font=F(f, z * 2), fill=c + (a,), anchor=anchor)
    def on(s, fr, glow=0):
        l = np.array(s.i.resize((W, H), Image.LANCZOS)); a = l[..., 3:].astype(np.float32) / 255; rgb = l[..., 2::-1].astype(np.float32); o = fr.astype(np.float32)
        if glow: o += cv2.GaussianBlur(rgb * a, (0, 0), 14) * glow
        return np.clip(o * (1 - a) + rgb * a, 0, 255).astype(np.uint8)
def put(fr, L): fr = fr.copy(); fx.blend(fr, L, 1.); return fr
def cap(fr, t, s, x=112, y=890): 
    if y > 800: fr = put(fr, fx.bottom_vignette())
    return put(fr, fx.maths_caption(t, s, x, y=y))
def chap(fr, n, k, t, x=120, y=84): return put(fr, fx.chapter_layer(n, k, t, y, x))
def wm(fr):
    fr = fr.copy(); h, w = B.wm_img.shape[:2]; r = fr[40:40 + h, W - w - 48:W - 48]; a = B.wm_img[..., 3:] / 255.; r[:] = r * (1 - a) + B.wm_img[..., 2::-1] * a; return fr
def axes(L, x0, y0, x1, y1, xl, yl): 
    for k in range(1, 5): L.line([(x0, y0 + (y1 - y0) * k / 5)] + [(x1, y0 + (y1 - y0) * k / 5)], WH, 1, 26)
    L.line([(x0, y0), (x0, y1), (x1, y1)], WH, 1.5, 150); L.text(x0, y0 - 14, yl, GR, 24, anchor="ls"); L.text(x1, y1 + 14, xl, GR, 24, anchor="ra")
o = {}
# ------------------------------------------------ 5 FIRE BECOMES FORCE
o["5.1"] = chap(img("pis_0.6"), "03", "CHAPTER THREE", "Fire Becomes Force", y=60, x=1130 - 1010 + 0) if 0 else cap(chap(img("pis_0.6"), "03", "CHAPTER THREE", "Fire", x=80, y=70), "ONE CYLINDER", "it fires 108 times every second", x=80)
o["5.2"] = cap(img("pis_1.6"), "PRESSURE \u00d7 AREA = FORCE", "100 bar \u00d7 58.1 cm\u00b2 = 58 kN: nearly six tonnes", x=80)
o["5.3"] = cap(img("pis_3"), "OIL JET", "sprayed at the underside of the crown to carry its heat away", x=80)
L = Lay(); th = np.arange(0, 361.); acc = -M.piston(th)[1] / 9.80665; now = 25; x0, y0, x1, y1 = 1010, 300, 1800, 740
axes(L, x0, y0, x1, y1, "crank angle", "piston acceleration, g"); X = lambda d: x0 + (x1 - x0) * d / 360; Y = lambda g: y1 - (y1 - y0) * (g + 4500) / 11200
L.line([(x0, Y(0)), (x1, Y(0))], WH, 1, 90); L.text(x0 - 12, Y(0), "0", GR, 22, anchor="rm"); pts = [(X(a), Y(g)) for a, g in zip(th, acc)]
L.line(pts, GR, 2, 110); L.line(pts[:now + 1], OR, 5); L.dot(*pts[now], 9, WH); L.text(X(0) + 78, Y(5826) - 2, "5,800 g at the top", WH, 34, "Inter-Bold.otf", anchor="lm"); L.text(X(180), Y(acc[180]) - 14, "bottom of the stroke", GR, 22, anchor="ms")
o["5.4"] = cap(L.on(img("one_0"), .5), "THE PISTON TURNS ROUND 433 TIMES A SECOND", "25.1 mm \u00d7 1,361\u00b2 \u00d7 1.23 = 5,800 g\na 300 g piston pulls like 1.7 tonnes", y=850)
L = Lay(); th = np.arange(0, 721, 2.); now = 25; x0, y0, x1, y1 = 1120, 700, 1810, 960; axes(L, x0, y0, x1, y1, "two turns of the crank, 720\u00b0", "torque, N\u00b7m"); X = lambda d: x0 + (x1 - x0) * d / 720; Y = lambda t: y1 - (y1 - y0) * (t + 100) / 800
for f in M.FIRE: L.line([(X(a), Y(max(-90, M.ONE(a, f)))) for a in th], OR, 1.5, 120)
L.line([(X(a), Y(t)) for a, t in zip(th, M.TOTAL(th))], WH, 4); L.line([(x0, Y(450)), (x1, Y(450))], GOLD, 1.5, 200); L.text(x1 + 10, Y(450), "450", GOLD, 26, "Inter-Bold.otf", anchor="lm")
o["5.5"] = cap(L.on(img("v12_0"), .35), "TWELVE PULSES, ONE PUSH", "one every 60\u00b0, so they overlap:\nthe total never drops to zero", y=850)
o["5.6"] = cap(img("pis_6.5"), "RIDING ON OIL", "26 mm \u00d7 1,361 rad/s = 35 m/s\non a film of oil thinner than a hair", x=80, y=850)
# ------------------------------------------------ 6 FORCE BECOMES SPEED
o["6.1"] = cap(chap(img("crk_14.5"), "04", "CHAPTER FOUR", "Speed", x=100, y=70), "POWER = TORQUE \u00d7 SPEED", "450 N\u00b7m \u00d7 1,361 rad/s = 612 kW: 820 horsepower")
o["6.2"] = cap(img("crk_17"), "THE TWIST", "six kicks every turn wind the crank up like a spring; the damper soaks it up")
o["6.3"] = cap(img("crk_22.5"), "THE GEARBOX", "swaps engine speed for turning force, tooth by tooth")
L = Lay(); 
for k, (a, b, c) in enumerate([("ENGINE", "13,000 rpm", "450 N\u00b7m"), ("WHEEL", "2,733 rpm", "2,141 N\u00b7m")]):
    y = 330 + k * 210; L.line([(1290, y), (1290, y + 130)], RED, 4); L.text(1316, y - 4, a, GOLD, 26, "Inter-SemiBold.otf"); L.text(1316, y + 32, b, WH, 50, "Inter-Bold.otf"); L.text(1316, y + 96, c, GR, 34)
o["6.4"] = cap(L.on(img("gear_0")), "TOP GEAR, 4.76 TO 1", "speed divided by 4.76, torque multiplied by 4.76: the power stays the same")
o["6.5"] = cap(img("dif_28"), "PUSH AT THE ROAD", "2,141 N\u00b7m \u00f7 0.33 m tyre radius = 6,490 N of thrust, before losses")
L = Lay(); v = np.arange(0, 381, 4.); x0, y0, x1, y1 = 150, 250, 1000, 760; X = lambda k: x0 + (x1 - x0) * k / 380; Y = lambda p: y1 - (y1 - y0) * p / 860
axes(L, x0, y0, x1, y1, "km/h", "power needed to beat the air, kW")
for k in (100, 200, 300): L.text(X(k), y1 + 14, str(k), GR, 24, anchor="ma"); L.dot(X(k), Y(M.P_AT(k) / 1e3), 6, WH); L.text(X(k) - 12, Y(M.P_AT(k) / 1e3) - 16, f"{M.P_AT(k)/1e3:.0f} kW", WH, 30, "Inter-SemiBold.otf", anchor="rs")
L.line([(X(k), Y(M.P_AT(k) / 1e3)) for k in v if k <= 340], CY, 5); L.line([(x0, Y(612)), (x1, Y(612))], RED, 3); L.text(x0 + 14, Y(612) - 10, "all the engine has: 612 kW", WH, 26, anchor="ls")
L.dot(X(340), Y(612), 11, GOLD); L.text(X(340) + 4, Y(612) - 22, "340", GOLD, 46, "Inter-Bold.otf", anchor="ms")
bg = img("trk", .95); g = np.clip(1.15 - np.arange(W) / 1500., 0, .86)[None, :, None]; bg = (bg * (1 - g)).astype(np.uint8)
o["6.6"] = cap(L.on(bg, .4), "WHY IT STOPS AT 340", "drag power grows with speed cubed: twice the speed needs eight times the power")
# ------------------------------------------------ 7 HEAT AND SOUND
o["7.1"] = cap(chap(img("coo_34.5"), "05", "CHAPTER FIVE", "Heat and Sound", x=100, y=60), "COLD WATER IN", "250 kW \u00f7 (4 kJ/kg\u00b7K \u00d7 10 K) = 6 litres every second")
L = Lay(); x0, xm, x1 = 210, 760, 1500; tot = 440; ytop = 300; parts = [("CRANKSHAFT", "612 kW: 32%", .32, GOLD, 0), ("EXHAUST", "about 0.8 MW", .42, OR, 60), ("WATER, OIL AND AIR", "about 0.5 MW", .26, CY, 120)]
yy = ytop; [L.poly([(x0 + k * 5.5, ytop), (x0 + k * 5.5 + 5.5, ytop), (x0 + k * 5.5 + 5.5, ytop + tot), (x0 + k * 5.5, ytop + tot)], OR, int(20 + 130 * (k / 99) ** .8)) for k in range(100)]
for n, s, f, c, off in parts:
    h = tot * f; ya, yb = yy, yy + off - 60; q = np.linspace(0, 1, 60); e = q * q * (3 - 2 * q); up = [(xm + (x1 - xm) * a, ya + (yb - ya) * b) for a, b in zip(q, e)]
    L.poly(up + [(a, b + h - 3) for a, b in up[::-1]], c, 150); L.line(up, c, 2, 230); L.text(x1 + 24, yb + h / 2 - 34, n, c, 26, "Inter-SemiBold.otf"); L.text(x1 + 24, yb + h / 2, s, WH, 36, "Inter-Bold.otf"); yy += h
L.text(x0 + 30, ytop + tot / 2 - 62, "PETROL", WH, 28, "Inter-SemiBold.otf"); L.text(x0 + 30, ytop + tot / 2 - 26, "1.9 MW", WH, 72, "Inter-Bold.otf"); L.text(x0 + 30, ytop + tot / 2 + 62, "45 g every second", WH, 30)
o["7.2"] = cap(L.on(img("coo_36", .30, 14), .35), "WHERE THE PETROL GOES", "45 g/s \u00d7 43 MJ/kg = 1.9 MW in, 612 kW out: one third drives the car")
o["7.3"] = cap(img("coo_37.5"), "HOT WATER OUT", "the radiators hand it to the air, then it goes round again")
o["7.4"] = cap(img("snd_33.5"), "THE NOTE", "13,000 \u00f7 60 \u00d7 6 fires a turn = 1,300 Hz: close to a high E")
L = Lay(); t = np.linspace(0, 2, 2400); x0, x1 = 190, 1790; X = lambda a: x0 + (x1 - x0) * a / 2
sh = lambda d: np.exp(-(d / .034) ** 2 / 2)
for k in range(12):
    y = 232 + k * 28; b = sh(t - (k + .5) / 6); c = OR if k % 2 else CY; L.line([(x0, y), (x1, y)], WH, 1, 30); q = b > .004; L.line([(X(a), y - 44 * v) for a, v in zip(t[q], b[q])], c, 3.5); L.text(x0 - 18, y, str(k + 1), GR, 20, anchor="rm")
s = sum(sh(t - (k + .5) / 6) for k in range(-2, 14)); s = (s - s.mean()) / np.abs(s - s.mean()).max(); L.line([(X(a), 722 - 74 * b) for a, b in zip(t, s)], WH, 5); L.text(x0, 624, "ALL TWELVE TOGETHER", GOLD, 24, "Inter-SemiBold.otf", anchor="ls"); L.text(x0, 162, "EACH CYLINDER IN TURN: TWO TURNS OF THE CRANK, 9 THOUSANDTHS OF A SECOND", GOLD, 24, "Inter-SemiBold.otf", anchor="ls")
o["7.5"] = cap(L.on(img("snd_35", .22, 16), .5), "TWELVE PULSES BECOME ONE NOTE", "evenly spaced, they join into a smooth, high tone: the V12 howl")
o["7.6"] = cap(img("snd_38"), "TWO EXHAUSTS", "six cylinders each: 650 Hz per side, an octave below the full note")
import textwrap
for n, f in o.items(): f = wm(f); o[n] = f; cv2.imwrite(f"{OUT}/shot_{n}.jpg", f, [1, 92])
T = {"5": "SCENE 5   FIRE BECOMES FORCE", "6": "SCENE 6   FORCE BECOMES SPEED", "7": "SCENE 7   HEAT AND SOUND"}
K = {"5.4": "new animation", "5.5": "new animation", "6.4": "new animation", "6.6": "your track clip + graph", "7.2": "new animation", "7.5": "new animation"}
for sc, t in T.items():
    g, w, h = 24, 930, 523; I = Image.new("RGB", (2 * w + 3 * g, 90 + 3 * (h + 52) + g), (14, 15, 17)); d = ImageDraw.Draw(I); d.text((g, 26), t, font=F("Inter-Bold.otf", 40), fill=WH)
    for i in range(6):
        n = f"{sc}.{i+1}"; x, y = g + (i % 2) * (w + g), 90 + (i // 2) * (h + 52); I.paste(Image.fromarray(cv2.resize(o[n], (w, h), interpolation=cv2.INTER_AREA)[..., ::-1]), (x, y)); d.text((x, y + h + 8), n, font=F("Inter-Bold.otf", 24), fill=RED); d.text((x + 56, y + h + 8), K.get(n, "your clip"), font=F("Inter-Medium.otf", 24), fill=GR)
    I.save(f"{OUT}/board_scene{sc}.jpg", quality=92)
