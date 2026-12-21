# Standalone Real-ESRGAN video upscaler (no basicsr), for Colab GPU.
# usage:
#   python sr.py clip IN OUT MODEL [--ss S --t T]     MODEL in: lanczos | gen:<denoise> | x4plus
#   python sr.py ab                                    run the A/B test
import sys, os, subprocess, json, time
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F

W = '/content/w'
dev = 'cuda'


class SRVGG(nn.Module):
    def __init__(s, nf=64, nc=32, up=4):
        super().__init__()
        s.up = up
        b = [nn.Conv2d(3, nf, 3, 1, 1), nn.PReLU(nf)]
        for _ in range(nc):
            b += [nn.Conv2d(nf, nf, 3, 1, 1), nn.PReLU(nf)]
        b += [nn.Conv2d(nf, 3 * up * up, 3, 1, 1)]
        s.body = nn.ModuleList(b)
        s.ps = nn.PixelShuffle(up)

    def forward(s, x):
        o = x
        for m in s.body:
            o = m(o)
        return s.ps(o) + F.interpolate(x, scale_factor=s.up, mode='nearest')


class RDB(nn.Module):
    def __init__(s, nf=64, g=32):
        super().__init__()
        s.conv1 = nn.Conv2d(nf, g, 3, 1, 1); s.conv2 = nn.Conv2d(nf + g, g, 3, 1, 1)
        s.conv3 = nn.Conv2d(nf + 2 * g, g, 3, 1, 1); s.conv4 = nn.Conv2d(nf + 3 * g, g, 3, 1, 1)
        s.conv5 = nn.Conv2d(nf + 4 * g, nf, 3, 1, 1); s.l = nn.LeakyReLU(0.2, True)

    def forward(s, x):
        x1 = s.l(s.conv1(x)); x2 = s.l(s.conv2(torch.cat((x, x1), 1)))
        x3 = s.l(s.conv3(torch.cat((x, x1, x2), 1))); x4 = s.l(s.conv4(torch.cat((x, x1, x2, x3), 1)))
        x5 = s.conv5(torch.cat((x, x1, x2, x3, x4), 1))
        return x5 * 0.2 + x


class RRDB(nn.Module):
    def __init__(s):
        super().__init__(); s.rdb1 = RDB(); s.rdb2 = RDB(); s.rdb3 = RDB()

    def forward(s, x):
        return s.rdb3(s.rdb2(s.rdb1(x))) * 0.2 + x


class RRDBNet(nn.Module):
    def __init__(s, nf=64, nb=23):
        super().__init__()
        s.conv_first = nn.Conv2d(3, nf, 3, 1, 1)
        s.body = nn.Sequential(*[RRDB() for _ in range(nb)])
        s.conv_body = nn.Conv2d(nf, nf, 3, 1, 1)
        s.conv_up1 = nn.Conv2d(nf, nf, 3, 1, 1); s.conv_up2 = nn.Conv2d(nf, nf, 3, 1, 1)
        s.conv_hr = nn.Conv2d(nf, nf, 3, 1, 1); s.conv_last = nn.Conv2d(nf, 3, 3, 1, 1)
        s.l = nn.LeakyReLU(0.2, True)

    def forward(s, x):
        f = s.conv_first(x); f = f + s.conv_body(s.body(f))
        f = s.l(s.conv_up1(F.interpolate(f, scale_factor=2, mode='nearest')))
        f = s.l(s.conv_up2(F.interpolate(f, scale_factor=2, mode='nearest')))
        return s.conv_last(s.l(s.conv_hr(f)))


def sd(p):
    d = torch.load(p, map_location='cpu', weights_only=True)
    return d.get('params_ema', d.get('params', d))


def load(model):
    if model.startswith('gen:'):
        dn = float(model[4:])
        a = sd(f'{W}/realesr-general-x4v3.pth'); b = sd(f'{W}/realesr-general-wdn-x4v3.pth')
        m = SRVGG(); m.load_state_dict({k: dn * a[k] + (1 - dn) * b[k] for k in a})
    elif model == 'x4plus':
        m = RRDBNet(); m.load_state_dict(sd(f'{W}/RealESRGAN_x4plus.pth'))
    else:
        return None
    return m.eval().half().to(dev)


def probe(p):
    o = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-count_frames', '-show_entries',
                        'stream=width,height,nb_read_frames,r_frame_rate:format=duration,size', '-of', 'json', p],
                       capture_output=True, text=True).stdout
    return json.loads(o)


def run_clip(src, out, model, ss=None, t=None, crf=14, lossless=False):
    m = load(model)
    seek = (['-ss', str(ss)] if ss is not None else []) + (['-t', str(t)] if t is not None else [])
    if m is None:  # lanczos baseline + light sharpen
        enc = ['-c:v', 'libx264', '-qp', '0', '-preset', 'veryfast'] if lossless else \
              ['-c:v', 'libx264', '-crf', str(crf), '-preset', 'slow']
        subprocess.run(['ffmpeg', '-y', '-v', 'error'] + seek + ['-i', src, '-an', '-vf',
                        'scale=1920:1080:flags=lanczos,unsharp=5:5:0.5:5:5:0', '-pix_fmt', 'yuv420p'] + enc + [out],
                       check=True)
        return
    w, h = 1280, 720
    dec = subprocess.Popen(['ffmpeg', '-v', 'error'] + seek + ['-i', src, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                           stdout=subprocess.PIPE, bufsize=10 ** 8)
    enc_args = ['-c:v', 'libx264', '-qp', '0', '-preset', 'veryfast'] if lossless else \
               ['-c:v', 'libx264', '-crf', str(crf), '-preset', 'slow']
    enc = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '1920x1080',
                            '-r', '24', '-i', '-', '-pix_fmt', 'yuv420p'] + enc_args + ['-r', '24', out],
                           stdin=subprocess.PIPE)
    n = 0; t0 = time.time()
    with torch.inference_mode():
        while True:
            buf = dec.stdout.read(w * h * 3)
            if len(buf) < w * h * 3:
                break
            x = torch.frombuffer(bytearray(buf), dtype=torch.uint8).to(dev).view(h, w, 3).permute(2, 0, 1)[None]
            x = x.half() / 255
            y = m(x).float().clamp(0, 1)
            y = F.interpolate(y, size=(1080, 1920), mode='bicubic', antialias=True).clamp(0, 1)
            enc.stdin.write((y[0].permute(1, 2, 0) * 255 + 0.5).byte().cpu().numpy().tobytes())
            n += 1
            if n % 120 == 0:
                print(f'{os.path.basename(out)} {n} frames {n / (time.time() - t0):.2f} fps', flush=True)
    enc.stdin.close(); enc.wait(); dec.wait()
    print(f'done {out} {n} frames in {time.time() - t0:.0f}s', flush=True)


def frames(p):
    o = subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-f', 'rawvideo', '-pix_fmt', 'gray', '-'],
                       capture_output=True).stdout
    return np.frombuffer(o, np.uint8).reshape(-1, 1080, 1920).astype(np.float32)


def ab():
    os.makedirs('/content/ab', exist_ok=True)
    cands = ['lanczos', 'gen:0.2', 'gen:0.5', 'x4plus']
    segs = [('N03_s', 10, 3), ('N18', 35, 3)]
    res = {}
    for name, ss, t in segs:
        for c in cands:
            out = f'/content/ab/{name}_{c.replace(":", "")}.mp4'
            t0 = time.time()
            run_clip(f'/content/src/{name}.mp4', out, c, ss, t, lossless=True)
            res.setdefault(name, {})[c] = {'sec': round(time.time() - t0, 1)}
        base = frames(f'/content/ab/{name}_lanczos.mp4')
        bd = np.abs(np.diff(base, axis=0)).mean(0)
        import scipy.ndimage as nd
        bd = nd.uniform_filter(bd, 15)
        mask = bd < np.percentile(bd, 50)  # static half of the frame
        for c in cands:
            f = frames(f'/content/ab/{name}_{c.replace(":", "")}.mp4')
            d = np.abs(np.diff(f, axis=0))
            res[name][c]['flicker_static'] = round(float(d[:, mask].mean()), 3)
            # high-frequency detail energy (Laplacian) as a sharpness proxy
            lap = np.abs(nd.laplace(f[len(f) // 2])).mean()
            res[name][c]['detail'] = round(float(lap), 3)
        # side-by-side still of the middle frame: full frame grid + crops
        mid = int(t * 24 // 2)
        for c in cands:
            subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', f'/content/ab/{name}_{c.replace(":", "")}.mp4',
                            '-vf', f'select=eq(n\\,{mid})', '-frames:v', '1',
                            f'/content/ab/{name}_{c.replace(":", "")}.png'], check=True)
    print(json.dumps(res, indent=1))
    json.dump(res, open('/content/ab/res.json', 'w'), indent=1)


if __name__ == '__main__':
    if sys.argv[1] == 'ab':
        ab()
    elif sys.argv[1] == 'clip':
        a = sys.argv[2:]
        ss = float(a[a.index('--ss') + 1]) if '--ss' in a else None
        t = float(a[a.index('--t') + 1]) if '--t' in a else None
        crf = int(a[a.index('--crf') + 1]) if '--crf' in a else 14
        run_clip(a[0], a[1], a[2], ss, t, crf)
        print(json.dumps(probe(a[1])))
