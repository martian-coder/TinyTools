#!/usr/bin/env python3
"""BYTEFLARE · INSIDE THE V12, deep-dive edit v1 (picture plus sound bed, no narration yet).

    python3 build_deep.py <out.mp4> [--preview SECONDS]

Sources:
  CLEAN/  clips cleaned by clean_clip.py: sparkle removed, logos painted out (N18, N13, N09, N11)
  RAW/    simulator clips N05, N14 and N16 (the HUD covers their sparkle and garbled text)
  V2      master v2 render, kept whole and in order (G and A, D, A, C, E, J, then G reversed)
"""
import sys, os, subprocess, math, json, wave
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

SP = "/tmp/claude-0/s/199483887476/scratchpad/deep"
CLEAN = SP + "/clean/"
RAW = SP + "/u/"
REPO = "/home/user/TinyTools/teardown-gemini-rebrand/"
V2 = REPO + "renders/byteflare-v12-teardown-master-v2.mp4"
WM = "/tmp/claude-0/s/199483887476/scratchpad/clips/v2/wm-1080.png"
FPS, W, H, SR = 24, 1920, 1080, 48000
OUT = sys.argv[1]
PREVIEW = float(sys.argv[sys.argv.index("--preview") + 1]) if "--preview" in sys.argv else None

FD = "/usr/share/fonts/opentype/inter/"
MONO = "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-"
_fc = {}
def font(n, s):
    k = (n, s)
    if k not in _fc:
        _fc[k] = ImageFont.truetype((MONO + n[5:] + ".ttf") if n.startswith("mono:") else FD + n, s)
    return _fc[k]
RED = (227, 23, 44); WH = (240, 240, 240); GOLD = (217, 164, 65); CY = (79, 216, 255)
GR = (14, 16, 18); MID = (34, 38, 42); GREY = (170, 172, 176)

def track_text(d, xy, t, f, fill, sp):
    x, y = xy
    for ch in t:
        d.text((x, y), ch, font=f, fill=fill); x += d.textlength(ch, font=f) + sp
    return x
def text_w(d, t, f, sp): return sum(d.textlength(c, font=f) + sp for c in t) - sp
def ease(x): x = min(1, max(0, x)); return x * x * (3 - 2 * x)
def blend_rgba(frame, layer, a=1.0):
    """frame BGR uint8, layer RGBA uint8 (PIL order) -> in place"""
    if a <= 0: return frame
    al = layer[:, :, 3:4].astype(np.float32) / 255.0 * a
    frame[:] = (frame.astype(np.float32) * (1 - al) + layer[:, :, 2::-1].astype(np.float32) * al).astype(np.uint8)
    return frame
def new_layer(): return Image.new("RGBA", (W, H), (0, 0, 0, 0))

wm_img = np.array(Image.open(WM).convert("RGBA"))
_wh, _ww = wm_img.shape[:2]
_yy, _xx = np.mgrid[0:_wh + 80, 0:_ww + 120].astype(np.float32)
wm_scrim = np.clip(1 - (((_xx - (_ww + 120) / 2) / ((_ww + 120) / 2)) ** 2 + ((_yy - (_wh + 80) / 2) / ((_wh + 80) / 2)) ** 2), 0, 1) ** 1.2 * 0.42
def put_wm(frame, a=1.0):
    h, w = wm_img.shape[:2]; x, y = W - w - 48, 40
    # soft dark scrim so the mark reads cleanly over the car's own livery lettering
    sc = frame[y - 40:y + h + 40, x - 60:x + w + 60]
    k = wm_scrim[:sc.shape[0], :sc.shape[1], None] * a
    sc[:] = (sc * (1 - k)).astype(np.uint8)
    sub = frame[y:y + h, x:x + w]
    al = wm_img[:, :, 3:4].astype(np.float32) / 255.0 * a
    sub[:] = (sub * (1 - al) + wm_img[:, :, 2::-1] * al).astype(np.uint8)

# ---------------------------------------------------------------- decoding
def decode(path, t0, dur, size=None, reverse=False, speed=1.0):
    vf = []
    if reverse: vf.append("reverse")
    if speed != 1.0: vf.append(f"minterpolate=fps={FPS / speed:.3f}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1,setpts=PTS/{speed}")
    args = ["ffmpeg", "-v", "error", "-ss", f"{t0:.4f}", "-t", f"{dur:.4f}", "-i", path]
    if vf: args += ["-vf", ",".join(vf)]
    sw, sh = size
    args += ["-r", str(FPS), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    p = subprocess.Popen(args, stdout=subprocess.PIPE, bufsize=10 ** 8)
    n = int(round(dur / speed * FPS)); k = 0; last = None
    while k < n:
        b = p.stdout.read(sw * sh * 3)
        if len(b) < sw * sh * 3: break
        last = np.frombuffer(b, np.uint8).reshape(sh, sw, 3).copy(); k += 1
        yield last
    while k < n and last is not None:  # pad if the source ran short
        k += 1; yield last.copy()
    p.stdout.close(); p.wait()

def up(fr):
    """720p -> 1080p the same way as master v2: lanczos, light unsharp, +4% contrast and saturation"""
    u = cv2.resize(fr, (W, H), interpolation=cv2.INTER_LANCZOS4).astype(np.float32)
    bl = cv2.GaussianBlur(u, (0, 0), 1.2)
    u = u + 0.45 * (u - bl)
    u = (u - 128) * 1.04 + 128
    g = u.mean(axis=2, keepdims=True); u = g + (u - g) * 1.04
    return np.clip(u, 0, 255).astype(np.uint8)

def kill_pointer(fr):
    """N05 shot B: white mouse arrow near x 930-1030, y 340-420 (720p) -> inpaint"""
    x0, y0, x1, y1 = 925, 335, 1040, 425
    roi = fr[y0:y1, x0:x1]; g = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    m = (g > 225).astype(np.uint8) * 255
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    keep = np.zeros_like(m)
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if 25 <= a <= 600 and h >= 10:
            keep[lab == i] = 255
    if keep.any():
        keep = cv2.dilate(keep, np.ones((7, 7), np.uint8))
        fr[y0:y1, x0:x1] = cv2.inpaint(roi, keep, 5, cv2.INPAINT_TELEA)
    return fr

def kill_yellow(fr, ts=99.0, xmax=760):
    """remove any leftover of the yellow shield badge on the race car (720p frame)"""
    hsv = cv2.cvtColor(fr[:, :xmax], cv2.COLOR_BGR2HSV)
    m = ((hsv[:, :, 0] >= 24) & (hsv[:, :, 0] <= 37) & (hsv[:, :, 1] > 100) & (hsv[:, :, 2] > 50)).astype(np.uint8) * 255
    if ts < 13.0: m[:360, :170] = 0   # the warm work-lamp at the left of the garage reveal
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    if m.sum() < 255 * 6: return fr
    cs, _ = cv2.findContours(cv2.dilate(m, np.ones((5, 5), np.uint8)), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for c in cs:
        x, y, w, h = cv2.boundingRect(c)
        if w * h >= 30: cv2.drawContours(m, [cv2.convexHull(c)], -1, 255, -1)   # fill the badge, black horse included
    m = cv2.dilate(m, np.ones((11, 11), np.uint8))
    fr[:, :xmax] = cv2.inpaint(fr[:, :xmax], m, 6, cv2.INPAINT_TELEA)
    return fr

def kill_tyre_text(fr, xmax=430, box=None, gmax=255, dk=55):
    """small light glyphs on dark rubber (tyre-maker-style sidewall text) -> inpaint.
    box=(x0,y0,x1,y1) limits the search (720p); gmax skips bright white livery lettering"""
    x0, y0, x1, y1 = box if box else (0, 0, xmax, fr.shape[0])
    sub = fr[y0:y1, x0:x1]; g = cv2.cvtColor(sub, cv2.COLOR_BGR2GRAY)
    dark = cv2.blur((g < dk).astype(np.float32), (41, 41))
    sat = cv2.blur(cv2.cvtColor(sub, cv2.COLOR_BGR2HSV)[:, :, 1].astype(np.float32), (31, 31))
    med = cv2.medianBlur(g, 25).astype(np.int16)
    thr = 20 if gmax == 255 else 14
    # rubber is dark and grey: skip red bodywork (saturated) so livery lettering is never touched
    bright = (((g.astype(np.int16) - med) > thr) & (g > 40) & (g < gmax) & (dark > 0.5) & (sat < 70)).astype(np.uint8) * 255
    n, lab, st, _ = cv2.connectedComponentsWithStats(bright)
    m = np.zeros_like(bright)
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if a <= 260 and max(w, h) <= 40: m[lab == i] = 255
    if m.sum() < 255 * 8: return fr
    m = cv2.dilate(m, np.ones((5, 5), np.uint8))
    fr[y0:y1, x0:x1] = cv2.inpaint(sub, m, 4, cv2.INPAINT_TELEA)
    return fr

def unbake_wm(fr):
    """paint out the BYTEFLARE watermark burnt into the v2 master (same art, same place)"""
    h, w = wm_img.shape[:2]; x, y = W - w - 48, 40
    m = np.zeros((H, W), np.uint8)
    m[y:y + h, x:x + w] = (wm_img[:, :, 3] > 20).astype(np.uint8) * 255
    m = cv2.dilate(m, np.ones((5, 5), np.uint8))
    return cv2.inpaint(fr, m, 5, cv2.INPAINT_TELEA)

def kill_engraving(fr):
    """N14b: fake engraved AI lettering on the bright crank journal (720p). The journal lies roughly
    horizontal, so its shading is nearly constant along each row: a horizontal open/close gives the
    clean surface, and small thin deviations (letters) are replaced by it"""
    x0, y0, x1, y1 = 290, 240, 630, 500
    sub = fr[y0:y1, x0:x1]; g = cv2.cvtColor(sub, cv2.COLOR_BGR2GRAY)
    k = np.ones((1, 27), np.uint8)
    bgc = cv2.morphologyEx(cv2.morphologyEx(sub, cv2.MORPH_CLOSE, k), cv2.MORPH_OPEN, k)
    bgo = cv2.morphologyEx(cv2.morphologyEx(sub, cv2.MORPH_OPEN, k), cv2.MORPH_CLOSE, k)
    bg = ((bgc.astype(np.uint16) + bgo) // 2).astype(np.uint8)
    gb = cv2.cvtColor(bg, cv2.COLOR_BGR2GRAY)
    dev = (np.abs(g.astype(np.int16) - gb.astype(np.int16)) > 12) & (gb > 85)
    n, lab, st, _ = cv2.connectedComponentsWithStats(dev.astype(np.uint8))
    m = np.zeros(g.shape, np.uint8)
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if a <= 400 and h <= 18 and w <= 90: m[lab == i] = 255
    if m.sum() < 255 * 6: return fr
    m = cv2.dilate(m, np.ones((3, 5), np.uint8))
    soft = cv2.GaussianBlur(m.astype(np.float32) / 255, (0, 0), 1.0)[..., None]
    fill = cv2.GaussianBlur(bg, (0, 0), 0.8).astype(np.float32)
    fr[y0:y1, x0:x1] = np.clip(sub * (1 - soft) + fill * soft, 0, 255).astype(np.uint8)
    return fr

LAB_LOGO_BOXES = [(696, 126, 742, 190), (788, 248, 880, 288)]   # roundel by the cockpit, squiggle on the engine cover (720p)
def kill_lab_logos(fr):
    """N16b heat-flow render: small white pseudo-logos on the bodywork -> inpaint"""
    for (x0, y0, x1, y1) in LAB_LOGO_BOXES:
        sub = fr[y0:y1, x0:x1]; g = cv2.cvtColor(sub, cv2.COLOR_BGR2GRAY).astype(np.int16)
        med = cv2.medianBlur(g.astype(np.uint8), 21).astype(np.int16)
        m = ((g - med) > 22).astype(np.uint8) * 255
        if m.sum() < 255 * 4: continue
        m = cv2.dilate(m, np.ones((5, 5), np.uint8))
        fr[y0:y1, x0:x1] = cv2.inpaint(sub, m, 5, cv2.INPAINT_TELEA)
    return fr

# ---------------------------------------------------------------- overlays
def lower_third(title, sub):
    L = new_layer(); d = ImageDraw.Draw(L)
    ft, fs = font("Inter-SemiBold.otf", 32), font("Inter-Medium.otf", 25)
    w = max(text_w(d, title, ft, 4), d.textlength(sub, font=fs)) + 52
    x, y = 96, 872
    d.rectangle([x, y, x + w, y + 102], fill=GR + (215,)); d.rectangle([x, y, x + 6, y + 102], fill=RED)
    track_text(d, (x + 26, y + 14), title, ft, WH, 4); d.text((x + 26, y + 60), sub, font=fs, fill=(196, 198, 202))
    return np.array(L)

def title_card(kick, l1, l2, spec, mono, tag=True, big=None):
    L = new_layer(); d = ImageDraw.Draw(L)
    for i in range(460):  # bottom shade for legibility
        d.line([(0, H - 1 - i), (W, H - 1 - i)], fill=(0, 0, 0, int(200 * (1 - i / 460) ** 1.6)))
    # left-side scrim behind the text block so it reads over the busy car
    xs_ = np.clip(1 - np.arange(W) / 1250.0, 0, 1) ** 1.4
    ys_ = np.clip(1 - np.abs(np.arange(H) - 700) / 420.0, 0, 1) ** 0.8
    sa = (xs_[None, :] * ys_[:, None] * 170).astype(np.uint8)
    arr = np.array(L); arr[..., 3] = np.maximum(arr[..., 3], sa); L = Image.fromarray(arr); d = ImageDraw.Draw(L)
    x0 = 120
    if big:
        track_text(d, (x0 - 8, 520), big, font("InterDisplay-Black.otf", 220), RED, 0)
        x0 = 120 + text_w(d, big, font("InterDisplay-Black.otf", 220), 0) + 40
    track_text(d, (x0, 600), kick, font("Inter-SemiBold.otf", 26), GOLD, 5)
    T = font("InterDisplay-Black.otf", 118)
    track_text(d, (x0 - 4, 640), l1, T, WH, -1)
    track_text(d, (x0 - 4, 762), l2, T, GOLD, -1)
    track_text(d, (x0, 912), spec, font("Inter-SemiBold.otf", 26), WH, 4)
    d.rectangle([x0, 960, x0 + 760, 962], fill=RED)
    d.text((x0, 978), mono, font=font("mono:Regular", 22), fill=GREY)
    if tag:
        f = font("Inter-SemiBold.otf", 22); t = "ENGINEERING SPECIAL"; tw = text_w(d, t, f, 5)
        d.rectangle([W - 120 - tw - 36, 64, W - 120, 108], outline=WH + (230,), width=2)
        track_text(d, (W - 120 - tw - 18, 74), t, f, WH, 5)
    return np.array(L)

def end_card():
    L = new_layer(); d = ImageDraw.Draw(L)
    d.rectangle([0, 0, W, H], fill=(0, 0, 0, 120))
    f = font("Inter-ExtraBold.otf", 104); t = "BYTEFLARE"; tw = text_w(d, t, f, 22)
    x = (W - tw) / 2; y = H - 104 - 260
    track_text(d, (x, y), t, f, WH, 22)
    bb = d.textbbox((0, 0), "BYTEFLARE", font=f)
    d.polygon([(x + 40, y + 150), (x + tw - 20, y + 150), (x + tw - 40, y + 160), (x + 20, y + 160)], fill=RED)
    f2 = font("Inter-SemiBold.otf", 26); t2 = "INSIDE THE V12  ·  A BYTEFLARE RACING TECHNICAL DOCUMENTARY"
    track_text(d, ((W - text_w(d, t2, f2, 4)) / 2, y + 190), t2, f2, GOLD, 4)
    return np.array(L)

def math_panel(n_lines_visible):
    L = new_layer(); d = ImageDraw.Draw(L)
    d.rectangle([1130, 170, 1840, 900], fill=GR + (220,)); d.rectangle([1130, 170, 1840, 176], fill=RED)
    track_text(d, (1170, 205), "THE MATHS OF 13,000 RPM", font("Inter-SemiBold.otf", 26), GOLD, 4)
    mo, ms = font("mono:Bold", 40), font("mono:Regular", 26)
    blocks = [
        ("firings per cylinder, per second", "13,000 ÷ 60 ÷ 2 ≈ 108", WH),
        ("the whole engine", "108 × 12 ≈ 1,300 / s", WH),
        ("mean piston speed  v = 2·S·N/60", "≈ 21.7 m/s", CY),
        ("one revolution", "60 s ÷ 13,000 ≈ 4.6 ms", RED),
    ]
    y = 262
    for i, (a, b, c) in enumerate(blocks):
        if i >= n_lines_visible: break
        d.text((1170, y), a, font=ms, fill=GREY); d.text((1170, y + 38), b, font=mo, fill=c); y += 140
    d.text((1170, 860), "4-stroke: each cylinder fires every 2nd revolution · S = 50 mm stroke (illustrative)", font=font("Inter-Medium.otf", 17), fill=(140, 142, 146))
    return np.array(L)

EXPLODED = [((1333, 205), (1500, 130), "INTAKE TRUMPETS", "twelve velocity stacks"),
            ((720, 400), (120, 290), "CAMSHAFT COVERS", "four overhead camshafts"),
            ((1467, 500), (1520, 330), "TWO BANKS OF SIX", "the V in V12"),
            ((600, 650), (120, 520), "EXHAUST PRIMARIES", "equal-length headers"),
            ((1300, 770), (1520, 640), "GEARBOX", "seven forward gears")]
def exploded_layer(k_float):
    L = new_layer(); d = ImageDraw.Draw(L)
    ft, fs = font("Inter-SemiBold.otf", 28), font("Inter-Medium.otf", 22)
    for i, ((ax, ay), (lx, ly), t, s) in enumerate(EXPLODED):
        a = ease(k_float - i)
        if a <= 0: continue
        A = int(255 * a)
        w = max(text_w(d, t, ft, 3), d.textlength(s, font=fs)) + 36
        jx = lx + w if lx < ax else lx; ey = ly + 41
        ex, ey2 = jx + (ax - jx) * a, ey + (ay - ey) * a
        d.line([(jx, ey), (ex, ey2)], fill=WH + (int(230 * a),), width=2)
        if a > 0.95:
            d.ellipse([ax - 7, ay - 7, ax + 7, ay + 7], outline=RED + (255,), width=3); d.ellipse([ax - 3, ay - 3, ax + 3, ay + 3], fill=WH)
        d.rectangle([lx, ly, lx + w, ly + 82], fill=GR + (int(205 * a),)); d.rectangle([lx, ly, lx + 5, ly + 82], fill=RED + (A,))
        track_text(d, (lx + 18, ly + 10), t, ft, WH + (A,), 3); d.text((lx + 18, ly + 48), s, font=fs, fill=(190, 190, 190, A))
    return np.array(L)

def telemetry(tt, dur):
    L = new_layer(); d = ImageDraw.Draw(L)
    d.rounded_rectangle([60, 790, 720, 1040], 18, fill=GR + (210,))
    track_text(d, (90, 810), "BYTEFLARE  01   ·   LIVE", font("Inter-ExtraBold.otf", 22), RED, 4)
    u = tt / dur
    gear = 6 if u < 0.42 else 7
    shift = 0.42
    rpm = (11200 + 1700 * min(1, u / shift)) if u < shift else (10800 + 1900 * min(1, (u - shift) / (1 - shift)))
    spd = 238 + 52 * u
    d.text((90, 845), f"{int(spd)}", font=font("InterDisplay-Black.otf", 96), fill=WH)
    d.text((290, 895), "km/h", font=font("Inter-SemiBold.otf", 26), fill=GREY)
    d.text((430, 845), str(gear), font=font("InterDisplay-Black.otf", 96), fill=GOLD)
    d.text((508, 895), "GEAR", font=font("Inter-SemiBold.otf", 22), fill=GREY)
    d.text((90, 962), f"{int(rpm):,} RPM", font=font("mono:Bold", 22), fill=WH)
    lit = int(24 * (rpm - 9000) / 4200)
    for i in range(24):
        x = 90 + i * 24; c = RED if i >= 20 else (GOLD if i >= 16 else CY)
        d.rectangle([x, 998, x + 18, 1018], fill=(c + (255,)) if i < lit else (50, 54, 58, 255))
    d.text((585, 845), "THR", font=font("mono:Regular", 18), fill=GREY); d.rectangle([595, 872, 615, 1018], fill=(50, 54, 58))
    d.rectangle([595, 880, 615, 1018], fill=(60, 200, 90))
    d.text((640, 845), "BRK", font=font("mono:Regular", 18), fill=GREY); d.rectangle([650, 872, 670, 1018], fill=(50, 54, 58))
    return np.array(L)

# ---- teardown-lab HUD (covers every piece of Gemini's garbled UI) ----
MODULES = ["INTAKE", "VALVETRAIN", "COMBUSTION", "COOLING"]
def lab_static(mod, parts, sel, caption, stats, graph):
    L = new_layer(); d = ImageDraw.Draw(L)
    d.rectangle([0, 0, W, 152], fill=(10, 12, 14, 255)); d.line([(0, 95), (W, 95)], fill=(34, 38, 42), width=1); d.line([(0, 152), (W, 152)], fill=(44, 48, 52), width=2)
    x = track_text(d, (40, 30), "BYTEFLARE", font("Inter-ExtraBold.otf", 30), RED, 5)
    track_text(d, (x + 30, 36), "V12-3500  ·  TEARDOWN LAB", font("Inter-SemiBold.otf", 24), WH, 3)
    for i, t in enumerate(MODULES):
        bx = 1060 + i * 205
        d.rectangle([bx, 28, bx + 190, 68], fill=RED if i == mod else MID)
        d.text((bx + 18, 36), t, font=font("Inter-SemiBold.otf", 22), fill=WH)
    d.text((40, 112), f"MODULE {mod + 1:02d} / 04   ·   {MODULES[mod]}   ·   12 CYLINDERS · 48 VALVES", font=font("mono:Regular", 20), fill=GREY)
    # left parts panel
    d.rectangle([0, 152, 470, 414 if mod != 2 else 470], fill=(10, 12, 14, 255))
    track_text(d, (30, 172), "PARTS", font("Inter-SemiBold.otf", 20), GOLD, 4)
    for j, t in enumerate(parts):
        if j == sel: d.rectangle([24, 205 + j * 42, 28, 231 + j * 42], fill=RED)
        d.text((40, 200 + j * 42), t, font=font("Inter-Medium.otf", 26), fill=WH if j == sel else GREY)
    # right data panel
    d.rectangle([1540, 152, W, 898], fill=(12, 14, 16, 255)); d.rectangle([1540, 152, 1544, 898], fill=RED)
    d.text((1610, 178), graph[0], font=font("Inter-SemiBold.otf", 18), fill=GOLD)
    gx0, gy0, gw, gh = 1610, 222, 280, 170
    d.rectangle([gx0, gy0, gx0 + gw, gy0 + gh], outline=(44, 48, 52))
    for (curve, col) in graph[1]:
        pts = [(gx0 + gw * k / 120, gy0 + gh - gh * curve(k / 120)) for k in range(121)]
        d.line(pts, fill=col, width=3)
    yy = gy0 + gh + 14
    for (lbl, col) in graph[2]:
        d.text((gx0, yy), lbl, font=font("Inter-Medium.otf", 17), fill=col); yy += 24
    yy += 20
    for k_, v in stats:
        d.text((1610, yy), k_, font=font("mono:Regular", 17), fill=(160, 162, 166)); d.text((1610, yy + 22), v, font=font("mono:Bold", 26), fill=WH); yy += 74
    # bottom caption bar + module progress
    d.rectangle([0, 898, W, H], fill=(10, 12, 14, 255)); d.line([(0, 898), (W, 898)], fill=(44, 48, 52), width=2)
    d.text((40, 926), caption, font=font("Inter-SemiBold.otf", 30), fill=WH)
    d.rectangle([40, 1004, 1880, 1009], fill=(44, 48, 52))
    for i, t in enumerate(MODULES):
        d.text((40 + i * 460, 1024), f"{i + 1:02d} {t}", font=font("mono:Regular", 20), fill=WH if i == mod else (130, 132, 136))
    return L

def lab_dynamic(L_static, mod, prog, graph, t):
    L = L_static.copy(); d = ImageDraw.Draw(L)
    d.rectangle([40, 1004, 40 + int(1840 * prog), 1009], fill=RED)
    cx = 40 + int(1840 * prog); d.ellipse([cx - 8, 999, cx + 8, 1015], fill=WH)
    if int(t * 2) % 2 == 0: d.ellipse([1600, 117, 1614, 131], fill=RED)
    d.text((1624, 112), "LIVE  13,000 RPM", font=font("mono:Bold", 20), fill=RED)
    gx0, gy0, gw, gh = 1610, 222, 280, 170
    u = (t * 0.35) % 1.0
    d.line([(gx0 + gw * u, gy0), (gx0 + gw * u, gy0 + gh)], fill=(255, 255, 255, 120), width=1)
    for (curve, col) in graph[1]:
        y = gy0 + gh - gh * curve(u); d.ellipse([gx0 + gw * u - 5, y - 5, gx0 + gw * u + 5, y + 5], fill=col)
    return np.array(L)

def lab_labels(labels, t):
    L = new_layer(); d = ImageDraw.Draw(L)
    any_ = False
    for keys, t_on, a1, a2 in labels:
        a = ease((t - t_on) / 0.25)
        if a <= 0: continue
        any_ = True
        ks = sorted(keys); tt = min(max(t, ks[0]), ks[-1])
        k1 = next(k for k in ks if k >= tt); k0 = max([k for k in ks if k <= tt])
        u = 0 if k1 == k0 else (tt - k0) / (k1 - k0)
        x0, y0, x1, y1 = [(keys[k0][i] * (1 - u) + keys[k1][i] * u) * 1.5 for i in range(4)]
        x0 -= 12; y0 -= 12; y1 += 12; x1 += 42   # extra on the right hides the tail of Gemini's own callout text
        if x0 < 478 and y0 < 424: y1 += 424 - y0; y0 = 424   # stay clear of the PARTS panel
        if y0 + 64 > 890: y0 = 890 - 64   # and of the caption bar
        w = max(x1 - x0, d.textlength(a1, font=font("Inter-SemiBold.otf", 24)) + 34, d.textlength(a2, font=font("Inter-Medium.otf", 19)) + 34)
        d.rectangle([x0, y0, x0 + w, max(y1, y0 + 64)], fill=(12, 14, 16, int(250 * a))); d.rectangle([x0, y0, x0 + 4, max(y1, y0 + 64)], fill=RED + (int(255 * a),))
        d.text((x0 + 16, y0 + 7), a1, font=font("Inter-SemiBold.otf", 24), fill=WH + (int(255 * a),))
        d.text((x0 + 16, y0 + 37), a2, font=font("Inter-Medium.otf", 19), fill=(185, 185, 188, int(255 * a)))
    return np.array(L) if any_ else None

bump = lambda c, w: (lambda u: max(0.0, math.sin(math.pi * (u - c + w / 2) / w)) ** 1.5 if abs(u - c) < w / 2 else 0.0)
GR_INTAKE = ("INTAKE PRESSURE WAVE", [(lambda u: 0.5 + 0.38 * math.sin(2 * math.pi * 3 * u) * math.exp(-1.2 * u), CY)], [("pressure in the trumpet", CY)])
GR_VALVE = ("VALVE LIFT vs CRANK ANGLE", [(bump(0.33, 0.34), RED), (bump(0.62, 0.34), CY)], [("exhaust", RED), ("intake", CY)])
GR_COMB = ("CYLINDER PRESSURE", [(lambda u: 0.06 + 0.88 * math.exp(-((u - 0.5) / 0.07) ** 2) if u >= 0.42 else 0.06 + 0.88 * math.exp(-((u - 0.5) / 0.045) ** 2), GOLD)], [("peak just after top dead centre", GOLD)])
GR_BEAR = ("OIL-FILM PRESSURE", [(lambda u: 0.9 * math.exp(-((u - 0.55) / 0.12) ** 2), GOLD)], [("pressure peak under load", GOLD)])
GR_COOL = ("TEMPERATURES (approx.)", [(lambda u: 0.25 + 0.5 * u if u < 0.6 else 0.55, CY), (lambda u: 0.35 + 0.55 * u if u < 0.6 else 0.68, GOLD)], [("coolant", CY), ("oil", GOLD)])

LAB = {
    "N05a": dict(mod=0, parts=["Intake trumpet", "Fuel injector", "Air runner", "Throttle", "Inlet port"], sel=0,
                 cap="INTAKE  ·  air accelerates through the trumpet; fuel is sprayed into the flow",
                 stats=[("ENGINE SPEED", "13,000 rpm"), ("AIR PER SECOND", "≈ 380 L"), ("INTAKE EVENTS / CYL / s", "108")], graph=GR_INTAKE),
    "N05b": dict(mod=1, parts=["Camshafts ×4", "Cam lobes", "Valve springs", "Titanium valves ×48", "Valve guides"], sel=2,
                 cap="VALVETRAIN  ·  the cam lobe pushes the valve open, the spring snaps it shut",
                 stats=[("ENGINE SPEED", "13,000 rpm"), ("CAM SPEED", "6,500 rpm"), ("OPENINGS / VALVE / s", "108")], graph=GR_VALVE,
                 labels=[  # Gemini's callouts drift as the camera pushes in: keyframed boxes (720p) at t = 6, 7, 8, 9, 9.9
                     ({6: (253, 327, 380, 360), 7: (244, 316, 371, 349), 8: (237, 304, 360, 337), 9: (229, 296, 356, 329), 9.9: (222, 287, 352, 325)}, 5.6, "CAM LOBE", "pushes the valve open"),
                     ({6: (307, 403, 424, 436), 7: (287, 391, 407, 424), 8: (273, 380, 391, 413), 9: (251, 370, 380, 403), 9.9: (242, 358, 370, 397)}, 5.6, "DUAL VALVE SPRINGS", "snap it shut again"),
                     ({6: (331, 480, 469, 513), 7: (311, 469, 451, 503), 8: (287, 459, 429, 492), 9: (263, 448, 411, 481), 9.9: (245, 437, 392, 475)}, 5.6, "TITANIUM VALVE", "light = higher rpm"),
                     ({6: (371, 560, 463, 592), 7: (344, 549, 440, 583), 8: (324, 540, 417, 573), 9: (300, 529, 393, 563), 9.9: (280, 520, 383, 558)}, 5.6, "VALVE GUIDE", "keeps it straight"),
                     ({6: (867, 559, 980, 590), 8: (867, 561, 980, 590), 9.9: (850, 561, 975, 590)}, 5.6, "VALVE LASH", "a tiny running gap")]),

    "N14a": dict(mod=2, parts=["Piston crown", "Piston rings", "Oil jet", "Connecting rod", "Gudgeon pin"], sel=0,
                 cap="COMBUSTION  ·  the flame front drives the piston down; an oil jet cools it from below",
                 stats=[("FIRINGS / CYL / s", "≈ 108"), ("WHOLE ENGINE", "≈ 1,300 / s"), ("MEAN PISTON SPEED", "21.7 m/s")], graph=GR_COMB),
    "N14b": dict(mod=2, parts=["Crankshaft", "Main bearing shell", "Oil film", "Bearing cap", "Oil feed"], sel=2,
                 cap="MAIN BEARING  ·  a film of oil thinner than a hair keeps steel off steel",
                 stats=[("RUNNING CLEARANCE", "≈ 0.04 mm"), ("ONE REVOLUTION", "≈ 4.6 ms"), ("OIL FEED", "pressurised")], graph=GR_BEAR),
    "N16a": dict(mod=3, parts=["Oil circuit", "Coolant circuit", "Water pumps", "Radiators", "Oil tank"], sel=1,
                 cap="FLUIDS  ·  oil (gold) and coolant (blue) carry heat out of the engine",
                 stats=[("FUEL ENERGY → WORK", "< 1/3"), ("THE REST", "heat"), ("COOLANT", "≈ 100 °C")], graph=GR_COOL),
    "N16b": dict(mod=3, parts=["Sidepod inlets", "Radiators", "Engine", "Exhaust", "Diffuser"], sel=1,
                 cap="HEAT FLOW (simulation)  ·  air in through the sidepods, heat out at the back",
                 stats=[("FUEL ENERGY → WORK", "< 1/3"), ("HEAT TO AIR", "radiators"), ("HEAT TO EXHAUST", "gas")], graph=GR_COOL),
}

# ---------------------------------------------------------------- edit decision list
# Each entry is ("clip", path, t0, t1, opts) | ("hold", path, t, dur, opts) | ("card", path, t, dur, opts)
# opts: tin = transition INTO this item: ("cut",) ("fade",n) ("black",n) ("wipe",n)
#       caps = [(src_t_in, src_t_out, title, sub)]  wm = watermark  lab = key  big1080 = source already 1080p
N13, N18, N09, N11 = CLEAN + "N13.mp4", CLEAN + "N18.mp4", CLEAN + "N09.mp4", CLEAN + "N11.mp4"
N05, N14, N16 = RAW + "N05.mp4", RAW + "N14.mp4", RAW + "N16.mp4"
N18R = SP + "/clean/N18_rev.mp4"

EDL = [
    # ---- cold open: the race car on track
    ("clip", N13, 5.40, 7.00, dict(tin=("black", 10), wm=True, tele=True, speed=0.6)),   # side-on pass only, slow motion (head-on part had broken lettering)
    # ---- arrival: the garage, lights on; title card
    ("clip", N18, 2.30, 12.50, dict(tin=("black", 12), wm="late", title=True)),
    # ---- chapter 1 card, then master v2 kept whole
    ("card", V2, 0.0, 3.5, dict(tin=("fade", 12), big1080=True, card=("01", "CHAPTER ONE", "THE PROTOTYPE", "TEARDOWN"))),
    ("clip", V2, 0.00, 32.00, dict(tin=("fade", 12), big1080=True, caps=[
        (2.6, 7.2, "BODYWORK", "the carbon skin lifts away"), (12.6, 17.2, "V12 + GEARBOX", "one rigid unit, lifted out"),
        (23.8, 28.6, "INTAKE", "air rushes into twelve trumpets")])),
    ("hold", V2, 32.00, 8.0, dict(tin=("cut",), big1080=True, exploded=True)),
    ("clip", V2, 32.00, 40.50, dict(tin=("cut",), big1080=True, caps=[(33.6, 38.6, "VALVETRAIN", "48 valves, four camshafts")])),
    ("clip", N05, 0.30, 4.40, dict(tin=("cut",), lab="N05a")),
    ("clip", N05, 5.60, 10.00, dict(tin=("wipe", 9), lab="N05b", ptr=True)),
    ("clip", V2, 40.50, 52.60, dict(tin=("cut",), big1080=True, caps=[(41.4, 46.4, "PISTONS", "forged aluminium, driven by every firing")])),
    ("hold", V2, 52.60, 7.0, dict(tin=("cut",), big1080=True, math=True)),
    ("clip", V2, 52.60, 57.00, dict(tin=("cut",), big1080=True, caps=[(52.8, 56.8, "COMBUSTION", "1,300 firings every second")])),
    ("clip", N14, 0.00, 4.40, dict(tin=("fade", 8), lab="N14a")),
    # N14 6.4-10.0 (main-bearing close-up) dropped: Gemini engraved garbled lettering on the rotating journal
    ("clip", V2, 57.60, 105.30, dict(tin=("fade", 10), big1080=True, caps=[
        (58.4, 62.6, "EXHAUST", "spent gas pulses out of the headers"), (69.8, 74.2, "CRANKSHAFT", "twists under every firing"),
        (75.0, 78.2, "CLUTCH", "connects engine and gearbox"), (79.0, 82.4, "GEARBOX", "seven forward gears"),
        (83.0, 86.6, "DRIVESHAFTS", "power out to the rear wheels"), (88.8, 92.6, "RADIATORS", "water and oil shed their heat"),
        (99.0, 103.6, "AIRFLOW", "air cools, feeds and presses the car down")])),
    ("clip", N16, 0.30, 4.40, dict(tin=("black", 10), lab="N16a")),
    ("clip", N16, 5.60, 10.00, dict(tin=("wipe", 9), lab="N16b", roundel=True)),
    ("clip", V2, 105.40, 109.30, dict(tin=("black", 10), big1080=True)),
    # ---- chapter 2: the race-spec car, closer
    ("card", N18, 12.50, 3.5, dict(tin=("black", 12), card=("02", "CHAPTER TWO", "THE RACE CAR", "CLOSER"))),
    ("clip", N18, 15.60, 20.50, dict(tin=("fade", 12), wm=True, speed=0.75, caps=[
        (15.9, 20.2, "BYTEFLARE 01", "race-spec chassis, V12 behind the driver")])),
    # N18 20.5-40, N09, N11 and the reassembly are left out: Gemini drew an 8-trumpet, single-row engine there, not a V12
    ("clip", N13, 0.00, 2.35, dict(tin=("black", 10), wm=True)),
    ("hold", N13, 2.30, 5.5, dict(tin=("cut",), endcard=True)),
]

def item_frames(it):
    k, p, a, b, o = it
    return int(round((b - a) / o.get("speed", 1.0) * FPS)) if k == "clip" else int(round(b * FPS))

# ---------------------------------------------------------------- render
def prep_reverse():
    if not os.path.exists(N18R):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "19.5", "-t", "11.3", "-i", N18, "-vf", "reverse", "-an",
                        "-c:v", "libx264", "-crf", "10", "-preset", "fast", N18R], check=True)

def frames_of(it, idx):
    k, p, a, b, o = it
    big = o.get("big1080")
    size = (W, H) if big else (1280, 720)
    if k == "clip":
        n = item_frames(it)
        sp = o.get("speed", 1.0)
        for j, fr in enumerate(decode(p, a, b - a, size, speed=sp)):
            if o.get("ptr"): fr = kill_pointer(fr)
            ts_ = a + j * sp / FPS
            if p == N18:
                fr = kill_yellow(fr, ts_)
                if 19.0 <= ts_ <= 31.0: fr = kill_tyre_text(fr)
                if 3.0 <= ts_ <= 19.0: fr = kill_tyre_text(fr, box=(0, 250, 1280, 620), gmax=130)
                if ts_ >= 15.0: fr = kill_tyre_text(fr, box=(150, 250, 520, 720), dk=100); fr = kill_tyre_text(fr, box=(1080, 300, 1280, 640))
            elif p == N18R: fr = kill_tyre_text(kill_yellow(fr))
            elif p == N13 and ts_ < 3.0: fr = kill_tyre_text(fr, box=(820, 360, 1010, 640), gmax=130)
            if o.get("crank"): fr = kill_engraving(fr)
            if o.get("roundel"): fr = kill_lab_logos(fr)
            yield (fr if big else up(fr)), j, n
    else:
        fr0 = next(decode(p, a, 1.0 / FPS + 0.01, size))
        if p == N13 and a < 3.0: fr0 = kill_tyre_text(fr0, box=(820, 360, 1010, 640), gmax=130)
        fr0 = fr0 if big else up(fr0)
        baked = (p == V2)
        if baked: fr0 = unbake_wm(fr0)   # v2 has the watermark burnt in: remove it, re-stamp after the zoom
        n = item_frames(it); rng = np.random.default_rng(7)
        for j in range(n):
            x_ = j / max(1, n - 1)
            # push in, then ease back to 1.0 so the next shot continues without a size snap
            s = 1.0 + 0.035 * (ease(x_ / 0.6) if x_ < 0.6 else 1 - ease((x_ - 0.6) / 0.4)) if (k == "hold" and not o.get("exploded")) else (1.0 if k == "hold" else 1.0 + 0.02 * j / n)
            M = cv2.getRotationMatrix2D((W / 2, H / 2), 0, s)
            fr = cv2.warpAffine(fr0, M, (W, H), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REFLECT)
            if k == "card": fr = (fr * 0.42).astype(np.uint8)
            noise = rng.normal(0, 2.2, (H // 2, W // 2, 1)).astype(np.float32)
            fr = np.clip(fr + cv2.resize(noise, (W, H))[:, :, None], 0, 255).astype(np.uint8)
            if baked and k == "hold": put_wm(fr)
            yield fr, j, n

caps_cache = {}
def decorate(fr, it, j, n):
    k, p, a, b, o = it
    t = j / FPS                      # local time
    ts = a + t * o.get("speed", 1.0) if k == "clip" else a  # source time
    if o.get("lab"):
        key = o["lab"]; spec = LAB[key]
        if key not in caps_cache:
            caps_cache[key] = lab_static(spec["mod"], spec["parts"], spec["sel"], spec["cap"], spec["stats"], spec["graph"])
        prog = (spec["mod"] + (0.5 if key.endswith("b") else 0.0) + 0.5 * j / max(1, n)) / 4
        if spec.get("labels"):
            ll = lab_labels(spec["labels"], ts)
            if ll is not None: blend_rgba(fr, ll)
        blend_rgba(fr, lab_dynamic(caps_cache[key], spec["mod"], prog, spec["graph"], ts))
        return fr
    for (c0, c1, ti, su) in o.get("caps", []):
        if c0 - 0.4 <= ts <= c1 + 0.4:
            ck = (ti, su)
            if ck not in caps_cache: caps_cache[ck] = lower_third(ti, su)
            a_ = ease((ts - c0) / 0.4) * ease((c1 - ts) / 0.4)
            if a_ > 0:
                L = caps_cache[ck]
                if a_ < 1:  # slide in from the left while fading
                    L = np.roll(L, -int(40 * (1 - a_)), axis=1)
                blend_rgba(fr, L, a_)
    if o.get("tele"):
        blend_rgba(fr, telemetry(t, n / FPS), ease(t / 0.5) * ease((n / FPS - t) / 0.3))
    if o.get("title"):
        if "title" not in caps_cache:
            caps_cache["title"] = title_card("BYTEFLARE RACING  |  TECHNICAL DOCUMENTARY", "INSIDE THE", "V12",
                                             "3.5L V12  •  13,000 RPM  •  820 HP  •  100% DISASSEMBLED", "UNIT: V12-3500 // CHASSIS: 01")
        blend_rgba(fr, caps_cache["title"], ease((t - 1.2) / 0.8) * ease((8.6 - t) / 0.8))
    if o.get("card"):
        num, kick, l1, l2 = o["card"]; ck = ("card", num)
        if ck not in caps_cache:
            caps_cache[ck] = title_card(kick, l1, l2, "3.5L V12  •  13,000 RPM  •  820 HP", "UNIT: V12-3500 // CHASSIS: 01", tag=False, big=num)
        blend_rgba(fr, caps_cache[ck], ease(t / 0.4) * ease((n / FPS - t) / 0.35))
    if o.get("math"):
        vis = 1 + int(max(0, t - 0.6) / 1.2)
        blend_rgba(fr, math_panel(min(4, vis)), ease((t - 0.2) / 0.5) * ease((n / FPS - t) / 0.4))
    if o.get("exploded"):
        blend_rgba(fr, exploded_layer((t - 0.3) / 0.55), ease((n / FPS - t) / 0.5))
    if o.get("endcard"):
        if "end" not in caps_cache: caps_cache["end"] = end_card()
        blend_rgba(fr, caps_cache["end"], ease((t - 0.2) / 0.8))
        if t > n / FPS - 0.9: fr[:] = (fr * max(0.0, (n / FPS - t) / 0.9)).astype(np.uint8)
    wm = o.get("wm")
    if wm:
        if wm == "late": a_ = ease((t - 9.2) / 0.8)
        else: a_ = 1.0
        if o.get("tele"): a_ = 1.0
        put_wm(fr, a_)
    return fr

def main():
    pass  # reassembly (N18_rev) no longer used
    # timeline: start frame of each item (transitions with overlap shorten the timeline)
    starts, T = [], 0
    for it in EDL:
        tin = it[4]["tin"]
        if tin[0] in ("fade", "wipe") and starts: T -= tin[1]
        starts.append(T); T += item_frames(it)
    total = T
    if PREVIEW: total = min(total, int(PREVIEW * FPS))
    print("total %.2f s, %d frames" % (T / FPS, T))
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", OUT + ".video.mp4"], stdin=subprocess.PIPE)
    written = 0; prev_tail = []
    edl_log = []
    for ii, it in enumerate(EDL):
        tin = it[4]["tin"]; n_ov = tin[1] if tin[0] in ("fade", "wipe") and ii > 0 else 0
        nb = tin[1] if tin[0] == "black" else 0
        n_it = item_frames(it)
        nxt = EDL[ii + 1][4]["tin"] if ii + 1 < len(EDL) else ("cut",)
        nb_out = nxt[1] if nxt[0] == "black" else 0
        n_keep = nxt[1] if nxt[0] in ("fade", "wipe") else 0
        edl_log.append(dict(i=ii, kind=it[0], src=os.path.basename(it[1]), t0=it[2], t1=it[3], start=round(starts[ii] / FPS, 2), frames=n_it, tin=list(tin)))
        cur_tail = []
        for fr, j, n in frames_of(it, ii):
            if written >= total: break
            fr = decorate(fr, it, j, n)
            if j < nb: fr = (fr * ease((j + 1) / (nb + 1))).astype(np.uint8)
            if n - j <= nb_out: fr = (fr * ease((n - j) / (nb_out + 1))).astype(np.uint8)
            if j < n_ov and j < len(prev_tail):
                prev = prev_tail[j]
                if tin[0] == "fade":
                    a = ease((j + 1) / (n_ov + 1)); fr = cv2.addWeighted(prev, 1 - a, fr, a, 0)
                else:  # wipe: red scan line sweeps left to right over the render area
                    xw = int(470 + (1585 - 470) * (j + 1) / (n_ov + 1))
                    # HUD bars crossfade; only the render area between them is wiped
                    a_ = ease((j + 1) / (n_ov + 1))
                    mix = cv2.addWeighted(prev, 1 - a_, fr, a_, 0); mix[152:898] = prev[152:898]
                    mix[152:898, :xw] = fr[152:898, :xw]
                    mix[152:898, :470] = cv2.addWeighted(prev[152:898, :470], 1 - a_, fr[152:898, :470], a_, 0)
                    mix[152:898, 1540:] = cv2.addWeighted(prev[152:898, 1540:], 1 - a_, fr[152:898, 1540:], a_, 0)
                    glow = mix[152:898, max(0, xw - 40):xw].astype(np.float32); glow[:, :, 2] = np.minimum(255, glow[:, :, 2] * 1.25)
                    mix[152:898, max(0, xw - 40):xw] = glow.astype(np.uint8)
                    mix[152:898, max(0, xw - 3):xw + 3] = (44, 23, 227); fr = mix
            if j >= n - n_keep:
                cur_tail.append(fr); continue
            enc.stdin.write(fr.tobytes()); written += 1
        prev_tail = cur_tail
        print("item %d done, written %d" % (ii, written), flush=True)
        if written >= total: break
    for fr in prev_tail:
        enc.stdin.write(fr.tobytes()); written += 1
    enc.stdin.close(); enc.wait()
    json.dump(dict(total_s=T / FPS, items=edl_log), open(OUT + ".edl.json", "w"), indent=1)
    build_audio(starts, T if not PREVIEW else total)
    a = OUT + ".mix.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", OUT + ".video.mp4", "-i", a, "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-shortest", OUT], check=True)

# ---------------------------------------------------------------- sound
def read_audio(path, t0, dur, tempo=1.0):
    af = ["-af", f"atempo={tempo}"] if tempo != 1.0 else []
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0, t0):.4f}", "-t", f"{dur:.4f}", "-i", path, "-vn"] + af + ["-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    dur = dur / tempo
    x = np.frombuffer(r.stdout, np.float32).reshape(-1, 2).copy()
    n = int(round(dur * SR))
    if len(x) < n: x = np.vstack([x, np.zeros((n - len(x), 2), np.float32)])
    if t0 < 0: x = np.vstack([np.zeros((int(-t0 * SR), 2), np.float32), x])[:n]
    return x[:n]

def lp(x, fc):
    a = math.exp(-2 * math.pi * fc / SR); y = np.empty_like(x); s = np.zeros(x.shape[1:], np.float32)
    for i in range(len(x)): s = (1 - a) * x[i] + a * s; y[i] = s
    return y

def whoosh(dur=1.1, peak=0.65):
    n = int(dur * SR); t = np.arange(n) / SR
    noise = np.random.default_rng(3).normal(0, 1, (n, 2))
    F = np.fft.rfft(noise, axis=0); fr = np.fft.rfftfreq(n, 1 / SR)
    F *= (((fr > 300) & (fr < 4000)) * 1.0)[:, None]
    bp = np.fft.irfft(F, n, axis=0); bp /= (np.abs(bp).max() + 1e-9)
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 2 * np.exp(-1.2 * t)
    return (bp * env[:, None] * 0.35 * peak).astype(np.float32)

def sub_hit(dur=1.6, f=46):
    t = np.arange(int(dur * SR)) / SR
    s = np.sin(2 * np.pi * f * t * (1 - 0.15 * t)) * np.exp(-2.6 * t) * 0.5
    return np.stack([s, s], 1).astype(np.float32)

def drone(dur, base=55):
    t = np.arange(int(dur * SR)) / SR
    s = sum(np.sin(2 * np.pi * base * m * t + ph) * w for m, ph, w in [(1, 0, .5), (1.5, 1.3, .22), (2, 0.4, .18), (3.01, 2, .06)])
    env = np.minimum(1, t / 1.2) * np.minimum(1, (dur - t) / 1.0)
    s = s * env * 0.11
    return np.stack([s, s * 0.97], 1).astype(np.float32)

def sting(dur=5.5):
    t = np.arange(int(dur * SR)) / SR
    chord = sum(np.tanh(1.6 * np.sin(2 * np.pi * f * t)) for f in (55, 82.4, 110, 164.8)) / 4
    env = (1 - np.exp(-t / 0.05)) * np.exp(-t / 2.4)
    sub = np.sin(2 * np.pi * 41 * t) * np.exp(-t / 1.6)
    s = (0.32 * chord * env + 0.45 * sub * np.exp(-t / 1.6))
    s = lp(np.stack([s, s], 1).astype(np.float32), 2500)
    return s * np.minimum(1, (dur - t) / 1.2)[:, None]

def build_audio(starts, total_frames):
    N = int(total_frames / FPS * SR) + SR
    mix = np.zeros((N, 2), np.float32)
    PAD = 0.12
    def place(x, t_out, gain=1.0):
        i0 = int(t_out * SR)
        if i0 < 0: x = x[-i0:]; i0 = 0
        i1 = min(N, i0 + len(x)); mix[i0:i1] += x[:i1 - i0] * gain
    for ii, it in enumerate(EDL):
        k, p, a, b, o = it
        t_out = starts[ii] / FPS
        n_s = item_frames(it) / FPS
        if k == "clip":
            src = p if p != N18R else N18
            a_src, b_src = (19.5, 30.8) if p == N18R else (a, b)
            x = read_audio(src, a_src - PAD, (b_src - a_src) + 2 * PAD, tempo=o.get("speed", 1.0))
            fl = int(2 * PAD * SR); ramp = np.sin(np.linspace(0, np.pi / 2, fl)) ** 1
            x[:fl] *= ramp[:, None]; x[-fl:] *= ramp[::-1, None]
            g = 0.8 if o.get("lab") else 1.0
            # even out clip levels: quiet generator audio is lifted (bounded), loud clips trimmed
            rms = float(np.sqrt(np.mean(x ** 2)) + 1e-6)
            g *= float(np.clip(0.06 / rms, 0.5, 3.2))
            if p == N13 and a < 3.0:   # burnout into the ending: ease in, don't jump
                fi = int(0.6 * SR); x[:fi] *= np.linspace(0, 1, fi)[:, None] ** 2; g *= 0.75
            place(x, t_out - PAD, g)
            if o.get("lab") and LAB[o["lab"]]["mod"] >= 0 and it[4]["tin"][0] != "wipe": place(whoosh(0.9, 0.5), t_out - 0.35)
            if it[4]["tin"][0] == "wipe": place(whoosh(0.6, 0.35), t_out - 0.25)
            if o.get("title"): place(drone(9.0, 49), t_out + 0.6, 0.9); place(sub_hit(2.0, 41), t_out + 1.15, 0.8)
        elif k == "hold":
            if o.get("endcard"):
                place(sting(n_s + 0.4), t_out - 0.1, 0.9)
            else:
                # carry the room: a quiet drone plus the source's tail, ducked
                place(drone(n_s + 0.6, 55 if o.get("math") else 49), t_out - 0.3, 1.0)
                tail = read_audio(p, a - 0.5, 1.0) * np.linspace(1, 0, SR)[:, None]
                place(tail, t_out, 0.5)
                place(whoosh(0.8, 0.35), t_out - 0.2)
        elif k == "card":
            place(whoosh(1.2, 0.7), t_out - 0.5); place(sub_hit(1.8, 44), t_out + 0.05, 0.9); place(drone(n_s + 0.8, 49), t_out, 0.8)
    # a low room bed under chapter two and the ending, so nothing drops to silence
    c2 = next(ii for ii, it in enumerate(EDL) if it[0] == "card" and it[4]["card"][0] == "02")
    t_c2 = starts[c2] / FPS; t_end = total_frames / FPS
    bed = drone(t_end - t_c2, 49) * 0.5
    tb = np.arange(len(bed)) / SR
    bed *= (0.8 + 0.2 * np.sin(2 * np.pi * 0.07 * tb))[:, None]
    nz = np.random.default_rng(3).normal(0, 1, (len(bed), 2))
    Fz = np.fft.rfft(nz, axis=0); fz = np.fft.rfftfreq(len(nz), 1 / SR)
    room = np.fft.irfft(Fz / (1 + (fz / 320.0) ** 2)[:, None], n=len(nz), axis=0).astype(np.float32)
    room *= 0.012 / (np.sqrt(np.mean(room ** 2)) + 1e-9)
    bed += room * np.minimum(1, tb / 1.5)[:, None]
    fo = int(1.5 * SR); bed[-fo:] *= np.linspace(1, 0, fo)[:, None]
    place(bed, t_c2)
    mix = mix[:int(total_frames / FPS * SR)]
    # gentle 17 kHz lowpass + soft clip, then two-pass loudnorm to -16 LUFS, TP -1.5
    tmp = OUT + ".pre.wav"
    with wave.open(tmp, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(np.tanh(mix * 0.9) * 0.95, -1, 1) * 32767).astype(np.int16).tobytes())
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", tmp, "-af", "lowpass=f=17000,acompressor=threshold=0.1:ratio=3:attack=15:release=250:makeup=1,loudnorm=I=-15:TP=-1.5:LRA=9:print_format=json", "-f", "null", "-"], capture_output=True, text=True)
    js = r.stderr[r.stderr.rindex("{"):r.stderr.rindex("}") + 1]; m = json.loads(js)
    af = ("lowpass=f=17000,acompressor=threshold=0.1:ratio=3:attack=15:release=250:makeup=1,loudnorm=I=-15:TP=-1.5:LRA=9:measured_I={input_i}:measured_TP={input_tp}:measured_LRA={input_lra}:"
          "measured_thresh={input_thresh}:offset={target_offset}:linear=true,afade=t=in:d=0.05,alimiter=limit=0.74:level=false").format(**m)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-af", af, "-ar", str(SR), OUT + ".mix.wav"], check=True)
    # sound bed for the narration mix
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", OUT + ".mix.wav", "-c:a", "flac", OUT[:-4] + "-sfx-bed.flac"], check=True)

if __name__ == "__main__":
    main()
