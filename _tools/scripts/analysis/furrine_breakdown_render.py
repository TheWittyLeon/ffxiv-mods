import bpy, math
from mathutils import Vector
W = r"E:/custom14mods/Cat Ears Flux/_work/furrine/"
HAIR = (0.20, 0.12, 0.08); HI = (0.85, 0.74, 0.60)

def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = eng; break
        except TypeError:
            pass
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x = sc.render.resolution_y = 800
    wld = bpy.data.worlds.new("w"); sc.world = wld; wld.use_nodes = True
    bg = next(n for n in wld.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (0.55, 0.57, 0.6, 1)
    for nm, rot, e in [("key", (50, 0, -35), 3.0), ("rim", (60, 0, 160), 2.0)]:
        l = bpy.data.objects.new(nm, bpy.data.lights.new(nm, "SUN")); sc.collection.objects.link(l)
        l.rotation_euler = [math.radians(a) for a in rot]; l.data.energy = e
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.lens = 85
    return sc, cam

def load(f):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=f)
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        if o.type == "ARMATURE": o.hide_render = True
        if o.type == "MESH":
            m = o.matrix_world.copy(); o.parent = None; o.matrix_world = m
    return [o for o in new if o.type == "MESH" and o.data.vertices]

def furmat(png, name, opaque=False):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    try: m.surface_render_method = "DITHERED"
    except Exception: pass
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(png); t.image.colorspace_settings.name = "Non-Color"
    t.extension = "REPEAT"
    sep = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(t.outputs["Color"], sep.inputs[0])
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"
    mix.inputs[6].default_value = (*HAIR, 1); mix.inputs[7].default_value = (*HI, 1)
    nt.links.new(sep.outputs[2], mix.inputs[0]); nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    if not opaque: nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
    return m

def shoot(sc, cam, target, d, dist, path):
    v = Vector(d).normalized(); cam.location = target + v * dist
    cam.rotation_euler = (-v).to_track_quat("-Z", "Y").to_euler(); sc.render.filepath = path
    bpy.ops.render.render(write_still=True)

T = Vector((0, 0.5, 0.71)); D = (1, 0.15, 0.25); DIST = 4.2
for shape, f in [("fluffy", "c0801t0003_til"), ("thin", "thin_c0801t0003_til"), ("bigtip", "bigtip_c0801t0003_til")]:
    for pat, cn, bn in [("default", "v01_c0701t0001_etc_c_n", "v01_c0701t0001_etc_b_n"), ("tiger", "tiger_c_n", "v01_c0701t0001_etc_b_n")]:
        if shape != "fluffy" and pat != "default": continue
        sc, cam = setup(); ms = load(W + f + ".fbx")
        for o in ms:
            core = " 0." in o.name
            o.data.materials.clear(); o.data.materials.append(furmat(W + (bn if core else cn) + ".png", o.name, opaque=core))
        shoot(sc, cam, T, D, DIST, W + f"viz_{shape}_{pat}.png")
# pieces + weights (workbench) on fluffy
sc, cam = setup(); ms = load(W + "c0801t0003_til.fbx")
sc.render.engine = "BLENDER_WORKBENCH"; sc.display.shading.light = "STUDIO"; sc.display.shading.show_cavity = True
sc.display.shading.color_type = "RANDOM"
pieces = []
for o in ms:
    if o.name.endswith("1.4"): o.hide_render = True; continue
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.separate(type="LOOSE"); bpy.ops.object.mode_set(mode="OBJECT")
shoot(sc, cam, T, D, DIST, W + "viz_fluffy_pieces.png")
sc, cam = setup(); ms = load(W + "c0801t0003_til.fbx")
sc.render.engine = "BLENDER_WORKBENCH"; sc.display.shading.light = "STUDIO"
pal = {"j_kosi": (0.9, 0.9, 0.9), "n_sippo_a": (0.9, 0.2, 0.2), "n_sippo_b": (0.95, 0.6, 0.1), "n_sippo_c": (0.9, 0.9, 0.1), "n_sippo_d": (0.2, 0.8, 0.3), "n_sippo_e": (0.2, 0.4, 0.95)}
for o in ms:
    ca = o.data.color_attributes.new("w", "FLOAT_COLOR", "POINT")
    for v in o.data.vertices:
        col = [0, 0, 0]; tot = 0
        for g in v.groups:
            c = pal.get(o.vertex_groups[g.group].name, (0, 0, 0))
            for i in range(3): col[i] += c[i] * g.weight
            tot += g.weight
        ca.data[v.index].color = (*(x / max(tot, 1e-6) for x in col), 1)
    o.data.color_attributes.active_color = ca
sc.display.shading.color_type = "VERTEX"
shoot(sc, cam, T, D, DIST, W + "viz_fluffy_weights.png")
print("done")
