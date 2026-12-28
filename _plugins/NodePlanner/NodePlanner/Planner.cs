using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Dalamud.Plugin.Ipc;

namespace NodePlanner;

/// <summary>Eorzea time helpers. One Eorzea minute is 35/12 real seconds.</summary>
public static class EorzeaClock
{
    /// <summary>Eorzea minutes since the epoch (fractional).</summary>
    public static double Total => DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() * 144.0 / 7.0 / 60000.0;

    /// <summary>Eorzea minutes since midnight.</summary>
    public static double Minute => Total % 1440.0;

    public static double RealMinutes(double etMinutes) => etMinutes * 35.0 / 12.0 / 60.0;

    public static string Hhmm(int etMinute)
    {
        var m = ((etMinute % 1440) + 1440) % 1440;
        return $"{m / 60:00}:{m % 60:00}";
    }
}

public sealed class WindowView
{
    public int Start;
    public int Length;
    public bool UpNow;
    public string Text = string.Empty;
}

/// <summary>One timed item as shown in the calendar. Rebuilt once a second.</summary>
public sealed class Tracked
{
    public uint ItemId;
    public string Name = string.Empty;
    public string Zone = string.Empty;
    public List<(int Start, int Length)> Windows = new();
    public bool FromFarm;
    public bool FromPin;
    public bool Enabled;
    public bool Up;
    /// <summary>Real minutes left if up, real minutes until it opens if not.</summary>
    public double RealMinutes;
    public string Status = string.Empty;
    public string Short = string.Empty;
    public List<WindowView> Views = new();
    public uint Color;
}

/// <summary>
/// Collects the timed items (phone Farm list + pinned), works out when their nodes are up, and sends the
/// "opens soon" banners. Everything here runs on the framework thread except the game-data load.
/// </summary>
public sealed class Planner : IDisposable
{
    private readonly Plugin plugin;
    private readonly Task<NodeData> dataTask;

    private readonly ICallGateSubscriber<string> farmListGate;
    private readonly ICallGateSubscriber<uint, string> farmWindowsGate;

    private sealed record FarmItem(uint ItemId, string Name, bool Timed, bool Done);
    private List<FarmItem> farmItems = new();
    private readonly Dictionary<uint, (List<(int, int)> Windows, uint Territory)> phoneWindows = new();
    private DateTime nextPoll = DateTime.MinValue;
    private DateTime nextTick = DateTime.MinValue;

    /// <summary>(item, absolute Eorzea minute the window opens) already announced.</summary>
    private readonly HashSet<(uint, long)> announced = new();

    /// <summary>All tracked timed items (switched-off ones included), soonest first.</summary>
    public IReadOnlyList<Tracked> All { get; private set; } = Array.Empty<Tracked>();
    /// <summary>The switched-on ones, soonest first.</summary>
    public IReadOnlyList<Tracked> Active { get; private set; } = Array.Empty<Tracked>();
    public int UpCount { get; private set; }

    public bool PhoneListSeen { get; private set; }
    public int FarmCount => farmItems.Count;
    public NodeData? Data => dataTask.IsCompletedSuccessfully ? dataTask.Result : null;

    private static readonly uint[] Palette =
    {
        0xFF23A6F5, 0xFFB6C42E, 0xFFE09D4D, 0xFF975AE1, 0xFF50C97B, 0xFFE06D9B, 0xFF3E7CF0, 0xFF4DD4E8,
    };

    public Planner(Plugin plugin)
    {
        this.plugin = plugin;
        dataTask = Task.Run(NodeData.Load);
        farmListGate = Plugin.PluginInterface.GetIpcSubscriber<string>("PocketPhone.Farm.List");
        farmWindowsGate = Plugin.PluginInterface.GetIpcSubscriber<uint, string>("PocketPhone.Farm.Windows");
    }

    public void Dispose() { }

    /// <summary>Forces a rebuild on the next frame (after a settings change).</summary>
    public void Refresh() => nextTick = DateTime.MinValue;

    public void Update()
    {
        var now = DateTime.UtcNow;
        if (now >= nextPoll)
        {
            nextPoll = now.AddSeconds(10);
            PollPhone();
        }
        if (now >= nextTick)
        {
            nextTick = now.AddSeconds(1);
            Rebuild();
            CheckBanners();
        }
    }

    // ---- phone Farm list ---------------------------------------------------------------------

    private void PollPhone()
    {
        string json;
        try { json = farmListGate.InvokeFunc(); }
        catch
        {
            // Phone not installed or still loading.
            if (PhoneListSeen) Plugin.Log.Debug("NodePlanner: phone Farm list not reachable");
            PhoneListSeen = false;
            farmItems = new();
            return;
        }

        var list = new List<FarmItem>();
        try
        {
            using var doc = JsonDocument.Parse(string.IsNullOrEmpty(json) ? "[]" : json);
            if (doc.RootElement.ValueKind == JsonValueKind.Array)
                foreach (var e in doc.RootElement.EnumerateArray())
                {
                    var id = e.TryGetProperty("itemId", out var p) && p.TryGetUInt32(out var u) ? u : 0;
                    if (id == 0) continue;
                    list.Add(new FarmItem(
                        id,
                        e.TryGetProperty("name", out var n) && n.ValueKind == JsonValueKind.String ? n.GetString() ?? "" : "",
                        e.TryGetProperty("timed", out var t) && t.ValueKind == JsonValueKind.True,
                        e.TryGetProperty("done", out var d) && d.ValueKind == JsonValueKind.True));
                }
        }
        catch (Exception e)
        {
            Plugin.Log.Debug($"NodePlanner: could not read the Farm list ({e.Message})");
            return;
        }
        PhoneListSeen = true;
        farmItems = list;

        // Ask the phone for windows of timed items we don't have yet ("" while it is still loading: try again next poll).
        foreach (var f in list)
        {
            if (!f.Timed || phoneWindows.ContainsKey(f.ItemId)) continue;
            try
            {
                var w = farmWindowsGate.InvokeFunc(f.ItemId);
                if (string.IsNullOrEmpty(w)) continue;
                using var doc = JsonDocument.Parse(w);
                var wins = new List<(int, int)>();
                if (doc.RootElement.TryGetProperty("windows", out var arr) && arr.ValueKind == JsonValueKind.Array)
                    foreach (var pair in arr.EnumerateArray())
                        if (pair.ValueKind == JsonValueKind.Array && pair.GetArrayLength() >= 2)
                            wins.Add((pair[0].GetInt32(), pair[1].GetInt32()));
                var terr = doc.RootElement.TryGetProperty("territory", out var tp) && tp.TryGetUInt32(out var tu) ? tu : 0;
                if (wins.Count > 0) phoneWindows[f.ItemId] = (wins, terr);
            }
            catch (Exception e)
            {
                Plugin.Log.Debug($"NodePlanner: phone windows for {f.ItemId} not ready ({e.Message})");
            }
        }
    }

    // ---- calendar ----------------------------------------------------------------------------

    private string ItemName(uint id, string fallback)
    {
        if (fallback.Length > 0) return fallback;
        if (Data?.ItemById.TryGetValue(id, out var gi) == true) return gi.Name;
        return Plugin.DataManager.GetExcelSheet<Lumina.Excel.Sheets.Item>().TryGetRow(id, out var it) ? it.Name.ExtractText() : $"Item #{id}";
    }

    private string ZoneName(uint territory)
    {
        if (territory == 0) return "Unknown zone";
        if (Data?.ZoneNames.TryGetValue(territory, out var z) == true) return z;
        return Plugin.DataManager.GetExcelSheet<Lumina.Excel.Sheets.TerritoryType>().TryGetRow(territory, out var t)
               && t.PlaceName.ValueNullable is { } pn ? pn.Name.ExtractText() : $"Zone #{territory}";
    }

    private void Rebuild()
    {
        var cfg = plugin.Config;
        var data = Data;
        var wanted = new Dictionary<uint, Tracked>();

        foreach (var f in farmItems)
        {
            if (f.Done) continue;
            var hasOwn = data?.Windows.ContainsKey(f.ItemId) == true;
            if (!f.Timed && !hasOwn) continue;
            wanted[f.ItemId] = new Tracked { ItemId = f.ItemId, Name = f.Name, FromFarm = true };
        }
        if (cfg.IncludePinned)
            foreach (var id in cfg.Pinned)
            {
                if (wanted.TryGetValue(id, out var t)) t.FromPin = true;
                else wanted[id] = new Tracked { ItemId = id, FromPin = true };
            }

        var nowEt = EorzeaClock.Minute;
        var localNow = DateTime.Now;
        var list = new List<Tracked>();
        foreach (var t in wanted.Values)
        {
            uint terr = 0;
            if (phoneWindows.TryGetValue(t.ItemId, out var pw))
            {
                t.Windows = pw.Windows;
                terr = pw.Territory;
            }
            else if (data != null && data.Windows.TryGetValue(t.ItemId, out var own))
                t.Windows = own;
            if (t.Windows.Count == 0) continue; // not loaded yet, or not timed
            if (terr == 0 && data != null) data.Territory.TryGetValue(t.ItemId, out terr);

            t.Name = ItemName(t.ItemId, t.Name);
            t.Zone = ZoneName(terr);
            t.Enabled = !cfg.Disabled.Contains(t.ItemId);
            t.Color = Palette[(int)(t.ItemId % (uint)Palette.Length)];

            double bestLeft = -1, soonest = double.MaxValue;
            foreach (var (st, len) in t.Windows)
            {
                var since = ((nowEt - st) % 1440 + 1440) % 1440;
                var up = since < len;
                DateTime openLocal;
                if (up)
                {
                    bestLeft = Math.Max(bestLeft, len - since);
                    openLocal = localNow.AddMinutes(-EorzeaClock.RealMinutes(since));
                }
                else
                {
                    soonest = Math.Min(soonest, 1440 - since);
                    openLocal = localNow.AddMinutes(EorzeaClock.RealMinutes(1440 - since));
                }
                var closeLocal = openLocal.AddMinutes(EorzeaClock.RealMinutes(len));
                t.Views.Add(new WindowView
                {
                    Start = st,
                    Length = len,
                    UpNow = up,
                    Text = $"ET {EorzeaClock.Hhmm(st)}-{EorzeaClock.Hhmm(st + len)}   your time {openLocal:HH:mm}-{closeLocal:HH:mm}{(up ? " (now)" : "")}",
                });
            }
            t.Up = bestLeft >= 0;
            t.RealMinutes = EorzeaClock.RealMinutes(t.Up ? bestLeft : soonest);
            var mins = Math.Max(1, (int)Math.Ceiling(t.RealMinutes));
            t.Status = t.Up ? $"up now ({mins}m left)" : $"opens in {mins} min";
            t.Short = t.Up ? $"{t.Name} is up ({mins}m left)" : $"{t.Name} in {mins} min";
            t.Views.Sort((a, b) => a.Start.CompareTo(b.Start));
            list.Add(t);
        }

        // Up ones first (closing soonest first), then by how soon they open.
        list.Sort((a, b) => a.Up != b.Up ? (a.Up ? -1 : 1) : a.RealMinutes.CompareTo(b.RealMinutes));
        All = list;
        Active = list.Where(t => t.Enabled).ToList();
        UpCount = Active.Count(t => t.Up);
    }

    // ---- banners -----------------------------------------------------------------------------

    private void CheckBanners()
    {
        var cfg = plugin.Config;
        var total = EorzeaClock.Total;
        var today = Math.Floor(total / 1440.0) * 1440.0;
        announced.RemoveWhere(k => k.Item2 < total - 60);
        if (!cfg.BannersOn || !Plugin.ClientState.IsLoggedIn) return;

        var lead = Math.Clamp(cfg.LeadMinutes, 1, 30);
        var nowEt = total - today;
        var due = new List<(Tracked Item, int Minutes)>();
        foreach (var t in Active)
        {
            if (t.Up) continue; // already up through another window
            foreach (var (st, len) in t.Windows)
            {
                var until = ((st - nowEt) % 1440 + 1440) % 1440;
                if (until <= 0.01) continue;
                var real = EorzeaClock.RealMinutes(until);
                if (real > lead) continue;
                var key = (t.ItemId, (long)Math.Round(total + until));
                if (!announced.Add(key)) continue;
                due.Add((t, Math.Max(1, (int)Math.Ceiling(real))));
            }
        }
        if (due.Count == 0) return;

        // One banner per item, and one combined banner when several open together.
        var byItem = due.GroupBy(d => d.Item.ItemId).Select(g => g.OrderBy(x => x.Minutes).First()).ToList();
        if (byItem.Count == 1)
        {
            var (t, m) = byItem[0];
            plugin.SendBanner("Timed node soon", $"{t.Name} opens in {m} min ({t.Zone})");
        }
        else
        {
            plugin.SendBanner($"{byItem.Count} timed nodes soon",
                string.Join("; ", byItem.Select(d => $"{d.Item.Name} in {d.Minutes} min ({d.Item.Zone})")));
        }
        Plugin.Log.Information($"NodePlanner: banner for {string.Join(", ", byItem.Select(d => d.Item.Name))}");
    }
}
