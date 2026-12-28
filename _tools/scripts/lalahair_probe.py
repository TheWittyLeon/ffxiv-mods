import os, sqlite3, subprocess, json, numpy as np
import build_kitty_ears_native as b, midhair as mh
H = os.path.join(b.W, "lalahairs"); os.makedirs(H, exist_ok=True)
MIDL = {"c1101": "c0101", "c1201": "c0201"}
found = []
for race in MIDL:
    for h in range(1, 260):
        out = os.path.join(H, f"{race}h{h:04d}_hir.mdl")
        if not os.path.exists(out):
            subprocess.run([os.path.join(b.CT_DIR, "ConsoleTools.exe"), "/extract", f"chara/human/{race}/obj/hair/h{h:04d}/model/{race}h{h:04d}_hir.mdl", out], cwd=b.CT_DIR, capture_output=True)
        if os.path.exists(out) and os.path.getsize(out):
            mats = [x[0] for x in b.mesh_mats(out)]
            found.append((race, f"{h:04d}", mats))
shared = [(r, h) for r, h, m in found if any(f"{MIDL[r]}h{h}" in x for x in m)]
print("lala hairs", len(found), "shared with midlander", len(shared), "sample mats", found[20][2], found[-1][2])
json.dump({"found": [(r, h) for r, h, _ in found], "shared": shared}, open(os.path.join(H, "list.json"), "w"))
