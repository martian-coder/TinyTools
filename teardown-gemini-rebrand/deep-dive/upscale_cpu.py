"""AI upscale of a source clip on the CPU, straight to a 1080p master: python3 upscale_cpu.py <job>
Real-ESRGAN realesr-general-x4v3 (denoise 0.5), the model the opening scene was upscaled with; weights in $SR_WEIGHTS
(github.com/xinntao/Real-ESRGAN, release v0.2.5.0). 4x up, area-averaged to 1080p, a quarter of the plain upscale mixed
back so metal keeps its texture. Clips are cropped before upscaling, past the simulator's menus and the generator mark."""
import sys, os, glob, subprocess, time
import cv2, numpy as np, torch, clean_journal, clean_tyres, livery_rebuild
from torch import nn
HERE = os.path.dirname(os.path.abspath(__file__)); UP = os.environ.get("UPLOADS", "/root/.claude/uploads/3c22eb68-44ea-5ca6-86f4-bcbe2fe62fe0")
#       source, first frame, last frame, crop x0 y0 w h (source px), working width, pointer lines painted out
JOBS = {"N05_air": (UP + "/781db0e3*", 0, 125, (222, 128, 838, 471), 838, False),
        "N05_valve": (UP + "/781db0e3*", 142, 229, (490, 240, 476, 268), 476, True),
        "V2_tear": (HERE + "/../renders/byteflare-v12-teardown-master-v2.mp4", 0, 232, (0, 0, 1920, 1080), 1280, False),
        "N00_fire": (UP + "/511b75a7*", 0, 260, (170, 186, 952, 534), 952, False),
        "N14_fire": (UP + "/7de78dac*", 0, 121, (241, 96, 819, 461), 819, False),
        "N14_journal": (UP + "/7de78dac*", 138, 239, (241, 96, 819, 461), 819, "journal"),
        "N00_crank": (UP + "/511b75a7*", 264, 582, (0, 0, 1124, 632), 1124, False),
        "N00_diff": (UP + "/511b75a7*", 612, 728, (0, 0, 1280, 720), 1280, "star"),
        "TRK": (UP + "/2fe9e65f*", 132, 239, (0, 0, 1280, 720), 1280, "star"),
        "COOL": (UP + "/142d8910*", 756, 958, (0, 0, 1280, 720), 1280, "star"),
        "TOP": (UP + "/7bfe3e21*", 368, 479, (0, 0, 1280, 720), 1280, "tyres"),
        "REAR": (UP + "/2fe9e65f*", 0, 82, (0, 0, 1280, 720), 1280, "star"),
        "WHEEL": (UP + "/7bfe3e21*", 0, 84, (0, 0, 1280, 720), 1280, "tyres"),
        "SIDE": (UP + "/7bfe3e21*", 84, 276, (0, 0, 1280, 720), 1280, "tyres"),
        "BLACK": (UP + "/88df56be*", 792, 969, (0, 0, 1280, 720), 1280, "tyres"),
        "RED": (UP + "/2c14fd83*", 804, 921, (0, 0, 1280, 720), 1280, "tyres"),
        "SOUND": (UP + "/511b75a7*", 752, 980, (0, 0, 1280, 720), 1280, "star")}
_m = np.zeros((720, 1280), np.uint8); cv2.circle(_m, (1160, 600), 36, 255, -1)
_a = cv2.GaussianBlur(_m.astype(np.float32) / 255, (0, 0), 4)[..., None]; _k = 1 - cv2.dilate(_m, np.ones((9, 9))) / 255.
def unstar(f):
    """the generator's star: real floor from just beside it, matched to the light around the hole"""
    F = f.astype(np.float32); don = np.roll(F, 84, 1); bl = lambda z: cv2.GaussianBlur(z, (0, 0), 26); n = bl(_k) + 1e-3
    low = np.dstack([bl(F[..., c] * _k) / n for c in range(3)]); return np.clip(F * (1 - _a) + (low + don - bl(don)) * _a, 0, 255).astype(np.uint8)

DT = torch.bfloat16 if torch.cpu._is_amx_tile_supported() else torch.float32   # same picture to within a grey level, over twice as fast
class Net(nn.Module):
    def __init__(s, nf=64, nc=32):
        super().__init__(); b = [nn.Conv2d(3, nf, 3, 1, 1), nn.PReLU(nf)]
        for _ in range(nc): b += [nn.Conv2d(nf, nf, 3, 1, 1), nn.PReLU(nf)]
        s.body = nn.ModuleList(b + [nn.Conv2d(nf, 48, 3, 1, 1)]); s.up = nn.PixelShuffle(4)
    def forward(s, x):
        o = x
        for l in s.body: o = l(o)
        return s.up(o) + nn.functional.interpolate(x, scale_factor=4, mode="nearest")

def load(dn=0.5):
    d = os.environ["SR_WEIGHTS"]; w = [torch.load(f"{d}/realesr-general-{n}x4v3.pth", map_location="cpu", weights_only=True)["params"] for n in ("", "wdn-")]
    n = Net(); n.load_state_dict({k: w[0][k] * dn + w[1][k] * (1 - dn) for k in w[0]}); return n.eval().to(DT).to(memory_format=torch.channels_last)

def up(n, f):
    x = torch.from_numpy(f[:, :, ::-1].copy()).float().permute(2, 0, 1)[None].div(255).to(DT)
    with torch.inference_mode(): y = n(x.to(memory_format=torch.channels_last))
    return (y[0].float().permute(1, 2, 0).clamp(0, 1).numpy()[:, :, ::-1] * 255).astype(np.float32)

REF_I = 9        # the last frames before the arrow is drawn over the right-hand spring
def _masks(f, i):
    """(arrow on the right, pointer lines on the left) for one raw crop"""
    b, g, r = [z.astype(np.int16) for z in cv2.split(f)]; H, W = f.shape[:2]; yy, xx = np.mgrid[0:H, 0:W] / np.float32([[[H]], [[W]]])
    thin = lambda z, k: cv2.morphologyEx(np.clip(z + 100, 0, 255).astype(np.uint8), cv2.MORPH_TOPHAT, np.ones((k, k), np.uint8))
    grow = lambda m, k, n: cv2.dilate(cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((k, k), np.uint8)), np.ones((3, 3), np.uint8), iterations=n)
    cyan = thin(np.minimum(b, g) - r, 13) > 9
    arc = grow(cyan & (xx > .5), 7, 2) if i > REF_I else np.zeros((H, W), np.uint8)
    top = (thin(np.minimum(r, g) - b, 9) > 7) & (((xx > .74) & (yy < .40)) | ((xx < .21) & (yy < .25)))      # dashed line, top corners
    left = grow(cyan & (xx < .5), 5, 1) | grow(top, 7, 3)
    ys, xs = np.nonzero((np.minimum(b, g) - r > 25) & (xx > .15) & (xx < .45) & (yy > .78))
    if len(xs):      # the amber pointer hangs just below the end of the cyan one, on a guide of the same colour: drawn, not detected
        x = xs.max() - 1.5; y = np.median(ys[xs > xs.max() - 4]); k = i / 86
        ax, ay = x + 2 + .8 * k, y + 17.4 + 4.6 * k; sl = -.49 + .09 * k; P = lambda u, v: (int(round(u * 16)), int(round(v * 16)))
        cv2.line(left, P(ax, ay), P(ax - 90, ay - 90 * sl), 1, 6, cv2.LINE_8, 4); cv2.circle(left, P(ax, ay), 92, 1, -1, cv2.LINE_8, 4)
        cv2.line(left, P(x, y), P(x - 200, y - 200 * (-.006 + .044 * k)), 1, 5, cv2.LINE_8, 4)
        cv2.circle(left, P(x, y), 72, 1, -1, cv2.LINE_8, 4)
    return arc, left

_T = {}
def _track():
    """where every raw frame's right-hand side sits in the arrow-free frame (affine, tracked frame to frame off the arrow, then smoothed)"""
    import glob
    src, a, b, (x, y, w, h), _, _ = JOBS["N05_valve"]; c = cv2.VideoCapture(glob.glob(src)[0]); c.set(1, a + REF_I)
    ref = c.read()[1]; _T["ref"] = ref; prev = cv2.cvtColor(ref, cv2.COLOR_BGR2GRAY); M = np.eye(3); out = {REF_I: np.eye(3)}
    for i in range(REF_I + 1, b - a + 1):
        f = c.read()[1]; g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
        m = np.zeros(g.shape, np.uint8); z = m[y + 40:y + h, x + int(.6 * w):x + int(.9 * w)]; z[:] = 255
        arc = cv2.dilate(_masks(f[y:y + h, x:x + w], i)[0], np.ones((9, 9), np.uint8)); m[y:y + h, x:x + w][arc > 0] = 0
        q = cv2.goodFeaturesToTrack(g, 400, .005, 4, mask=m); p, st, _ = cv2.calcOpticalFlowPyrLK(g, prev, q, None, winSize=(21, 21))
        A, _ = cv2.estimateAffine2D(q[st > 0], p[st > 0], ransacReprojThreshold=.7); M = M @ np.vstack([A, [0, 0, 1]]); out[i] = M.copy(); prev = g
    ks = sorted(out); V = np.stack([out[k][:2].ravel() for k in ks]); n = 3
    Vp = np.pad(V, ((n, n), (0, 0)), "reflect", reflect_type="odd"); V = np.stack([Vp[k:k + 2 * n + 1].mean(0) for k in range(len(V))])
    _T["M"] = {k: v.reshape(2, 3) for k, v in zip(ks, V)}

def no_pointers(f, i):
    """the simulator's pointer lines come off; under the moving arrow the real spring is put back from the frame before it appeared"""
    arc, left = _masks(f, i); out = cv2.inpaint(f, left, 3, cv2.INPAINT_TELEA)
    if not arc.any(): return out
    if not _T: _track()
    x, y, w, h = JOBS["N05_valve"][3]; H, W = f.shape[:2]
    A = _T["M"][i]; S = np.float64([[1, 0, x], [0, 1, y], [0, 0, 1]]); A = (A @ S).astype(np.float32)      # crop -> reference frame
    mx, my = [(A[k, 0] * np.arange(W, dtype=np.float32)[None] + A[k, 1] * np.arange(H, dtype=np.float32)[:, None] + A[k, 2]) for k in (0, 1)]
    warp = lambda u, v: cv2.remap(_T["ref"], u.astype(np.float32), v.astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    base = cv2.inpaint(f, arc, 4, cv2.INPAINT_TELEA); G = lambda z: cv2.cvtColor(z, cv2.COLOR_BGR2GRAY)
    fl = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM).calc(G(base), G(warp(mx, my)), None)     # the small rest: the spring closing, parallax
    k = 1 - cv2.dilate(arc, np.ones((3, 3), np.uint8)).astype(np.float32); bl = lambda z, s: cv2.GaussianBlur(z, (0, 0), s)
    n = bl(k, 6) + 1e-3; fl = np.dstack([bl(fl[..., c] * k, 6) / n for c in (0, 1)])
    r = warp(mx + fl[..., 0], my + fl[..., 1]).astype(np.float32)
    gain = np.dstack([(bl(f[..., c] * k, 7) + .02) / (bl(r[..., c] * k, 7) + .02) for c in range(3)]).clip(.6, 1.6)
    m = np.clip(bl(cv2.dilate(arc, np.ones((3, 3), np.uint8)).astype(np.float32), .8) * 1.2, 0, 1)[..., None]
    m = m * np.clip((np.arange(H) / H - .22) / .05, 0, 1)[:, None, None]; out = cv2.inpaint(out, arc, 4, cv2.INPAINT_TELEA)      # the tappet above slides on its own
    return np.clip(out * (1 - m) + r * gain * m, 0, 255).astype(np.uint8)

if __name__ == "__main__":
    for job in sys.argv[1:]:
        src, a, b, (x, y, w, h), ww, clean = JOBS[job]; net = load(); c = cv2.VideoCapture(glob.glob(src)[0]); c.set(1, a)
        out = f"{HERE}/src1080/{job}.mp4"; t = time.time()
        p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "1920x1080", "-r", "24", "-i", "-", "-c:v", "libx264", "-preset", "medium",
                              "-crf", "13", "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-vf", "scale=out_color_matrix=bt709", out + ".part.mp4"], stdin=subprocess.PIPE)
        for i in range(a, b + 1):
            ok, f = c.read()
            if not ok: break
            if clean in ("star", "tyres"): f = unstar(f)
            if clean == "tyres": f = clean_tyres.clean_take(f, i) if job in ("SIDE", "WHEEL") else clean_tyres.clean(f)
            if job in ("BLACK", "RED"): f = livery_rebuild.paint(f, job, i)
            f = f[y:y + h, x:x + w]
            if clean == "journal": f = clean_journal.clean(f, i - a)
            if clean is True: f = no_pointers(f, i - a)
            g = f if ww == w else cv2.resize(f, (ww, round(h * ww / w)), interpolation=cv2.INTER_AREA)
            r = cv2.resize(up(net, g), (1920, 1080), interpolation=cv2.INTER_AREA)
            o = cv2.resize(f, (1920, 1080), interpolation=cv2.INTER_LANCZOS4).astype(np.float32)
            p.stdin.write(np.clip(.75 * r + .25 * o, 0, 255).round().astype(np.uint8).tobytes())
            if (i - a) % 20 == 0: print(job, i, f"{time.time() - t:.0f}s", flush=True)
        p.stdin.close(); p.wait(); os.replace(out + ".part.mp4", out); print(job, "done", flush=True)
