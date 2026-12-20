"""Remove the generator sparkle (bottom right) from a still image: copy nearby real texture into
the spot and blend it with Poisson cloning. usage: python3 unspark_still.py <in> <out.png> [preview.png]"""
import sys
import cv2
import numpy as np
from PIL import Image

import argparse
ap = argparse.ArgumentParser()
ap.add_argument("src"); ap.add_argument("out"); ap.add_argument("preview", nargs="?")
ap.add_argument("--star", nargs=3, type=float, help="force the star centre x, y and size r")
ap.add_argument("--offsets", type=str, help="texture source offsets, e.g. \"-200,0;-240,10\"")
ap.add_argument("--protect", type=float, default=0, help="keep original pixels brighter than this (graphics over the star)")
args = ap.parse_args()
src, out = args.src, args.out
img = cv2.cvtColor(np.array(Image.open(src).convert("RGB")), cv2.COLOR_RGB2BGR)
H, W = img.shape[:2]
g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
# the generator's mark is a 4-point star (an astroid, |x|^(2/3)+|y|^(2/3) <= r^(2/3)) at a fixed spot near
# 90.9 % / 84.3 % of the frame. Fit its centre and size by maximising inside-vs-ring contrast.
yy, xx = np.mgrid[-40:41, -40:41].astype(np.float32)


def astroid(r):
    return (np.abs(xx) ** (2 / 3) + np.abs(yy) ** (2 / 3)) <= r ** (2 / 3)


best = None
for r in np.arange(14, 34, 1.0):
    inside = astroid(r)
    ring = astroid(r + 6) & ~astroid(r + 2)
    for cy in range(int(H * 0.80), int(H * 0.885), 1):
        for cx in range(int(W * 0.885), int(W * 0.935), 1):
            patch = g[cy - 40:cy + 41, cx - 40:cx + 41]
            c = patch[inside].mean() - patch[ring].mean()
            if best is None or c > best[0]:
                best = (c, r, cx, cy)
c, r, cx0, cy0 = best
if args.star:
    cx0, cy0, r = int(args.star[0]), int(args.star[1]), args.star[2]
print("star fit: centre (%d,%d) r %.0f contrast %.1f" % (cx0, cy0, r, c))
mask = np.zeros((H, W), np.uint8)
mask[cy0 - 40:cy0 + 41, cx0 - 40:cx0 + 41][astroid(r + 5)] = 255  # include the soft glow
mask = cv2.dilate(mask, np.ones((5, 5), np.uint8))
ys, xs = np.where(mask > 0)
cx, cy = int((xs.min() + xs.max()) / 2), int((ys.min() + ys.max()) / 2)
bx0, by0, bx1, by1 = xs.min() - 6, ys.min() - 6, xs.max() + 7, ys.max() + 7
band = (cv2.dilate(mask, np.ones((21, 21), np.uint8)) > 0) & (mask == 0)
best_e, best_src = 1e9, None
OFFS = [tuple(int(v) for v in o.split(',')) for o in args.offsets.split(';')] if args.offsets else \
    [(-90, 0), (-130, 0), (-160, 0), (-200, 0), (70, 0), (-90, 25), (-130, 25)]  # same-row floor matches best
for dx, dy in OFFS:
    if bx0 + dx < 0 or by0 + dy < 0 or by1 + dy > H:
        continue
    shifted = img.copy()
    shifted[by0:by1, bx0:bx1] = img[by0 + dy:by1 + dy, bx0 + dx:bx1 + dx]
    e = np.abs(shifted.astype(np.float32) - img.astype(np.float32))[band].mean()
    # penalise sources carrying strong lines (rulers, panel seams) that the hole's surroundings don't have
    gs = cv2.cvtColor(shifted, cv2.COLOR_BGR2GRAY).astype(np.float32)
    gm = np.hypot(cv2.Sobel(gs, cv2.CV_32F, 1, 0), cv2.Sobel(gs, cv2.CV_32F, 0, 1))
    e += 0.15 * max(0.0, np.percentile(gm[mask > 0], 99) - np.percentile(gm[band], 99))
    if e < best_e:
        best_e, best_src = e, shifted
# direct texture copy (Poisson blending would drag the glow back in), brightness-matched, feathered
gain = (img[band].astype(np.float32).mean(0) + 1) / (best_src[band].astype(np.float32).mean(0) + 1)
a = cv2.GaussianBlur(mask.astype(np.float32) / 255, (0, 0), 2.0)[..., None]
if args.protect:
    keep = cv2.dilate((g > args.protect).astype(np.uint8), np.ones((3, 3), np.uint8)).astype(np.float32)
    a = a * (1 - cv2.GaussianBlur(keep, (0, 0), 0.8))[..., None]
res = np.clip(img * (1 - a) + best_src.astype(np.float32) * gain * a, 0, 255).astype(np.uint8)
Image.fromarray(cv2.cvtColor(res, cv2.COLOR_BGR2RGB)).save(out)
print(out, "sparkle box", (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())), "border err %.1f" % best_e)
if args.preview:
    a = img[by0 - 60:by1 + 60, bx0 - 80:bx1 + 60]
    b = res[by0 - 60:by1 + 60, bx0 - 80:bx1 + 60]
    cv2.imwrite(args.preview, cv2.resize(np.hstack([a, b]), None, fx=2, fy=2))
