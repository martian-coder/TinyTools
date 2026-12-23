"""Scene 10 livery: every body panel in BYTEFLARE red from the first frame, the lettering fixed to the bodywork like paint.
    python3 livery_red.py BLACK|RED <upscaled in.mp4> <panel masks .npy, 0-255, source frames x 720 x 1280> <out.mp4>
Panel masks come from an object tracker run on the source clip. Points are 1280 x 720 source pixels, frames count from the clip's first."""
import sys, subprocess, cv2, numpy as np, v4_fx as fx
from PIL import Image, ImageDraw
# lettering corners (top left, top right, bottom right, bottom left) at key frames, and how strongly it shows there
SIDES = {"BLACK": [([0, 24, 40, 56, 66], [[(305,378),(470,408),(476,440),(312,418)], [(303,374),(408,402),(411,433),(314,413)], [(322,372),(394,400),(397,430),(333,410)], [(347,366),(391,385),(393,414),(355,402)], [(352,360),(372,370),(374,396),(357,392)]], [1, 1, 1, 1, 0]),
                   ([106, 108, 116, 128, 138, 148, 162, 177], [[(848,382),(867,343),(861,366),(849,410)], [(842,385),(866,345),(858,372),(843,415)], [(795,392),(855,345),(846,380),(797,428)], [(756,395),(842,348),(833,384),(756,432)], [(722,392),(836,349),(830,387),(724,429)], [(690,389),(828,350),(824,388),(692,425)], [(680,383),(818,351),(816,390),(681,419)], [(670,378),(806,352),(805,391),(671,413)]], [0, .8, 1, 1, 1, 1, 1, 1])],
         "RED": []}
FLY = np.float32([(652,190),(790,184),(778,218),(656,229)]); FLY_AT = 48       # on the lifted body, frame 48; carried by the body's own movement
LAND = np.float32([(664,426),(806,400),(805,440),(665,464)])                   # once closed
LUT_X = [0, 30, 70, 120, 180, 230, 255]; LUT = np.float32([[np.interp(v, LUT_X, c) for c in ([0, 10, 21, 35, 82, 168, 214], [0, 7, 17, 31, 80, 168, 218], [0, 52, 118, 178, 226, 247, 255])] for v in range(256)])
_w = None
def word():
    global _w
    if _w is None:
        f = fx.font("Inter-ExtraBold.otf", 200); w = int(f.getlength("BYTEFLARE")); I = Image.new("L", (w, 146), 0); ImageDraw.Draw(I).text((0, 146), "BYTEFLARE", font=f, fill=255, anchor="ls"); _w = np.array(I).astype(np.float32) / 255
    return _w
def letters(z, quad, a, m, blur=0.):
    H, W = z.shape[:2]; t = word(); h, w = t.shape; q = np.float32(quad) * W / 1280; M = cv2.getPerspectiveTransform(np.float32([(0, 0), (w, 0), (w, h), (0, h)]), q)
    k = cv2.resize(cv2.warpPerspective(t, np.diag([2., 2., 1.]) @ M, (W * 2, H * 2), flags=cv2.INTER_AREA), (W, H), interpolation=cv2.INTER_AREA)
    if blur > .3: k = cv2.GaussianBlur(k, (0, 0), sigmaX=.4, sigmaY=blur)
    k = (k * m * a * .93)[..., None]; L = cv2.GaussianBlur(z.max(2), (0, 0), 5)[..., None]; return z * (1 - k) + np.float32([226, 228, 230]) * np.clip(.40 + L / 260, .42, 1.02) * k
def red(z, m, grey_only=False):
    """grey paint to red paint: the panel's own light picks the shade, so highlights stay highlights"""
    L = z.max(2) * .5 + z.mean(2) * .5
    if grey_only: s = (z.max(2) - z.min(2)) / np.maximum(z.max(2), 24); m = m * np.clip((.42 - cv2.GaussianBlur(s, (0, 0), 1.2)) / .22, 0, 1)
    L = np.clip(L * 1.18, 0, 255); i = L.astype(int); f = (L - i)[..., None]; c = LUT[i] * (1 - f) + LUT[np.minimum(i + 1, 255)] * f; return z * (1 - m[..., None]) + c * m[..., None]
def fly_track(F, mk):
    """frame FLY_AT -> every frame before the body lands, from points on the red bodywork"""
    g = [cv2.cvtColor(f, 6) for f in F]; T = {FLY_AT: np.eye(3)}
    for step in (-1, 1):
        i = FLY_AT
        while 0 <= i + step < 101:
            m = cv2.erode((mk[i] > 128).astype(np.uint8), np.ones((5, 5), np.uint8)); m[:, :600] = 0; p = cv2.goodFeaturesToTrack(g[i], 200, .008, 6, mask=m)
            if p is None or len(p) < 8: break
            q, s, _ = cv2.calcOpticalFlowPyrLK(g[i], g[i + step], p, None, winSize=(31, 31), maxLevel=4); A, _ = cv2.estimateAffinePartial2D(p[s == 1], q[s == 1], ransacReprojThreshold=1.5)
            if A is None: break
            T[i + step] = np.vstack([A, [0, 0, 1]]) @ T[i]; i += step
    return T
def refloor(z, x=1740, y=900, r=74):
    """the star's old place was filled from the left, where red laser lines run: short copies of them, wholly inside that place, are painted out"""
    a, b, c, d = y - 150, min(1080, y + 180), x - 150, 1920; w = np.clip(z[a:b, c:d], 0, 255).astype(np.uint8); red_ = ((z[a:b, c:d, 2] - z[a:b, c:d, 1]) > 16).astype(np.uint8); n, lab, st, _ = cv2.connectedComponentsWithStats(cv2.dilate(red_, np.ones((3, 3), np.uint8)), connectivity=8)
    k = np.zeros_like(red_)
    for q in range(1, n):
        ys, xs = np.nonzero(lab == q)
        if np.hypot(xs + c - x, ys + a - y).max() < r: k[lab == q] = 1
    if not k.any(): return z
    k = cv2.dilate(k, np.ones((9, 9), np.uint8)); f = cv2.inpaint(w, k, 5, cv2.INPAINT_TELEA).astype(np.float32); don = np.roll(z[a:b, c:d], 75, 0); f += (don - cv2.GaussianBlur(don, (0, 0), 6)) * .7; e = cv2.GaussianBlur(k.astype(np.float32), (0, 0), 1.5)[..., None]; o = z.copy(); o[a:b, c:d] = o[a:b, c:d] * (1 - e) + f * e; return o
def main(car, a, masks, b):
    mk = np.load(masks).astype(np.float32); mk = np.clip((mk - 125) / 80, 0, 1); mk = (np.median(np.stack([np.roll(mk, d, 0) if d else mk for d in (-1, 0, 1)]), 0) * 255).astype(np.uint8); c = cv2.VideoCapture(a); F = []
    while 1:
        ok, f = c.read()
        if not ok: break
        F.append(f)
    H, W = F[0].shape[:2]; T = fly_track([cv2.resize(f, (1280, 720), interpolation=cv2.INTER_AREA) for f in F], mk) if car == "RED" else {}
    out = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", "24", "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "12", "-pix_fmt", "yuv420p", "-vf", "scale=out_color_matrix=bt709", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", b], stdin=-1)
    pos = lambda i: cv2.perspectiveTransform(FLY[None], T[i])[0]
    for i, f in enumerate(F):
        z = f.astype(np.float32); j = min(i, len(mk) - 1); m = np.mean([mk[max(0, min(len(mk) - 1, j + d))] for d in (0,)], 0).astype(np.float32) / 255
        if car == "BLACK" and i <= 66:   # the polished lip under the side panel stays metal: the tracker could not decide about it from frame to frame
            K, V, _ = SIDES[car][0]; V = np.float32(V).reshape(len(K), -1); bx, by, rx = [np.interp(i, K, V[:, c]) for c in (6, 7, 4)]; q = (rx - bx) / 164; k = np.zeros((720, 1280), np.uint8)
            cv2.fillPoly(k, [np.int32([(bx - 110, by - 6), (bx - 30 * q, by + 2), (bx + 34 * q, by + 58), (bx + 60 * q, by + 66), (bx + 190 * q, by + 74), (bx + 190 * q, by + 130), (bx - 110, by + 130)])], 1); m = m * (1 - cv2.GaussianBlur(k.astype(np.float32), (0, 0), 1.5))
        g = cv2.resize(cv2.cvtColor(f, 6), (1280, 720), interpolation=cv2.INTER_AREA).astype(np.float32) / 255; m = np.clip(cv2.ximgproc.guidedFilter(g, m, 4, 1e-3) if hasattr(cv2, "ximgproc") else cv2.GaussianBlur(m, (0, 0), .8), 0, 1); m = cv2.resize(m, (W, H), interpolation=cv2.INTER_LINEAR)
        if car == "BLACK":
            if i < 72: z = refloor(z)
            z = red(z, m)
        else:
            for x, y, r in ([(*cv2.perspectiveTransform(np.float32([[(712, 117)]]), T[i])[0, 0], 13)] if i in T and i < 98 else []):   # made-up emblem, back to plain red
                k = W / 1280; q = np.zeros((H, W), np.uint8); cv2.circle(q, (int(x * k), int(y * k)), int(r * k), 1, -1); s = (z.min(2) > 45 + cv2.GaussianBlur(z.min(2), (0, 0), 25) * .5) & (q > 0); s = cv2.dilate(s.astype(np.uint8), np.ones((5, 5), np.uint8)); z = cv2.inpaint(np.clip(z, 0, 255).astype(np.uint8), s, 5, cv2.INPAINT_TELEA).astype(np.float32) if s.any() else z
            if i in T and i < 98:   # garbled label under the tail
                q = np.zeros((H, W), np.uint8); cv2.fillConvexPoly(q, np.int32(cv2.perspectiveTransform(np.float32([[(817, 194), (862, 200), (860, 224), (817, 228)]]), T[i])[0] * W / 1280), 1); e = cv2.GaussianBlur(q.astype(np.float32), (0, 0), 2)[..., None]; z = z * (1 - e) + cv2.inpaint(np.clip(z, 0, 255).astype(np.uint8), q, 6, cv2.INPAINT_TELEA) * e
            z = red(z, m, True)
        for K, V, A in SIDES[car]:
            if K[0] <= i <= K[-1]:
                V = np.float32(V).reshape(len(K), -1); al = float(np.interp(i, K, A))
                if al > .01: z = letters(z, np.array([np.interp(i, K, V[:, c]) for c in range(8)]).reshape(4, 2), al, m)
        if car == "RED":
            if i in T and i <= 100: v = np.abs(pos(i) - pos(i - 1 if i - 1 in T else i)).max(); z = letters(z, pos(i), np.clip((101 - i) / 3, 0, 1), m, v * .45 * W / 1280)
            if i >= 101: z = letters(z, LAND, np.clip((i - 100) / 3, 0, 1), m, max(0, 104 - i) * 2.)
        out.stdin.write(np.clip(z, 0, 255).astype(np.uint8).tobytes())
    out.stdin.close(); out.wait(); print(car, len(F), "track", min(T, default=-1), max(T, default=-1))
if __name__ == "__main__": main(*sys.argv[1:5])
