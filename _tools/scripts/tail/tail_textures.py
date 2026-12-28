"""Generate our own tail fur textures (hair.shpk layout) and pattern variants.
Ring atlas: one row per fur ring, root at the top of the row, ragged strand edge at the bottom.
Core: u = around the tail (0 = top), v = along the tail (0 = root).
Hair layout: norm R/G = normal, B = highlight mask (pattern), A = alpha. mask R spec, G roughness, B 49, A shading.
Usage: python tail_textures.py <out_dir>"""
import json, math, os, sys, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
P = json.load(open(os.path.join(HERE, "tail_params.json")))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
RT, CT, ROWS, NR = P["ring_tex"], P["core_tex"], P["rows"], P["rings"]
RH = RT / ROWS
rng = random.Random(7)

def ring_t(i):
    return P["ring_t0"] + i * (P["ring_t1"] - P["ring_t0"]) / (NR - 1)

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
    return smooth(at, at + 0.07, t)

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
        n_u, n_t = 5, 13
        out = np.zeros_like(u)
        gu = u * n_u; gt = t * n_t
        cu = r.rand(n_u, n_t) * 0.6 + 0.2; ct = r.rand(n_u, n_t) * 0.6 + 0.2
        ang = r.rand(n_u, n_t, 5) * 2 * np.pi; on = r.rand(n_u, n_t, 5) > 0.2
        for du in (-1, 0, 1):
            for dt in (-1, 0, 1):
                iu = np.floor(gu).astype(int) + du; it = np.floor(gt).astype(int) + dt
                ok = (it >= 0) & (it < n_t); iuc = iu % n_u; itc = np.clip(it, 0, n_t - 1)
                px = iu + cu[iuc, itc]; py = it + ct[iuc, itc]
                for k in range(5):           # broken rosette: 5 blobs around a centre
                    a = ang[iuc, itc, k] * 0 + (k / 5) * 2 * np.pi + ang[iuc, itc, 0]
                    bx = px + 0.26 * np.cos(a); by = py + 0.26 * np.sin(a) / 1.3
                    d = np.sqrt((gu - bx) ** 2 + ((gt - by) * 1.3) ** 2)
                    v = 1 - smooth(0.11, 0.155, d)
                    out = np.maximum(out, np.where(ok & on[iuc, itc, k], v, 0))
        return np.maximum(out * (t < 0.88), tip(t, 0.88))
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

# ---------------- ring atlas strands ----------------
SS = 2
W, H = RT * SS, RT * SS
height = Image.new("L", (W, H), 0); hd = ImageDraw.Draw(height)
alpha = Image.new("L", (W, H), 0); ad = ImageDraw.Draw(alpha)
shade = Image.new("L", (W, H), 0); sd = ImageDraw.Draw(shade)
for row in range(ROWS):
    y0 = row * RH * SS
    yh = RH * SS
    ad.rectangle([0, y0, W, y0 + yh * 0.38], fill=255)   # dense base
    sd.rectangle([0, y0, W, y0 + yh * 0.38], fill=110)
    for k in range(int(W / 3.2)):
        x = rng.uniform(0, W)
        ys = y0 + yh * rng.uniform(0.0, 0.3)
        L = yh * rng.uniform(0.55, 0.97) - (ys - y0)
        bend = rng.uniform(-1, 1) * yh * 0.18
        w = rng.uniform(1.8, 3.6) * SS
        pts = []
        for j in range(7):
            f = j / 6
            pts.append((x + bend * f * f, ys + L * f, w * (1 - f) + 0.6))
        for (xa, ya, wa), (xb, yb, wb) in zip(pts, pts[1:]):
            for off in (0, -W, W):
                ad.line([(xa + off, ya), (xb + off, yb)], fill=255, width=max(1, int(wa)))
                hd.line([(xa + off, ya), (xb + off, yb)], fill=int(120 + 120 * rng.random()), width=max(1, int(wa * 0.55)))
                sd.line([(xa + off, ya), (xb + off, yb)], fill=int(130 + 120 * ((ya - y0) / yh)), width=max(1, int(wa)))
alpha = alpha.resize((RT, RT), Image.LANCZOS)
height = height.resize((RT, RT), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.8))
shade = shade.resize((RT, RT), Image.LANCZOS)

def normal_from_height(h, strength=2.5):
    a = np.asarray(h, dtype=np.float32) / 255.0
    gx = (np.roll(a, -1, 1) - np.roll(a, 1, 1)) * strength
    gy = (np.roll(a, -1, 0) - np.roll(a, 1, 0)) * strength
    nz = 1 / np.sqrt(gx * gx + gy * gy + 1)
    return ((-gx * nz) * 0.5 + 0.5) * 255, ((gy * nz) * 0.5 + 0.5) * 255

nr, ng = normal_from_height(height)
A = np.asarray(alpha, dtype=np.float32)
# ring UV -> (u, t) per pixel
yy, xx = np.mgrid[0:RT, 0:RT].astype(np.float32)
row = np.floor(yy / RH); vrow = (yy - row * RH) / RH
U = xx / RT
T = np.zeros_like(U)
for i in range(ROWS):
    m = row == i
    T[m] = np.clip(ring_t(min(i, NR - 1)), 0, 1) + vrow[m] * P["ring_span"]
T = np.clip(T, 0, 1)

def save_rgba(path, r, g, b, a):
    Image.fromarray(np.dstack([r, g, b, a]).clip(0, 255).astype(np.uint8), "RGBA").save(path)

S = np.asarray(shade, dtype=np.float32)
save_rgba(os.path.join(OUT, "ring_s.png"), np.full_like(A, 20), 60 + 0.25 * S, np.full_like(A, 49), 90 + 0.65 * S)

# ---------------- core ----------------
cy, cx = np.mgrid[0:CT, 0:CT].astype(np.float32)
CU = cx / CT; CTt = cy / CT
ch = vnoise(CU, CTt, 96, 160, 5) * 0.6 + vnoise(CU, CTt, 48, 80, 6) * 0.4
ch_img = Image.fromarray((ch * 255).astype(np.uint8))
cnr, cng = normal_from_height(ch_img, 1.2)
save_rgba(os.path.join(OUT, "core_s.png"), np.full_like(ch, 20), np.full_like(ch, 70), np.full_like(ch, 49), 150 + 80 * ch)

for name in PATTERNS:
    rb = pat(name, U, T) * 255
    save_rgba(os.path.join(OUT, f"ring_n_{name}.png"), nr, ng, rb, A)
    cb = pat(name, CU, CTt) * 255
    save_rgba(os.path.join(OUT, f"core_n_{name}.png"), cnr, cng, cb, np.full_like(cb, 255))
    print("pattern", name)
print("done", OUT)


