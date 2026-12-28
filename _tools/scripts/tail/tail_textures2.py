"""Custom tail v2 textures: one atlas cell per ring (see tail_layout.py), dense soft fur clumps, square texel density.
Hair layout: norm R/G normal, B highlight mask (pattern), A alpha. mask: R spec, G gloss, B 49, A shading.
Usage: python tail_textures2.py <out_dir> [ring_size=2048]"""
import math, os, sys, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tail_layout import RINGS, COLS, ROWS, cell, END_T
import tail_textures_patterns as PAT

OUT = sys.argv[1]; RT = int(sys.argv[2]) if len(sys.argv) > 2 else 2048; CT = 1024
os.makedirs(OUT, exist_ok=True)
rng = random.Random(11)
SS = 2
CW, CH = RT // COLS, RT // ROWS

def fur_cell(seed):
    """Soft puffy fur strip (learned from Furrine): many small overlapping teardrop tufts with soft alpha,
    brighter in each tuft's middle. Root part (top) is solid and sits under the previous ring.
    returns alpha, height, shade arrays (CH x CW), wrapping horizontally"""
    r = np.random.RandomState(seed)
    W, H = CW, CH
    A = np.zeros((H, W + 128), np.float32); S = np.zeros_like(A); Ht = np.zeros_like(A)
    pad = 64
    A[: int(H * 0.22)] = 1.0; S[: int(H * 0.22)] = 0.55; Ht[: int(H * 0.22)] = 0.35
    for layer, (n, ymin, ymax, wmin, wmax) in enumerate([(int(W / 5), 0.12, 0.25, 16, 30), (int(W / 4), 0.22, 0.38, 13, 24), (int(W / 3.5), 0.35, 0.5, 10, 19)]):
        for _ in range(n):
            cx = r.uniform(0, W) + pad
            top = H * r.uniform(ymin, ymax)
            ln = H * r.uniform(0.5, 0.75) * (1 - 0.1 * layer)
            hw = r.uniform(wmin, wmax) * (W / 512)
            lean = r.uniform(-0.5, 0.5) * hw
            y0, y1 = int(top), min(H, int(top + ln) + 2)
            x0, x1 = int(cx - hw * 1.6), int(cx + hw * 1.6) + 1
            yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
            f = np.clip((yy - top) / ln, 0, 1)
            half = hw * (np.clip(np.sin(np.pi * np.clip(f * 0.6 + 0.2, 0, 1)), 0, 1) ** 0.5) * np.clip(1 - f, 0, 1) ** 0.6 + 0.6
            dx = (xx - cx - lean * f * f) / half
            core = np.clip(1 - np.abs(dx), 0, 1)
            al = np.clip(core * 2.2, 0, 1) * np.clip((1 - f) * 2.2, 0, 1)
            dome = np.sqrt(core) * (1 - 0.5 * f)
            sh = 0.62 + 0.3 * dome * r.uniform(0.85, 1.0) + 0.03 * layer
            sl = (slice(y0, y1), slice(x0, x1))
            A[sl] = np.maximum(A[sl], al)
            S[sl] = S[sl] * (1 - al) + sh * al
            Ht[sl] = Ht[sl] * (1 - al) + dome * al
    # wrap the padding back in
    for arr in (A, S, Ht):
        arr[:, pad:pad + pad] = np.maximum(arr[:, pad:pad + pad], arr[:, W + pad:W + 2 * pad]) if arr is A else np.where(arr[:, W + pad:W + 2 * pad] > 0, arr[:, W + pad:W + 2 * pad], arr[:, pad:2 * pad])
        arr[:, W:W + pad] = np.where(arr[:, 0:pad] > 0, arr[:, 0:pad], arr[:, W:W + pad]) if arr is not A else np.maximum(arr[:, W:W + pad], arr[:, 0:pad])
    A, S, Ht = [np.nan_to_num(x[:, pad:W + pad]) for x in (A, S, Ht)]
    A[: int(H * 0.22)] = 1.0
    # fine strand grain for the normal map
    grain = r.rand(H, W).astype(np.float32)
    from PIL import Image as _I
    g = np.asarray(_I.fromarray((grain * 255).astype(np.uint8)).resize((W // 3, H // 14), _I.BILINEAR).resize((W, H), _I.BICUBIC), np.float32) / 255
    Ht = Ht * 0.8 + g * 0.2
    return A * 255, Ht * 255, S * 255

def normal_from_height(h, strength=2.0):
    a = h / 255.0
    gx = (np.roll(a, -1, 1) - np.roll(a, 1, 1)) * strength
    gy = (np.roll(a, -1, 0) - np.roll(a, 1, 0)) * strength
    nz = 1 / np.sqrt(gx * gx + gy * gy + 1)
    return ((-gx * nz) * 0.5 + 0.5) * 255, ((gy * nz) * 0.5 + 0.5) * 255

A = np.zeros((RT, RT), np.float32); HT = np.zeros_like(A); SH = np.zeros_like(A)
U = np.zeros_like(A); T = np.full_like(A, -1)
for k, (s0, ln, fl) in enumerate(RINGS):
    u0, v0, u1, v1 = cell(k)
    x0, y0 = int(u0 * RT), int(v0 * RT)
    a, h, sh = fur_cell(100 + k)
    A[y0:y0 + CH, x0:x0 + CW] = a; HT[y0:y0 + CH, x0:x0 + CW] = h; SH[y0:y0 + CH, x0:x0 + CW] = sh
    yy, xx = np.mgrid[0:CH, 0:CW].astype(np.float32)
    U[y0:y0 + CH, x0:x0 + CW] = xx / CW
    T[y0:y0 + CH, x0:x0 + CW] = s0 + (yy / CH) * ln
nr, ng = normal_from_height(HT)
SHn = np.where(A > 0, SH, 0)

def save(path, r, g, b, a):
    Image.fromarray(np.dstack([r, g, b, a]).clip(0, 255).astype(np.uint8), "RGBA").save(path)

save(os.path.join(OUT, "ring_s.png"), np.full_like(A, 18), 50 + 0.25 * SHn, np.full_like(A, 49), 40 + 0.84 * SHn)

# core: strands run along the tail -> fine in u, coarse in t
cy, cx = np.mgrid[0:CT, 0:CT].astype(np.float32)
CU = cx / CT; CTt = -0.06 + (cy / CT) * (END_T + 0.06)
ch = PAT.vnoise(CU, (CTt + 0.06) / 1.11, 260, 22, 5) * 0.6 + PAT.vnoise(CU, (CTt + 0.06) / 1.11, 120, 10, 6) * 0.4
cnr, cng = normal_from_height(ch * 255, 1.4)
save(os.path.join(OUT, "core_s.png"), np.full_like(ch, 18), np.full_like(ch, 60), np.full_like(ch, 49), 130 + 80 * ch)

Tn = np.clip(T, 0, 1)
for name in PAT.PATTERNS:
    rb = np.where(T >= -0.5, PAT.pat(name, U, Tn), 0) * 255
    save(os.path.join(OUT, f"ring_n_{name}.png"), nr, ng, rb, A)
    cb = PAT.pat(name, CU, np.clip(CTt, 0, 1)) * 255
    save(os.path.join(OUT, f"core_n_{name}.png"), cnr, cng, cb, np.full_like(cb, 255))
    print("pattern", name)
print("done", OUT)


