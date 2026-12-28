# PocketPhone

A Dalamud plugin that gives your character a smartphone: a phone-shaped window with a status bar
(local time and Eorzea time), a wallpaper, a home screen of app tiles and a home bar. Everything works offline.

Built from scratch. Aetherphone was looked at only as a design reference; none of its code, names or art is used.

## Apps

- **Clock**: Eorzea time, local time, UTC, and a countdown timer (steppers + presets). Sends a notification when done
  and keeps running while the phone is closed (the tile shows a badge).
- **Notes**: create, search, edit and delete notes. Saved in the plugin config.
- **Calculator**: a pocket calculator; number keys, + - * /, Enter and Backspace work too.
- **Drops**: search an item to see which mobs drop it, their level and zone; tap a zone to flag it on the map.
  Uses the same data as DropBuddy (`Data/drops.json`, copied from DropBuddy); "Farm in DropBuddy" hands off if it is loaded.
- **Mods**: Penumbra mods for your character's collection, with on/off switches, search, an "enabled only" view,
  redraw and open-in-Penumbra (right-click a switch). Needs Penumbra running.
- **GPose**: enter/leave GPose, quick pose buttons, real-time countdown to Eorzea sunrise/midday/sunset/night,
  and shortcuts to posing plugins you have (Brio, Ktisis, Glamourer, Customize+, Penumbra, Simple Heels).
- **Store**: built-in apps start off the phone (a new phone has Clock, Notes and Calculator). Get them from the
  Store; "For your plugins" suggests apps that fit plugins you have running. Removing an app takes it off the
  home screen and stops it; its saved data stays. Settings and the Store are always installed.
- **Calendar**: month view, your own events (once / daily / weekly) with reminder banners, banners at the daily
  (15:00 UTC) and weekly (Tuesday 08:00 UTC) resets, and a "today" home widget.
- **Wallet**: gil (with "today" change), tomestones with the weekly cap, Grand Company seals, scrips, MGP, wolf marks,
  hunt seals and nuts, bicolor gemstones. Bars turn orange near the cap. Home widget with gil.
- **Travel** (needs Lifestream): worlds on your data centre and the others in your region, with favourites and
  recent trips; tap Go and Lifestream does the travelling (`/li <world>`, `/li` for home, `/li stop` to cancel).
  Places tab: house, FC, workshop, apartment, inn, Grand Company, market board, Island Sanctuary, Firmament.
- **Camera** (our own code, replaces Cammy; turn Cammy off): zoom range, field of view, look further up/down,
  camera height, presets (one-tap tiles, right-click to edit, auto-switch in/out of duties or per Look),
  no collision, free cam (W/A/S/D, Space/E up, Q down, Shift faster) and spectate your target. The last three
  hook the game's camera (vtable slots from FFXIVClientStructs); a failure turns that feature off with a banner.
  Reset puts the game's normal camera back; unloading the plugin does too.
- **Jobs**: every job's level grouped by role, gearset item level, tap a job to change into its gearset.
- **Farm list**: a list of items with goals that farms itself in order. Each item uses GatherBuddy Reborn
  (gather/fish), DropBuddy (mob drops) or AutoDuty (dungeon/trial/raid drops; Support mode by default, max runs per
  item). Counts come from your bags; a step that stalls is retried once, then skipped with a banner.
  Dungeon drop data is from FFXIV Teamcraft (MIT), see `Data/THIRD-PARTY-NOTICES.txt`.
- **AutoDuty, Lookers, Body, Slappy, Currents, Looks, Gather**: see the canvas mockups for what each does.
- **Star Catcher**: a small arcade game. Catch stars, dodge bombs; best score is saved.
- **Settings**: phone size, wallpaper (5 presets drawn in code), 24-hour clock, reduce motion, show in GPose,
  start as mini phone, server info bar button, chat messages for notifications while the phone is closed,
  test banner, recentre.

## Using the phone

- `/pphone` toggles the phone. `/pphone mini` toggles the mini phone. `/pphone <app>` opens an app directly
  (`/pphone notes`, `/pphone calc`, `/pphone stars`). The settings (cog) button in /xlplugins opens the Settings app.
- Esc goes back to the home screen, then closes the phone. Clicking the home bar also goes home.
- Drag the phone by its frame or status bar. Drag the bottom-right corner to resize; the switch on the left edge
  locks position and size.
- Home screen: swipe left/right (the page follows the mouse and snaps; a quick flick is enough), or use the
  mouse wheel. Hold a tile for half a second to edit the layout: drag tiles between pages and the dock, tap − to
  hide. The last page lists all apps.
- **Power button** (the small bar on the phone's right edge): click to shrink the phone to a mini pill showing the
  time, Eorzea time and an unread dot (notifications show there too); click the pill to restore. Hold either for
  1 second to power off (the screen fades out and the phone closes). Both forms remember their own position.
- **Server info bar**: a "Ⓟ Phone" button (top right of the game screen) opens and closes the phone and shows a boxed
  count of unread notifications. The bar can only show game-font glyphs, not pictures, so it uses the game's boxed P.
  Settings → Power & launch can hide it or add the time.

## Icon

`PocketPhone/images/icon.png` (512 px, plus `icon_64.png`) is drawn by `tools/make_icon.py` (Python + Pillow).
Re-run `python tools/make_icon.py` to change it. The build copies it to `bin/Release/images/icon.png`, where Dalamud
looks for a dev plugin's icon.

## Adding an app

1. Add a class in `PocketPhone/Apps/` that derives from `PhoneApp` (or implements `IPhoneApp`):
   `Id`, `Name`, `Icon` (a `FontAwesomeIcon`), `Accent` colour and `Draw(AppRect rect)`.
   Optional: `OnOpened`, `OnClosed`, `Update` (runs every frame, even with the phone closed) and `Badge`.
2. Add one line to the list in `PocketPhone/Phone/AppRegistry.cs`.

Helpers for app authors (`PocketPhone/Phone/`):
- `Card`: grouped rounded rows like a phone settings screen: `Toggle`, `Slider`, `Stepper`, `Button`, `Link`,
  `Value`, `Segmented`, `Swatches`, `Custom`.
- `PhoneUi`: `ToggleSwitch`, `IconButton`, `AppTile`, `TextCentered`, `ClockText`, `IconCentered`, `Glow`,
  `RoundedGradient`, easing helpers, and `PhoneUi.Scale` / `Accent` / `ReduceMotion`.
- `Plugin.Notifications.Push(app, title, body)`: banner at the top of the phone (chat message if it is closed).
- `GameChat.Command("/gpose")`: run a fixed game text command. `GameChat.PluginCommand("/brio")`: run a plugin command.
- `PhoneFonts`: sharp fonts built at the phone's size (body, icons, large, thin clock font).

Text, buttons and spacing all scale with the phone size, so draw sizes as `value * PhoneUi.Scale`.

## For other plugins: putting your plugin on the phone

PocketPhone has a small IPC API (version 1). Copy [docs/PocketPhoneIpc.cs](docs/PocketPhoneIpc.cs)
into your plugin; it needs nothing else, and every call quietly does nothing when PocketPhone isn't
installed. DropBuddy (`PhoneLink.cs`) uses it as a working example.

```csharp
var phone = new PocketPhoneIpc(PluginInterface, "myplugin");      // your app id
phone.RegisterApp("My Plugin", "Skull", 0xE09A3EFF, (pos, size, scale) =>
{
    ImGui.TextUnformatted("Hello from My Plugin!");                // normal ImGui, inside the phone
});
phone.RegisterWidget(62, (pos, size, scale) => { /* small card on the home screen */ });
phone.Notify("Something happened", "Short detail");               // banner
phone.SetBadge("3");                                               // red badge on your tile ("" clears)
phone.OpenApp();                                                   // open the phone on your app
// on unload:
phone.Dispose();
```

Raw call gates, if you'd rather not use the file:

| Label | Type | What it does |
|---|---|---|
| `PocketPhone.ApiVersion` | `Func<int>` | 1 |
| `PocketPhone.Ready` / `PocketPhone.Disposed` | message | PocketPhone loaded / unloading |
| `PocketPhone.Notify` | `Func<string source, string title, string body, bool>` | banner (+ chat if the phone is closed) |
| `PocketPhone.SetBadge` | `Func<string appId, string badge, bool>` | tile badge, up to 3 characters |
| `PocketPhone.RegisterApp` | `Func<string appId, string name, string faIcon, uint rgba, bool>` | adds or updates your tile |
| `PocketPhone.UnregisterApp` | `Func<string appId, bool>` | removes it |
| `PocketPhone.RegisterWidget` / `UnregisterWidget` | `Func<string appId, float height, bool>` / `Func<string, bool>` | home-screen widget |
| `PocketPhone.OpenApp` | `Func<string appIdOrName, bool>` | opens the phone on an app |
| `PocketPhone.IsOpen` | `Func<bool>` | is the phone showing |

You provide `<appId>.PocketPhone.Draw` (and `<appId>.PocketPhone.DrawWidget`) as
`Action<float x, float y, float w, float h, float scale>`; PocketPhone calls it every frame while your
app (or widget) is on screen, with the ImGui cursor at (x, y). Tiles from other plugins carry a small
link mark and vanish when their plugin unloads.

Users can also add their own **shortcut tiles** (Settings → Shortcut tiles) that run any /command.

## Build and install

Needs the .NET 10 SDK (Dalamud API 15). A private copy lives in E:\custom14mods\_tools\dotnet.

```
E:\custom14mods\_tools\dotnet\dotnet.exe build PocketPhone/PocketPhone.csproj -c Release
```

In game: `/xlsettings` → Experimental → Dev Plugin Locations → add the full path to
`E:\custom14mods\_plugins\PocketPhone\PocketPhone\bin\Release\PocketPhone.dll`, save, then enable PocketPhone under
Dev Tools in `/xlplugins`.

## Licence

TODO (Leon): pick a licence before sharing (for example MIT, or AGPL-3.0 to match most Dalamud plugins) and add a LICENSE file.
"PocketPhone" is a working name; to rename, change `<Name>` in the csproj, the namespace, the window id and the command.
