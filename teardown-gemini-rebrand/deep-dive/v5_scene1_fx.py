"""BYTEFLARE V12, build v5 scene 1: compositing fixes on master V2 (source 0.00-20.50 s).

    fix_v2_scene1(fr, ts)   fr: 1080p BGR frame of V2, ts: its source time; returns the frame (edited in place)

1. Trumpets: from the master's internal cut (frame 231, 9.625 s) to 20.5 s the front row of velocity stacks shows
   five bells. The sixth (the gearbox end) is put back: the fifth bell of the same frame, cloned one measured pitch
   along the row. The row is tracked with LK features + RANSAC affine (track data in v5_scene1_track.json), so
   the new bell follows the engine as it translates, scales and turns. It sits in front of the back row; the red
   laser lines and the flame wisps stay on top of it.
2. Livery: big white BYTEFLARE on the sidepod of the lifting bodywork, 01 on the engine cover (where the AI
   pseudo-roundel was) - planar-tracked panels, composited with the paint's own shading.
Tracking data is precomputed once (python3 v5_scene1_fx.py --track) so renders are deterministic and fast.
"""
import os, json
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__))
TRACK = os.path.join(HERE, "v5_scene1_track.json")
W, H = 1920, 1080
CUT = 231                     # first frame of the second generated clip inside master V2
LAST = 491                    # last frame scene 1 uses (20.46 s)
_T = None
def _data():
    global _T
    if _T is None:
        _T = json.load(open(TRACK)) if os.path.exists(TRACK) else {}
    return _T

# ---------------------------------------------------------------- 1. the sixth front trumpet
PITCH = np.float32([61.0, 2.2])     # front-row pitch in the reference frame 232 (measured #2..#5: 57-60 px, +2 px down)
# silhouette of front bell #5 in reference-frame coords, keyframed: the generated bells change shape as the camera
# lowers (narrow lip in 9.6-13 s, wide flared lip from 13.5 s, taller and slightly left from 18 s)
#        frame  rim cx  rim hw  rim top  waist cx  waist hw  base cx  base hw  flange top  base
BELL_KF = [(231, 1116.6, 17.9, 495.5, 1116.3, 14.3, 1116.0, 20.5, 539.0, 545.5),
           (312, 1116.6, 17.9, 495.5, 1116.3, 14.3, 1116.0, 20.5, 539.0, 545.5),
           (318, 1116.0, 18.5, 495.0, 1116.3, 14.3, 1116.0, 20.5, 539.0, 545.5),
           (324, 1117.0, 28.0, 495.0, 1116.3, 14.5, 1116.0, 20.5, 539.0, 545.5),
           (400, 1117.0, 28.0, 495.0, 1116.3, 14.5, 1116.0, 20.5, 539.0, 545.5),
           (440, 1112.0, 28.0, 491.0, 1112.5, 17.0, 1115.0, 21.0, 535.0, 543.0),
           (491, 1114.0, 28.5, 490.0, 1112.5, 19.0, 1116.0, 21.0, 533.0, 542.0)]

def bell_poly(fi):
    k = np.float32([r[1:] for r in BELL_KF]); f = [r[0] for r in BELL_KF]
    cr, rw, yt, cw, ww, cb, bw, yf, yb = [float(np.interp(fi, f, k[:, i])) for i in range(9)]
    yw = yt + 0.45 * (yf - yt)
    right, left = [(cr + rw, yt), (cr + rw + 0.5, yt + 3.0)], [(cr - rw, yt), (cr - rw - 0.5, yt + 3.0)]
    for t in np.linspace(0, 1, 9)[1:]:        # trumpet flare: the width falls fast under the lip, then slowly
        y = yt + 3.0 + t * (yw - yt - 3.0); c = cr + (cw - cr) * t; w = ww + (rw + 0.5 - ww) * (1 - t) ** 2.5
        right.append((c + w, y)); left.append((c - w, y))
    for t in np.linspace(0, 1, 4)[1:]:
        y = yw + t * (yf - 3.0 - yw); c = cw + (cb - cw) * t; w = ww + 1.0 * t
        right.append((c + w, y)); left.append((c - w, y))
    right += [(cb + bw, yf), (cb + bw, yb)]; left += [(cb - bw, yf), (cb - bw, yb)]
    return np.float32(right + left[::-1])

def _laser(sub, lines_only=False):
    """the projected red laser lines (thin, saturated red); lines_only: just the long thin strokes that cross the
    whole patch (a pink reflection on a bell is not a laser line)"""
    b, g, r = [sub[..., i].astype(np.int16) for i in range(3)]
    m = (((r - np.maximum(g, b)) > 45) & (r > 90)).astype(np.uint8)
    if lines_only and m.any():
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 3), np.uint8))
        n, lab, st, _ = cv2.connectedComponentsWithStats(m)
        keep = [i for i in range(1, n) if st[i, 3] >= 0.6 * sub.shape[0] and st[i, 2] <= 12]
        m = np.isin(lab, keep).astype(np.uint8)
    return cv2.dilate(m, np.ones((3, 3), np.uint8))

def add_trumpet(fr, fi):
    A = _data().get("row", {}).get(str(fi))
    if A is None: return fr
    A = np.float32(A)
    d = A[:, :2] @ PITCH                                    # pitch vector in this frame
    src = cv2.transform(bell_poly(fi)[None], A)[0]          # bell #5 now
    dst = src + d
    x0, y0 = np.floor(dst.min(0)).astype(int) - 6
    x1, y1 = np.ceil(dst.max(0)).astype(int) + 6
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x1 <= x0 or y1 <= y0: return fr
    # sub-pixel copy of the bell #5 area, shifted by d: patch(u, v) = fr(u + x0 - dx, v + y0 - dy)
    patch = cv2.warpAffine(fr, np.float32([[1, 0, x0 - d[0]], [0, 1, y0 - d[1]]]), (x1 - x0, y1 - y0),
                           flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REFLECT)
    sub = fr[y0:y1, x0:x1]
    # matte: the bell silhouette (4x supersampled polygon), 0.7 px soft edge
    S = 4
    m = np.zeros(((y1 - y0) * S, (x1 - x0) * S), np.uint8)
    cv2.fillPoly(m, [np.round((dst - [x0, y0]) * S).astype(np.int32)], 255, lineType=cv2.LINE_AA)
    m = cv2.resize(m, (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    m = cv2.GaussianBlur(m, (0, 0), 0.6)
    # laser lines in the source bell must not be cloned (they are drawn in front, at their own place)
    lz = _laser(patch)
    if lz.any():
        patch = cv2.inpaint(patch, lz * 255, 3, cv2.INPAINT_TELEA)
    # nor the laser's pink reflection on bell #5's flank: reddish pixels go to their own grey
    pf = patch.astype(np.float32); gy = pf.mean(2, keepdims=True)
    red = np.clip((pf[..., 2:3] - np.maximum(pf[..., 0:1], pf[..., 1:2]) - 6) / 20, 0, 1)
    patch = np.clip(pf * (1 - red) + gy * red, 0, 255)
    keep = _laser(sub, True).astype(np.float32)                   # laser lines in front of the new bell stay
    a = (m * (1 - keep))[..., None]
    sub[:] = np.clip(sub * (1 - a) + patch * a, 0, 255).astype(np.uint8)
    return fr

# ---------------------------------------------------------------- 2. livery on the lifting bodywork
FONT = os.path.join(HERE, "assets", "fonts", "inter", "Inter-ExtraBold.otf")
SS = 4                                   # decal art is drawn 4x and filtered down when warped
# decals in each track's reference-frame coords: (track, text, box x0, y0, x1, y1, tracking in em)
DECALS = [("side1", "BYTEFLARE", 792, 241, 1040, 279, 0.06),     # clip 1, sidepod flank (ref frame 144)
          ("side2", "BYTEFLARE", 752, 212, 982, 248, 0.06),      # clip 2, sidepod flank (ref frame 300)
          ("air1", "01", 990, 94, 1030, 126, 0.02),             # clip 1, engine cover under the airbox (ref 144)
          ("air2", "01", 986, 108, 1024, 140, 0.02)]            # clip 2, over the AI roundel (ref 260)
_art = {}

def _decal_art(text, w, h, track):
    """alpha of the wordmark filling a w x h box (reference-frame px), at SS x, with its canvas origin offset"""
    from PIL import Image, ImageDraw, ImageFont
    key = (text, w, h, track)
    if key in _art: return _art[key]
    Wc, Hc = int(round(w * SS)), int(round(h * SS))
    size = Hc
    for _ in range(4):                   # fit cap height to the box height, then width
        f = ImageFont.truetype(FONT, size)
        d = ImageDraw.Draw(Image.new("L", (8, 8)))
        sp = track * size
        tw = sum(d.textlength(c, font=f) for c in text) + sp * (len(text) - 1)
        bb = d.textbbox((0, 0), "H0", font=f); ch = bb[3] - bb[1]
        size = int(size * min(Hc / ch, Wc / tw))
    f = ImageFont.truetype(FONT, size); sp = track * size
    d = ImageDraw.Draw(Image.new("L", (8, 8)))
    tw = sum(d.textlength(c, font=f) for c in text) + sp * (len(text) - 1)
    bb = d.textbbox((0, 0), "H0", font=f)
    P = 6 * SS
    im = Image.new("L", (Wc + 2 * P, Hc + 2 * P), 0); d = ImageDraw.Draw(im)
    x = P + (Wc - tw) / 2; y = P + (Hc - (bb[3] - bb[1])) / 2 - bb[1]
    for c in text:
        d.text((x, y), c, font=f, fill=255); x += d.textlength(c, font=f) + sp
    a = cv2.GaussianBlur(np.asarray(im, np.float32) / 255, (0, 0), SS * 0.42)   # pre-filter before the warp
    _art[key] = (a, P)
    return _art[key]

def upright(Hm, c):
    """the camera stays level, so lines that are vertical on the car's flank stay vertical on screen. The feature
    homography of a curved, glossy panel gets that shear term wrong (the decal would lean); keep its tracked centre,
    scale and horizontal direction, and shear the reference plane about the decal centre so its verticals stay upright."""
    p = cv2.perspectiveTransform(np.float64([[c, (c[0] + 1, c[1]), (c[0], c[1] + 1)]]), Hm)[0]
    J = np.stack([p[1] - p[0], p[2] - p[0]], 1)          # columns: images of the ref x and y unit vectors
    k = -J[0, 1] / J[0, 0]
    S = np.array([[1, k, -k * c[1]], [0, 1, 0], [0, 0, 1]])
    return Hm @ S

def paint_decal(fr, Hm, text, box, track, gain=1.0):
    """print a white decal on the panel tracked by homography Hm (reference -> frame), lit by the panel's own light"""
    x0r, y0r, x1r, y1r = box
    Hm = upright(Hm, ((x0r + x1r) / 2, (y0r + y1r) / 2))
    art, P = _decal_art(text, x1r - x0r, y1r - y0r, track)
    # canvas px -> reference px -> frame px
    C = np.array([[1 / SS, 0, x0r - P / SS], [0, 1 / SS, y0r - P / SS], [0, 0, 1]])
    M = Hm @ C
    hc, wc = art.shape
    q = cv2.perspectiveTransform(np.float32([[[0, 0], [wc, 0], [wc, hc], [0, hc]]]), M)[0]
    bx0, by0 = np.floor(q.min(0)).astype(int) - 2; bx1, by1 = np.ceil(q.max(0)).astype(int) + 2
    bx0, by0, bx1, by1 = max(0, bx0), max(0, by0), min(W, bx1), min(H, by1)
    if bx1 - bx0 < 3 or by1 - by0 < 3: return fr
    Mr = np.array([[1, 0, -bx0], [0, 1, -by0], [0, 0, 1]]) @ M
    a = cv2.warpPerspective(art, Mr, (bx1 - bx0, by1 - by0), flags=cv2.INTER_LINEAR, borderValue=0)
    a = np.clip(a * gain, 0, 1)
    if a.max() <= 0.01: return fr
    sub = fr[by0:by1, bx0:bx1]
    L = (sub.astype(np.float32) / 255) ** 2.2            # ~linear light
    spec = np.minimum(L[..., 0], L[..., 1])               # red paint reflects almost no G/B: that part is gloss
    E = np.maximum(L[..., 2] - spec, 0) / 0.16            # light falling on the panel (red paint albedo ~0.16)
    lum = 0.2126 * L[..., 2] + 0.7152 * L[..., 1] + 0.0722 * L[..., 0]
    E = np.maximum(E, (lum - spec * 0.6) / 0.24)          # where the red fades to the grey of the cover
    E = cv2.GaussianBlur(E, (0, 0), 1.2); spec = cv2.GaussianBlur(spec, (0, 0), 0.8)
    E = 0.88 * E / (1 + 0.22 * E)                         # white paint: soft shoulder instead of a hard clip
    white = np.clip(E + spec, 0, 1) ** (1 / 2.2) * 255
    wb = np.stack([white * 0.985, white * 0.99, white], -1)   # #F0F0F0-ish, a breath warm from the red bounce
    sub[:] = np.clip(sub * (1 - a[..., None]) + wb * a[..., None], 0, 255).astype(np.uint8)
    return fr

ROUNDEL2 = (1005.0, 124.0, 17.0)         # the AI "E" roundel in clip 2, centre and radius in ref frame 260
ROUNDEL1 = (1010.0, 110.0, 17.0)         # where it turns up in clip 1 (8.3-9.2 s, at the top edge), ref frame 144
BADGE1 = (1118, 278, 1292, 345)          # the small baked BYTEFLARE badge (with its red underline), clip 1, ref frame 144

def erase_sticker(fr, Hm):
    """clip 1, 7.5-9.6 s: an AI fine-print sticker turns up under the small badge's red underline. The underline is
    found in the frame; the strip under it is replaced by the carbon just below it (cloned, feathered)."""
    x0, y0, x1, y1 = BADGE1
    q = cv2.perspectiveTransform(np.float32([[(x0, y0), (x1, y0), (x1, y1), (x0, y1)]]), Hm)[0]
    bx0, by0 = np.floor(q.min(0)).astype(int) - 10; bx1, by1 = np.ceil(q.max(0)).astype(int) + 30
    bx0, by0, bx1, by1 = max(0, bx0), max(0, by0), min(W, bx1), min(H, by1)
    sub = fr[by0:by1, bx0:bx1]
    b, g, r = [sub[..., i].astype(np.int16) for i in range(3)]
    m = (((r - np.maximum(g, b)) > 60) & (r > 100)).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    if n < 2: return
    i = 1 + int(np.argmax(st[1:, 4]))
    ux, uy, uw, uh = st[i, :4]
    if uw < 30: return
    bh = int(max(10, 0.19 * uw))
    sy0, sy1 = uy + uh + 1, uy + uh + 1 + bh
    sx0, sx1 = max(0, ux - 6), min(sub.shape[1], ux + uw + 10)
    if sy1 + bh + 3 > sub.shape[0]: return
    src = sub[sy0 + bh + 3:sy1 + bh + 3, sx0:sx1].astype(np.float32)
    a = np.zeros((bh, sx1 - sx0), np.float32); a[1:-1, 3:-3] = 1
    a = cv2.GaussianBlur(a, (0, 0), 1.2)[..., None]
    dst = sub[sy0:sy1, sx0:sx1]
    dst[:] = np.clip(dst * (1 - a) + src * a, 0, 255).astype(np.uint8)

def _inpaint_warped(fr, Hm, poly_ref, rad=5):
    q = cv2.perspectiveTransform(np.float32(poly_ref)[None], Hm)[0]
    bx0, by0 = np.floor(q.min(0)).astype(int) - 12; bx1, by1 = np.ceil(q.max(0)).astype(int) + 12
    bx0, by0, bx1, by1 = max(0, bx0), max(0, by0), min(W, bx1), min(H, by1)
    if bx1 - bx0 < 4 or by1 - by0 < 4: return
    m = np.zeros((by1 - by0, bx1 - bx0), np.uint8)
    cv2.fillPoly(m, [np.round(q - [bx0, by0]).astype(np.int32)], 255)
    sub = fr[by0:by1, bx0:bx1]
    fill = cv2.inpaint(sub, m, rad, cv2.INPAINT_TELEA)
    a = cv2.GaussianBlur(m.astype(np.float32) / 255, (0, 0), 1.0)[..., None]
    sub[:] = np.clip(sub * (1 - a) + fill * a, 0, 255).astype(np.uint8)

def _circle(c, n=24):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.stack([c[0] + c[2] * np.cos(t), c[1] + c[2] * np.sin(t)], 1)

def livery(fr, fi):
    D = _data()
    clip = "1" if fi < CUT else "2"
    Hs, Ha = D.get("side" + clip, {}).get(str(fi)), D.get("air" + clip, {}).get(str(fi))
    if Ha is not None and (clip == "2" or fi >= 190):   # the AI roundel goes (painted out in the red), then 01 is printed there
        Ha = np.float64(Ha)
        _inpaint_warped(fr, Ha, _circle(ROUNDEL2 if clip == "2" else ROUNDEL1))
    if clip == "1":   # the first clip wears the opening car's livery
        import v5_livery2; return v5_livery2.paint(fr, fi)
    # (the grey sticker strip under the cover is taken out by v5_small_decal, steadily over time)
    for tr, text, x0, y0, x1, y1, sp in DECALS:
        if not tr.endswith(clip): continue
        Hm = Hs if tr.startswith("side") else Ha
        if Hm is None: continue
        paint_decal(fr, np.float64(Hm), text, (x0, y0, x1, y1), sp)
    return fr

# ---------------------------------------------------------------- entry point
def fix_v2_scene1(fr, ts):
    fi = int(round(ts * 24))
    if fi <= LAST: livery(fr, fi)
    if CUT <= fi <= LAST: add_trumpet(fr, fi)
    return fr
