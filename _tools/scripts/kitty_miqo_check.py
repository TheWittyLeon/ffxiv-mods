"""(kitty_miqo_check.py: renders an already-fitted Miqo'te headband fbx, argv[3]) Render the two downloaded premade ears on the same Miqo'te head / cameras as ears.py."""
import bpy, math
from mathutils import Vector

W = r"E:/custom14mods/Cat Ears Flux/_work/"
D = r"E:/custom14mods/_downloads/fbx/"
OUT = r"E:/custom14mods/Cat Ears Flux/_work/miqo_kitty/preview/"
HAIR = (0.20, 0.12, 0.08); SKIN = (0.93, 0.72, 0.62); INNER = (0.85, 0.55, 0.52)


def imp(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    return [o for o in bpy.data.objects if o not in before]


def flat(name, col, rough=0.5):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough
    return m


def textured(name, color_img=None, alpha_img=None, tint=None, shade_img=None):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = 0.5
    for attr, val in (("surface_render_method", "DITHERED"), ("blend_method", "HASHED")):
        try:
            setattr(m, attr, val)
        except (AttributeError, TypeError):
            pass
    if color_img:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(color_img)
        nt.links.new(t.outputs["Color"], b.inputs["Base Color"]); nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
    if tint:
        if shade_img:
            s = nt.nodes.new("ShaderNodeTexImage"); s.image = bpy.data.images.load(shade_img); s.image.colorspace_settings.name = "Non-Color"
            mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"
            mul.inputs["Factor"].default_value = 1.0
            mul.inputs[6].default_value = (*tint, 1)
            nt.links.new(s.outputs["Alpha"], mul.inputs[7])
            nt.links.new(mul.outputs[2], b.inputs["Base Color"])
        else:
            b.inputs["Base Color"].default_value = (*tint, 1)
    if alpha_img:
        a = nt.nodes.new("ShaderNodeTexImage"); a.image = bpy.data.images.load(alpha_img); a.image.colorspace_settings.name = "Non-Color"
        nt.links.new(a.outputs["Alpha"], b.inputs["Alpha"])
    return m


bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
face = imp(W + "c0801f0001_fac.fbx"); hair = imp(W + "c0801h0001_hir.fbx")
mskin, mhair = flat("skin", SKIN, 0.55), flat("hair", HAIR, 0.45)
mhead = []
for o in face + hair:
    if o.type == "ARMATURE":
        o.hide_render = True
    if o.type != "MESH":
        continue
    part = o.name.split(" Part ")[-1]
    if o in face:
        if part != "0.0" and not part.startswith("0."):
            o.hide_render = True
        if part == "0.4":
            o.hide_render = True
        o.data.materials.clear(); o.data.materials.append(mskin)
    else:
        if part == "1.3":
            o.hide_render = True
        o.data.materials.clear(); o.data.materials.append(mhair)
    mhead.append(o)

import sys
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
S = float(argv[0]) if argv else 1.12
DZ = float(argv[1]) if len(argv) > 1 else 0.0
TAG = argv[2] if len(argv) > 2 else "H_toshio_miqo"
LA, LB = Vector((0.034, -0.0242, 0.9357)), Vector((-0.034, -0.024, 0.9335))
MA, MB = Vector((0.0313, -0.0374, 1.5735 + DZ)), Vector((-0.0313, -0.0374, 1.5735 + DZ))
sets = {}
ts = imp(argv[3])
fur_t = textured("toshio_fur", alpha_img=D + "toshio_norm.png", tint=HAIR, shade_img=D + "toshio_mask.png")
for o in ts:
    if o.type == "ARMATURE":
        o.hide_render = True
    if o.type == "MESH":
        if o.name.endswith("Part 1.0"):
            o.hide_render = True
        o.data.materials.clear(); o.data.materials.append(fur_t)
        o.parent = None
        mw = o.matrix_world.copy(); o.matrix_world = mw
        inv = mw.inverted()
        for v in o.data.vertices:
            p = mw @ v.co
            l, m = (LA, MA) if p.x >= 0 else (LB, MB)
            pass
sets[TAG] = ts
for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "CYCLES"):
    try:
        sc.render.engine = eng; break
    except TypeError:
        continue
for vt in ("Standard", "AgX"):
    try:
        sc.view_settings.view_transform = vt; break
    except TypeError:
        continue
sc.render.resolution_x = sc.render.resolution_y = 900
world = bpy.data.worlds.new("w"); sc.world = world; world.use_nodes = True
bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs[0].default_value = (0.62, 0.64, 0.68, 1); bg.inputs[1].default_value = 0.35
for nm, rot, e in [("key", (50, 0, -35), 3.5), ("rim", (60, 0, 160), 2.5), ("fill", (70, 0, 60), 1.0)]:
    l = bpy.data.objects.new(nm, bpy.data.lights.new(nm, "SUN")); sc.collection.objects.link(l)
    l.rotation_euler = [math.radians(a) for a in rot]; l.data.energy = e
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.lens = 85


def shoot(target, direction, dist, path):
    v = Vector(direction).normalized()
    cam.location = target + v * dist
    cam.rotation_euler = (-v).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


hc = Vector((0, -0.01, 1.52))
for key, objs in sets.items():
    vis = {}
    for k2, o2 in sets.items():
        for o in o2:
            if o.type == "MESH":
                if k2 != key:
                    vis[o] = o.hide_render; o.hide_render = True
    shoot(hc, (0, -1, 0.12), 0.80, OUT + f"{key}_head_front.png")
    shoot(hc, (0.75, -0.6, 0.25), 0.80, OUT + f"{key}_head_34.png")
    hv = [(o, o.hide_render) for o in mhead]
    for o in mhead:
        o.hide_render = True
    # right ear centre
    pts = [o.matrix_world @ v.co for o in objs if o.type == "MESH" and not o.hide_render for v in o.data.vertices]
    pts = [p for p in pts if p.x > 0.03]
    ec = sum(pts, Vector()) / len(pts)
    shoot(ec, (0.35, -1, 0.15), 0.42, OUT + f"{key}_ear_front.png")
    shoot(ec, (1, 0.25, 0.1), 0.42, OUT + f"{key}_ear_side.png")
    shoot(ec, (-0.2, 1, 0.2), 0.42, OUT + f"{key}_ear_back.png")
    for o, h in hv:
        o.hide_render = h
    for o, h in vis.items():
        o.hide_render = h
print("done")


