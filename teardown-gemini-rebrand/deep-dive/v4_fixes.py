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
K9_STICKER = [(30.4, (223, 256)), (30.61, (223, 250)), (31.11, (221, 233)), (31.61, (221, 216)), (32.11, (227, 202)), (32.61, (241, 189)), (33.11, (257, 178)), (33.61, (279, 170)), (34.11, (303, 163)), (34.61, (330, 157)), (35.11, (355, 155)), (35.6, (352, 150))]   # centre, measured
K18_STICKER = [(34.3, (332, 216)), (34.63, (350, 222)), (34.97, (365, 234)), (35.3, (379, 246)), (36.0, (401, 252)), (37.0, (434, 260)), (37.8, (465, 262)), (38.6, (485, 268)), (39.4, (500, 271)), (39.9, (506, 273))]   # centre
K_REAR_TYRE = [(2.2, [1520, 520, 1800, 820]), (8.0, [1540, 520, 1820, 820]), (13.5, [1660, 520, 1920, 800]), (16.0, [1680, 500, 1920, 800])]
K_TYRE = [(2.2, [1110, 690, 95, 148]), (4.5, [1092, 686, 98, 150]), (8.0, [906, 677, 135, 160]), (12.0, [836, 699, 140, 150]),
          (14.0, [736, 822, 172, 183]), (16.0, [620, 932, 200, 190]), (17.0, [565, 968, 206, 204]), (18.0, [523, 983, 212, 217]),
          (18.5, [485, 992, 224, 221]), (19.0, [450, 1000, 237, 225]), (20.0, [443, 1009, 237, 230]), (21.0, [364, 1020, 240, 235]),
          (21.3, [325, 1040, 240, 245]), (21.7, [303, 1053, 240, 250]), (22.1, [240, 1053, 240, 250]), (22.5, [225, 1055, 240, 250]),
          (23.3, [135, 1045, 240, 250]), (23.8, [60, 1060, 240, 250]), (24.6, [-60, 1085, 240, 250]), (25.4, [-190, 1105, 240, 250])]   # hub centre (the nut), tyre radii: measured on frames

K_LIFT_BADGE = [(21.5, [631, 548, 696, 620]), (21.75, [617, 500, 680, 573]), (22.0, [600, 442, 663, 519]), (22.25, [584, 380, 646, 459]), (22.5, [566, 310, 629, 392]), (22.75, [547, 236, 611, 320]), (23.0, [527, 152, 591, 240]), (23.25, [505, 62, 570, 152]), (23.5, [480, -34, 546, 58]), (23.65, [470, -78, 536, 13])]   # badge on the lifting bodywork (measured per frame)

def _zone(b, l=240, t=130, r=170, bt=130):
    return [max(0, b[0] - l), max(0, b[1] - t), min(1920, b[2] + r), min(1080, b[3] + bt)]

def track_pt(keys, ts):
    t = [k[0] for k in keys]; return float(np.interp(ts, t, [k[1][0] for k in keys])), float(np.interp(ts, t, [k[1][1] for k in keys]))

def erase_sticker(fr, c, rx=40, ry=34, deep=False):
    """red and yellow pixels of a small sticker around centre c: inpainted from the bracket around it"""
    x0, y0, x1, y1 = int(c[0] - rx), int(c[1] - ry), int(c[0] + rx), int(c[1] + ry)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    sub = fr[y0:y1, x0:x1]; h = cv2.cvtColor(sub, cv2.COLOR_BGR2HSV)
    vr, sr, dk = (25, 80, 15) if deep else (50, 110, 9)   # deep: the dark red of the tag in shadow goes too
    m = (((h[..., 0] >= 12) & (h[..., 0] <= 40) & (h[..., 1] > 80) & (h[..., 2] > 50)) |
         (((h[..., 0] <= 10) | (h[..., 0] >= 165)) & (h[..., 1] > sr) & (h[..., 2] > vr))).astype(np.uint8)
    if m.sum() < 8: return fr
    m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (dk, dk)))
    fill = cv2.inpaint(sub, m * 255, 6, cv2.INPAINT_TELEA)
    a = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 1.5)[..., None]
    sub[:] = (sub * (1 - a) + fill * a).astype(np.uint8)
    return fr

def decal_on_lift(fr, ts, state, p):
    """the lifting bodywork's badge keeps its BYTEFLARE decal all the way out of frame (tracked, drawn on a padded canvas)"""
    b = fx.track_box(K_LIFT_BADGE, ts)
    P = 220; big = cv2.copyMakeBorder(fr, P, 0, 0, 0, cv2.BORDER_REFLECT)
    fx.ShieldToDecal().paint(big, [b[0] - 3, b[1] + P - 3, b[2] + 8, b[3] + P + 3], "red", 1.0, fit=True)
    fr[:] = big[P:]
    ms = state.get((p, "multi"))   # the general tracker must not paint a second (stale) decal on this badge
    if ms is not None:
        cb = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
        ms.tracks = [t for t in ms.tracks if abs((t["obj"].box[0] + t["obj"].box[2]) / 2 - cb[0]) + abs((t["obj"].box[1] + t["obj"].box[3]) / 2 - cb[1]) > 160]
    return fr

def erase_stickers_on_metal(fr, zone, amin=25, amax=4000):
    """small red/orange pseudo-logo stickers on bare aluminium: each blob whose surroundings are grey metal is inpainted"""
    x0, y0, x1, y1 = [int(v) for v in zone]
    sub = fr[y0:y1, x0:x1]; h = cv2.cvtColor(sub, cv2.COLOR_BGR2HSV)
    m = ((((h[..., 0] <= 22) | (h[..., 0] >= 165)) & (h[..., 1] > 60) & (h[..., 2] > 60))).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11)))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    mk = np.zeros_like(m)
    for i in range(1, n):
        x, y, w, hh, a = st[i]
        if not (amin <= a <= amax) or w > 120 or hh > 120: continue
        r0, r1, c0, c1 = max(0, y - 14), min(sub.shape[0], y + hh + 14), max(0, x - 14), min(sub.shape[1], x + w + 14)
        inside = lab[r0:r1, c0:c1] == i
        ring = cv2.dilate(inside.astype(np.uint8), np.ones((13, 13), np.uint8)).astype(bool) & ~inside
        hr = h[r0:r1, c0:c1]
        if ring.any() and np.median(hr[..., 1][ring]) < 45 and np.median(hr[..., 2][ring]) > 90:   # on light grey metal
            mk[lab == i] = 1
    if mk.sum() == 0: return fr
    mk = cv2.dilate(mk, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13)))
    fill = cv2.inpaint(sub, mk * 255, 7, cv2.INPAINT_TELEA)
    a = cv2.GaussianBlur(mk.astype(np.float32), (0, 0), 2.0)[..., None]
    sub[:] = (sub * (1 - a) + fill * a).astype(np.uint8)
    return fr

def fix_K(fr, ts, p, state):
    if 2.2 <= ts <= 25.4:   # near front tyre: small lettering, then the big curved word above the hub
        e = fx.track_box(K_TYRE, ts)
        cx, cy, ax, ay = e
        x0, y0 = int(max(0, cx - 1.25 * ax)), int(max(0, cy - 1.25 * ay)); x1, y1 = int(min(W, cx + 1.25 * ax)), int(min(H, cy + 1.25 * ay))
        orig = fr[y0:y1, x0:x1].astype(np.float32).copy() if x1 > x0 and y1 > y0 else None
        fx.clean_sidewall(fr, e, r_in=0.5, r_out=1.15)
        fx.clean_sidewall(fr, e, r_in=0.52, r_out=0.98, k=29, maxlen=45, top_only=True)   # rim word; spokes kept
        fx.flatten_rim_band(fr, e)   # rim word touching the rim edge
        if orig is not None and ts <= 13.4:   # slow wheel: the per-frame correction is smoothed over time (no strobing)
            d = fr[y0:y1, x0:x1].astype(np.float32) - orig
            prev = state.get((p, "tyre_d"))
            if prev is not None and abs(prev[2] - ts) < 0.1:   # previous correction, shifted to this window
                pd = cv2.warpAffine(prev[0], np.float32([[1, 0, -(x0 - prev[3][0])], [0, 1, -(y0 - prev[3][1])]]), (x1 - x0, y1 - y0))
                d = 0.25 * d + 0.75 * pd
            state[(p, "tyre_d")] = (d, (x1 - x0, y1 - y0), ts, (x0, y0))
            fr[y0:y1, x0:x1] = np.clip(orig + d, 0, 255).astype(np.uint8)
    if 2.2 <= ts <= 16.0:   # far rear tyre on the right of the frame
        fx.clean_dark_glyphs(fr, [int(v) for v in fx.track_box(K_REAR_TYRE, ts)])
    if 13.0 <= ts <= 21.5:   # the far front tyre in the sidepod close-ups (ring not tracked)
        fx.clean_dark_glyphs(fr, [40, 240, 600, 820])
    if 7.8 <= ts < 13.4:   # badge small and half behind the tyre: recolour, then the horse and lettering out too
        b = _pad(fx.track_box(K_SHIELD_SIDEPOD, ts), 16)
        cb = fx.track_box(K_SHIELD_SIDEPOD, ts); cb = [cb[0] - 0.45 * (cb[2] - cb[0]), cb[1] - 14, cb[2] + 10, cb[3] + 10]   # lettering runs left
        fx.erase_marks_on_red(fr, cb)   # badge and its lettering, as red paint
        fx.recolour_yellow(fr, b, "red")   # any yellow left (badge edge half behind the tyre)
    keep = None
    if p.endswith("N03_s.mp4") and 21.5 <= ts <= 23.65:   # the lifting bodywork's badge is left to decal_on_lift, untouched until then
        b = fx.track_box(K_LIFT_BADGE, ts); w_ = b[2] - b[0]
        kz = [int(max(0, b[0] - 3.6 * w_)), int(max(0, b[1] - 40)), int(min(W, b[2] + 30)), int(min(H, b[3] + 30))]
        if kz[3] > kz[1] and kz[2] > kz[0]: keep = (kz, fr[kz[1]:kz[3], kz[0]:kz[2]].copy())
    if p.endswith("N03_s.mp4") and 22.4 <= ts <= 27.0:   # far front tyre, top left: its light lettering
        fx.flatten_white_text(fr, [0, 280, 340, 455])   # stops above the cockpit rim's roundel
    if p.endswith("N03_s.mp4") and ts >= 21.6:   # chassis badge (and later the roll-hoop post, left of the engine, with its garbled lettering
        pe = state.setdefault((p, "panel"), fx.PanelBadgeEraser(keep=3, left_w=4.6, jump=140))
        if 21.85 <= ts < 22.1 and (pe.box is None or pe.miss > 0):   # every frame of this stretch: found badge, or its measured place   # the lettering shows from under the lifting bodywork before its badge can be found: seed it
            pe.box, pe.miss = (int(628 + (22.02 - ts) * 58), int(626 + (22.02 - ts) * 31), 64, 63), 0
        if ts <= 28.35: pe(fr, [0, 150, 700, 760])   # until the panel leaves frame
        fx.erase_yellow_marks(fr, [0, 150, 700, 760], hmin=19)   # true yellow only: the copper strip stays
    if p.endswith("N09.mp4") and ts <= 35.6:     # the red-and-yellow sticker on the roll-hoop post, on its measured track
        erase_sticker(fr, track_pt(K9_STICKER, ts), rx=40, ry=44, deep=True)
    if keep is not None: kz, kp = keep; fr[kz[1]:kz[3], kz[0]:kz[2]] = kp
    if p.endswith("N03_s.mp4") and 21.5 <= ts <= 23.65:   # bodywork lifting fast: its badge on a measured track
        decal_on_lift(fr, ts, state, p)
    if p.endswith("N03_s.mp4") and ts >= 12.6:   # every badge in frame (bodywork and chassis), each tracked
        state.setdefault((p, "multi"), fx.MultiShield(smin=90, vmin=25))(fr, [0, 0, W, H])   # the chassis badge sits in deep shadow
    if p.endswith("N18.mp4") and ts >= 34.3:   # dim badge on black carbon with lettering to its left: painted out as panel
        state.setdefault((p, "k18"), fx.PanelBadgeEraser(smin=70, vmin=35, keep=4, edge_x=60, jump=140))(fr, [0, 150, 700, 700])
    if p.endswith("N18.mp4") and ts >= 34.3:   # small red-and-yellow sticker on the roll-hoop post, the whole shot
        erase_sticker(fr, track_pt(K18_STICKER, ts))
    if p.endswith("N11.mp4") and ts >= 34.9:   # AIRFLOW close-up: AI pseudo-logo stickers on the cam cover
        erase_stickers_on_metal(fr, [0, 0, W, H])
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
