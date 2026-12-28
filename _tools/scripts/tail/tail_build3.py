"""Custom tail v3 build + previews (layout from tail_layout3.py, textures from tail_textures3.py).
Usage: blender -b --factory-startup -P tail_build3.py -- <tex_dir> <out_dir> <mode>
  mode: shapes | patterns | colours | furrine | closeup | blend"""
import bpy, bmesh, json, math, os, sys, random
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from tail_layout3 import RINGS, ATLAS, CELL_H, cell_px, core_radius, ring_radius, SHAPES, END_T, T_START
P = json.load(open(os.path.join(HERE, "tail_params.json")))
args = sys.argv[sys.argv.index("--") + 1:]
TEX, OUT, MODE = args[0], args[1], args[2]
os.makedirs(OUT, exist_ok=True)
START = Vector(P["start"]); D = Vector(P["dir"]).normalized()
SIDE = Vector((1, 0, 0)); UP = SIDE.cross(D).normalized()
BONES = sorted(P["bones"].items(), key=lambda kv: kv[1])
NA_RING, NA_CORE, NS_CORE = 32, 24, 72
ROWF = [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]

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
                f = bm.faces.new([vs[i][j], vs[i][j + 1], vs[i + 1][j + 1], vs[i + 1][j]]); f.material_index = mat; f.smooth = True
                for lp, (ii, jj) in zip(f.loops, [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]):
                    lp[uvl].uv = uvf(ii, jj, cols)
    # core: u = around (0 = top), v = along
    L = END_T - T_START
    rows = [(T_START + L * k / NS_CORE,) for k in range(NS_CORE + 1)]
    grid(rows, NA_CORE, lambda row, j, c: frame_point(row[0], 2 * math.pi * (j % c) / c, max(core_radius(shape, row[0]), 0.0006)),
         lambda i, j, c: (j / c, 1 - i / NS_CORE), 0)
    # fur rings: shingled on the core (see ring_radius), so they never cut through each other
    for k, (s0, ln, fl) in enumerate(RINGS):
        x0, y0, w, hh = cell_px(k)
        rows = [(s0 + ln * f, ln * f) for f in ROWF]
        def pos(row, j, c, s0=s0):
            t, d = row
            th = 2 * math.pi * (j % c) / c
            return frame_point(t, th, ring_radius(shape, s0, d, th))
        def uvf(i, j, c, x0=x0, y0=y0, w=w):
            px = x0 + w * j / c
            py = y0 + 0.5 + (CELL_H - 1.0) * ROWF[i]
            return (px / ATLAS, 1 - py / ATLAS)
        grid(rows, NA_RING, pos, uvf, 1)
    # collar: a short ring of fur pointing back toward the body, so the base has a fuzzy edge like Furrine's
    x0, y0, w, hh = cell_px(0)
    rows = [(-0.03 - 0.045 * f, f) for f in ROWF]
    def cpos(row, j, c):
        t, f = row
        th = 2 * math.pi * (j % c) / c
        wob = 1 + 0.25 * math.sin(5 * th + 1.3) + 0.2 * math.sin(9 * th + 4.0)
        return frame_point(t, th, core_radius(shape, -0.03 - 0.045 * f) + 0.001 + 0.004 * f * wob)
    grid(rows, NA_RING, cpos, lambda i, j, c: ((x0 + w * j / c) / ATLAS, 1 - (y0 + 0.5 + (CELL_H - 1.0) * ROWF[i]) / ATLAS), 1)
    for v, t in vt.items():
        for bn, w_ in weights(t).items():
            v[dl][gidx[bn]] = w_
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
sc.render.resolution_x, sc.render.resolution_y = 1050, 840
try: sc.eevee.taa_render_samples = 96
except Exception: pass

def dress(ob, pat, hair=HAIR, hi=HI):
    ob.data.materials.append(material("core", f"{TEX}/core_n_{pat}.png", f"{TEX}/core_s.png", False, hair, hi))
    ob.data.materials.append(material("fur", f"{TEX}/ring_n_{pat}.png", f"{TEX}/ring_s.png", True, hair, hi))

def shot(path):
    sc.render.filepath = path; bpy.ops.render.render(write_still=True)

def one(shape, pat, path, hair=HAIR, hi=HI):
    ob = build(shape, shape); dress(ob, pat, hair, hi); shot(path); bpy.data.objects.remove(ob)

def furrine(fn):
    FW = r"E:/custom14mods/Cat Ears Flux/_work/furrine/"
    before = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=FW + fn + ".fbx")
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        if o.type == "MESH" and o.data.vertices and not o.name.endswith("1.4"):
            core = " 0." in o.name
            o.data.materials.clear()
            o.data.materials.append(material("f", FW + ("v01_c0701t0001_etc_b_n.png" if core else "v01_c0701t0001_etc_c_n.png"),
                                             FW + ("v01_c0701t0001_etc_b_s.png" if core else "v01_c0701t0001_etc_c_s.png"), not core, HAIR, HI))
        else:
            o.hide_render = True
    return new

PATS = ["solid", "tipped", "ringed", "tiger", "leopard", "tabby", "calico", "starry", "socks"]
if MODE == "shapes":
    for s in SHAPES: one(s, "tipped", f"{OUT}/shape_{s}.png")
elif MODE == "patterns":
    for p in (args[3].split(",") if len(args) > 3 else PATS): one("fluffy", p, f"{OUT}/pattern_{p}.png")
elif MODE == "colours":
    for nm, h, i in [("black_white", (0.03, 0.03, 0.035), (0.9, 0.9, 0.9)), ("ginger_cream", (0.55, 0.2, 0.05), (0.95, 0.85, 0.65)),
                     ("grey_blue", (0.25, 0.27, 0.3), (0.45, 0.6, 0.85)), ("pink_white", (0.85, 0.5, 0.6), (1, 0.95, 0.95))]:
        one("fluffy", "tiger", f"{OUT}/colour_{nm}.png", h, i)
elif MODE == "furrine":
    for nm, fn in [("fluffy", "c0801t0003_til"), ("thin", "thin_c0801t0003_til"), ("bigtip", "bigtip_c0801t0003_til")]:
        new = furrine(fn); shot(f"{OUT}/furrine_{nm}.png")
        for o in new: bpy.data.objects.remove(o)
elif MODE == "closeup":
    cam = sc.camera; cam.data.ortho_scale = 0.5
    d = Vector((1, -0.25, 0.25)).normalized()
    for tag, tc in (("mid", 0.72), ("tip", 0.97), ("root", 0.05)):
        cam.location = START + D * tc + d * 4
        one(args[3] if len(args) > 3 else "fluffy", "tipped", f"{OUT}/closeup_{tag}_ours.png")
        new = furrine("c0801t0003_til"); shot(f"{OUT}/closeup_{tag}_furrine.png")
        for o in new: bpy.data.objects.remove(o)
elif MODE == "zoom":
    cam = sc.camera; cam.data.ortho_scale = float(args[5]) if len(args) > 5 else 0.25
    d = Vector((1, -0.25, 0.25)).normalized(); cam.location = START + D * float(args[4]) + d * 4
    one("fluffy", args[3], f"{OUT}/zoom_{args[3]}_{args[4]}.png")
elif MODE == "gamecheck":   # render a model that went db -> mdl -> fbx, to prove the game file matches the preview
    before = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=args[3])
    for o in [o for o in bpy.data.objects if o not in before]:
        if o.type != "MESH" or not o.data.vertices: o.hide_render = True; continue
        core = " 0." in o.name
        o.data.materials.clear()
        o.data.materials.append(material("g", f"{TEX}/{'core' if core else 'ring'}_n_{args[4]}.png", f"{TEX}/{'core' if core else 'ring'}_s.png", not core, HAIR, HI))
        o.data.materials[0].use_backface_culling = True
        print("GC", o.name, len(o.data.vertices), [l.name for l in o.data.uv_layers])
    shot(f"{OUT}/gamecheck_{args[5]}.png")
elif MODE == "blend":
    for s in SHAPES: build(s, f"tail_{s}")
    bpy.ops.wm.save_as_mainfile(filepath=f"{OUT}/custom_tail_v3.blend")
print("done", MODE)
