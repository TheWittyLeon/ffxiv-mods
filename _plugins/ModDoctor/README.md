# ModDoctor

A Dalamud plugin that checks your Penumbra mods. Read-only: it never writes to the mod folder and never changes
Penumbra settings.

Open it with `/moddoctor` (or `/moddoctor scan` to start a model check), Dalamud's plugin list "Open" button, or the
ModDoctor app on PocketPhone.

## Tabs

- **Model check**: reads every `.mdl` in every Penumbra mod on a background task (progress bar + Cancel) and flags
  - BROKEN: file shorter than the header, header sizes past the end of the file, LOD count 0 or over 3, vertex/index
    buffers past the end of the file, vertex layout size mismatch, or the model's runtime section not fitting together.
    Buffers past the end of the file is what crashed the game in `ModelResourceHandle.Load`.
  - SUSPICIOUS: a bone table over 64 bones (v5) / 128 (v6), no materials, over 1,000,000 vertices, over 1000 meshes,
    over 255 bones. Thresholds are constants at the top of `Checks/ModelChecker.cs`.
  - NOTE: unusual model version, unused bytes after the model data.
  Results are remembered in `model-cache.json` in the plugin's config folder (by path + size + modified time), so later
  scans only read changed files. Toggle "Only show mods enabled in my current collection".
- **Who wins**: every file your character uses right now (Penumbra resource paths), which mod it comes from, and which
  other enabled mods also change that file but lose ("hidden under it"), with priorities. Search box.
- **Layer order**: add-on mods that sit at the same or lower priority than the mod they build on. Built-in rule:
  "The Body SE-X" must be above "The Body SE". Heuristic: a mod's description names another enabled mod, they change
  the same files, and the named mod is not below it. Shows the fix in words.

## Model reading

Lumina 7 (shipped with Dalamud) cannot read v6 models at all, not even unmodded game files, so ModDoctor walks the
model's runtime section itself (`Checks/MdlLayout.cs`) and only uses Lumina for v5 models. The walker was checked
offline against 587 unmodded game models (all add up exactly) and all 2170 models in the mod folder.

## Build

`/e/custom14mods/_tools/dotnet/dotnet.exe build -c Release` in `ModDoctor/`. Output: `ModDoctor/bin/Release/ModDoctor.dll`.
