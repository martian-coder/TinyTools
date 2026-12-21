"""Camera moves over the owner's cleaned V12 plates (2720x1530), rendered at the exact length each film slot needs,
so build_v4 plays them at speed 1.0 with no interpolation.
usage: python3 make_moves.py [OUTDIR]   (default: this folder)

Each move is a 16:9 crop window (x0, y0, width, in plate pixels) eased from start to end with a cosine curve.
BOXES gives explainer highlight boxes in plate pixels; box_at() maps them into film coordinates for a given time."""
import os, sys, subprocess, numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__))
FPS, W, H = 24, 1920, 1080
PW, PH = 2720, 1530

# name: (plate, seconds, start window, end window)
MOVES = {
    "V06_lift":    ("06_bodywork_lift_clean.png", 19.8, (0, 0, 2720), (560, 300, 2100)),     # slow push into the engine bay
    "V03_laser":   ("03_laser_clean.png",         13.6, (0, 0, 2720), (500, 0, 2000)),       # push in, tilting up to the intake
    "V01_explode": ("01_exploded_clean.png",      13.4, (0, 0, 2720), (300, 190, 2000)),     # slow push in
    "V02_top":     ("02_topdown_clean.png",       14.5, (210, 0, 2300), (210, 236, 2300)),   # crane down the trumpet rows
    "V04_chassis": ("04_chassis_close_clean.png", 13.6, (0, 150, 2200), (520, 150, 2200)),   # lateral pan left to right
    "L1_sump":     ("01_exploded_clean.png",       9.5, (760, 560, 1700), (900, 620, 1480)), # lower block and crank (dry sump)
    "L2_banks":    ("02_topdown_clean.png",        8.2, (260, 180, 2200), (560, 260, 1600)), # both rows of six
}
BOXES = {"L1_sump": (1000, 1000, 1680, 1460), "L2_banks": (1150, 330, 1580, 1020)}

def ease(u): return 0.5 - 0.5 * np.cos(np.pi * min(max(u, 0.0), 1.0))

def window(name, t):
    _, dur, a, b = MOVES[name]
    u = ease(t / dur)
    x0, y0, w = [a[i] + (b[i] - a[i]) * u for i in range(3)]
    h = w * 9 / 16
    x0 = min(max(x0, 0), PW - w); y0 = min(max(y0, 0), PH - h)
    return x0, y0, w, h

def box_at(name, t, box=None):
    x0, y0, w, h = window(name, t); bx = box or BOXES[name]; s = W / w
    return [(bx[0] - x0) * s, (bx[1] - y0) * s, (bx[2] - x0) * s, (bx[3] - y0) * s]

def render(name, out):
    plate, dur, _, _ = MOVES[name]
    img = cv2.imread(os.path.join(HERE, plate)); assert img.shape[:2] == (PH, PW), plate
    n = int(round(dur * FPS))
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS),
                            "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "14", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for k in range(n):
        x0, y0, w, h = window(name, k / FPS)
        s = W / w   # sub-pixel crop by affine warp: no stepping in slow moves
        M = np.float32([[s, 0, -x0 * s], [0, s, -y0 * s]])
        fr = cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_AREA if s < 1 else cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REFLECT)
        enc.stdin.write(fr.tobytes())
    enc.stdin.close(); enc.wait()

if __name__ == "__main__":
    od = sys.argv[1] if len(sys.argv) > 1 else HERE
    for nm in MOVES:
        render(nm, os.path.join(od, nm + ".mp4")); print(nm, "done", flush=True)
