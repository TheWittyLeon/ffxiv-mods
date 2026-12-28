"""Breakdown renders of Toshio's ears and tail: card layout, weights, textures."""
import bpy, math, random
from mathutils import Vector
A = r"E:/custom14mods/Cat Ears Flux/_work/toshio/an/"
F = r"E:/custom14mods/_downloads/fbx/"
HAIR = (0.20, 0.12, 0.08); HI = (0.85, 0.74, 0.60)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bpy.ops.import_scene.fbx(filepath=F + "toshio_lala.fbx")
bpy.context.view_layer.update()
ear = next(o for o in bpy.data.objects if o.name.endswith("Part 0.0"))
tail = next(o for o in bpy.data.objects if o.name.endswith("Part 1.0"))
for o in bpy.data.objects:
    if o.type == "ARMATURE":
        o.hide_render = True
    if o.type == "MESH":
        mw0 = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw0

# weight gradient numbers (ear, right side)
mw = ear.matrix_world
gi = {g.name: g.index for g in ear.vertex_groups}
rows = []
for v in ear.data.vertices:
    p = mw @ v.co
    if p.x <= 0: continue
    w = {ear.vertex_groups[g.group].name: g.weight for g in v.groups}
    rows.append((p.z, w.get("j_ex_met_a", 0), w.get("j_kao", 0)))
rows.sort()
zs = [r[0] for r in rows]; z0, z1 = zs[0], zs[-1]
for b in range(5):
    lo = z0 + (z1 - z0) * b / 5; hi = z0 + (z1 - z0) * (b + 1) / 5
    sel = [r for r in rows if lo <= r[0] <= hi]
    if sel:
        print(f"EARBAND {b} z {lo:.3f}-{hi:.3f} n={len(sel)} ear_bone={sum(r[1] for r in sel)/len(sel):.2f} head={sum(r[2] for r in sel)/len(sel):.2f}")
# tail weights by distance from root
tw = tail.matrix_world; trows = []
for v in tail.data.vertices:
    p = tw @ v.co
    w = {tail.vertex_groups[g.group].name: g.weight for g in v.groups}
    trows.append((p.y, w))
trows.sort(key=lambda r: r[0])
for b in range(6):
    sel = trows[len(trows) * b // 6: len(trows) * (b + 1) // 6]
    agg = {}
    for _, w in sel:
        for k, x in w.items(): agg[k] = agg.get(k, 0) + x
    tot = sum(agg.values())
    print(f"TAILBAND {b} y {sel[0][0]:.3f}-{sel[-1][0]:.3f}", {k: round(x / tot, 2) for k, x in sorted(agg.items(), key=lambda kv: -kv[1]) if x / tot > 0.05})

def split(o):
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
    c = o.copy(); c.data = o.data.copy(); sc.collection.objects.link(c)
    bpy.ops.object.select_all(action="DESELECT"); c.select_set(True); bpy.context.view_layer.objects.active = c
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.separate(type="LOOSE"); bpy.ops.object.mode_set(mode="OBJECT")
    return [x for x in bpy.context.selected_objects]

# lighting / camera
sc.render.engine = "BLENDER_WORKBENCH"
sc.render.resolution_x = sc.render.resolution_y = 800
sc.display.shading.light = "STUDIO"
sc.display.shading.show_cavity = True
wld = bpy.data.worlds.new("w"); sc.world = wld; wld.color = (0.55, 0.57, 0.6)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.lens = 85
def shoot(target, d, dist, path):
    v = Vector(d).normalized(); cam.location = target + v * dist
    cam.rotation_euler = (-v).to_track_quat("-Z", "Y").to_euler(); sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
def only(objs):
    for o in sc.objects:
        if o.type == "MESH": o.hide_render = o not in objs

ec = Vector((0.09, 0.02, 0.90))
# 1) ear cards coloured per loose piece
pieces = split(ear)
sc.display.shading.color_type = "RANDOM"
only(pieces); shoot(ec, (0.3, -1, 0.15), 0.45, A + "viz_ear_cards_front.png"); shoot(ec, (1, 0.3, 0.15), 0.45, A + "viz_ear_cards_side.png")
# 2) ear weights: colour = ear-bone weight
ew = ear.copy(); ew.data = ear.data.copy(); sc.collection.objects.link(ew)
ca = ew.data.color_attributes.new("w", "FLOAT_COLOR", "POINT")
for v in ew.data.vertices:
    w = {ew.vertex_groups[g.group].name: g.weight for g in v.groups}
    x = max(w.get("j_ex_met_a", 0), w.get("j_ex_met_b", 0))
    ca.data[v.index].color = (x, 0.15, 1 - x, 1)
ew.data.color_attributes.active_color = ca
sc.display.shading.color_type = "VERTEX"
only([ew]); shoot(ec, (0.3, -1, 0.15), 0.45, A + "viz_ear_weights.png")
# 3) tail pieces
tp = split(tail)
sc.display.shading.color_type = "RANDOM"
tc = Vector((0, 0.23, 0.34))
only(tp); shoot(tc, (1, 0.1, 0.2), 1.7, A + "viz_tail_pieces.png")
# 4) tail weights coloured by dominant tail bone
tw2 = tail.copy(); tw2.data = tail.data.copy(); sc.collection.objects.link(tw2)
pal = {"j_kosi": (0.9, 0.9, 0.9), "n_sippo_a": (0.9, 0.2, 0.2), "n_sippo_b": (0.95, 0.6, 0.1), "n_sippo_c": (0.9, 0.9, 0.1), "n_sippo_d": (0.2, 0.8, 0.3), "n_sippo_e": (0.2, 0.4, 0.95)}
ca = tw2.data.color_attributes.new("w", "FLOAT_COLOR", "POINT")
for v in tw2.data.vertices:
    col = [0, 0, 0]; tot = 0
    for g in v.groups:
        n = tw2.vertex_groups[g.group].name; c = pal.get(n, (0, 0, 0))
        for i in range(3): col[i] += c[i] * g.weight
        tot += g.weight
    ca.data[v.index].color = (*(x / max(tot, 1e-6) for x in col), 1)
tw2.data.color_attributes.active_color = ca
sc.display.shading.color_type = "VERTEX"
only([tw2]); shoot(tc, (1, 0.1, 0.2), 1.7, A + "viz_tail_weights.png")
# textured tail (tiger) in Eevee
for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
    try:
        sc.render.engine = eng; break
    except TypeError:
        pass
sc.view_settings.view_transform = "Standard"
wld.use_nodes = True; bgn = next(n for n in wld.node_tree.nodes if n.type == "BACKGROUND"); bgn.inputs[0].default_value = (0.55, 0.57, 0.6, 1); bgn.inputs[1].default_value = 1.0
for nm, rot, e in [("key", (50, 0, -35), 3.0), ("rim", (60, 0, 160), 2.0)]:
    l = bpy.data.objects.new(nm, bpy.data.lights.new(nm, "SUN")); sc.collection.objects.link(l)
    l.rotation_euler = [math.radians(a) for a in rot]; l.data.energy = e
def furmat(normpng, name):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    try: m.surface_render_method = "DITHERED"
    except Exception: pass
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(normpng); t.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(t.outputs["Color"], sep.inputs[0])
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"
    mix.inputs[6].default_value = (*HAIR, 1); mix.inputs[7].default_value = (*HI, 1)
    nt.links.new(sep.outputs[2], mix.inputs[0]); nt.links.new(mix.outputs[2], b.inputs["Base Color"]); nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
    return m
for nm, png in [("tiger", A + "tail_n_tiger.png"), ("default", A + "tail_n_default.png")]:
    tail.data.materials.clear(); tail.data.materials.append(furmat(png, nm))
    only([tail]); shoot(tc, (1, 0.1, 0.2), 1.7, A + f"viz_tail_tex_{nm}.png")
ear.data.materials.clear(); ear.data.materials.append(furmat(F + "toshio_norm.png", "earfur"))
only([ear]); shoot(ec, (0.3, -1, 0.15), 0.45, A + "viz_ear_tex.png")
print("done")



