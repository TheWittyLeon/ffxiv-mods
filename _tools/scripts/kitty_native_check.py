"""Preview: male Miqo'te face with native kitty ears under several earless hairs."""
import bpy, math, sys
from mathutils import Vector
O = r"E:/custom14mods/Cat Ears Flux/_work/miqo_face/out/"
D = r"E:/custom14mods/_downloads/fbx/"
HAIR = (0.20, 0.12, 0.08); SKIN = (0.93, 0.72, 0.62)
def imp(p):
    b = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=p); return [o for o in bpy.data.objects if o not in b]
def flat(n, col):
    m = bpy.data.materials.new(n); m.use_nodes = True
    b = next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED"); b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = 0.5
    return m
def fur():
    m = bpy.data.materials.new("fur"); m.use_nodes = True; nt = m.node_tree
    try: m.surface_render_method = "DITHERED"
    except Exception: pass
    b = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED"); b.inputs["Roughness"].default_value = 0.5
    a = nt.nodes.new("ShaderNodeTexImage"); a.image = bpy.data.images.load(D + "toshio_norm.png"); a.image.colorspace_settings.name = "Non-Color"
    s = nt.nodes.new("ShaderNodeTexImage"); s.image = bpy.data.images.load(D + "toshio_mask.png"); s.image.colorspace_settings.name = "Non-Color"
    mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.inputs["Factor"].default_value = 1; mul.inputs[6].default_value = (*HAIR, 1)
    nt.links.new(s.outputs["Alpha"], mul.inputs[7]); nt.links.new(mul.outputs[2], b.inputs["Base Color"]); nt.links.new(a.outputs["Alpha"], b.inputs["Alpha"])
    return m
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
    try: sc.render.engine = e; break
    except TypeError: pass
sc.view_settings.view_transform = "Standard"; sc.render.resolution_x = sc.render.resolution_y = 800
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (0.62, 0.64, 0.68, 1); bg.inputs[1].default_value = 0.35
for nm, rot, e in [("key", (50, 0, -35), 3.5), ("rim", (60, 0, 160), 2.5), ("fill", (70, 0, 60), 1.0)]:
    l = bpy.data.objects.new(nm, bpy.data.lights.new(nm, "SUN")); sc.collection.objects.link(l); l.rotation_euler = [math.radians(a) for a in rot]; l.data.energy = e
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.lens = 85
mskin, mhair, mfur = flat("skin", SKIN), flat("hair", HAIR), fur()
import os
face = imp(os.environ.get("KF", O + "check_face_m.fbx"))
meshes = [o for o in face if o.type == "MESH"]
last = max(int(o.name.split(" Part ")[-1].split(".")[0]) for o in meshes)
for o in face:
    if o.type != "MESH": o.hide_render = True; continue
    g = int(o.name.split(" Part ")[-1].split(".")[0]); o.data.materials.clear()
    if g == last: o.data.materials.append(mfur)
    elif g == 0 and o.name.endswith(" 0.0"): o.data.materials.append(mskin)
    else: o.hide_render = True
hc = Vector((0, -0.01, float(os.environ.get("KH", "1.69"))))
for tag in sys.argv[sys.argv.index("--") + 1:]:
    hs = imp(tag) if tag.endswith(".fbx") else imp(O + f"check_{tag}_m.fbx"); tag = os.environ.get("KT", tag) if tag.endswith(".fbx") else tag
    for o in hs:
        if o.type != "MESH": o.hide_render = True; continue
        o.data.materials.clear(); o.data.materials.append(mhair)
    for nm, d in (("front", (0, -1, 0.12)), ("34", (0.75, -0.6, 0.25)), ("back", (-0.5, 1, 0.3))):
        v = Vector(d).normalized(); cam.location = hc + v * float(os.environ.get("KD", "0.95")); cam.rotation_euler = (-v).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = O + f"prev_{tag}_{nm}.png"; bpy.ops.render.render(write_still=True)
    for o in hs: bpy.data.objects.remove(o)
print("done")
