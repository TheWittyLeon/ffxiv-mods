"""Assemble 'Tail Collection' : our custom tails (4 shapes x Sleek/Fuzzy fur, 9 patterns) + Catcraft!'s Furrine Tail
(3 shapes, 12 patterns) for Miqo'te (Tail 3) and FluxHD2 Lalafell (The Emperor's New Earrings, a0053).

Inputs : Tails\\_work\\mdl\\ours_<shape>_<style>.mdl  (c0801, from tail_export_db.py + ConsoleTools /wrap)
         Tails\\_work\\tex3, tex3_fuzzy              (PNG textures from tail_textures3.py)
         Furrine Tail Flux\\_source and \\_work\\ported (Furrine originals and their Lalafell ports)
Usage  : python build_tail_collection.py [textures] [models] [pack]     (no args = all three)
"""
import json, os, shutil, struct, subprocess, sys, zipfile

import numpy as np

SCRIPTS = r"E:\custom14mods\_tools\scripts"
sys.path.insert(0, SCRIPTS)
from mdl_xform import Mdl  # noqa: E402
from mtrl_paths import parse, build  # noqa: E402
from port_tail_flux import tt_world, fit, IVCS_XML  # noqa: E402
from hkskel import load as load_hk  # noqa: E402
import tail_pose  # noqa: E402

ROOT = r"E:\custom14mods\Tails"
WORK = os.path.join(ROOT, "_work")
MOD = os.path.join(ROOT, "mod")
FUR = r"E:\custom14mods\Furrine Tail Flux"
FSRC = os.path.join(FUR, "_source")
TEXCONV = r"E:\custom14mods\_tools\TexTools\converters\texconv.exe"
TEXGAME = os.path.join(WORK, "texgame")
MDLGAME = os.path.join(WORK, "mdlgame")

TEX = "chara/human/c0801/obj/tail/t0003/texture/tailpack_{}.tex"
SHAPES = [("fluffy", "Fluffy"), ("slim", "Slim"), ("bigtip", "Big tip"), ("puff", "Puff")]
STYLES = [("sleek", "Sleek", "e"), ("fuzzy", "Fuzzy", "f")]
PATTERNS = [("tipped", "Tipped"), ("solid", "Solid"), ("ringed", "Ringed"), ("tiger", "Tiger"), ("leopard", "Leopard"),
            ("tabby", "Tabby"), ("calico", "Calico"), ("starry", "Starry"), ("socks", "Fox belly")]
FSHAPES = [("fluffy", "Fluffy"), ("thin", "Thin"), ("thin with big tip", "Thin with BIG tip")]
POSES = [("relaxed", "relaxed hang (IVCS, moving)", (40, 10, -25, -45, -40)), ("perky", "perky curl (IVCS, moving)", (30, 0, -30, -40, -30)),
         ("straight", "straight back (IVCS, moving)", None), ("rigid", "relaxed hang (no IVCS, static)", (40, 10, -25, -45, -40))]
FPOSE_DIR = {"relaxed": "_relaxed", "perky": "_perky", "straight": "", "rigid": "_rigid"}
MIQO = {"female": ("c0801", "Female"), "male": ("c0701", "Male")}
LALA = {"female": ("c1201", "Female"), "male": ("c1101", "Male")}


# ---------------------------------------------------------------- textures
def png_to_tex(png, tex, size=None):
    """PNG -> BC7 .tex with a full mip chain (texconv makes the DDS, we swap the header)."""
    os.makedirs(os.path.dirname(tex), exist_ok=True)
    tmp = os.path.join(TEXGAME, "_dds"); os.makedirs(tmp, exist_ok=True)
    extra = ["-w", str(size), "-h", str(size)] if size else []
    subprocess.run([TEXCONV, "-nologo", "-y", "-f", "BC7_UNORM", "-m", "0", *extra, "-o", tmp, png], check=True, stdout=subprocess.DEVNULL)
    dds = open(os.path.join(tmp, os.path.splitext(os.path.basename(png))[0] + ".dds"), "rb").read()
    assert dds[:4] == b"DDS " and dds[84:88] == b"DX10" and struct.unpack_from("<I", dds, 128)[0] == 98
    h, w = struct.unpack_from("<II", dds, 12)
    data = dds[148:]
    offs, o, mw, mh = [], 80, w, h
    while mw >= 4 and mh >= 4 and len(offs) < 13:          # stop at 4x4, the smallest whole BC7 block
        offs.append(o); o += (mw // 4) * (mh // 4) * 16; mw //= 2; mh //= 2
    hdr = struct.pack("<IIHHHBB", 0x00800000, 0x6432, w, h, 1, len(offs), 0) + struct.pack("<3I", 0, 1, 2)
    hdr += struct.pack("<13I", *(offs + [0] * (13 - len(offs))))
    open(tex, "wb").write(hdr + data[:o - 80])


def textures():
    jobs = [("tex3/core_s.png", "core_s"), ("tex3/ring_s.png", "sleek_s"), ("tex3_fuzzy/ring_s.png", "fuzzy_s")]
    for p, _ in PATTERNS:
        jobs += [(f"tex3/core_n_{p}.png", f"core_n_{p}"), (f"tex3/ring_n_{p}.png", f"sleek_n_{p}"), (f"tex3_fuzzy/ring_n_{p}.png", f"fuzzy_n_{p}")]
    only_light = "light" in sys.argv
    for src, name in jobs:
        if not only_light:
            png_to_tex(os.path.join(WORK, *src.split("/")), os.path.join(TEXGAME, name + ".tex"))
        # light copies for syncing: fur 2K, core 1K
        lt = name[:-2] + "_lt_s" if name.endswith("_s") else name.replace("_n_", "_lt_n_", 1)
        png_to_tex(os.path.join(WORK, *src.split("/")), os.path.join(TEXGAME, lt + ".tex"), 1024 if name.startswith("core") else 2048)
        print("tex", name, lt, os.path.getsize(os.path.join(TEXGAME, lt + ".tex")))
    shutil.rmtree(os.path.join(TEXGAME, "_dds"), ignore_errors=True)


# ---------------------------------------------------------------- models
def swap_mats(m, pairs):
    for old, new in pairs:
        m.replace_string(old, new)


def models():
    if os.path.exists(MDLGAME):
        shutil.rmtree(MDLGAME)
    src_w = tt_world("c0801")
    for shape, _ in SHAPES:
        for style, _, ring in STYLES:
            src = os.path.join(WORK, "mdl", f"ours_{shape}_{style}.mdl")
            tag = f"{shape}_{style}"
            # Miqo'te female: as built
            d = os.path.join(MDLGAME, "miqo_female"); os.makedirs(d, exist_ok=True)
            shutil.copyfile(src, os.path.join(d, tag + ".mdl"))
            # Miqo'te male: refit onto the male tail bones
            dst_w = tt_world("c0701")
            M, R, s = fit(src_w["n_sippo_a"], src_w["n_sippo_b"], dst_w["n_sippo_a"], dst_w["n_sippo_b"])
            m = Mdl(src); m.transform(M.tolist(), R.tolist())
            swap_mats(m, [("/mt_c0801t0003_d.mtrl", "/mt_c0701t0003_d.mtrl"), (f"/mt_c0801t0003_{ring}.mtrl", f"/mt_c0701t0003_{ring}.mtrl")])
            d = os.path.join(MDLGAME, "miqo_male"); os.makedirs(d, exist_ok=True); m.save(os.path.join(d, tag + ".mdl"))
            # Lalafell: refit onto the IVCS FluxHD2 tail chain, then bake resting poses
            for sex, (race, _) in LALA.items():
                hk, _x = load_hk(IVCS_XML.format(race=race))
                M, R, s = fit(src_w["n_sippo_a"], src_w["n_sippo_b"], hk["n_sippo_a"][1][:3, 3], hk["n_sippo_b"][1][:3, 3])
                m = Mdl(src); m.transform(M.tolist(), R.tolist())
                new_ring = {"e": "d", "f": "e"}[ring]
                swap_mats(m, [("/mt_c0801t0003_d.mtrl", f"/mt_{race}a0053_c.mtrl"), (f"/mt_c0801t0003_{ring}.mtrl", f"/mt_{race}a0053_{new_ring}.mtrl")])
                d = os.path.join(MDLGAME, f"lala_{sex}"); os.makedirs(d, exist_ok=True)
                straight = os.path.join(d, f"{tag}_straight.mdl"); m.save(straight)
                for pose, _, ang in POSES:
                    if ang is None:
                        continue
                    out = os.path.join(d, f"{tag}_{pose}.mdl")
                    tail_pose.apply(straight, out, race, list(ang))
                    if pose == "rigid":
                        r = Mdl(out); assert r.strings()[0] == "j_kosi"; r.rigid(0); r.save(out)
            print("models", tag, "scale to lala", round(s, 3))


# ---------------------------------------------------------------- pack
def put(src, game, folder, files):
    rel = os.path.join(folder, *game.split("/"))
    dest = os.path.join(MOD, rel)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.copyfile(src, dest)
    files[game] = rel


def option(name, files=None, manips=(), desc=""):
    return {"Name": name, "Description": desc, "Files": files or {}, "FileSwaps": {}, "Manipulations": list(manips)}


def pack():
    if os.path.exists(MOD):
        shutil.rmtree(MOD)
    os.makedirs(MOD)
    tmp = os.path.join(WORK, "mtrl"); os.makedirs(tmp, exist_ok=True)
    base_b = parse(open(os.path.join(FSRC, r"common\1\mt_c0801t0003_b.mtrl"), "rb").read())
    base_c = parse(open(os.path.join(FSRC, r"common\2\mt_c0701t0003_c.mtrl"), "rb").read())

    def mtrl(name, template, n, s):
        out = os.path.join(tmp, name)
        open(out, "wb").write(build(template, [TEX.format(n), TEX.format(s)]))
        return out
    default = {}
    # materials: letter -> (template, normal tex, mask tex).  Furrine keeps b/c on Miqo'te and a/b on Lalafell (as in the earlier port).
    mats = {"furrine_core": (base_b, "furrine_b_n", "furrine_b_s"), "furrine_fur": (base_c, "furrine_c_n", "furrine_c_s"),
            "core": (base_b, "core_n", "core_s"), "sleek": (base_c, "sleek_n", "sleek_s"), "fuzzy": (base_c, "fuzzy_n", "fuzzy_s")}
    miqo_letters = {"furrine_core": "b", "furrine_fur": "c", "core": "d", "sleek": "e", "fuzzy": "f"}
    lala_letters = {"furrine_core": "a", "furrine_fur": "b", "core": "c", "sleek": "d", "fuzzy": "e"}
    for key, (tpl, n, s) in mats.items():
        for race, _ in MIQO.values():
            nm = f"mt_{race}t0003_{miqo_letters[key]}.mtrl"
            put(mtrl(nm, tpl, n, s), f"chara/human/{race}/obj/tail/t0003/material/v0001/{nm}", "base", default)
        for race, _ in LALA.values():
            nm = f"mt_{race}a0053_{lala_letters[key]}.mtrl"
            put(mtrl(nm, tpl, n, s), f"chara/accessory/a0053/material/v0001/{nm}", "base", default)
    # textures that never change with the pattern
    for name in ("core_s", "sleek_s", "fuzzy_s", "core_lt_s", "sleek_lt_s", "fuzzy_lt_s"):
        put(os.path.join(TEXGAME, name + ".tex"), TEX.format(name), "base", default)
    fmeta = json.load(open(os.path.join(FSRC, "meta.json"), encoding="utf-8-sig"))
    fgroups = {g["Name"]: g for g in fmeta["Groups"]}
    for game, rel in fgroups["install"]["Options"][0]["Files"].items():
        if game.endswith(".tex"):
            put(os.path.join(FSRC, rel), TEX.format("furrine_" + game.rsplit("_etc_", 1)[1][:-4]), "base", default)
    json.dump({"Name": "", "Description": "", "Files": default, "FileSwaps": {}, "Manipulations": []},
              open(os.path.join(MOD, "default_mod.json"), "w", encoding="utf-8"), indent=2)

    groups = []
    # ---- Miqo'te
    for sex, (race, gender) in MIQO.items():
        game = f"chara/human/{race}/obj/tail/t0003/model/{race}t0003_til.mdl"
        opts = []
        for shape, sl in SHAPES:
            for style, stl, _ in STYLES:
                f = {}; put(os.path.join(MDLGAME, f"miqo_{sex}", f"{shape}_{style}.mdl"), game, os.path.join(f"miqo {sex}", f"{shape} {style}"), f)
                opts.append(option(f"{sl} - {stl}", f))
        for folder, label in FSHAPES:
            f = {}; put(os.path.join(FSRC, f"{sex} tail 3", folder, *game.split("/")), game, os.path.join(f"miqo {sex}", f"furrine {folder}"), f)
            opts.append(option(f"Furrine {label}", f))
        opts.append(option("Off (vanilla Tail 3)"))
        groups.append({"Name": f"Miqo'te {gender.lower()} tail", "Description": "Replaces Miqo'te Tail 3. The first eight are the custom tails (shape - fur style); the Furrine ones are Catcraft!'s originals.",
                       "Priority": 0, "Type": "Single", "DefaultSettings": 0, "Options": opts})
    # ---- Lalafell
    for sex, (race, gender) in LALA.items():
        game = f"chara/accessory/a0053/model/{race}a0053_ear.mdl"
        eqdp = [{"Type": "Eqdp", "Manipulation": {"Entry": 3, "Gender": gender, "Race": "Lalafell", "SetId": 53, "Slot": "Ears"}}]
        opts = []
        for shape, sl in SHAPES:
            for style, stl, _ in STYLES:
                for pose, pl, _ in POSES:
                    f = {}; put(os.path.join(MDLGAME, f"lala_{sex}", f"{shape}_{style}_{pose}.mdl"), game, os.path.join(f"lala {sex}", f"{shape} {style} {pose}"), f)
                    opts.append(option(f"{sl} - {stl} - {pl}", f, eqdp))
        for folder, label in FSHAPES:
            for pose, pl, _ in POSES:
                f = {}; put(os.path.join(FUR, "_work", "ported", sex + FPOSE_DIR[pose], folder, f"{race}a0053_ear.mdl"), game, os.path.join(f"lala {sex}", f"furrine {folder} {pose}"), f)
                opts.append(option(f"Furrine {label} - {pl}", f, eqdp))
        opts.append(option("Off (no tail)"))
        groups.append({"Name": f"Lalafell {gender.lower()} tail", "Description": "Shows on The Emperor's New Earrings: glamour that earring to wear the tail. 'IVCS, moving' options need [IVCS] FluxHD2 with a 'Tail' body physics option, so the tail sways. Lalafell idles never pose the tail, so the resting curve is built into the model. Plain FluxHD2 has no tail bones, so use a 'no IVCS, static' option there.",
                       "Priority": 0, "Type": "Single", "DefaultSettings": 0, "Options": opts})
    # ---- patterns
    popts = []
    for p, label in PATTERNS:
        f = {}
        for name in ("core_n", "sleek_n", "fuzzy_n", "core_lt_n", "sleek_lt_n", "fuzzy_lt_n"):
            put(os.path.join(TEXGAME, f"{name}_{p}.tex"), TEX.format(name), os.path.join("pattern custom", p), f)
        popts.append(option(label, f))
    groups.append({"Name": "Pattern - custom tails", "Description": "Pattern for the custom tails. The base colour is your hair colour and the pattern takes your highlight colour, so turn highlights on to see it.",
                   "Priority": 0, "Type": "Single", "DefaultSettings": 0, "Options": popts})
    fopts = []
    for o in fgroups["pattern"]["Options"]:
        f = {}
        for game, rel in o["Files"].items():
            put(os.path.join(FSRC, rel), TEX.format("furrine_" + game.rsplit("_etc_", 1)[1][:-4]), os.path.join("pattern furrine", o["Name"]), f)
        fopts.append(option(o["Name"], f))
    groups.append({"Name": "Pattern - Furrine tails", "Description": "Pattern for the Furrine tails (Catcraft!'s originals).",
                   "Priority": 0, "Type": "Single", "DefaultSettings": 0, "Options": fopts})
    # ---- texture quality: Light swaps the custom-tail materials to the smaller textures (each pattern ships both sizes)
    lf = {}
    for key in ("core", "sleek", "fuzzy"):
        tpl = mats[key][0]
        for race, _ in MIQO.values():
            nm = f"mt_{race}t0003_{miqo_letters[key]}.mtrl"
            put(mtrl("lt_" + nm, tpl, key + "_lt_n", key + "_lt_s"), f"chara/human/{race}/obj/tail/t0003/material/v0001/{nm}", "light", lf)
        for race, _ in LALA.values():
            nm = f"mt_{race}a0053_{lala_letters[key]}.mtrl"
            put(mtrl("lt_" + nm, tpl, key + "_lt_n", key + "_lt_s"), f"chara/accessory/a0053/material/v0001/{nm}", "light", lf)
    groups.append({"Name": "Texture quality - custom tails", "Description": "Full: 4K fur, about 55 MB for people syncing with you. Light: 2K fur, about 15 MB to sync, slightly softer up close. Only affects the custom tails.",
                   "Priority": 1, "Type": "Single", "DefaultSettings": 0, "Options": [option("Full (4K fur)"), option("Light (2K fur, smaller to sync)", lf)]})
    for i, g in enumerate(groups, 1):
        fn = f"group_{i:03d}_{g['Name'].lower().replace(chr(39), '')}.json"
        json.dump(g, open(os.path.join(MOD, fn), "w", encoding="utf-8"), indent=2)

    meta = {"FileVersion": 3, "Name": "Tail Collection", "Author": "Leon + Claude (custom tails), Catcraft! (Furrine Tail)",
            "Description": ("Fluffy tails for Miqo'te and FluxHD2 Lalafell.\n\n"
                            "Custom tails: 4 shapes (Fluffy, Slim, Big tip, Puff), 2 fur styles (Sleek, Fuzzy), 9 patterns.\n"
                            "Furrine Tail by Catcraft! (v" + fmeta.get("Version", "") + "): 3 shapes, 12 patterns.\n\n"
                            "Miqo'te: replaces Tail 3, male and female.\n"
                            "Lalafell: shows on The Emperor's New Earrings; glamour that earring to wear the tail. Other races keep the invisible earring.\n"
                            "Tails dye with hair colour; patterns use the highlight colour.\n\n"
                            "Do not enable together with 'Furrine Tail' or 'Furrine Tail - FluxHD2 Lalafell': they change the same files."),
            "Version": "1.1.0", "Website": "", "ModTags": ["Tail", "Miqo'te", "Lalafell", "FluxHD2", "IVCS"]}
    json.dump(meta, open(os.path.join(MOD, "meta.json"), "w", encoding="utf-8"), indent=2)
    pmp = os.path.join(ROOT, "Tail Collection.pmp")
    with zipfile.ZipFile(pmp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for dp, _, fs in os.walk(MOD):
            for f in fs:
                full = os.path.join(dp, f)
                z.write(full, os.path.relpath(full, MOD))
    print("built", pmp, round(os.path.getsize(pmp) / 1e6, 1), "MB;", sum(len(g["Options"]) for g in groups), "options")


if __name__ == "__main__":
    steps = [a for a in sys.argv[1:] if a != "light"] or ["textures", "models", "pack"]
    for s in steps:
        {"textures": textures, "models": models, "pack": pack}[s]()
