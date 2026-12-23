#!/usr/bin/env python3
"""BYTEFLARE · INSIDE THE V12, v5: every animation at its REAL speed, built and approved one scene at a time.

    python3 build_v5.py <out.mp4> --scene N

The owner's notes on v4c: the slow motion felt wrong. Here nothing is slowed: clips play at speed 1.0, and an
explainer sits over the footage while it keeps moving (the shot's own sound dips under it, then comes back).
Rendering machinery (decode, clean-up, captions, explainers, watermark, sound) is build_v4.py's.
"""
import sys, os, glob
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

_up = lambda n: B.HERE + f"/src1080/{n}.mp4"
FIRE, JRN, CRK, DIF, TRK, COOL, SND = map(_up, ("N14_fire", "N14_journal", "N00_crank", "N00_diff", "TRK", "COOL", "SOUND"))   # the owner's clips (upscale_cpu.py)
TOP, REAR, WHEEL, BLACK, REDC = map(_up, ("TOP", "REAR", "WHEEL", "BLACK_red", "RED_red"))   # _red: after livery_red.py
for _p, _s, _o in ((TOP, "7bfe3e21", 368), (REAR, "2fe9e65f", 0), (WHEEL, "7bfe3e21", 0), (BLACK, "88df56be", 792), (REDC, "2c14fd83", 804), (FIRE, "7de78dac", 0), (JRN, "7de78dac", 138), (CRK, "511b75a7", 264), (DIF, "511b75a7", 612), (TRK, "2fe9e65f", 132), (COOL, "142d8910", 756), (SND, "511b75a7", 752)):
    B.HD_SRC.add(_p); _g = glob.glob(os.environ.get("UPLOADS", "/root/.claude/uploads/3c22eb68-44ea-5ca6-86f4-bcbe2fe62fe0") + f"/{_s}*"); B.AUDIO_OF[_p] = ((_g or [_p])[0], _o / 24)
SIDE = _up("SIDE_card"); B.HD_SRC.add(SIDE); B.AUDIO_OF[SIDE] = _up("CG_end")[:-3] + "wav"   # the end card: our own closing chord
def CG(n, d, **kw):
    """one of our own maths shots (cg_shots.py), with its own sound"""
    p = _up("CG_" + n); B.HD_SRC.add(p); B.AUDIO_OF[p] = p[:-3] + "wav"; kw.setdefault("tin", ("fade", 14)); return C(p, 0., d - .05, **kw)

_grain = np.random.default_rng(5).normal(0, 1.5, (1080 + 64, 1920 + 64, 1)).astype(np.float32); _gi = [0]
def grade(fr, p):
    """depth: local contrast, a gentle S curve with deeper blacks, richer reds and warm metal against cooler shadows.
    Fine moving grain at the end, so dark walls and floors keep smooth gradients instead of banding."""
    if "/CG_" in p: return fr   # our own shots are lit and graded where they are made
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
    # ---- 5. FIRE BECOMES FORCE: the owner's piston clip, then how hard it is pushed, what the piston lives through,
    # an ordinary car beside it, all twelve together, and the oil that carries the load
    5: [
        C(FIRE, 0.00, 5.02, tin=("black", 12), chapter=("03", "CHAPTER THREE", "Fire"), chapter_x=74, chapter_y=84, chapter_t=0.3, chapter_hold=2.2, maths=True, cap_guard=0.35, caps=[
            (0.5, 2.5, "ONE CYLINDER", "it fires 108 times every second"), (2.9, 5.0, "OIL JET", "sprayed at the underside of the piston to carry its heat away")]),
        CG("press", 14), CG("accel", 12), CG("duo", 13), CG("v12", 14),
        C(JRN, 0.00, 4.22, tin=("fade", 12), maths=True, cap_guard=0.35, caps=[(0.4, 4.1, "RIDING ON OIL", "26 mm \u00d7 1,361 rad/s = 35 m/s\non a film of oil thinner than a hair")]),
    ],
    # ---- 6. FORCE BECOMES SPEED: crank, gearbox, driveshafts, the run from rest, and the wall of air that ends it
    6: [
        C(CRK, 0.00, 13.20, tin=("black", 12), chapter=("04", "CHAPTER FOUR", "Speed"), chapter_y=84, chapter_t=0.4, chapter_hold=2.6, maths=True, cap_guard=0.35, caps=[
            (1.6, 5.2, "THE CRANKSHAFT", "up and down goes in, round and round comes out"), (5.6, 9.2, "TORQUE \u00d7 SPIN = POWER", "450 N\u00b7m \u00d7 1,361 rad/s = 612 kW = 820 hp"),
            (9.8, 13.0, "THE GEARBOX", "six pairs of gears between the engine and the wheels")]),
        CG("gear", 14),
        C(DIF, 0.00, 4.80, tin=("fade", 14), maths=True, cap_guard=0.35, caps=[(0.4, 4.6, "TWO DRIVESHAFTS", "the differential lets the outer wheel turn faster in a corner")]),
        CG("runup", 12.8),
        C(TRK, 0.00, 4.45, tin=("fade", 8)),
        CG("drag", 13),
    ],
    # ---- 7. HEAT AND SOUND: where the rest of the petrol goes, and why a V12 howls
    7: [
        C(COOL, 0.00, 8.40, tin=("black", 12), chapter=("05", "CHAPTER FIVE", "Heat and Sound"), chapter_x=74, chapter_y=70, chapter_t=0.3, chapter_hold=2.0, maths=True, cap_guard=0.35, caps=[
            (1.6, 4.0, "COLD WATER IN", "250 kW \u00f7 (4 kJ/kg\u00b7K \u00d7 10 K) = 6 litres every second"), (4.4, 8.2, "HOT WATER OUT", "as much heat as a hundred kitchen kettles, carried to the air")]),
        CG("sankey", 13),
        C(SND, 0.90, 9.50, tin=("fade", 14), maths=True, cap_guard=0.35, caps=[
            (1.6, 4.6, "SOUND IS PRESSURE", "every power stroke ends in a pulse down the pipe"), (5.4, 9.3, "TWO EXHAUSTS", "six cylinders each: 650 pulses a second per side")]),
        CG("wave", 14), CG("tone", 12),
    ],
    # ---- 8. WHY TWELVE: the same 3.5 litres as four big cylinders, side by side
    8: [
        C(TOP, 0.00, 4.60, tin=("black", 12), chapter=("06", "CHAPTER SIX", "Why Twelve?"), chapter_x=74, chapter_y=34, chapter_t=-0.1, chapter_hold=2.4, maths=True, cap_guard=0.35, caps=[
            (2.2, 4.6, "TWO ROWS OF SIX", "twelve throats, 379 litres of air every second")]),
        CG("bores", 13), CG("power", 14), CG("shake", 13), CG("cost", 13),
    ],
    # ---- 9. GRIP: what holds all that power to the road
    9: [
        C(REAR, 0.00, 3.40, tin=("black", 10), chapter=("07", "CHAPTER SEVEN", "Grip"), chapter_x=112, chapter_y=84, chapter_t=-0.3, chapter_hold=2.4, maths=True, cap_guard=0.3, caps=[
            (1.0, 3.4, "POWER IS NOT ENOUGH", "at low speed the engine can push harder than the tyres can hold")]),
        CG("lift", 13), CG("corner", 13), CG("brake", 10),
    ],
    # ---- 10. TYRES: how rubber holds a road it hardly touches
    10: [
        C(WHEEL, 0.00, 3.46, tin=("black", 10), chapter=("08", "CHAPTER EIGHT", "Tyres"), chapter_x=1300, chapter_y=790, chapter_t=-0.3, chapter_hold=2.4),
        CG("touch", 12.5), CG("hyst", 12), CG("window", 12.5), CG("fling", 11.5),
    ],
    # ---- 11. FUEL: what one race drinks and weighs
    11: [
        CG("fill", 8.0, tin=("black", 12), chapter=("09", "CHAPTER NINE", "Fuel"), chapter_x=112, chapter_y=84, chapter_t=-0.2, chapter_hold=2.4),
        CG("perkm", 11.5), CG("weight", 12), CG("airmass", 11.5),
    ],
    # ---- 12. MATERIALS: what survives the pull and the fire
    12: [
        CG("rods", 13, tin=("black", 12), chapter=("10", "CHAPTER TEN", "Materials"), chapter_x=1130, chapter_y=84, chapter_t=-0.2, chapter_hold=2.4),
        CG("skin", 12), CG("fatigue", 12), CG("grow", 11.5),
    ],
    # ---- 13. BRAKES: all that speed has to become heat
    13: [
        CG("disc", 14.5, tin=("black", 12), chapter=("11", "CHAPTER ELEVEN", "Brakes"), chapter_x=1090, chapter_y=84, chapter_t=-0.2, chapter_hold=2.4),
        CG("disc2", 13), CG("pair", 12.5),
    ],
    # ---- 14. GEAR CHANGE: fifty thousandths of a second
    14: [
        CG("dogs", 15, tin=("black", 12), chapter=("12", "CHAPTER TWELVE", "Gear Change"), chapter_x=1210, chapter_y=84, chapter_t=-0.2, chapter_hold=2.2),
        CG("cut", 13), CG("clutch", 12.5),
    ],
    # ---- 15. THE DRIVER: the only part that is not machined
    15: [
        CG("helmet", 14.5, tin=("black", 12), chapter=("13", "CHAPTER THIRTEEN", "The Driver"), chapter_x=1200, chapter_y=84, chapter_t=-0.2, chapter_hold=2.4),
        CG("blink", 13), CG("heart", 13), CG("pedal", 11),
    ],
    # ---- 16. BACK TOGETHER: the owner's rebuild clip (the second one puts the body on back to front), the car in the same red with its lettering on from the first frame (livery_red.py)
    16: [
        C(BLACK, 0.00, 7.38, tin=("black", 12), chapter=("14", "CHAPTER FOURTEEN", "Back Together"), chapter_x=112, chapter_y=868, chapter_t=0.1, chapter_hold=2.7),
    ],
    # ---- 17. ONE LAP: every chapter at once, in real time
    17: [
        CG("lapd", 85.5, tin=("black", 12), chapter=("15", "CHAPTER FIFTEEN", "One Lap"), chapter_x=94, chapter_y=150, chapter_t=1.9, chapter_hold=2.4),
    ],
    # ---- 18. THE SUM: one second, the whole machine, and out
    18: [
        CG("second", 12.6, tin=("black", 12), chapter=("16", "CHAPTER SIXTEEN", "The Sum"), chapter_x=112, chapter_y=84, chapter_t=-0.2, chapter_hold=2.4),
        CG("sums", 13.5),
        C(SIDE, 0.00, 5.65, tin=("fade", 14), endcard=True, endcard_at=1.4),
    ],
}

if __name__ == "__main__":
    n = int(sys.argv[sys.argv.index("--scene") + 1])
    B.EDL = sum(SCENES.values(), []) if n == 0 else SCENES[n]   # 0: every finished scene, joined
    B.main()
