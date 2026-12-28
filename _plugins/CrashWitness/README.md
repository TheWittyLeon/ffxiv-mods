# CrashWitness

Finds out which modded file was loading when the game crashed.

## What it does
- Listens to Penumbra (no game hooks) and keeps a small rolling record of models, textures, materials, skeletons,
  animations and VFX (.mdl .tex .mtrl .sklb .pap .avfx) that load for you, nearby players and objects.
- Each file is tagged with who it was for (you, "nearby player #12", minion, housing object, ...) and where it came
  from (the Penumbra mod's name, or "synced or temporary file" plus its folder for Mare/Lightless/etc. caches).
- Writes this to disk every ~1.5 seconds with a hard flush, so it survives a crash.
- On the next start, if the last session never closed cleanly, it shows the last 100 loads before the end, newest first,
  grouped by who they were for, with models highlighted. Model files are given a quick read-only header check and
  broken-looking ones are flagged in red. It also shows the call stack from the game's crash report
  (dalamud_appcrash_*.log) and errors from dalamud.log around that time, if present.
- A Live tab shows the last 200 loads with a filter.
- On the phone: a CrashWitness app with a "!" badge after a crash until you open it, and a banner on start.

## Use
- `/crashwitness` opens the window (last crash). `/crashwitness live` opens it too (Live tab is one click away).
- Settings tab: also record unmodded game files (off by default), chat notice on/off, open the log folder.

## Files (in the plugin's config folder, pluginConfigs\CrashWitness)
- `loads.log`, `loads.prev.log`: the rolling record (about 2 MB each at most).
- `last-crash.json`: the most recent crash report, kept until the next crash.

## Privacy
Nothing is sent anywhere. Other players are stored by object table slot number only, never by name.
