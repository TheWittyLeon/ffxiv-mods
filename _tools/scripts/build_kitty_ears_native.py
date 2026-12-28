"""Kitty Ears as real Miqo'te ears (no headband).

For every Miqo'te face (c0701/c0801 f0001-4, f0101-4):
  - delete the vanilla ear flap (face part tagged atr_top)
  - add Toshio's kitty ears as a new mesh on the real ear bones j_mimi_l / j_mimi_r (so they move with emotes)
Vanilla hair 154 gets an earless copy (its atr_top part deleted), which is how 'earless' modded hairs are made too.
Usage: python build_kitty_ears_native.py [models] [pack]
"""
import json, os, shutil, sqlite3, subprocess, sys, zipfile

sys.path.insert(0, os.path.dirname(__file__))
from mtrl_paths import parse, build  # noqa: E402
from hkskel import load as load_hk  # noqa: E402

ROOT = r"E:\custom14mods\Cat Ears Flux"
W = os.path.join(ROOT, "_work", "miqo_face")
OUT = os.path.join(W, "out")
MOD = os.path.join(W, "mod")
SK = os.path.join(ROOT, "_work", "miqo_kitty")
TOSHIO_DB = os.path.join(ROOT, "_work", "toshio", "toshio_notail.db")
TOSHIO_FILES = os.path.join(ROOT, "_work", "toshio", "pmp_notail_hide", "files", "chara", "equipment", "e5035")
CT_DIR = r"E:\custom14mods\_tools\TexTools"
FACES = ["0001", "0002", "0003", "0004", "0101", "0102", "0103", "0104"]
RACES = [("c0701", "male"), ("c0801", "female")]
LALA = [("c1101", "male"), ("c1201", "female")]
EAR_TAG = {"c0701": "atr_top", "c0801": "atr_top", "c1101": "atr_mim", "c1201": "atr_mim"}
SIZES = [("normal", "Normal", 1.0), ("large", "Large (+15%)", 1.15), ("xl", "Extra large (+35%)", 1.35)]
Z_SHIFT = {"c0701": -0.031, "c0801": -0.018, "c1101": 0.0, "c1201": 0.0}      # slide back from the headband spot onto the vanilla ear spot
HAIRS = ["0154"]
TEXN = "chara/human/c0701/obj/face/kittyears/kittyears_n.tex"
TEXM = "chara/human/c0701/obj/face/kittyears/kittyears_m.tex"


def ct(*args):
    r = subprocess.run([os.path.join(CT_DIR, "ConsoleTools.exe"), *args], cwd=CT_DIR, capture_output=True, text=True)
    if "saved" not in r.stdout.lower():
        raise RuntimeError(r.stdout[-600:] + r.stderr[-300:])


def bone(race):
    hk, _ = load_hk(os.path.join(SK, f"{race}.xml"))
    return hk["j_ex_met_a"][1][:3, 3]


def drop_parts(c, attr, only=True, ear_bones_only=False):
    """delete every part carrying the attribute; later parts of that mesh move up so numbering stays gapless"""
    n = 0
    for mesh, part in c.execute("select mesh,part from parts order by mesh, part desc").fetchall():
        attrs = (c.execute("select attributes from parts where mesh=? and part=?", (mesh, part)).fetchone()[0] or "").split(",")
        if attr not in attrs or (only and [x for x in attrs if x and x != attr]):
            continue      # parts that also carry a facial-feature tag (atr_fv_*) are optional extras: left alone
        if ear_bones_only and mimi_share(c, mesh, part) < 0.5:
            continue      # tagged like ears but not moved by the ear bones: not ears, keep
        for t in ("vertices", "indices", "shape_vertices", "parts"):
            c.execute(f"delete from {t} where mesh=? and part=?", (mesh, part))
        for p in [r[0] for r in c.execute("select part from parts where mesh=? and part>? order by part", (mesh, part))]:
            for t in ("vertices", "indices", "shape_vertices", "parts"):
                c.execute(f"update {t} set part=? where mesh=? and part=?", (p - 1, mesh, p))
            c.execute("update parts set name=? where mesh=? and part=?", (f"Part {p - 1}", mesh, p - 1))
        n += 1
    # a mesh left with no parts is removed and later meshes move up
    for (mesh,) in c.execute("select mesh from meshes order by mesh desc").fetchall():
        if c.execute("select count(*) from parts where mesh=?", (mesh,)).fetchone()[0]:
            continue
        c.execute("delete from meshes where mesh=?", (mesh,)); c.execute("delete from bones where mesh=?", (mesh,))
        for (m2,) in c.execute("select mesh from meshes where mesh>? order by mesh", (mesh,)).fetchall():
            for t in ("vertices", "indices", "shape_vertices", "parts", "bones", "meshes"):
                c.execute(f"update {t} set mesh=? where mesh=?", (m2 - 1, m2))
            c.execute("update meshes set name=? where mesh=?", (f"Group {m2 - 1}", m2 - 1))
    return n


def mimi_share(c, mesh, part):
    ids = [r[0] for r in c.execute("select bone_id from bones where mesh=? and name like 'j_mimi%'", (mesh,))]
    tot = ear = 0.0
    for row in c.execute("select bone_1_id,bone_1_weight,bone_2_id,bone_2_weight,bone_3_id,bone_3_weight,bone_4_id,bone_4_weight from vertices where mesh=? and part=?", (mesh, part)):
        for b, w in zip(row[0::2], row[1::2]):
            if w:
                tot += w; ear += w if b in ids else 0
    return ear / tot if tot else 0.0


def mats_per_mesh(c):
    """ConsoleTools /wrap gives mesh i the i-th material row, ignoring meshes.material_id.
    So rewrite the table with exactly one row per mesh, in mesh order."""
    rows = {r[0]: r[1:] for r in c.execute("select * from materials")}
    order = c.execute("select mesh,material_id from meshes order by mesh").fetchall()
    c.execute("delete from materials")
    for mesh, mid in order:
        c.execute("insert into materials values (?,?,?,?,?,?,?)", (mesh, *rows[mid]))
        c.execute("update meshes set material_id=? where mesh=?", (mesh, mesh))


def mesh_mats(path):
    from mdl_xform import Mdl
    m = Mdl(path); names = [x for x in m.strings() if x.endswith(".mtrl")]
    return [(names[me["mat"]], me["vc"]) for me in m.meshes]


def expected(c):
    return [r[0] for r in c.execute("select m.name from meshes g join materials m on m.material_id=g.material_id order by g.mesh")]


def verify(out_mdl, exp):
    got = [x[0] for x in mesh_mats(out_mdl)]
    assert got == exp, (out_mdl, exp, got)


def full_mat_names(c):
    for mid, name in c.execute("select material_id,name from materials").fetchall():
        if not name.startswith("/"):
            c.execute("update materials set name=? where material_id=?", (f"/{name}.mtrl", mid))


def face(race, fid, size, extra):
    game = f"chara/human/{race}/obj/face/f{fid}/model/{race}f{fid}_fac.mdl"
    src_mdl = os.path.join(W, f"{race}f{fid}_fac.mdl")
    base_db = os.path.join(W, f"{race}f{fid}.db")
    if not os.path.exists(src_mdl):
        ct("/extract", game, src_mdl)
    if not os.path.exists(base_db):
        ct("/unwrap", src_mdl, base_db, game)
    db = os.path.join(OUT, f"{race}f{fid}_{size}.db")
    shutil.copyfile(base_db, db)
    c = sqlite3.connect(db)
    assert drop_parts(c, EAR_TAG[race]) >= 1, "expected an ear part"
    full_mat_names(c)
    mesh = c.execute("select max(mesh) from meshes").fetchone()[0] + 1
    mat = c.execute("select max(material_id) from materials").fetchone()[0] + 1
    c.execute("insert into materials(material_id,name) values(?,?)", (mat, f"/mt_{race}f{fid}_etc_k.mtrl"))
    c.execute("insert into meshes(mesh,model,material_id,name,type) values(?,?,?,?,?)", (mesh, 0, mat, f"Group {mesh}", "Standard"))
    c.execute("insert into parts(mesh,part,name,attributes) values(?,?,?,?)", (mesh, 0, "Part 0", EAR_TAG[race]))   # same tag as vanilla ears, so hats that hide ears hide these too
    for bid, name in ((0, "j_mimi_l"), (1, "j_kao"), (2, "j_mimi_r")):      # same ids as j_ex_met_a / j_kao / j_ex_met_b in the source
        c.execute("insert into bones(mesh,bone_id,name) values(?,?,?)", (mesh, bid, name))
    t = sqlite3.connect(TOSHIO_DB)
    cols = [r[1] for r in t.execute("pragma table_info(vertices)")]
    ix, iy, iz = cols.index("position_x"), cols.index("position_y"), cols.index("position_z")
    src = bone("c1101")
    dst = src.copy() if race in ("c1101", "c1201") else bone(race).copy()      # the source ears are already fitted to the Lalafell head
    s = dst[0] / src[0] * extra
    dst[2] += Z_SHIFT[race]
    for v in t.execute("select * from vertices where mesh=0 order by vertex_id"):
        v = list(v); v[0] = mesh; v[1] = 0
        side = 1 if v[ix] >= 0 else -1
        v[ix] = side * dst[0] + (v[ix] - side * src[0]) * s
        v[iy] = dst[1] + (v[iy] - src[1]) * s
        v[iz] = dst[2] + (v[iz] - src[2]) * s
        c.execute(f"insert into vertices values({','.join('?' * len(v))})", v)
    for r in t.execute("select index_id,vertex_id from indices where mesh=0 order by index_id"):
        c.execute("insert into indices(mesh,part,index_id,vertex_id) values(?,?,?,?)", (mesh, 0, r[0], r[1]))
    exp = expected(c); mats_per_mesh(c)
    c.commit(); c.close()
    out = os.path.join(OUT, size, f"{race}f{fid}_fac.mdl")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    ct("/wrap", db, out, game, "/mats")
    verify(out, exp)
    return out


def hair(race, hid):
    game = f"chara/human/{race}/obj/hair/h{hid}/model/{race}h{hid}_hir.mdl"
    src_mdl = os.path.join(W, "hairs", f"{race}h{hid}_hir.mdl")
    base_db = os.path.join(W, "hairs", f"{race}h{hid}.db")
    done = os.path.join(OUT, "hair", f"{race}h{hid}_hir.mdl")
    if os.path.exists(done) and os.path.getsize(done) > 0:
        return race, hid, 1
    if os.path.exists(base_db) and os.path.getsize(base_db) < 20000:
        os.remove(base_db)
    if not os.path.exists(base_db):
        ct("/unwrap", src_mdl, base_db, game)
    db = os.path.join(OUT, f"{race}h{hid}_earless.db")
    shutil.copyfile(base_db, db)
    c = sqlite3.connect(db)
    n = drop_parts(c, "atr_top", only=False, ear_bones_only=True); full_mat_names(c); exp = expected(c); mats_per_mesh(c); c.commit(); c.close()
    out = os.path.join(OUT, "hair", f"{race}h{hid}_hir.mdl")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    if n:
        ct("/wrap", db, out, game, "/mats")
        verify(out, exp)
    os.remove(db)
    return race, hid, n


def all_hairs():
    return sorted((f[:5], f[6:10]) for f in os.listdir(os.path.join(W, "hairs")) if f.endswith("_hir.mdl"))


def models():
    os.makedirs(OUT, exist_ok=True)
    from concurrent.futures import ThreadPoolExecutor
    def safe(a):
        try:
            return hair(*a)
        except Exception as e:
            return a[0], a[1], "FAILED " + str(e)[-200:].replace("\n", " ")
    with ThreadPoolExecutor(1) as ex:      # ConsoleTools is not safe to run several at once
        res = list(ex.map(safe, all_hairs()))
    json.dump(res, open(os.path.join(OUT, "hair_report.json"), "w"))
    print("hairs done:", sum(1 for r in res if isinstance(r[2], int) and r[2]), "no ears found:", [r[:2] for r in res if r[2] == 0], "failed:", [r for r in res if isinstance(r[2], str)])
    for race, _ in RACES + LALA:
        for size, _, extra in SIZES:
            for fid in FACES:
                face(race, fid, size, extra)
            print("faces", race, size)


def put(src, game, folder, files):
    rel = os.path.join(folder, *game.split("/"))
    os.makedirs(os.path.dirname(os.path.join(MOD, rel)), exist_ok=True)
    if not os.path.exists(os.path.join(MOD, rel)):
        shutil.copyfile(src, os.path.join(MOD, rel))
    files[game] = rel


SKL = os.path.join(W, "skl")     # vanilla base skeletons (xml), base phyb and headband phyb files
PHYS_SRC = {
    "miqo": [("Vanilla body physics", {"c0701": os.path.join(SKL, "phy_c0701b0001.phyb"), "c0801": os.path.join(SKL, "phy_c0801b0001.phyb")})] + [
        (f"With TBSE-X IVCS2: {n}", {"c0701": os.path.join(r"F:\dpenumbra\The Body SE-X IVCS2 V1_1_1\p3\body physics (best at 60fps)", n, r"chara\human\c0701\skeleton\base\b0001\phy_c0701b0001.phyb"),
                                     "c0801": os.path.join(SKL, "phy_c0801b0001.phyb")})
        for n in ("weak + flaccid physics", "weak + erect physics (will override ivcs animations)", "medium + flaccid physics", "medium + erect physics (will override ivcs animations)",
                  "strong + flaccid physics", "strong + erect physics (will override ivcs animations)")],
    "lala": [("Vanilla body physics", {"c1101": os.path.join(SKL, "phy_c1101b0001.phyb"), "c1201": os.path.join(SKL, "phy_c1201b0001.phyb")})] + [
        (f"With [IVCS] FluxHD2: {n}", {"c1101": rf"F:\dpenumbra\[IVCS] FluxHD2\common\{i}\phy_c1101b0001.phyb", "c1201": rf"F:\dpenumbra\[IVCS] FluxHD2\common\{i}\phy_c1101b0001.phyb"})
        for i, n in ((1, "Simple (Butt + Breasts)"), (2, "Simple + Genitalia"), (3, "Simple + Tail"), (4, "Full"))],
}


def ear_rot(race):
    """rotation taking headband-ear-bone local vectors into real-ear-bone local vectors"""
    hb, _ = load_hk(os.path.join(SKL, f"{race}b.xml"))
    hm, _ = load_hk(os.path.join(SK, ("c1101" if race == "c1201" else race) + ".xml"))
    return {m: hb[e][1][:3, :3].T @ hm[m][1][:3, :3] for e, m in (("j_mimi_l", "j_ex_met_a"), ("j_mimi_r", "j_ex_met_b"))}


def physics_group(key, title):
    import phyb_ears
    opts = [{"Name": "Off", "Description": "", "Files": {}, "FileSwaps": {}, "Manipulations": []}]
    for i, (name, srcs) in enumerate(PHYS_SRC[key]):
        files = {}
        for race, src in srcs.items():
            donor = open(os.path.join(SKL, f"phy_{'c1101' if race == 'c1201' else race}m5035.phyb"), "rb").read()
            new = phyb_ears.add_ears(open(src, "rb").read(), donor, {"j_ex_met_a": "j_mimi_l", "j_ex_met_b": "j_mimi_r"}, ear_rot(race))
            chk = phyb_ears.describe(new); old = phyb_ears.describe(open(src, "rb").read())
            assert chk[:-1] == old and chk[-1] == [["j_mimi_l", ""], ["j_mimi_r", ""]], (src, chk[-1])
            tmp = os.path.join(OUT, "phyb", key, str(i), f"phy_{race}b0001.phyb")
            os.makedirs(os.path.dirname(tmp), exist_ok=True); open(tmp, "wb").write(new)
            put(tmp, f"chara/human/{race}/skeleton/base/b0001/phy_{race}b0001.phyb", os.path.join("physics", key, str(i)), files)
        opts.append({"Name": name, "Description": "", "Files": files, "FileSwaps": {}, "Manipulations": []})
    return {"Name": title, "Description": "EXPERIMENTAL. Gives the real ear bones the bounce of the headband version by adding an ear entry to the body physics file. "
            "That file is also replaced by body mods, so pick the entry that matches the body physics option you use in that mod (this pack needs the higher priority).",
            "Priority": 0, "Type": "Single", "DefaultSettings": 0, "Options": opts}


def shading_group():
    import numpy as np
    from PIL import Image
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tail"))
    from build_tail_collection import png_to_tex
    D = r"E:\custom14mods\_downloads\fbx"
    n = np.array(Image.open(os.path.join(D, "toshio_norm.png")).convert("RGBA")).astype(np.float32)
    m = np.array(Image.open(os.path.join(D, "toshio_mask.png")).convert("RGBA")).astype(np.float32)
    hl = n[..., 2] / 255.0
    T = os.path.join(OUT, "shade"); os.makedirs(T, exist_ok=True)
    opts = [{"Name": "A - same as the headband pack", "Description": "Inner ear uses the highlight colour.", "Files": {}, "FileSwaps": {}, "Manipulations": []}]
    for tag, name, desc, nb, ma in (
            ("b", "B - hair colour, dark inner ear", "Whole ear uses the hair colour; the inner ear is darkened.", np.zeros_like(hl), m[..., 3] * (1 - 0.8 * hl)),
            ("c", "C - hair colour, lightly shaded inner ear", "Whole ear uses the hair colour; the inner ear is slightly darker.", np.zeros_like(hl), m[..., 3] * (1 - 0.4 * hl)),
            ("e", "E - headband colours, shaded inner ear", "Same colours as A, with the inner ear darkened to stand in for the missing shadow.", hl, m[..., 3] * (1 - 0.5 * hl)),
            ("f", "F - headband colours, dark inner ear", "Same colours as A, with the inner ear darkened strongly.", hl, m[..., 3] * (1 - 0.85 * hl)),
            ("d", "D - colours swapped", "Hair and highlight colours trade places.", 1 - hl, m[..., 3])):
        n2 = n.copy(); n2[..., 2] = nb * 255; m2 = m.copy(); m2[..., 3] = ma
        files = {}
        for arr, suffix, game in ((n2, "n", TEXN), (m2, "m", TEXM)):
            png = os.path.join(T, f"ears_{tag}_{suffix}.png"); tex = os.path.join(T, f"ears_{tag}_{suffix}.tex")
            Image.fromarray(arr.clip(0, 255).astype(np.uint8), "RGBA").save(png); png_to_tex(png, tex)
            put(tex, game, os.path.join("shading", tag), files)
        opts.append({"Name": name, "Description": desc, "Files": files, "FileSwaps": {}, "Manipulations": []})
    return {"Name": "Inner ear colouring", "Description": "The game colours ears inside a face model differently from a headband. Try these to find the one that looks right on your character.",
            "Priority": 0, "Type": "Single", "DefaultSettings": 0, "Options": opts}


def pack():
    if os.path.exists(MOD):
        shutil.rmtree(MOD)
    os.makedirs(os.path.join(MOD, "base"))
    default = {}
    m = parse(open(os.path.join(TOSHIO_FILES, "material", "v0001", "mt_c0101e5035_met_b.mtrl"), "rb").read())
    mt = os.path.join(OUT, "kittyears.mtrl"); open(mt, "wb").write(build(m, [TEXN, TEXM]))
    put(os.path.join(TOSHIO_FILES, "texture", "v01_c0101e5035_met_b_n.tex"), TEXN, "base", default)
    put(os.path.join(TOSHIO_FILES, "texture", "v01_c0101e5035_met_b_m.tex"), TEXM, "base", default)
    shutil.copyfile(mt, os.path.join(MOD, "base", "kittyears.mtrl"))
    for race, _ in RACES + LALA:
        for fid in FACES:
            default[f"chara/human/{race}/obj/face/f{fid}/material/mt_{race}f{fid}_etc_k.mtrl"] = os.path.join("base", "kittyears.mtrl")
    json.dump({"Name": "", "Description": "", "Files": default, "FileSwaps": {}, "Manipulations": []},
              open(os.path.join(MOD, "default_mod.json"), "w", encoding="utf-8"), indent=2)

    def ear_group(name, races, folder, desc):
        opts = []
        for size, label, _ in SIZES:
            files = {}
            for race, _s in races:
                for fid in FACES:
                    put(os.path.join(OUT, size, f"{race}f{fid}_fac.mdl"), f"chara/human/{race}/obj/face/f{fid}/model/{race}f{fid}_fac.mdl", os.path.join(folder, size), files)
            opts.append({"Name": label, "Description": "", "Files": files, "FileSwaps": {}, "Manipulations": []})
        opts.append({"Name": "Off (vanilla ears)", "Description": "", "Files": {}, "FileSwaps": {}, "Manipulations": []})
        return {"Name": name, "Description": desc, "Priority": 0, "Type": "Single", "DefaultSettings": 0, "Options": opts}
    g1 = ear_group("Miqo'te ears", RACES, "ears miqo", "Kitty ears on every male and female Miqo'te face, on the real ear bones. The vanilla ear flap is removed. Use earless hairstyles with it (see the hairstyle group).")
    g2 = ear_group("Lalafell ears", LALA, "ears lala", "Kitty ears instead of the pointed ears on every male and female Lalafell face, on the real ear bones. Works with every hairstyle.")
    report = json.load(open(os.path.join(OUT, "hair_report.json")))
    good = [(r, h) for r, h, n in report if isinstance(n, int) and n and os.path.exists(os.path.join(OUT, "hair", f"{r}h{h}_hir.mdl"))]

    def hair_files(sel):
        files = {}
        for race, hid in good:
            if sel(race, hid):
                put(os.path.join(OUT, "hair", f"{race}h{hid}_hir.mdl"), f"chara/human/{race}/obj/hair/h{hid}/model/{race}h{hid}_hir.mdl", "hair", files)
        return files
    MIDH = os.path.join(OUT, "midhair")

    def smooth_files(sel):
        """Midlander-based model where one exists (no ear cutouts), else the earless Miqo'te one"""
        files = {}; n = 0
        for race, hid in good:
            if not sel(race, hid):
                continue
            game = f"chara/human/{race}/obj/hair/h{hid}/model/{race}h{hid}_hir.mdl"
            m = os.path.join(MIDH, f"{race}h{hid}_hir.mdl")
            if os.path.exists(m) and os.path.getsize(m):
                put(m, game, "hair smooth", files); n += 1
            else:
                put(os.path.join(OUT, "hair", f"{race}h{hid}_hir.mdl"), game, "hair", files)
        return files, n
    modded = {("c0701", "0105"), ("c0701", "0183"), ("c0801", "0183")}       # replaced by Leon's BLXSS Frey / Night (they have their own Earless option)
    smooth = smooth_files(lambda r, h: (r, h) not in modded); smooth_all = smooth_files(lambda r, h: True)
    all_but = hair_files(lambda r, h: (r, h) not in modded)
    g3 = {"Name": "Earless Miqo'te hairstyles", "Description": "Every Miqo'te hairstyle carries its own vanilla ears, so they are removed here. Modded hairstyles are not covered: pick their own 'Earless' option.",
          "Priority": 0, "Type": "Single", "DefaultSettings": 0, "Options": [
              {"Name": "No ear cutouts, except 105 (male) and 183", "Description": f"{smooth[1]} hairstyles use the Midlander version of the same style, fitted to the Miqo'te head, so there are no ear cutouts. Styles that only Miqo'te have keep the plain earless version.", "Files": smooth[0], "FileSwaps": {}, "Manipulations": []},
              {"Name": "No ear cutouts, all vanilla hairstyles", "Description": "", "Files": smooth_all[0], "FileSwaps": {}, "Manipulations": []},
              {"Name": f"Cutouts kept: all except 105 (male) and 183 ({len(all_but)} files)", "Description": "For use with BLXSS Frey (105) and Night (183), which bring their own Earless option.", "Files": all_but, "FileSwaps": {}, "Manipulations": []},
              {"Name": f"Cutouts kept: all vanilla hairstyles ({len(good)} files)", "Description": "", "Files": hair_files(lambda r, h: True), "FileSwaps": {}, "Manipulations": []},
              {"Name": "Cutouts kept: only hair 154", "Description": "", "Files": hair_files(lambda r, h: h == "0154"), "FileSwaps": {}, "Manipulations": []},
              {"Name": "None", "Description": "", "Files": {}, "FileSwaps": {}, "Manipulations": []}]}
    lfiles = {}; lsafe = {}
    for race, hid, r in json.load(open(os.path.join(MIDH, "report_lala.json"))):
        m = os.path.join(MIDH, f"{race}h{hid}_hir.mdl")
        if isinstance(r, list) and r[-1] >= 0.6 and os.path.exists(m):
            put(m, f"chara/human/{race}/obj/hair/h{hid}/model/{race}h{hid}_hir.mdl", "hair smooth", lfiles)
            if r[-1] >= 0.8:
                lsafe[f"chara/human/{race}/obj/hair/h{hid}/model/{race}h{hid}_hir.mdl"] = lfiles[f"chara/human/{race}/obj/hair/h{hid}/model/{race}h{hid}_hir.mdl"]
    g3l = {"Name": "Lalafell hairstyles without ear cutouts", "Description": "Vanilla Lalafell hair is cut around the pointed ears. This swaps each style that Midlanders also have for the Midlander version, moulded onto the Lalafell one, so the cutouts are filled. Lalafell-only styles are unchanged.",
           "Priority": 0, "Type": "Single", "DefaultSettings": 0, "Options": [
               {"Name": f"On, close matches only ({len(lsafe)} hairstyles)", "Description": "Styles where the Midlander and Lalafell versions line up almost everywhere.", "Files": lsafe, "FileSwaps": {}, "Manipulations": []},
               {"Name": f"On, all shared styles ({len(lfiles)} hairstyles)", "Description": "Also includes styles where the two versions differ more, so a few may look slightly off.", "Files": lfiles, "FileSwaps": {}, "Manipulations": []},
               {"Name": "Off", "Description": "", "Files": {}, "FileSwaps": {}, "Manipulations": []}]}
    for i, g in enumerate((g1, g2, g3, g3l, shading_group(), physics_group("miqo", "Ear physics - Miqo'te"), physics_group("lala", "Ear physics - Lalafell")), 1):
        json.dump(g, open(os.path.join(MOD, f"group_{i:03d}_{g['Name'].lower().replace(chr(39), '')}.json"), "w", encoding="utf-8"), indent=2)
    meta = {"FileVersion": 3, "Name": "Kitty Ears - real ears (Miqo'te + Lalafell)", "Author": "Toshio (ears), fitted to Miqo'te and Lalafell faces for Leon",
            "Description": ("Replaces the ears of Miqo'te and Lalafell (male and female) with the ears from 'toshio kitty ears and tail v1.1' (Toshio, ko-fi.com/toshiodoshio). "
                            "No headband needed; the ears sit on the real ear bones, so they move with emotes, and hats that hide ears hide them. Personal use only.\n\n"
                            "Miqo'te: each hairstyle carries its own vanilla ears, so the pack includes earless versions of the vanilla hairstyles. "
                            "Modded hairs need their own 'Earless' option (BLXSS Night and Frey have one).\n"
                            "Lalafell: works with every hairstyle. Turn off the headband pack's 'Hide your own ears' if you use both."),
            "Version": "1.4.0", "Website": "https://ko-fi.com/toshiodoshio", "ModTags": ["Miqo'te", "Lalafell", "Ears"]}
    json.dump(meta, open(os.path.join(MOD, "meta.json"), "w", encoding="utf-8"), indent=2)
    pmp = os.path.join(ROOT, "Kitty Ears - real ears (Miqote + Lalafell).pmp")
    with zipfile.ZipFile(pmp, "w", zipfile.ZIP_DEFLATED) as z:
        for dp, _, fs in os.walk(MOD):
            for f in fs:
                full = os.path.join(dp, f)
                z.write(full, os.path.relpath(full, MOD))
    print("built", pmp, os.path.getsize(pmp), "hairs", len(good))


if __name__ == "__main__":
    for s in sys.argv[1:] or ["models", "pack"]:
        {"models": models, "pack": pack}[s]()
