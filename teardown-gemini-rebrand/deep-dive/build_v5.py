#!/usr/bin/env python3
"""BYTEFLARE · INSIDE THE V12, v5: every animation at its REAL speed, built and approved one scene at a time.

    python3 build_v5.py <out.mp4> --scene N

The owner's notes on v4c: the slow motion felt wrong. Here nothing is slowed: clips play at speed 1.0, and an
explainer sits over the footage while it keeps moving (the shot's own sound dips under it, then comes back).
Rendering machinery (decode, clean-up, captions, explainers, watermark, sound) is build_v4.py's.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cv2, numpy as np
import build_v4 as B

K, V2 = B.K, B.V2

def C(src, t0, t1, **kw):
    """a shot at its real speed"""
    kw.setdefault("tin", ("fade", 20)); kw["speed"] = 1.0
    return ("clip", src, t0, t1, kw)

def EX(t0, t1, title, lines, boxes, side=None, pw=None):
    """explainer from source time t0 to t1; boxes: [(source time, [x0, y0, x1, y1] in 1080p)] around the part"""
    return dict(t=(t0, t1), title=title, lines=lines, boxes=boxes, side=side, pw=pw)

N00F = B.HERE + "/src1080/N00_fire.mp4"   # the owner's firing cutaway, framed on pistons, headers and crank
N05A, N05V = B.HERE + "/src1080/N05_air.mp4", B.HERE + "/src1080/N05_valve.mp4"   # the owner's intake and valve close-ups (upscale_cpu.py)
B.HD_SRC.update([N00F, N05A, N05V])
B.VIDEO_OF[V2] = (B.HERE + "/src1080/V2_tear.mp4", 9.66); B.HD_SRC.add(B.VIDEO_OF[V2][0])
B.AUDIO_OF.update({N00F: B.HERE + "/src1080/N00_fire.m4a", N05A: B.HERE + "/src1080/N05.m4a", N05V: (B.HERE + "/src1080/N05.m4a", 142 / 24)})

_grain = np.random.default_rng(5).normal(0, 1.5, (1080 + 64, 1920 + 64, 1)).astype(np.float32); _gi = [0]
def grade(fr, p):
    """depth: local contrast, a gentle S curve with deeper blacks, richer reds and warm metal against cooler shadows.
    Fine moving grain at the end, so dark walls and floors keep smooth gradients instead of banding."""
    f = fr.astype(np.float32) / 255
    y = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY); s = cv2.resize(y, (480, 270), interpolation=cv2.INTER_AREA)
    big = cv2.resize(cv2.GaussianBlur(s, (0, 0), 14), (1920, 1080), interpolation=cv2.INTER_LINEAR)
    mid = np.clip(4 * y * (1 - y), 0, 1)
    y1 = y + .30 * (y - big) * mid + .45 * (y - cv2.GaussianBlur(y, (0, 0), 1.3))       # shape, then surface detail
    y1 = np.clip(y1, 0, 1); y1 = .62 * y1 + .38 * (y1 * y1 * (3 - 2 * y1)) + .035 * np.sin(np.pi * y1)     # S curve, mids held up
    f *= (np.clip(y1, 0, 1) / np.maximum(y, .012))[..., None].clip(.45, 1.9)
    g = cv2.cvtColor(np.clip(f, 0, 1), cv2.COLOR_BGR2GRAY)[..., None]
    red = np.clip((f[..., 2:3] - np.maximum(f[..., 0:1], f[..., 1:2])) * 3, 0, 1)
    f = g + (f - g) * (1.14 + .10 * red)
    sh = np.clip(1 - g / .35, 0, 1) * np.clip(g / .05, 0, 1); hi = np.clip((g - .45) / .4, 0, 1)
    f += sh * np.float32([.010, .002, -.006]) + hi * np.float32([-.012, .001, .010])
    if p == V2:   # the watermark baked into this master keeps its brand red
        h, w = B.wm_img.shape[:2]; x0 = 1920 - w - 48; k = np.clip(B.wm_img[:, :, 3:].astype(np.float32) / 120, 0, 1)
        r = f[40:40 + h, x0:x0 + w]; r[:] = r * (1 - k) + fr[40:40 + h, x0:x0 + w].astype(np.float32) / 255 * k
    if p == N05V:   # bright springs run behind the watermark here: a soft shadow in that corner keeps it readable
        f *= 1 - .62 * np.exp(-((np.arange(1920) - 1740) / 230.) ** 2 / 1.4)[None, :, None] * np.exp(-((np.arange(1080) - 65) / 95.) ** 2 / 1.4)[:, None, None]
    _gi[0] += 1; a, b = (_gi[0] * 37) % 64, (_gi[0] * 23) % 64
    return np.clip(f * 255 + _grain[a:a + 1080, b:b + 1920], 0, 255).astype(np.uint8)
B.GRADE = grade

SCENES = {
    # ---- 1. ARRIVAL: the car rolls in, the title, the walk-around: one unbroken take, the car stays whole.
    # It stops at 16.5 s: from 16.6 s the clip has a morphing speck by the mirror, then this car's own cover starts to lift
    1: [
        C(K, 0.00, 2.17, tin=("black", 30), wm=False),   # nothing on screen before the title
        C(K, 2.21, 16.50, tin=("black", 12), title=(0.6, 5.4), title_clean=True, wm="late", wm_at=10.6),
    ],
    # ---- 2. THE TEARDOWN: the car comes apart, once. Only the first of the master's two clips (true 6 + 6 throughout);
    # the second one started again with the engine back in the car, seen from where the two rows stack up
    2: [
        C(V2, 0.00, 9.56, tin=("black", 14), bloom=("out", 10), chapter=("01", "CHAPTER ONE", "The Teardown"), chapter_y=84, chapter_t=0.8, chapter_hold=3.3, maths=True,
          caps=[(5.7, 9.2, "TWELVE TRUMPETS", "2 rows \u00d7 6 = 12, one for every cylinder")]),
    ],
    # ---- 3. FIRE: the owner's cutaway running, uncovered; the maths sits on the floor below it
    3: [
        C(N00F, 0.00, 10.75, tin=("bloom", 10), bloom=("in", 10), carry=(V2, 9.4, 2.4), maths=True, caps=[
            (0.6, 3.6, "TWELVE CYLINDERS", "86 mm bore, 50.2 mm stroke: 292 cc \u00d7 12 = 3.5 litres"),
            (3.9, 7.0, "ONE POWER STROKE EVERY 60\u00b0", "720\u00b0 \u00f7 12 cylinders: 1,300 a second at 13,000 rpm"),
            (7.3, 10.4, "PISTON SPEED", "2 \u00d7 0.0502 m \u00d7 217 rev/s = 21.8 m/s on average")]),   # ends while all six bores of the bank are open
    ],
    # ---- 4. BREATHING: air and fuel down one trumpet, then the valves that let them in
    4: [
        C(N05A, 0.00, 5.20, tin=("black", 14), chapter=("02", "CHAPTER TWO", "How It Breathes"), chapter_x=1325, chapter_y=120, chapter_t=0.3, chapter_hold=2.4, maths=True, caps_at=(1420, 130), caps=[
            (2.6, 5.1, "AIR", "3.5 L \u00f7 2 \u00d7 217 rev/s\n= 379 litres a second")]),
        C(N05V, 0.00, 3.62, tin=("fade", 8), maths=True, cap_guard=0.35, caps=[
            (0.0, 3.62, "THE VALVES", "13,000 rpm \u00f7 2 \u00f7 60 = 108 openings a second, on all 48")]),
    ],
}

if __name__ == "__main__":
    n = int(sys.argv[sys.argv.index("--scene") + 1])
    B.EDL = sum(SCENES.values(), []) if n == 0 else SCENES[n]   # 0: every finished scene, joined
    B.main()
