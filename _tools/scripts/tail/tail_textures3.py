"""Compose the custom tail v3 textures from the hair-strand bakes (tail_fur_bake.py).
Hair shader layout: norm R/G = normal, B = highlight mask (pattern), A = alpha.  mask: R spec, G gloss, B 49, A shading.
The pattern is looked up at each strand's ROOT, so every hair carries one colour from root to tip, like real fur.
Usage: python tail_textures3.py <bake_dir> <out_dir> [pattern,pattern,...]"""
import os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tail_layout3 import FUZZY, RINGS, ATLAS, CELL_W, CELL_H, CORE_TEX, cell_px, T_START, END_T
import tail_textures_patterns as PAT

BAKE, OUT = sys.argv[1], sys.argv[2]
ONLY = sys.argv[3].split(",") if len(sys.argv) > 3 else PAT.PATTERNS
os.makedirs(OUT, exist_ok=True)

ROOT_PULL = 0.3

def pushpull(val, w):
    """fill pixels with no coverage from their neighbourhood. val (H, W, C) premultiplied by w (H, W)."""
    H, W = w.shape
    if min(H, W) <= 2:
        return val / np.maximum(w, 1e-6)[..., None]
    H2, W2 = (H + 1) // 2, (W + 1) // 2
    vp = np.zeros((H2 * 2, W2 * 2, val.shape[2]), np.float32); vp[:H, :W] = val
    wp = np.zeros((H2 * 2, W2 * 2), np.float32); wp[:H, :W] = w
    vs = vp.reshape(H2, 2, W2, 2, -1).sum((1, 3)); ws = wp.reshape(H2, 2, W2, 2).sum((1, 3))
    low = pushpull(vs, ws)
    up = np.repeat(np.repeat(low, 2, 0), 2, 1)[:H, :W]
    out = val / np.maximum(w, 1e-6)[..., None]
    k = np.clip(w * 4, 0, 1)[..., None]
    return out * k + up * (1 - k)

def blur1(a, r=1):
    out = a.copy()
    for ax in (0, 1):
        out = (np.roll(out, 1, ax) + 2 * out + np.roll(out, -1, ax)) / 4
    return out

def load(name):
    A = np.load(os.path.join(BAKE, name + "_A.npy")); B = np.load(os.path.join(BAKE, name + "_B.npy"))
    al = np.clip(A[..., 3], 0, 1)
    fa = pushpull(A[..., :3], al)                      # height, random, root-to-tip
    fb = pushpull(B[..., :3], np.clip(B[..., 3], 0, 1))  # root T, cos, sin
    T = fb[..., 0] * 1.2 - 0.1
    U = (np.arctan2(fb[..., 2] - 0.5, fb[..., 1] - 0.5) / (2 * np.pi)) % 1.0
    return al, fa[..., 0], fa[..., 1], fa[..., 2], T, U

def blurn(a, n):
    for _ in range(n): a = blur1(a)
    return a

def normal_rg(h, sx, sy, lump=0.0):
    """strand-level normal plus a softer clump-level one (lump) for depth"""
    hs = blur1(h)
    gx = (np.roll(hs, -1, 1) - np.roll(hs, 1, 1)) * sx
    gy = (np.roll(hs, -1, 0) - np.roll(hs, 1, 0)) * sy
    if lump:
        hl = blurn(h, 14)
        gx = gx + (np.roll(hl, -2, 1) - np.roll(hl, 2, 1)) * lump
        gy = gy + (np.roll(hl, -2, 0) - np.roll(hl, 2, 0)) * lump
    gy[0] = 0; gy[-1] = 0
    nz = 1 / np.sqrt(gx * gx + gy * gy + 1)
    return (-gx * nz) * 0.5 + 0.5, (gy * nz) * 0.5 + 0.5

def shade(h, rnd, tip):
    return np.clip(0.42 + 0.38 * h + 0.22 * (rnd - 0.5) + 0.10 * tip, 0, 1)

# ---------------- rings ----------------
RA = np.zeros((ATLAS, ATLAS), np.float32); RNX = np.full_like(RA, 0.5); RNY = np.full_like(RA, 0.5)
RS = np.zeros_like(RA); RT = np.zeros_like(RA); RU = np.zeros_like(RA)
for k in range(len(RINGS)):
    al, h, rnd, tip, T, U = load(f"ring{k:02d}")
    x0, y0, w, hh = cell_px(k)
    sl = (slice(y0, y0 + CELL_H), slice(x0, x0 + w))
    nx, ny = normal_rg(h, 4.6, 3.0, 20.0 if FUZZY else 9.0)
    # pattern coordinate: mostly where the pixel sits on the tail, pulled part of the way to the hair's root,
    # so markings stay crisp but their edges break up along the hairs
    Tpix = RINGS[k][0] + (np.arange(CELL_H, dtype=np.float32)[:, None] + 0.5) / CELL_H * RINGS[k][1]
    T = Tpix * (1 - ROOT_PULL) + T * ROOT_PULL
    RA[sl] = al; RNX[sl] = nx; RNY[sl] = ny; RS[sl] = shade(h, rnd, tip); RT[sl] = T; RU[sl] = U
    for e in range(y0 + CELL_H, y0 + hh):               # cells are 292 or 293 px: repeat the last row, no coverage
        RT[e, x0:x0 + w] = T[-1]; RU[e, x0:x0 + w] = U[-1]; RS[e, x0:x0 + w] = RS[y0 + CELL_H - 1, x0:x0 + w]
    print("ring", k, "coverage %.2f" % al.mean(), flush=True)
RAo = np.clip(RA * 1.12, 0, 1) ** 0.85                  # keep thin tips alive through the game's alpha test

# ---------------- core ----------------
cal, ch, crnd, ctip, CT_, CU_ = load("core")
cnx, cny = normal_rg(ch, 4.5, 4.5, 9.0)
CTpix = T_START + (np.arange(CORE_TEX, dtype=np.float32)[:, None] + 0.5) / CORE_TEX * (END_T - T_START)
CT_ = CTpix * (1 - ROOT_PULL) + CT_ * ROOT_PULL
CS = shade(ch, crnd, ctip)

def save(path, r, g, b, a):
    Image.fromarray((np.dstack([r, g, b, a]).clip(0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(path, compress_level=3)

one = np.ones_like(RA); cone = np.ones_like(ch)
save(os.path.join(OUT, "ring_s.png"), one * 19 / 255, (70 + 45 * RS) / 255, one * 49 / 255, (95 + 135 * RS) / 255)
save(os.path.join(OUT, "core_s.png"), cone * 12 / 255, (45 + 40 * CS) / 255, cone * 49 / 255, (120 + 125 * CS) / 255)
for name in ONLY:
    save(os.path.join(OUT, f"ring_n_{name}.png"), RNX, RNY, PAT.pat(name, RU, np.clip(RT, 0, 1)), RAo)
    save(os.path.join(OUT, f"core_n_{name}.png"), cnx, cny, PAT.pat(name, CU_, np.clip(CT_, 0, 1)), cone)
    print("pattern", name, flush=True)
print("normal std ring", RNX[RA > 0.5].std() * 255, RNY[RA > 0.5].std() * 255, "core", cnx.std() * 255, cny.std() * 255)
print("done", OUT)
