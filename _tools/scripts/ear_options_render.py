"""Procedural cat ear options on a Miqo'te head, rendered standalone and on-head (headless Blender)."""
import bpy, math, random, sys, os
from mathutils import Vector, Matrix

W = r"E:/custom14mods/Cat Ears Flux/_work/"
X = r"C:/Users/TheWi/AppData/Local/Temp/claude/s/202676485084/scratchpad/x/"
OUT = r"C:/Users/TheWi/AppData/Local/Temp/claude/s/202676485084/scratchpad/opts/"
os.makedirs(OUT, exist_ok=True)
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ONLY = set(argv)

HAIR = (0.20, 0.12, 0.08)     # chestnut
HILITE = (0.85, 0.74, 0.60)   # cream highlight
SKIN = (0.93, 0.72, 0.62)
INNER = (0.85, 0.55, 0.52)

OPTIONS = {
    # name: shape + fur params (H, W relative to vanilla ear length)
    "A_fluffy": dict(H=1.05, W=0.85, cup=0.24, curl=0.06, tilt=0, rim=60, rimlen=0.16, tuft=45, tuftlen=0.50, tip=0, base=40, baselen=0.20, k=0.62),
    "B_sleek":  dict(H=1.20, W=0.66, cup=0.18, curl=0.03, tilt=0, rim=24, rimlen=0.07, tuft=18, tuftlen=0.28, tip=0, base=20, baselen=0.12, k=0.8),
    "C_lynx":   dict(H=1.12, W=0.74, cup=0.22, curl=0.05, tilt=0, rim=50, rimlen=0.13, tuft=40, tuftlen=0.42, tip=14, base=36, baselen=0.18, k=0.72),
    "D_round":  dict(H=0.85, W=0.92, cup=0.28, curl=0.10, tilt=0, rim=70, rimlen=0.18, tuft=55, tuftlen=0.40, tip=0, base=45, baselen=0.22, k=0.45),
}


def mat(name, col, rough=0.5, sheen=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = rough
    try:
        b.inputs["Sheen Weight"].default_value = sheen
    except KeyError:
        pass
    return m


def imp(path, keep=None):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    for o in [o for o in new if o.type == "MESH" and keep is not None and o.name.split(" Part ")[-1] not in keep]:
        bpy.data.objects.remove(o)
    return [o for o in bpy.data.objects if o not in before]


bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
face = imp(W + "c0801f0001_fac.fbx")
hair = imp(X + "c0801h0001_hir.fbx")
for o in list(bpy.data.objects):
    if o.type == "ARMATURE":
        o.hide_render = True
bpy.context.view_layer.update()
mskin, mhair = mat("skin", SKIN, 0.55), mat("hair", HAIR, 0.45, 0.0)
mhead = []
vanilla = None
for o in face + hair:
    if o.type != "MESH":
        continue
    part = o.name.split(" Part ")[-1]
    if o in face:
        if part == "0.4":
            vanilla = o; o.hide_render = True
            continue
        if part.startswith("1.") or part.startswith("2.") or part.startswith("3.") or part.startswith("4."):
            o.hide_render = True  # eyes/lashes etc. with odd materials
        o.data.materials.clear(); o.data.materials.append(mskin)
    else:
        if part == "1.3":
            o.hide_render = True  # hair-coloured vanilla ear backs
        o.data.materials.clear(); o.data.materials.append(mhair)
    mhead.append(o)

# Right (+X) vanilla ear frame
mw = vanilla.matrix_world
vs = [mw @ v.co for v in vanilla.data.vertices if (mw @ v.co).x > 0]
head_c = Vector((0, 0, 0))
hb = [mw2 @ Vector(c) for o in mhead if o in face for mw2 in [o.matrix_world] for c in o.bound_box]
head_c = sum(hb, Vector()) / len(hb)
d = sorted(vs, key=lambda p: (p - head_c).length)
base = sum(d[: max(3, len(d) // 3)], Vector()) / max(3, len(d) // 3)
tip = d[-1]
L = (tip - base).length
zax = (tip - base).normalized()
xout = Vector((1, 0, 0)); xax = (xout - zax * xout.dot(zax)).normalized()
yax = zax.cross(xax)  # right-handed; front of ear = -y
if yax.y > 0:  # want -y local to face world -Y (forward)
    pass
print("vanilla ear L", L, "base", base, "tip", tip, "yax", yax)
L = 0.088
zax = Vector((0.40, 0.22, 1)).normalized()
fwd = Vector((0.30, -1, 0)).normalized()
yax = (-fwd - zax * (-fwd).dot(zax)).normalized()
xax = yax.cross(zax)
base = Vector((0.072, 0.012, 1.543))
FRAME = Matrix((xax, yax, zax)).transposed().to_4x4()
FRAME.translation = base


def ear_shell(p, name, rng):
    H, Wd, cup, curl, k = p["H"] * L, p["W"] * L, p["cup"], p["curl"], p["k"]
    nu, nv = 20, 28
    def surf(u, v, inset=0.0):
        u = u * (1 - inset)
        hw = Wd / 2 * (1 - v) ** k
        x = u * hw
        z = v * H
        y = cup * H * (1 - u * u) * (1 - v) ** 0.6 - curl * H * v * v
        y += 0.10 * H * v  # lean back slightly
        return Vector((x, y, z))
    verts, faces = [], []
    for j in range(nv + 1):
        v = min(j / nv, 0.985)
        for i in range(nu + 1):
            verts.append(surf(-1 + 2 * i / nu, v))
    for j in range(nv):
        for i in range(nu):
            a = j * (nu + 1) + i
            faces.append((a, a + 1, a + nu + 2, a + nu + 1))
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces)
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob)
    s = ob.modifiers.new("solid", "SOLIDIFY"); s.thickness = 0.035 * L; s.offset = 1; s.use_rim = True
    ob.modifiers.new("sub", "SUBSURF").levels = 2
    ob.data.materials.append(mhair)
    for f in me.polygons:
        f.use_smooth = True
    # inner bowl (skin)
    verts2 = []
    for j in range(nv + 1):
        v = 0.04 + 0.78 * j / nv
        for i in range(nu + 1):
            q = surf((-1 + 2 * i / nu), v, inset=0.22)
            q.y -= 0.042 * L
            verts2.append(q)
    me2 = bpy.data.meshes.new(name + "_in"); me2.from_pydata(verts2, [], faces)
    ob2 = bpy.data.objects.new(name + "_in", me2); sc.collection.objects.link(ob2)
    ob2.modifiers.new("sub", "SUBSURF").levels = 2
    ob2.data.materials.append(mat("inner", INNER, 0.6))
    for f in me2.polygons:
        f.use_smooth = True
    return [ob, ob2], surf


def strands(name, specs, material, radius):
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"
    cu.bevel_depth = radius; cu.bevel_resolution = 2; cu.use_fill_caps = True
    for pts in specs:
        sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1)
        for n, q in enumerate(pts):
            sp.points[n].co = (*q, 1)
            sp.points[n].radius = (1 - n / (len(pts) - 1)) ** 0.8 + 0.02
    ob = bpy.data.objects.new(name, cu); sc.collection.objects.link(ob)
    ob.data.materials.append(material)
    return ob


def strand(p0, d, length, bend, rng, segs=6, jitter=0.15):
    d = (d + Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * jitter).normalized()
    pts, q = [], p0.copy()
    for s in range(segs + 1):
        pts.append(q.copy())
        d = (d + bend * (1.0 / segs)).normalized()
        q += d * (length / segs)
    return pts


def build(key):
    p = OPTIONS[key]; rng = random.Random(7)
    objs, surf = ear_shell(p, key, rng)
    H = p["H"] * L
    fur, tuft = [], []
    # rim fringe: along both edges, pointing out/back
    def edge_dir(side, v):
        a, b = surf(side, max(v - 0.02, 0)), surf(side, min(v + 0.02, 0.99))
        return (b - a).normalized()
    # rim fringe: lies along the edge, flicking slightly outward
    for n in range(p["rim"] * 5):
        side = 1 if n % 2 else -1
        v = rng.uniform(0.0, 0.85) ** 0.8
        e = surf(side * 0.97, v)
        d = edge_dir(side, v) * 1.0 + Vector((side * 0.55, 0.15, 0))
        ln = p["rimlen"] * H * rng.uniform(0.5, 1.2) * (1 - 0.5 * v)
        fur.append(strand(e, d.normalized(), ln, Vector((side * 0.2, 0.1, 0.5)), rng, jitter=0.12))
    # back fur: short, lying flat along the back toward the tip
    for n in range(p["rim"] * 6):
        u, v = rng.uniform(-0.95, 0.95), rng.uniform(0.0, 0.85)
        b = surf(u, v); b.y += 0.03 * L
        tipdir = (surf(0, 0.98) - b).normalized()
        fur.append(strand(b, (tipdir + Vector((0, 0.35, 0))).normalized(), p["rimlen"] * H * 0.7, Vector((0, 0.3, 0)), rng, segs=4, jitter=0.1))
    # inner tuft: rooted inside the bowl near the base, sweeping up/forward and toward the outer edge
    for n in range(p["tuft"] * 3):
        u, v = rng.uniform(-0.15, 0.75), rng.uniform(0.02, 0.30)
        b = surf(u, v, inset=0.25); b.y -= 0.045 * L
        d = Vector((0.25 + 0.4 * u, -0.45, 1)).normalized()
        tuft.append(strand(b, d, p["tuftlen"] * H * rng.uniform(0.55, 1.1), Vector((0.5, -0.1, 0.3)), rng, segs=8, jitter=0.18))
    # base fluff: collar that blends into the hair
    for n in range(p["base"] * 4):
        u = rng.uniform(-1.15, 1.15)
        b = surf(max(-1, min(1, u)), rng.uniform(0.0, 0.08)); b.y += rng.uniform(-0.01, 0.04) * L
        fur.append(strand(b, Vector((u * 0.9, rng.uniform(0.0, 0.6), -0.5)).normalized(), p["baselen"] * H * rng.uniform(0.6, 1.2), Vector((u * 0.3, 0.3, -0.3)), rng))
    # lynx tip tuft
    for n in range(p["tip"] * 3):
        b = surf(rng.uniform(-0.4, 0.4), rng.uniform(0.88, 0.97))
        fur.append(strand(b, Vector((0.12, 0.08, 1)).normalized(), 0.32 * H * rng.uniform(0.6, 1.1), Vector((0.1, 0.25, 0.0)), rng, segs=8, jitter=0.12))
    objs.append(strands(key + "_fur", fur, mhair, 0.006 * L))
    objs.append(strands(key + "_tuft", tuft, mat("tuft", HILITE, 0.5, 0.4), 0.005 * L))
    root = bpy.data.objects.new(key + "_R", None); sc.collection.objects.link(root)
    root.matrix_world = FRAME
    for o in objs:
        o.parent = root
    mir = bpy.data.objects.new(key + "_mir", None); sc.collection.objects.link(mir)
    mir.scale = (-1, 1, 1)
    left = bpy.data.objects.new(key + "_L", None); sc.collection.objects.link(left)
    left.parent = mir; left.matrix_parent_inverse = Matrix(); left.matrix_basis = FRAME
    lobjs = []
    for o in objs:
        c = o.copy(); sc.collection.objects.link(c); c.parent = left; lobjs.append(c)
    return [root, mir, left] + objs + lobjs


def setup_render():
    for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "CYCLES"):
        try:
            sc.render.engine = eng; break
        except TypeError:
            continue
    print("engine", sc.render.engine)
    for vt in ("Standard", "AgX"):
        try:
            sc.view_settings.view_transform = vt; break
        except TypeError:
            continue
    if sc.render.engine == "CYCLES":
        sc.cycles.samples = 32
    sc.render.resolution_x = 900; sc.render.resolution_y = 900
    world = bpy.data.worlds.new("w"); sc.world = world; world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = (0.62, 0.64, 0.68, 1); bg.inputs[1].default_value = 0.35
    for nm, rot, e in [("key", (50, 0, -35), 3.5), ("rim", (60, 0, 160), 2.5), ("fill", (70, 0, 60), 1.0)]:
        l = bpy.data.objects.new(nm, bpy.data.lights.new(nm, "SUN")); sc.collection.objects.link(l)
        l.rotation_euler = [math.radians(a) for a in rot]; l.data.energy = e
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.lens = 85
    return cam


def shoot(cam, target, direction, dist, path):
    v = Vector(direction).normalized()
    cam.location = target + v * dist
    cam.rotation_euler = (-v).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


cam = setup_render()
hc = Vector((0, -0.01, 1.50))
for key in OPTIONS:
    if ONLY and key not in ONLY:
        continue
    objs = build(key)
    bpy.context.view_layer.update()
    # on head
    for o in mhead:
        o.hide_render = o.hide_render  # keep
    shoot(cam, hc + Vector((0, 0, 0.02)), (0, -1, 0.12), 0.80, OUT + f"{key}_head_front.png")
    shoot(cam, hc + Vector((0, 0, 0.02)), (0.75, -0.6, 0.25), 0.80, OUT + f"{key}_head_34.png")
    # standalone: hide head, frame right ear
    saved = [(o, o.hide_render) for o in mhead]
    for o in mhead:
        o.hide_render = True
    ec = FRAME @ Vector((0, 0, OPTIONS[key]["H"] * L * 0.45))
    shoot(cam, ec, (0.35, -1, 0.15), 0.42, OUT + f"{key}_ear_front.png")
    shoot(cam, ec, (1, 0.25, 0.1), 0.42, OUT + f"{key}_ear_side.png")
    shoot(cam, ec, (-0.2, 1, 0.2), 0.42, OUT + f"{key}_ear_back.png")
    for o, h in saved:
        o.hide_render = h
    for o in objs:
        bpy.data.objects.remove(o)
print("done")




