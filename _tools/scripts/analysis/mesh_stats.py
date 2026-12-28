import bpy, bmesh, math
from mathutils import Vector
from collections import Counter, defaultdict
A = r"E:/custom14mods/Cat Ears Flux/_work/toshio/an/"
OUT = A
files = {"toshio": r"E:/custom14mods/_downloads/fbx/toshio_lala.fbx", "vanilla": A + "vanilla_c1101e5035_met.fbx"}
for tag, f in files.items():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=f)
    bpy.context.view_layer.update()
    print("=====", tag)
    for o in bpy.data.objects:
        if o.type != "MESH" or not o.data.vertices:
            continue
        me = o.data
        bm = bmesh.new(); bm.from_mesh(me)
        # loose parts
        bm.verts.ensure_lookup_table()
        seen = set(); parts = []
        for v in bm.verts:
            if v.index in seen: continue
            stack = [v]; comp = []
            seen.add(v.index)
            while stack:
                x = stack.pop(); comp.append(x)
                for e in x.link_edges:
                    y = e.other_vert(x)
                    if y.index not in seen:
                        seen.add(y.index); stack.append(y)
            parts.append(len(comp))
        tris = sum(len(p.vertices) - 2 for p in me.polygons)
        boundary = sum(1 for e in bm.edges if e.is_boundary)
        ps = [o.matrix_world @ v.co for v in me.vertices]
        mn = [round(min(p[i] for p in ps), 3) for i in range(3)]; mx = [round(max(p[i] for p in ps), 3) for i in range(3)]
        uvl = me.uv_layers
        uvinfo = []
        for l in uvl:
            us = [d.uv for d in l.data]
            uvinfo.append((l.name, round(min(u.x for u in us), 3), round(max(u.x for u in us), 3), round(min(u.y for u in us), 3), round(max(u.y for u in us), 3)))
        cols = [a.name for a in me.color_attributes]
        # weights
        wsum = defaultdict(float); infl = Counter()
        for v in me.vertices:
            gs = [g for g in v.groups if g.weight > 0.001]
            infl[len(gs)] += 1
            for g in gs:
                wsum[o.vertex_groups[g.group].name] += g.weight
        print(f"MESH {o.name} verts={len(me.vertices)} tris={tris} loose_parts={len(parts)} part_sizes(top)={sorted(parts, reverse=True)[:8]} boundary_edges={boundary}")
        print("   bounds", mn, mx, "uv", uvinfo, "colors", cols)
        print("   weights", {k: round(v, 1) for k, v in sorted(wsum.items(), key=lambda kv: -kv[1])}, "influences/vertex", dict(infl))
        # vertex color stats
        for ca in me.color_attributes:
            vals = [tuple(round(c, 2) for c in d.color) for d in ca.data]
            print("   color", ca.name, ca.domain, Counter(vals).most_common(4))
        # sample along tail axis: vertex count per z band
        bm.free()
