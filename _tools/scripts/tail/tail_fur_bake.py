"""Bake the fur textures for the custom tail v3 from real hair strands (Blender hair curves, EEVEE, emission passes).
Each ring gets its own tileable strip; the core gets one unrolled sheet. Two passes per strip, saved as .npy (H, W, 4 float32):
  *_A.npy : R = strand height (0 deep .. 1 on top), G = per-strand random, B = root-to-tip, A = coverage
  *_B.npy : R = root T (encoded (T + 0.1) / 1.2), G/B = cos/sin of root angle around the tail (0.5 + 0.5 * x), A = coverage
RGB is premultiplied by coverage.
Usage: blender -b --factory-startup -P tail_fur_bake.py -- <out_dir> [core|rings|k,k,...]"""
import bpy, sys, os, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from tail_layout3 import FUZZY, RINGS, CELL_W, CELL_H, CORE_TEX, T_START, END_T, ring_width

args = sys.argv[sys.argv.index("--") + 1:]
OUT = args[0]; WHAT = args[1] if len(args) > 1 else "all"
os.makedirs(OUT, exist_ok=True)
NP = 8
PX = 0.001                      # scene units per pixel

def clump(tipx, tipy, W, H0, H1, spacing, rng, pull=(0.35, 0.85), lean=0.004):
    """pull strand tips toward randomly scattered clump points (nearest one, wrapping in x)"""
    nc = max(8, int(W * (H1 - H0) / (spacing * spacing)))
    cx = rng.uniform(0, W, nc); cy = rng.uniform(H0, H1, nc); cl = rng.normal(0, lean, nc)
    cxx = np.concatenate([cx - W, cx, cx + W]); cyy = np.tile(cy, 3); cll = np.tile(cl, 3)
    ox = np.empty_like(tipx); oy = np.empty_like(tipy)
    for i in range(0, len(tipx), 4000):
        sl = slice(i, i + 4000)
        d = (tipx[sl, None] - cxx[None, :]) ** 2 + ((tipy[sl, None] - cyy[None, :]) * 0.6) ** 2
        j = np.argmin(d, 1)
        ox[sl] = cxx[j] + cll[j]; oy[sl] = cyy[j]
    c = rng.uniform(pull[0], pull[1], tipx.shape)
    return tipx + c * (ox - tipx), tipy + c * 0.7 * (oy - tipy)

def shape_points(x0, yr, tipx, tipy, rng, curl):
    n = len(x0)
    t = np.linspace(0, 1, NP)[None, :]
    side = rng.normal(0, curl, (n, 1))                       # soft sideways bow
    hook = rng.normal(0, curl * 0.8, (n, 1))                 # tip flick
    x = x0[:, None] + (tipx - x0)[:, None] * t ** 1.5 + side * np.sin(np.pi * t) + hook * t ** 3
    y = yr[:, None] + (tipy - yr)[:, None] * (1 - (1 - t) ** 1.15)
    return t, x, y

def ring_strands(W, L, rng):
    n = int(15000 * W)
    x0 = rng.uniform(0, W, n)
    yr = L * (0.03 + 0.52 * rng.beta(1.3, 1.5, n))
    ln = L * rng.uniform(0.28, 0.60, n)
    stray = rng.uniform(0, 1, n) < (0.22 if FUZZY else 0.06)
    ln[stray] *= 1.25
    tipy = np.minimum(yr + ln, L * rng.uniform(0.62 if FUZZY else 0.80, 0.99, n))
    tipx = x0 + rng.normal(0, 0.009 if FUZZY else 0.005, n)
    if FUZZY:   # bigger, looser tufts that lean about, plus lots of loose hairs
        cx, cy = clump(tipx, tipy, W, 0.3 * L, 1.0 * L, 0.028, rng, pull=(0.5, 0.95), lean=0.012)
    else:
        cx, cy = clump(tipx, tipy, W, 0.35 * L, 1.0 * L, 0.017, rng)
    tipx = np.where(stray, tipx + rng.normal(0, 0.016 if FUZZY else 0.008, n), cx); tipy = np.where(stray, tipy, cy)
    tipy = np.clip(tipy, yr + 0.15 * L, L * 0.995)
    t, x, y = shape_points(x0, yr, tipx, tipy, rng, 0.0055 if FUZZY else 0.0022)
    rnd = rng.uniform(0, 1, n)
    h = np.clip((y - yr[:, None]) / L * 1.25 + 0.10 * rnd[:, None], 0, 1)
    r0 = 0.00027 * rng.uniform(0.7, 1.25, n)
    rad = r0[:, None] * (1 - 0.93 * t ** 1.6) * np.minimum(1, 0.35 + t / 0.12)
    return x, y, h, rad, x0, yr, rnd

def core_strands(W, L, rng):
    n = int(150000 * W * L)
    x0 = rng.uniform(0, W, n)
    yr = rng.uniform(-0.06, L, n)
    tipy = yr + rng.uniform(0.04, 0.095, n)
    tipx = x0 + rng.normal(0, 0.005, n)
    tipx, tipy = clump(tipx, tipy, W, -0.02, L + 0.1, 0.02, rng, pull=(0.3, 0.8), lean=0.003)
    tipy = np.maximum(tipy, yr + 0.02)
    t, x, y = shape_points(x0, yr, tipx, tipy, rng, 0.0015)
    rnd = rng.uniform(0, 1, n)
    h = np.clip((y - yr[:, None]) / 0.095 * 0.85 + 0.15 * rnd[:, None], 0, 1)
    r0 = 0.00036 * rng.uniform(0.7, 1.2, n)
    rad = r0[:, None] * (1 - 0.9 * t ** 1.8) * np.minimum(1, 0.4 + t / 0.15)
    return x, y, h, rad, x0, yr, rnd

def emission_mat(name, a, b, c):
    """emission colour = (attr a, attr b, attr c); '@intercept' = root-to-tip of the strand"""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial"); em = nt.nodes.new("ShaderNodeEmission"); cmb = nt.nodes.new("ShaderNodeCombineColor")
    for i, nm in enumerate((a, b, c)):
        if nm == "@intercept":
            hi = nt.nodes.new("ShaderNodeHairInfo"); nt.links.new(hi.outputs["Intercept"], cmb.inputs[i])
        else:
            at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_type = "GEOMETRY"; at.attribute_name = nm
            nt.links.new(at.outputs["Fac"], cmb.inputs[i])
    nt.links.new(cmb.outputs[0], em.inputs["Color"]); nt.links.new(em.outputs[0], out.inputs["Surface"])
    return m

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
    try: sc.render.engine = eng; break
    except TypeError: pass
sc.view_settings.view_transform = "Standard"
sc.render.film_transparent = True
sc.render.filter_size = 1.1
try: sc.eevee.taa_render_samples = 48
except Exception: pass
try: sc.render.hair_type = "STRIP"; sc.render.hair_subdiv = 1
except Exception as e: print("hair settings", e)
wld = bpy.data.worlds.new("w"); sc.world = wld; wld.use_nodes = True
next(n for n in wld.node_tree.nodes if n.type == "BACKGROUND").inputs[1].default_value = 0
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = "ORTHO"; cam.data.clip_start = 0.01; cam.data.clip_end = 100
ims = sc.render.image_settings
try: ims.media_type = "IMAGE"
except Exception: pass
ims.file_format = "OPEN_EXR"; ims.color_mode = "RGBA"; ims.color_depth = "32"
MA = emission_mat("passA", "h", "rnd", "@intercept")
MB = emission_mat("passB", "rootT", "rootC", "rootS")

def bake(name, W, L, RX, RY, strands, T_of_y, seed):
    rng = np.random.default_rng(seed)
    x, y, h, rad, x0, yr, rnd = strands(W, L, rng)
    # wrap in x
    sel_l = x0 < 0.05; sel_r = x0 > W - 0.05
    def ext(a, dx=0.0):
        return np.concatenate([a, a[sel_l] + (dx if dx else 0), a[sel_r] - (dx if dx else 0)])
    x = ext(x, W); y = ext(y); h = ext(h); rad = ext(rad); u0 = ext(x0) / W; yr = ext(yr); rnd = ext(rnd)
    n = x.shape[0]
    cu = bpy.data.hair_curves.new(name); cu.add_curves([NP] * n)
    pos = np.zeros((n, NP, 3), np.float32)
    pos[..., 0] = x / W * RX * PX; pos[..., 1] = -y / L * RY * PX; pos[..., 2] = h * 0.02
    cu.attributes["position"].data.foreach_set("vector", pos.ravel())
    ra = cu.attributes.get("radius") or cu.attributes.new("radius", "FLOAT", "POINT")
    ra.data.foreach_set("value", (rad / W * RX * PX).astype(np.float32).ravel())
    cu.attributes.new("h", "FLOAT", "POINT").data.foreach_set("value", h.astype(np.float32).ravel())
    for nm, val in (("rnd", rnd), ("rootT", (T_of_y(yr) + 0.1) / 1.2),
                    ("rootC", 0.5 + 0.5 * np.cos(2 * np.pi * u0)), ("rootS", 0.5 + 0.5 * np.sin(2 * np.pi * u0))):
        cu.attributes.new(nm, "FLOAT", "CURVE").data.foreach_set("value", np.asarray(val, np.float32))
    ob = bpy.data.objects.new(name, cu); sc.collection.objects.link(ob)
    sc.render.resolution_x, sc.render.resolution_y = RX, RY
    cam.data.ortho_scale = max(RX, RY) * PX
    cam.location = (RX * PX / 2, -RY * PX / 2, 5)
    for tag, mat in (("A", MA), ("B", MB)):
        cu.materials.clear(); cu.materials.append(mat)
        p = os.path.join(OUT, f"{name}_{tag}.exr")
        sc.render.filepath = p; bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(p)
        a = np.empty(RX * RY * 4, np.float32); img.pixels.foreach_get(a)
        np.save(os.path.join(OUT, f"{name}_{tag}.npy"), a.reshape(RY, RX, 4)[::-1].copy())
        bpy.data.images.remove(img); os.remove(p)
    bpy.data.objects.remove(ob); bpy.data.hair_curves.remove(cu)
    print("baked", name, n, "strands", flush=True)

todo_rings = list(range(len(RINGS))) if WHAT in ("all", "rings") else ([] if WHAT == "core" else [int(v) for v in WHAT.split(",")])
for k in todo_rings:
    s0, ln, fl = RINGS[k]
    W = ring_width(k)
    bake(f"ring{k:02d}", W, ln, CELL_W, CELL_H, ring_strands, lambda yr, s0=s0: s0 + yr, 1000 + k)
if WHAT in ("all", "core"):
    L = END_T - T_START
    bake("core", 0.55, L, CORE_TEX, CORE_TEX, core_strands, lambda yr: T_START + yr, 77)
print("done bake")
