# CraftPlanner

Plan a craft from the game's own recipe data, see what you're missing, farm it with PocketPhone, and hand the
crafting to Artisan.

- **Pick**: search any craftable item, set how many you want. If several jobs can make it, pick the job.
- **Recipe tree**: every in-between craft is expanded (crafts = need / items per craft, rounded up). Crystals,
  shards and clusters count as materials. Items without a recipe are raw materials. Loops are stopped.
  Intermediates that several jobs can make get a small job picker in the tree.
- **Use what I have of intermediate crafts**: owned ingots, cloth etc. are used before crafting more.
- **Raw materials**: need / have / missing. Counts NQ + HQ in your bags and crystal tab only (not retainers,
  saddlebags or the armoury chest).
- **Add missing to farm list**: puts every missing raw material on PocketPhone's Farm list with goal =
  have + missing (the phone picks gathering, fishing or mobs). Items the phone can't farm are shown as
  "Buy these" (with an NPC vendor price when the item is sold by a gil shop). **Start farming** starts the
  phone's Farm list.
- **Craft with Artisan**: once everything is in your bags, re-checks your bags and asks Artisan to craft each
  recipe in order (deepest in-between items first, the final item last), one at a time, waiting while Artisan
  is busy. Only runs when you press the button.
- **Copy as text**: the material list and crafting order, for use without the phone.

Phone: "CraftPlanner" app (hammer, copper). Badge = missing materials for the current plan; a banner
"Materials ready for 3x Darksteel Ingot" when the last one comes in.

Command: `/craftplanner` (window), `/craftplanner <item name>` (plan that item).

## IPC used
- PocketPhone: `PocketPhone.Farm.Add` (uint itemId, int goal, string source) -> bool, `PocketPhone.Farm.Run` () -> bool,
  `PocketPhone.Farm.IsRunning` () -> bool, plus the app/badge/notify calls in PocketPhoneIpc.cs (app id `craftplanner`).
- Artisan (checked in 5.0.4.0): `Artisan.CraftItem` (ushort recipeId, int amount) action, `Artisan.IsBusy` () -> bool.

## Build
```
/e/custom14mods/_tools/dotnet/dotnet.exe build -c Release
```
Dev plugin path: `E:\custom14mods\_plugins\CraftPlanner\CraftPlanner\bin\Release\CraftPlanner.dll`
