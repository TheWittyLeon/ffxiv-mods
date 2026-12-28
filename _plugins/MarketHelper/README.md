# MarketHelper

Advice on your market board listings. **Advice only. Nothing is listed or changed for you.**
It never lists, buys, reprices or clicks anything, and has no game hooks. It only reads what the game is already showing you.

- **My listings**: when you open a retainer's sell list ("Sell items in your inventory on the market"), MarketHelper
  reads that retainer's listings and prices and remembers them (with "last seen" so you can tell when it's stale).
  Each listing gets advice: undercut by X / you're lowest / price is X% above recent sales / sells slowly.
  Your own retainers' listings are ignored when looking for the cheapest competitor.
- **Worth listing**: tradeable items in your bags (live) and in your retainers' bags (read when you open them),
  with ~gil each, ~total and sales per day, sorted by value. Untradeable / not-on-market items are hidden.
- **Prices**: Universalis public API. Only item ids and the chosen world or data-centre name are sent; never
  character or retainer names. Up to 100 items per request, at most one request every 2 seconds, kept 10 minutes.
  Auto refresh every 15 minutes while the window or the phone app is open; "Refresh prices" re-checks anything
  older than 1 minute (30 s cooldown on the button).
- **Phone** (PocketPhone, optional): "Market" app tile (gold coins), badge = number of undercut listings, a banner
  when a listing becomes undercut after a price refresh (once per item per hour; one summary banner if more than 3).

Command: `/markethelper` (window), `/markethelper refresh`.

Retainer names and listings are stored only in the plugin's own config on this PC.

## Build and install

```
E:\custom14mods\_tools\dotnet\dotnet.exe build MarketHelper/MarketHelper.csproj -c Release
```

In game: `/xlsettings` -> Experimental -> Dev Plugin Locations -> add
`E:\custom14mods\_plugins\MarketHelper\MarketHelper\bin\Release\MarketHelper.dll`, save, then enable MarketHelper
under Dev Tools in `/xlplugins`.
