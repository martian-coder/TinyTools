"""SIDE and WHEEL (one take in the source): the made-up round badge beside the air intake is painted back to plain red.
    python3 clean_side.py          works on src1080/SIDE.mp4 and src1080/WHEEL.mp4 in place"""
import subprocess, os, glob, cv2, numpy as np
H = os.path.dirname(os.path.abspath(__file__)) + "/src1080/"; SRC = glob.glob("/root/.claude/uploads/*/7bfe3e21*")[0]
# where the badge is in the 1280x720 source (frame, x, y, radius), read off the frames; every frame between is then matched to the nearest of them
K = np.float32([(28, 1003, 128, 11), (35, 1015, 128, 13), (50, 1043, 130, 15), (62, 1052, 130, 16), (75, 1010, 137, 17), (90, 907, 162, 18), (110, 767, 187, 17), (140, 660, 214, 16), (170, 623, 222, 15), (220, 613, 224, 15), (276, 613, 221, 15)])
def read(p):
    c = cv2.VideoCapture(p); o = []
    while 1:
        ok, f = c.read()
        if not ok: return o
        o.append(f)
def write(p, F):
    q = p[:-4] + ".part.mp4"; h, w = F[0].shape[:2]; e = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", "24", "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "12", "-pix_fmt", "yuv420p", "-vf", "scale=out_color_matrix=bt709", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", q], stdin=-1)
    for f in F: e.stdin.write(f.tobytes())
    e.stdin.close(); e.wait(); os.replace(q, p)
def where():
    F = [f.astype(np.float32)[..., :2].min(2) for f in read(SRC)[:277]]; P = {}
    disc = lambda r: cv2.GaussianBlur(cv2.circle(np.zeros((61, 61), np.float32), (30, 30), int(round(r)), 1., -1), (0, 0), 1.2)
    for i in range(28, 277):
        x, y, r = [float(np.interp(i, K[:, 0], K[:, j])) for j in (1, 2, 3)]; a, b = int(y) - 42, int(x) - 42; w = F[i][a:a + 85, b:b + 85]; w = w - cv2.GaussianBlur(w, (0, 0), 14); m = cv2.matchTemplate(w, disc(r), cv2.TM_CCOEFF_NORMED); yy, xx = np.mgrid[:m.shape[0], :m.shape[1]]
        m = m - .0012 * ((xx - 12) ** 2 + (yy - 12) ** 2); _, v, _, p = cv2.minMaxLoc(m); P[i] = (b + p[0] + 30, a + p[1] + 30, r)
    I = sorted(P); Q = np.float32([P[i] for i in I])
    for c in (0, 1): q = np.array([np.median(Q[max(0, j - 3):j + 4, c]) for j in range(len(I))], np.float32); Q[:, c] = cv2.GaussianBlur(q[None], (0, 0), 2, borderType=cv2.BORDER_REPLICATE)[0]
    return {i: q for i, q in zip(I, Q)}
def membrane(w, k):
    """the hole filled like a stretched skin from its edge: no streaks"""
    o = cv2.inpaint(w, k, 3, cv2.INPAINT_TELEA).astype(np.float32); src = w.astype(np.float32); s = k[..., None] > 0
    for n in (9, 5, 2):
        for _ in range(90): o = np.where(s, cv2.GaussianBlur(o, (0, 0), n), src)
    return o
if __name__ == "__main__":
    A = read(H + "WHEEL.mp4")[:84] + read(H + "SIDE.mp4")
    for i, (x, y, r) in where().items():
        if i >= len(A): break
        x, y, r = int(round(x * 1.5)), int(round(y * 1.5)), int(round(r * 1.5 + 9)); w = A[i][y - 80:y + 80, x - 80:x + 80]; k = cv2.circle(np.zeros((160, 160), np.uint8), (80, 80), r, 255, -1); g = membrane(w, k); a = cv2.GaussianBlur(k, (0, 0), 2)[..., None] / 255.; w[:] = np.clip(w * (1 - a) + g * a, 0, 255).astype(np.uint8)
    write(H + "WHEEL.mp4", A[:84]); write(H + "SIDE.mp4", A[84:])
