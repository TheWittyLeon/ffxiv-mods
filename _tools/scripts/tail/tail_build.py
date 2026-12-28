"""Build our custom tail (solid core + stacked alpha fur rings) in Blender, weighted to j_kosi / n_sippo_a..e,
then render previews. Miqo'te rest space (same as vanilla t0003).
Usage: blender -b --factory-startup -P tail_build.py -- <tex_dir> <out_dir> [mode]
mode: shapes | patterns | blend (save .blend with all shapes for export)"""
import bpy, bmesh, json, math, os, sys
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
P = json.load(open(os.path.join(HERE, "tail_params.json")))
args = sys.argv[sys.argv.index("--") + 1:]
TEX, OUT = args[0], args[1]
MODE = args[2] if len(args) > 2 else "shapes"
os.makedirs(OUT, exist_ok=True)

START = Vector(P["start"]); D = Vector(P["dir"]).normalized()
SIDE = Vector((1, 0, 0)); UP = SIDE.cross(D).normalized()
L = P["length"]; NR = P["rings"]; ROWS = P["rows"]
BONES = sorted(P["bones"].items(), key=lambda kv: kv[1])

SHAPES = {
    "fluffy": ([0, .12, .45, .78, .92, 1], [.022, .042, .060, .066, .052, 0]),
    "slim":   ([0, .12, .45, .78, .92, 1], [.020, .026, .031, .034, .028, 0]),
    "bigtip": ([0, .12, .45, .72, .90, 1], [.020, .026, .030, .056, .062, 0]),
    "puff":   ([0, .10, .40, .70, .90, 1], [.030, .058, .078, .084, .068, 0]),
}

def radius(shape, t):
    ts, rs = SHAPES[shape]
    r = float(np.interp(t, ts, rs))
    if t > 0.9:   # round the end
        r = max(r, 0) * math.sqrt(max(0.0, 1 - ((t - 0.9) / 0.1) ** 2)) + 0.0 * r
    return r

def ring_t(i):
    return P["ring_t0"] + i * (P["ring_t1"] - P["ring_t0"]) / (NR - 1)

def point(t, theta, r):
    return START + D * (t * L) + r * (math.cos(theta) * UP + math.sin(theta) * SIDE)

def ring_point(shape, t, th, e, rs):
    m, i, layer = e
    ph = 1.7 * i + 2.3 * layer
    wob = 1 + 0.10 * math.sin(3 * th + ph) + 0.07 * math.sin(5 * th + 1.3 * ph) + 0.05 * math.sin(8 * th + 0.7 * ph)
    tc = min(t, 0.955)
    r = radius(shape, tc) * m * rs * (wob if m > 1 else 1)
    if t > 0.955:                       # tuft past the end: keep going and close in
        k = min(1.0, (t - 0.955) / 0.09)
        r *= (1 - 0.45 * k * k)
    return START + D * (min(t, 1.03) * L) + max(r, 0.002) * (math.cos(th) * UP + math.sin(th) * SIDE)

def weights(t):
    t = min(t, 1.0)
    s = t * L
    if s <= BONES[0][1]: return {BONES[0][0]: 1.0}
    if s >= BONES[-1][1]: return {BONES[-1][0]: 1.0}
    for (a, sa), (b, sb) in zip(BONES, BONES[1:]):
        if sa <= s <= sb:
            f = (s - sa) / (sb - sa)
            return {a: 1 - f, b: f}

def build(shape, name):
    me = bpy.data.meshes.new(name); ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    bm = bmesh.new(); uv = bm.loops.layers.uv.new("uv0"); dl = bm.verts.layers.deform.new()
    gidx = {}
    for bn, _ in BONES:
        gidx[bn] = ob.vertex_groups.new(name=bn).index
    vt = {}  # vert -> t

    def grid(rows, cols, posfn, uvfn, mat):
        vs = [[None] * (cols + 1) for _ in range(len(rows))]
        for i, (t, extra) in enumerate(rows):
            for j in range(cols + 1):
                v = bm.verts.new(posfn(t, 2 * math.pi * (j % cols) / cols, extra))
                vt[v] = t; vs[i][j] = v
        for i in range(len(rows) - 1):
            for j in range(cols):
                f = bm.faces.new([vs[i][j], vs[i][j + 1], vs[i + 1][j + 1], vs[i + 1][j]])
                f.material_index = mat
                for lp in f.loops:
                    ii = next(a for a in range(len(rows)) if lp.vert in vs[a])
                    jj = vs[ii].index(lp.vert)
                    lp[uv].uv = uvfn(ii, jj, cols)
        return vs

    # core: 56 rows along, 16 around
    NS = 56
    core_rows = [(1.03 * (k / NS) ** 0.95, None) for k in range(NS + 1)]
    def core_r(t):
        if t <= 0.9: return radius(shape, t)
        return radius(shape, 0.9) * math.sqrt(max(0.0, 1 - ((t - 0.9) / 0.13) ** 2))
    grid(core_rows, 16,
         lambda t, th, e: START + D * (t * L) + max(core_r(t), 0.0005) * (math.cos(th) * UP + math.sin(th) * SIDE),
         lambda i, j, cols: (j / cols, 1 - min(core_rows[i][0], 0.999)), 0)
    # fur rings, two layers
    for layer, (rs, uoff) in enumerate([(1.0, 0.0), (1.12, 0.5)]):
        for i in range(NR):
            t0 = ring_t(i); sp = P["ring_span"]
            prof = [(t0, 0.82), (t0 + sp * 0.45, 1.3), (t0 + sp, 1.6)]
            rows = [(t, (m, i, layer)) for t, m in prof]
            vfr = [0.02, 0.5, 0.98]
            def uvf(ii, jj, cols, i=i, vfr=vfr, uoff=uoff):
                return (jj / cols + uoff, 1 - (i + vfr[ii]) / ROWS)
            grid(rows, 32,
                 lambda t, th, e, rs=rs: ring_point(shape, t, th, e, rs),
                 uvf, 1)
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

def render_one(shape, pat, path, hair=HAIR, hi=HI):
    ob = build(shape, f"tail_{shape}")
    ob.data.materials.append(material("core", f"{TEX}/core_n_{pat}.png", f"{TEX}/core_s.png", False, hair, hi))
    ob.data.materials.append(material("fur", f"{TEX}/ring_n_{pat}.png", f"{TEX}/ring_s.png", True, hair, hi))
    sc.render.filepath = path; bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(ob)

if MODE == "shapes":
    for s in SHAPES:
        render_one(s, "tipped", f"{OUT}/shape_{s}.png")
elif MODE == "patterns":
    for p in ["solid", "tipped", "ringed", "tiger", "leopard", "tabby", "calico", "starry", "socks"]:
        render_one("fluffy", p, f"{OUT}/pattern_{p}.png")
elif MODE == "colours":
    for nm, h, i in [("black_white", (0.03, 0.03, 0.035), (0.9, 0.9, 0.9)), ("ginger_cream", (0.55, 0.2, 0.05), (0.95, 0.85, 0.65)),
                     ("grey_blue", (0.25, 0.27, 0.3), (0.45, 0.6, 0.85)), ("pink_white", (0.85, 0.5, 0.6), (1, 0.95, 0.95))]:
        render_one("fluffy", "tiger", f"{OUT}/colour_{nm}.png", h, i)
elif MODE == "lineup":
    cam = sc.camera; R = cam.matrix_world.to_3x3() @ Vector((1, 0, 0)); Uv = cam.matrix_world.to_3x3() @ Vector((0, 1, 0))
    cam.data.ortho_scale = 2.9; sc.render.resolution_x, sc.render.resolution_y = 1400, 1000
    items = []
    for s in SHAPES:
        ob = build(s, f"tail_{s}")
        ob.data.materials.append(material("core", f"{TEX}/core_n_tipped.png", f"{TEX}/core_s.png", False, HAIR, HI))
        ob.data.materials.append(material("fur", f"{TEX}/ring_n_tipped.png", f"{TEX}/ring_s.png", True, HAIR, HI))
        items.append([ob])
    FW = r"E:/custom14mods/Cat Ears Flux/_work/furrine/"
    for fn in ["c0801t0003_til", "thin_c0801t0003_til", "bigtip_c0801t0003_til"]:
        before = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=FW + fn + ".fbx")
        new = [o for o in bpy.data.objects if o not in before]
        ms = []
        for o in new:
            if o.type == "ARMATURE": o.hide_render = True
            if o.type == "MESH" and o.data.vertices:
                mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw
                core = " 0." in o.name
                o.data.materials.clear()
                o.data.materials.append(material("f", FW + ("v01_c0701t0001_etc_b_n.png" if core else "v01_c0701t0001_etc_c_n.png"),
                                                 FW + ("v01_c0701t0001_etc_b_s.png" if core else "v01_c0701t0001_etc_c_s.png"), not core, HAIR, HI))
                ms.append(o)
        items.append(ms)
    cam.data.ortho_scale = 1.25; sc.render.resolution_x, sc.render.resolution_y = 700, 560
    names = list(SHAPES) + ["furrine_fluffy", "furrine_thin", "furrine_bigtip"]
    for k, grp in enumerate(items):
        for j, g2 in enumerate(items):
            for o in g2: o.hide_render = (j != k)
        sc.render.filepath = f"{OUT}/lineup_{names[k]}.png"; bpy.ops.render.render(write_still=True)
elif MODE == "blend":
    for s in SHAPES:
        build(s, f"tail_{s}")
    bpy.ops.wm.save_as_mainfile(filepath=f"{OUT}/custom_tail.blend")
print("done", MODE)





