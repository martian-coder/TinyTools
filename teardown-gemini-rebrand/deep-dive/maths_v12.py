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

if __name__ == "__main__":
    print(f"""displacement {V*1e3:.2f} L ({VC*1e6:.0f} cc each) | w {w:.0f} rad/s | power {P/1e3:.0f} kW = {P/745.7:.0f} hp | mean piston {V_MEAN:.1f} m/s
gas force {F_GAS/1e3:.1f} kN = {F_GAS/9806.65:.1f} t on {A*1e4:.1f} cm2 | peak acceleration {ACC/9.80665:.0f} g, x {M_PISTON*1e3:.0f} g = {F_IN/1e3:.1f} kN | fires {FIRES:.0f}/s, each cylinder {FIRES/12:.0f}/s
340 km/h: wheel {W_WHEEL*60/2/np.pi:.0f} rpm, ratio {RATIO:.2f}, wheel torque {T_WHEEL:.0f} N.m, thrust {THRUST:.0f} N, CdA {CDA:.2f} | power needed 100: {P_AT(100)/1e3:.0f}, 200: {P_AT(200)/1e3:.0f}, 300: {P_AT(300)/1e3:.0f} kW
air {AIR:.3f} kg/s, fuel {FUEL*1e3:.0f} g/s, {P_FUEL/1e6:.2f} MW in, efficiency {EFF*100:.0f}% | water {WATER:.1f} L/s for {Q_COOL/1e3:.0f} kW at 10 K | journal {JOURNAL:.0f} m/s
modelled torque: min {TOTAL(_t).min():.0f} max {TOTAL(_t).max():.0f} mean {TOTAL(_t).mean():.0f}; one cylinder peak {ONE(_t).max():.0f}; peak pressure {pressure(_t-360).max()/1e5:.0f} bar; firing {FIRE}""")
