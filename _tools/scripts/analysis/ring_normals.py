"""Check how a ring-fur tail shades: angle between each vertex normal and (a) the radial direction, (b) the face normal.
Also prints each ring's radius profile row by row.
Usage: blender -b --factory-startup -P ring_normals.py -- <fbx>"""
import bpy, bmesh, sys, json, math
from mathutils import Vector
f = sys.argv[sys.argv.index("--") + 1]
P = json.load(open(r"E:/custom14mods/_tools/scripts/tail/tail_params.json"))
S = Vector(P["start"]); D = Vector(P["dir"]).normalized()
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=f)
for o in bpy.data.objects:
    if o.type != "MESH" or not o.data.vertices: continue
    me = o.data; mw = o.matrix_world; nm = mw.to_3x3()
    print("=====", o.name, "verts", len(me.vertices), "polys", len(me.polygons), "custom normals", me.has_custom_normals)
    rad_ang = []; face_ang = []; fwd = []
    for poly in me.polygons:
        fn = (nm @ poly.normal).normalized()
        for li in poly.loop_indices:
            l = me.loops[li]; n = (nm @ me.corner_normals[li].vector).normalized()
            p = mw @ me.vertices[l.vertex_index].co
            rel = p - S; radial = (rel - D * rel.dot(D))
            if radial.length < 1e-5: continue
            radial.normalize()
            rad_ang.append(math.degrees(math.acos(max(-1, min(1, n.dot(radial))))))
            face_ang.append(math.degrees(math.acos(max(-1, min(1, n.dot(fn))))))
            fwd.append(n.dot(D))
    import statistics as st
    print("  normal vs radial: mean %.1f deg  median %.1f  max %.1f" % (st.mean(rad_ang), st.median(rad_ang), max(rad_ang)))
    print("  normal vs face  : mean %.1f deg  median %.1f  max %.1f" % (st.mean(face_ang), st.median(face_ang), max(face_ang)))
    print("  normal . tail direction: mean %.2f" % st.mean(fwd))
    # profile of two mid rings
    bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
    seen = set(); comps = []
    for v in bm.verts:
        if v.index in seen: continue
        st_ = [v]; c = []; seen.add(v.index)
        while st_:
            x = st_.pop(); c.append(x)
            for e in x.link_edges:
                y = e.other_vert(x)
                if y.index not in seen: seen.add(y.index); st_.append(y)
        comps.append(c)
    uvl = bm.loops.layers.uv.active
    for c in comps[:40]:
        rows = {}
        for v in c:
            p = mw @ v.co; rel = p - S; s = rel.dot(D); r = (rel - D * s).length
            vv = round(v.link_loops[0][uvl].uv.y, 2)
            rows.setdefault(vv, []).append((s, r))
        if len(c) > 100: continue
        print("  ring", len(c), "verts:", "  ".join("v%.2f s%.3f r%.3f(n%d)" % (k, sum(a for a, _ in x) / len(x), sum(b for _, b in x) / len(x), len(x)) for k, x in sorted(rows.items())))
