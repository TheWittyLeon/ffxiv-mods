"""Per-mesh stats for outfit FBX exports: verts, tris, material, bounds, bones, shape keys,
and how much of the mesh hugs the reference body (distance to body surface).
Usage: blender -b --factory-startup -P outfit_stats.py -- <body.fbx> <outfit.fbx> [...]"""
import bpy, sys
from mathutils.bvhtree import BVHTree
from collections import defaultdict
args = sys.argv[sys.argv.index("--") + 1:]
body_f, outs = args[0], args[1:]

def load(f):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=f)
    bpy.context.view_layer.update()
    return [o for o in bpy.data.objects if o not in before and o.type == "MESH" and o.data.vertices]

def world_bvh(objs):
    verts, polys = [], []
    for o in objs:
        base = len(verts)
        verts += [o.matrix_world @ v.co for v in o.data.vertices]
        polys += [[base + i for i in p.vertices] for p in o.data.polygons]
    return BVHTree.FromPolygons(verts, polys)

bpy.ops.wm.read_factory_settings(use_empty=True)
body = load(body_f)
bb = [o.matrix_world @ v.co for o in body for v in o.data.vertices]
print(f"BODY {body_f.split('/')[-1]} parts={len(body)} z {min(p.z for p in bb):.3f}-{max(p.z for p in bb):.3f}")
bvh = world_bvh(body)
for f in outs:
    ms = load(f)
    print("=====", f.split("/")[-1].split("\\")[-1])
    for o in ms:
        me = o.data
        ps = [o.matrix_world @ v.co for v in me.vertices]
        d = []
        for p in ps:
            hit = bvh.find_nearest(p)
            d.append(hit[3] if hit[0] is not None else 9)
        d.sort()
        near = sum(1 for x in d if x < 0.004) / len(d)
        bones = defaultdict(float)
        for v in me.vertices:
            for g in v.groups:
                bones[o.vertex_groups[g.group].name] += g.weight
        top = sorted(bones.items(), key=lambda kv: -kv[1])[:6]
        mat = me.materials[0].name if me.materials else "-"
        keys = [k.name for k in me.shape_keys.key_blocks[1:]] if me.shape_keys else []
        tris = sum(len(p.vertices) - 2 for p in me.polygons)
        print(f"MESH {o.name} mat={mat} verts={len(me.vertices)} tris={tris} z {min(p.z for p in ps):.3f}-{max(p.z for p in ps):.3f} "
              f"median_dist_to_body={d[len(d)//2]*1000:.1f}mm on_body(<4mm)={near:.0%} bones={len(bones)} shapekeys={keys}")
        print("     top bones", [(k, round(v)) for k, v in top])
