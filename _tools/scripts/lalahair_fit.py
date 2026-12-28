import os, sqlite3, json, numpy as np
import build_kitty_ears_native as b, midhair as mh, hkskel
H = os.path.join(b.W, "lalahairs"); MIDL = {"c1101": "c0101", "c1201": "c0201"}
L = json.load(open(os.path.join(H, "list.json")))
kao = {r: hkskel.load(os.path.join(b.SKL, r + "b.xml"))[0]["j_kao"][1][:3, 3] for r in ("c0101", "c0201", "c1101", "c1201")}
print({k: v.round(4).tolist() for k, v in kao.items()})
def cloud(p):
    c = sqlite3.connect(p); v = np.array(c.execute("select position_x,position_y,position_z from vertices").fetchall()); c.close(); return v
for race in MIDL:
    R = []; n = 0
    for r, h in L["shared"]:
        if r != race: continue
        m = os.path.join(mh.WM, f"{MIDL[r]}h{h}.db")
        if not os.path.exists(m): continue
        q = os.path.join(H, f"{r}h{h}.db")
        if not os.path.exists(q):
            if n >= 30: continue
            b.ct("/unwrap", os.path.join(H, f"{r}h{h}_hir.mdl"), q, f"chara/human/{r}/obj/hair/h{h}/model/{r}h{h}_hir.mdl")
        n += 1
        A = cloud(q) - kao[r]; B = cloud(m) - kao[MIDL[r]]
        ta = A[A[:, 1] > np.percentile(A[:, 1], 99) - 0.08 * 1.0]; tb = B[B[:, 1] > np.percentile(B[:, 1], 99) - 0.08]
        fa, ba, fb, bb = np.percentile(ta[:, 2], 98), np.percentile(ta[:, 2], 2), np.percentile(tb[:, 2], 98), np.percentile(tb[:, 2], 2)
        sz = (fa - ba) / (fb - bb); dz = fa - sz * fb
        R.append([np.percentile(np.abs(ta[:, 0]), 95) / np.percentile(np.abs(tb[:, 0]), 95), np.percentile(A[:, 1], 99) / np.percentile(B[:, 1], 99), sz, dz, np.percentile(A[:, 1], 99), np.percentile(B[:, 1], 99)])
    R = np.array(R); print(race, len(R), "[sx, sy(top/kao), sz, dz, lalaTop, midTop] median", np.round(np.median(R, 0), 4), "iqr", np.round(np.percentile(R, 75, 0) - np.percentile(R, 25, 0), 4))
