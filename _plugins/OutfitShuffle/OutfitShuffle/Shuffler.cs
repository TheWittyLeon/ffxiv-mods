using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using Dalamud.Game.ClientState.Conditions;
using Dalamud.Plugin.Ipc;

namespace OutfitShuffle;

public sealed record LookInfo(string Id, string Name, string Folder);

/// <summary>
/// Reads the phone's Looks, decides when a shuffle is due, waits until it's safe and asks the phone to wear one.
/// Everything here runs on the framework thread (Update) except the UI reading the cached snapshots.
/// </summary>
public sealed class Shuffler : IDisposable
{
    private readonly Plugin plugin;
    private readonly ICallGateSubscriber<string> looksList;
    private readonly ICallGateSubscriber<string> looksWearing;
    private readonly ICallGateSubscriber<string, bool> looksWear;

    private static readonly Random Rng = new();

    // Snapshots for the UI (swapped as whole objects, never mutated).
    private volatile IReadOnlyList<LookInfo> looks = Array.Empty<LookInfo>();
    private volatile IReadOnlyList<string> folderTree = Array.Empty<string>();
    private volatile string wearingId = string.Empty;
    private volatile bool phoneReady;

    private DateTime nextRefresh = DateTime.MinValue;
    private volatile bool refreshSoon = true;

    // Pending shuffle: only ever one, so nothing piles up.
    private string? pending;
    private bool pendingManual;
    private DateTime pendingSince;
    private DateTime nextTry = DateTime.MinValue;

    private DateTime? loginAt;
    private DateTime nextInterval = DateTime.MaxValue;
    private DateTime nextDaily = DateTime.MaxValue;
    private bool wasEnabled;

    public IReadOnlyList<LookInfo> Looks => looks;
    public IReadOnlyList<string> FolderTree => folderTree;
    public string WearingId => wearingId;
    public bool PhoneReady => phoneReady;
    public string? Pending => pending;
    public string WaitReason { get; private set; } = string.Empty;
    public string LastMessage { get; private set; } = string.Empty;
    public DateTime NextInterval => nextInterval;
    public DateTime NextDaily => nextDaily;

    public event Action<LookInfo>? Shuffled;

    public Shuffler(Plugin plugin)
    {
        this.plugin = plugin;
        var pi = Plugin.PluginInterface;
        looksList = pi.GetIpcSubscriber<string>("PocketPhone.Looks.List");
        looksWearing = pi.GetIpcSubscriber<string>("PocketPhone.Looks.Wearing");
        looksWear = pi.GetIpcSubscriber<string, bool>("PocketPhone.Looks.Wear");
        Plugin.ClientState.Login += OnLogin;
        Plugin.ClientState.Logout += OnLogout;
    }

    public void Dispose()
    {
        Plugin.ClientState.Login -= OnLogin;
        Plugin.ClientState.Logout -= OnLogout;
    }

    private void OnLogin() => loginAt = DateTime.Now;

    private void OnLogout(int type, int code)
    {
        loginAt = null;
        pending = null;
    }

    /// <summary>Asks for the look list to be re-read on the next framework tick.</summary>
    public void RequestRefresh() => refreshSoon = true;

    /// <summary>"Shuffle now": queued, done on the next safe framework tick.</summary>
    public void ShuffleNow()
    {
        Queue("Shuffle now", manual: true);
        refreshSoon = true;
    }

    private void Queue(string reason, bool manual)
    {
        if (pending == null) pendingSince = DateTime.Now;
        pending = reason;
        pendingManual |= manual;
        nextTry = DateTime.MinValue;
    }

    // ------------------------------------------------------------------ framework tick

    public void Update()
    {
        var now = DateTime.Now;
        if (refreshSoon || now >= nextRefresh) Refresh(now);

        var cfg = plugin.Config;
        if (cfg.Enabled && !wasEnabled) ArmTimers(now);
        if (!cfg.Enabled && wasEnabled)
        {
            nextInterval = nextDaily = DateTime.MaxValue;
            if (!pendingManual) pending = null;
        }
        wasEnabled = cfg.Enabled;

        if (cfg.Enabled)
        {
            if (cfg.OnLogin && loginAt is { } at && Plugin.ObjectTable.LocalPlayer != null && now - at >= TimeSpan.FromSeconds(5))
            {
                loginAt = null;
                Queue("Login", false);
            }
            if (!cfg.Every) nextInterval = DateTime.MaxValue;
            else if (nextInterval == DateTime.MaxValue) nextInterval = now.AddMinutes(IntervalMinutes);
            else if (now >= nextInterval)
            {
                nextInterval = now.AddMinutes(IntervalMinutes);
                Queue("Timer", false);
            }
            if (!cfg.AtTime) nextDaily = DateTime.MaxValue;
            else if (nextDaily == DateTime.MaxValue) nextDaily = NextDailyAfter(now);
            else if (now >= nextDaily)
            {
                nextDaily = NextDailyAfter(now.AddMinutes(1));
                Queue("Time of day", false);
            }
        }
        if (loginAt is { } old && now - old > TimeSpan.FromMinutes(2)) loginAt = null; // feature was off at login

        if (pending == null || now < nextTry) return;
        nextTry = now.AddSeconds(1);

        if (!phoneReady)
        {
            WaitReason = "Needs PocketPhone's Looks app";
            if (now - pendingSince > TimeSpan.FromMinutes(5)) GiveUp("PocketPhone's Looks app isn't there.");
            return;
        }
        var unsafeReason = UnsafeReason();
        if (unsafeReason != null)
        {
            WaitReason = $"Waiting: {unsafeReason}";
            return;
        }
        WaitReason = string.Empty;
        TryShuffle(now);
    }

    public void ArmTimers(DateTime now)
    {
        nextInterval = plugin.Config.Every ? now.AddMinutes(IntervalMinutes) : DateTime.MaxValue;
        nextDaily = plugin.Config.AtTime ? NextDailyAfter(now) : DateTime.MaxValue;
    }

    private int IntervalMinutes => Math.Max(15, plugin.Config.EveryMinutes);

    private DateTime NextDailyAfter(DateTime now)
    {
        var t = now.Date.AddHours(Math.Clamp(plugin.Config.AtHour, 0, 23)).AddMinutes(Math.Clamp(plugin.Config.AtMinute, 0, 59));
        return t > now ? t : t.AddDays(1);
    }

    private void GiveUp(string why)
    {
        LastMessage = why;
        Plugin.Log.Information($"OutfitShuffle: gave up ({pending}): {why}");
        pending = null;
        pendingManual = false;
        WaitReason = string.Empty;
    }

    private void TryShuffle(DateTime now)
    {
        var (pool, rule) = CurrentPool();
        var pick = Pick(pool);
        if (pick == null)
        {
            GiveUp(pool.Count == 0 ? $"No looks match ({rule})." : $"Only the look you're wearing matches ({rule}).");
            return;
        }

        bool ok;
        try { ok = looksWear.InvokeFunc(pick.Id); }
        catch (Exception e)
        {
            Plugin.Log.Debug($"Looks.Wear failed: {e.Message}");
            ok = false;
        }
        if (!ok)
        {
            // The phone refused (try-on running, etc.). Try again a bit later; give up after 30 minutes.
            WaitReason = "Waiting: the phone said not right now";
            nextTry = now.AddSeconds(30);
            if (now - pendingSince > TimeSpan.FromMinutes(30)) GiveUp("The phone kept saying not right now.");
            return;
        }

        var cfg = plugin.Config;
        cfg.History.Remove(pick.Id);
        cfg.History.Insert(0, pick.Id);
        if (cfg.History.Count > 20) cfg.History.RemoveRange(20, cfg.History.Count - 20);
        cfg.Save();

        Plugin.Log.Information($"OutfitShuffle: wearing {pick.Name} ({pending}, {rule})");
        LastMessage = $"Shuffled: {pick.Name}";
        pending = null;
        pendingManual = false;
        if (cfg.Every) nextInterval = now.AddMinutes(IntervalMinutes);
        wearingId = pick.Id;
        refreshSoon = true;
        Shuffled?.Invoke(pick);
    }

    private void Refresh(DateTime now)
    {
        refreshSoon = false;
        nextRefresh = now.AddSeconds(10);
        try
        {
            var json = looksList.InvokeFunc();
            var list = new List<LookInfo>();
            var wearing = string.Empty;
            using (var doc = JsonDocument.Parse(json))
            {
                foreach (var e in doc.RootElement.EnumerateArray())
                {
                    var id = e.TryGetProperty("id", out var p) ? p.GetString() ?? "" : "";
                    if (id.Length == 0) continue;
                    var name = e.TryGetProperty("name", out p) ? p.GetString() ?? "" : "";
                    var folder = e.TryGetProperty("folder", out p) ? p.GetString() ?? "" : "";
                    if (e.TryGetProperty("wearing", out p) && p.ValueKind == JsonValueKind.True) wearing = id;
                    list.Add(new LookInfo(id, name.Length > 0 ? name : "(no name)", folder.Trim('/')));
                }
            }
            try { wearing = looksWearing.InvokeFunc() ?? wearing; } catch { /* List already told us */ }

            var tree = new SortedSet<string>(StringComparer.OrdinalIgnoreCase) { string.Empty };
            foreach (var l in list)
            {
                var parts = l.Folder.Split('/', StringSplitOptions.RemoveEmptyEntries);
                for (var i = 1; i <= parts.Length; i++) tree.Add(string.Join('/', parts.Take(i)));
            }
            looks = list.OrderBy(l => l.Folder, StringComparer.OrdinalIgnoreCase).ThenBy(l => l.Name, StringComparer.OrdinalIgnoreCase).ToList();
            folderTree = tree.ToList();
            wearingId = wearing;
            phoneReady = true;
        }
        catch (Exception e)
        {
            if (phoneReady) Plugin.Log.Debug($"Looks.List not available: {e.Message}");
            phoneReady = false;
        }
    }

    // ------------------------------------------------------------------ rules

    /// <summary>Folders the rules use right now and a short description of which rule picked them.</summary>
    public (List<string> Folders, string Rule) ActiveFolders()
    {
        var cfg = plugin.Config;
        if (cfg.Seasonal && cfg.MonthFolders.TryGetValue(DateTime.Now.Month, out var month) && month.Count > 0)
            return (month, $"{System.Globalization.CultureInfo.CurrentCulture.DateTimeFormat.GetMonthName(DateTime.Now.Month)} folders");
        if (cfg.TimeOfDay)
        {
            var (period, list) = CurrentPeriod();
            if (list.Count > 0) return (list, $"{period} folders");
        }
        return (cfg.Folders, cfg.Folders.Count == 0 ? "all looks" : "your chosen folders");
    }

    public (string Name, List<string> Folders) CurrentPeriod()
    {
        var cfg = plugin.Config;
        var hour = cfg.UseEorzeaTime ? EorzeaHour() : DateTime.Now.Hour;
        int d = cfg.DayStart, ev = cfg.EveningStart, n = cfg.NightStart;
        // Which start was most recent, going backwards around the clock.
        int Back(int start) => (hour - start + 24) % 24;
        var best = new[] { (Back(d), "Day", cfg.DayFolders), (Back(ev), "Evening", cfg.EveningFolders), (Back(n), "Night", cfg.NightFolders) }
            .OrderBy(x => x.Item1).First();
        return (best.Item2, best.Item3);
    }

    public static int EorzeaHour()
    {
        var et = (long)(DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() * (3600.0 / 175.0) / 1000.0);
        return (int)(et / 3600 % 24);
    }

    public bool InFolders(LookInfo look, IReadOnlyCollection<string> folders)
    {
        if (folders.Count == 0) return true;
        var sub = plugin.Config.IncludeSubfolders;
        foreach (var f in folders)
        {
            if (string.Equals(look.Folder, f, StringComparison.OrdinalIgnoreCase)) return true;
            if (sub && (f.Length == 0 || look.Folder.StartsWith(f + "/", StringComparison.OrdinalIgnoreCase))) return true;
        }
        return false;
    }

    public (List<LookInfo> Pool, string Rule) CurrentPool()
    {
        var (folders, rule) = ActiveFolders();
        return (looks.Where(l => InFolders(l, folders)).ToList(), rule);
    }

    /// <summary>Looks that could be picked next (the pool minus the current look and the recent ones).</summary>
    public List<LookInfo> Candidates(List<LookInfo> pool)
    {
        var cfg = plugin.Config;
        var noCurrent = pool.Where(l => l.Id != wearingId).ToList();
        var recent = cfg.History.Take(Math.Clamp(cfg.AvoidLast, 0, 20)).ToHashSet();
        var fresh = noCurrent.Where(l => !recent.Contains(l.Id)).ToList();
        return fresh.Count > 0 ? fresh : noCurrent; // if everything is recent, just avoid the current one
    }

    private LookInfo? Pick(List<LookInfo> pool)
    {
        var c = Candidates(pool);
        return c.Count == 0 ? null : c[Rng.Next(c.Count)];
    }

    /// <summary>Null when it's fine to change outfit now, otherwise a plain reason.</summary>
    public string? UnsafeReason()
    {
        if (!Plugin.ClientState.IsLoggedIn || Plugin.ObjectTable.LocalPlayer == null) return "not logged in";
        var c = Plugin.Condition;
        if (c[ConditionFlag.BetweenAreas] || c[ConditionFlag.BetweenAreas51]) return "loading screen";
        if (c[ConditionFlag.InCombat]) return "in combat";
        if (c[ConditionFlag.BoundByDuty] || c[ConditionFlag.BoundByDuty56] || c[ConditionFlag.BoundByDuty95]) return "in a duty";
        if (Plugin.ClientState.IsGPosing) return "in GPose";
        if (c[ConditionFlag.WatchingCutscene] || c[ConditionFlag.WatchingCutscene78] || c[ConditionFlag.OccupiedInCutSceneEvent])
            return "in a cutscene";
        if (c[ConditionFlag.Crafting] || c[ConditionFlag.PreparingToCraft] || c[ConditionFlag.ExecutingCraftingAction]) return "crafting";
        if (c[ConditionFlag.Gathering] || c[ConditionFlag.ExecutingGatheringAction]) return "gathering";
        if (c[ConditionFlag.Fishing]) return "fishing";
        if (c[ConditionFlag.RidingPillion]) return "riding as a passenger";
        if (plugin.Config.WaitWhileMounted && c[ConditionFlag.Mounted]) return "mounted";
        if (c[ConditionFlag.Casting] || c[ConditionFlag.Occupied] || c[ConditionFlag.OccupiedInQuestEvent]
            || c[ConditionFlag.OccupiedInEvent] || c[ConditionFlag.OccupiedSummoningBell]) return "busy";
        return null;
    }
}
