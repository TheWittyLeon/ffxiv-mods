"""Custom tail v2 build + previews (layout from tail_layout.py).
Usage: blender -b --factory-startup -P tail_build2.py -- <tex_dir> <out_dir> <mode>   mode: shapes|patterns|colours|lineup|blend"""
import bpy, bmesh, json, math, os, sys, random
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from tail_layout import RINGS, cell, core_radius, SHAPES, END_T
P = json.load(open(os.path.join(HERE, "tail_params.json")))
args = sys.argv[sys.argv.index("--") + 1:]
TEX, OUT, MODE = args[0], args[1], args[2]
os.makedirs(OUT, exist_ok=True)
START = Vector(P["start"]); D = Vector(P["dir"]).normalized()
SIDE = Vector((1, 0, 0)); UP = SIDE.cross(D).normalized()
BONES = sorted(P["bones"].items(), key=lambda kv: kv[1])

def frame_point(t, th, r):
    return START + D * t + r * (math.cos(th) * UP + math.sin(th) * SIDE)

def weights(t):
    t = min(t, 1.0)
    if t <= BONES[0][1]: return {BONES[0][0]: 1.0}
    if t >= BONES[-1][1]: return {BONES[-1][0]: 1.0}
    for (a, sa), (b, sb) in zip(BONES, BONES[1:]):
        if sa <= t <= sb:
            f = (t - sa) / (sb - sa); return {a: 1 - f, b: f}

def build(shape, name):
    me = bpy.data.meshes.new(name); ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new("uv0"); dl = bm.verts.layers.deform.new()
    gidx = {bn: ob.vertex_groups.new(name=bn).index for bn, _ in BONES}
    vt = {}
    def grid(rows, cols, pos, uvf, mat):
        vs = []
        for i, row in enumerate(rows):
            line = []
            for j in range(cols + 1):
                v = bm.verts.new(pos(row, j, cols)); vt[v] = row[0]; line.append(v)
            vs.append(line)
        for i in range(len(rows) - 1):
            for j in range(cols):
                quad = [vs[i][j], vs[i][j + 1], vs[i + 1][j + 1], vs[i + 1][j]]
                f = bm.faces.new(quad); f.material_index = mat; f.smooth = True
                for lp, (ii, jj) in zip(f.loops, [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]):
                    lp[uvl].uv = uvf(ii, jj, cols)
    # core
    NS, NA = 64, 16
    rows = [(-0.06 + (END_T + 0.06) * k / NS,) for k in range(NS + 1)]
    grid(rows, NA, lambda row, j, c: frame_point(row[0], 2 * math.pi * (j % c) / c, max(core_radius(shape, row[0]), 0.0008)),
         lambda i, j, c: (j / c, 1 - i / NS), 0)
    # rings: 2 layers, second rotated half a segment and a bit larger
    NA = 20
    rnd = random.Random(3)
    for layer in range(2):
        for k, (s0, ln, fl) in enumerate(RINGS):
            u0, v0, u1, v1 = cell(k)
            r0 = max(core_radius(shape, max(s0, -0.03)), 0.012) * 0.9
            ph = rnd.uniform(0, 6.28); rot = (math.pi / NA) * layer
            prof = [(s0, 1.0), (s0 + ln * 0.5, 1 + (fl - 1) * 0.72 if fl > 1 else 1 + (fl - 1) * 0.45), (s0 + ln, fl)]
            sc = 1.0 + 0.05 * layer
            vf = [0.01, 0.5, 0.995]
            def pos(row, j, c, r0=r0, ph=ph, rot=rot, sc=sc):
                t, m = row
                th = 2 * math.pi * (j % c) / c + rot
                wob = 1 + 0.07 * math.sin(3 * th + ph) + 0.05 * math.sin(5 * th + 2 * ph)
                return frame_point(t, th, r0 * m * sc * (wob if m > 1 else 1))
            def uvf(i, j, c, u0=u0, u1=u1, v0=v0, v1=v1):
                return (u0 + (u1 - u0) * (0.004 + 0.992 * j / c), 1 - (v0 + (v1 - v0) * vf[i]))
            grid(prof, NA, pos, uvf, 1)
    for v, t in vt.items():
        for bn, w in weights(t).items():
            v[dl][gidx[bn]] = w
    bm.to_mesh(me); bm.free()
    return ob

def material(name, normpng, maskpng, alpha, hair, hi):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    try: m.surface_render_method = "DITHERED"
    except Exception: pass
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = 0.55
    tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = bpy.data.images.load(normpng, check_existing=True); tn.image.colorspace_settings.name = "Non-Color"
    tm = nt.nodes.new("ShaderNodeTexImage"); tm.image = bpy.data.images.load(maskpng, check_existing=True); tm.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(tn.outputs["Color"], sep.inputs[0])
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"
    mix.inputs[6].default_value = (*hair, 1); mix.inputs[7].default_value = (*hi, 1)
    nt.links.new(sep.outputs[2], mix.inputs[0])
    sh = nt.nodes.new("ShaderNodeMix"); sh.data_type = "RGBA"; sh.blend_type = "MULTIPLY"; sh.inputs[0].default_value = 0.9
    nt.links.new(mix.outputs[2], sh.inputs[6]); nt.links.new(tm.outputs["Alpha"], sh.inputs[7])
    nt.links.new(sh.outputs[2], b.inputs["Base Color"])
    if alpha: nt.links.new(tn.outputs["Alpha"], b.inputs["Alpha"])
    nm = nt.nodes.new("ShaderNodeNormalMap"); cmb = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(sep.outputs[0], cmb.inputs[0]); nt.links.new(sep.outputs[1], cmb.inputs[1]); cmb.inputs[2].default_value = 1
    nt.links.new(cmb.outputs[0], nm.inputs["Color"]); nm.inputs["Strength"].default_value = 0.6
    nt.links.new(nm.outputs[0], b.inputs["Normal"])
    return m

def scene():
    sc = bpy.context.scene
    for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try: sc.render.engine = eng; break
        except TypeError: pass
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = 700, 560
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (0.62, 0.64, 0.68, 1); bg.inputs[1].default_value = 0.55
    for nm, rot, e in [("key", (40, 0, 60), 3.2), ("rim", (70, 0, 200), 2.2)]:
        l = bpy.data.objects.new(nm, bpy.data.lights.new(nm, "SUN")); sc.collection.objects.link(l)
        l.rotation_euler = [math.radians(x) for x in rot]; l.data.energy = e
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.type = "ORTHO"; cam.data.ortho_scale = 1.25
    c = START + D * 0.5
    d = Vector((1, -0.25, 0.25)).normalized(); cam.location = c + d * 4
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    return sc


HAIR = (0.16, 0.08, 0.035); HI = (0.93, 0.87, 0.77)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = scene()

def dress(ob, pat, hair=HAIR, hi=HI):
    ob.data.materials.append(material("core", f"{TEX}/core_n_{pat}.png", f"{TEX}/core_s.png", False, hair, hi))
    ob.data.materials.append(material("fur", f"{TEX}/ring_n_{pat}.png", f"{TEX}/ring_s.png", True, hair, hi))

def shot(path):
    sc.render.filepath = path; bpy.ops.render.render(write_still=True)

if MODE == "shapes":
    for s in SHAPES:
        ob = build(s, s); dress(ob, "tipped"); shot(f"{OUT}/shape_{s}.png"); bpy.data.objects.remove(ob)
elif MODE == "patterns":
    for p in ["solid", "tipped", "ringed", "tiger", "leopard", "tabby", "calico", "starry", "socks"]:
        ob = build("fluffy", "fluffy"); dress(ob, p); shot(f"{OUT}/pattern_{p}.png"); bpy.data.objects.remove(ob)
elif MODE == "colours":
    for nm, h, i in [("black_white", (0.03, 0.03, 0.035), (0.9, 0.9, 0.9)), ("ginger_cream", (0.55, 0.2, 0.05), (0.95, 0.85, 0.65)),
                     ("grey_blue", (0.25, 0.27, 0.3), (0.45, 0.6, 0.85)), ("pink_white", (0.85, 0.5, 0.6), (1, 0.95, 0.95))]:
        ob = build("fluffy", "fluffy"); dress(ob, "tiger", h, i); shot(f"{OUT}/colour_{nm}.png"); bpy.data.objects.remove(ob)
elif MODE == "blend":
    for s in SHAPES: build(s, f"tail_{s}")
    bpy.ops.wm.save_as_mainfile(filepath=f"{OUT}/custom_tail_v2.blend")
print("done", MODE)



