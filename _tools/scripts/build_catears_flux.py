"""Assemble 'Miqo'te Cat Ears - Lalafell' Penumbra mod.

Ears live on the Bunny Crown (e0239) and ride its ear bones j_ex_met_a/b, following the scheme of
'Viera Ears Collection - Bunny Crown (Lalafell)' by Teffers: 9x9 position copies switched by atrx_epf/atrx_eps
attributes, plus jiggle-strength physics files (taken from that mod, credited).
A static copy on The Emperor's New Necklace (a0053) is kept as an optional extra.
"""
import json, os, shutil, zipfile

ROOT = r"E:\custom14mods\Cat Ears Flux"
W = os.path.join(ROOT, "_work")
C = os.path.join(W, "crown")
GUIDE = r"F:\dpenumbra\Viera Ears Collection - Bunny Crown (Lalafell)"  # read-only source
MOD = os.path.join(ROOT, "mod")
STEPS = ["m4", "m3", "m2", "m1", "p0", "p1", "p2", "p3", "p4"]


def put(src, game, folder, files):
    rel = os.path.join(folder, *game.split("/"))
    os.makedirs(os.path.dirname(os.path.join(MOD, rel)), exist_ok=True)
    shutil.copyfile(src, os.path.join(MOD, rel))
    files[game] = rel


def option(name, plan=(), folder="", manips=(), desc=""):
    files = {}
    for src, game in plan:
        put(src, game, folder, files)
    return {"Name": name, "Description": desc, "Files": files, "FileSwaps": {}, "Manipulations": list(manips)}


def group(i, name, typ, opts, default=0, desc="", priority=0):
    g = {"Name": name, "Description": desc, "Priority": priority, "Type": typ, "DefaultSettings": default, "Options": opts}
    json.dump(g, open(os.path.join(MOD, f"group_{i:03d}_{name.lower().replace('/', '_')}.json"), "w", encoding="utf-8"), indent=2)


def main():
    if os.path.exists(MOD):
        shutil.rmtree(MOD)
    os.makedirs(MOD)
    json.dump({"Name": "", "Description": "", "Files": {}, "FileSwaps": {}, "Manipulations": []},
              open(os.path.join(MOD, "default_mod.json"), "w", encoding="utf-8"), indent=2)
    M, F = "chara/equipment/e0239/model/c1101e0239_met.mdl", "chara/equipment/e0239/model/c1201e0239_met.mdl"
    MAT = "chara/equipment/e0239/material/v0001/mt_c0101e0239_met_{}.mtrl"
    L = os.path.join(W, "lope")
    LT = r"F:\dpenumbra\Miqo_ears V1.05\miqo\miqo_ears\chara\equipment\e6047\texture"  # read-only source
    lope_plan = [(os.path.join(L, "c1101_lope81.mdl"), M), (os.path.join(L, "c1201_lope81.mdl"), F)]
    # Lope's fur (b, d) converted to the Dawntrail hair layout (TexTools CreateHairMaps mapping) on the Viera DT hair material.
    DT = os.path.join(L, "dt")
    pre = {"b": "chara/equipment/e0239/texture/lope_fur_bxxxxxxxxxxxxxxx_", "d": "chara/equipment/e0239/texture/lope_fur_dxxxxxxxxxxxxxxx_"}
    lope_plan += [(os.path.join(DT, "mt_c0101e0239_met_x.mtrl"), MAT.format("x")), (os.path.join(DT, "mt_c0101e0239_met_z.mtrl"), MAT.format("z")),
                  (os.path.join(L, "mtrl", "mt_c0101e0239_met_y.mtrl"), MAT.format("y"))]
    lope_plan += [(os.path.join(DT, f"{n}_{k}.tex"), pre[n] + f"{k}.tex") for n in "bd" for k in ("norm", "mask")]
    lope_plan += [(os.path.join(LT, f), "chara/equipment/e0239/texture/" + f.replace("e6047", "e0239")) for f in sorted(os.listdir(LT)) if "_met_c_" in f]
    colour = [
        option("Lope's Miqo'te ears (fur follows hair colour)", lope_plan, "crown/lope",
               desc="Ear models and textures from 'Miqo_ears V1.05' by Lope, re-rigged to the crown's ear bones."),
        option("Vanilla Miqo'te ears (skin inside, hair-colour fur outside)",
               [(os.path.join(C, "m_both81.mdl"), M), (os.path.join(C, "f_both81.mdl"), F),
                (os.path.join(W, "crown_skin_m.mtrl"), MAT.format("k")), (os.path.join(W, "crown_skin_f.mtrl"), MAT.format("l")),
                (os.path.join(C, "crown_fur.mtrl"), MAT.format("h")),
                (os.path.join(W, r"guide\cat_fur_norm.tex"), "chara/equipment/e0239/texture/catear_furxxxxxxxxxxxxxxx_norm.tex"),
                (os.path.join(W, r"guide\cat_fur_mask.tex"), "chara/equipment/e0239/texture/catear_furxxxxxxxxxxxxxxx_mask.tex")],
               "crown/vanilla", desc="Vanilla Miqo'te ear shape: Miqo'te skin on the inside, a hair-coloured fur layer on the back."),
    ]
    group(1, "Ear style", "Single", colour,
          desc="Glamour the Bunny Crown on your Lalafell. Turn off other Lalafell Bunny Crown mods (e.g. Viera Ears Collection) while using this.")

    src_meta = json.load(open(os.path.join(GUIDE, "meta.json"), encoding="utf-8-sig"))
    jig = next(g for g in src_meta["Groups"] if g["Name"] == "Ear jiggle")
    jopts = []
    for o in jig["Options"]:
        plan = [(os.path.join(GUIDE, rel), game) for game, rel in (o.get("Files") or {}).items()]
        jopts.append(option(o["Name"], plan, os.path.join("jiggle", o["Name"].split()[0])))
    group(2, "Ear jiggle", "Single", jopts, desc="Physics strength for the crown's ear bones (files from Viera Ears Collection by Teffers).")

    for i, (key, name, labels) in enumerate([
            ("epf", "Ear forward_back", ["Back 4", "Back 3", "Back 2", "Back 1", "0 (original)", "Forward 1", "Forward 2", "Forward 3", "Forward 4"]),
            ("eps", "Ear apart", ["Closer 4", "Closer 3", "Closer 2", "Closer 1", "0 (original)", "Apart 1", "Apart 2", "Apart 3", "Apart 4"])], 3):
        opts = []
        for sel, label in zip(STEPS, labels):
            manips = [{"Type": "Atr", "Manipulation": {"Slot": "Head", "Id": 239, "Attribute": f"atrx_{key}_{s}", "Entry": s == sel}} for s in STEPS]
            opts.append(option(label, manips=manips))
        group(i, name.replace("_", "/"), "Single", opts, default=4, desc="Each step moves the ears 5 mm.")

    neck = option("Static copy on The Emperor's New Necklace",
                  [(os.path.join(W, "c1101a0053_nek.mdl"), "chara/accessory/a0053/model/c1101a0053_nek.mdl"),
                   (os.path.join(W, "c1201a0053_nek.mdl"), "chara/accessory/a0053/model/c1201a0053_nek.mdl"),
                   (os.path.join(W, "miqo_m_fac_a.mtrl"), "chara/accessory/a0053/material/v0001/mt_c1101a0053_nek_a.mtrl"),
                   (os.path.join(W, "miqo_f_fac_a.mtrl"), "chara/accessory/a0053/material/v0001/mt_c1201a0053_nek_a.mtrl")],
                  "necklace",
                  [{"Type": "Eqdp", "Manipulation": {"Entry": 12, "Gender": g, "Race": "Lalafell", "SetId": 53, "Slot": "Neck"}} for g in ("Male", "Female")],
                  desc="For when you want your head slot free: static, skin coloured, no position options.")
    # Vanilla Bunny Crown EQP head bits 0x13FE1 (read from equipmentparameter.eqp); clear HeadShowEarHuman (bit 50).
    hide = option("Hide Lalafell ears while wearing the crown",
                  manips=[{"Type": "Eqp", "Manipulation": {"SetId": 239, "Slot": "Head", "Entry": (0x13FE1 & ~0x400) << 40}}],
                  desc="Hides the normal pointed ears (the face's ear part) whenever the Bunny Crown is worn. Also hides Hyur/Elezen/Roegadyn ears under the crown.")
    group(5, "Extra", "Multi", [hide, neck], default=1)

    meta = {"FileVersion": 3, "Name": "Miqo'te Cat Ears - Lalafell", "Author": "port of vanilla Miqo'te ears",
            "Description": ("Vanilla Miqo'te ears (male and female) fitted to the Lalafell head, on the Bunny Crown.\n"
                            "They ride the crown's ear bones, so they jiggle (strength in 'Ear jiggle'), and can be moved forward/back and apart.\n"
                            "Ear style: Lope's Miqo'te ears (default), or vanilla Miqo'te ears with skin inside and hair-coloured fur outside.\n"
                            "Only Lalafell are affected. The normal Lalafell ears are hidden under the crown (Extra > Hide Lalafell ears, on by default).\n\n"
                            "Method and physics files from 'Viera Ears Collection - Bunny Crown (Lalafell)' by Teffers. Ear models: Square Enix, and 'Miqo_ears V1.05' by Lope."),
            "Version": "1.5.1", "Website": "", "ModTags": ["Lalafell", "Ears", "FluxHD2"]}
    json.dump(meta, open(os.path.join(MOD, "meta.json"), "w", encoding="utf-8"), indent=2)
    pmp = os.path.join(ROOT, "Miqote Cat Ears - Lalafell.pmp")
    with zipfile.ZipFile(pmp, "w", zipfile.ZIP_DEFLATED) as z:
        for dp, _, fs in os.walk(MOD):
            for f in fs:
                z.write(os.path.join(dp, f), os.path.relpath(os.path.join(dp, f), MOD))
    print("built", pmp, os.path.getsize(pmp))


if __name__ == "__main__":
    main()
