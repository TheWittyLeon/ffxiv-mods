"""Prototype: refit Midlander gear to Lalafell by posing the gear's skeleton onto Lalafell bone positions.
Renders original-on-Midlander next to refit-on-Lalafell and reports how much of the gear ends up inside the body.
Usage: blender -b --factory-startup -P refit_preview.py -- <out.png> <mid_body.fbx,...> <lala_body.fbx,...> <gear.fbx,...>"""
import bpy, sys, math
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
a = sys.argv[sys.argv.index("--") + 1:]
OUT = a[0]; MID = a[1].split(","); LALA = a[2].split(","); GEAR = a[3].split(",")

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def load(files):
    before = set(bpy.data.objects)
    for f in files:
        bpy.ops.import_scene.fbx(filepath=f)
    bpy.context.view_layer.update()
    new = [o for o in bpy.data.objects if o not in before]
    return [o for o in new if o.type == "MESH" and o.data.vertices], [o for o in new if o.type == "ARMATURE"]

mid_m, mid_a = load(MID)
lala_m, lala_a = load(LALA)
gear_m, gear_a = load(GEAR)
gear2_m, gear2_a = load(GEAR)          # second copy to refit

# Lalafell rest matrices (armature space -> world), merged across all lala armatures
lala_rest = {}
for arm in lala_a:
    for b in arm.data.bones:
        lala_rest.setdefault(b.name, arm.matrix_world @ b.matrix_local)
mid_rest = {}
for arm in mid_a + gear_a:
    for b in arm.data.bones:
        mid_rest.setdefault(b.name, arm.matrix_world @ b.matrix_local)

missing = set()
SCALE = (lala_rest["j_kubi"].translation.z - lala_rest["j_kosi"].translation.z) / (mid_rest["j_kubi"].translation.z - mid_rest["j_kosi"].translation.z)
print("REFIT torso scale lala/mid:", round(SCALE, 3))
for arm in gear2_a:
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    inv = arm.matrix_world.inverted()
    def walk(pb):
        if pb.name in lala_rest:
            pb.matrix = inv @ lala_rest[pb.name]
        else:
            missing.add(pb.name)
            if pb.parent is not None and pb.name in mid_rest and pb.parent.name in mid_rest:
                # keep the Midlander offset from the parent, scaled to Lalafell size
                rel = mid_rest[pb.parent.name].inverted() @ mid_rest[pb.name]
                rel.translation *= SCALE
                pb.matrix = pb.parent.matrix @ rel
        bpy.context.view_layer.update()
        for c in pb.children:
            walk(c)
    for pb in arm.pose.bones:
        if pb.parent is None:
            walk(pb)
    bpy.ops.object.mode_set(mode="OBJECT")
print("REFIT bones without a Lalafell match:", sorted(missing))

# Penetration check against the Lalafell body
dg = bpy.context.evaluated_depsgraph_get()
def bvh_of(objs):
    V, P = [], []
    for o in objs:
        e = o.evaluated_get(dg); me = e.to_mesh(); b = len(V)
        V += [o.matrix_world @ v.co for v in me.vertices]; P += [[b + i for i in p.vertices] for p in me.polygons]
        e.to_mesh_clear()
    return BVHTree.FromPolygons(V, P)
body_bvh = bvh_of(lala_m)
inside = tot = 0
for o in gear2_m:
    e = o.evaluated_get(dg); me = e.to_mesh()
    for v in me.vertices:
        p = o.matrix_world @ v.co
        loc, nrm, i, d = body_bvh.find_nearest(p)
        if loc is not None and d < 0.05:
            tot += 1
            if (p - loc).dot(nrm) < -0.001: inside += 1
    e.to_mesh_clear()
print(f"REFIT gear verts within 5cm of body: {tot}, of which inside the body: {inside} ({inside/max(tot,1):.0%})")

# layout: midlander set at x=-0.5, lalafell set at x=+0.5
def roots(objs):
    r = set()
    for o in objs:
        while o.parent is not None: o = o.parent
        r.add(o)
    return r
for o in roots(mid_m + mid_a + gear_m + gear_a): o.location.x -= 0.8
for o in roots(lala_m + lala_a + gear2_m + gear2_a): o.location.x += 0.75
for arm in mid_a + lala_a + gear_a + gear2_a: arm.hide_render = True

def mat(name, col):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = 0.7
    return m
skin = mat("skin", (0.80, 0.62, 0.52)); cloth = mat("cloth", (0.22, 0.30, 0.45))
for o in mid_m + lala_m:
    o.data.materials.clear(); o.data.materials.append(skin)
for o in gear_m + gear2_m:
    o.data.materials.clear(); o.data.materials.append(cloth)

for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
    try: sc.render.engine = eng; break
    except TypeError: pass
sc.view_settings.view_transform = "Standard"
sc.render.resolution_x, sc.render.resolution_y = 1200, 900
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (0.6, 0.62, 0.66, 1); bg.inputs[1].default_value = 0.6
for nm, rot, e in [("key", (55, 0, 30), 3.5), ("fill", (70, 0, -140), 1.5)]:
    l = bpy.data.objects.new(nm, bpy.data.lights.new(nm, "SUN")); sc.collection.objects.link(l)
    l.rotation_euler = [math.radians(x) for x in rot]; l.data.energy = e
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = "ORTHO"; cam.data.ortho_scale = 3.3
zc = 0.85
cam.location = (0.25 * 0, -5, zc); cam.rotation_euler = (math.radians(90), 0, math.radians(0) + math.radians(-8) * 0)
d = Vector((0.12, -1, 0.05)).normalized(); cam.location = Vector((-0.05, 0, zc)) + d * 6
cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
sc.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print("done", OUT)



