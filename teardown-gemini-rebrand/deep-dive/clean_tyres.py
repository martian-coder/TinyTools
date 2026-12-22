"""Yellow ring and maker's lettering off the tyres: plain dark rubber instead. The clips have no other yellow; amber and red are left alone."""
import cv2, numpy as np
def clean(f):
    z = f.astype(np.float32); b, g, r = z[..., 0], z[..., 1], z[..., 2]
    y = np.clip((np.minimum(r, g) - b - 14) / 22, 0, 1) * np.clip((g / np.maximum(r, 1) - .70) / .08, 0, 1)   # yellow, not orange
    seed = cv2.morphologyEx((y > .4).astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8)); m = cv2.dilate(seed, np.ones((5, 5), np.uint8))
    k = (1 - m).astype(np.float32); w = cv2.GaussianBlur(k, (0, 0), 5) + 1e-3; fill = np.dstack([cv2.GaussianBlur(z[..., c] * k, (0, 0), 5) / w for c in range(3)])
    a = cv2.GaussianBlur(m.astype(np.float32), (0, 0), .9)[..., None]; return np.clip(z * (1 - a) + np.minimum(fill, 70) * a, 0, 255).astype(np.uint8)
