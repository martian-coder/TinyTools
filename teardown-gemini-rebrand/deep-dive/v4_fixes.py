import numpy as np
import cv2
"""Tracked clean-up for the v4 sources (boxes from the v4 shot log, 1080p coords of the source frame)."""
import v4_fx as fx
W, H = fx.W, fx.H

def _pad(b, p): return [b[0] - p, b[1] - p, b[2] + p, b[3] + p]
def track_box(keys, ts): return fx.track_box(keys, ts)

# ---- garage clip K (N03 / N09 / N11 / N18 share 0-30 s)
K_SHIELD_SIDEPOD = [(8.0, [960, 565, 990, 590]), (10.5, [950, 570, 978, 598]), (12.0, [860, 565, 955, 610]),
                    (14.0, [730, 562, 895, 626]), (18.0, [605, 594, 788, 660]), (21.0, [515, 588, 716, 660]),
                    (21.5, [480, 515, 690, 585]), (22.0, [445, 398, 655, 472]), (22.5, [410, 255, 620, 336]), (23.0, [370, 85, 580, 170])]
K_SHIELD_CHASSIS = [(22.5, [470, 598, 625, 658]), (25.0, [250, 578, 468, 658]), (27.0, [0, 545, 210, 620]), (28.0, [0, 525, 60, 548])]
K18_SHIELD = [(35.5, [0, 350, 90, 470]), (37.0, [0, 340, 155, 470]), (38.5, [0, 340, 245, 455]), (39.8, [35, 340, 268, 462])]
K_REAR_TYRE = [(2.2, [1520, 520, 1800, 820]), (8.0, [1540, 520, 1820, 820]), (13.5, [1660, 520, 1920, 800]), (16.0, [1680, 500, 1920, 800])]
K_TYRE = [(2.2, [1110, 690, 95, 148]), (4.5, [1092, 686, 98, 150]), (8.0, [906, 677, 135, 160]), (12.0, [836, 699, 140, 150]),
          (14.0, [696, 819, 172, 183]), (18.0, [495, 923, 190, 248]), (20.0, [525, 840, 225, 200]), (21.5, [520, 840, 225, 200]),
          (22.5, [235, 990, 235, 235]), (23.5, [170, 1000, 235, 235])]

def _zone(b, l=240, t=130, r=170, bt=130):
    return [max(0, b[0] - l), max(0, b[1] - t), min(1920, b[2] + r), min(1080, b[3] + bt)]

def fix_K(fr, ts, p, state):
    if 2.2 <= ts <= 23.5:   # near front tyre: small lettering, then the big curved word above the hub
        e = fx.track_box(K_TYRE, ts)
        fx.clean_sidewall(fr, e, r_in=0.0, r_out=1.15)
        fx.clean_sidewall(fr, e, r_in=0.0, r_out=0.98, k=29, maxlen=110)
    if 2.2 <= ts <= 16.0:   # far rear tyre on the right of the frame
        fx.clean_dark_glyphs(fr, [int(v) for v in fx.track_box(K_REAR_TYRE, ts)])
    if 13.0 <= ts <= 21.5:   # the far front tyre in the sidepod close-ups (ring not tracked)
        fx.clean_dark_glyphs(fr, [40, 240, 600, 820])
    if 7.8 <= ts < 13.0:   # badge small and half behind the tyre: recolour only
        fx.recolour_yellow(fr, _pad(fx.track_box(K_SHIELD_SIDEPOD, ts), 16), "red")
    if p.endswith("N03_s.mp4") and ts >= 26.0:   # badge on the roll-hoop post, left of the engine, with its garbled lettering
        if ts <= 28.35: state.setdefault((p, "panel"), fx.PanelBadgeEraser(keep=3))(fr, [0, 150, 700, 760])   # until the panel leaves frame
        fx.erase_yellow_marks(fr, [0, 150, 700, 760])
    if p.endswith("N09.mp4") and ts <= 35.6:     # same post badge as the camera moves on
        state.setdefault((p, "panel"), fx.PanelBadgeEraser(keep=3))(fr, [0, 0, 700, 600])
        fx.erase_yellow_marks(fr, [0, 0, 700, 600])
    if p.endswith("N03_s.mp4") and ts >= 12.6:   # every badge in frame (bodywork and chassis), each tracked
        state.setdefault((p, "multi"), fx.MultiShield(smin=90, vmin=25))(fr, [0, 0, W, H])   # the chassis badge sits in deep shadow
    if p.endswith("N18.mp4") and ts >= 35.3:
        state.setdefault((p, "k18"), fx.ShieldToDecal(smin=70, vmin=40))(fr, _zone(fx.track_box(K18_SHIELD, ts), 60, 120, 160, 120), "black")   # dim badge in this dark shot
    if p.endswith("N18.mp4") and ts >= 34.5:   # any yellow of the badge left (half out of frame, or ahead of the decal): blacken it
        z = [int(v) for v in _zone(fx.track_box(K18_SHIELD, max(35.5, ts)), 60, 120, 200, 120)]
        win = fr[z[1]:z[3], z[0]:z[2]]; hsv = cv2.cvtColor(win, cv2.COLOR_BGR2HSV)
        y = ((hsv[:, :, 0] >= 14) & (hsv[:, :, 0] <= 40) & (hsv[:, :, 1] > 90) & (hsv[:, :, 2] > 40)).astype(np.uint8)
        y = cv2.morphologyEx(y, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17)))
        k = cv2.GaussianBlur(cv2.dilate(y, np.ones((7, 7), np.uint8)).astype(np.float32), (0, 0), 3)[:, :, None]
        win[:] = (win * (1 - k) + np.float32(14) * k).astype(np.uint8)
    return fr

# ---- ending car N13
N13_TYRE = [(0.2, [1263, 672, 169, 213]), (1.5, [1245, 670, 180, 213]), (2.8, [1223, 668, 165, 210])]
N13_04 = [(0.2, [888, 395, 965, 468]), (2.8, [866, 395, 935, 468]), (4.0, [875, 398, 955, 452])]
N13_D1 = [(6.3, [60, 435, 190, 515]), (6.5, [85, 435, 205, 515]), (7.0, [265, 410, 375, 495]), (7.3, [340, 405, 450, 490])]
def fix_N13(fr, ts):
    if ts <= 3.0: fx.clean_sidewall(fr, fx.track_box(N13_TYRE, ts))
    if ts <= 4.4: fx.soften(fr, _pad(fx.track_box(N13_04, ts), 4), 5)
    if 6.2 <= ts <= 7.4: fx.soften(fr, _pad(fx.track_box(N13_D1, ts), 6), 5)
    if 7.4 <= ts <= 7.8: fx.soften(fr, _pad(N13_D1[-1][1], 6), 5)   # the end-card hold freezes near 7.55
    return fr

# ---- studio master V2
V2_GIZMO = [(61.8, [700, 660, 1700, 960]), (62.0, [700, 660, 1700, 960]), (64.0, [360, 690, 1620, 960]), (66.0, [360, 600, 1200, 840]), (66.6, [360, 600, 1200, 840])]
V2_FLAP = [(100.3, [830, 0, 1230, 200]), (100.6, [830, 0, 1230, 200]), (103.0, [870, 0, 1330, 290]), (104.6, [990, 10, 1220, 130])]
def fix_V2(fr, ts):
    if 61.7 <= ts <= 66.7: fx.soften(fr, fx.track_box(V2_GIZMO, ts), 9)          # 3D-app gizmo on the floor -> soft focus
    if 100.2 <= ts <= 104.7: fx.soften(fr, _pad(fx.track_box(V2_FLAP, ts), 10), 12)  # floating flap -> soft focus
    return fr

# ---- lab clip N16 pseudo-logos (full-frame coords; build maps them into the crop)
N16_A = [(6.4, [1058, 228, 1095, 270]), (9.5, [1058, 236, 1095, 278])]
N16_B = [(6.4, [1200, 378, 1290, 422]), (9.5, [1195, 378, 1278, 420])]
def track_box_n16(k, ts): return _pad(fx.track_box(N16_A if k == "a" else N16_B, ts), 6)
