"""Kitty Ears (Toshio's ears on the Tamamo Headband e5035) for Lalafell + Miqo'te.

The Lalafell model is refitted to the Miqo'te headband ear bones (j_ex_met_a/b of skl_c0701/c0801m5035):
each ear is scaled about its own bone, so it sits and jiggles exactly where the vanilla fox ears do.
Usage: python build_kitty_ears_miqo.py
"""
import json, os, shutil, sys, zipfile

sys.path.insert(0, os.path.dirname(__file__))
from mdl_xform import Mdl  # noqa: E402
from hkskel import load as load_hk  # noqa: E402

ROOT = r"E:\custom14mods\Cat Ears Flux"
SRC = os.path.join(ROOT, "_work", "toshio", "pmp_notail_hide")      # current Lalafell pack, unpacked
SK = os.path.join(ROOT, "_work", "miqo_kitty")                      # c1101/c0701/c0801 .xml skeletons (NotAssetCc)
MOD = os.path.join(ROOT, "_work", "miqo_kitty", "mod")
LALA_MDL = os.path.join(SRC, "files", "chara", "equipment", "e5035", "model", "c1101e5035_met.mdl")
SIZES = [("normal", "Normal", 1.0), ("large", "Large (+15%)", 1.15), ("larger", "Larger (+30%)", 1.30)]
RACES = [("c0801", "female"), ("c0701", "male")]
VANILLA_HEAD_BITS = 0x33FE1
SHOW_EAR_HUMAN, SHOW_EAR_MIQOTE = 0x400, 0x800


def bone(race):
    hk, _ = load_hk(os.path.join(SK, f"{race}.xml"))
    return hk["j_ex_met_a"][1][:3, 3]          # +x ear; the other ear is its mirror


def refit(out, race, extra):
    src, dst = bone("c1101"), bone(race)
    s = dst[0] / src[0] * extra                # ear spacing ratio = how much smaller the Miqo'te head is
    m = Mdl(LALA_MDL)
    for mi, mesh in enumerate(m.meshes):
        e = m._elem(mi, 0)
        for vi in range(mesh["vc"]):
            a = m._vaddr(mi, e[0], vi) + e[1]
            x, y, z = m._read3(e[2], a)
            side = 1 if x >= 0 else -1
            m._write3(e[2], a, [side * dst[0] + (x - side * src[0]) * s, dst[1] + (y - src[1]) * s, dst[2] + (z - src[2]) * s])
    os.makedirs(os.path.dirname(out), exist_ok=True)
    m.save(out)
    return s


def main():
    if os.path.exists(MOD):
        shutil.rmtree(MOD)
    shutil.copytree(os.path.join(SRC, "files"), os.path.join(MOD, "files"))
    shutil.copyfile(os.path.join(SRC, "default_mod.json"), os.path.join(MOD, "default_mod.json"))
    opts = []
    for key, label, extra in SIZES:
        files = {}
        for race, sex in RACES:
            game = f"chara/equipment/e5035/model/{race}e5035_met.mdl"
            rel = os.path.join("miqo", key, *game.split("/"))
            s = refit(os.path.join(MOD, rel), race, extra)
            files[game] = rel
            print(key, race, "scale", round(s, 3))
        opts.append({"Name": label, "Description": "", "Files": files, "FileSwaps": {}, "Manipulations": []})
    opts.append({"Name": "Off (vanilla fox ears on Miqo'te)", "Description": "", "Files": {}, "FileSwaps": {}, "Manipulations": []})
    g1 = {"Name": "Miqo'te ear size", "Description": "Kitty ears for male and female Miqo'te on the Tamamo Headband. Normal follows the size of the headband's own fox ears.",
          "Priority": 0, "Type": "Single", "DefaultSettings": 0, "Options": opts}
    entry = (VANILLA_HEAD_BITS & ~(SHOW_EAR_HUMAN | SHOW_EAR_MIQOTE)) << 40
    g2 = {"Name": "Extra", "Description": "", "Priority": 0, "Type": "Multi", "DefaultSettings": 1, "Options": [
        {"Name": "Hide your own ears while wearing the headband", "Description": "Hides Lalafell and Miqo'te ears (and other human-type ears) whenever the Tamamo Headband is worn.",
         "Priority": 0, "Files": {}, "FileSwaps": {}, "Manipulations": [{"Type": "Eqp", "Manipulation": {"SetId": 5035, "Slot": "Head", "Entry": entry}}]}]}
    json.dump(g1, open(os.path.join(MOD, "group_001_miqote ear size.json"), "w", encoding="utf-8"), indent=2)
    json.dump(g2, open(os.path.join(MOD, "group_002_extra.json"), "w", encoding="utf-8"), indent=2)
    meta = json.load(open(os.path.join(SRC, "meta.json"), encoding="utf-8-sig"))
    meta["Name"] = "Kitty Ears - Lalafell + Miqo'te (no tail)"
    meta["Version"] = "1.2.0-notail"
    meta["Description"] = ("Ears from 'toshio kitty ears and tail v1.1' (Toshio, ko-fi.com/toshiodoshio) on the Tamamo Headband, for Lalafell and "
                           "Miqo'te (male and female), with the plush tail removed. Personal use: the original is a mashup and does not name the ear author.\n"
                           "Your own ears are hidden while it's worn (Extra > Hide your own ears, on by default).\n"
                           "Replaces 'Kitty Ears - Lalafell (no tail)': disable that one.")
    json.dump(meta, open(os.path.join(MOD, "meta.json"), "w", encoding="utf-8"), indent=2)
    pmp = os.path.join(ROOT, "Kitty Ears - Lalafell + Miqote (no tail).pmp")
    with zipfile.ZipFile(pmp, "w", zipfile.ZIP_DEFLATED) as z:
        for dp, _, fs in os.walk(MOD):
            for f in fs:
                full = os.path.join(dp, f)
                z.write(full, os.path.relpath(full, MOD))
    print("built", pmp, os.path.getsize(pmp), "eqp entry", entry)


if __name__ == "__main__":
    main()
