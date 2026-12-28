"""Fit Miqo'te tail .mdl files onto the IVCS FluxHD2 (Lalafell) tail chain and retarget materials.

Writes, for each sex/shape:
  ivcs  : weights kept on n_sippo_* (needs the IVCS Flux skeleton, which has tail bones)
Usage: python port_tail_flux.py <src_mod_dir> <out_dir>
"""
import json, os, sys

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from mdl_xform import Mdl  # noqa: E402
from hkskel import load as load_hk  # noqa: E402

TT_SKEL = r"E:\custom14mods\_tools\TexTools\Skeletons"
IVCS_XML = r"E:\custom14mods\Furrine Tail Flux\_work\skel\ivcs_{race}.xml"


def tt_world(race):
    bones = {}
    for line in open(os.path.join(TT_SKEL, f"{race}b0001.skel"), encoding="utf-8"):
        line = line.strip()
        if line:
            b = json.loads(line)
            bones[b["BoneNumber"]] = b
    world = {}

    def w(n):
        if n in world:
            return world[n]
        b = bones[n]
        local = np.array(b["PoseMatrix"]).reshape(4, 4)  # row-vector convention
        m = local if b["BoneParent"] < 0 else local @ w(b["BoneParent"])
        world[n] = m
        return m
    return {b["BoneName"]: w(n)[3, :3] for n, b in bones.items()}


def fit(src_a, src_b, dst_a, dst_b):
    """Similarity transform mapping segment src_a->src_b onto dst_a->dst_b (game space)."""
    u, v = src_b - src_a, dst_b - dst_a
    s = np.linalg.norm(v) / np.linalg.norm(u)
    u, v = u / np.linalg.norm(u), v / np.linalg.norm(v)
    axis = np.cross(u, v)
    sin, cos = np.linalg.norm(axis), float(np.dot(u, v))
    if sin < 1e-9:
        R = np.eye(3)
    else:
        k = axis / sin
        K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
        R = np.eye(3) + sin * K + (1 - cos) * K @ K
    M = np.eye(4)
    M[:3, :3] = s * R
    M[:3, 3] = dst_a - s * R @ src_a
    return M, R, s


def main(src, out):
    plan = [("male tail 3", "c0701", "c1101"), ("female tail 3", "c0801", "c1201")]
    report = []
    for folder, miqo, lala in plan:
        mw = tt_world(miqo)
        hk, _ = load_hk(IVCS_XML.format(race=lala))
        la, lb = hk["n_sippo_a"][1][:3, 3], hk["n_sippo_b"][1][:3, 3]
        M, R, s = fit(mw["n_sippo_a"], mw["n_sippo_b"], la, lb)
        tail_id = "t0003"
        for shape in sorted(os.listdir(os.path.join(src, folder))):
            mdl_path = os.path.join(src, folder, shape, "chara", "human", miqo, "obj", "tail", tail_id, "model", f"{miqo}{tail_id}_til.mdl")
            m = Mdl(mdl_path)
            m.transform(M.tolist(), R.tolist())
            for suf_old, suf_new in (("b", "a"), ("c", "b")):
                m.replace_string(f"/mt_{miqo}{tail_id}_{suf_old}.mtrl", f"/mt_{lala}a0053_{suf_new}.mtrl")
            dest = os.path.join(out, folder.split()[0], shape, f"{lala}a0053_ear.mdl")
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            m.save(dest)
            assert m.strings()[0] == "j_kosi"
            m.rigid(0)
            rdest = os.path.join(out, folder.split()[0] + "_rigid", shape, f"{lala}a0053_ear.mdl")
            os.makedirs(os.path.dirname(rdest), exist_ok=True)
            m.save(rdest)
            ps = [p for mesh in m.positions() for p in mesh]
            report.append((folder, shape, round(s, 4), [round(min(p[i] for p in ps), 3) for i in range(3)],
                           [round(max(p[i] for p in ps), 3) for i in range(3)], m.strings()))
    for r in report:
        print(r)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
