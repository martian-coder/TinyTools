"""Yellow ring and maker's lettering off the tyres: plain dark rubber instead. The clips have no other yellow; amber and red are left alone."""
import cv2, numpy as np
def clean(f):
    z = f.astype(np.float32); b, g, r = z[..., 0], z[..., 1], z[..., 2]
    y = np.clip((np.minimum(r, g) - b - 14) / 22, 0, 1) * np.clip((g / np.maximum(r, 1) - .70) / .08, 0, 1)   # yellow, not orange
    seed = cv2.morphologyEx((y > .4).astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8)); m = cv2.dilate(seed, np.ones((5, 5), np.uint8))
    k = (1 - m).astype(np.float32); w = cv2.GaussianBlur(k, (0, 0), 5) + 1e-3; fill = np.dstack([cv2.GaussianBlur(z[..., c] * k, (0, 0), 5) / w for c in range(3)])
    a = cv2.GaussianBlur(m.astype(np.float32), (0, 0), .9)[..., None]; return np.clip(z * (1 - a) + np.minimum(fill, 70) * a, 0, 255).astype(np.uint8)

def clean_dim(f):
    """The dim garage take (SIDE, WHEEL): cream lettering and ring on dark rubber, found by being warmer and brighter than the rubber round it. Strip lights and red paint are left alone."""
    z = f.astype(np.float32); b, g, r = cv2.split(z); lo = cv2.medianBlur(f, 41).astype(np.float32); lum = z.mean(2); llo = lo.mean(2)
    warm = (np.minimum(r, g) - b > 5) & (g > .80 * r) & (lum - llo > 5) & (llo < 48)
    hot = cv2.dilate(((r > 170) & (r - g > 25)).astype(np.uint8), np.ones((13, 13), np.uint8)); s = (warm & (hot == 0)).astype(np.uint8)
    s = cv2.morphologyEx(s, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8)); m = cv2.dilate(s, np.ones((7, 7), np.uint8)); n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    for q in range(1, n):
        if st[q, 4] < 90: m[lab == q] = 0
    k = (1 - m).astype(np.float32); w = cv2.GaussianBlur(k, (0, 0), 6) + 1e-3; fill = np.dstack([cv2.GaussianBlur(z[..., c] * k, (0, 0), 6) / w for c in range(3)])
    a = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 1.2)[..., None]; return np.clip(z * (1 - a) + np.minimum(fill, 60) * a, 0, 255).astype(np.uint8)

# where the three lettered sidewalls are in that take (source frame, centre x, y, half width, half height), in 1280x720
NEAR = np.float32([(0, 1072, 325, 32, 152), (20, 1022, 335, 48, 160), (35, 908, 350, 80, 168), (50, 668, 365, 130, 180), (62, 460, 375, 152, 187), (75, 250, 385, 180, 183), (90, 60, 398, 182, 172), (110, -50, 400, 180, 152), (125, -90, 405, 178, 150)])
FAR = np.float32([(0, 425, 270, 62, 92), (20, 420, 280, 72, 94), (35, 360, 298, 80, 92), (50, 285, 310, 92, 98), (62, 240, 318, 92, 108), (72, 130, 325, 92, 108)])
UNDER = np.float32([(84, 320, 395, 60, 60), (90, 282, 405, 48, 50), (110, 160, 420, 48, 46), (140, 125, 440, 48, 42), (170, 100, 440, 48, 42), (300, 70, 440, 48, 42)])
def clean_take(f, n):
    """frame n of the whole take: thin bright marks inside those sidewalls are flattened to the rubber round them"""
    f = clean_dim(f); z = f.astype(np.float32); H, W = f.shape[:2]; b, g, r = cv2.split(z); no = cv2.GaussianBlur(cv2.dilate(((r - g > 22) & (r > 45)).astype(np.uint8), np.ones((9, 9), np.uint8)).astype(np.float32), (0, 0), 2); near = np.zeros((H, W), np.uint8)
    for K, q0, ks in ((NEAR, .64, 29), (FAR, .62, 21), (UNDER, 0, 17)):
        if not K[0, 0] <= n <= K[-1, 0]: continue
        x, y, a, h = [float(np.interp(n, K[:, 0], K[:, j])) for j in (1, 2, 3, 4)]; m = np.zeros((H, W), np.uint8); el = lambda q, v: cv2.ellipse(m, ((x, y), (2 * a * q, 2 * h * q), 0), v, -1); el(1., 1)
        if K is NEAR: near = cv2.dilate(m, np.ones((61, 3), np.uint8))
        else: m[near > 0] = 0
        if q0: el(q0, 0)
        o = cv2.morphologyEx(cv2.GaussianBlur(f, (3, 3), 0), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (ks, ks))).astype(np.float32); o = cv2.GaussianBlur(o, (0, 0), 5); k = (cv2.GaussianBlur(m.astype(np.float32), (0, 0), 3) * (1 - no))[..., None]; z = z * (1 - k) + np.minimum(z, o + 3) * k
    return np.clip(z, 0, 255).astype(np.uint8)
