#!/usr/bin/env python3
"""BYTEFLARE · INSIDE THE V12, deep-dive edit v3 (picture plus sound bed, no narration yet).

    python3 build_v3.py <out.mp4> [--preview SECONDS]

Built only from the owner's footage, in the order the scene verifier recommended (verify-v3/REPORT.md):
  - opening: the race car's garage reveal (native livery) and a burnout in the garage, no racing
  - chapter 1: master v2's original bodywork split, kept as it is, then the teardown chapters
  - shots with a wrong engine (inline-4 / 4-piston cutaways) or real-brand marks are left out
  - sharper 720p -> 1080p upscale (lanczos + contrast-adaptive sharpening) before any overlay;
    the cropped lab close-ups were upscaled with Real-ESRGAN (general x4v3)
  - telemetry only in the corners, only while the engine runs (corner_hud.py)
"""
import sys, os, subprocess, math, json, wave
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import corner_hud

SP = "/tmp/claude-0/s/199483887476/scratchpad/deep"
CL = "/tmp/claude-0/s/199483887476/scratchpad/clips/clean/"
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
HD_SRC = set()   # sources already at 1080p
def decode(path, t0, dur, speed=1.0):
    vf = []
    if speed != 1.0:   # slow motion is interpolated at the source size, before the upscale
        vf.append(f"minterpolate=fps={FPS / speed:.3f}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1,setpts=PTS/{speed}")
    if path not in HD_SRC:
        vf.append("hqdn3d=1:1:2:2,scale=1920:1080:flags=lanczos+accurate_rnd+full_chroma_int,cas=0.55")
    args = ["ffmpeg", "-v", "error", "-ss", f"{t0:.4f}", "-t", f"{dur:.4f}", "-i", path]
    if vf: args += ["-vf", ",".join(vf)]
    args += ["-r", str(FPS), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    p = subprocess.Popen(args, stdout=subprocess.PIPE, bufsize=10 ** 8)
    n = int(round(dur / speed * FPS)); k = 0; last = None
    while k < n:
        b = p.stdout.read(W * H * 3)
        if len(b) < W * H * 3: break
        last = np.frombuffer(b, np.uint8).reshape(H, W, 3).copy(); k += 1
        yield last
    while k < n and last is not None:
        k += 1; yield last.copy()
    p.stdout.close(); p.wait()

def unbake_wm(fr):
    """paint out the BYTEFLARE watermark burnt into the v2 master (same art, same place)"""
    h, w = wm_img.shape[:2]; x, y = W - w - 48, 40
    m = np.zeros((H, W), np.uint8)
    m[y:y + h, x:x + w] = (wm_img[:, :, 3] > 20).astype(np.uint8) * 255
    m = cv2.dilate(m, np.ones((5, 5), np.uint8))
    return cv2.inpaint(fr, m, 5, cv2.INPAINT_TELEA)

# ---------------------------------------------------------------- overlays
def lower_third(title, sub, x=96):
    L = new_layer(); d = ImageDraw.Draw(L)
    ft, fs = font("Inter-SemiBold.otf", 32), font("Inter-Medium.otf", 25)
    w = max(text_w(d, title, ft, 4), d.textlength(sub, font=fs)) + 52
    y = 872
    d.rectangle([x, y, x + w, y + 102], fill=GR + (215,)); d.rectangle([x, y, x + 6, y + 102], fill=RED)
    track_text(d, (x + 26, y + 14), title, ft, WH, 4); d.text((x + 26, y + 60), sub, font=fs, fill=(196, 198, 202))
    return np.array(L)

def title_card(kick, l1, l2, spec, mono, tag=True, big=None, yo=0):
    L = new_layer(); d = ImageDraw.Draw(L)
    for i in (range(460) if yo == 0 else ()):  # bottom shade for legibility
        d.line([(0, H - 1 - i), (W, H - 1 - i)], fill=(0, 0, 0, int(200 * (1 - i / 460) ** 1.6)))
    # left-side scrim behind the text block so it reads over the busy car
    xs_ = np.clip(1 - np.arange(W) / 1250.0, 0, 1) ** 1.4
    ys_ = np.clip(1 - np.abs(np.arange(H) - (700 + yo)) / 420.0, 0, 1) ** 0.8
    sa = (xs_[None, :] * ys_[:, None] * 170).astype(np.uint8)
    arr = np.array(L); arr[..., 3] = np.maximum(arr[..., 3], sa); L = Image.fromarray(arr); d = ImageDraw.Draw(L)
    x0 = 120
    if big:
        track_text(d, (x0 - 8, 520 + yo), big, font("InterDisplay-Black.otf", 220), RED, 0)
        x0 = 120 + text_w(d, big, font("InterDisplay-Black.otf", 220), 0) + 40
    track_text(d, (x0, 600 + yo), kick, font("Inter-SemiBold.otf", 26), GOLD, 5)
    T = font("InterDisplay-Black.otf", 118)
    track_text(d, (x0 - 4, 640 + yo), l1, T, WH, -1)
    track_text(d, (x0 - 4, 762 + yo), l2, T, GOLD, -1)
    track_text(d, (x0, 912 + yo), spec, font("Inter-SemiBold.otf", 26 if yo == 0 else 21), WH, 4 if yo == 0 else 2)
    d.rectangle([x0, 960 + yo, x0 + (760 if yo == 0 else 620), 962 + yo], fill=RED)
    d.text((x0, 978 + yo), mono, font=font("mono:Regular", 22), fill=GREY)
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


# ---------------------------------------------------------------- labelled holds
def label_layer(labels, k_float, scale=1.0):
    """labels: [((ax, ay), (lx, ly), title, sub)] in 1080p frame coords before the hold's zoom; the anchor follows the zoom"""
    L = new_layer(); d = ImageDraw.Draw(L)
    ft, fs = font("Inter-SemiBold.otf", 28), font("Inter-Medium.otf", 22)
    for i, ((ax, ay), (lx, ly), t, s) in enumerate(labels):
        a = ease(k_float - i * 0.8)
        if a <= 0: continue
        ax, ay = W / 2 + (ax - W / 2) * scale, H / 2 + (ay - H / 2) * scale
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

# V2 6.5 s: the car split open, the V12 in the chassis with both rows of six trumpets visible
REVEAL_LABELS = [((1125, 505), (1330, 392), "TWELVE INTAKE TRUMPETS", "two rows of six, one per cylinder"),
                 ((1000, 735), (250, 900), "EXHAUST HEADERS", "equal-length primaries"),
                 ((1420, 640), (1360, 900), "GEARBOX", "bolted straight to the engine"),
                 ((700, 560), (130, 410), "CARBON MONOCOQUE", "the driver's survival cell")]

# ---------------------------------------------------------------- sources
D = SP + "/clean/"
N03, N13 = D + "N03_s.mp4", D + "N13.mp4"
A, C, E_, J = CL + "A.mp4", CL + "C.mp4", CL + "E.mp4", CL + "J.mp4"
N05H, N14H = SP + "/hd/N05_hd.mp4", SP + "/hd/N14_hd.mp4"
N03H, N13H = SP + "/hd/N03_hd.mp4", SP + "/hd/N13_hd.mp4"     # opening and ending, Real-ESRGAN upscales of N03 0-4.75 / N13 0-7.75
HD_SRC.update([V2, N05H, N14H, N03H, N13H])
AUDIO_OF = {N05H: D + "N05_s.mp4", N14H: D + "N14_s.mp4", N03H: N03, N13H: N13}
LAB_HD = {N05H, N14H}
TEL_RUN = dict(gear="N", oil=(96, 118), water=(84, 98))

# ---------------------------------------------------------------- edit decision list
# ("clip", path, t0, t1, opts) | ("hold", path, t, dur, opts) | ("card", path, t, dur, opts)
# tin: ("cut",) ("fade", n) ("black", n); caps: [(src_t_in, src_t_out, title, sub)]
# tele: corner telemetry while the engine runs: rpm=(start, end) over the item, thr=(start, end)
EDL = [
    # ---- opening: the race car is revealed in the garage (native BYTEFLARE livery), then it fires up. No racing.
    # ends at 2.75 s: from 3.0 s the front tyre shows tyre-maker-style sidewall lettering (verifier v3c)
    ("clip", N03H, 0.00, 2.75, dict(tin=("black", 14), speed=0.4, wm="late", title=(1.8, 6.6))),
    ("hold", N03H, 2.72, 3.0, dict(tin=("cut",), wm=True, hcaps=("BYTEFLARE RACING  01", "the race car: a 3.5-litre V12 behind the driver"))),
    ("clip", N13H, 0.00, 1.25, dict(tin=("cut",), speed=0.5, wm=True, tele=dict(rpm=(4200, 11800), gear="N", thr=(0.3, 1.0)))),
    # ---- chapter 1: the owner's original bodywork split (master v2), slowed, then a labelled hold on the V12
    ("card", V2, 0.0, 4.0, dict(tin=("black", 12), card=("01", "CHAPTER ONE", "THE", "TEARDOWN"))),
    ("clip", V2, 0.00, 6.50, dict(tin=("fade", 12), speed=0.5, caps=[(0.5, 2.5, "THE CHASSIS", "carbon fibre, red over black"), (3.0, 6.3, "BODYWORK", "the carbon skin lifts away")])),
    ("hold", V2, 6.50, 12.0, dict(tin=("cut",), labels=REVEAL_LABELS)),
    # split at the master's own hard cut (9.6 s) so the slow motion never blends across it
    ("clip", V2, 6.50, 8.80, dict(tin=("cut",), speed=0.5)),   # flames rise from the trumpets after 8.9 s
    ("clip", V2, 9.62, 20.40, dict(tin=("cut",), speed=0.5, caps=[(10.6, 15.0, "ENGINE + GEARBOX", "one rigid unit, lifted out of the car")])),
    # ---- chapter 2: breathing
    ("card", N05H, 2.0, 3.5, dict(tin=("black", 10), card=("02", "CHAPTER TWO", "HOW IT", "BREATHES"))),
    # A 10.95-14 dropped: only ten trumpets (reads as a V10)
    ("clip", N05H, 0.30, 4.40, dict(tin=("fade", 10), speed=0.5, caps=[(0.6, 4.1, "INTAKE TRUMPET", "shaped to speed the air up; fuel sprays into the flow")])),
    # A 26.4-28.6 dropped: one cam across an eight-trumpet engine contradicts the caption
    # ---- chapter 3: fire
    ("card", C, 0.4, 3.5, dict(tin=("black", 10), card=("03", "CHAPTER THREE", "THE", "FIRE"))),
    ("clip", N14H, 0.00, 2.10, dict(tin=("fade", 10), speed=0.5, caps=[(0.3, 2.0, "COMBUSTION", "the flame front drives the piston down")])),
    ("clip", C, 0.00, 4.10, dict(tin=("fade", 10), speed=0.75, wm=True, tele=dict(rpm=(3800, 12400), thr=(0.25, 1.0), **TEL_RUN),
                                  caps=[(0.6, 4.0, "FIRING", "every cylinder fires once every two turns")])),
    # N14 from 5.0 s: Gemini engraved garbled lettering on the crank journal and a cursor appears: only the clean rod shot is used
    ("clip", N14H, 3.60, 4.60, dict(tin=("fade", 10), speed=0.4, caps=[(3.7, 4.5, "CONNECTING ROD", "the push becomes a twist")])),
    # C 14.5-18 dropped: headers below the cylinders, inline-six look
    # ---- chapter 4: drive
    ("card", C, 21.0, 3.5, dict(tin=("black", 10), card=("04", "CHAPTER FOUR", "THE", "DRIVE"))),
    ("clip", C, 20.00, 24.20, dict(tin=("fade", 10), speed=0.5, caps=[(20.4, 24.0, "CLUTCH AND GEARBOX", "seven forward gears")])),
    ("clip", C, 25.80, 29.90, dict(tin=("fade", 12), speed=0.5, caps=[(26.2, 29.7, "DRIVESHAFTS", "power out to the rear wheels")])),
    # ---- chapter 5: heat
    ("card", E_, 32.5, 3.5, dict(tin=("black", 10), card=("05", "CHAPTER FIVE", "THE", "HEAT"))),
    ("clip", E_, 31.90, 34.40, dict(tin=("fade", 10), speed=0.5, wm=True, tele=dict(rpm=(11800, 12300), thr=(0.9, 1.0), gear="N", oil=(112, 121), water=(96, 104)),
                                    caps=[(32.2, 34.2, "RADIATORS", "water and oil shed their heat to the air")])),
    ("clip", J, 35.00, 36.25, dict(tin=("fade", 10), speed=0.75, wm=True, tele=dict(rpm=(12300, 12800), thr=(1.0, 1.0), gear="N", oil=(118, 121), water=(100, 102)),
                                   caps=[(35.2, 36.15, "EXHAUST", "pipe lengths tuned to the pressure waves")])),
    # ---- back together, and out of the garage
    ("clip", V2, 105.30, 109.30, dict(tin=("black", 12), speed=0.5)),
    ("clip", N13H, 3.50, 7.60, dict(tin=("black", 12), speed=0.6, wm=True, tele=dict(rpm=(11200, 12900), gear=6, thr=(1.0, 1.0), oil=(118, 120), water=(98, 99)))),
    ("hold", N13H, 7.55, 6.0, dict(tin=("cut",), endcard=True)),
]


# ---------------------------------------------------------------- tyre sidewall text (tyre-maker-style lettering on dark rubber)
def kill_tyre_text(fr, box720, gmax=255, dk=55):
    """remove small light glyphs (tyre-maker-style sidewall lettering) inside box720 (720p coords; frame is 1080p).
    White top-hat finds glyphs lighter than the rubber around them; long shapes such as the white sidewall band,
    saturated red bodywork and anything over gmax are skipped. Only glyph pixels are replaced (inpainted on a padded
    window, then pasted back through the mask), so no box edge is ever visible."""
    x0, y0, x1, y1 = [int(round(v * 1.5)) for v in box720]
    P = 24; X0, Y0, X1, Y1 = max(0, x0 - P), max(0, y0 - P), min(W, x1 + P), min(H, y1 + P)
    win = fr[Y0:Y1, X0:X1]; g = cv2.cvtColor(win, cv2.COLOR_BGR2GRAY)
    th = cv2.morphologyEx(g, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (23, 23)))
    sat = cv2.cvtColor(win, cv2.COLOR_BGR2HSV)[:, :, 1]
    local = cv2.blur(g, (45, 45))
    satl = cv2.blur(sat.astype(np.float32), (41, 41))   # glyphs on red bodywork have red all around them: skip
    bright = ((th > 24) & (g < gmax) & (sat < 80) & (satl < 55) & (local < 140)).astype(np.uint8) * 255
    inside = np.zeros_like(bright); inside[y0 - Y0:y1 - Y0, x0 - X0:x1 - X0] = 255
    bright &= inside
    n, lab, st, _ = cv2.connectedComponentsWithStats(bright)
    m = np.zeros_like(bright)
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if 12 <= a <= 900 and max(w, h) <= 48 and max(w, h) / max(1, min(w, h)) < 5: m[lab == i] = 255
    if m.sum() < 255 * 30: return fr
    m = cv2.dilate(m, np.ones((5, 5), np.uint8))
    filled = cv2.inpaint(win, m, 6, cv2.INPAINT_TELEA).astype(np.float32)
    filled += np.random.default_rng(int(x0 + y0)).normal(0, 1.6, filled.shape[:2])[:, :, None]
    k = cv2.GaussianBlur(m.astype(np.float32) / 255, (0, 0), 1.2)[:, :, None]
    win[:] = np.clip(win * (1 - k) + filled * k, 0, 255).astype(np.uint8)
    return fr

# N03 garage reveal: the front tyre moves left as the camera pushes in; keyframed boxes (720p) on the lower sidewall
N03_FRONT = [(2.0, (700, 400, 880, 560)), (3.0, (660, 400, 860, 560)), (5.0, (580, 400, 790, 575)), (6.5, (540, 400, 760, 575)), (8.3, (480, 400, 700, 580))]
def n03_box(ts):
    k = N03_FRONT
    if ts <= k[0][0]: return k[0][1]
    for (ta, ba), (tb, bb) in zip(k, k[1:]):
        if ts <= tb:
            u = (ts - ta) / (tb - ta); return tuple(a_ + (b_ - a_) * u for a_, b_ in zip(ba, bb))
    return k[-1][1]
def clean_frame(fr, p, ts):
    if p in LAB_HD:   # cropped lab close-ups: trim the last pixels of Gemini's panel border at the edges
        fr = cv2.resize(fr[10:H - 10, 18:W - 18], (W, H), interpolation=cv2.INTER_LANCZOS4)
    if p in (N13, N13H) and ts < 3.0:
        fr = kill_tyre_text(fr, (820, 360, 1010, 640), gmax=130)
    if p == V2 and (1.3 <= ts <= 3.2 or 106.0 <= ts <= 108.2):
        fr = recolour_nose_badge(fr, ts)
    if p in (N13, N13H) and 3.2 <= ts <= 5.8:
        fr = soften_gantry(fr, ts)
    return fr

# N13 track: the distant start gantry carries made-up sponsor banners; it drifts up out of frame between 3.5 and 5.8 s.
# A soft depth-of-field blur on that band reads as focus fall-off, not as a patch.
_gy = np.arange(H, dtype=np.float32)[:, None]; _gx = np.arange(W, dtype=np.float32)[None, :]
def recolour_nose_badge(fr, ts):
    """V2 nose tip carries a small yellow shield-like badge: turn only its yellow pixels to the nose red, inside a
    small ellipse that follows the nose (positions measured at 2.0/2.5 s and 106.6/107.3 s). No blur, no patch."""
    cx = 205 - 80 * (ts - 2.0) if ts < 50 else 160 + 64 * (ts - 106.6)
    cx, cy = float(np.clip(cx, 120, 280)), 720.0
    x0, x1, y0, y1 = int(cx - 70), int(cx + 70), int(cy - 45), int(cy + 45)
    win = fr[y0:y1, x0:x1]
    hsv = cv2.cvtColor(win, cv2.COLOR_BGR2HSV)
    yy, xx = np.mgrid[y0:y1, x0:x1]
    ell = np.clip(1.4 - (((xx - cx) / 60) ** 2 + ((yy - cy) / 36) ** 2), 0, 1)
    yel = ((hsv[:, :, 0] >= 8) & (hsv[:, :, 0] <= 42) & (hsv[:, :, 1] > 40) & (hsv[:, :, 2] > 60)).astype(np.float32)
    k = cv2.GaussianBlur(yel, (0, 0), 1.2) * ell
    red = hsv.copy(); red[:, :, 0] = 177; red[:, :, 1] = np.maximum(hsv[:, :, 1], 170)
    red[:, :, 2] = (hsv[:, :, 2] * 0.8).astype(np.uint8)
    rb = cv2.cvtColor(red, cv2.COLOR_HSV2BGR).astype(np.float32)
    win[:] = np.clip(win * (1 - k[:, :, None]) + rb * k[:, :, None], 0, 255).astype(np.uint8)
    return fr

def soften_gantry(fr, ts):
    yb = 320 - 205 * (ts - 4.0)            # lower edge of the banners (1080p), measured at 4.0 s and 5.0 s
    x0 = 860 - 320 * (ts - 4.0)            # left end of the banner run (wide enough to take in the left banner)
    m = np.clip((yb + 30 - _gy) / 40, 0, 1) * np.clip((_gx - x0) / 90, 0, 1)
    m *= min(1.0, (ts - 3.2) / 0.3) * min(1.0, (5.8 - ts) / 0.3)
    if m.max() <= 0: return fr
    bl = cv2.GaussianBlur(fr, (0, 0), 7)
    k = m[:, :, None]
    return (fr * (1 - k) + bl * k).astype(np.uint8)

def item_frames(it):
    k, p, a, b, o = it
    return int(round((b - a) / o.get("speed", 1.0) * FPS)) if k == "clip" else int(round(b * FPS))

HOLD_ZOOM = 0.06
def hold_scale(x_):   # push in, then ease back to 1.0 so the next shot continues without a size snap
    return 1.0 + HOLD_ZOOM * (ease(x_ / 0.6) if x_ < 0.6 else 1 - ease((x_ - 0.6) / 0.4))

def frames_of(it):
    k, p, a, b, o = it
    if k == "clip":
        n = item_frames(it)
        sp = o.get("speed", 1.0)
        for j, fr in enumerate(decode(p, a, b - a, speed=sp)):
            yield clean_frame(fr, p, a + j * sp / FPS), j, n
    else:
        fr0 = clean_frame(next(decode(p, a, 1.0 / FPS + 0.01)), p, a)
        baked = (p == V2)
        if baked: fr0 = unbake_wm(fr0)
        n = item_frames(it); rng = np.random.default_rng(7)
        for j in range(n):
            x_ = j / max(1, n - 1)
            s = hold_scale(x_) if (k == "hold" and not o.get("endcard")) else 1.0 + 0.02 * j / n
            M = cv2.getRotationMatrix2D((W / 2, H / 2), 0, s)
            fr = cv2.warpAffine(fr0, M, (W, H), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REFLECT)
            if k == "card": fr = (fr * 0.42).astype(np.uint8)
            noise = rng.normal(0, 2.0, (H // 2, W // 2, 1)).astype(np.float32)
            fr = np.clip(fr + cv2.resize(noise, (W, H))[:, :, None], 0, 255).astype(np.uint8)
            if baked and k == "hold": put_wm(fr)
            yield fr, j, n

def lerp(ab, u): return ab[0] + (ab[1] - ab[0]) * u
caps_cache = {}
def decorate(fr, it, j, n):
    k, p, a, b, o = it
    t = j / FPS; T = n / FPS
    ts = a + t * o.get("speed", 1.0) if k == "clip" else a
    tele = o.get("tele")
    if tele:
        u = j / max(1, n - 1)
        rpm = lerp(tele["rpm"], u) + 60 * math.sin(t * 23) + 35 * math.sin(t * 61)
        hud = corner_hud.hud(rpm, tele.get("gear"), lerp(tele["oil"], u) if "oil" in tele else None,
                             lerp(tele["water"], u) if "water" in tele else None, lerp(tele["thr"], u) if "thr" in tele else None)
        blend_rgba(fr, hud, ease(t / 0.5) * ease((T - t) / 0.4))
    cx = 340 if tele else 96
    for (c0, c1, ti, su) in o.get("caps", []):
        if c0 - 0.4 <= ts <= c1 + 0.4:
            ck = (ti, su, cx)
            if ck not in caps_cache: caps_cache[ck] = lower_third(ti, su, cx)
            a_ = ease((ts - c0) / 0.4) * ease((c1 - ts) / 0.4)
            if a_ > 0:
                L = caps_cache[ck]
                if a_ < 1: L = np.roll(L, -int(40 * (1 - a_)), axis=1)
                blend_rgba(fr, L, a_)
    if o.get("hcaps"):
        ti, su = o["hcaps"]; ck = (ti, su, 96)
        if ck not in caps_cache: caps_cache[ck] = lower_third(ti, su)
        blend_rgba(fr, caps_cache[ck], ease((t - 0.5) / 0.5) * ease((T - 0.3 - t) / 0.5))
    if o.get("title"):
        t0, t1 = o["title"]
        if "title" not in caps_cache:
            caps_cache["title"] = title_card("BYTEFLARE RACING  |  TECHNICAL DOCUMENTARY", "INSIDE THE", "V12",
                                             "3.5L V12  •  13,000 RPM  •  820 HP  •  100% DISASSEMBLED", "UNIT: V12-3500 // CHASSIS: 01", yo=-430)
        blend_rgba(fr, caps_cache["title"], ease((t - t0) / 0.9) * ease((t1 - t) / 0.9))
    if o.get("card"):
        num, kick, l1, l2 = o["card"]; ck = ("card", num)
        if ck not in caps_cache:
            caps_cache[ck] = title_card(kick, l1, l2, "3.5L V12  •  13,000 RPM  •  820 HP", "UNIT: V12-3500 // CHASSIS: 01", tag=False, big=num)
        blend_rgba(fr, caps_cache[ck], ease(t / 0.4) * ease((T - t) / 0.35))
    if o.get("labels"):
        s = hold_scale(j / max(1, n - 1))
        blend_rgba(fr, label_layer(o["labels"], (t - 0.6) / 0.7, s), ease((T - 0.2 - t) / 0.6))
    if o.get("endcard"):
        if "end" not in caps_cache: caps_cache["end"] = end_card()
        blend_rgba(fr, caps_cache["end"], ease((t - 0.2) / 0.8))
        if t > T - 0.9: fr[:] = (fr * max(0.0, (T - t) / 0.9)).astype(np.uint8)
    wm = o.get("wm", k != "card" and not o.get("endcard"))   # the watermark is on every shot except cards and the end card
    if wm and p != V2:
        a_ = ease((t - (o["title"][1] + 0.3)) / 0.8) if wm == "late" else 1.0
        put_wm(fr, a_)
    return fr

def main():
    # timeline: start frame of each item (transitions with overlap shorten the timeline)
    starts, T = [], 0
    for it in EDL:
        tin = it[4]["tin"]
        if tin[0] == "fade" and starts: T -= tin[1]
        starts.append(T); T += item_frames(it)
    total = T
    if PREVIEW: total = min(total, int(PREVIEW * FPS))
    print("total %.2f s, %d frames" % (T / FPS, T))
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", OUT + ".video.mp4"], stdin=subprocess.PIPE)
    written = 0; prev_tail = []
    edl_log = []
    for ii, it in enumerate(EDL):
        tin = it[4]["tin"]; n_ov = tin[1] if tin[0] == "fade" and ii > 0 else 0
        nb = tin[1] if tin[0] == "black" else 0
        n_it = item_frames(it)
        nxt = EDL[ii + 1][4]["tin"] if ii + 1 < len(EDL) else ("cut",)
        nb_out = nxt[1] if nxt[0] == "black" else 0
        n_keep = nxt[1] if nxt[0] == "fade" else 0
        edl_log.append(dict(i=ii, kind=it[0], src=os.path.basename(it[1]), t0=it[2], t1=it[3], start=round(starts[ii] / FPS, 2), frames=n_it, tin=list(tin)))
        cur_tail = []
        for fr, j, n in frames_of(it):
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
            src = AUDIO_OF.get(p, p)
            a_src, b_src = a, b
            x = read_audio(src, a_src - PAD, (b_src - a_src) + 2 * PAD, tempo=o.get("speed", 1.0))
            fl = int(2 * PAD * SR); ramp = np.sin(np.linspace(0, np.pi / 2, fl)) ** 1
            x[:fl] *= ramp[:, None]; x[-fl:] *= ramp[::-1, None]
            g = 1.0
            # even out clip levels: quiet generator audio is lifted (bounded), loud clips trimmed
            rms = float(np.sqrt(np.mean(x ** 2)) + 1e-6)
            g *= float(np.clip(0.06 / rms, 0.5, 3.2))
            if p in (N13, N13H) and a < 3.0:   # burnout into the ending: ease in, don't jump
                fi = int(0.6 * SR); x[:fi] *= np.linspace(0, 1, fi)[:, None] ** 2; g *= 0.75
            place(x, t_out - PAD, g)
            if p in LAB_HD: place(whoosh(0.9, 0.45), t_out - 0.35)
            if o.get("title"): place(drone(9.0, 49), t_out + 0.6, 0.9); place(sub_hit(2.0, 41), t_out + 1.15, 0.8)
        elif k == "hold":
            if o.get("endcard"):
                place(sting(n_s + 0.4), t_out - 0.1, 0.9)
            else:
                # carry the room: a quiet drone plus the source's tail, ducked
                place(drone(n_s + 0.6, 52 if o.get("labels") else 49), t_out - 0.3, 1.0)
                tail = read_audio(AUDIO_OF.get(p, p), a - 0.5, 1.0) * np.linspace(1, 0, SR)[:, None]
                place(tail, t_out, 0.5)
                place(whoosh(0.8, 0.35), t_out - 0.2)
        elif k == "card":
            place(whoosh(1.2, 0.7), t_out - 0.5); place(sub_hit(1.8, 44), t_out + 0.05, 0.9); place(drone(n_s + 0.8, 49), t_out, 0.8)
    # a low room bed under chapter two and the ending, so nothing drops to silence
    t_c2 = 0.0; t_end = total_frames / FPS   # quiet room bed under the whole film, so nothing drops to silence
    bed = drone(t_end - t_c2, 49) * 0.35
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
