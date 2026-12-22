"""AI upscale of a source clip on the CPU, straight to a 1080p master: python3 upscale_cpu.py <job>
Real-ESRGAN realesr-general-x4v3 (denoise 0.5), the model the opening scene was upscaled with; weights in $SR_WEIGHTS
(github.com/xinntao/Real-ESRGAN, release v0.2.5.0). 4x up, area-averaged to 1080p, a quarter of the plain upscale mixed
back so metal keeps its texture. Clips are cropped before upscaling, past the simulator's menus and the generator mark."""
import sys, os, glob, subprocess, time
import cv2, numpy as np, torch
from torch import nn
HERE = os.path.dirname(os.path.abspath(__file__)); UP = os.environ.get("UPLOADS", "/root/.claude/uploads/3c22eb68-44ea-5ca6-86f4-bcbe2fe62fe0")
#       source, first frame, last frame, crop x0 y0 w h (source px), working width, pointer lines painted out
JOBS = {"N05_air": (UP + "/781db0e3*", 0, 125, (222, 128, 838, 471), 838, False),
        "N05_valve": (UP + "/781db0e3*", 142, 229, (490, 240, 476, 268), 476, True),
        "V2_tear": (HERE + "/../renders/byteflare-v12-teardown-master-v2.mp4", 0, 232, (0, 0, 1920, 1080), 1280, False),
        "N00_fire": (UP + "/511b75a7*", 0, 260, (170, 186, 952, 534), 952, False)}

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
    n = Net(); n.load_state_dict({k: w[0][k] * dn + w[1][k] * (1 - dn) for k in w[0]}); return n.eval().to(memory_format=torch.channels_last)

def up(n, f):
    x = torch.from_numpy(f[:, :, ::-1].copy()).float().permute(2, 0, 1)[None] / 255
    with torch.inference_mode(): y = n(x.to(memory_format=torch.channels_last))
    return (y[0].permute(1, 2, 0).clamp(0, 1).numpy()[:, :, ::-1] * 255).astype(np.float32)

def no_pointers(f, i):
    """the simulator's thin cyan / amber pointer lines and dots (not the gold oil spray, upper middle)"""
    b, g, r = [z.astype(np.int16) for z in cv2.split(f)]; H, W = f.shape[:2]; yy, xx = np.mgrid[0:H, 0:W] / np.float32([[[H]], [[W]]])
    thin = lambda z, k: cv2.morphologyEx(np.clip(z + 100, 0, 255).astype(np.uint8), cv2.MORPH_TOPHAT, np.ones((k, k), np.uint8))
    cyan = thin(np.minimum(b, g) - r, 13) > 10
    zone = ((xx > .74) & (yy < .40)) | ((xx < .21) & (yy < .25)) | ((xx < .34) & (yy > .82))
    amber = (thin(np.minimum(r, g) - b, 9) > 7) & zone
    grow = lambda m, n: cv2.dilate(cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8)), np.ones((3, 3), np.uint8), iterations=n)
    cm = grow(cyan, 2); m = cm | grow(amber, 3)
    out = cv2.inpaint(f, m, 4, cv2.INPAINT_TELEA)
    # the metal under the cyan arc is neutral grey and its red channel is nearly untouched: keep the coils' shape from it
    a = cv2.GaussianBlur(cm.astype(np.float32), (0, 0), .8)[..., None] * .38 * ((xx > .60) & (xx < .82) & (yy < .75))[..., None]
    return np.clip(out * (1 - a) + f[..., 2:3].astype(np.float32) * np.float32([1.06, 1.03, 1.0]) * a, 0, 255).astype(np.uint8)

if __name__ == "__main__":
    for job in sys.argv[1:]:
        src, a, b, (x, y, w, h), ww, clean = JOBS[job]; net = load(); c = cv2.VideoCapture(glob.glob(src)[0]); c.set(1, a)
        out = f"{HERE}/src1080/{job}.mp4"; t = time.time()
        p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "1920x1080", "-r", "24", "-i", "-", "-c:v", "libx264", "-preset", "medium",
                              "-crf", "13", "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-vf", "scale=out_color_matrix=bt709", out + ".part.mp4"], stdin=subprocess.PIPE)
        for i in range(a, b + 1):
            ok, f = c.read()
            if not ok: break
            f = f[y:y + h, x:x + w]
            if clean: f = no_pointers(f, i)
            g = f if ww == w else cv2.resize(f, (ww, round(h * ww / w)), interpolation=cv2.INTER_AREA)
            r = cv2.resize(up(net, g), (1920, 1080), interpolation=cv2.INTER_AREA)
            o = cv2.resize(f, (1920, 1080), interpolation=cv2.INTER_LANCZOS4).astype(np.float32)
            p.stdin.write(np.clip(.75 * r + .25 * o, 0, 255).round().astype(np.uint8).tobytes())
            if (i - a) % 20 == 0: print(job, i, f"{time.time() - t:.0f}s", flush=True)
        p.stdin.close(); p.wait(); os.replace(out + ".part.mp4", out); print(job, "done", flush=True)
