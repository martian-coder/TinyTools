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

SCENES = {
    # ---- 1. OPENING: the car rolls into the garage, the title, then Chapter One: the laser teardown, uncut
    1: [
        C(K, 0.00, 2.17, tin=("black", 30)),
        C(K, 2.21, 8.00, title=(0.6, 5.4), wm="late"),
        # the master's own cut (two generated clips meet at 9.625 s) is joined with a heat bloom off the flame burst
        C(V2, 0.00, 9.625, tin=("fade", 24), chapter=("01", "CHAPTER ONE", "The Teardown"), bloom=("out", 10)),
        C(V2, 9.62, 20.50, tin=("bloom", 10), bloom=("in", 10), exs=[
            EX(10.1, 15.6, "Twelve cylinders, 2 x 6",
               ["3,500 cc / 12 = 292 cc per cylinder", "One firing every 60\u00b0 of crank",
                "13,000 rpm = 1,300 power strokes/s"],
               [(9.8, [750, 430, 1170, 780]), (12.5, [740, 400, 1200, 780]), (13.0, [740, 390, 1260, 780]),
                (13.5, [820, 370, 1320, 800]), (14.0, [860, 370, 1460, 800]), (14.5, [930, 370, 1520, 800]),
                (15.0, [980, 380, 1560, 790]), (15.6, [1040, 375, 1600, 800])], side="left"),
            EX(16.0, 20.4, "Engine as the chassis",
               ["No subframe: the V12 carries the car", "Gearbox + rear suspension bolt to it",
                "611 kW \u00f7 1,361 rad/s \u2248 450 N\u00b7m"],
               [(16.0, [1060, 370, 1880, 820]), (17.5, [1000, 380, 1840, 800]), (20.4, [880, 420, 1660, 960])],
               side="left"),
        ]),
    ],
    # ---- 2. WALK-AROUND: the garage car, real speed, ending before its (wrong, 4+4) engine shows under the cover
    2: [
        C(K, 8.00, 20.30, tin=("fade", 20), caps=[(9.0, 12.6, "BYTEFLARE RACING  01", "the race car"),
                                                  (14.0, 19.6, "THE SIDEPOD", "air in for the radiators, out over the floor")]),
    ],
}

if __name__ == "__main__":
    n = int(sys.argv[sys.argv.index("--scene") + 1])
    B.EDL = SCENES[n]
    B.main()
