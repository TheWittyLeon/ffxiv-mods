"""Read a NotAssetCc XML (hkaSkeleton) and print/return world-space bone transforms.

Usage: python hkskel.py <skeleton.xml> [bone substrings...]
"""
import json, re, sys

import numpy as np


def quat_to_mat(x, y, z, w):
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])


def load(path):
    x = open(path, encoding="utf-8", errors="replace").read()
    s = x[x.find('class="hkaSkeleton"'):]
    parents = [int(v) for v in re.search(r'name="parentIndices"[^>]*>(.*?)</hkparam>', s, re.S).group(1).split()]
    bones_block = re.search(r'name="bones"[^>]*>(.*?)</hkparam>\s*<hkparam name="referencePose"', s, re.S).group(1)
    names = re.findall(r'<hkparam name="name">([^<]+)</hkparam>', bones_block)
    pose = re.search(r'name="referencePose"[^>]*>(.*?)</hkparam>', s, re.S).group(1)
    nums = [float(v) for v in re.findall(r'-?\d+\.?\d*(?:e-?\d+)?', pose)]
    world = []
    for i, p in enumerate(parents):
        t, q, sc = nums[i * 10:i * 10 + 3], nums[i * 10 + 3:i * 10 + 7], nums[i * 10 + 7:i * 10 + 10]
        m = np.eye(4)
        m[:3, :3] = quat_to_mat(*q) * np.array(sc)
        m[:3, 3] = t
        world.append(m if p < 0 else world[p] @ m)
    return {n: (parents[i], world[i]) for i, n in enumerate(names)}, names


if __name__ == "__main__":
    bones, names = load(sys.argv[1])
    keys = sys.argv[2:] or names
    out = {}
    for n in names:
        if any(k in n for k in keys):
            p, m = bones[n]
            out[n] = {"parent": names[p] if p >= 0 else None, "matrix": m.tolist()}
            print(n, "parent", names[p] if p >= 0 else None, "pos", np.round(m[:3, 3], 4).tolist())
    if "--json" in sys.argv:
        pass
    json.dump(out, open(sys.argv[1] + ".bones.json", "w"), indent=1)
