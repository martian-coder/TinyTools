"""Every figure used in the film's maths shots, worked out from the engine's own dimensions. python3 maths_v12.py prints them."""
import numpy as np
BORE, STROKE, ROD, N, RPM, TORQUE = .086, .0502, .110, 12, 13000, 450.
r = STROKE / 2; w = RPM * 2 * np.pi / 60; A = np.pi / 4 * BORE ** 2; VC = A * STROKE; V = N * VC; P = TORQUE * w
P_PEAK, M_PISTON = 100e5, .300                       # typical for a racing engine of this kind: 100 bar, 300 g with rings and pin
F_GAS = P_PEAK * A; ACC = r * w * w * (1 + r / ROD); F_IN = M_PISTON * ACC; V_MEAN = 2 * STROKE * RPM / 60
VMAX, RW, RHO = 340 / 3.6, .33, 1.2; W_WHEEL = VMAX / RW; RATIO = w / W_WHEEL; T_WHEEL = TORQUE * RATIO; THRUST = T_WHEEL / RW
CDA = P / (.5 * RHO * VMAX ** 3); P_AT = lambda kmh: .5 * RHO * CDA * (kmh / 3.6) ** 3
VE, AFR, LHV = 1.2, 12.2, 43e6; AIR = V / 2 * RPM / 60 * RHO * VE; FUEL = AIR / AFR; P_FUEL = FUEL * LHV; EFF = P / P_FUEL
FIRES = RPM / 60 * N / 2; Q_COOL = .25e6; WATER = Q_COOL / (4000 * 10)
JOURNAL = .052 / 2 * w
FIRE_AT = [0, 480, 240, 600, 120, 360]; FIRE = sorted([a for a in FIRE_AT] + [(a + 60) % 720 for a in FIRE_AT])

def piston(deg):
    """(travel below top dead centre in m, acceleration in m/s2, torque arm in m) at a crank angle"""
    f = np.radians(deg); lam = r / ROD; q = np.sqrt(1 - (lam * np.sin(f)) ** 2)
    x = r * (1 - np.cos(f)) + ROD * (1 - q); arm = r * np.sin(f) * (1 + lam * np.cos(f) / q)
    d = np.radians(.5); g = lambda a: r * (1 - np.cos(a)) + ROD * (1 - np.sqrt(1 - (lam * np.sin(a)) ** 2))
    return x, -(g(f + d) - 2 * g(f) + g(f - d)) / d ** 2 * w * w, arm

def pressure(deg, cr=12.5):
    """cylinder pressure over one 720 degree cycle (firing top dead centre at 0), a textbook cycle scaled to 100 bar"""
    a = (np.asarray(deg, float) + 360) % 720 - 360; x, _, _ = piston(a); v = (x + STROKE / (cr - 1)) / (STROKE + STROKE / (cr - 1))
    comp = 1.2e5 * v ** -1.32; peak = 1.2e5 * cr ** 1.32; b = 1 - np.exp(-5 * np.clip((a + 25) / 60, 0, 1) ** 3)
    p = comp + b * (P_PEAK * 1.25 - peak) * (v * cr) ** -1.27
    p = np.where(a > 130, 1.1e5 + (p - 1.1e5) * np.exp(-(a - 130) / 14), p); return np.where(a < -180, 1.0e5, p)

def torque(theta):
    """crank torque of one cylinder at crank angle(s) from its own firing point, scaled so twelve of them average 450 N.m"""
    return (pressure(theta) - 1e5) * A * piston(theta)[2]
_t = np.arange(0, 720, 1.); _k = TORQUE / (N * torque(_t).mean())
TOTAL = lambda th: sum(torque(np.asarray(th) - f) for f in FIRE) * _k
ONE = lambda th, f=0: torque(np.asarray(th) - f) * _k

# ---- the ordinary car it is compared with: a 2.0 litre four, 86 x 86 mm, 150 hp at 6,000 rpm
ROAD = dict(r=.043, L=.143, rpm=6000, kw=112., litres=2.0, hp=150); ROAD["w"] = ROAD["rpm"] * 2 * np.pi / 60
ROAD["mean"] = 4 * ROAD["r"] * ROAD["rpm"] / 60; ROAD["g"] = ROAD["r"] * ROAD["w"] ** 2 * (1 + ROAD["r"] / ROAD["L"]) / 9.80665
P_ROAD = lambda kmh: .5 * RHO * .70 * (kmh / 3.6) ** 3 + .012 * 1400 * 9.81 * kmh / 3.6      # its drag and rolling resistance
_f = sum(torque(_t - 180 * k) for k in range(4)); FOUR = lambda th: sum(torque(np.asarray(th) - 180 * k) for k in range(4)) * TORQUE / _f.mean()   # same average push

# ---- a flat-out run from rest, 600 kg with driver, no losses: (time, speed m/s, gear, rpm)
TOP = [110, 150, 193, 240, 290, 340]; GEARS = [RPM / (v / 3.6 / RW * 60 / 2 / np.pi) for v in TOP]
def run(T=14., dt=1 / 240., m=600.):
    v, g, hold, out = 0., 0, 0., []
    for i in range(int(T / dt)):
        rpm = max(6500, v / RW * 60 / 2 / np.pi * GEARS[g]); x = min(1, rpm / RPM); p = P * (1 - 1.1 * (1 - x) ** 2)
        grip = 1.7 * (.62 * m * 9.81 + .5 * RHO * 3.0 * .55 * v * v); f = min(grip, p / max(v, 1)) if hold <= 0 else 0
        v += (f - .5 * RHO * CDA * v * v) / m * dt; hold -= dt; out.append((i * dt, v, g + 1, rpm))
        if rpm >= RPM * .995 and g < 5: g += 1; hold = .05
    return np.array(out)

# ---- scene 8: the same 3.5 litres made as four big cylinders, same shape and same piston speed
K4 = 3 ** (1 / 3); BIG = dict(bore=86 * K4, stroke=50.2 * K4, rpm=RPM / K4, hp=P / 745.7 / K4)
def shake(cyl, kind, r=.0251, L=.110, m=.300, w=None):
    """up-and-down inertia force of a whole bank, newtons: cyl = crank angle in degrees. V12 bank: throws 0,240,120,120,240,0"""
    w = RPM * 2 * np.pi / 60 if w is None else w; lam = r / L; a = np.radians(np.asarray(cyl, float)); th = np.radians([0, 180, 180, 0] if kind == 4 else [0, 240, 120, 120, 240, 0])
    return sum(m * r * w * w * (np.cos(a + q) + lam * np.cos(2 * (a + q))) for q in th)
def shake4(cyl): return shake(cyl, 4, .0251 * K4, .110 * K4, .9, BIG["rpm"] * 2 * np.pi / 60)
# ---- scene 9: grip. 600 kg with driver, tyre friction 1.7, downforce area 3.0 m2, ordinary car 1.0 and none
MASS, MU, CLA = 600., 1.7, 3.0
DOWN = lambda kmh: .5 * RHO * CLA * (np.asarray(kmh, float) / 3.6) ** 2
CORNER = lambda kmh: MU * (MASS * 9.80665 + DOWN(kmh)) / MASS / 9.80665
CEIL = float(np.sqrt(MASS * 9.80665 / (.5 * RHO * CLA)) * 3.6)
def brake(v0, race, dt=1 / 240.):
    """(time, distance, speed km/h) from v0 km/h to rest"""
    v, x, t, o = v0 / 3.6, 0., 0., []
    while v > 0: o.append((t, x, v * 3.6)); a = CORNER(v * 3.6) * 9.80665 + .5 * RHO * CDA * v * v / MASS if race else 1.0 * 9.80665; v -= a * dt; x += max(v, 0) * dt; t += dt
    return np.array(o + [(t, x, 0.)])

# ---- scene 10: tyres
PATCH, REAL = 450., .01                              # cm2 of footprint (30 x 15 cm, our example), share truly touching (Persson: about 1% on a road)
TREAD_G = VMAX ** 2 / RW / 9.80665; TURNS = W_WHEEL / 2 / np.pi
def temp_grip(T): T = np.asarray(T, float); return 1 - .01 * np.where(T < 105, (T - 105) / 5, (T - 105) / 10) ** 2       # best at 105 C, 1% down at 100 and 115 (modern slick, simplified)
# ---- scene 11: fuel. About 210 litres carried from the start, 305 km race
TANK, PETROL, RACE = 210., .745, 305.; LOAD = TANK * PETROL; PER_KM = TANK / RACE; AIR_RACE = LOAD * AFR
def sprint(m, a=200, b=300):
    """(time, speed km/h) from a to b km/h at full throttle, with m kg of car, driver and fuel"""
    R = run(30., m=m); i, j = [int(np.argmax(R[:, 1] * 3.6 >= k)) for k in (a, b)]; o = R[i:j + 1, :2].copy(); o[:, 0] -= o[0, 0]; o[:, 1] *= 3.6; return o
# ---- scene 12: materials (MPa, g/cm3); aluminium spreads heat at 6e-5 m2/s, a burn lasts 60 degrees of crank
STEEL, TITAN = (1517., 7.85), (1250., 4.43); DIFF = 6e-5; BURN = 60 / 360 / (RPM / 60); SKIN = np.sqrt(DIFF * BURN); TURNS_RACE = RPM * 90; PIPE = 15e-6 * .6 * 850

# ---- scene 13: brakes. 340 to 80 km/h with the tyres' own limit, held to 5.5 g at most (what a driver and four small contact patches manage)
CAP = 5.5
def stop(v0=340., v1=80., dt=1 / 480.):
    """(time, distance, km/h, g) from v0 to v1"""
    v, x, t, o = v0 / 3.6, 0., 0., []
    while v > v1 / 3.6: g = min(CAP, float(CORNER(v * 3.6)) + .5 * RHO * CDA * v * v / MASS / 9.80665); o.append((t, x, v * 3.6, g)); v -= g * 9.80665 * dt; x += v * dt; t += dt
    return np.array(o + [(t, x, v1, g)])
STOP = stop(); E_STOP = .5 * MASS * ((340 / 3.6) ** 2 - (80 / 3.6) ** 2); P_STOP = E_STOP / STOP[-1, 0]
E_DRAG = float(np.trapezoid(.5 * RHO * CDA * (STOP[:, 2] / 3.6) ** 2, STOP[:, 1])); DISC = dict(m=1.3, c=1700., d=.278, t=.028)     # one carbon disc; carbon-carbon near 1.7 kJ/kg.K when hot
E_DISC = (E_STOP - E_DRAG) * .60 / 2; DT = E_DISC / DISC["m"] / DISC["c"]; KETTLE = E_STOP / (4186 * 80); STEEL_DISC = DISC["m"] * 7.85 / 1.8
# ---- scene 14: a gear change. Fifth to sixth at 290 km/h, 50 ms against one second in an ordinary car
SHIFT, SHIFT_ROAD = .05, 1.0; DROP = RPM * TOP[4] / TOP[5]; DOG_R = .035; F_DOG = TORQUE / DOG_R
# ---- scene 15: the driver. Head and helmet 6.5 kg, blink 0.2 s, 170 beats a minute for 90 minutes
HEAD, BLINK, BPM = 6.5, .2, 170.; NECK = HEAD * float(CORNER(300)); BLIND = VMAX * BLINK; BEATS = BPM * 90; PER_BEAT = RPM / BPM
# ---- scene 17: one flying lap of our own circuit: corners joined by straights, every speed from the same car (power, drag, downforce, grip)
CORNERS = [(980, 0, 48), (930, -330, 62), (1330, -520, 120), (1290, -900, 55), (830, -800, 150), (560, -1010, 85), (170, -760, 34), (420, -480, 110), (60, -330, 90), (-420, -520, 70), (-560, -150, 60), (-330, 0, 130)]
def circuit(ds=2.):
    P = np.array([c[:2] for c in CORNERS], float); R = [c[2] for c in CORNERS]; n = len(P); pts = []
    for i in range(n):
        a, b, c = P[i - 1], P[i], P[(i + 1) % n]; u = (a - b) / np.linalg.norm(a - b); w_ = (c - b) / np.linalg.norm(c - b); th = np.arccos(np.clip(u @ w_, -1, 1)); L = R[i] / np.tan(th / 2); m = (u + w_) / np.linalg.norm(u + w_); o = b + m * R[i] / np.sin(th / 2)
        p0, p1 = b + u * L, b + w_ * L; a0 = np.arctan2(*(p0 - o)[::-1]); d = (np.arctan2(*(p1 - o)[::-1]) - a0 + np.pi) % (2 * np.pi) - np.pi; k = max(4, int(abs(d) * R[i])); pts += [o + R[i] * np.array([np.cos(a0 + d * q), np.sin(a0 + d * q)]) for q in np.linspace(0, 1, k)]
    pts = np.array(pts + [pts[0]]); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]; N_ = int(s[-1] / ds); q = np.linspace(0, s[-1], N_, endpoint=False); xy = np.c_[np.interp(q, s, pts[:, 0]), np.interp(q, s, pts[:, 1])]
    f = np.fft.fftfreq(N_, ds); xy = np.fft.ifft(np.fft.fft(xy, axis=0) * np.exp(-2 * (np.pi * f * 11.) ** 2)[:, None], axis=0).real      # corner entries eased, as real ones are
    xy = np.roll(xy, -int(np.argmin(np.abs(xy[:, 0] - 120) + 1e3 * (np.abs(xy[:, 1]) > 30))), axis=0); d = np.linalg.norm(np.roll(xy, -1, 0) - xy, axis=1); t = np.unwrap(np.arctan2(*(np.roll(xy, -1, 0) - xy).T[::-1])); k = np.gradient(t) / d.mean(); k[0], k[-1] = k[1], k[-2]
    return xy, d.mean(), k
def lap():
    """per 2 m: distance, time, km/h, gear, rpm, g along, g across, throttle"""
    xy, ds, k = circuit(); n = len(xy); g0 = 9.80665; vm = np.full(n, VMAX)
    a = np.abs(k); q = a - MU * .5 * RHO * CLA / MASS; vm = np.where(q > 1e-6, np.minimum(VMAX, np.sqrt(MU * g0 / np.maximum(q, 1e-6))), VMAX); vm = np.minimum(vm, np.sqrt(5.3 * g0 / np.maximum(a, 1e-6)))
    grip = lambda v, i: np.sqrt(max(0, 1 - (v * v * a[i] / (CORNER(v * 3.6) * g0)) ** 2)) * CORNER(v * 3.6) * g0; v = vm.copy()
    def gear(v):
        r = v / RW * 60 / 2 / np.pi * np.array(GEARS); j = int(np.argmax(r <= RPM * 1.0005)); return j, r[j]
    for _ in range(3):
        for i in range(2 * n): i0, i1 = i % n, (i + 1) % n; u = v[i0]; rpm = max(6500, gear(u)[1]); p = P * (1 - 1.1 * (1 - min(1, rpm / RPM)) ** 2); f = min(grip(u, i0) * .62, p / max(u, 1) / MASS) - .5 * RHO * CDA * u * u / MASS; v[i1] = min(v[i1], np.sqrt(max(1, u * u + 2 * f * ds)))
        for i in range(2 * n, 0, -1): i0, i1 = i % n, (i - 1) % n; u = v[i0]; v[i1] = min(v[i1], np.sqrt(u * u + 2 * ds * min(CAP * g0, grip(u, i0) + .5 * RHO * CDA * u * u / MASS)))
    tm = np.r_[0, np.cumsum(ds / ((v + np.roll(v, -1)) / 2))]; gx = (np.roll(v, -1) ** 2 - v ** 2) / 2 / ds / g0; G = np.array([gear(x) for x in v])
    return dict(xy=xy, ds=ds, k=k, s=np.arange(n) * ds, t=tm[:-1], T=tm[-1], v=v * 3.6, gear=G[:, 0].astype(int) + 1, rpm=G[:, 1], gx=gx, gy=v * v * k / g0, L=n * ds)

if __name__ == "__main__":
    print(f"""displacement {V*1e3:.2f} L ({VC*1e6:.0f} cc each) | w {w:.0f} rad/s | power {P/1e3:.0f} kW = {P/745.7:.0f} hp | mean piston {V_MEAN:.1f} m/s
gas force {F_GAS/1e3:.1f} kN = {F_GAS/9806.65:.1f} t on {A*1e4:.1f} cm2 | peak acceleration {ACC/9.80665:.0f} g, x {M_PISTON*1e3:.0f} g = {F_IN/1e3:.1f} kN | fires {FIRES:.0f}/s, each cylinder {FIRES/12:.0f}/s
340 km/h: wheel {W_WHEEL*60/2/np.pi:.0f} rpm, ratio {RATIO:.2f}, wheel torque {T_WHEEL:.0f} N.m, thrust {THRUST:.0f} N, CdA {CDA:.2f} | power needed 100: {P_AT(100)/1e3:.0f}, 200: {P_AT(200)/1e3:.0f}, 300: {P_AT(300)/1e3:.0f} kW
air {AIR:.3f} kg/s, fuel {FUEL*1e3:.0f} g/s, {P_FUEL/1e6:.2f} MW in, efficiency {EFF*100:.0f}% | water {WATER:.1f} L/s for {Q_COOL/1e3:.0f} kW at 10 K | journal {JOURNAL:.0f} m/s
modelled torque: min {TOTAL(_t).min():.0f} max {TOTAL(_t).max():.0f} mean {TOTAL(_t).mean():.0f}; one cylinder peak {ONE(_t).max():.0f}; peak pressure {pressure(_t-360).max()/1e5:.0f} bar; firing {FIRE}""")
    R = run(); at = lambda k: R[np.argmax(R[:, 1] * 3.6 >= k), 0]
    print(f"road car: mean piston {ROAD['mean']:.1f} m/s, {ROAD['g']:.0f} g, {ROAD['hp']/ROAD['litres']:.0f} hp/L (V12 {P/745.7/(V*1e3):.0f}); runs out at {[k for k in range(300) if P_ROAD(k) < 112e3 * .9][-1]} km/h; fuel {112e3/.33/LHV*1e3:.0f} g/s; four-cylinder torque min {FOUR(_t).min():.0f} max {FOUR(_t).max():.0f}")
    print(f"run: 100 in {at(100):.1f} s, 200 in {at(200):.1f} s, 300 in {at(300):.1f} s, after 12 s {R[int(12*240),1]*3.6:.0f} km/h; gear ratios {np.round(GEARS,2)}")
    a = np.arange(0, 720.); b1, b2 = brake(200, True), brake(200, False)
    print(f"four big cylinders: {BIG['bore']:.0f} x {BIG['stroke']:.0f} mm, {BIG['rpm']:.0f} rpm, {BIG['hp']:.0f} hp; piston area {12*A*1e4:.0f} v {4*A*K4**2*1e4:.0f} cm2; shake {np.abs(shake4(a)).max()/9806.65:.2f} t v {np.abs(shake(a, 12)).max():.3f} N; petrol {45/.745*60/1000:.1f} L/min")
    print(f"grip: downforce = weight at {CEIL:.0f} km/h, at 340 {DOWN(340)/9.80665:.0f} kg; cornering 100/200/300: {np.round(CORNER([100,200,300]),1)} g; 200-0: {b1[-1,1]:.0f} m {b1[-1,0]:.1f} s v {b2[-1,1]:.0f} m {b2[-1,0]:.1f} s; 340-0 {brake(340,True)[-1,1]:.0f} m; first g at 340 {CORNER(340)+.5*RHO*CDA*(340/3.6)**2/MASS/9.80665:.1f}")
    f, e = sprint(MASS + LOAD), sprint(MASS)
    print(f"tyres: {PATCH*REAL:.1f} cm2 really touching, tread {TREAD_G:.0f} g at {TURNS:.0f} turns/s | fuel: {LOAD:.0f} kg, {PER_KM:.2f} L/km, {AIR_RACE:.0f} kg of air; 200-300: {e[-1,0]:.2f} s empty, {f[-1,0]:.2f} s full")
    print(f"materials: titanium {TITAN[0]/TITAN[1]:.0f} v steel {STEEL[0]/STEEL[1]:.0f}, burn {BURN*1e3:.2f} ms, skin {SKIN*1e3:.2f} mm, {TURNS_RACE/1e6:.2f} million turns, pipe +{PIPE*1e3:.1f} mm")
    print(f"brakes: 340-80 in {STOP[-1,0]:.2f} s, {STOP[-1,1]:.0f} m, {E_STOP/1e6:.2f} MJ, {P_STOP/1e6:.2f} MW = {P_STOP/P:.1f} engines, {KETTLE:.1f} litres boiled from 20 C; drag took {E_DRAG/1e6:.2f} MJ; one front disc {E_DISC/1e6:.2f} MJ, +{DT:.0f} C; same disc in steel {STEEL_DISC:.1f} kg")
    print(f"shift: 13,000 to {DROP:.0f} rpm; {290/3.6*SHIFT:.1f} m v {290/3.6*SHIFT_ROAD:.0f} m without drive; dogs {F_DOG/1e3:.1f} kN | driver: neck {NECK:.0f} kg, blink {BLIND:.1f} m, {BEATS:.0f} beats, {PER_BEAT:.0f} turns a beat")
    Z = lap(); st = [i for i in range(len(Z['v'])) if Z['v'][i] <= Z['v'][i-1] and Z['v'][i] < Z['v'][(i+1) % len(Z['v'])]]; print(f"lap: {Z['L']:.0f} m in {Z['T']:.1f} s, average {Z['L']/Z['T']*3.6:.0f} km/h, top {Z['v'].max():.0f}, slowest {Z['v'].min():.0f}; corner speeds {[round(Z['v'][i]) for i in st]}; g along {Z['gx'].min():.1f} to {Z['gx'].max():.1f}, across {np.abs(Z['gy']).max():.1f}; full throttle {np.mean(Z['gx']>.02)*100:.0f}%; {np.count_nonzero(np.diff(Z['gear']))} gear changes; fuel {Z['L']/1e3*PER_KM:.1f} L")
    print("tightest", 1/np.abs(Z['k']).max())
