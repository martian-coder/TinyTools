# paint out the small red-and-yellow sticker on the roll-hoop post in SEPARATION (film 143.5-149.5 s)
import subprocess, numpy as np, cv2, sys
V = '/tmp/claude-0/s/199483887476/scratchpad/deep/v4b/'
src, dst = V + 'deep-v4b.mp4.video.from0.mp4', V + 'from0.patched.mp4'
W, H = 1920, 1080; T0, T1 = 143.5, 149.5
# track measured on the film: (t, x, y) of the sticker's top-left
K = [(144.38, 362, 234), (146.0, 380, 243), (148.75, 416, 253)]
def at(t):
    ts = [k[0] for k in K]; return np.interp(t, ts, [k[1] for k in K]), np.interp(t, ts, [k[2] for k in K])
dec = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', src, '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'], stdout=subprocess.PIPE)
enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', '1920x1080', '-r', '24', '-i', '-',
                        '-c:v', 'libx264', '-preset', 'medium', '-crf', '16', '-pix_fmt', 'yuv420p', dst], stdin=subprocess.PIPE)
i = 0; touched = 0
while True:
    b = dec.stdout.read(W * H * 3)
    if len(b) < W * H * 3: break
    t = i / 24
    if T0 <= t <= T1:
        fr = np.frombuffer(b, np.uint8).reshape(H, W, 3).copy()
        x, y = at(t); x0, y0, x1, y1 = int(x - 45), int(y - 40), int(x + 65), int(y + 55)
        sub = fr[y0:y1, x0:x1]; h = cv2.cvtColor(sub, cv2.COLOR_BGR2HSV)
        m = (((h[..., 0] >= 12) & (h[..., 0] <= 40) & (h[..., 1] > 80) & (h[..., 2] > 50)) |
             (((h[..., 0] <= 8) | (h[..., 0] >= 168)) & (h[..., 1] > 110) & (h[..., 2] > 50))).astype(np.uint8)
        if m.sum() > 8:
            m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
            fill = cv2.inpaint(sub, m * 255, 6, cv2.INPAINT_TELEA)
            a = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 1.5)[..., None]
            sub[:] = (sub * (1 - a) + fill * a).astype(np.uint8); touched += 1
        b = fr.tobytes()
    enc.stdin.write(b); i += 1
enc.stdin.close(); enc.wait(); print('frames', i, 'patched', touched)
