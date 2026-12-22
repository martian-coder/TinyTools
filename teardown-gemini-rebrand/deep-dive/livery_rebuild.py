"""Scene 10: BYTEFLARE lettering drawn on by a light sweep once the bodywork has closed, and the clips' made-up emblems taken off.
Frame numbers are the source's own; coordinates are its 1280 x 720 pixels."""
import cv2, numpy as np, v4_fx as fx
from PIL import Image, ImageDraw
QUAD = {"BLACK": ([920, 930, 940, 954, 968], [[(756,395),(842,348),(833,384),(756,432)], [(722,392),(836,349),(830,387),(724,429)], [(690,389),(828,350),(824,388),(692,425)], [(680,383),(818,351),(816,390),(681,419)], [(670,378),(806,352),(805,391),(671,413)]]),
        "RED": ([902, 921], [[(664,426),(806,400),(805,440),(665,464)], [(664,426),(806,400),(805,440),(665,464)]])}
SWEEP = {"BLACK": (924, 946), "RED": (907, 917)}
MARKS = {"BLACK": ([896, 905, 920, 940, 954, 968], [[(664,262,18),(698,286,22)], [(660,262,20),(690,290,24)], [(652,268,20),(671,300,22)], [(638,282,20),(655,311,20)], [(629,290,20),(646,315,20)], [(624,297,22),(638,320,18)]]),
         "RED": ([860, 884, 896, 902, 908, 921], [[(743,131,16),(743,131,2)], [(718,199,16),(718,199,2)], [(699,210,16),(699,210,2)], [(657,331,2),(668,362,2)], [(657,331,20),(668,362,17)], [(657,331,20),(668,362,17)]])}
def at(K, V, i): V = np.array(V, np.float32); f = V.reshape(len(K), -1); return np.array([np.interp(i, K, f[:, c]) for c in range(f.shape[1])]).reshape(V.shape[1:])
_t = None
def word():
    global _t
    if _t is None:
        f = fx.font("Inter-ExtraBold.otf", 200); w = int(f.getlength("BYTEFLARE")); I = Image.new("L", (w, 146), 0); ImageDraw.Draw(I).text((0, 146), "BYTEFLARE", font=f, fill=255, anchor="ls"); _t = np.array(I).astype(np.float32) / 255
    return _t
def paint(f, car, i):
    z = f.astype(np.float32); sh = f.shape[:2]; K, V = MARKS[car]
    if K[0] <= i:
        for x, y, r in at(K, V, i):
            if r < 6: continue
            c = np.zeros(sh, np.uint8); cv2.circle(c, (int(x), int(y)), int(r), 1, -1); g = z.mean(2); d = z[..., 2] - z[..., 1] if car == "BLACK" else np.minimum(z[..., 0], z[..., 1]); loc = cv2.medianBlur(np.clip(d, 0, 255).astype(np.uint8), 21).astype(np.float32); m = cv2.dilate((((d - loc) > (5 if car == "BLACK" else 14)) & (c > 0)).astype(np.uint8), np.ones((4, 4), np.uint8))
            if car == "BLACK":   # what is left is only a red tint: take the colour out, keep the light
                k = cv2.GaussianBlur(c.astype(np.float32), (0, 0), 3)[..., None]; q = z.copy(); q[..., 2] = np.minimum(q[..., 2], q[..., :2].mean(2) + 1); z = z * (1 - k) + q * k
            if m.any(): z = cv2.inpaint(np.clip(z, 0, 255).astype(np.uint8), m, 3, cv2.INPAINT_TELEA).astype(np.float32)
    if car == "RED" and i >= 905: m = np.zeros(sh, np.uint8); m[440:472, 645:663] = 1; m[366:374, 594:602] = 1; z = cv2.inpaint(np.clip(z, 0, 255).astype(np.uint8), m, 4, cv2.INPAINT_TELEA).astype(np.float32)   # small made-up label
    a, b = SWEEP[car]
    if i >= a:
        t = word(); h, w = t.shape; H = cv2.getPerspectiveTransform(np.float32([(0, 0), (w, 0), (w, h), (0, h)]), np.float32(at(*QUAD[car], i))); u = (i - a) / (b - a) * 1.25; X = np.arange(w)[None] / w
        on = t * np.clip((u - X) / .06, 0, 1); edge = np.exp(-((X - u) / .035) ** 2) * np.ones((h, 1)) * (.25 + t) * (u < 1.2)
        big = lambda q: cv2.resize(cv2.warpPerspective(q.astype(np.float32), np.diag([2., 2., 1.]) @ H, (sh[1] * 2, sh[0] * 2), flags=cv2.INTER_AREA), sh[::-1], interpolation=cv2.INTER_AREA)[..., None]
        k = big(on) * .92; L = cv2.GaussianBlur(z.mean(2), (0, 0), 3)[..., None]; ink = np.float32([222, 224, 226]) * np.clip(.42 + L / 150, .45, 1.05)   # takes the light of the panel under it
        z = z * (1 - k) + ink * k; e = big(edge); z += e * np.float32([70, 80, 255]) * .9 + cv2.GaussianBlur(e, (0, 0), 9)[..., None] * np.float32([30, 30, 200])
    return np.clip(z, 0, 255).astype(np.uint8)
