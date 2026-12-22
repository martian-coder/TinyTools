"""boards of scenes 8-10 for approval: python3 storyboard_v5b.py <folder with cg stills> <out dir>"""
import sys, os, glob
IN, OUT = sys.argv[1:3]; sys.argv = ["x", "/tmp/x.mp4", "--scene", "1"]; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cv2, numpy as np, build_v5 as V, v4_fx as fx, upscale_cpu as U, clean_tyres
from PIL import Image, ImageDraw
B = V.B
def put(f, L): f = f.copy(); fx.blend(f, L, 1.); return f
def cap(f, t, s): return put(put(f, fx.bottom_vignette()), fx.maths_caption(t, s, 112, y=890))
def wm(f):
    f = f.copy(); h, w = B.wm_img.shape[:2]; r = f[40:40 + h, 1872 - w:1872]; a = B.wm_img[..., 3:] / 255.; r[:] = r * (1 - a) + B.wm_img[..., 2::-1] * a; return f
def foot(src, t):
    c = cv2.VideoCapture(glob.glob(f"{U.UP}/{src}*")[0]); c.set(1, round(t * 24)); f = U.unstar(c.read()[1])
    if src in ("2c14fd83", "88df56be", "7bfe3e21"): f = clean_tyres.clean(f)
    f = cv2.resize(f, (1920, 1080), interpolation=cv2.INTER_LANCZOS4); return V.grade(f, src)
cg = lambda n: cv2.imread(f"{IN}/still_{n}.png"); ch = lambda f, n, k, t: put(f, fx.chapter_layer(n, k, t, 84, 112)); C, N = "your clip", "new animation"
BD = {8: ("WHY TWELVE?", [(ch(foot("7bfe3e21", 16.6), "06", "CHAPTER SIX", "Why Twelve?"), C), (cg("bores_9.5"), N), (cg("power_12"), N), (cg("shake_8"), N), (cg("cost_10"), N), (cap(foot("7bfe3e21", 19.6), "TWO ROWS OF SIX", "twelve throats, 379 litres of air every second"), C)]),
      9: ("GRIP", [(ch(foot("2fe9e65f", .3), "07", "CHAPTER SEVEN", "Grip"), C), (cap(foot("2fe9e65f", 1.3), "POWER IS NOT ENOUGH", "at low speed the engine can push harder than the tyres can hold"), C), (cg("lift_10"), N), (cg("corner_9"), N), (cg("brake_2.9"), N), (cg("brake_8"), N)]),
      10: ("BACK TOGETHER", [(ch(foot("88df56be", 33.7), "08", "CHAPTER EIGHT", "Back Together"), C), (foot("88df56be", 35.7), C), (foot("88df56be", 38.2), C), (foot("2c14fd83", 34.6), C), (foot("2c14fd83", 36.6), C), (foot("2c14fd83", 38.0), C)])}
for k, (t, S) in BD.items():
    g, w, h = 24, 930, 523; I = Image.new("RGB", (2 * w + 3 * g, 90 + 3 * (h + 52) + g), (14, 15, 17)); d = ImageDraw.Draw(I); d.text((g, 26), f"SCENE {k}   {t}", font=fx.font("Inter-Bold.otf", 40), fill=(245, 245, 245))
    for i, (f, n) in enumerate(S): x, y = g + i % 2 * (w + g), 90 + i // 2 * (h + 52); I.paste(Image.fromarray(cv2.resize(wm(f), (w, h), interpolation=cv2.INTER_AREA)[..., ::-1]), (x, y)); d.text((x, y + h + 8), f"{k}.{i+1}", font=fx.font("Inter-Bold.otf", 24), fill=(227, 23, 44)); d.text((x + 70, y + h + 8), n, font=fx.font("Inter-Medium.otf", 24), fill=(150, 156, 164))
    I.save(f"{OUT}/board_scene{k}.jpg", quality=92)
