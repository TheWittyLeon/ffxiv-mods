"""Shared layout for the custom tail v3.
t = distance along the tail in metres from the spine start (Miqo'te rest pose, tail length ~1.0).
Rings: long, heavily overlapping fur cones (proportions follow what we measured on Furrine's tail), but more of them.
Ring atlas: ATLAS x ATLAS, COLS x ROWS cells, one cell per ring, each strip tiles horizontally."""
import math

N_RINGS = 28
ATLAS = 4096
COLS, ROWS = 2, 14
CORE_TEX = 2048
T_START, END_T = -0.06, 1.05

def _interp(x, xs, ys):
    if x <= xs[0]: return ys[0]
    if x >= xs[-1]: return ys[-1]
    for i in range(len(xs) - 1):
        if xs[i] <= x <= xs[i + 1]:
            f = (x - xs[i]) / (xs[i + 1] - xs[i]); return ys[i] * (1 - f) + ys[i + 1] * f

def smoothstep(a, b, x):
    x = min(1, max(0, (x - a) / (b - a))); return x * x * (3 - 2 * x)

_S = [-0.06, 0.10, 0.30, 0.45, 0.60, 0.72, 0.83, 0.90, 0.95, 0.985]
_LEN = [0.150, 0.190, 0.240, 0.225, 0.195, 0.155, 0.115, 0.105, 0.080, 0.062]
_FLARE = [1.70, 1.90, 1.85, 1.62, 1.36, 1.12, 0.88, 0.50, 0.32, 0.40]

def rings():
    """list of (start t, length, edge radius / root radius)"""
    out = []
    for k in range(N_RINGS):
        s0 = -0.06 + (0.985 + 0.06) * k / (N_RINGS - 1)
        out.append((s0, _interp(s0, _S, _LEN), _interp(s0, _S, _FLARE)))
    return out

RINGS = rings()

def cell_px(k):
    """pixel rect (x0, y0, w, h) of ring k's cell in the atlas (y down)"""
    c, r = k % COLS, k // COLS
    w = ATLAS // COLS
    y0 = int(round(r * ATLAS / ROWS)); y1 = int(round((r + 1) * ATLAS / ROWS))
    return c * w, y0, w, y1 - y0

CELL_H = min(cell_px(k)[3] for k in range(N_RINGS))     # bake height (px); cells are 292 or 293 px tall
CELL_W = ATLAS // COLS

# core radius by t, per shape
_T = [-0.06, 0.11, 0.24, 0.375, 0.55, 0.68, 0.78, 0.87, 0.94, 0.985, 1.02, 1.04, 1.05]
_R = [0.035, 0.046, 0.066, 0.080, 0.105, 0.1175, 0.122, 0.114, 0.093, 0.068, 0.040, 0.020, 0.0]

def _core(shape, t):
    r = _interp(t, _T, _R)
    if shape == "fluffy": return r
    if shape == "slim": return r * 0.55
    if shape == "bigtip": return r * (0.5 + 0.55 * smoothstep(0.45, 0.8, t))
    if shape == "puff": return r * 1.12 + 0.035 * smoothstep(-0.02, 0.2, t) * (1 - smoothstep(0.8, 1.0, t))
    raise ValueError(shape)

# Base like Furrine's (measured): no neck. The tail leaves the body already thick (radius 3.5 cm at the body,
# 4.6 cm 11 cm out) and furry right from the start.
BASE_R = {"fluffy": 0.036, "puff": 0.040, "bigtip": 0.034, "slim": 0.027}

def core_radius(shape, t):
    k = smoothstep(-0.06, 0.20, t)
    base = BASE_R[shape] * (1 + 0.9 * max(0.0, t + 0.06))
    return base * (1 - k) + _core(shape, t) * k

def base_fur(t):
    """fur is nearly full length right at the body"""
    return 0.8 + 0.2 * smoothstep(-0.04, 0.12, t)

# Fur rings sit on the core like shingles: radius = core radius + a lift that grows with the distance from the
# ring's own start. An earlier ring is always further along its own length, so it always lies outside the next
# one and the rings never cut through each other (that is what made the hard-edged patches in v2).
import os
STYLE = os.environ.get("TAIL_STYLE", "sleek")          # "sleek" or "fuzzy" (messier, stands off the tail more)
FUZZY = STYLE == "fuzzy"
LIFT = {"fluffy": 0.16, "slim": 0.11, "bigtip": 0.15, "puff": 0.21}
if FUZZY: LIFT = {k: v * 1.7 for k, v in LIFT.items()}

def ring_radius(shape, s0, d, th):
    """radius of a ring that starts at s0, at distance d along it and angle th around the tail"""
    t = s0 + d
    taper = 1 - 0.5 * smoothstep(0.85, 1.05, t)
    wob = 1 + 0.10 * math.sin(3 * th + 9 * t) + 0.07 * math.sin(7 * th - 13 * t)
    if FUZZY: wob += 0.10 * math.sin(5 * th + 21 * t) + 0.08 * math.sin(11 * th - 17 * t)
    return core_radius(shape, t) + 0.0015 + LIFT[shape] * d * taper * base_fur(t) * wob

def ring_width(k):
    """physical width (m) of ring k's fur strip: its circumference half way along, on the fluffy shape"""
    s0, ln, _ = RINGS[k]
    return max(0.16, 2 * math.pi * ring_radius("fluffy", s0, ln * 0.5, 0.0))

SHAPES = ["fluffy", "slim", "bigtip", "puff"]
