# NodePlanner

A calendar of timed gathering nodes (Eorzea time) for Leon's setup.

- **Which items**: the timed items on PocketPhone's Farm list (finished ones are skipped) plus items you pin
  yourself in the "Pin items" tab. Settings can limit it to the Farm list only, and switch single items off.
- **Calendar tab**: a 24-hour Eorzea timeline with a coloured bar per window and a red "now" line (hover a row
  for details), and a "Next up" list: zone, "up now (Xm left)" / "opens in N min" (real minutes), and each window
  in Eorzea time with the matching real clock times of its next occurrence.
- **Banners**: a few real minutes (default 3) before a window opens, once per window. On the phone if
  PocketPhone is there, otherwise a Dalamud pop-up or a chat line (Settings).
- **Phone**: "Nodes" app (amber calendar tile, badge = items up right now) and a small home widget with the
  next window, e.g. "Spruce Log in 12 min".

Works without PocketPhone: the windows are read from the game data the same way the phone's Farm app does.

Command: `/nodeplanner` (window), `/nodeplanner settings`.

## Build and install

```
E:\custom14mods\_tools\dotnet\dotnet.exe build NodePlanner/NodePlanner.csproj -c Release
```

In game: `/xlsettings` → Experimental → Dev Plugin Locations → add
`E:\custom14mods\_plugins\NodePlanner\NodePlanner\bin\Release\NodePlanner.dll`, save, then enable NodePlanner
under Dev Tools in `/xlplugins`.
