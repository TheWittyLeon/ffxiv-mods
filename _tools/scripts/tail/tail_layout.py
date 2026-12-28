"""Shared layout for the custom tail v2 (proportions learned from measuring Furrine's rings):
long, heavily overlapping fur rings that flare out along the body and close in at the end like a brush.
t = distance along the tail in metres from the spine start (Miqo'te rest pose, tail length ~1.0)."""
import math

# ring start, ring length, edge radius / root radius
RINGS = [
    (-0.06, 0.150, 1.70), (-0.02, 0.155, 1.75), (0.04, 0.170, 1.85), (0.11, 0.190, 1.90), (0.19, 0.180, 1.70),
    (0.24, 0.210, 1.70), (0.30, 0.240, 1.85), (0.375, 0.240, 1.72), (0.445, 0.225, 1.60), (0.55, 0.190, 1.42),
    (0.61, 0.195, 1.35), (0.68, 0.160, 1.22), (0.725, 0.155, 1.10), (0.785, 0.125, 0.98), (0.83, 0.110, 0.86),
    (0.87, 0.110, 0.62), (0.90, 0.110, 0.45), (0.95, 0.080, 0.30), (0.98, 0.060, 0.40),
]
COLS, ROWS = 4, 5                      # ring texture atlas: one cell per ring

def cell(k):
    """(u0, v0_top, u1, v1_bottom) in image space (0..1, y down)"""
    c, r = k % COLS, k // COLS
    return c / COLS, r / ROWS, (c + 1) / COLS, (r + 1) / ROWS

# core radius by t, per shape
_T = [-0.06, 0.11, 0.24, 0.375, 0.55, 0.68, 0.78, 0.87, 0.95, 0.985, 1.05]
_R = [0.035, 0.046, 0.066, 0.080, 0.105, 0.1175, 0.122, 0.111, 0.077, 0.050, 0.0]

def _interp(x, xs, ys):
    if x <= xs[0]: return ys[0]
    if x >= xs[-1]: return ys[-1]
    for i in range(len(xs) - 1):
        if xs[i] <= x <= xs[i + 1]:
            f = (x - xs[i]) / (xs[i + 1] - xs[i]); return ys[i] * (1 - f) + ys[i + 1] * f

def smoothstep(a, b, x):
    x = min(1, max(0, (x - a) / (b - a))); return x * x * (3 - 2 * x)

def core_radius(shape, t):
    return _core(shape, t) * math.sqrt(min(1.0, max(0.0, (t + 0.06) / 0.05)))

def _core(shape, t):
    r = _interp(t, _T, _R)
    if shape == "fluffy": return r
    if shape == "slim": return r * 0.55
    if shape == "bigtip": return r * (0.5 + 0.55 * smoothstep(0.45, 0.8, t))
    if shape == "puff": return r * 1.12 + 0.035 * smoothstep(-0.02, 0.2, t) * (1 - smoothstep(0.8, 1.0, t))
    raise ValueError(shape)

SHAPES = ["fluffy", "slim", "bigtip", "puff"]
END_T = 1.05

