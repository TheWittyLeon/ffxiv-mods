using System;
using System.Collections.Generic;
using System.Linq;
using Dalamud.Game.Command;
using Dalamud.Interface.Windowing;
using Dalamud.IoC;
using Dalamud.Plugin;
using Dalamud.Plugin.Services;
using Lumina.Excel.Sheets;
using MarketHelper.Windows;

namespace MarketHelper;

public sealed class Plugin : IDalamudPlugin
{
    [PluginService] internal static IDalamudPluginInterface PluginInterface { get; private set; } = null!;
    [PluginService] internal static ICommandManager CommandManager { get; private set; } = null!;
    [PluginService] internal static IClientState ClientState { get; private set; } = null!;
    [PluginService] internal static IPlayerState PlayerState { get; private set; } = null!;
    [PluginService] internal static IDataManager DataManager { get; private set; } = null!;
    [PluginService] internal static IFramework Framework { get; private set; } = null!;
    [PluginService] internal static IGameGui GameGui { get; private set; } = null!;
    [PluginService] internal static IGameInventory GameInventory { get; private set; } = null!;
    [PluginService] internal static ITextureProvider TextureProvider { get; private set; } = null!;
    [PluginService] internal static IPluginLog Log { get; private set; } = null!;

    public const string Disclaimer = "Advice only. Nothing is listed or changed for you.";
    private const string Command = "/markethelper";
    private static readonly TimeSpan AutoRefreshEvery = TimeSpan.FromMinutes(15);
    private static readonly TimeSpan ManualRefreshAge = TimeSpan.FromMinutes(1);
    private static readonly TimeSpan NotifyCooldown = TimeSpan.FromHours(1);

    public Configuration Config { get; }
    public PriceService Prices { get; }
    public RetainerReader Reader { get; }

    public readonly WindowSystem WindowSystem = new("MarketHelper");
    private readonly MainWindow mainWindow;
    private readonly PhoneLink phoneLink;

    // Advice, rebuilt on the framework thread when prices, listings or settings change.
    public IReadOnlyList<ListingAdvice> ListingAdvices { get; private set; } = Array.Empty<ListingAdvice>();
    public IReadOnlyList<SellAdvice> SellAdvices { get; private set; } = Array.Empty<SellAdvice>();
    public int UndercutCount { get; private set; }
    public string HomeWorld { get; private set; } = string.Empty;
    public string DataCentre { get; private set; } = string.Empty;
    public IReadOnlyList<string> DcWorlds { get; private set; } = Array.Empty<string>();

    private bool adviceDirty = true;
    private int seenPriceVersion = -1;
    private string lastScope = string.Empty;
    private DateTime nextRecompute = DateTime.MinValue;
    private DateTime lastAutoRefresh = DateTime.MinValue;
    private DateTime nextMissingCheck = DateTime.MinValue;
    private DateTime nextSave = DateTime.MinValue;
    private DateTime lastManualRefresh = DateTime.MinValue;
    private HashSet<string> prevUndercut = new();
    private readonly Dictionary<uint, DateTime> lastNotified = new();

    public Plugin()
    {
        Config = PluginInterface.GetPluginConfig() as Configuration ?? new Configuration();
        Prices = new PriceService();
        Reader = new RetainerReader(this);
        Reader.ListingsChanged += MarkDirty;

        mainWindow = new MainWindow(this);
        WindowSystem.AddWindow(mainWindow);
        phoneLink = new PhoneLink(this);

        CommandManager.AddHandler(Command, new CommandInfo(OnCommand)
        {
            HelpMessage = "Open MarketHelper (advice on what to list or reprice). \"/markethelper refresh\" checks prices now.",
        });

        PluginInterface.UiBuilder.Draw += WindowSystem.Draw;
        PluginInterface.UiBuilder.OpenMainUi += mainWindow.Toggle;
        PluginInterface.UiBuilder.OpenConfigUi += mainWindow.OpenSettings;
        Framework.Update += OnUpdate;
    }

    public void MarkDirty() => adviceDirty = true;

    public void OpenMainWindow() => mainWindow.IsOpen = true;

    /// <summary>The world or data centre prices are compared against ("" when not logged in yet).</summary>
    public string Scope => string.IsNullOrWhiteSpace(Config.Scope) ? HomeWorld : Config.Scope;

    private void OnCommand(string command, string args)
    {
        if (args.Trim().Equals("refresh", StringComparison.OrdinalIgnoreCase))
        {
            RefreshNow();
            return;
        }
        mainWindow.Toggle();
    }

    public bool CanRefreshNow => DateTime.Now - lastManualRefresh > TimeSpan.FromSeconds(30);

    /// <summary>Manual refresh: re-checks every item whose price is older than a minute.</summary>
    public void RefreshNow()
    {
        if (!CanRefreshNow) return;
        lastManualRefresh = DateTime.Now;
        lastAutoRefresh = DateTime.Now;
        RequestPrices(ManualRefreshAge);
    }

    private void RequestPrices(TimeSpan maxAge)
    {
        var scope = Scope;
        if (scope.Length == 0) return;
        var ids = Config.Retainers.SelectMany(r => r.Listings.Select(l => l.ItemId))
            .Concat(HeldItems().Select(h => h.Item.ItemId).Where(Advisor.Sellable))
            .Distinct().ToList();
        Prices.Request(scope, ids, maxAge);
    }

    private IEnumerable<(HeldItem Item, string Where)> HeldItems()
    {
        if (Config.IncludeBags)
            foreach (var h in Reader.Bags) yield return (h, "Bags");
        if (Config.IncludeRetainerInventories)
            foreach (var r in Config.Retainers)
                foreach (var h in r.Inventory) yield return (h, r.Name.Length > 0 ? r.Name : "Retainer");
    }

    private void OnUpdate(IFramework _)
    {
        if (!ClientState.IsLoggedIn) return;
        UpdateWorld();
        Reader.Update();

        var now = DateTime.Now;
        if (Reader.Dirty && now >= nextSave)
        {
            Reader.Dirty = false;
            nextSave = now.AddSeconds(10);
            Config.Save();
            adviceDirty = true;
        }

        if (Scope != lastScope) { lastScope = Scope; adviceDirty = true; prevUndercut.Clear(); }

        var viewing = mainWindow.IsOpen || phoneLink.RecentlyShown;
        if (viewing && Scope.Length > 0)
        {
            if (now - lastAutoRefresh >= AutoRefreshEvery)
            {
                lastAutoRefresh = now;
                RequestPrices(PriceService.CacheTime);
            }
            else if (now >= nextMissingCheck)
            {
                // Items we have never priced (new listing, new loot) get fetched without waiting for the 15 minutes.
                nextMissingCheck = now.AddSeconds(5);
                RequestPrices(TimeSpan.MaxValue);
            }
        }

        var priceVersion = Prices.Version;
        var newPrices = priceVersion != seenPriceVersion;
        if ((adviceDirty || newPrices) && now >= nextRecompute)
        {
            nextRecompute = now.AddSeconds(1);
            adviceDirty = false;
            seenPriceVersion = priceVersion;
            Recompute(newPrices);
        }

        phoneLink.Update();
    }

    private void UpdateWorld()
    {
        if (!PlayerState.IsLoaded) return;
        var hw = PlayerState.HomeWorld.ValueNullable;
        if (hw is not { } w) return;
        var name = w.Name.ExtractText();
        if (name == HomeWorld || name.Length == 0) return;
        HomeWorld = name;
        var dc = w.DataCenter.ValueNullable;
        DataCentre = dc?.Name.ExtractText() ?? string.Empty;
        var dcId = w.DataCenter.RowId;
        DcWorlds = DataManager.GetExcelSheet<World>()
            .Where(x => x.IsPublic && x.DataCenter.RowId == dcId && x.RowId != w.RowId)
            .Select(x => x.Name.ExtractText()).Where(n => n.Length > 0).OrderBy(n => n).ToList();
        adviceDirty = true;
    }

    private void Recompute(bool afterPriceRefresh)
    {
        var scope = Scope;
        var own = Config.Retainers.Select(r => r.Name).Where(n => n.Length > 0).ToHashSet(StringComparer.OrdinalIgnoreCase);

        var listings = new List<ListingAdvice>();
        foreach (var r in Config.Retainers)
            foreach (var l in r.Listings)
                listings.Add(Advisor.ForListing(r, l, scope.Length > 0 ? Prices.Get(scope, l.ItemId) : null, own, Config.AbovePercent));
        ListingAdvices = listings
            .OrderBy(a => a.State == ListingState.Undercut ? 0 : a.State == ListingState.Lowest ? 1 : 2)
            .ThenBy(a => a.Retainer.Name).ThenBy(a => Advisor.ItemName(a.Listing.ItemId)).ToList();
        UndercutCount = listings.Count(a => a.State == ListingState.Undercut);

        var listedQty = Config.Retainers.SelectMany(r => r.Listings).GroupBy(l => l.ItemId).ToDictionary(g => g.Key, g => g.Sum(l => l.Quantity));
        SellAdvices = HeldItems()
            .Where(h => Advisor.Sellable(h.Item.ItemId))
            .GroupBy(h => (h.Item.ItemId, h.Item.Hq))
            .Select(g => Advisor.ForHeld(g.Key.ItemId, g.Key.Hq, g.Sum(x => x.Item.Quantity),
                string.Join(", ", g.Select(x => x.Where).Distinct()),
                scope.Length > 0 ? Prices.Get(scope, g.Key.ItemId) : null, own, listedQty.GetValueOrDefault(g.Key.ItemId)))
            .OrderByDescending(s => s.Total * Math.Clamp(s.PerDay, 0.1f, 10f)).ThenByDescending(s => s.Total).ToList();

        // Banners for listings that became undercut since the last price refresh (once per item per hour).
        var undercutNow = listings.Where(a => a.State == ListingState.Undercut).ToList();
        var keys = undercutNow.Select(Key).ToHashSet();
        if (afterPriceRefresh && Config.NotifyUndercut)
        {
            var now = DateTime.Now;
            var fresh = undercutNow.Where(a => !prevUndercut.Contains(Key(a)))
                .Where(a => !lastNotified.TryGetValue(a.Listing.ItemId, out var t) || now - t >= NotifyCooldown)
                .GroupBy(a => a.Listing.ItemId).Select(g => g.First()).ToList();
            foreach (var a in fresh) lastNotified[a.Listing.ItemId] = now;
            if (fresh.Count > 3)
                phoneLink.Notify($"{fresh.Count} listings undercut", "Open MarketHelper to see the details.");
            else
                foreach (var a in fresh)
                    phoneLink.Notify($"Undercut: {Advisor.ItemName(a.Listing.ItemId)}{(a.Listing.Hq ? " (HQ)" : "")}",
                        $"Yours {Advisor.Gil(a.Listing.UnitPrice)}, lowest {Advisor.Gil(a.LowestOther)}{a.LowestWhere}");
        }
        if (afterPriceRefresh) prevUndercut = keys;
        else prevUndercut.IntersectWith(keys);
    }

    private static string Key(ListingAdvice a) => $"{a.Retainer.RetainerId}:{a.Listing.Slot}:{a.Listing.ItemId}:{a.Listing.UnitPrice}";

    public void ForgetRetainer(ulong id)
    {
        Config.Retainers.RemoveAll(r => r.RetainerId == id);
        Config.Save();
        adviceDirty = true;
    }

    public void Dispose()
    {
        Framework.Update -= OnUpdate;
        Reader.ListingsChanged -= MarkDirty;
        if (Reader.Dirty) Config.Save();
        phoneLink.Dispose();
        Prices.Dispose();
        PluginInterface.UiBuilder.Draw -= WindowSystem.Draw;
        PluginInterface.UiBuilder.OpenMainUi -= mainWindow.Toggle;
        PluginInterface.UiBuilder.OpenConfigUi -= mainWindow.OpenSettings;
        WindowSystem.RemoveAllWindows();
        CommandManager.RemoveHandler(Command);
    }
}
