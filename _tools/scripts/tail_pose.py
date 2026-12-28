"""Bake a resting curve into a ported tail .mdl by rotating the tail bones (linear blend skinning).

The skeleton's tail bones keep their default (straight) rest pose; only the mesh is bent, so physics
still sways it but the idle shape hangs/curls instead of sticking straight back.

Usage: python tail_pose.py <in.mdl> <out.mdl> <race c1101|c1201> a,b,c,d,e   (degrees, + = droop down)
"""
import math, os, sys

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from mdl_xform import Mdl  # noqa: E402
from hkskel import load as load_hk  # noqa: E402

IVCS_XML = r"E:\custom14mods\Furrine Tail Flux\_work\skel\ivcs_{race}.xml"
CHAIN = ["n_sippo_a", "n_sippo_b", "n_sippo_c", "n_sippo_d", "n_sippo_e"]


def rot_x(deg):
    t = math.radians(-deg)  # game space: Y up, tail toward -Z; negative X rotation lowers the tail
    c, s = math.cos(t), math.sin(t)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def skin_matrices(race, angles):
    hk, _ = load_hk(IVCS_XML.format(race=race))
    heads = {n: hk[n][1][:3, 3] for n in CHAIN}
    mats = {"j_kosi": (np.eye(3), np.zeros(3))}
    R = np.eye(3)
    prev = None
    for n, ang in zip(CHAIN, angles):
        h = heads[n]
        if prev is None:
            ph = h
        else:
            Rp, tp = mats[prev]
            ph = Rp @ h + tp
        R = R @ rot_x(ang) if prev is not None else rot_x(ang)
        mats[n] = (R, ph - R @ h)
        prev = n
    return mats


def apply(in_mdl, out_mdl, race, angles):
    m = Mdl(in_mdl)
    names = m.strings()
    mats = skin_matrices(race, angles)
    for mi, mesh in enumerate(m.meshes):
        pe, ne = m._elem(mi, 0), m._elem(mi, 3)
        we, ie = m._elem(mi, 1), m._elem(mi, 2)
        for vi in range(mesh["vc"]):
            ai = m._vaddr(mi, ie[0], vi) + ie[1]
            aw = m._vaddr(mi, we[0], vi) + we[1]
            idx, w = m.data[ai:ai + 4], [x / 255 for x in m.data[aw:aw + 4]]
            ap = m._vaddr(mi, pe[0], vi) + pe[1]
            p = np.array(m._read3(pe[2], ap))
            np_, nn = np.zeros(3), np.zeros(3)
            an = m._vaddr(mi, ne[0], vi) + ne[1] if ne else None
            n = np.array(m._read3(ne[2], an)) if ne else None
            tot = sum(w) or 1
            for k in range(4):
                if w[k] == 0:
                    continue
                R, t = mats.get(names[idx[k]], (np.eye(3), np.zeros(3)))
                np_ += (w[k] / tot) * (R @ p + t)
                if n is not None:
                    nn += (w[k] / tot) * (R @ n)
            m._write3(pe[2], ap, np_.tolist())
            if n is not None:
                ln = np.linalg.norm(nn) or 1
                m._write3(ne[2], an, (nn / ln).tolist())
    m.save(out_mdl)
    ps = [q for mesh in m.positions() for q in mesh]
    return min(q[1] for q in ps), min(q[2] for q in ps)


if __name__ == "__main__":
    lo, back = apply(sys.argv[1], sys.argv[2], sys.argv[3], [float(x) for x in sys.argv[4].split(",")])
    print(f"lowest point y={lo:.3f}  furthest back z={back:.3f}")
