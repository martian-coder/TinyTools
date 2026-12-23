#!/usr/bin/env python3
"""BYTEFLARE · INSIDE THE V12, deep-dive edit v4: the long, slow, narrated cut (picture plus sound bed, no narration yet).

    python3 build_v4.py <out.mp4> [--preview SECONDS] [--only i,j,...]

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
import v4_fx as fx

SP = "/tmp/claude-0/s/199483887476/scratchpad/deep"
CL = "/tmp/claude-0/s/199483887476/scratchpad/clips/clean/"
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/"
V2 = REPO + "renders/byteflare-v12-teardown-master-v2.mp4"
WM = "/tmp/claude-0/s/199483887476/scratchpad/clips/v2/wm-1080.png"
# Off this machine (Colab): BF_ASSETS = folder holding clean/, hd/, wm-1080.png and fonts/ (see colab/README.md);
# BF_SRC1080 = folder of GPU-upscaled 1080p garage clips, used in place of the 720p ones with no extra sharpening.
ASSETS = os.environ.get("BF_ASSETS")
if ASSETS: SP, WM = ASSETS, ASSETS + "/wm-1080.png"
SRC1080 = os.environ.get("BF_SRC1080")
HERE = os.path.dirname(os.path.abspath(__file__))
if not ASSETS and not os.path.isdir(SP):   # a plain checkout (the owner's PC): every input comes from the repo
    SP, WM = HERE + "/assets", HERE + "/assets/wm-1080.png"
if not SRC1080 and os.path.isdir(HERE + "/src1080"): SRC1080 = HERE + "/src1080"   # always the sharp masters
FPS, W, H, SR = 24, 1920, 1080, 48000
OUT = sys.argv[1]
PREVIEW = float(sys.argv[sys.argv.index("--preview") + 1]) if "--preview" in sys.argv else None

FD = os.environ.get("BF_FD", "/usr/share/fonts/opentype/inter/")
MONO = os.environ.get("BF_MONO", "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-")
if not os.path.isdir(FD):   # no system fonts (Windows): the copies in the repo
    _here = os.path.dirname(os.path.abspath(__file__))
    FD, MONO = _here + "/assets/fonts/inter/", _here + "/assets/fonts/jbm/JetBrainsMono-"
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
VIDEO_OF = {}   # a source's AI-upscaled picture: path -> (file, seconds it covers); everything else still goes by the source's own path
def decode(path, t0, dur, speed=1.0, interp="mci"):
    if path in VIDEO_OF and t0 + dur <= VIDEO_OF[path][1]: path = VIDEO_OF[path][0]
    vf = []
    if speed != 1.0 and interp == "blend":   # frame blending: no warping, safe across light flashes and morphs
        vf.append(f"setpts=PTS/{speed},framerate=fps={FPS}:interp_start=0:interp_end=255:scene=100")
    elif speed != 1.0:   # slow motion is interpolated at the source size, before the upscale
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

def title_card(kick, l1, l2, spec, mono, tag=True, big=None, yo=0, size=118):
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
    T = font("InterDisplay-Black.otf", size)
    track_text(d, (x0 - 4, 640 + yo), l1, T, WH, -1)
    track_text(d, (x0 - 4, 640 + int(size * 1.034) + yo), l2, T, GOLD, -1)
    track_text(d, (x0, 912 - 2 * (118 - size) + yo), spec, font("Inter-SemiBold.otf", 26 if yo == 0 else 21), WH, 4 if yo == 0 else 2)
    d.rectangle([x0, 960 - 2 * (118 - size) + yo, x0 + (760 if yo == 0 else 620), 962 - 2 * (118 - size) + yo], fill=RED)
    d.text((x0, 978 - 2 * (118 - size) + yo), mono, font=font("mono:Regular", 22), fill=GREY)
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
D = SP + "/clean/" if os.path.isdir(SP + "/clean") else HERE + "/src720/"
K, K9, K11, K18 = D + "N03_s.mp4", D + "N09.mp4", D + "N11.mp4", D + "N18.mp4"   # the race car in the garage (owner's original)
N13, N16 = D + "N13.mp4", D + "N16_s.mp4"
N05H, N14H, N13H = SP + "/hd/N05_hd.mp4", SP + "/hd/N14_hd.mp4", SP + "/hd/N13_hd.mp4"
N03 = K
if SRC1080:
    U = SRC1080.rstrip("/") + "/"
    K, K9, K11, K18, N16 = U + "N03_s.mp4", U + "N09.mp4", U + "N11.mp4", U + "N18.mp4", U + "N16_s.mp4"
    N03 = K
    HD_SRC.update([K, K9, K11, K18, N16])
HD_SRC.update([V2, N05H, N14H, N13H])
AUDIO_OF = {N05H: D + "N05_s.mp4", N14H: D + "N14_s.mp4", N13H: N13}
if SRC1080:   # the upscaled files may carry no sound: the garage clips' audio still comes from the originals
    AUDIO_OF.update({K: D + "N03_s.mp4", K9: D + "N09.mp4", K11: D + "N11.mp4", K18: D + "N18.mp4", N16: D + "N16_s.mp4"})
LAB_HD = {N05H, N14H}
TEL_RUN = dict(gear="N", oil=(96, 118), water=(84, 98))
KSET = {K, K9, K11, K18}
# The garage clips' engine is drawn with 2 rows of 4 trumpets (a V8). Every shot where it shows is replaced with camera
# moves over the owner's own V12 stills (v12shots/, made by v12shots/make_moves.py), already 1080p. Their sound is the
# owner's audio of the shot they replace: AUDIO_OF value (path, offset) reads that file from t + offset.
VS = os.path.dirname(os.path.abspath(__file__)) + "/v12shots/"
V06, V03, V01, V02, V04, L1, L2 = [VS + n + ".mp4" for n in ("V06_lift", "V03_laser", "V01_explode", "V02_top", "V04_chassis", "L1_sump", "L2_banks")]
HD_SRC.update([V06, V03, V01, V02, V04, L1, L2])
AUDIO_OF.update({V06: (D + "N03_s.mp4", 20.0), V03: (D + "N09.mp4", 30.55), V01: (D + "N09.mp4", 31.0),
                 V02: (D + "N11.mp4", 31.0), V04: (D + "N18.mp4", 29.88), L1: (D + "N16_s.mp4", 0.0), L2: (D + "N16_s.mp4", 0.0)})
sys.path.insert(0, VS); import make_moves as MV
def aud(p, t):
    """(audio file, time in it) for source p at time t"""
    v = AUDIO_OF.get(p, p)
    return (v[0], t + v[1]) if isinstance(v, tuple) else (v, t)
V = 1 / 0.84   # with SLOW this plays the moves at speed 1.0: no interpolation

def lab_box(b, crop):
    """explainer box in full-frame 1080p coords -> coords in a lab clip that was cropped to `crop` (and edge-trimmed)"""
    cx0, cy0, cx1, cy1 = crop; sx, sy = W / (cx1 - cx0), H / (cy1 - cy0)
    x0, y0, x1, y1 = (b[0] - cx0) * sx, (b[1] - cy0) * sy, (b[2] - cx0) * sx, (b[3] - cy0) * sy
    tx, ty = W / (W - 36.0), H / (H - 20.0)
    return [(x0 - 18) * tx, (y0 - 10) * ty, (x1 - 18) * tx, (y1 - 10) * ty]
CROP05, CROP14, CROP16 = [346, 155, 1594, 857], [361, 144, 1590, 835], [338, 150, 1575, 846]
def n16_box(b):
    cx0, cy0, cx1, cy1 = CROP16; return [(b[0] - cx0) * W / (cx1 - cx0), (b[1] - cy0) * H / (cy1 - cy0), (b[2] - cx0) * W / (cx1 - cx0), (b[3] - cy0) * H / (cy1 - cy0)]

def X(src, t0, t1, b0, b1, title, lines, dur=28.0, **kw):
    """explainer: the shot plays from t0 to t1 across `dur` seconds behind the panel"""
    return ("explain", src, t0, dur, dict(tin=("fade", 20), speed=(t1 - t0) / dur, interp="blend", boxes=[(t0, b0), (t1, b1)], etitle=title, lines=lines, **kw))
def C(src, t0, t1, sp, **kw):
    kw.setdefault("tin", ("fade", 20)); kw["speed"] = round(sp * SLOW, 4)
    return ("clip", src, t0, t1, kw)
SLOW = 0.84   # everything a touch slower: room for narration
B = "blend"   # frame blending for moves too fast or morph-y for motion interpolation

# ---------------------------------------------------------------- edit decision list
EDL = [
    # ---- THE CAR: the owner's original. It rolls out of the dark, the lights bang on, slow orbit, the bodywork lifts
    C(K, 0.00, 2.17, 0.40, tin=("black", 30)),
    C(K, 2.21, 3.54, 0.40),
    C(K, 3.54, 5.00, 0.25, interp=B, title=(0.6, 5.6), wm="late"),
    # ---- CHAPTER ONE: straight after the garage entry and title, the owner's laser teardown
    C(V2, 0.00, 2.60, 0.35, chapter=("01", "CHAPTER ONE", "The Teardown")),
    C(V2, 2.60, 4.00, 0.35),
    X(V2, 4.0, 6.0, [870, 90, 1500, 330], [760, 40, 1440, 330], "Carbon skin lifts away", side="left", lines=
      ["Bodywork: a carbon-fibre composite shell", "About 3x the stiffness per kilogram of steel", "Quick-release fasteners:", "off in minutes, not hours"]),
    X(V2, 6.0, 8.0, [960, 490, 1240, 600], [880, 460, 1260, 580], "Twelve cylinders, 2 x 6",
      ["3,500 cc / 12 = 292 cc per cylinder", "e.g. 86 mm bore x 50.2 mm stroke", "One firing every 60 deg (720 / 12)", "13,000 rpm = 1,300 power strokes/s", "650 per bank"]),
    C(V2, 8.00, 9.56, 0.40, interp=B),   # the flames (ends before the master's own cut at 9.60) from the trumpets: the laser teardown plays complete
    C(V2, 9.62, 15.00, 0.40, caps=[(10.6, 14.6, "ENGINE + GEARBOX", "one rigid unit, lifted out of the car")]),
    X(V2, 15.0, 17.0, [1460, 580, 1810, 840], [1460, 540, 1820, 850], "Engine as the chassis",
      ["The V12 is a stressed member: no subframe", "Gearbox and rear suspension", "bolt straight to it", "Torque = 611 kW / 1,361 rad/s", "= about 450 N m"]),
    C(V2, 17.00, 20.50, 0.40),
    # ---- the garage car again: the walk-round and its own teardown
    X(K, 5.0, 7.0, [1160, 540, 1440, 680], [1140, 560, 1520, 680], "BYTEFLARE RACING 01",
      ["3.5-litre naturally aspirated V12", "behind the driver.", "820 hp = 611 kW at 13,000 rpm", "234 hp per litre", "68 hp from each cylinder"]),
    C(K, 7.00, 8.00, 0.40, interp=B),
    C(K, 8.00, 13.00, 0.40, caps=[(9.0, 12.4, "BYTEFLARE RACING  01", "the race car")]),
    C(K, 13.00, 21.30, 0.40, caps=[(14.5, 20.0, "THE SIDEPOD", "air in for the radiators, out over the floor")]),
    C(K, 21.30, 22.90, 0.40, caps=[(21.5, 22.8, "THE ENGINE COVER", "one carbon piece, lifted straight off")]),   # ends before the engine shows
    C(V06, 0.00, 19.60, V, tin=("fade", 24), caps=[(1.6, 18.6, "THE ENGINE BAY", "a 3.5-litre V12: twelve trumpets in two rows of six")]),
    C(V03, 0.00, 4.90, V),
    C(V03, 4.90, 13.40, V, tin=("cut",), caps=[(5.6, 12.8, "LIFTED OUT", "intake and cam covers come away on the laser lines")]),
    C(V01, 0.00, 13.20, V, caps=[(1.0, 12.4, "TORN DOWN", "heads, pistons, crank and headers laid out")]),
    C(V02, 0.00, 14.30, V, caps=[(1.0, 13.4, "TWELVE TRUMPETS", "two rows of six, one for every cylinder")]),
    C(V04, 0.00, 13.40, V, caps=[(1.0, 12.6, "ENGINE AND GEARBOX", "bolted straight together, carrying the rear of the car")]),
    # ---- CHAPTER TWO: how it breathes
    C(V2, 20.50, 26.40, 0.45, chapter=("02", "CHAPTER TWO", "How It Breathes")),
    C(V2, 27.90, 31.80, 0.45, caps=[(28.4, 31.4, "EXHAUST HEADERS", "glowing as the engine works")]),
    C(V2, 31.80, 34.90, 0.40, caps=[(32.2, 34.6, "THE VEE", "seen from the gearbox end")]),
    C(N05H, 0.00, 1.00, 0.35, interp=B),
    X(N05H, 1.0, 3.0, lab_box([470, 250, 950, 830], CROP05), lab_box([350, 230, 900, 890], CROP05), "The intake trumpet",
      ["The bellmouth smooths air into the runner", "Length tuned so pressure waves", "ram extra air in", "One revolution: 4.6 ms at 13,000 rpm", "~0.35 g of air per cylinder per cycle"]),
    X(N05H, 3.0, 4.6, lab_box([1000, 150, 1180, 500], CROP05), lab_box([840, 150, 1120, 660], CROP05), "Fuel into the airflow",
      ["12 cylinders x 108 cycles/s", "= 1,300 injections per second", "About 35 mg of fuel per injection", "Fuel flow at full power: ~45 g/s"]),
    C(V2, 35.70, 40.50, 0.45, caps=[(36.4, 40.0, "CAM COVERS", "the camshafts turn beneath them")]),
    C(V2, 42.20, 49.62, 0.45, caps=[(43.0, 48.8, "VALVETRAIN", "cams push the valves open, springs close them")]),
    C(V2, 49.62, 56.90, 0.45, caps=[(50.5, 56.2, "OIL CIRCUIT", "pressure-fed to every bearing")]),
    # ---- CHAPTER THREE: the fire
    C(N14H, 0.00, 1.05, 0.20, interp=B, chapter=("03", "CHAPTER THREE", "The Fire")),
    X(N14H, 1.15, 2.15, [680, 170, 1260, 600], [680, 170, 1260, 600], "Fire in the chamber", side="right", pw=580, lines=
      ["The flame must burn in ~45 deg of crank:", "about 0.6 ms", "~90 bar peak on an 86 mm piston", "= 52 kN, over 5 tonnes,", "108 times a second"]),
    X(N14H, 2.6, 4.6, lab_box([930, 600, 1050, 860], CROP14), lab_box([840, 150, 1140, 840], CROP14), "Oil-jet piston cooling",
      ["A jet sprays oil under every crown", "Mean piston speed:", "2 x 50.2 mm x 216.7 rev/s = 21.8 m/s", "Peak acceleration: about 5,900 g"]),
    C(V2, 57.50, 61.80, 0.50, interp=B, tele=dict(rpm=(3800, 9800), thr=(0.25, 0.9), **TEL_RUN), caps=[(58.2, 61.4, "FIRING ORDER", "the cylinders fire in turn")]),
    C(V2, 61.80, 66.60, 0.50, interp=B, tele=dict(rpm=(9800, 12400), thr=(0.9, 1.0), **TEL_RUN)),
    C(V2, 66.60, 70.50, 0.50, tele=dict(rpm=(12400, 12800), thr=(1.0, 1.0), **TEL_RUN), caps=[(67.6, 70.0, "CRANKSHAFT", "turning the push into rotation")]),
    C(V2, 70.50, 74.80, 0.40, tele=dict(rpm=(12800, 12950), thr=(1.0, 1.0), **TEL_RUN), caps=[(71.2, 74.4, "TORSIONAL WAVE", "the crank twists with every firing")]),
    X(V2, 75.0, 77.0, [480, 480, 840, 900], [540, 460, 980, 900], "Taming crank vibration",
      ["12 cylinders = 6 firing pulses per rev", "At 13,000 rpm: a 1,300 Hz excitation", "A damper on the crank nose", "absorbs the twist"]),
    # ---- CHAPTER FOUR: the drive
    C(V2, 77.00, 78.50, 0.24, interp=B, chapter=("04", "CHAPTER FOUR", "The Drive")),
    X(V2, 78.5, 80.5, [650, 460, 1010, 920], [660, 470, 1050, 930], "The carbon clutch",
      ["Carbon-carbon multi-plate clutch", "about 100 mm across", "Small diameter = low inertia, quick revs", "Carries the full ~450 N m"]),
    C(V2, 80.50, 81.60, 0.40),
    C(V2, 81.60, 83.30, 0.50, interp=B),
    X(V2, 84.0, 86.0, [960, 400, 1400, 840], [840, 420, 1160, 840], "Power to the wheels",
      ["The differential splits torque", "between the rear wheels", "At 330 km/h a 0.66 m tyre turns ~2,650 rpm", "Top gear + final drive: about 4.9 : 1"]),
    C(V2, 86.00, 87.00, 0.40),
    # ---- CHAPTER FIVE: the heat
    C(V2, 87.00, 89.50, 0.34, interp=B, chapter=("05", "CHAPTER FIVE", "The Heat")),
    X(V2, 89.6, 91.6, [170, 250, 510, 770], [160, 250, 580, 780], "Dumping half a megawatt",
      ["~2 MW of fuel energy in", "611 kW out as power", "~0.5 MW leaves through water and oil", "Coolant in cool (cyan), out hot (orange)"]),
    C(V2, 91.60, 96.20, 0.45, caps=[(92.4, 95.8, "COOLING CIRCUIT", "water and oil shed their heat to the air")]),
    C(V2, 96.20, 100.30, 0.55, interp=B, caps=[(97.0, 99.8, "SOUND", "pressure waves leave trumpets and exhausts")]),
    C(V2, 100.30, 104.60, 0.55, interp=B),
    X(L1, 0.0, 2.0, MV.box_at("L1_sump", 0.0), MV.box_at("L1_sump", 2.0), "Dry-sump oil system",
      ["Scavenge pumps pull oil out of the crankcase", "A separate tank feeds the pressure pump", "No sump pan:", "the engine sits lower in the car"]),
    C(L1, 2.00, 9.30, V),
    X(L2, 0.0, 2.0, MV.box_at("L2_banks", 0.0), MV.box_at("L2_banks", 2.0), "Two banks of six",
      ["2 rows of 6 trumpets", "Each bank fires 6 times every 2 revolutions", "At 13,000 rpm:", "650 power strokes/s per bank"]),
    C(L2, 2.00, 7.95, V),
    # ---- FINALE: back together, it fires up and leaves the garage
    C(V2, 105.29, 109.50, 0.40, caps=[(106.4, 109.2, "BACK TOGETHER", "")]),
    C(N13H, 0.00, 1.30, 0.60, interp=B, tele=dict(rpm=(4200, 11800), gear="N", thr=(0.3, 1.0))),
    C(N13H, 1.30, 2.90, 0.60, interp=B, tele=dict(rpm=(11800, 12600), gear=1, thr=(1.0, 1.0))),
    C(N13H, 3.45, 5.30, 0.60, interp=B, tele=dict(rpm=(11200, 12700), gear=3, thr=(1.0, 1.0), oil=(118, 120), water=(98, 99))),
    C(N13H, 5.30, 7.60, 0.50, interp=B, tele=dict(rpm=(12000, 12900), gear=5, thr=(1.0, 1.0), oil=(118, 120), water=(98, 99))),
    ("hold", N13H, 7.55, 7.0, dict(tin=("fade", 20), endcard=True)),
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
import v4_fixes as FIX
import v5_scene2_fx as S2
import v5_scene1_fx as S1FX
import v5_small_decal as SMALL
_decal = {}
GRADE = None    # build_v5 sets this: the finishing grade, on the cleaned picture and under every overlay
def clean_frame(fr, p, ts):
    fr = clean_marks(fr, p, ts)
    return GRADE(fr, p) if GRADE else fr

def clean_marks(fr, p, ts):
    if p in LAB_HD:   # cropped lab close-ups: trim the last pixels of Gemini's panel border at the edges
        fr = cv2.resize(fr[10:H - 10, 18:W - 18], (W, H), interpolation=cv2.INTER_LANCZOS4)
    if p == N16:      # lab clip not upscaled separately: crop to the clean render inside Gemini's HUD
        x0, y0, x1, y1 = CROP16
        fr = cv2.resize(fr[y0:y1, x0:x1], (W, H), interpolation=cv2.INTER_LANCZOS4)
        fr = cv2.addWeighted(fr, 1.35, cv2.GaussianBlur(fr, (0, 0), 1.6), -0.35, 0)
        if ts >= 5.75:
            for k in ("a", "b"): fx.soften(fr, n16_box(FIX.track_box_n16(k, ts)), 4)
    if p in KSET:
        fr = FIX.fix_K(fr, ts, p, _decal)
        if p == K: fr = S2.fix_scene2(fr, ts, p)   # garbled generator words on the walk-around
    if p in (N13, N13H):
        fr = FIX.fix_N13(fr, ts)
        if 3.2 <= ts <= 5.8: fr = soften_gantry(fr, ts)
    if p == V2:
        if 1.3 <= ts <= 3.4 or 105.2 <= ts <= 108.2: fr = recolour_nose_badge(fr, ts)
        fr = FIX.fix_V2(fr, ts)
        if ts <= 9.62: fr = SMALL.erase(fr, ts, p)       # the second, smaller BYTEFLARE baked in beside the big one
        if ts <= 20.6: fr = S1FX.fix_v2_scene1(fr, ts)   # scene 1: sixth front trumpet, tracked livery (v5)
    return fr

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

_gy = np.arange(H, dtype=np.float32)[:, None]; _gx = np.arange(W, dtype=np.float32)[None, :]

def soften_gantry(fr, ts):
    yb = 320 - 205 * (ts - 4.0)            # lower edge of the banners (1080p), measured at 4.0 s and 5.0 s
    x0 = 860 - 320 * (ts - 4.0)            # left end of the banner run (wide enough to take in the left banner)
    m = np.clip((yb + 50 - _gy) / 40, 0, 1) * np.clip((_gx - x0) / 90, 0, 1)
    m *= min(1.0, (ts - 3.2) / 0.3) * min(1.0, (5.8 - ts) / 0.3)
    if m.max() <= 0: return fr
    bl = cv2.GaussianBlur(cv2.GaussianBlur(fr, (0, 0), 16), (0, 0), 6)   # pseudo-logos on the banners: unreadable
    k = m[:, :, None]
    return (fr * (1 - k) + bl * k).astype(np.uint8)

def item_frames(it):
    k, p, a, b, o = it
    return int(round((b - a) / o.get("speed", 1.0) * FPS)) if k == "clip" else int(round(b * FPS))   # hold/card/explain: b = seconds

HOLD_ZOOM = 0.06
def hold_scale(x_):   # push in, then ease back to 1.0 so the next shot continues without a size snap
    return 1.0 + HOLD_ZOOM * (ease(x_ / 0.6) if x_ < 0.6 else 1 - ease((x_ - 0.6) / 0.4))

def frames_of(it):
    k, p, a, b, o = it
    if k == "explain":   # the shot keeps playing, very slowly, behind the panel
        n = item_frames(it); sp = o.get("speed", 0.22)
        for j, fr in enumerate(decode(p, a, b * sp, speed=sp, interp=o.get("interp", "blend"))):
            yield clean_frame(fr, p, a + j * sp / FPS), j, n
        return
    if k == "clip":
        n = item_frames(it)
        sp = o.get("speed", 1.0)
        for j, fr in enumerate(decode(p, a, b - a, speed=sp, interp=o.get("interp", "mci"))):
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

# ---------------------------------------------------------------- heat-bloom join (scene 1, the cut inside master V2)
BLOOM_C = (980.0, 600.0)   # the engine: the push-in centres on it
def bloom_env(dt):
    """strength over time around the join (dt in s, 0 = the swap): rises with the flame burst, falls off after"""
    return float(np.exp(-(dt / (0.20 if dt < 0 else 0.22)) ** 2)) if abs(dt) < 0.75 else 0.0

def bloom_push(fr, s):
    if s < 0.01: return fr
    M = cv2.getRotationMatrix2D(BLOOM_C, 0, 1.0 + 0.035 * s)
    return cv2.warpAffine(fr, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

def heat_bloom(fr, s, baked_wm=False, mix=None):
    """the hot parts (flames, glowing headers) bloom out in warm light and the exposure flares; the push-in rides on
    it. mix=(other, a): the two shots are swapped under the flare. The watermark is taken off first and put back
    after, so it never scales or blooms."""
    if s < 0.01 and mix is None: return fr
    if baked_wm: fr = unbake_wm(fr)
    fr = bloom_push(fr, s)
    if mix is not None:
        o, a = mix
        if baked_wm: o = unbake_wm(o)
        fr = cv2.addWeighted(bloom_push(o, s), 1 - a, fr, a, 0)
    f = fr.astype(np.float32) / 255
    hi = np.clip(f.max(2) - 0.45, 0, 1) * 1.8
    small = cv2.resize(hi, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    g = cv2.GaussianBlur(small, (0, 0), 5) * 1.0 + cv2.GaussianBlur(small, (0, 0), 18) * 2.2
    g = cv2.resize(g, (W, H), interpolation=cv2.INTER_LINEAR)[..., None] * np.float32([0.32, 0.64, 1.0])
    warm = np.float32([0.42, 0.70, 1.0])
    out = f * (1 + 0.8 * s) + (0.04 * s + 0.62 * s ** 4) * warm
    out = 1 - (1 - np.clip(out, 0, 1)) * (1 - np.clip(g * s * 1.3, 0, 1))
    fr = (np.clip(out, 0, 1) * 255).astype(np.uint8)
    if baked_wm: put_wm(fr)
    return fr
caps_cache = {}
def decorate(fr, it, j, n):
    k, p, a, b, o = it
    t = j / FPS; T = n / FPS
    ts = a + t * o.get("speed", 1.0) if k == "clip" else (a + t * o.get("speed", 0.22) if k == "explain" else a)
    bl = o.get("bloom")   # flame bloom rising into a heat-bloom join (out) or settling after it (in)
    if bl:
        side, nb_ = bl
        dt = (j + 0.5 - (n - nb_ / 2)) / FPS if side == "out" else (j + 0.5 - nb_ / 2) / FPS
        if abs(dt) >= nb_ / 2 / FPS - 1e-6:   # the overlap itself is bloomed in main(), after the mix
            sb = bloom_env(dt)
            if sb > 0.01: fr[:] = heat_bloom(fr, sb, p == V2)
    if k == "explain":
        if p == V2: fr[:] = unbake_wm(fr)
        ek = ("exp", id(it))
        if ek not in caps_cache: caps_cache[ek] = fx.Explainer(o["etitle"], o["lines"], o.get("kicker", "HOW IT WORKS"), o.get("side"), o["boxes"][0][1], o.get("pw"))
        caps_cache[ek].render(fr, fx.track_box(o["boxes"], ts), t, T)
        if p == V2: put_wm(fr)
    for ex in o.get("exs", []):   # explainer over footage that keeps playing at its real speed
        e0, e1 = ex["t"]
        if e0 <= ts <= e1:
            if p == V2: fr[:] = unbake_wm(fr)
            ek = ("ex", id(it), e0)
            if ek not in caps_cache: caps_cache[ek] = fx.Explainer(ex["title"], ex["lines"], ex.get("kicker", "HOW IT WORKS"), ex.get("side"), ex["boxes"][0][1], ex.get("pw"))
            caps_cache[ek].render(fr, fx.track_box(ex["boxes"], ts), ts - e0, e1 - e0)
            if p == V2: put_wm(fr)
    tele = o.get("tele")
    if tele:
        u = j / max(1, n - 1)
        rpm = lerp(tele["rpm"], u) + 60 * math.sin(t * 23) + 35 * math.sin(t * 61)
        hud = corner_hud.hud(rpm, tele.get("gear"), lerp(tele["oil"], u) if "oil" in tele else None,
                             lerp(tele["water"], u) if "water" in tele else None, lerp(tele["thr"], u) if "thr" in tele else None)
        blend_rgba(fr, hud, ease(t / 0.5) * ease((T - t) / 0.4))
    cx = 360 if tele else 112
    for (c0, c1, ti, su) in o.get("caps", []):
        fx.draw_caption(fr, ti, su, fx.caption_alpha(ts, c0, c1, t, T, o.get("cap_guard", 1.1)), caps_cache, cx, **(dict(big=True, at=o.get("caps_at")) if o.get("maths") else {}))
    if o.get("hcaps"):
        ti, su = o["hcaps"]
        fx.draw_caption(fr, ti, su, ease((t - 1.2) / 0.8) * ease((T - 1.2 - t) / 0.6), caps_cache, 112)
    if o.get("chapter"):
        ck = ("chap",) + tuple(o["chapter"])
        if ck not in caps_cache: caps_cache[ck] = fx.chapter_layer(*o["chapter"], y=o.get("chapter_y", 300), x=o.get("chapter_x", 120))
        fx.draw_chapter(fr, caps_cache[ck], t, o.get("chapter_t", 1.2), o.get("chapter_hold", 4.2))
    if o.get("title"):
        t0, t1 = o["title"]
        if "title" not in caps_cache:
            caps_cache["title"] = title_card("BYTEFLARE RACING  |  TECHNICAL DOCUMENTARY", "INSIDE THE", "V12",
                                             "3.5L V12  •  13,000 RPM  •  820 HP  •  100% DISASSEMBLED", "", yo=-430) if not o.get("title_clean") else title_card(
                                             "TECHNICAL DOCUMENTARY", "INSIDE THE", "V12", "3.5L V12  •  13,000 RPM  •  820 HP", "", tag=False, yo=-500, size=98)
        blend_rgba(fr, caps_cache["title"], ease((t - t0) / 1.6) * ease((t1 - t) / 1.4))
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
        blend_rgba(fr, caps_cache["end"], ease((t - o.get("endcard_at", 0.2)) / 0.8))
        if t > T - 0.9: fr[:] = (fr * max(0.0, (T - t) / 0.9)).astype(np.uint8)
    wm = o.get("wm", k != "card" and not o.get("endcard"))   # the watermark is on every shot except cards and the end card
    if wm and p != V2:
        a_ = ease((t - o.get("wm_at", o["title"][1] + 0.3)) / 0.8) if wm == "late" else 1.0
        put_wm(fr, a_)
    return fr

def main():
    global EDL
    if "--only" in sys.argv:   # quick look at a few items: --only 0,3,7
        EDL = [EDL[int(i)] for i in sys.argv[sys.argv.index("--only") + 1].split(",")]
    # timeline: start frame of each item (transitions with overlap shorten the timeline)
    starts, T = [], 0
    for it in EDL:
        tin = it[4]["tin"]
        if tin[0] in ("fade", "bloom") and starts: T -= tin[1]
        starts.append(T); T += item_frames(it)
    total = T
    if PREVIEW: total = min(total, int(PREVIEW * FPS))
    print("total %.2f s, %d frames" % (T / FPS, T))
    if "--audio-only" in sys.argv:   # sound for parts rendered separately and joined into OUT.video.mp4
        build_audio(starts, T); return
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", OUT + (".video.from%s.mp4" % sys.argv[sys.argv.index("--resume") + 1] if "--resume" in sys.argv else (".video.from0.mp4" if "--stop" in sys.argv else ".video.mp4"))], stdin=subprocess.PIPE)
    RES = int(sys.argv[sys.argv.index("--resume") + 1]) if "--resume" in sys.argv else 0
    STOP = int(sys.argv[sys.argv.index("--stop") + 1]) if "--stop" in sys.argv else len(EDL)   # parts render in parallel
    written = starts[RES] if RES else 0; prev_tail = []
    edl_log = []
    for ii, it in enumerate(EDL):
        for k in [k for k in caps_cache if isinstance(k, tuple)]: del caps_cache[k]   # captions of earlier shots
        if RES and ii < RES - 1: continue
        if ii >= STOP: break
        tin = it[4]["tin"]; n_ov = tin[1] if tin[0] in ("fade", "bloom") and ii > 0 else 0
        nb = tin[1] if tin[0] == "black" else 0
        n_it = item_frames(it)
        nxt = EDL[ii + 1][4]["tin"] if ii + 1 < len(EDL) else ("cut",)
        nb_out = nxt[1] if nxt[0] == "black" else 0
        n_keep = nxt[1] if nxt[0] in ("fade", "bloom") else 0
        edl_log.append(dict(i=ii, kind=it[0], src=os.path.basename(it[1]), t0=it[2], t1=it[3], start=round(starts[ii] / FPS, 2), frames=n_it, tin=list(tin)))
        cur_tail = []
        for fr, j, n in frames_of(it):
            if written >= total: break
            if RES and ii == RES - 1 and j < n - n_keep: continue   # resume: only this item's crossfade tail is needed
            fr = decorate(fr, it, j, n)
            if j < nb: fr = (fr * ease((j + 1) / (nb + 1))).astype(np.uint8)
            if n - j <= nb_out: fr = (fr * ease((n - j) / (nb_out + 1))).astype(np.uint8)
            if j < n_ov and j < len(prev_tail):
                prev = prev_tail[j]
                if tin[0] == "fade":
                    a = ease((j + 1) / (n_ov + 1)); fr = cv2.addWeighted(prev, 1 - a, fr, a, 0)
                elif tin[0] == "bloom":   # heat-bloom join: the flame burst flares, the shots swap under its peak
                    dt = (j + 0.5 - n_ov / 2) / FPS
                    sb = bloom_env(dt); a = ease((j + 0.5) / n_ov * 2.6 - 0.8)   # the swap takes ~4 frames at the peak
                    fr = heat_bloom(fr, sb, it[1] == V2, mix=(prev, a))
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
        if RES and ii == RES - 1: print("resume tail ready, writing from frame", written, flush=True); continue
        print("item %d done, written %d" % (ii, written), flush=True)
        if written >= total: break
    if STOP < len(EDL):   # the next part re-makes this tail and dissolves it into its first item
        enc.stdin.close(); enc.wait(); print("part done, frames", written, flush=True); return
    for fr in prev_tail:
        enc.stdin.write(fr.tobytes()); written += 1
    enc.stdin.close(); enc.wait()
    if RES: print("part done, frames", written, flush=True); return   # last part: the sound is made by --audio-only
    json.dump(dict(total_s=T / FPS, items=edl_log), open(OUT + ".edl.json", "w"), indent=1)
    build_audio(starts, T if not PREVIEW else total)
    a = OUT + ".mix.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", OUT + ".video.mp4", "-i", a, "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-shortest", OUT], check=True)

# ---------------------------------------------------------------- sound
def read_audio(path, t0, dur, tempo=1.0):
    if tempo < 0.5:   # atempo can't slow below 0.5 (it returned nothing, so slow clips were silent):
        # keep the shot's own sound at natural speed and loop it, with crossfades, to the slowed length
        n = int(round(dur / tempo * SR))
        src = read_audio(path, max(0, t0 - 2.0), max(dur + 4.0, 8.0))   # a long pool around the moment
        if not np.any(src): return np.zeros((n, 2), np.float32)
        return grain_bed(src, n, seed=int(t0 * 100) % 9973)   # random grains, so it never repeats on a beat
    # the generated sources are clipped and crackly: de-click and roll off the harsh top before anything else
    af = ["-af", "adeclick=t=1.5,adeclip,lowpass=f=9000:p=2,alimiter=limit=0.9:level=false" + (f",atempo={tempo}" if tempo != 1.0 else "")]
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0, t0):.4f}", "-t", f"{dur:.4f}", "-i", path, "-vn"] + af + ["-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    dur = dur / tempo
    x = np.frombuffer(r.stdout, np.float32).reshape(-1, 2).copy()
    n = int(round(dur * SR))
    if len(x) < n: x = np.vstack([x, np.zeros((n - len(x), 2), np.float32)])
    if t0 < 0: x = np.vstack([np.zeros((int(-t0 * SR), 2), np.float32), x])[:n]
    return x[:n]

def grain_bed(pool, n, seed=0, gmin=1.6, gmax=3.2, xf=0.7):
    """a bed of length n from random grains of pool, crossfaded, so it never repeats on a beat"""
    fl = 1200; nfr = len(pool) // fl   # drop the pool's gaps first (25 ms frames well under the median level)
    if nfr:
        rms = np.sqrt(np.mean(pool[:nfr * fl].reshape(nfr, fl, 2) ** 2, axis=(1, 2))) + 1e-9
        pool = pool[:nfr * fl].reshape(nfr, fl, 2)[rms > 0.35 * np.median(rms)].reshape(-1, 2)
    gmax = min(gmax, len(pool) / SR - xf - 0.1); gmin = min(gmin, gmax * 0.6)   # short pools: shorter grains
    if gmin < 0.5 or not np.any(pool): return np.zeros((n, 2), np.float32)
    rng = np.random.default_rng(seed); X = int(xf * SR)
    w = np.sin(np.linspace(0, np.pi / 2, X))[:, None]
    def grain():
        L = int(rng.uniform(gmin, gmax) * SR) + X
        s0 = int(rng.uniform(0, len(pool) - L)); return pool[s0:s0 + L]
    out = grain()
    while len(out) < n:
        g = grain()
        out = np.vstack([out[:-X], out[-X:] * np.cos(np.linspace(0, np.pi / 2, X))[:, None] + g[:X] * w, g[X:]])
    return out[:n].astype(np.float32)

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
    env = np.minimum(1, t / 0.9) ** 2 * np.exp(-t / 2.4)
    sub = np.sin(2 * np.pi * 41 * t) * np.exp(-t / 1.6)
    s = (0.32 * chord * env + 0.45 * sub * np.exp(-t / 1.6) * np.minimum(1, t / 0.9) ** 2)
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
            src, a_src = aud(p, a); b_src = a_src + (b - a)
            x = read_audio(src, a_src - PAD, (b_src - a_src) + 2 * PAD, tempo=o.get("speed", 1.0))
            fl = int(2 * PAD * SR); ramp = np.sin(np.linspace(0, np.pi / 2, fl)) ** 1
            x[:fl] *= ramp[:, None]; x[-fl:] *= ramp[::-1, None]
            if o["tin"][0] == "bloom": place(whoosh(1.0, 0.32), t_out + o["tin"][1] / 2 / FPS - 0.55)
            if o["tin"][0] == "black":   # the sound comes up with the picture out of black
                fb = min(len(x), int((o["tin"][1] / FPS + 0.6) * SR)); x[:fb] *= (np.linspace(0, 1, fb) ** 2)[:, None]
            g = 1.0
            # even out clip levels: quiet generator audio is lifted (bounded), loud clips trimmed
            rms = float(np.sqrt(np.mean(x ** 2)) + 1e-6)
            g *= float(np.clip(0.06 / rms, 0.5, 3.2))
            for ex in o.get("exs", []):   # the shot's sound dips under an explainer, then comes back
                e0, e1 = ex["t"]; tt = (a - PAD) + np.arange(len(x)) / SR
                d = np.clip(np.minimum((tt - e0) / 0.7, (e1 - tt) / 0.9), 0, 1)
                x *= (1 - 0.68 * d * d * (3 - 2 * d))[:, None]
                place(whoosh(0.9, 0.3), t_out + (e0 - a) - 0.2)
            if p in (N13, N13H) and a < 3.0:   # burnout into the ending: ease in, don't jump
                fi = int(0.6 * SR); x[:fi] *= np.linspace(0, 1, fi)[:, None] ** 2; g *= 0.75
            place(x, t_out - PAD, g)
            if o.get("carry"):   # the sound of the shot before runs on under this one's quiet start
                cp, ct, cd = o["carry"]; y = read_audio(*aud(cp, ct), cd); y *= (np.linspace(1, 0, len(y)) ** 1.5)[:, None]
                y[:int(.25 * SR)] *= np.linspace(0, 1, int(.25 * SR))[:, None]
                place(y, t_out, float(np.clip(0.06 / (np.sqrt(np.mean(y ** 2)) + 1e-6), 0.3, 2.0)))
            if p in LAB_HD: place(whoosh(0.9, 0.45), t_out - 0.35)
            if o.get("title"): place(drone(12.0, 49), t_out + 0.6, 0.9); place(sub_hit(2.4, 41), t_out + 1.6, 0.5)
            if o.get("chapter"): place(drone(7.0, 46), t_out + 0.4, 0.7)
        elif k == "hold":
            if o.get("endcard"):
                place(sting(n_s + 0.4), t_out - 0.6, 0.6)
            else:
                # carry the room: a quiet drone plus the source's tail, ducked
                place(drone(n_s + 0.6, 52 if o.get("labels") else 49), t_out - 0.3, 1.0)
                tail = read_audio(*aud(p, a - 0.5), 1.0) * np.linspace(1, 0, SR)[:, None]
                place(tail, t_out, 0.5)
                place(whoosh(0.8, 0.35), t_out - 0.2)
        elif k == "explain":
            # the room carries on under the panel; the shot's own sound is ducked right down
            place(drone(n_s + 0.8, 52), t_out - 0.4, 0.15)
            place(whoosh(0.9, 0.25), t_out + 0.5)
            # a 9 s pool of the shot's own sound around this moment, gaps dropped, then rebuilt as a texture of
            # random grains (1.6-3.2 s, from random places in the pool) joined by long equal-power crossfades:
            # no phrase comes back on a fixed beat, so the bed is never heard as a loop
            _src, _t = aud(p, a); pool = read_audio(_src, max(0, _t - 4.0), 9.0)
            amb = grain_bed(pool, int(n_s * SR), seed=int(a * 100) % 9973)
            ramp = np.minimum(1, np.arange(len(amb)) / SR / 1.0) * np.minimum(1, (len(amb) - np.arange(len(amb))) / SR / 1.2)
            amb *= float(np.clip(0.02 / (np.sqrt(np.mean(amb ** 2)) + 1e-6), 0, 3))   # ~10 dB under the clips' level
            place(amb * ramp[:, None], t_out, 1.0)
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
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", tmp, "-af", "lowpass=f=17000,acompressor=threshold=0.1:ratio=3:attack=15:release=250:makeup=1,loudnorm=I=-15:TP=-1.5:LRA=20:print_format=json", "-f", "null", "-"], capture_output=True, text=True)
    js = r.stderr[r.stderr.rindex("{"):r.stderr.rindex("}") + 1]; m = json.loads(js)
    af = ("lowpass=f=17000,acompressor=threshold=0.1:ratio=3:attack=15:release=250:makeup=1,loudnorm=I=-15:TP=-1.5:LRA=20:measured_I={input_i}:measured_TP={input_tp}:measured_LRA={input_lra}:"
          "measured_thresh={input_thresh}:offset={target_offset}:linear=true,afade=t=in:d=0.05,aresample=192000,alimiter=limit=0.72:attack=1:release=80:level=false,aresample=48000").format(**m)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-af", af, "-ar", str(SR), OUT + ".mix.wav"], check=True)
    # sound bed for the narration mix
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", OUT + ".mix.wav", "-c:a", "flac", OUT[:-4] + "-sfx-bed.flac"], check=True)

if __name__ == "__main__":
    main()
