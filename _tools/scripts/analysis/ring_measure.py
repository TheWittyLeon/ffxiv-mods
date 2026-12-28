"""Measure Furrine's fur rings: per loose piece, position along the tail, inner/outer radius, length, UV rows.
Usage: blender -b --factory-startup -P ring_measure.py -- <fbx>"""
import bpy, bmesh, sys, json, os
from mathutils import Vector
f = sys.argv[sys.argv.index("--") + 1]
HERE = r"E:/custom14mods/_tools/scripts/tail/"
P = json.load(open(HERE + "tail_params.json"))
S = Vector(P["start"]); D = Vector(P["dir"]).normalized()
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=f)
for o in bpy.data.objects:
    if o.type != "MESH" or not o.data.vertices or o.name.endswith("1.4"):
        continue
    mw = o.matrix_world
    bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table()
    uvl = bm.loops.layers.uv.active
    seen = set(); comps = []
    for v in bm.verts:
        if v.index in seen: continue
        st = [v]; c = []; seen.add(v.index)
        while st:
            x = st.pop(); c.append(x)
            for e in x.link_edges:
                y = e.other_vert(x)
                if y.index not in seen: seen.add(y.index); st.append(y)
        comps.append(c)
    print("=====", o.name, "pieces", len(comps))
    rows = []
    for c in comps:
        pts = [mw @ v.co for v in c]
        s = [(p - S).dot(D) for p in pts]
        r = [((p - S) - D * ((p - S).dot(D))).length for p in pts]
        us = [l[uvl].uv for v in c for l in v.link_loops]
        # inner (root) = verts with smallest s, outer = largest s
        order = sorted(range(len(c)), key=lambda i: s[i])
        k = max(1, len(c) // 4)
        rin = sum(r[i] for i in order[:k]) / k; rout = sum(r[i] for i in order[-k:]) / k
        rows.append((min(s), max(s), rin, rout, min(u.y for u in us), max(u.y for u in us), min(u.x for u in us), max(u.x for u in us), len(c)))
    rows.sort()
    for a in rows:
        print("PIECE s %.3f-%.3f  len %.3f  r_root %.4f r_edge %.4f  flare %.2f  uv_v %.3f-%.3f uv_u %.2f-%.2f  verts %d" %
              (a[0], a[1], a[1] - a[0], a[2], a[3], a[3] / max(a[2], 1e-4), a[4], a[5], a[6], a[7], a[8]))
