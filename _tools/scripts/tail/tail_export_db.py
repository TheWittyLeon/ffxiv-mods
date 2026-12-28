"""Write the custom tail (same geometry as tail_build3.py) straight into a TexTools .db, ready for ConsoleTools /wrap.

Usage: TAIL_STYLE=sleek|fuzzy python tail_export_db.py <template.db> <out.db> <shape> <core_mat> <ring_mat>
  template.db : any unwrapped c0801t0003_til.db (gives meta + skeleton tables)
  materials   : full names such as /mt_c0801t0003_d.mtrl
Game space = (x, z, -y) of the Blender space the layout is defined in. UV v is bottom-up, +1 (TexTools convention).
"""
import json, math, os, shutil, sqlite3, sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from tail_layout3 import RINGS, ATLAS, CELL_H, cell_px, core_radius, ring_radius, END_T, T_START  # noqa: E402

P = json.load(open(os.path.join(HERE, "tail_params.json")))
START = np.array(P["start"], float); D = np.array(P["dir"], float); D /= np.linalg.norm(D)
SIDE = np.array([1.0, 0, 0]); UP = np.cross(SIDE, D); UP /= np.linalg.norm(UP)
BONES = sorted(P["bones"].items(), key=lambda kv: kv[1])
BONE_NAMES = [b for b, _ in BONES]
NA_RING, NA_CORE, NS_CORE = 32, 24, 72
ROWF = [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]


def to_game(p):
    return np.stack([p[..., 0], p[..., 2], -p[..., 1]], -1)


def frame_point(t, th, r):
    return START + D * t + r * (math.cos(th) * UP + math.sin(th) * SIDE)


def weights(t):
    t = min(t, 1.0)
    if t <= BONES[0][1]: return [(0, 1.0)]
    if t >= BONES[-1][1]: return [(len(BONES) - 1, 1.0)]
    for i in range(len(BONES) - 1):
        sa, sb = BONES[i][1], BONES[i + 1][1]
        if sa <= t <= sb:
            f = (t - sa) / (sb - sa)
            f = round(f * 255) / 255
            return [(i, 1 - f), (i + 1, f)] if 0 < f < 1 else [(i + (f >= 1), 1.0)]


def grid(rows, cols, pos, uvf):
    """rows: list of (t, ...) ; returns positions (R, C+1, 3) in Blender space, uvs, t per vertex, quads"""
    R = len(rows)
    Pn = np.zeros((R, cols + 1, 3)); UV = np.zeros((R, cols + 1, 2)); T = np.zeros((R, cols + 1))
    for i, row in enumerate(rows):
        for j in range(cols + 1):
            Pn[i, j] = pos(row, j, cols); UV[i, j] = uvf(i, j, cols); T[i, j] = row[0]
    # smooth normals from the grid (wrap around j), pointing away from the spine
    a = Pn[:, :cols]
    dj = np.roll(a, -1, 1) - np.roll(a, 1, 1)
    di = np.gradient(a, axis=0)
    n = np.cross(dj, di)
    axis_pt = START + ((a - START) @ D)[..., None] * D
    radial = a - axis_pt
    ln = np.linalg.norm(n, axis=-1, keepdims=True)
    rl = np.linalg.norm(radial, axis=-1, keepdims=True)
    fallback = np.where(rl > 1e-9, radial / np.maximum(rl, 1e-9), D)
    n = np.where(ln > 1e-12, n / np.maximum(ln, 1e-12), fallback)
    flip = np.sum(n * fallback, -1, keepdims=True) < 0
    n = np.where(flip & (rl > 1e-6), -n, n)
    N = np.concatenate([n, n[:, :1]], 1)
    tan = dj / np.maximum(np.linalg.norm(dj, axis=-1, keepdims=True), 1e-12)
    TAN = np.concatenate([tan, tan[:, :1]], 1)
    tris = []
    for i in range(R - 1):
        for j in range(cols):
            q = [i * (cols + 1) + j, i * (cols + 1) + j + 1, (i + 1) * (cols + 1) + j + 1, (i + 1) * (cols + 1) + j]
            tris += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]
    return Pn.reshape(-1, 3), N.reshape(-1, 3), TAN.reshape(-1, 3), UV.reshape(-1, 2), T.reshape(-1), tris


def orient(Pn, N, tris):
    """make every triangle's winding agree with its vertex normals (front face = counter-clockwise from outside)"""
    out = []
    for a, b, c in tris:
        g = np.cross(Pn[b] - Pn[a], Pn[c] - Pn[a])
        out.append((a, b, c) if np.dot(g, N[a] + N[b] + N[c]) >= 0 else (a, c, b))
    return out


def geometry(shape):
    L = END_T - T_START
    rows = [(T_START + L * k / NS_CORE,) for k in range(NS_CORE + 1)]
    core = grid(rows, NA_CORE, lambda row, j, c: frame_point(row[0], 2 * math.pi * (j % c) / c, max(core_radius(shape, row[0]), 0.0006)),
                lambda i, j, c: (j / c, 1 - i / NS_CORE))
    rings = []
    for k, (s0, ln, fl) in enumerate(RINGS):
        x0, y0, w, hh = cell_px(k)
        rows = [(s0 + ln * f, ln * f) for f in ROWF]

        def pos(row, j, c, s0=s0):
            t, d = row; th = 2 * math.pi * (j % c) / c
            return frame_point(t, th, ring_radius(shape, s0, d, th))

        def uvf(i, j, c, x0=x0, y0=y0, w=w):
            return ((x0 + w * j / c) / ATLAS, 1 - (y0 + 0.5 + (CELL_H - 1.0) * ROWF[i]) / ATLAS)
        rings.append(grid(rows, NA_RING, pos, uvf))
    x0, y0, w, hh = cell_px(0)
    rows = [(-0.03 - 0.045 * f, f) for f in ROWF]

    def cpos(row, j, c):
        t, f = row; th = 2 * math.pi * (j % c) / c
        wob = 1 + 0.25 * math.sin(5 * th + 1.3) + 0.2 * math.sin(9 * th + 4.0)
        return frame_point(t, th, core_radius(shape, -0.03 - 0.045 * f) + 0.001 + 0.004 * f * wob)
    rings.append(grid(rows, NA_RING, cpos, lambda i, j, c: ((x0 + w * j / c) / ATLAS, 1 - (y0 + 0.5 + (CELL_H - 1.0) * ROWF[i]) / ATLAS)))
    return core, rings


def merge(parts):
    Pn, N, TAN, UV, T, tris = [], [], [], [], [], []
    off = 0
    for p, n, tn, uv, t, tr in parts:
        tr = orient(p, n, tr)
        Pn.append(p); N.append(n); TAN.append(tn); UV.append(uv); T.append(t)
        tris += [(a + off, b + off, c + off) for a, b, c in tr]; off += len(p)
    return np.concatenate(Pn), np.concatenate(N), np.concatenate(TAN), np.concatenate(UV), np.concatenate(T), tris


def main(template, out, shape, core_mat, ring_mat):
    core, rings = geometry(shape)
    shutil.copyfile(template, out)
    c = sqlite3.connect(out)
    for t in ("vertices", "indices", "parts", "bones", "materials", "meshes", "shape_vertices", "warnings"):
        c.execute(f"delete from {t}")
    ncol = len(c.execute("pragma table_info(vertices)").fetchall())
    for mi, mat in enumerate((core_mat, ring_mat)):
        c.execute("insert into materials(material_id,name) values(?,?)", (mi, mat))
        c.execute("insert into meshes(mesh,model,material_id,name,type) values(?,?,?,?,?)", (mi, 0, mi, f"Group {mi}", "Standard"))
        for bi, bn in enumerate(BONE_NAMES):
            c.execute("insert into bones(mesh,bone_id,name) values(?,?,?)", (mi, bi, bn))

    def write(mesh, part, data, back=False):
        Pn, N, TAN, UV, T, tris = data
        c.execute("insert into parts(mesh,part,name,attributes) values(?,?,?,?)", (mesh, part, f"Part {part}", ""))
        G, GN, GT = to_game(Pn), to_game(N), to_game(TAN)
        if back:
            GN = -GN; tris = [(a, c2, b) for a, b, c2 in tris]
        GB = np.cross(GN, GT)
        for vi in range(len(G)):
            ws = weights(float(T[vi]))
            row = [mesh, part, vi, *G[vi], *GN[vi], *GB[vi], *GT[vi], 1, 1, 1, 1, 0, 0, 0, 1,
                   UV[vi][0], UV[vi][1] + 1, UV[vi][0], UV[vi][1] + 1, 0, 1]
            for k in range(8):
                row += [ws[k][0], ws[k][1]] if k < len(ws) else [0, 0.0]
            row += [0, 0]
            assert len(row) == ncol
            c.execute(f"insert into vertices values({','.join('?' * ncol)})", [float(x) if isinstance(x, (np.floating, float)) else int(x) for x in row])
        for ii, v in enumerate(i for t in tris for i in t):
            c.execute("insert into indices(mesh,part,index_id,vertex_id) values(?,?,?,?)", (mesh, part, ii, int(v)))
        return len(G), len(tris)
    stats = [write(0, 0, merge([core]))]
    fur = merge(rings)
    stats += [write(1, 0, fur), write(1, 1, fur, back=True)]   # second copy faces inward, so fur shows from behind (as Furrine does)
    c.commit(); c.close()
    print(shape, os.environ.get("TAIL_STYLE", "sleek"), "verts/tris:", stats)


if __name__ == "__main__":
    main(*sys.argv[1:6])
