# DropBuddy

A Dalamud plugin for farming mob drops, in the spirit of GatherBuddy Reborn.

- **Find drops**: search an item, see which mobs drop it, their level, zones and spawn points.
  - **Flag** opens the map with a flag on the nearest spawn.
  - **Go** teleports to the closest aetheryte (Lifestream, or the game's teleport) and walks there with vnavmesh.
- **Farm list**: items with goals; counts NQ + HQ in your bags.
- **Overlay**: wanted mobs near you get a green circle and their distance.
- **Loot log / learning**: kills of your target are diffed against your bags, so new drops and spawn points
  are saved to `learned.json` (plugin config folder) and merged into the lookup.
- **Auto-farm (experimental)**: `/dropbuddy farm` or the Farm list button. Teleports, walks between spawn
  points, targets wanted mobs (anything attacking you first), closes to attack range and lets your rotation
  plugin fight (WrathCombo auto-rotation, or a BossMod / BossMod Reborn preset it switches on). Stops on death
  or when every goal is reached. `/dropbuddy stop` stops it.

Commands: `/dropbuddy` (window), `/dropbuddy <item>` (search), `/dropbuddy farm`, `/dropbuddy stop`. `/dbuddy` works too.

## Data

`Data/drops.json` is built by `tools/build_data.py` from:
- Garland Tools mob docs (drops; strong up to Stormblood), fetched with `tools/fetch_garland.py`
- Teamcraft `monsters.json` (spawn positions, all expansions) and `db/mobs-database-pages.json` (newer drops)

```
python tools/fetch_garland.py _cache/garland
python tools/build_data.py _cache Data/drops.json
```

## Build and install

Needs the .NET 10 SDK (Dalamud API 15). A private copy lives in E:\custom14mods\_tools\dotnet.

```
E:\custom14mods\_tools\dotnet\dotnet.exe build DropBuddy/DropBuddy.csproj -c Release
```

In game: `/xlsettings` → Experimental → Dev Plugin Locations → add the full path to
`DropBuddy\bin\Release\DropBuddy.dll`, save, then enable DropBuddy under Dev Tools in `/xlplugins`.
