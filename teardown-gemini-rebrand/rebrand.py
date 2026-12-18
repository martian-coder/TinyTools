"""Rebrand the user's Gemini teardown video with BYTEFLARE.

1. Removes the static generator sparkle in the bottom-right corner (inpainted every frame).
2. Tracks the car's sidepod while the car is on screen (until the first cut) and swaps the
   placeholder decal on it for a BYTEFLARE decal that moves with the bodywork.
3. Adds the BYTEFLARE watermark top right, as in our other videos. The original audio is kept.

usage: python3 rebrand.py <in.mp4> <out.mp4> <scratch dir> [preview_frame_numbers...]
"""

import os
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

SRC, OUT, TMP = sys.argv[1:4]
PREVIEW = [int(a) for a in sys.argv[4:]]
os.makedirs(TMP, exist_ok=True)
FONT = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
RED = (227, 23, 44)

cap = cv2.VideoCapture(SRC)
FPS = cap.get(cv2.CAP_PROP_FPS)
N = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
W, H = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
frames = []
while True:
    ok, f = cap.read()
    if not ok:
        break
    frames.append(f)
N = len(frames)

# ---- 1. sparkle mask: bright pixels that stay put in the median of the corner over the whole video
x0, y0, cw, ch = 1080, 540, 200, 140
stack = np.array([cv2.cvtColor(frames[i][y0:y0 + ch, x0:x0 + cw], cv2.COLOR_BGR2GRAY) for i in range(0, N, max(1, N // 60))])
med = np.median(stack, 0)
core = (med > 120).astype(np.uint8)
spark = np.zeros((H, W), np.uint8)
spark[y0:y0 + ch, x0:x0 + cw] = cv2.dilate(core, np.ones((9, 9), np.uint8))
sy, sx = np.where(spark > 0)
SB = (sx.min() - 12, sy.min() - 12, sx.max() + 13, sy.max() + 13)  # work box around it


def unspark(img):
    bx0, by0, bx1, by1 = SB
    roi = img[by0:by1, bx0:bx1]
    m = spark[by0:by1, bx0:bx1]
    fixed = cv2.inpaint(roi, m, 7, cv2.INPAINT_TELEA)
    # a little matched grain so the patch doesn't look smoother than the floor around it
    g = np.random.normal(0, 1.3, fixed.shape[:2])[..., None]
    soft = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 2.5)[..., None]
    soft = np.clip(soft * 1.6, 0, 1)
    roi[:] = np.clip(roi * (1 - soft) + (fixed + g) * soft, 0, 255).astype(np.uint8)
    return img


# ---- 2. car decal tracking, frames 0 .. CUT-1 (car is gone after the first cut at ~10.9 s)
CUT = int(round(10.875 * FPS))
REF = int(round(5.0 * FPS))
# placeholder decal on the black sidepod in the reference frame (x0, y0, x1, y1)
OLD = np.float32([[745, 97], [840, 97], [840, 141], [745, 141]])
BODY = (600, 30, 1000, 175)  # bodywork around the decal used for tracking


def gray(i):
    return cv2.cvtColor(frames[i], cv2.COLOR_BGR2GRAY)


# The placeholder badge is a bright, distinctive patch, so lock onto it directly with template
# matching on the original frames (drift-free), over a small range of scales.
PADT = 6
tx0, ty0, tx1, ty1 = int(OLD[0, 0]) - PADT, int(OLD[0, 1]) - PADT, int(OLD[1, 0]) + PADT, int(OLD[2, 1]) + PADT
TPL = gray(REF)[ty0:ty1, tx0:tx1].astype(np.float32)
SCALES = np.linspace(0.85, 1.2, 15)


def locate(i, guess, s_guess):
    g = gray(i).astype(np.float32)
    best = (-2, None, None)
    for s in SCALES[np.abs(SCALES - s_guess) <= 0.08]:
        t = cv2.resize(TPL, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        th, tw = t.shape
        gx, gy = guess
        sx0, sy0 = int(max(0, gx - tw / 2 - 45)), int(max(0, gy - th / 2 - 45))
        win = g[sy0:int(gy + th / 2 + 45), sx0:int(gx + tw / 2 + 45)]
        if win.shape[0] <= th or win.shape[1] <= tw:
            continue
        r = cv2.matchTemplate(win, t, cv2.TM_CCOEFF_NORMED)
        _, mv, _, ml = cv2.minMaxLoc(r)
        if mv > best[0]:
            best = (mv, (sx0 + ml[0] + tw / 2, sy0 + ml[1] + th / 2), s)
    return best


rc = ((tx0 + tx1) / 2, (ty0 + ty1) / 2)
pos = {REF: (rc, 1.0, 1.0)}
for rng in (range(REF + 1, CUT), range(REF - 1, -1, -1)):
    prev = REF
    for i in rng:
        sc, c, s = locate(i, pos[prev][0], pos[prev][1])
        pos[i] = (c, s, sc) if c is not None else pos[prev]
        prev = i
low = [i for i in pos if pos[i][2] < 0.5]
print("decal lock: min score %.2f, frames under 0.5: %d" % (min(v[2] for v in pos.values()), len(low)))
keys = sorted(pos)
arr = np.array([[pos[k][0][0], pos[k][0][1], pos[k][1]] for k in keys])
kern = np.array([1, 4, 6, 4, 1], np.float32) / 16
pad = np.pad(arr, ((2, 2), (0, 0)), mode="edge")
sm = np.array([np.convolve(pad[:, j], kern, mode="valid") for j in range(3)]).T
A = {}
for n, kk in enumerate(keys):
    cxk, cyk, sk = sm[n]
    A[kk] = np.float32([[sk, 0, cxk - sk * rc[0]], [0, sk, cyk - sk * rc[1]]])

# ---- BYTEFLARE decal artwork, drawn 4x and placed in REF coords
S = 4
dw, dh = 112, 30  # size in REF pixels
art = Image.new("RGBA", (dw * S, dh * S), (0, 0, 0, 0))
d = ImageDraw.Draw(art)
f = ImageFont.truetype(FONT, 17 * S)
word, track_px = "BYTEFLARE", 1.2 * S
ws = [f.getbbox(c)[2] for c in word]
tw = sum(ws) + track_px * (len(word) - 1)
x = (dw * S - tw) / 2
for c, w_ in zip(word, ws):
    d.text((x, 1 * S), c, font=f, fill=(238, 238, 238, 255))
    x += w_ + track_px
# red speed slash under the wordmark
d.polygon([(8 * S, 23 * S), ((dw - 14) * S, 23 * S), ((dw - 18) * S, 26.5 * S), (4 * S, 26.5 * S)], fill=RED + (255,))
art = np.array(art.resize((dw, dh) if False else (dw * S, dh * S)))
cx, cy = (OLD[0, 0] + OLD[1, 0]) / 2, (OLD[0, 1] + OLD[2, 1]) / 2 + 1
# art pixel -> REF coords
P = np.float32([[1 / S, 0, cx - dw / 2], [0, 1 / S, cy - dh / 2]])


def compose(M23, N23):
    return (np.vstack([M23, [0, 0, 1]]) @ np.vstack([N23, [0, 0, 1]]))[:2]


def redecal(img, Ai):
    # remove the placeholder decal
    q = cv2.transform(OLD[None], Ai)[0]
    m = np.zeros(img.shape[:2], np.uint8)
    cv2.fillConvexPoly(m, q.astype(np.int32), 255)
    m = cv2.dilate(m, np.ones((5, 5), np.uint8))
    x_, y_, w_, h_ = cv2.boundingRect(m)
    x_, y_ = max(0, x_ - 20), max(0, y_ - 20)
    roi = img[y_:y_ + h_ + 40, x_:x_ + w_ + 40]
    rm = m[y_:y_ + h_ + 40, x_:x_ + w_ + 40]
    roi[:] = cv2.inpaint(roi, rm, 9, cv2.INPAINT_TELEA)
    # paint the new decal, lit like the panel (sample the panel brightness around it)
    Mi = compose(Ai, P)
    rgba = cv2.warpAffine(art, Mi, (img.shape[1], img.shape[0]), flags=cv2.INTER_AREA if Mi[0, 0] < 1 else cv2.INTER_LINEAR)
    a = rgba[..., 3:4].astype(np.float32) / 255 * 0.9
    a = cv2.GaussianBlur(a, (0, 0), 0.45)[..., None]
    col = rgba[..., [2, 1, 0]].astype(np.float32)  # RGBA -> BGR
    ring = cv2.dilate(m, np.ones((25, 25), np.uint8)) & ~cv2.dilate(m, np.ones((9, 9), np.uint8))
    lum = float(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)[ring > 0].mean())
    shade = np.clip(0.62 + lum / 140, 0.62, 1.0)  # dim decal when the panel is in shadow
    img[:] = np.clip(img * (1 - a) + col * shade * a, 0, 255).astype(np.uint8)
    return img


# ---- 3. watermark top right, same style as our other videos
wf = ImageFont.truetype(FONT, 25)
wword, wt = "BYTEFLARE", 5
wws = [wf.getbbox(c)[2] for c in wword]
wm = Image.new("RGBA", (sum(wws) + wt * (len(wword) - 1) + 8, 38), (0, 0, 0, 0))
wd = ImageDraw.Draw(wm)
x = 4
for c, w_ in zip(wword, wws):
    wd.text((x, 3), c, font=wf, fill=RED + (225,))
    x += w_ + wt
wm = np.array(wm)
wa = wm[..., 3:4].astype(np.float32) / 255
wc = wm[..., [2, 1, 0]].astype(np.float32)
WX, WY = W - wm.shape[1] - 34, 26


def watermark(img):
    r = img[WY:WY + wm.shape[0], WX:WX + wm.shape[1]]
    r[:] = np.clip(r * (1 - wa) + wc * wa, 0, 255).astype(np.uint8)
    return img


def process(i):
    img = frames[i].copy()
    img = unspark(img)
    if i < CUT:
        img = redecal(img, A[i])
    return watermark(img)


if PREVIEW:
    for i in PREVIEW:
        cv2.imwrite(os.path.join(TMP, f"prev_{i:04d}.png"), process(i))
        cv2.imwrite(os.path.join(TMP, f"orig_{i:04d}.png"), frames[i])
    print("previews in", TMP)
    sys.exit()

enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                        "-i", SRC, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p",
                        "-c:a", "copy", "-shortest", "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
for i in range(N):
    enc.stdin.write(process(i).tobytes())
enc.stdin.close()
enc.wait()
print("wrote", OUT, N, "frames")
