"""Midlander hair refitted to a Miqo'te head: same style, no ear cutouts."""
import os, shutil, sqlite3, sys
import numpy as np
import build_kitty_ears_native as b

MID = {"c0701": "c0101", "c0801": "c0201", "c1101": "c0101", "c1201": "c0201"}
WM = os.path.join(b.W, "mid")
OUTM = os.path.join(b.OUT, "midhair")
FIT = {"c0701": ((1.015, 1.0085, 1.004), 0.0062), "c0801": ((0.955, 0.951, 0.935), 0.0115),
       "c1101": ((1.0565, 1.1033, 1.0241), 0.016), "c1201": ((1.0954, 1.0827, 1.0851), 0.0117)}
KAO = {"c0101": np.array([0, 1.614, 0.044]), "c0701": np.array([0, 1.614, 0.044]), "c0201": np.array([0, 1.4943, 0.0395]), "c0801": np.array([0, 1.4336, 0.035]),
       "c1101": np.array([0, 0.7661, 0.0065]), "c1201": np.array([0, 0.7661, 0.0065])}


def main_cloud(c, drop_top):
    rows = []
    for m, p, _, a in c.execute("select * from parts").fetchall():
        if drop_top and "atr_top" in (a or ""):
            continue
        rows += c.execute("select position_x,position_y,position_z from vertices where mesh=? and part=?", (m, p)).fetchall()
    return np.array(rows)


def build(race, hid):
    mid = MID[race]
    gm = f"chara/human/{mid}/obj/hair/h{hid}/model/{mid}h{hid}_hir.mdl"
    game = f"chara/human/{race}/obj/hair/h{hid}/model/{race}h{hid}_hir.mdl"
    src = os.path.join(WM, f"{mid}h{hid}_hir.mdl"); mdb = os.path.join(WM, f"{mid}h{hid}.db")
    os.makedirs(WM, exist_ok=True); os.makedirs(OUTM, exist_ok=True)
    if not os.path.exists(src):
        b.ct("/extract", gm, src)
    if not os.path.exists(src) or os.path.getsize(src) == 0:
        return "no midlander model"
    if not os.path.exists(mdb):
        b.ct("/unwrap", src, mdb, gm)
    db = os.path.join(OUTM, f"{race}h{hid}.db"); shutil.copyfile(mdb, db)
    c = sqlite3.connect(db)
    # one head-to-head transform per gender, measured over all shared hairstyles (scale about the head bone + small forward shift)
    s = np.array(FIT[race][0]); ka, kb = KAO[race], KAO[mid]
    t = ka - kb * s + np.array([0, 0, FIT[race][1]])
    c.execute("update vertices set position_x=position_x*?, position_y=position_y*?+?, position_z=position_z*?+?", (s[0], s[1], t[1], s[2], t[2]))
    cols = [r[1] for r in c.execute("pragma table_info(shape_vertices)")]
    if "position_x" in cols:
        c.execute("update shape_vertices set position_x=position_x*?, position_y=position_y*?+?, position_z=position_z*?+?", (s[0], s[1], t[1], s[2], t[2]))
    m = snap(c, race, hid) if race in SNAP else 1.0
    b.full_mat_names(c); exp = b.expected(c); b.mats_per_mesh(c); c.commit(); c.close()
    out = os.path.join(OUTM, f"{race}h{hid}_hir.mdl")
    b.ct("/wrap", db, out, game, "/mats"); b.verify(out, exp); os.remove(db)
    return [round(float(x), 4) for x in list(s) + list(t) + [m]]




SNAP = {"c1101", "c1201"}


def snap(c, race, hid):
    """Pull the (already roughly fitted) Midlander mesh onto the race's own version of the style.
    Vertices that exist in both (same UV, nearby position) take the race's exact position; the rest, i.e. the
    geometry that fills the ear cutouts, get the offset of their nearest matched neighbours."""
    H = os.path.join(b.W, "lalahairs"); qdb = os.path.join(H, f"{race}h{hid}.db")
    if not os.path.exists(qdb):
        b.ct("/unwrap", os.path.join(H, f"{race}h{hid}_hir.mdl"), qdb, f"chara/human/{race}/obj/hair/h{hid}/model/{race}h{hid}_hir.mdl")
    q = sqlite3.connect(qdb)
    T = np.array(q.execute("select position_x,position_y,position_z,uv_1_u,uv_1_v from vertices").fetchall()); q.close()
    K = 0.25                                             # 1 uv unit counts like 25 cm
    TT = np.hstack([T[:, :3], T[:, 3:] * K])

    def nearest(Q, X, k=1):
        out_d = np.empty((len(Q), k)); out_i = np.empty((len(Q), k), int)
        for a in range(0, len(Q), 512):
            d = np.linalg.norm(Q[a:a + 512, None, :] - X[None, :, :], axis=2)
            i = np.argsort(d, axis=1)[:, :k]
            out_i[a:a + 512] = i; out_d[a:a + 512] = np.take_along_axis(d, i, 1)
        return out_d, out_i

    def offsets(P, UV):
        # same vertex = (almost) identical UV; among those take the nearest in space
        ok = np.zeros(len(P), bool); off = np.zeros_like(P)
        for a0 in range(0, len(P), 512):
            du = np.linalg.norm(UV[a0:a0 + 512, None, :] - T[None, :, 3:], axis=2)
            dp = np.linalg.norm(P[a0:a0 + 512, None, :] - T[None, :, :3], axis=2)
            dp[du > 0.004] = 9.0
            i = dp.argmin(1); d = dp[np.arange(len(i)), i]
            good = d < 0.05
            ok[a0:a0 + 512] = good; off[a0:a0 + 512][good] = T[i[good], :3] - P[a0:a0 + 512][good]
        # drop matches whose offset disagrees with their neighbours (a wrong card with the same UV)
        for _ in range(2):
            if ok.sum() < 12:
                break
            idx = np.where(ok)[0]
            dd, ii = nearest(P[idx], P[idx], 9)
            med = np.median(off[idx][ii[:, 1:]], axis=1)
            bad = np.linalg.norm(off[idx] - med, axis=1) > 0.012
            ok[idx[bad]] = False
        off[~ok] = 0
        if ok.any() and (~ok).any():
            k = min(8, int(ok.sum()))
            dd, ii = nearest(P[~ok], P[ok], k)
            w = 1.0 / (dd + 1e-4) ** 2; w /= w.sum(1, keepdims=True)
            off[~ok] = (off[ok][ii] * w[..., None]).sum(1)
        return off, ok
    rows = c.execute("select rowid,position_x,position_y,position_z,uv_1_u,uv_1_v,mesh,part,vertex_id from vertices").fetchall()
    A = np.array([r[1:6] for r in rows]); off, ok = offsets(A[:, :3], A[:, 3:])
    new = A[:, :3] + off
    c.executemany("update vertices set position_x=?,position_y=?,position_z=? where rowid=?", [(*map(float, new[i]), rows[i][0]) for i in range(len(rows))])
    key = {(r[6], r[7], r[8]): off[i] for i, r in enumerate(rows)}
    sv = c.execute("select rowid,mesh,part,vertex_id,position_x,position_y,position_z from shape_vertices").fetchall()
    c.executemany("update shape_vertices set position_x=?,position_y=?,position_z=? where rowid=?",
                  [(*map(float, np.array(r[4:7]) + key.get((r[1], r[2], r[3]), 0)), r[0]) for r in sv])
    return float(ok.mean())


def all_shared():
    """(race, hid) whose Miqo'te model uses the Midlander's materials, i.e. the same style exists for Midlanders"""
    res = []
    for race, hid in b.all_hairs():
        mats = [x[0] for x in b.mesh_mats(os.path.join(b.W, "hairs", f"{race}h{hid}_hir.mdl"))]
        if any(f"{MID[race]}h{hid}" in m for m in mats):
            res.append((race, hid))
    return res


def lala_shared():
    import json
    return [tuple(x) for x in json.load(open(os.path.join(b.W, "lalahairs", "list.json")))["shared"]]


def batch(items=None, name="report.json"):
    import json
    rep = []
    for race, hid in (items or all_shared()):
        out = os.path.join(OUTM, f"{race}h{hid}_hir.mdl")
        try:
            r = "done" if os.path.exists(out) and os.path.getsize(out) else build(race, hid)
        except Exception as e:
            r = "FAILED " + str(e)[-160:].replace("\n", " ")
        rep.append([race, hid, r]); print(race, hid, r, flush=True)
    json.dump(rep, open(os.path.join(OUTM, name), "w"))


if __name__ == "__main__":
    batch() if sys.argv[1] == "all" else batch(lala_shared(), "report_lala.json") if sys.argv[1] == "lala" else print(build(sys.argv[1], sys.argv[2]))
