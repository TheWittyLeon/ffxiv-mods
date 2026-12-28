# ModTestBench

Try a Penumbra mod on your character without changing your real Penumbra setup. Everything it does is
temporary and gets undone.

Open it with `/testbench`, or with the Test Bench app (purple flask) on PocketPhone.
`/testbench back` puts everything back.

## How to use

1. **Pick a mod**: search Penumbra's installed mods and click one.
2. **Options**: choose the mod's options. It starts with the options you already use for that mod (or its
   defaults). "What it changes" lists the gear slots and items the mod touches.
3. **Try on**: the mod goes on you as a temporary setting (priority 999 by default, set in Settings).
   - **Mod: ON / OFF** flips between with and without it, to compare.
   - Changing options while trying shows them right away.
   - **Hide other mods that touch the same files**: other enabled mods that change the same game files are
     switched off temporarily while you try.
4. **Put everything back**: removes every temporary setting ModTestBench made and redraws you.

It also puts everything back by itself when:
- the plugin is unloaded or reloaded,
- you log out,
- you close the window (Settings: "Put everything back when the window closes", on by default),
- the plugin starts (clears anything an earlier session left behind).

## New test packs

The "New test packs" section lists the newest `.pmp` files in `E:\custom14mods` (folders starting with `_`
are skipped). ModTestBench never installs them: drag the file onto Penumbra's window yourself, then press
"Pick it" (or Refresh and search).

## Notes

- Temporary settings carry ModTestBench's own key, so only its own settings are ever removed. If another
  plugin (for example a look from the phone) already holds the same mod, ModTestBench will say so instead.
- Penumbra applies temporary settings to your character's whole collection, so anyone else using the same
  collection sees the test too until it is put back.
- Mod folders are only read (their json files), never changed.
