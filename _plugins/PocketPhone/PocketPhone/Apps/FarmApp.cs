using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Text.Json;
using System.Threading.Tasks;
using Dalamud.Bindings.ImGui;
using Dalamud.Game.ClientState.Conditions;
using Dalamud.Interface;
using Dalamud.Interface.Textures;
using Dalamud.Interface.Utility.Raii;
using FFXIVClientStructs.FFXIV.Client.Game;
using PocketPhone.Phone;

namespace PocketPhone.Apps;

/// <summary>
/// A shopping list that farms itself. Each item is handed to the plugin that fits where it comes from:
/// GatherBuddy Reborn (gathering / fishing), DropBuddy (mob drops) or AutoDuty (dungeon, trial and raid drops,
/// Support mode by default so no other players are involved). Each step stops when your bags reach the goal.
/// </summary>
public sealed class FarmApp : PhoneApp, IHomeWidget, IDisposable
{
    public FarmApp(Plugin plugin) : base(plugin) { }

    public override string Id => "farm";
    public override string Name => "Farm list";
    public override FontAwesomeIcon Icon => FontAwesomeIcon.ClipboardList;
    public override Vector4 Accent => new(0.96f, 0.73f, 0.26f, 1f);

    private static readonly string[] DutyModes = { "Support", "Trust", "Regular" };

    // ---- item sources -------------------------------------------------------------------------

    private sealed record Duty(uint InstanceId, uint Territory, string Name, int Level);

    private sealed class Sources
    {
        public readonly Dictionary<uint, bool> Gather = new();          // item -> is fish
        public readonly HashSet<uint> Mob = new();
        public readonly Dictionary<uint, List<Duty>> Duties = new();
        public readonly List<(uint Id, string Name, uint Icon)> Items = new();
        /// <summary>Item -> the zones (territories) it can be gathered, fished or hunted in.</summary>
        public readonly Dictionary<uint, HashSet<uint>> Zones = new();
        /// <summary>Territory -> its region (La Noscea, Thanalan, ...), to keep stops in one region together.</summary>
        public readonly Dictionary<uint, uint> Region = new();

        /// <summary>Items only on timed nodes -> their daily windows (Eorzea minutes from midnight, length).</summary>
        public readonly Dictionary<uint, List<(int Start, int Length)>> Windows = new();

        /// <summary>Timed items -> where one of their timed nodes is (zone and rough world X/Z), to head there early.</summary>
        public readonly Dictionary<uint, (uint Territory, Vector3 Pos)> Spots = new();

        public void AddZone(uint item, uint territory)
        {
            if (item == 0 || territory == 0) return;
            if (!Zones.TryGetValue(item, out var set)) Zones[item] = set = new();
            set.Add(territory);
        }
    }

    private Task<Sources>? sources;

    private static Sources Load()
    {
        try { return LoadInner(); }
        catch (Exception e)
        {
            Plugin.Log.Error(e, "Farm: could not load item data");
            return new Sources();
        }
    }

    private static Sources LoadInner()
    {
        var src = new Sources();
        var dm = Plugin.DataManager;
        foreach (var g in dm.GetExcelSheet<Lumina.Excel.Sheets.GatheringItem>()) if (g.Item.RowId != 0) src.Gather.TryAdd(g.Item.RowId, false);
        foreach (var f in dm.GetExcelSheet<Lumina.Excel.Sheets.FishParameter>()) if (f.Item.RowId != 0) src.Gather.TryAdd(f.Item.RowId, true);
        foreach (var f in dm.GetExcelSheet<Lumina.Excel.Sheets.SpearfishingItem>()) if (f.Item.RowId != 0) src.Gather.TryAdd(f.Item.RowId, true);

        // Where things are, for "Best order".
        try
        {
            foreach (var t in dm.GetExcelSheet<Lumina.Excel.Sheets.TerritoryType>())
                if (t.PlaceNameRegion.RowId != 0) src.Region[t.RowId] = t.PlaceNameRegion.RowId;
            var gItem = new Dictionary<uint, uint>();
            foreach (var g in dm.GetExcelSheet<Lumina.Excel.Sheets.GatheringItem>()) gItem[g.RowId] = g.Item.RowId;
            // Timed nodes: GatheringPointTransient has the windows, as hhmm Eorzea times.
            static int Hm(int v) => v / 100 * 60 + v % 100;
            var transient = dm.GetExcelSheet<Lumina.Excel.Sheets.GatheringPointTransient>();
            var untimed = new HashSet<uint>();
            var timed = new Dictionary<uint, List<(int, int)>>();
            // Real zones only: the game data also has unused copies of many nodes in a dummy territory (1).
            var realZone = dm.GetExcelSheet<Lumina.Excel.Sheets.TerritoryType>()
                .Where(t => t.RowId > 1 && t.PlaceName.RowId != 0 && t.Map.RowId != 0).Select(t => t.RowId).ToHashSet();
            foreach (var p in dm.GetExcelSheet<Lumina.Excel.Sheets.GatheringPoint>())
            {
                if (!realZone.Contains(p.TerritoryType.RowId) || p.GatheringPointBase.ValueNullable is not { } b) continue;
                var wins = new List<(int, int)>();
                if (transient.TryGetRow(p.RowId, out var tr))
                {
                    if (tr.GatheringRarePopTimeTable.ValueNullable is { } pop)
                        for (var i = 0; i < pop.StartTime.Count; i++)
                            if (pop.Duration[i] > 0) wins.Add((Hm(pop.StartTime[i]) % 1440, Hm(pop.Duration[i])));
                    if (tr.EphemeralStartTime != 65535 && tr.EphemeralEndTime != 65535 && tr.EphemeralStartTime != tr.EphemeralEndTime)
                    {
                        var st = Hm(tr.EphemeralStartTime); var en = Hm(tr.EphemeralEndTime);
                        wins.Add((st % 1440, ((en - st) % 1440 + 1440) % 1440));
                    }
                }
                var spot = wins.Count > 0 && dm.GetExcelSheet<Lumina.Excel.Sheets.ExportedGatheringPoint>().TryGetRow(b.RowId, out var xp)
                    ? (p.TerritoryType.RowId, new Vector3(xp.X, 0, xp.Y)) : ((uint, Vector3)?)null;
                foreach (var r in b.Item)
                {
                    if (!gItem.TryGetValue(r.RowId, out var item) || item == 0) continue;
                    src.AddZone(item, p.TerritoryType.RowId);
                    if (spot is { } sp) src.Spots.TryAdd(item, sp);
                    if (wins.Count == 0) untimed.Add(item);
                    else (timed.TryGetValue(item, out var l) ? l : timed[item] = new()).AddRange(wins);
                }
            }
            foreach (var (item, wins) in timed)
                if (!untimed.Contains(item)) src.Windows[item] = wins.Distinct().ToList();
            foreach (var f in dm.GetExcelSheet<Lumina.Excel.Sheets.FishingSpot>())
                foreach (var r in f.Item) src.AddZone(r.RowId, f.TerritoryType.RowId);
        }
        catch (Exception e) { Plugin.Log.Warning(e, "Farm: could not read gathering spots"); }

        var dir = Plugin.PluginInterface.AssemblyLocation.Directory?.FullName ?? ".";
        try
        {
            using var doc = JsonDocument.Parse(File.ReadAllText(Path.Combine(dir, "drops.json")));
            if (doc.RootElement.TryGetProperty("items", out var items) || doc.RootElement.TryGetProperty("Items", out items))
                foreach (var p in items.EnumerateObject())
                    if (uint.TryParse(p.Name, out var id)) src.Mob.Add(id);
            // Mob zones: spawn points name a map (-> its zone); mobs without points name zones by place name.
            if (doc.RootElement.TryGetProperty("mobs", out var mobs))
            {
                var maps = dm.GetExcelSheet<Lumina.Excel.Sheets.Map>();
                var byPlace = new Dictionary<uint, List<uint>>();
                foreach (var t in dm.GetExcelSheet<Lumina.Excel.Sheets.TerritoryType>())
                    if (t.PlaceName.RowId != 0 && t.Aetheryte.RowId != 0)
                        (byPlace.TryGetValue(t.PlaceName.RowId, out var l) ? l : byPlace[t.PlaceName.RowId] = new()).Add(t.RowId);
                var mobZones = new Dictionary<string, List<uint>>();
                foreach (var m in mobs.EnumerateObject())
                {
                    var zs = new List<uint>();
                    if (m.Value.TryGetProperty("p", out var pts))
                        foreach (var pt in pts.EnumerateArray())
                            if (pt.GetArrayLength() > 0 && maps.TryGetRow(pt[0].GetUInt32(), out var map) && map.TerritoryType.RowId != 0) zs.Add(map.TerritoryType.RowId);
                    if (zs.Count == 0 && m.Value.TryGetProperty("z", out var z))
                        foreach (var pl in z.EnumerateArray())
                            if (byPlace.TryGetValue(pl.GetUInt32(), out var ts)) zs.AddRange(ts);
                    mobZones[m.Name] = zs;
                }
                if (items.ValueKind == JsonValueKind.Object)
                    foreach (var p in items.EnumerateObject())
                        if (uint.TryParse(p.Name, out var id))
                            foreach (var mob in p.Value.EnumerateArray())
                                if (mobZones.TryGetValue(mob.ToString(), out var zs)) foreach (var t in zs) src.AddZone(id, t);
            }
        }
        catch (Exception e) { Plugin.Log.Warning(e, "Farm: no mob drop data"); }

        try
        {
            // InstanceContent id (Teamcraft) -> the duty in the game's own list.
            var byInstance = new Dictionary<uint, Duty>();
            foreach (var c in dm.GetExcelSheet<Lumina.Excel.Sheets.ContentFinderCondition>())
            {
                if (c.ContentLinkType != 1 || c.Content.RowId == 0 || c.TerritoryType.RowId == 0) continue;
                var name = c.Name.ExtractText();
                if (name.Length == 0) continue;
                name = char.ToUpperInvariant(name[0]) + name[1..];
                byInstance.TryAdd(c.Content.RowId, new Duty(c.Content.RowId, c.TerritoryType.RowId, name, c.ClassJobLevelRequired));
            }
            using var doc = JsonDocument.Parse(File.ReadAllText(Path.Combine(dir, "duty_drops.json")));
            foreach (var p in doc.RootElement.GetProperty("items").EnumerateObject())
            {
                if (!uint.TryParse(p.Name, out var id)) continue;
                var list = new List<Duty>();
                foreach (var inst in p.Value.EnumerateArray())
                    if (byInstance.TryGetValue(inst.GetUInt32(), out var d)) list.Add(d);
                if (list.Count > 0) src.Duties[id] = list.OrderBy(d => d.Level).ToList();
            }
        }
        catch (Exception e) { Plugin.Log.Warning(e, "Farm: no duty drop data"); }

        var sheet = dm.GetExcelSheet<Lumina.Excel.Sheets.Item>();
        foreach (var id in src.Gather.Keys.Concat(src.Mob).Concat(src.Duties.Keys).Distinct())
        {
            if (!sheet.TryGetRow(id, out var it)) continue;
            var n = it.Name.ExtractText();
            if (n.Length > 0) src.Items.Add((id, n, it.Icon));
        }
        src.Items.Sort((a, b) => string.Compare(a.Name, b.Name, StringComparison.OrdinalIgnoreCase));
        return src;
    }

    // ---- timed nodes (Eorzea time) ---------------------------------------------------------------

    /// <summary>Eorzea minutes since midnight. One Eorzea minute is 35/12 real seconds.</summary>
    private static double EorzeaMinute() => DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() * 144.0 / 7.0 / 60000.0 % 1440.0;

    private static double RealMinutes(double etMinutes) => etMinutes * 35.0 / 12.0 / 60.0;

    private List<(int Start, int Length)>? WindowsOf(FarmEntry e) =>
        e.Source == "gather" && sources is { IsCompleted: true } t && t.Result.Windows.TryGetValue(e.ItemId, out var w) ? w : null;

    /// <summary>For a timed item: (up now, Eorzea minutes left if up / until it opens if not). Null for untimed items.</summary>
    private (bool Up, double Minutes)? Timing(FarmEntry e)
    {
        var w = WindowsOf(e);
        if (w == null || w.Count == 0) return null;
        var now = EorzeaMinute();
        double bestLeft = -1, soonest = double.MaxValue;
        foreach (var (st, len) in w)
        {
            var since = ((now - st) % 1440 + 1440) % 1440;
            if (since < len) bestLeft = Math.Max(bestLeft, len - since);
            else soonest = Math.Min(soonest, 1440 - since);
        }
        return bestLeft >= 0 ? (true, bestLeft) : (false, soonest);
    }

    /// <summary>Can this step be worked on now? Timed items need their node up with a few minutes still to go.</summary>
    private bool AvailableNow(FarmEntry e) => Timing(e) is not { } t || (t.Up && t.Minutes >= 8);

    /// <summary>Eorzea minutes until this timed item can be worked on (0 = now). A node about to close counts its next window.</summary>
    private double UsableIn(FarmEntry e)
    {
        var w = WindowsOf(e);
        if (w == null || w.Count == 0) return 0;
        var now = EorzeaMinute();
        var best = double.MaxValue;
        foreach (var (st, len) in w)
        {
            var since = ((now - st) % 1440 + 1440) % 1440;
            best = Math.Min(best, since < len && len - since >= 8 ? 0 : 1440 - since);
        }
        return best;
    }

    private string TimingText(FarmEntry e) => Timing(e) switch
    {
        null => string.Empty,
        { Up: true } t when t.Minutes >= 8 => $"up now ({Math.Max(1, Math.Round(RealMinutes(t.Minutes)))}m left)",
        { Up: true } => $"closing, next in {Math.Max(1, Math.Round(RealMinutes(UsableIn(e))))} min",
        { } t => $"up in {Math.Max(1, Math.Round(RealMinutes(t.Minutes)))} min",
    };

    /// <summary>
    /// The timed items still to do, in the order they'll come up (the one just gathered included, with its
    /// next window), e.g. "Timed next: Spruce Log in 12 min, then Darksteel Ore in 40 min".
    /// </summary>
    private string TimedQueue()
    {
        var next = List
            .Where(e => e != step && counts.GetValueOrDefault(e.Id) < e.Goal && !skippedThisRun.Contains(e.Id) && Timing(e) != null)
            .OrderBy(UsableIn) // up now first, then whichever opens soonest
            .Take(3)
            .Select(e => UsableIn(e) == 0 ? $"{e.Name} now" : $"{e.Name} in {Math.Max(1, Math.Round(RealMinutes(UsableIn(e))))} min")
            .ToList();
        return next.Count == 0 ? string.Empty : "Timed next: " + string.Join(", then ", next);
    }

    // ---- heading to a timed node early ----------------------------------------------------------

    /// <summary>How long (real minutes) before a window opens the phone leaves to be there on time.</summary>
    private const double LeadMinutes = 1.5;

    private FarmEntry? headingTo;
    private DateTime headingSince;
    private bool headingRetried;

    private (uint Territory, Vector3 Pos)? SpotOf(FarmEntry e) =>
        sources is { IsCompleted: true } t && t.Result.Spots.TryGetValue(e.ItemId, out var sp) ? sp : null;

    private static bool Settled =>
        !Plugin.Condition[ConditionFlag.InCombat] && !Plugin.Condition[ConditionFlag.BoundByDuty]
        && !Plugin.Condition[ConditionFlag.BetweenAreas] && !Plugin.Condition[ConditionFlag.Casting];

    /// <summary>
    /// A timed node in another zone opens within LeadMinutes: pause what we're doing (never a duty, never in
    /// combat), teleport to the aetheryte nearest the node, and wait there so the window isn't spent travelling.
    /// </summary>
    private bool TryHeadEarly(FarmEntry? cur)
    {
        if (!Settled || cur?.Source == "duty" || (cur != null && Timing(cur) != null)) return false;
        var target = List
            .Where(e => e != cur && Timing(e) != null && !AvailableNow(e) && counts.GetValueOrDefault(e.Id) < e.Goal && !skippedThisRun.Contains(e.Id))
            .Select(e => (e, m: RealMinutes(UsableIn(e))))
            .Where(x => x.m <= LeadMinutes)
            .OrderBy(x => x.m)
            .Select(x => x.e)
            .FirstOrDefault();
        if (target == null || SpotOf(target) is not { } spot || spot.Territory == Plugin.ClientState.TerritoryType) return false;
        if (Navigation.NearestAetheryte(spot.Territory, spot.Pos) is not { } ae) return false;
        if (cur != null) { StopStep(); resumeTo = cur; step = null; }
        waitingFor = null;
        headingTo = target;
        headingSince = DateTime.Now;
        headingRetried = false;
        var ok = Navigation.Teleport(ae.Id);
        Plugin.Log.Information($"Farm: heading to {target.Name} early via {ae.Name} (teleport {(ok ? "started" : "refused")})");
        Plugin.Notifications.Push(this, $"{target.Name} opens soon", cur != null ? $"Going there now; {cur.Name} after." : "Going there now.");
        return true;
    }

    /// <summary>While heading to a timed node early. Returns true when it handled this tick.</summary>
    private bool TickHeading()
    {
        if (headingTo is not { } t) return false;
        if (counts.GetValueOrDefault(t.Id) >= t.Goal || skippedThisRun.Contains(t.Id) || !List.Contains(t))
        {
            headingTo = null;
            NextStep();
            return true;
        }
        if (AvailableNow(t))
        {
            headingTo = null;
            step = t;
            retries = 0;
            BeginStep();
            return true;
        }
        var mins = RealMinutes(UsableIn(t));
        if (mins > LeadMinutes + 1)
        {
            // The window went by (long teleport, game hiccup): carry on with the list instead of waiting a whole day.
            headingTo = null;
            NextStep();
            return true;
        }
        var there = SpotOf(t) is { } sp && sp.Territory == Plugin.ClientState.TerritoryType;
        if (!there && !headingRetried && Settled && (DateTime.Now - headingSince).TotalSeconds > 40
            && SpotOf(t) is { } sp2 && Navigation.NearestAetheryte(sp2.Territory, sp2.Pos) is { } ae)
        {
            headingRetried = true;
            Navigation.Teleport(ae.Id);
        }
        runNote = there
            ? $"Waiting at {t.Name}'s node zone: opens in {Math.Max(1, Math.Round(mins))} min."
            : $"Heading to {t.Name} early: opens in {Math.Max(1, Math.Round(mins))} min.";
        return true;
    }

    private readonly HashSet<Guid> skippedThisRun = new();
    private FarmEntry? resumeTo;
    private FarmEntry? waitingFor;

    // ---- best order ----------------------------------------------------------------------------

    /// <summary>
    /// Reorders the list for the least travel: dungeons first (they queue from anywhere and bring you back), then one
    /// stop per zone, starting where you are, picking each time the zone that covers the most of what's left and
    /// staying in the same region when it can. In each zone: gathering, then fishing, then mobs. Done items go last.
    /// </summary>
    private void BestOrder()
    {
        sources ??= Task.Run(Load);
        if (sources is not { IsCompleted: true } t) { runNote = "Still loading item data, tap Sort again in a moment."; return; }
        var src = t.Result;
        var open = List.Where(e => counts.GetValueOrDefault(e.Id) < e.Goal).ToList();
        var doneItems = List.Except(open).ToList();
        var result = new List<FarmEntry>();

        result.AddRange(open.Where(e => e.Source == "duty").OrderBy(e => e.DutyName, StringComparer.OrdinalIgnoreCase));
        var left = open.Where(e => e.Source != "duty" && src.Zones.ContainsKey(e.ItemId)).ToList();
        var unknown = open.Where(e => e.Source != "duty" && !src.Zones.ContainsKey(e.ItemId)).ToList();

        int Kind(FarmEntry e) => e.Source switch { "gather" => 0, "fish" => 1, _ => 2 };
        uint here = Plugin.ClientState.TerritoryType;
        var stops = 0;
        while (left.Count > 0)
        {
            var region = src.Region.GetValueOrDefault(here);
            var zone = left.SelectMany(e => src.Zones[e.ItemId]).Distinct()
                .OrderByDescending(z => left.Count(e => src.Zones[e.ItemId].Contains(z)))
                .ThenByDescending(z => z == here)
                .ThenByDescending(z => region != 0 && src.Region.GetValueOrDefault(z) == region)
                .First();
            var atZone = left.Where(e => src.Zones[e.ItemId].Contains(zone)).OrderBy(Kind).ToList();
            foreach (var e in atZone) e.Territory = zone;
            result.AddRange(atZone);
            left.RemoveAll(atZone.Contains);
            here = zone;
            stops++;
        }
        result.AddRange(unknown);
        // Timed items whose node is up now or opens within ~2 real minutes go first, soonest to close first.
        var soon = result.Where(e => Timing(e) is { } tm && (tm.Up ? tm.Minutes >= 8 : RealMinutes(tm.Minutes) <= 2))
            .OrderBy(e => Timing(e)!.Value.Up ? 0 : 1).ThenBy(e => Timing(e)!.Value.Minutes).ToList();
        result.RemoveAll(soon.Contains);
        result.InsertRange(0, soon);
        result.AddRange(doneItems);

        List.Clear();
        List.AddRange(result);
        Plugin.Config.Save();
        runNote = $"Sorted: {stops} zone stop{(stops == 1 ? "" : "s")}" +
                  (result.Any(e => e.Source == "duty" && open.Contains(e)) ? ", duties first" : "") +
                  (unknown.Count > 0 ? $", {unknown.Count} without a known spot at the end" : "") + ".";
    }

    // ---- counting ------------------------------------------------------------------------------

    /// <summary>Progress of an entry: items in your bags, or for a kill goal ("kill" source) DropBuddy's kill count.</summary>
    private int Have(FarmEntry e)
    {
        if (e.Source != "kill") return Count(e.ItemId);
        if (!IsLoaded("DropBuddy")) return 0;
        try { return Math.Max(0, Plugin.PluginInterface.GetIpcSubscriber<uint, int>("DropBuddy.MobKills").InvokeFunc(e.ItemId)); }
        catch { return 0; }
    }

    private unsafe int Count(uint itemId)
    {
        var im = InventoryManager.Instance();
        if (im == null) return 0;
        var armoury = Plugin.Config.FarmCountArmoury;
        var n = im->GetInventoryItemCount(itemId, false, false, armoury) + im->GetInventoryItemCount(itemId, true, false, armoury);
        if (Plugin.Config.FarmCountSaddlebag)
            foreach (var t in new[] { InventoryType.SaddleBag1, InventoryType.SaddleBag2, InventoryType.PremiumSaddleBag1, InventoryType.PremiumSaddleBag2 })
                n += (int)(im->GetItemCountInContainer(itemId, t, false) + im->GetItemCountInContainer(itemId, t, true));
        return n;
    }

    private static unsafe bool BagsFull()
    {
        var im = InventoryManager.Instance();
        return im != null && im->GetEmptySlotsInBag() == 0;
    }

    // ---- running -------------------------------------------------------------------------------

    private bool running;
    private FarmEntry? step;
    private DateTime stepStarted;
    private int retries;
    private bool startedOk;
    private DateTime lastAlive;
    private DateTime nextTick = DateTime.MinValue;
    private readonly Dictionary<Guid, int> counts = new();
    private string runNote = string.Empty;

    private List<FarmEntry> List => Plugin.Config.FarmList;

    public override string? Badge => running ? "on" : null;

    private static bool IsLoaded(params string[] names) =>
        Plugin.PluginInterface.InstalledPlugins.Any(p => p.IsLoaded && names.Contains(p.InternalName));

    private static T? Ipc<T>(string label)
    {
        try { return Plugin.PluginInterface.GetIpcSubscriber<T>(label).InvokeFunc(); }
        catch { return default; }
    }

    private static void IpcAction(string label)
    {
        try { Plugin.PluginInterface.GetIpcSubscriber<object>(label).InvokeAction(); }
        catch { /* plugin gone */ }
    }

    private static void SetAutoGather(bool on)
    {
        try { Plugin.PluginInterface.GetIpcSubscriber<bool, object>("GatherBuddyReborn.SetAutoGatherEnabled").InvokeAction(on); }
        catch { GameChat.PluginCommand(on ? "/gatherbuddy auto on" : "/gatherbuddy auto off"); }
    }

    /// <summary>
    /// Hands one item to GatherBuddy Reborn's automation: it makes its own auto-gather list for it, travels,
    /// walks to the nodes and gathers until you have the goal. (/gather alone only teleports and flags the map.)
    /// </summary>
    private static string? gatherRunId;

    /// <summary>Why GatherBuddy ended our run, from its own result, or null.</summary>
    private static string? GatherEndReason()
    {
        if (gatherRunId == null) return null;
        try
        {
            var r = Plugin.PluginInterface.GetIpcSubscriber<string, string>("GatherBuddyReborn.AutoGather.GetResult").InvokeFunc(gatherRunId);
            Plugin.Log.Information($"Farm: GBR result: {r}");
            var j = Newtonsoft.Json.Linq.JObject.Parse(r ?? "{}");
            foreach (var key in new[] { "reason", "message", "error", "stopReason", "state" })
                if (j[key] is { Type: Newtonsoft.Json.Linq.JTokenType.String } t && ((string?)t)?.Length > 0) return (string?)t;
        }
        catch (Exception ex) { Plugin.Log.Debug(ex, "Farm: GBR result"); }
        return null;
    }

    private DateTime yesNoSince = DateTime.MinValue;

    private static string? abandonText;

    /// <summary>The game's own "Abandon the gathering node? ..." prompt text (Addon row 12679), in your client language.</summary>
    private static string AbandonText => abandonText ??=
        Plugin.DataManager.GetExcelSheet<Lumina.Excel.Sheets.Addon>().TryGetRow(12679, out var a) ? Norm(a.Text.ExtractText()) : string.Empty;

    private static string Norm(string s) => string.Join(' ', s.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries));

    /// <summary>
    /// GatherBuddy can leave a node before it is empty; on timed nodes the game then asks "Abandon the gathering
    /// node?" and nobody answers, so you sit there and miss the next node. While the list runs, that exact prompt
    /// (and no other) gets a Yes after a second.
    /// </summary>
    private unsafe void AnswerLeaveNode()
    {
        if (!Plugin.Condition[ConditionFlag.Gathering] || step is { Source: not ("gather" or "fish") } || AbandonText.Length == 0)
        {
            yesNoSince = DateTime.MinValue;
            return;
        }
        var ptr = Plugin.GameGui.GetAddonByName("SelectYesno", 1);
        if (ptr.IsNull || !ptr.IsVisible) { yesNoSince = DateTime.MinValue; return; }
        var addon = (FFXIVClientStructs.FFXIV.Client.UI.AddonSelectYesno*)ptr.Address;
        var text = addon->PromptText != null ? Norm(addon->PromptText->NodeText.ToString()) : string.Empty;
        if (!text.Equals(AbandonText, StringComparison.OrdinalIgnoreCase)) { yesNoSince = DateTime.MinValue; return; }
        if (yesNoSince == DateTime.MinValue) { yesNoSince = DateTime.Now; return; }
        if ((DateTime.Now - yesNoSince).TotalSeconds < 1) return;
        yesNoSince = DateTime.MinValue;
        Plugin.Log.Information("Farm: answering Yes to the game's \"Abandon the gathering node?\" so the list can move on");
        ((FFXIVClientStructs.FFXIV.Component.GUI.AtkUnitBase*)addon)->FireCallbackInt(0);
    }

    // ---- stuck warning ----
    private int progressCount = -1;
    private DateTime progressAt;
    private bool stuckWarned;

    private unsafe string WaitingOn(FarmEntry e)
    {
        if (Plugin.Condition[ConditionFlag.Gathering])
        {
            var yn = Plugin.GameGui.GetAddonByName("SelectYesno", 1);
            return !yn.IsNull && yn.IsVisible ? "a Yes/No prompt on the gathering node" : "you're still on a gathering node";
        }
        if (Plugin.Condition[ConditionFlag.BetweenAreas]) return "a loading screen";
        return e.Source switch
        {
            "gather" or "fish" => HelperAlive(e) ? "GatherBuddy, which is running but bringing nothing in" : "GatherBuddy, which isn't running",
            "mob" => HelperAlive(e) ? "DropBuddy, which is hunting but nothing has dropped" : "DropBuddy, which isn't hunting",
            "kill" => HelperAlive(e) ? "DropBuddy, which is hunting but hasn't counted a kill" : "DropBuddy, which isn't hunting",
            "duty" => "AutoDuty",
            _ => "the helper plugin",
        };
    }

    private static bool StartGatherRun(FarmEntry e, bool timed = false)
    {
        gatherRunId = null;
        try
        {
            if (!Plugin.PluginInterface.GetIpcSubscriber<uint, bool>("GatherBuddyReborn.AutoGather.CanGather").InvokeFunc(e.ItemId))
            {
                Plugin.Log.Information($"Farm: GBR says it can't auto-gather {e.Name} ({e.ItemId})");
                return false;
            }
            var req = new Newtonsoft.Json.Linq.JObject
            {
                ["Name"] = "PocketPhone farm",
                // Timed nodes: ask for a few more than needed, so GatherBuddy empties the node instead of leaving it
                // part-gathered (which brings up the game's "Abandon the gathering node?" prompt).
                ["Items"] = new Newtonsoft.Json.Linq.JArray(new Newtonsoft.Json.Linq.JObject { ["ItemId"] = e.ItemId, ["Quantity"] = timed ? e.Goal + 40 : e.Goal }),
                ["Exclusive"] = true,
                ["CountRetainers"] = false,
            };
            var answer = Plugin.PluginInterface.GetIpcSubscriber<string, string>("GatherBuddyReborn.AutoGather.StartList").InvokeFunc(req.ToString(Newtonsoft.Json.Formatting.None));
            try { gatherRunId = (string?)Newtonsoft.Json.Linq.JObject.Parse(answer ?? "{}")["runId"]; } catch { gatherRunId = null; }
            Plugin.Log.Information($"Farm: GBR start for {e.Name}: {answer}");
            try
            {
                var j = Newtonsoft.Json.Linq.JObject.Parse(answer ?? "{}");
                var err = j.Properties().FirstOrDefault(p => p.Name.Equals("error", StringComparison.OrdinalIgnoreCase))?.Value;
                var ok = j.Properties().FirstOrDefault(p => p.Name.Equals("ok", StringComparison.OrdinalIgnoreCase) || p.Name.Equals("success", StringComparison.OrdinalIgnoreCase))?.Value;
                if (ok?.Type == Newtonsoft.Json.Linq.JTokenType.Boolean) return (bool)ok;
                return err == null || err.Type == Newtonsoft.Json.Linq.JTokenType.Null;
            }
            catch { return true; } // not JSON: assume it started; the alive check catches a dud
        }
        catch (Exception ex)
        {
            // Older GBR without the automation calls: fall back to the old way.
            Plugin.Log.Warning(ex, "Farm: GBR automation IPC unavailable, using /gather");
            GameChat.PluginCommand((e.Source == "fish" ? "/gatherfish " : "/gather ") + e.Name);
            SetAutoGather(true);
            return true;
        }
    }

    private void Start()
    {
        if (List.All(e => Have(e) >= e.Goal)) { runNote = "Everything on the list is done."; return; }
        running = true;
        runNote = string.Empty;
        skippedThisRun.Clear();
        resumeTo = null;
        waitingFor = null;
        headingTo = null;
        NextStep();
    }

    public void Dispose()
    {
        // Don't leave GatherBuddy, DropBuddy or AutoDuty farming with nothing watching.
        if (running)
            try { StopAll("PocketPhone was unloaded."); } catch (Exception ex) { Plugin.Log.Warning(ex, "Farm: stop on unload failed"); }
    }

    private void StopAll(string why)
    {
        StopStep();
        running = false;
        step = null;
        waitingFor = null;
        resumeTo = null;
        headingTo = null;
        runNote = why;
    }

    private void StopStep()
    {
        if (step == null) return;
        switch (step.Source)
        {
            case "gather":
            case "fish":
                try { Plugin.PluginInterface.GetIpcSubscriber<bool>("GatherBuddyReborn.AutoGather.Stop").InvokeFunc(); }
                catch { SetAutoGather(false); }
                break;
            case "mob":
            case "kill":
                IpcAction("DropBuddy.StopFarming");
                break;
            case "duty":
                IpcAction("AutoDuty.Stop");
                break;
        }
    }

    private void NextStep(FarmEntry? after = null)
    {
        var start = after == null ? 0 : List.IndexOf(after) + 1;
        // Everything still to do (not skipped), in list order starting after the last step and wrapping round,
        // so a timed item passed over while its node was down gets picked up again later.
        var open = List.Skip(start).Concat(List.Take(Math.Min(start, List.Count)))
            .Where(e => Have(e) < e.Goal && !skippedThisRun.Contains(e.Id)).ToList();
        waitingFor = null;
        // 1. A timed item whose node is up now comes first. 2. Then whatever a timed item interrupted. 3. Then the list.
        step = open.Where(e => Timing(e) != null && AvailableNow(e)).OrderBy(e => Timing(e)!.Value.Minutes).FirstOrDefault()
               ?? (resumeTo != null && open.Contains(resumeTo) && AvailableNow(resumeTo) ? resumeTo : null)
               ?? open.FirstOrDefault(AvailableNow);
        if (step == resumeTo) resumeTo = null;
        if (step == null && open.Count > 0)
        {
            // Only timed items are left, and none is up: wait for the soonest one.
            waitingFor = open.OrderBy(UsableIn).First();
            runNote = $"Waiting for {waitingFor.Name}: up in {Math.Max(1, Math.Round(RealMinutes(UsableIn(waitingFor))))} min.";
            return;
        }
        if (step == null)
        {
            running = false;
            var allDone = List.All(x => Have(x) >= x.Goal);
            Plugin.Notifications.Push(this, allDone ? "Farm list done" : "Farm list finished",
                allDone ? "Everything reached its goal." : "Some items were skipped; check the list.");
            return;
        }
        retries = 0;
        BeginStep();
    }

    private void BeginStep()
    {
        var e = step!;
        stepStarted = DateTime.Now;
        lastAlive = DateTime.Now;
        progressCount = -1;
        stuckWarned = false;
        startedOk = false;
        switch (e.Source)
        {
            case "gather":
            case "fish":
                if (!IsLoaded("GatherBuddyReborn")) { Skip("GatherBuddy Reborn isn't on."); return; }
                if (!StartGatherRun(e, timed: Timing(e) != null)) { Skip("GatherBuddy Reborn can't auto-gather that item."); return; }
                break;
            case "mob":
                if (!IsLoaded("DropBuddy")) { Skip("DropBuddy isn't on."); return; }
                // Hunt just this item; DropBuddy's own list is left alone (older DropBuddy: add to its list and start).
                bool started;
                try { started = Plugin.PluginInterface.GetIpcSubscriber<uint, int, bool>("DropBuddy.FarmOnly").InvokeFunc(e.ItemId, e.Goal); }
                catch
                {
                    try { Plugin.PluginInterface.GetIpcSubscriber<uint, int, bool>("DropBuddy.AddToFarmList").InvokeFunc(e.ItemId, e.Goal); }
                    catch { Skip("DropBuddy didn't take the item."); return; }
                    started = Ipc<bool>("DropBuddy.StartFarming");
                }
                Plugin.Log.Information($"Farm: DropBuddy hunting for {e.Name} (goal {e.Goal}, started {started})");
                break;
            case "kill":
                if (!IsLoaded("DropBuddy")) { Skip("DropBuddy isn't on."); return; }
                bool hunting;
                try { hunting = Plugin.PluginInterface.GetIpcSubscriber<uint, int, bool>("DropBuddy.HuntMob").InvokeFunc(e.ItemId, e.Goal); }
                catch { Skip("This DropBuddy can't do kill goals yet (update it)."); return; }
                if (!hunting) { Skip("DropBuddy couldn't plan a hunt for that mob (no known spawn points?)."); return; }
                break;
            case "duty":
                if (!IsLoaded("AutoDuty")) { Skip("AutoDuty isn't on."); return; }
                var runs = Math.Clamp(Plugin.Config.FarmMaxRuns, 1, 99);
                var mode = DutyModes[Math.Clamp(Plugin.Config.FarmDutyMode, 0, DutyModes.Length - 1)];
                if (!AutoDutyApp.StartRun(e.Territory, mode, runs)) { Skip("AutoDuty didn't take the run."); return; }
                break;
        }
        Plugin.Notifications.Push(this, $"Farming {e.Name}", $"{Have(e)} / {e.Goal} · {Helper(e)}");
    }

    private void Skip(string why)
    {
        var e = step ?? waitingFor ?? headingTo; // while waiting for / heading to a timed node, Skip passes over that one
        headingTo = null;
        if (e != null) skippedThisRun.Add(e.Id);
        Plugin.Notifications.Push(this, $"Skipped {e?.Name}", why);
        StopStep();
        NextStep(e);
    }

    private static string Helper(FarmEntry e) => e.Source switch
    {
        "gather" or "fish" => "GatherBuddy Reborn",
        "mob" or "kill" => "DropBuddy",
        "duty" => $"AutoDuty · {e.DutyName}",
        _ => "",
    };

    /// <summary>Is the helper still working on this step?</summary>
    private bool HelperAlive(FarmEntry e) => e.Source switch
    {
        // With a GBR automation run, its own busy flag is the answer (auto-gather can stay switched on after the run ends).
        "gather" or "fish" => gatherRunId != null
            ? Ipc<bool>("GatherBuddyReborn.Automation.IsBusy")
            : Ipc<bool>("GatherBuddyReborn.Automation.IsBusy") || Ipc<bool>("GatherBuddyReborn.IsAutoGatherEnabled"),
        "mob" or "kill" => Ipc<bool>("DropBuddy.IsFarming"),
        "duty" => AutoDutyApp.Ask("AutoDuty.IsStopped") == false || Plugin.Condition[ConditionFlag.BoundByDuty] || Plugin.Condition[ConditionFlag.BetweenAreas],
        _ => false,
    };

    public override void Update()
    {
        if (DateTime.Now < nextTick) return;
        nextTick = DateTime.Now.AddSeconds(1);
        ProcessPendingAdds();
        foreach (var e in List) counts[e.Id] = Have(e);
        if (running) AnswerLeaveNode();
        if (running && TickHeading()) return;
        if (running && step == null && waitingFor != null)
        {
            if (TryHeadEarly(null)) return;
            if (AvailableNow(waitingFor) || List.Any(e => Timing(e) != null && AvailableNow(e) && counts.GetValueOrDefault(e.Id) < e.Goal && !skippedThisRun.Contains(e.Id)))
                NextStep();
            else
            {
                // Keep waiting for whichever timed item opens first (that can change as windows pass).
                waitingFor = List.Where(e => Timing(e) != null && counts.GetValueOrDefault(e.Id) < e.Goal && !skippedThisRun.Contains(e.Id))
                    .OrderBy(UsableIn).FirstOrDefault() ?? waitingFor;
                runNote = $"Waiting for {waitingFor.Name}: up in {Math.Max(1, Math.Round(RealMinutes(UsableIn(waitingFor))))} min.";
            }
            return;
        }
        if (!running || step == null) return;
        var cur = step;

        // A timed node just opened while working on something else: go get it, then come back.
        if (Timing(cur) == null && cur.Source != "duty" && !Plugin.Condition[ConditionFlag.InCombat]
            && List.Where(e => e != cur && Timing(e) != null && AvailableNow(e) && counts.GetValueOrDefault(e.Id) < e.Goal && !skippedThisRun.Contains(e.Id))
                   .OrderBy(e => Timing(e)!.Value.Minutes).FirstOrDefault() is { } timedUp)
        {
            Plugin.Notifications.Push(this, $"{timedUp.Name} is up", $"Pausing {cur.Name} to gather it, then coming back.");
            StopStep();
            resumeTo = cur;
            step = timedUp;
            retries = 0;
            BeginStep();
            return;
        }

        // A timed node in another zone opens very soon: be there when it does.
        if (TryHeadEarly(cur)) return;

        // A timed node closed before the goal: put it back for its next window (not a skip).
        if (Timing(cur) is { } ct && !(ct.Up && ct.Minutes >= 1) && counts.GetValueOrDefault(cur.Id) < cur.Goal)
        {
            Plugin.Notifications.Push(this, $"{cur.Name}: node closed", $"Back for it {TimingText(cur)}.");
            StopStep();
            NextStep(cur);
            return;
        }
        if (!List.Contains(cur)) { StopStep(); NextStep(); return; }

        if (counts.GetValueOrDefault(cur.Id) >= cur.Goal)
        {
            // On a timed node, let GatherBuddy finish emptying it (no "abandon" prompt), then move on.
            if (Timing(cur) != null && Plugin.Condition[ConditionFlag.Gathering] && (DateTime.Now - stepStarted).TotalMinutes < 30)
            {
                runNote = $"{cur.Name}: goal reached, finishing this node first.";
                return;
            }
            // In a duty, let the run finish before stopping AutoDuty.
            if (cur.Source == "duty" && Plugin.Condition[ConditionFlag.BoundByDuty]) return;
            StopStep();
            var nextItem = List.Skip(List.IndexOf(cur) + 1).FirstOrDefault(e => counts.GetValueOrDefault(e.Id) < e.Goal);
            Plugin.Notifications.Push(this, $"{cur.Name} done ({cur.Goal})", nextItem != null ? $"Next: {nextItem.Name} with {Helper(nextItem)}" : "That was the last one.");
            NextStep(cur);
            return;
        }

        if (Plugin.Config.FarmStopWhenFull && BagsFull()) { StopAll("Stopped: your bags are full."); Plugin.Notifications.Push(this, "Farm list stopped", "Your bags are full."); return; }

        // Stuck or stopped helper: retry once, then skip with a banner.
        // Nothing coming in for a long time: say what the list is waiting on.
        var haveNow = counts.GetValueOrDefault(cur.Id);
        if (haveNow != progressCount) { progressCount = haveNow; progressAt = DateTime.Now; stuckWarned = false; }
        else if (!stuckWarned && (DateTime.Now - progressAt).TotalMinutes >= (cur.Source == "duty" ? 45 : 10))
        {
            stuckWarned = true;
            var waitWhy = WaitingOn(cur);
            Plugin.Notifications.Push(this, $"Farm list stuck on {cur.Name}?", $"Nothing new in {(int)(DateTime.Now - progressAt).TotalMinutes} min. Waiting on {waitWhy}.");
            Plugin.Log.Information($"Farm: {cur.Name} no progress for {(int)(DateTime.Now - progressAt).TotalMinutes} min, waiting on {waitWhy}");
        }

        if (HelperAlive(cur)) { lastAlive = DateTime.Now; startedOk = true; return; }
        var grace = startedOk ? 20 : 45; // helpers need a moment to get going (teleports, queues)
        if ((DateTime.Now - lastAlive).TotalSeconds < grace) return;
        if (cur.Source == "duty" && startedOk) { Skip($"AutoDuty finished its {Plugin.Config.FarmMaxRuns} runs before the goal."); return; }
        if (retries++ == 0)
        {
            var first = cur.Source is "gather" or "fish" ? GatherEndReason() : null;
            runNote = first != null ? $"GatherBuddy stopped ({first}), retrying {cur.Name}..." : $"Retrying {cur.Name}...";
            BeginStep();
            return;
        }
        var why = cur.Source is "gather" or "fish" ? GatherEndReason() : null;
        Skip(why != null ? $"GatherBuddy stopped: {why}" : $"{Helper(cur)} stopped and didn't pick it back up.");
    }

    // ---- drawing -------------------------------------------------------------------------------

    private int screen; // 0 list, 1 add, 2 settings, 3 saved lists / Artisan import
    private string query = string.Empty;
    private (uint Id, string Name, uint Icon)? picked;
    private int pickedSource;
    private int goal = 10;
    private Guid? editingGoal;

    public override void OnClosed() => screen = 0;

    public override void OnUninstalled()
    {
        if (running) StopAll("Farm list was removed.");
    }

    public override void Draw(AppRect rect)
    {
        var s = PhoneUi.Scale;
        using var scroll = ImRaii.Child("##farm", new Vector2(-1, -1), false);
        sources ??= Task.Run(Load);
        if (screen == 1) { DrawAdd(s); return; }
        if (screen == 2) { DrawSettings(); return; }
        if (screen == 3) { DrawLists(s); return; }

        var done = List.Count(e => counts.GetValueOrDefault(e.Id) >= e.Goal);
        using (var c = new Card())
        {
            c.Value($"{List.Count} item{(List.Count == 1 ? "" : "s")} · {done} done", running ? "running" : string.Empty, Accent);
            if (running)
            {
                if (c.Button("Skip this item", "Skip")) Skip("Skipped by you.");
                if (c.Button("Stop the list", "Stop all", PhoneUi.WithAlpha(PhoneUi.Danger, 0.6f))) StopAll("Stopped.");
            }
            else if (List.Count > 0 && c.Button("Farm everything in order", "Run list")) Start();
            if (!running && List.Count > 1 && c.Button("Best order (least travel)", "Sort")) BestOrder();
        }

        if (running && step != null)
        {
            using var c = new Card($"Now · {Helper(step)}");
            var have = counts.GetValueOrDefault(step.Id);
            c.Value(step.Name, $"{have} / {step.Goal}", Accent);
            c.Custom((pos, w) =>
            {
                var dl = ImGui.GetWindowDrawList();
                var h = 5 * s;
                dl.AddRectFilled(pos, pos + new Vector2(w, h), PhoneUi.U32(new Vector4(1, 1, 1, 0.12f)), h);
                dl.AddRectFilled(pos, pos + new Vector2(w * Math.Clamp(have / (float)Math.Max(1, step.Goal), 0, 1), h), PhoneUi.U32(Accent), h);
                return h + 4 * s;
            });
            c.Value("Time", $"{(int)(DateTime.Now - stepStarted).TotalMinutes} min");
        }
        if (runNote.Length > 0) ImGui.TextColored(PhoneUi.TextDim, runNote);
        if (running && TimedQueue() is { Length: > 0 } queue) ImGui.TextColored(PhoneUi.TextDim, queue);

        if (List.Count > 0)
            using (var list = new Card("Your list"))
            {
                FarmEntry? remove = null, up = null;
                foreach (var e in List)
                {
                    var have = counts.GetValueOrDefault(e.Id);
                    var isDone = have >= e.Goal;
                    list.Custom((pos, w) =>
                    {
                        var b = ImGui.GetFrameHeight();
                        var dl = ImGui.GetWindowDrawList();
                        var icon = b * 1.2f;
                        var h = icon + 10 * s;
                        if (e.Icon == 0)
                            { var cc = pos + new Vector2(icon / 2, icon / 2 + 2 * s); dl.AddCircle(cc, icon * 0.36f, PhoneUi.U32(Accent), 24, 2.5f * s); dl.AddCircleFilled(cc, icon * 0.1f, PhoneUi.U32(Accent)); }
                        else if (Plugin.TextureProvider.GetFromGameIcon(new GameIconLookup(e.Icon)).GetWrapOrDefault() is { } tex)
                            dl.AddImageRounded(tex.Handle, pos + new Vector2(0, 2 * s), pos + new Vector2(icon, icon + 2 * s), Vector2.Zero, Vector2.One, uint.MaxValue, 6 * s);
                        var x = pos.X + icon + 8 * s;
                        var bw = b * 2 + 4 * s;
                        ImGui.SetCursorScreenPos(pos);
                        if (ImGui.InvisibleButton("##fe" + e.Id, new Vector2(w - bw - 6 * s, h))) editingGoal = editingGoal == e.Id ? null : e.Id;
                        var rowHovered = ImGui.IsItemHovered();
                        if (rowHovered) ImGui.SetTooltip("Click to change the goal");
                        var tw = w - (x - pos.X) - bw - 6 * s;
                        var line = ImGui.GetTextLineHeight();
                        var col = isDone ? new Vector4(1, 1, 1, 0.5f) : (step == e ? Accent : Vector4.One);
                        PhoneUi.Marquee(dl, new Vector2(x, pos.Y), PhoneUi.U32(col), e.Name, tw, rowHovered);
                        var tag = e.Source switch { "gather" => "Gather", "fish" => "Fish", "mob" => "Mob", "kill" => "Kills", _ => e.DutyName };
                        PhoneUi.Marquee(dl, new Vector2(x, pos.Y + line), PhoneUi.U32(PhoneUi.TextDim),
                            $"{have} / {e.Goal} · {tag}" + (TimingText(e) is { Length: > 0 } tt && !isDone ? $" · {tt}" : ""), tw, rowHovered);
                        var barY = pos.Y + line * 2 + 3 * s;
                        dl.AddRectFilled(new Vector2(x, barY), new Vector2(x + tw, barY + 3 * s), PhoneUi.U32(new Vector4(1, 1, 1, 0.12f)), 2 * s);
                        dl.AddRectFilled(new Vector2(x, barY), new Vector2(x + tw * Math.Clamp(have / (float)Math.Max(1, e.Goal), 0, 1), barY + 3 * s),
                            PhoneUi.U32(isDone ? new Vector4(0.4f, 0.85f, 0.5f, 1) : Accent), 2 * s);
                        ImGui.SetCursorScreenPos(new Vector2(pos.X + w - bw, pos.Y + (h - b) / 2));
                        if (PhoneUi.IconButton(FontAwesomeIcon.ArrowUp, "fu" + e.Id, new Vector2(b))) up = e;
                        if (ImGui.IsItemHovered()) ImGui.SetTooltip("Move up");
                        ImGui.SameLine(0, 4 * s);
                        using (ImRaii.Disabled(running && step == e))
                            if (PhoneUi.IconButton(FontAwesomeIcon.Times, "fx" + e.Id, new Vector2(b))) remove = e;
                        if (ImGui.IsItemHovered()) ImGui.SetTooltip("Remove");
                        return Math.Max(h, line * 2 + 8 * s);
                    });
                    if (editingGoal == e.Id)
                    {
                        var g = e.Goal;
                        if (list.Stepper($"Goal##g{e.Id}", ref g, 1, 99999, g >= 100 ? 10 : 1)) { e.Goal = g; Plugin.Config.Save(); }
                    }
                }
                if (remove != null) { List.Remove(remove); Plugin.Config.Save(); }
                if (up != null && List.IndexOf(up) > 0)
                {
                    var i = List.IndexOf(up);
                    (List[i - 1], List[i]) = (List[i], List[i - 1]);
                    Plugin.Config.Save();
                }
            }

        using (var c = new Card())
        {
            if (c.Link("Add an item", null, null, FontAwesomeIcon.Plus)) { screen = 1; picked = null; pickedMob = null; query = string.Empty; }
            if (c.Link("Saved lists & Artisan import", null, null, FontAwesomeIcon.ListUl)) { screen = 3; listsNote = string.Empty; }
            if (c.Link("Farm settings", null, null, FontAwesomeIcon.Cog)) screen = 2;
        }
        ImGui.PushTextWrapPos();
        ImGui.TextColored(PhoneUi.TextDim, "Counts come from your bags (and armoury chest). Dungeon drop data: FFXIV Teamcraft (MIT).");
        ImGui.PopTextWrapPos();
    }

    private List<(string Key, string Label, Duty? Duty)> Options(Sources src, uint id)
    {
        var o = new List<(string, string, Duty?)>();
        if (src.Gather.TryGetValue(id, out var fish)) o.Add((fish ? "fish" : "gather", fish ? "Fish it (GatherBuddy Reborn)" : "Gather it (GatherBuddy Reborn)", null));
        if (src.Mob.Contains(id)) o.Add(("mob", "Hunt mobs (DropBuddy)", null));
        if (src.Duties.TryGetValue(id, out var ds))
            foreach (var d in ds.Take(8)) o.Add(("duty", $"{d.Name} · Lv {d.Level} (AutoDuty)", d));
        return o;
    }

    private (uint Id, string Name)? pickedMob;
    private string mobHitsFor = "\0";
    private List<(uint Id, string Name, string Level, int Spawns)> mobHits = new();

    /// <summary>Mobs by name from DropBuddy (empty when it isn't on or is too old).</summary>
    private List<(uint Id, string Name, string Level, int Spawns)> MobHits(string q)
    {
        if (q == mobHitsFor) return mobHits;
        mobHitsFor = q;
        mobHits = new();
        if (!IsLoaded("DropBuddy")) return mobHits;
        try
        {
            var json = Plugin.PluginInterface.GetIpcSubscriber<string, string>("DropBuddy.SearchMobs").InvokeFunc(q);
            foreach (var t in Newtonsoft.Json.Linq.JArray.Parse(json).Take(8))
                mobHits.Add(((uint)t["id"]!, (string?)t["name"] ?? "?", (string?)t["level"] ?? "", (int?)t["spawns"] ?? 0));
        }
        catch { /* older DropBuddy */ }
        return mobHits;
    }

    private void DrawAddKill((uint Id, string Name) mob, float s)
    {
        using (var c = new Card($"Kill {mob.Name}"))
        {
            c.Stepper("How many", ref goal, 1, 9999, goal >= 100 ? 10 : 1);
            c.Value("Counts when the mob you have targeted dies.", string.Empty, PhoneUi.TextDim);
        }
        var w = (ImGui.GetContentRegionAvail().X - 6 * s) / 2;
        if (ImGui.Button("Back", new Vector2(w, 0))) pickedMob = null;
        ImGui.SameLine(0, 6 * s);
        using (ImRaii.PushColor(ImGuiCol.Button, PhoneUi.WithAlpha(Accent, 0.65f)))
            if (ImGui.Button("Add to list", new Vector2(w, 0)))
            {
                var ok = false;
                try { ok = Plugin.PluginInterface.GetIpcSubscriber<uint, int, bool>("DropBuddy.AddMobGoal").InvokeFunc(mob.Id, goal); } catch { }
                if (ok)
                {
                    List.RemoveAll(x => x.Source == "kill" && x.ItemId == mob.Id);
                    List.Add(new FarmEntry { ItemId = mob.Id, Name = mob.Name, Icon = 0, Goal = goal, Source = "kill" });
                    Plugin.Config.Save();
                    screen = 0;
                }
                else runNote = "DropBuddy didn't take that kill goal.";
                pickedMob = null;
            }
    }

    private void DrawAdd(float s)
    {
        if (PhoneUi.IconButton(FontAwesomeIcon.ChevronLeft, "farmback")) { screen = 0; return; }
        ImGui.SameLine();
        ImGui.TextUnformatted("Add to farm list");
        sources ??= Task.Run(Load);
        if (!sources.IsCompleted) { ImGui.TextColored(PhoneUi.TextDim, "Loading items..."); return; }
        var src = sources.Result;

        if (pickedMob is { } mob) { DrawAddKill(mob, s); return; }

        if (picked is not { } item)
        {
            ImGui.SetNextItemWidth(-1);
            ImGui.InputTextWithHint("##farmq", "Search an item or a mob", ref query, 60);
            var q = query.Trim();
            if (q.Length < 2) { ImGui.TextColored(PhoneUi.TextDim, "Type at least 2 letters."); return; }
            using var list = new Card();
            var shown = 0;
            foreach (var it in src.Items)
            {
                if (!it.Name.Contains(q, StringComparison.OrdinalIgnoreCase)) continue;
                if (++shown > 30) break;
                var tags = new List<string>();
                if (src.Gather.TryGetValue(it.Id, out var f)) tags.Add(f ? "Fish" : "Gather");
                if (src.Mob.Contains(it.Id)) tags.Add("Mob");
                if (src.Duties.ContainsKey(it.Id)) tags.Add("Dungeon");
                if (list.Link(it.Name, string.Join(" · ", tags))) { picked = it; pickedSource = 0; goal = 10; }
            }
            // Mobs to kill a number of (DropBuddy).
            foreach (var m in MobHits(q))
            {
                shown++;
                if (list.Link($"Kill: {m.Name}", m.Spawns > 0 ? $"Lv {m.Level} · DropBuddy" : "no known spawns")) { pickedMob = (m.Id, m.Name); goal = 10; }
            }
            if (shown == 0) list.Value("Nothing farmable by that name", string.Empty);
            return;
        }

        var opts = Options(src, item.Id);
        using (var c = new Card(item.Name))
        {
            if (opts.Count == 0) c.Value("Not farmable here", "vendor or crafted");
            for (var i = 0; i < opts.Count; i++)
            {
                var on = pickedSource == i;
                if (c.Toggle(opts[i].Label + "##opt" + i, ref on) && on) pickedSource = i;
            }
            c.Stepper("Goal", ref goal, 1, 99999, goal >= 100 ? 10 : 1);
        }
        if (opts.Count > 0 && opts[Math.Min(pickedSource, opts.Count - 1)].Key == "duty")
        {
            ImGui.PushTextWrapPos();
            ImGui.TextColored(PhoneUi.TextDim, $"Dungeons run in {DutyModes[Plugin.Config.FarmDutyMode]} mode, up to {Plugin.Config.FarmMaxRuns} runs (change in Farm settings).");
            ImGui.PopTextWrapPos();
        }
        var w = (ImGui.GetContentRegionAvail().X - 6 * s) / 2;
        if (ImGui.Button("Back", new Vector2(w, 0))) picked = null;
        ImGui.SameLine(0, 6 * s);
        using (ImRaii.Disabled(opts.Count == 0))
        using (ImRaii.PushColor(ImGuiCol.Button, PhoneUi.WithAlpha(Accent, 0.65f)))
            if (ImGui.Button("Add to list", new Vector2(w, 0)))
            {
                var o = opts[Math.Min(pickedSource, opts.Count - 1)];
                List.Add(new FarmEntry
                {
                    ItemId = item.Id, Name = item.Name, Icon = item.Icon, Goal = goal, Source = o.Key,
                    Territory = o.Duty?.Territory ?? 0, DutyName = o.Duty?.Name ?? string.Empty,
                });
                Plugin.Config.Save();
                picked = null;
                screen = 0;
            }
    }

    // ---- for other plugins (PocketPhone.Farm.* IPC, see Phone/DataIpc.cs) ----------------------------

    private readonly List<(uint Item, int Goal, string Source)> pendingAdds = new();

    public bool IsRunning => running;

    /// <summary>The list as JSON: [{itemId,name,goal,have,source,timed,done}].</summary>
    public string ApiList()
    {
        var arr = new Newtonsoft.Json.Linq.JArray();
        foreach (var e in List)
        {
            var have = Have(e);
            arr.Add(new Newtonsoft.Json.Linq.JObject
            {
                ["itemId"] = e.ItemId, ["name"] = e.Name, ["goal"] = e.Goal, ["have"] = have,
                ["source"] = e.Source, ["timed"] = Timing(e) != null, ["done"] = have >= e.Goal,
            });
        }
        return arr.ToString(Newtonsoft.Json.Formatting.None);
    }

    /// <summary>
    /// Adds an item, or raises its goal if it's already on the list (goals are never lowered).
    /// source: "gather", "fish", "mob", "duty" or "" for the first way the phone knows. False when it can't be farmed.
    /// While item data is still loading the add is queued and true is returned.
    /// </summary>
    public bool ApiAdd(uint itemId, int goal, string source)
    {
        goal = Math.Clamp(goal, 1, 99999);
        sources ??= Task.Run(Load);
        if (!sources.IsCompleted) { pendingAdds.Add((itemId, goal, source ?? string.Empty)); return true; }
        return AddNow(sources.Result, itemId, goal, source ?? string.Empty);
    }

    private bool AddNow(Sources src, uint itemId, int goal, string source)
    {
        var existing = List.FirstOrDefault(e => e.ItemId == itemId);
        if (existing != null)
        {
            if (goal > existing.Goal) { existing.Goal = goal; Plugin.Config.Save(); }
            return true;
        }
        var opts = Options(src, itemId);
        var o = opts.FirstOrDefault(x => source.Length > 0 ? x.Key == source : x.Key != "duty");
        if (o.Key == null) o = opts.FirstOrDefault();
        if (o.Key == null) return false;
        var info = src.Items.FirstOrDefault(i => i.Id == itemId);
        List.Add(new FarmEntry
        {
            ItemId = itemId, Name = info.Name ?? $"Item {itemId}", Icon = info.Icon, Goal = goal, Source = o.Key,
            Territory = o.Duty?.Territory ?? 0, DutyName = o.Duty?.Name ?? string.Empty,
        });
        Plugin.Config.Save();
        Plugin.Log.Information($"Farm: added {info.Name} x{goal} ({o.Key}) for another plugin");
        return true;
    }

    /// <summary>Starts the list (false when it's already running or there's nothing to do).</summary>
    public bool ApiRun()
    {
        if (running) return false;
        Start();
        return running;
    }

    public void ApiStop() { if (running) StopAll("Stopped by another plugin."); }

    /// <summary>Timed-node windows of an item as JSON: {"itemId":..,"windows":[[startEtMinute,lengthEtMinutes],...],"territory":..}; "" when untimed or unknown yet.</summary>
    public string ApiWindows(uint itemId)
    {
        sources ??= Task.Run(Load);
        if (!sources.IsCompleted || !sources.Result.Windows.TryGetValue(itemId, out var w)) return string.Empty;
        var j = new Newtonsoft.Json.Linq.JObject
        {
            ["itemId"] = itemId,
            ["windows"] = new Newtonsoft.Json.Linq.JArray(w.Select(x => new Newtonsoft.Json.Linq.JArray(x.Start, x.Length))),
            ["territory"] = sources.Result.Spots.TryGetValue(itemId, out var sp) ? sp.Territory : 0,
        };
        return j.ToString(Newtonsoft.Json.Formatting.None);
    }

    private void ProcessPendingAdds()
    {
        if (pendingAdds.Count == 0 || sources is not { IsCompleted: true } t) return;
        foreach (var (i, g, so) in pendingAdds.ToList()) AddNow(t.Result, i, g, so);
        pendingAdds.Clear();
    }

    // ---- saved lists ---------------------------------------------------------------------------------

    private string listName = string.Empty;
    private string listsNote = string.Empty;
    private int renaming = -1;
    private string renameText = string.Empty;
    private int confirmDeleteList = -1;

    private static FarmEntry CopyEntry(FarmEntry e) => new()
    {
        ItemId = e.ItemId, Name = e.Name, Icon = e.Icon, Goal = e.Goal, Source = e.Source, Territory = e.Territory, DutyName = e.DutyName,
    };

    /// <summary>Adds entries to the current list: new items go at the end, items already there keep the higher goal.</summary>
    private int Merge(IEnumerable<FarmEntry> entries)
    {
        var n = 0;
        foreach (var e in entries)
        {
            var have = List.FirstOrDefault(x => x.ItemId == e.ItemId && x.Source == e.Source);
            if (have != null) { if (e.Goal > have.Goal) { have.Goal = e.Goal; n++; } }
            else { List.Add(CopyEntry(e)); n++; }
        }
        return n;
    }

    private void DrawLists(float s)
    {
        if (PhoneUi.IconButton(FontAwesomeIcon.ChevronLeft, "farmlback")) { screen = 0; return; }
        ImGui.SameLine();
        ImGui.TextUnformatted("Saved lists");
        var cfg = Plugin.Config;
        var w = ImGui.GetContentRegionAvail().X;

        using (var c = new Card("Save the current list"))
        {
            c.Custom((pos, cw) =>
            {
                ImGui.SetCursorScreenPos(pos);
                ImGui.SetNextItemWidth(cw * 0.62f);
                ImGui.InputTextWithHint("##flname", "Name, e.g. Darksteel run", ref listName, 40);
                ImGui.SameLine(0, 6 * s);
                using (ImRaii.Disabled(List.Count == 0 || listName.Trim().Length == 0))
                    if (ImGui.Button("Save##flsave", new Vector2(ImGui.GetContentRegionAvail().X, 0)))
                    {
                        var name = listName.Trim();
                        var existing = cfg.FarmSavedLists.FirstOrDefault(l => l.Name.Equals(name, StringComparison.OrdinalIgnoreCase));
                        if (existing != null) cfg.FarmSavedLists.Remove(existing);
                        cfg.FarmSavedLists.Insert(0, new SavedFarmList { Name = name, Entries = List.Select(CopyEntry).ToList() });
                        cfg.Save();
                        listsNote = existing != null ? $"Replaced \"{name}\" ({List.Count} items)." : $"Saved \"{name}\" ({List.Count} items).";
                        listName = string.Empty;
                    }
                return ImGui.GetFrameHeight();
            });
        }
        if (listsNote.Length > 0) { ImGui.PushTextWrapPos(); ImGui.TextColored(PhoneUi.TextDim, listsNote); ImGui.PopTextWrapPos(); }

        if (cfg.FarmSavedLists.Count > 0)
            using (var c = new Card("Your saved lists"))
            {
                for (var i = 0; i < cfg.FarmSavedLists.Count; i++)
                {
                    var sl = cfg.FarmSavedLists[i];
                    var idx = i;
                    c.Custom((pos, cw) =>
                    {
                        var line = ImGui.GetTextLineHeight();
                        var dl = ImGui.GetWindowDrawList();
                        if (renaming == idx)
                        {
                            ImGui.SetCursorScreenPos(pos);
                            ImGui.SetNextItemWidth(cw * 0.62f);
                            var enter = ImGui.InputText("##flren" + idx, ref renameText, 40, ImGuiInputTextFlags.EnterReturnsTrue);
                            ImGui.SameLine(0, 6 * s);
                            if ((ImGui.Button("OK##flrenok" + idx) || enter) && renameText.Trim().Length > 0)
                            {
                                sl.Name = renameText.Trim();
                                cfg.Save();
                                renaming = -1;
                            }
                            ImGui.SameLine(0, 4 * s);
                            if (ImGui.Button("Cancel##flrenno" + idx)) renaming = -1;
                            return ImGui.GetFrameHeight();
                        }
                        dl.AddText(pos, PhoneUi.U32(Vector4.One), PhoneUi.Ellipsize(sl.Name, cw));
                        dl.AddText(pos + new Vector2(0, line), PhoneUi.U32(PhoneUi.TextDim),
                            PhoneUi.Ellipsize($"{sl.Entries.Count} items · {string.Join(", ", sl.Entries.Take(4).Select(e => e.Name))}", cw));
                        var by = pos.Y + line * 2 + 4 * s;
                        var gap = 4 * s;
                        var bw = (cw - gap * 3) / 4;
                        ImGui.SetCursorScreenPos(new Vector2(pos.X, by));
                        using (ImRaii.Disabled(running))
                        {
                            if (ImGui.Button("Load##fll" + idx, new Vector2(bw, 0)))
                            {
                                List.Clear();
                                List.AddRange(sl.Entries.Select(CopyEntry));
                                cfg.Save();
                                listsNote = $"Loaded \"{sl.Name}\": your list now has its {sl.Entries.Count} items.";
                            }
                            if (ImGui.IsItemHovered()) ImGui.SetTooltip("Replace the current list with this one");
                            ImGui.SameLine(0, gap);
                            if (ImGui.Button("Add##fla" + idx, new Vector2(bw, 0)))
                            {
                                var n = Merge(sl.Entries);
                                cfg.Save();
                                listsNote = $"Added \"{sl.Name}\" to your list ({n} changes).";
                            }
                            if (ImGui.IsItemHovered()) ImGui.SetTooltip("Add these items to the current list (higher goal wins)");
                        }
                        ImGui.SameLine(0, gap);
                        if (ImGui.Button("Rename##flr" + idx, new Vector2(bw, 0))) { renaming = idx; renameText = sl.Name; }
                        ImGui.SameLine(0, gap);
                        if (confirmDeleteList == idx)
                        {
                            using (ImRaii.PushColor(ImGuiCol.Button, PhoneUi.WithAlpha(PhoneUi.Danger, 0.7f)))
                                if (ImGui.Button("Sure?##fld" + idx, new Vector2(bw, 0)))
                                {
                                    cfg.FarmSavedLists.RemoveAt(idx);
                                    cfg.Save();
                                    confirmDeleteList = -1;
                                    listsNote = $"Deleted \"{sl.Name}\".";
                                    return line * 2 + ImGui.GetFrameHeight() + 6 * s;
                                }
                        }
                        else if (ImGui.Button("Delete##fld" + idx, new Vector2(bw, 0))) confirmDeleteList = idx;
                        return line * 2 + ImGui.GetFrameHeight() + 6 * s;
                    });
                }
            }
        if (running) ImGui.TextColored(PhoneUi.TextDim, "Stop the list to load or add a saved one.");

        DrawArtisanImport(s);
    }

    // ---- import from Artisan -----------------------------------------------------------------------

    private sealed record ArtisanList(string Name, List<(uint Recipe, int Quantity)> Recipes);
    private Task<List<ArtisanList>>? artisanLists;
    private Task<(List<(uint Item, int Need)> Raw, string Note)>? artisanPlan;
    private string artisanPlanFor = string.Empty;
    private List<(uint Item, string Name, int Need, int Have)> artisanBuy = new();

    /// <summary>Artisan's saved crafting lists, read (only read) from its config file. Artisan has no IPC that hands them out.</summary>
    private static List<ArtisanList> ReadArtisanLists()
    {
        var path = Path.Combine(Plugin.PluginInterface.ConfigFile.Directory!.FullName, "Artisan.json");
        var result = new List<ArtisanList>();
        if (!File.Exists(path)) return result;
        using var fs = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
        using var sr = new StreamReader(fs);
        var j = Newtonsoft.Json.Linq.JObject.Parse(sr.ReadToEnd());
        var lists = j["NewCraftingLists"];
        if (lists is Newtonsoft.Json.Linq.JObject wrapped) lists = wrapped["$values"];
        if (lists is not Newtonsoft.Json.Linq.JArray arr) return result;
        foreach (var l in arr)
        {
            var recipes = l["Recipes"];
            if (recipes is Newtonsoft.Json.Linq.JObject rw) recipes = rw["$values"];
            var list = new List<(uint, int)>();
            if (recipes is Newtonsoft.Json.Linq.JArray ra)
                foreach (var r in ra)
                {
                    var id = (uint?)r["ID"] ?? 0;
                    var q = (int?)r["Quantity"] ?? 0;
                    if (id != 0 && q > 0) list.Add((id, q));
                }
            result.Add(new ArtisanList((string?)l["Name"] ?? "List", list));
        }
        return result;
    }

    /// <summary>
    /// Raw materials for an Artisan list. Each list line is a recipe and a number of crafts. Ingredients that the list
    /// crafts itself are left out (Artisan makes them); other craftable ingredients are expanded down to raw materials,
    /// using what's in your bags first. Item counts are taken on the framework thread before this runs.
    /// </summary>
    private static (List<(uint Item, int Need)> Raw, string Note) PlanArtisan(ArtisanList list, Dictionary<uint, int> owned)
    {
        var recipes = Plugin.DataManager.GetExcelSheet<Lumina.Excel.Sheets.Recipe>();
        var byResult = new Dictionary<uint, Lumina.Excel.Sheets.Recipe>();
        foreach (var r in recipes)
            if (r.ItemResult.RowId != 0 && r.AmountResult > 0) byResult.TryAdd(r.ItemResult.RowId, r);
        var listMakes = new HashSet<uint>();
        foreach (var (rid, _) in list.Recipes)
            if (recipes.TryGetRow(rid, out var r)) listMakes.Add(r.ItemResult.RowId);

        var raw = new Dictionary<uint, int>();
        var left = new Dictionary<uint, int>(owned); // owned stock not yet used up by sub-crafts
        var missingRecipes = 0;

        void Need(uint item, int amount, int depth)
        {
            if (amount <= 0) return;
            if (depth < 12 && byResult.TryGetValue(item, out var sub))
            {
                var have = left.GetValueOrDefault(item);
                var use = Math.Min(have, amount);
                left[item] = have - use;
                var crafts = (int)Math.Ceiling((amount - use) / (double)sub.AmountResult);
                for (var i = 0; i < sub.Ingredient.Count && i < sub.AmountIngredient.Count; i++)
                    if (sub.Ingredient[i].RowId != 0 && sub.AmountIngredient[i] > 0)
                        Need(sub.Ingredient[i].RowId, sub.AmountIngredient[i] * crafts, depth + 1);
                return;
            }
            raw[item] = raw.GetValueOrDefault(item) + amount;
        }

        foreach (var (rid, crafts) in list.Recipes)
        {
            if (!recipes.TryGetRow(rid, out var r)) { missingRecipes++; continue; }
            for (var i = 0; i < r.Ingredient.Count && i < r.AmountIngredient.Count; i++)
            {
                var ing = r.Ingredient[i].RowId;
                if (ing == 0 || r.AmountIngredient[i] == 0 || listMakes.Contains(ing)) continue;
                Need(ing, r.AmountIngredient[i] * crafts, 0);
            }
        }
        var note = missingRecipes > 0 ? $" {missingRecipes} recipe(s) in the list weren't found in game data." : string.Empty;
        return (raw.Select(kv => (kv.Key, kv.Value)).ToList(), note);
    }

    private static readonly Lazy<Dictionary<uint, uint>> RecipeByResult = new(() =>
    {
        var d = new Dictionary<uint, uint>();
        foreach (var r in Plugin.DataManager.GetExcelSheet<Lumina.Excel.Sheets.Recipe>())
            if (r.ItemResult.RowId != 0 && r.AmountResult > 0) d.TryAdd(r.ItemResult.RowId, r.RowId);
        return d;
    }, System.Threading.LazyThreadSafetyMode.ExecutionAndPublication);

    private void DrawArtisanImport(float s)
    {
        artisanLists ??= Task.Run(() => { _ = RecipeByResult.Value; return ReadArtisanLists(); });
        using var c = new Card("Import from Artisan");
        if (!artisanLists.IsCompleted) { c.Value("Reading Artisan's lists...", string.Empty); return; }
        if (artisanLists.IsFaulted) { c.Value("Couldn't read Artisan's lists", string.Empty); return; }
        var lists = artisanLists.Result;
        if (lists.Count == 0) { c.Value("No Artisan crafting lists found", string.Empty); return; }

        if (artisanPlan is { IsCompleted: true } done && artisanPlanFor.Length > 0)
        {
            var name = artisanPlanFor;
            artisanPlanFor = string.Empty;
            if (done.IsFaulted) listsNote = "Couldn't work out that list's materials.";
            else
            {
                var (raw, note) = done.Result;
                var added = 0;
                artisanBuy = new();
                foreach (var (item, need) in raw)
                {
                    var have = Count(item);
                    if (have >= need) continue;
                    if (ApiAdd(item, need, string.Empty)) added++;
                    else
                    {
                        var nm = Plugin.DataManager.GetExcelSheet<Lumina.Excel.Sheets.Item>().TryGetRow(item, out var it) ? it.Name.ExtractText() : $"Item {item}";
                        artisanBuy.Add((item, nm, need, have));
                    }
                }
                listsNote = $"\"{name}\": {raw.Count} raw materials, {added} added to your farm list"
                            + (artisanBuy.Count > 0 ? $", {artisanBuy.Count} to buy (below)." : ".") + note;
            }
        }

        if (c.Button("Refresh", "Re-read lists")) artisanLists = null;
        foreach (var l in lists)
            if (c.Button($"{l.Name}##art{l.Name}{l.Recipes.Count}", $"{l.Recipes.Count} crafts · Add mats") && artisanPlan is null or { IsCompleted: true })
            {
                // Bag counts here (framework thread); the recipe maths on a background task.
                var owned = new Dictionary<uint, int>();
                var recipes = Plugin.DataManager.GetExcelSheet<Lumina.Excel.Sheets.Recipe>();
                var seen = new HashSet<uint>();
                void Collect(uint item, int depth)
                {
                    if (depth > 12 || !seen.Add(item)) return;
                    owned[item] = Count(item);
                    if (RecipeByResult.Value.TryGetValue(item, out var rid2) && recipes.TryGetRow(rid2, out var r))
                        for (var i = 0; i < r.Ingredient.Count; i++) if (r.Ingredient[i].RowId != 0) Collect(r.Ingredient[i].RowId, depth + 1);
                }
                foreach (var (rid, _) in l.Recipes)
                    if (recipes.TryGetRow(rid, out var r))
                        for (var i = 0; i < r.Ingredient.Count; i++) if (r.Ingredient[i].RowId != 0) Collect(r.Ingredient[i].RowId, 0);
                var list = l;
                artisanPlanFor = l.Name;
                artisanPlan = Task.Run(() => PlanArtisan(list, owned));
            }
        if (artisanPlan is { IsCompleted: false }) c.Value("Working out materials...", string.Empty);
        if (artisanBuy.Count > 0)
        {
            c.Value("Buy these (can't be farmed):", string.Empty, PhoneUi.TextDim);
            foreach (var b in artisanBuy) c.Value(b.Name, $"{b.Have} / {b.Need}");
        }
        c.Value("Counts your bags only (not retainers or saddlebags).", string.Empty, PhoneUi.TextDim);
    }

    private void DrawSettings()
    {
        if (PhoneUi.IconButton(FontAwesomeIcon.ChevronLeft, "farmsback")) { screen = 0; return; }
        ImGui.SameLine();
        ImGui.TextUnformatted("Farm settings");
        var c = Plugin.Config;
        var changed = false;
        using (var card = new Card("Counting"))
        {
            var v = c.FarmCountArmoury; if (card.Toggle("Count the armoury chest", ref v)) { c.FarmCountArmoury = v; changed = true; }
            v = c.FarmCountSaddlebag; if (card.Toggle("Count the saddlebag", ref v)) { c.FarmCountSaddlebag = v; changed = true; }
            v = c.FarmStopWhenFull; if (card.Toggle("Stop when bags are full", ref v)) { c.FarmStopWhenFull = v; changed = true; }
        }
        using (var card = new Card("Dungeons"))
        {
            var m = c.FarmDutyMode;
            if (card.Segmented("Mode", DutyModes, ref m)) { c.FarmDutyMode = m; changed = true; }
            var r = c.FarmMaxRuns;
            if (card.Stepper("Most runs per item", ref r, 1, 99)) { c.FarmMaxRuns = r; changed = true; }
        }
        ImGui.PushTextWrapPos();
        ImGui.TextColored(PhoneUi.TextDim, "Support and Trust use NPC parties, so no other players are involved. Regular queues with real players. The saddlebag only counts after you've opened it this session.");
        ImGui.PopTextWrapPos();
        if (changed) c.Save();
    }

    // ---- home widget ---------------------------------------------------------------------------

    public float WidgetHeight => running && step != null ? 56 : 0;

    public void DrawWidget(Vector2 min, Vector2 size)
    {
        if (step == null) return;
        var s = PhoneUi.Scale;
        var dl = ImGui.GetWindowDrawList();
        var have = counts.GetValueOrDefault(step.Id);
        var x = min.X + 14 * s;
        var line = ImGui.GetTextLineHeight();
        var idx = List.IndexOf(step) + 1;
        dl.AddText(new Vector2(x, min.Y + 8 * s), PhoneUi.U32(Vector4.One), PhoneUi.Ellipsize($"Farm · {step.Name}", size.X - 70 * s));
        var pos = $"{idx} / {List.Count}";
        dl.AddText(new Vector2(min.X + size.X - 14 * s - ImGui.CalcTextSize(pos).X, min.Y + 8 * s), PhoneUi.U32(PhoneUi.TextDim), pos);
        var by = min.Y + 10 * s + line + 3 * s;
        var bw = size.X - 28 * s;
        dl.AddRectFilled(new Vector2(x, by), new Vector2(x + bw, by + 4 * s), PhoneUi.U32(new Vector4(1, 1, 1, 0.15f)), 2 * s);
        dl.AddRectFilled(new Vector2(x, by), new Vector2(x + bw * Math.Clamp(have / (float)Math.Max(1, step.Goal), 0, 1), by + 4 * s), PhoneUi.U32(Accent), 2 * s);
        dl.AddText(new Vector2(x, by + 7 * s), PhoneUi.U32(PhoneUi.TextDim), PhoneUi.Ellipsize($"{have} / {step.Goal} · {Helper(step)}", bw));
        ImGui.SetCursorScreenPos(min);
        if (ImGui.InvisibleButton("##farmwidget", size)) Plugin.ShowApp(this);
    }
}
