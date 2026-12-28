"""Assemble the 'Furrine Tail - FluxHD2' Penumbra mod from the ported tail models and the original textures."""
import json, os, shutil, subprocess, sys, uuid, zipfile

sys.path.insert(0, os.path.dirname(__file__))
from mtrl_paths import parse, build  # noqa: E402

ROOT = r"E:\custom14mods\Furrine Tail Flux"
SRC = os.path.join(ROOT, "_source")
PORTED = os.path.join(ROOT, "_work", "ported")
MOD = os.path.join(ROOT, "mod")
TEX = "chara/accessory/a0053/texture/furrine_tail_{}.tex"
MAT = "chara/accessory/a0053/material/v0001/mt_{}a0053_{}.mtrl"
MDL = "chara/accessory/a0053/model/{}a0053_ear.mdl"
OLD_TEX = "chara/human/c0701/obj/tail/t0001/texture/v01_c0701t0001_etc_{}.tex"
RACES = {"male": ("c1101", "Male"), "female": ("c1201", "Female")}
SHAPES = [("fluffy", "Fluffy"), ("thin", "Thin"), ("thin with big tip", "Thin with BIG tip")]


def put(rel_src_abs, game_path, files, folder):
    dest_rel = os.path.join(folder, *game_path.split("/"))
    dest = os.path.join(MOD, dest_rel)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.copyfile(rel_src_abs, dest)
    files[game_path] = dest_rel


def main():
    if os.path.exists(MOD):
        shutil.rmtree(MOD)
    os.makedirs(MOD)
    src_meta = json.load(open(os.path.join(SRC, "meta.json"), encoding="utf-8-sig"))
    src_groups = {g["Name"]: g for g in src_meta["Groups"]}

    # ---- default: materials, base textures, EQDP so Lalafell load their own a0053 earring model + material
    default = {}
    tmp = os.path.join(ROOT, "_work", "mtrl")
    os.makedirs(tmp, exist_ok=True)
    for race, _ in RACES.values():
        for src_mtrl, suf in ((r"common\1\mt_c0801t0003_b.mtrl", "a"), (r"common\2\mt_c0701t0003_c.mtrl", "b")):
            m = parse(open(os.path.join(SRC, src_mtrl), "rb").read())
            new = [TEX.format(t.rsplit("_etc_", 1)[1][:-4]) for t in m["tex_s"]]
            out = os.path.join(tmp, f"mt_{race}a0053_{suf}.mtrl")
            open(out, "wb").write(build(m, new))
            put(out, MAT.format(race, suf), default, "base")
    install = src_groups["install"]["Options"][0]["Files"]
    for game, rel in install.items():
        if game.endswith(".tex"):
            put(os.path.join(SRC, rel), TEX.format(game.rsplit("_etc_", 1)[1][:-4]), default, "base")
    manips = []
    for race, gender in RACES.values():
        manips.append({"Type": "Eqdp", "Manipulation": {"Entry": 3, "Gender": gender, "Race": "Lalafell", "SetId": 53, "Slot": "Ears"}})
    json.dump({"Name": "", "Description": "", "Files": default, "FileSwaps": {}, "Manipulations": manips},
              open(os.path.join(MOD, "default_mod.json"), "w", encoding="utf-8"), indent=2)

    groups = []
    # ---- shape groups (shape x skeleton) per sex
    for sex, (race, gender) in RACES.items():
        opts = []
        for folder, label in SHAPES:
            for kind, kind_label in (("_relaxed", "IVCS, moving, relaxed hang"), ("_perky", "IVCS, moving, perky curl"),
                                     ("", "IVCS, moving, straight back"), ("_rigid", "no IVCS, static, relaxed hang")):
                files = {}
                put(os.path.join(PORTED, sex + kind, folder, f"{race}a0053_ear.mdl"), MDL.format(race), files,
                    os.path.join(f"{sex} tail", f"{label} ({kind_label})"))
                opts.append({"Name": f"{label} ({kind_label})", "Description": "", "Files": files, "FileSwaps": {}, "Manipulations": []})
        groups.append({"Name": f"{gender} Lalafell tail", "Description": "Pick the shape and resting pose. IVCS options need [IVCS] FluxHD2 with Body Physics 'Simple + Tail' or 'Full' so the tail sways. Lalafell idles never pose the tail, so the resting curve is built into the mesh. The plain FluxHD2 skeleton has no tail bones, so the 'no IVCS' option is static.",
                       "Priority": 0, "Type": "Single", "DefaultSettings": 0, "Options": opts})

    # ---- pattern group (same textures for both races)
    popts = []
    for o in src_groups["pattern"]["Options"]:
        files = {}
        for game, rel in o["Files"].items():
            put(os.path.join(SRC, rel), TEX.format(game.rsplit("_etc_", 1)[1][:-4]), files, os.path.join("pattern", o["Name"]))
        popts.append({"Name": o["Name"], "Description": "", "Files": files, "FileSwaps": {}, "Manipulations": []})
    groups.append({"Name": "Pattern", "Description": "", "Priority": 0, "Type": "Single", "DefaultSettings": 0, "Options": popts})

    for i, g in enumerate(groups, 1):
        json.dump(g, open(os.path.join(MOD, f"group_{i:03d}_{g['Name'].lower()}.json"), "w", encoding="utf-8"), indent=2)

    meta = {"FileVersion": 3, "Name": "Furrine Tail - FluxHD2 Lalafell", "Author": "Catcraft! (port for FluxHD2)",
            "Description": ("Port of Catcraft!'s Furrine Tail (v" + src_meta.get("Version", "") + ") to FluxHD2 Lalafell, male and female.\n"
                            "Shows on The Emperor's New Earrings: glamour that earring onto your Lalafell to show the tail.\n"
                            "Dyes with hair colour and highlights like the original. Only Lalafell are affected; other races keep the invisible earring.\n"
                            "Moving tail needs [IVCS] FluxHD2 with its skeleton (pick a 'Tail' body physics option there for sway)."),
            "Version": "1.1.0", "Website": "", "ModTags": ["Lalafell", "Tail", "FluxHD2", "IVCS"]}
    json.dump(meta, open(os.path.join(MOD, "meta.json"), "w", encoding="utf-8"), indent=2)

    img = os.path.join(SRC, "images")
    if os.path.isdir(img):
        shutil.copytree(img, os.path.join(MOD, "images"))

    pmp = os.path.join(ROOT, "Furrine Tail - FluxHD2.pmp")
    with zipfile.ZipFile(pmp, "w", zipfile.ZIP_DEFLATED) as z:
        for dp, _, fs in os.walk(MOD):
            for f in fs:
                full = os.path.join(dp, f)
                z.write(full, os.path.relpath(full, MOD))
    print("built", pmp, os.path.getsize(pmp))


if __name__ == "__main__":
    main()
