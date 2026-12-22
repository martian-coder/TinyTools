#!/usr/bin/env python3
"""BYTEFLARE · INSIDE THE V12, v5: every animation at its REAL speed, built and approved one scene at a time.

    python3 build_v5.py <out.mp4> --scene N

The owner's notes on v4c: the slow motion felt wrong. Here nothing is slowed: clips play at speed 1.0, and an
explainer sits over the footage while it keeps moving (the shot's own sound dips under it, then comes back).
Rendering machinery (decode, clean-up, captions, explainers, watermark, sound) is build_v4.py's.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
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
B.HD_SRC.add(N00F)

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
}

if __name__ == "__main__":
    n = int(sys.argv[sys.argv.index("--scene") + 1])
    B.EDL = sum(SCENES.values(), []) if n == 0 else SCENES[n]   # 0: every finished scene, joined
    B.main()
