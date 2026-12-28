# OutfitShuffle

Wears a random look from PocketPhone's **Looks** app. Needs PocketPhone: without it the plugin only shows
"Needs PocketPhone's Looks app".

- **Shuffle my outfit** master switch (off by default). **Shuffle now** works even when it's off.
- **Folders**: tick the Looks folders to pick from (nothing ticked = any look), with or without sub-folders.
- **When**: at login (5 s after your character is in), every N hours/minutes (15 min minimum), and/or every day at a set time.
- **Seasons**: per month, folders that replace the normal ones (e.g. December -> Christmas).
- **Time of day**: day / evening / night folders, by your real clock or Eorzea time.
  Priority: month folders > time-of-day folders > normal folders.
- **No repeats**: never the look you're wearing; optionally skip the last N looks.
- **Safe**: waits (one pending shuffle, no pile-up) during combat, duties, loading, cutscenes, GPose, crafting,
  gathering, fishing, riding pillion, and (optional, on by default) any mount. Retries every 30 s if the phone says no,
  gives up after 30 minutes.
- **Preview** tab: which looks match right now.
- Phone: "Shuffle" app tile (pink), banner "Shuffled: <look>", optional home-screen widget with the current look and a Shuffle button.

Commands: `/outfitshuffle` (window), `/outfitshuffle now`, `/outfitshuffle on`, `/outfitshuffle off`.

It only calls PocketPhone's `PocketPhone.Looks.List`, `PocketPhone.Looks.Wearing` and `PocketPhone.Looks.Wear`.

## Build

```
cd OutfitShuffle
/e/custom14mods/_tools/dotnet/dotnet.exe build -c Release
```
Dev plugin path: `E:\custom14mods\_plugins\OutfitShuffle\OutfitShuffle\bin\Release\OutfitShuffle.dll`
