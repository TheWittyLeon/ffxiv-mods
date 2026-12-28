"""Tail pattern functions: value 0..1 = highlight colour, f(u around, t along)."""
import numpy as np

# ---------------- patterns: value 0..1 = highlight colour, as f(u around, t along) ----------------
def smooth(e0, e1, x):
    x = np.clip((x - e0) / (e1 - e0), 0, 1); return x * x * (3 - 2 * x)

def vnoise(u, t, fu, ft, seed):
    """periodic-in-u value noise"""
    r = np.random.RandomState(seed); g = r.rand(fu, ft + 2)
    x = u * fu; y = t * ft
    x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int); fx = x - x0; fy = y - y0
    fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy)
    def G(a, b): return g[a % fu, np.clip(b, 0, ft + 1)]
    return (G(x0, y0) * (1 - fx) + G(x0 + 1, y0) * fx) * (1 - fy) + (G(x0, y0 + 1) * (1 - fx) + G(x0 + 1, y0 + 1) * fx) * fy

def spots(u, t, n_u, n_t, seed, rmin, rmax, ring):
    """rosettes/spots on a cylinder: cell grid, jittered centre per cell. distance in tail-surface units."""
    r = np.random.RandomState(seed)
    cu = r.rand(n_u, n_t); ct = r.rand(n_u, n_t); cr = rmin + (rmax - rmin) * r.rand(n_u, n_t)
    out = np.zeros_like(u)
    gu = u * n_u; gt = t * n_t
    for du in (-1, 0, 1):
        for dt in (-1, 0, 1):
            iu = (np.floor(gu).astype(int) + du); it = np.floor(gt).astype(int) + dt
            ok = (it >= 0) & (it < n_t)
            itc = np.clip(it, 0, n_t - 1); iuc = iu % n_u
            px = iu + cu[iuc, itc]; py = it + ct[iuc, itc]
            d = np.sqrt((gu - px) ** 2 + ((gt - py) * 1.0) ** 2)
            rad = cr[iuc, itc]
            if ring:
                v = smooth(rad * 0.45, rad * 0.6, d) * (1 - smooth(rad * 0.9, rad, d))
            else:
                v = 1 - smooth(rad * 0.8, rad, d)
            out = np.maximum(out, np.where(ok, v, 0))
    return out

def tip(t, at=0.8):
    return smooth(at - 0.06, at + 0.1, t)

def pat(name, u, t):
    top = 0.5 + 0.5 * np.cos(2 * np.pi * u)          # 1 on top, 0 underneath
    if name == "solid":
        return np.zeros_like(t)
    if name == "tipped":
        return tip(t)
    if name == "ringed":
        bands = smooth(0.45, 0.55, 0.5 + 0.5 * np.sin(2 * np.pi * (t * 6.5 + 0.25)))
        return np.maximum(bands * (t < 0.78), tip(t, 0.8))
    if name == "tiger":
        n1 = vnoise(u, t, 9, 40, 3); n2 = vnoise(u, t, 23, 90, 4)
        wob = 0.18 * (n1 - 0.5) + 0.05 * np.sin(2 * np.pi * u * 2 + t * 7)
        s = 0.5 + 0.5 * np.cos(2 * np.pi * (t * 9.5 + wob))
        width = (0.25 + 0.75 * top) * (0.6 + 0.8 * vnoise(u, t, 6, 12, 9))   # stripes thin out and break underneath
        band = smooth(1 - width * 0.42, 1 - width * 0.30, s)
        band *= smooth(0.25, 0.45, n2 + 0.3 * top)       # ragged breaks
        return np.clip(band * (t < 0.86) + tip(t, 0.86), 0, 1)
    if name == "leopard":
        r = np.random.RandomState(11)
        n_u, n_t = 6, 15
        out = np.zeros_like(u)
        gu = u * n_u; gt = t * n_t
        cu = r.rand(n_u, n_t) * 0.5 + 0.25; ct = r.rand(n_u, n_t) * 0.5 + 0.25
        rad = 0.30 + 0.12 * r.rand(n_u, n_t); ph = r.rand(n_u, n_t, 3) * 2 * np.pi
        arcs = r.randint(2, 4, (n_u, n_t)); small = r.rand(n_u, n_t) < 0.22
        for du in (-1, 0, 1):
            for dt in (-1, 0, 1):
                iu = np.floor(gu).astype(int) + du; it = np.floor(gt).astype(int) + dt
                ok = (it >= 0) & (it < n_t); iuc = iu % n_u; itc = np.clip(it, 0, n_t - 1)
                dx = gu - (iu + cu[iuc, itc]); dy = (gt - (it + ct[iuc, itc])) * 1.15
                d = np.sqrt(dx * dx + dy * dy); ang = np.arctan2(dy, dx)
                R = rad[iuc, itc] * (1 + 0.16 * np.sin(2 * ang + ph[iuc, itc, 0]) + 0.08 * np.sin(5 * ang + ph[iuc, itc, 1]))
                ring = smooth(R * 0.52, R * 0.68, d) * (1 - smooth(R * 0.92, R * 1.08, d))
                gaps = smooth(0.18, 0.38, 0.5 + 0.5 * np.sin(arcs[iuc, itc] * ang + ph[iuc, itc, 2]))   # broken into 2-3 arcs
                dot = 1 - smooth(R * 0.30, R * 0.46, d)                                               # some are plain spots
                v = np.where(small[iuc, itc], dot, ring * gaps)
                out = np.maximum(out, np.where(ok, v, 0))
        return np.maximum(out * (t < 0.9), tip(t, 0.9))
    if name == "tabby":
        dorsal = 1 - smooth(0.05, 0.09, np.minimum(u, 1 - u))
        thin = smooth(0.8, 0.9, 0.5 + 0.5 * np.cos(2 * np.pi * (t * 14 + 0.05 * np.sin(2 * np.pi * u))))
        return np.clip(np.maximum(dorsal * (t < 0.9), thin * top * (t < 0.85)), 0, 1)
    if name == "calico":
        n = vnoise(u, t, 5, 6, 21) * 0.7 + vnoise(u, t, 11, 14, 22) * 0.3
        return smooth(0.55, 0.6, n)
    if name == "starry":
        st = spots(u, t, 18, 60, 31, 0.08, 0.2, False)
        big = spots(u, t, 6, 20, 32, 0.12, 0.22, False)
        return np.clip(st + big, 0, 1) * smooth(0.0, 0.1, t)
    if name == "socks":                                  # light underside + tip, like a fox belly
        under = 1 - smooth(0.25, 0.4, top)
        return np.maximum(under * smooth(0.15, 0.3, t), tip(t, 0.78))
    raise ValueError(name)

PATTERNS = ["solid", "tipped", "ringed", "tiger", "leopard", "tabby", "calico", "starry", "socks"]

