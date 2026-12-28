using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Penumbra.Api.Enums;

namespace ModTestBench;

/// <summary>
/// The test bench itself: which mod is picked, its options, and the temporary Penumbra settings we put on you.
/// The UI only queues work (Do); everything that talks to Penumbra runs in Update, on the framework thread.
/// Nothing here changes your real Penumbra setup: all settings are temporary and carry our own key.
/// </summary>
public sealed class Bench : IDisposable
{
    /// <summary>Our lock key on temporary mod settings ("MTB"). Only settings with this key are ever removed.</summary>
    public const int Key = 0x4D5442;
    public const string Source = "ModTestBench";

    private readonly Plugin plugin;
    private Configuration Config => plugin.Config;

    private readonly Penumbra.Api.IpcSubscribers.GetModDirectory penModDir;
    private readonly Penumbra.Api.IpcSubscribers.GetModList penModList;
    private readonly Penumbra.Api.IpcSubscribers.GetCollectionForObject penCollection;
    private readonly Penumbra.Api.IpcSubscribers.GetCurrentModSettingsWithTemp penSettings;
    private readonly Penumbra.Api.IpcSubscribers.SetTemporaryModSettingsPlayer penSetTemp;
    private readonly Penumbra.Api.IpcSubscribers.RemoveTemporaryModSettingsPlayer penRemoveTemp;
    private readonly Penumbra.Api.IpcSubscribers.RemoveAllTemporaryModSettingsPlayer penClearTemp;
    private readonly Penumbra.Api.IpcSubscribers.RemoveAllTemporaryModSettings penClearTempCollection;
    private readonly Penumbra.Api.IpcSubscribers.RedrawObject penRedraw;
    private readonly IDisposable? modAdded;
    private readonly IDisposable? modDeleted;

    private readonly ConcurrentQueue<Action> work = new();
    private readonly CancellationTokenSource cancel = new();

    // ---- what the UI shows (set on the framework thread, read by the UI) ----
    public volatile IReadOnlyList<(string Dir, string Name)> Mods = Array.Empty<(string, string)>();
    public string ModRoot { get; private set; } = string.Empty;
    public string? SelectedDir { get; private set; }
    public string SelectedName { get; private set; } = string.Empty;
    public volatile ModInfo? Info;
    /// <summary>Chosen options of the picked mod: group name to option names.</summary>
    public Dictionary<string, List<string>> Choice { get; private set; } = new();
    public volatile IReadOnlyList<string> Changes = Array.Empty<string>();

    public bool Active { get; private set; }
    public bool ModOn { get; private set; } = true;
    public string TriedDir { get; private set; } = string.Empty;
    public string TriedName { get; private set; } = string.Empty;
    /// <summary>Other enabled mods that change the same files as the picked mod with its chosen options.</summary>
    public volatile IReadOnlyList<(string Dir, string Name)> Overlaps = Array.Empty<(string, string)>();
    public bool OverlapBusy => overlapTask != null;
    public IReadOnlyDictionary<string, string> Hidden => hidden;

    public string Status { get; private set; } = "Pick a mod, choose its options and press Try on.";
    public bool StatusIsProblem { get; private set; }

    /// <summary>Raised (on the framework thread) when everything we changed has been put back.</summary>
    public event Action? PutBack;

    private readonly Dictionary<string, string> hidden = new(StringComparer.OrdinalIgnoreCase);
    private Task<ModInfo?>? infoTask;
    private Task<List<string>>? overlapTask;
    private Guid overlapCollection;
    private Dictionary<string, List<string>> overlapChoice = new();
    private string overlapDir = string.Empty;
    private Guid collection;
    private bool modsDirty = true;
    private bool cleanedUp;

    public Bench(Plugin plugin)
    {
        this.plugin = plugin;
        var pi = Plugin.PluginInterface;
        penModDir = new(pi);
        penModList = new(pi);
        penCollection = new(pi);
        penSettings = new(pi);
        penSetTemp = new(pi);
        penRemoveTemp = new(pi);
        penClearTemp = new(pi);
        penClearTempCollection = new(pi);
        penRedraw = new(pi);
        try
        {
            modAdded = Penumbra.Api.IpcSubscribers.ModAdded.Subscriber(pi, _ => modsDirty = true);
            modDeleted = Penumbra.Api.IpcSubscribers.ModDeleted.Subscriber(pi, _ => modsDirty = true);
        }
        catch (Exception e) { Plugin.Log.Debug(e, "ModTestBench: could not listen for new mods"); }
        ModFiles.WarmItemIndex();
    }

    public static bool HasPenumbra =>
        Plugin.PluginInterface.InstalledPlugins.Any(p => p.IsLoaded && p.InternalName == "Penumbra");

    private static bool PlayerHere => Plugin.ClientState.IsLoggedIn && Plugin.ObjectTable.LocalPlayer != null;

    /// <summary>Queue something to run on the framework thread (next Update).</summary>
    public void Do(Action a) => work.Enqueue(a);

    private void Say(string text, bool problem = false)
    {
        Status = text;
        StatusIsProblem = problem;
    }

    // ---------- framework tick ----------

    public void Update()
    {
        if (!cleanedUp && PlayerHere)
        {
            cleanedUp = true;
            ClearLeftovers();
        }

        if (modsDirty) RefreshMods();

        while (work.TryDequeue(out var a))
        {
            try { a(); }
            catch (Exception e)
            {
                Plugin.Log.Error(e, "ModTestBench: action failed");
                Say($"Something went wrong: {e.Message}", true);
            }
        }

        if (infoTask is { IsCompleted: true } it)
        {
            infoTask = null;
            var info = it.IsCompletedSuccessfully ? it.Result : null;
            if (info != null && string.Equals(info.Dir, SelectedDir, StringComparison.OrdinalIgnoreCase)) OnInfoLoaded(info);
        }

        if (overlapTask is { IsCompleted: true } ot)
        {
            overlapTask = null;
            if (ot.IsCompletedSuccessfully && string.Equals(overlapDir, SelectedDir, StringComparison.OrdinalIgnoreCase))
                OnOverlapCandidates(ot.Result);
        }
    }

    // ---------- the mod list ----------

    public void RequestModList() => modsDirty = true;

    private DateTime lastModRefresh = DateTime.MinValue;

    /// <summary>Asks for the list only if it's empty (e.g. Penumbra loaded after us), at most every few seconds.</summary>
    public void RequestModListOnce()
    {
        if (Mods.Count == 0 && DateTime.Now - lastModRefresh > TimeSpan.FromSeconds(5)) modsDirty = true;
    }

    private void RefreshMods()
    {
        modsDirty = false;
        lastModRefresh = DateTime.Now;
        if (!HasPenumbra) { Mods = Array.Empty<(string, string)>(); return; }
        try
        {
            ModRoot = penModDir.Invoke() ?? string.Empty;
            Mods = penModList.Invoke()
                .Select(kv => (kv.Key, string.IsNullOrWhiteSpace(kv.Value) ? kv.Key : kv.Value))
                .OrderBy(m => m.Item2, StringComparer.OrdinalIgnoreCase)
                .ToList();
        }
        catch (Exception e)
        {
            Plugin.Log.Debug(e, "ModTestBench: Penumbra did not give the mod list");
            Say("Penumbra did not answer. Is it loaded?", true);
        }
    }

    // ---------- picking a mod ----------

    /// <summary>Pick a mod (call from the UI). Reads its options in the background.</summary>
    public void Select(string dir, string name)
    {
        if (string.Equals(dir, SelectedDir, StringComparison.OrdinalIgnoreCase)) return;
        SelectedDir = dir;
        SelectedName = name;
        Info = null;
        Choice = new();
        Changes = Array.Empty<string>();
        Overlaps = Array.Empty<(string, string)>();
        var root = ModRoot;
        if (root.Length == 0) { Say("Penumbra's mod folder is not known yet.", true); return; }
        infoTask = Task.Run(() => (ModInfo?)ModFiles.Read(root, dir, maxAgeMs: 0), cancel.Token);
        if (!Active) Say($"Reading \"{name}\"...");
    }

    private void OnInfoLoaded(ModInfo info)
    {
        Info = info;
        var choice = info.Groups.ToDictionary(g => g.Name, g => g.DefaultChoice().ToList());

        // Start from the options you already use for this mod, if it's on in your collection.
        try
        {
            if (HasPenumbra && PlayerHere)
            {
                var (valid, _, coll) = penCollection.Invoke(0);
                if (valid)
                {
                    var (ec, st) = penSettings.Invoke(coll.Id, info.Dir, string.Empty, false, true, 0);
                    if (ec == PenumbraApiEc.Success && st is { } s && s.Item1)
                        foreach (var kv in s.Item3)
                            if (choice.ContainsKey(kv.Key)) choice[kv.Key] = kv.Value.ToList();
                }
            }
        }
        catch (Exception e) { Plugin.Log.Debug(e, "ModTestBench: could not read the mod's current settings"); }

        Choice = choice;
        UpdateChanges();
        if (!Active) Say(info.Groups.Count > 0 ? "Choose options, then press Try on." : "This mod has no options. Press Try on.");
        StartOverlapScan();
    }

    /// <summary>Called by the UI after it changed Choice.</summary>
    public void OptionsChanged()
    {
        UpdateChanges();
        var dir = SelectedDir;
        var snapshot = CopyChoice();
        Do(() =>
        {
            if (Active && string.Equals(TriedDir, dir, StringComparison.OrdinalIgnoreCase)) Apply(dir!, SelectedName, ModOn, snapshot);
            StartOverlapScan();
        });
    }

    private void UpdateChanges()
    {
        var info = Info;
        Changes = info == null ? Array.Empty<string>() : ModFiles.Describe(info.FilesFor(Choice));
    }

    public Dictionary<string, List<string>> CopyChoice() => Choice.ToDictionary(kv => kv.Key, kv => kv.Value.ToList());

    // ---------- trying it on ----------

    /// <summary>Try the picked mod on with the chosen options (call from the UI).</summary>
    public void TryOn()
    {
        if (SelectedDir is not { } dir) return;
        var name = SelectedName;
        var snapshot = CopyChoice();
        Do(() => Apply(dir, name, true, snapshot));
    }

    /// <summary>Flip the tried mod on/off to compare (still temporary).</summary>
    public void ToggleOn()
    {
        if (!Active) return;
        var dir = TriedDir;
        var name = TriedName;
        var on = !ModOn;
        var snapshot = string.Equals(dir, SelectedDir, StringComparison.OrdinalIgnoreCase) ? CopyChoice() : lastOptions;
        Do(() => Apply(dir, name, on, snapshot));
    }

    private Dictionary<string, List<string>> lastOptions = new();

    private void Apply(string dir, string name, bool on, Dictionary<string, List<string>> options)
    {
        if (!HasPenumbra) { Say("Penumbra isn't loaded.", true); return; }
        if (!PlayerHere) { Say("Your character isn't loaded yet.", true); return; }

        var (valid, _, coll) = penCollection.Invoke(0);
        if (!valid) { Say("Penumbra could not find your character.", true); return; }

        // One mod at a time: take the earlier one off first.
        if (Active && !string.Equals(TriedDir, dir, StringComparison.OrdinalIgnoreCase))
        {
            try { penRemoveTemp.Invoke(0, TriedDir, Key, TriedName); } catch (Exception e) { Plugin.Log.Debug(e, "ModTestBench: remove failed"); }
            UnhideAll(redraw: false);
        }

        var opts = options.ToDictionary(kv => kv.Key, kv => (IReadOnlyList<string>)kv.Value);
        var priority = Math.Clamp(Config.TryPriority, 1, 1_000_000);
        var ec = penSetTemp.Invoke(0, dir, false, on, priority, opts, Source, Key, name);
        if (ec != PenumbraApiEc.Success)
        {
            Say(Explain(ec, name), true);
            Plugin.Log.Information($"ModTestBench: could not try \"{name}\": {ec}");
            return;
        }

        Active = true;
        ModOn = on;
        TriedDir = dir;
        TriedName = name;
        lastOptions = options;
        collection = coll.Id;
        if (Config.LastCollection != coll.Id)
        {
            Config.LastCollection = coll.Id;
            Config.Save();
        }
        SyncHidden(redraw: false);
        Redraw();
        Say(on ? $"Trying \"{name}\" (on). Your real mod settings are unchanged." : $"\"{name}\" is off for comparing. Press Mod on to see it again.");
        Plugin.Log.Information($"ModTestBench: trying {dir} on={on} priority={priority}");
    }

    private static string Explain(PenumbraApiEc ec, string name) => ec switch
    {
        PenumbraApiEc.ModMissing => $"Penumbra can't find \"{name}\" any more. Press Refresh.",
        PenumbraApiEc.TemporarySettingDisallowed => $"Another plugin is already holding \"{name}\" (for example a look from the phone). Take that off first.",
        PenumbraApiEc.TemporarySettingImpossible => "Your character's collection can't take temporary settings.",
        PenumbraApiEc.OptionGroupMissing or PenumbraApiEc.OptionMissing => "Some options no longer match the mod. Pick it again.",
        PenumbraApiEc.InvalidArgument => "Your character isn't loaded.",
        _ => $"Penumbra said no ({ec}).",
    };

    private void Redraw()
    {
        if (!PlayerHere) return;
        try { penRedraw.Invoke(0, RedrawType.Redraw); }
        catch (Exception e) { Plugin.Log.Debug(e, "ModTestBench: redraw failed"); }
    }

    // ---------- other mods that change the same files ----------

    public void SetHideOverlapping(bool hide)
    {
        Config.HideOverlapping = hide;
        Config.Save();
        Do(() =>
        {
            if (SyncHidden(redraw: true) && Active)
                Say(hide ? $"Hid {hidden.Count} other mod(s) while trying." : "Other mods are showing again.");
        });
    }

    private void StartOverlapScan()
    {
        if (SelectedDir is not { } dir || Info is not { } info || ModRoot.Length == 0 || !HasPenumbra || !PlayerHere) return;
        try
        {
            var (valid, _, coll) = penCollection.Invoke(0);
            if (!valid) return;
            overlapCollection = coll.Id;
        }
        catch (Exception e) { Plugin.Log.Debug(e, "ModTestBench: no collection"); return; }

        var root = ModRoot;
        var mine = info.FilesFor(Choice);
        var others = Mods.Select(m => m.Dir).Where(d => !string.Equals(d, dir, StringComparison.OrdinalIgnoreCase)).ToList();
        overlapDir = dir;
        overlapChoice = CopyChoice();
        if (mine.Count == 0) { Overlaps = Array.Empty<(string, string)>(); return; }
        overlapTask = Task.Run(() =>
        {
            var hits = new List<string>();
            foreach (var d in others)
            {
                if (cancel.IsCancellationRequested) break;
                if (ModFiles.Read(root, d).AllFiles.Overlaps(mine)) hits.Add(d);
            }
            return hits;
        }, cancel.Token);
    }

    /// <summary>Of the mods that could clash, keep the ones that are on in your collection and really touch the same files with their settings.</summary>
    private void OnOverlapCandidates(List<string> candidates)
    {
        if (Info is not { } info) return;
        var mine = info.FilesFor(overlapChoice);
        var names = Mods.ToDictionary(m => m.Dir, m => m.Name, StringComparer.OrdinalIgnoreCase);
        var list = new List<(string, string)>();
        foreach (var d in candidates)
        {
            try
            {
                var (ec, st) = penSettings.Invoke(overlapCollection, d, string.Empty, false, true, 0);
                if (ec != PenumbraApiEc.Success || st is not { } s || !s.Item1) continue;
                var theirs = ModFiles.Read(ModRoot, d).FilesFor(s.Item3.ToDictionary(kv => kv.Key, kv => kv.Value.ToList()));
                if (theirs.Overlaps(mine)) list.Add((d, names.TryGetValue(d, out var n) ? n : d));
            }
            catch (Exception e) { Plugin.Log.Debug(e, $"ModTestBench: could not check {d}"); }
        }
        Overlaps = list.OrderBy(x => x.Item2, StringComparer.OrdinalIgnoreCase).ToList();
        if (SyncHidden(redraw: true) && Active && hidden.Count > 0) Say($"Trying \"{TriedName}\" with {hidden.Count} other mod(s) hidden.");
    }

    /// <summary>Makes the hidden mods match the setting. Returns true if anything changed.</summary>
    private bool SyncHidden(bool redraw)
    {
        if (!HasPenumbra) return false;
        var want = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        // With the tried mod switched off (the "without" side of A/B) your other mods show as normal.
        if (Active && ModOn && Config.HideOverlapping)
        {
            // The overlap list belongs to another picked mod: leave the hidden ones as they are.
            if (!string.Equals(overlapDir, TriedDir, StringComparison.OrdinalIgnoreCase)) return false;
            foreach (var (d, n) in Overlaps) want[d] = n;
        }

        var changed = false;
        foreach (var (d, n) in hidden.ToList())
        {
            if (want.ContainsKey(d)) continue;
            try { penRemoveTemp.Invoke(0, d, Key, n); } catch (Exception e) { Plugin.Log.Debug(e, $"ModTestBench: unhide {d} failed"); }
            hidden.Remove(d);
            changed = true;
        }
        var failed = 0;
        foreach (var (d, n) in want)
        {
            if (hidden.ContainsKey(d)) continue;
            try
            {
                var ec = penSetTemp.Invoke(0, d, false, false, 0, new Dictionary<string, IReadOnlyList<string>>(), Source, Key, n);
                if (ec == PenumbraApiEc.Success) { hidden[d] = n; changed = true; }
                else failed++;
            }
            catch (Exception e) { failed++; Plugin.Log.Debug(e, $"ModTestBench: hide {d} failed"); }
        }
        if (failed > 0) Say($"{failed} overlapping mod(s) could not be hidden (another plugin holds them).", true);
        if (changed && redraw) Redraw();
        return changed;
    }

    private void UnhideAll(bool redraw)
    {
        foreach (var (d, n) in hidden.ToList())
            try { penRemoveTemp.Invoke(0, d, Key, n); } catch (Exception e) { Plugin.Log.Debug(e, $"ModTestBench: unhide {d} failed"); }
        var any = hidden.Count > 0;
        hidden.Clear();
        if (any && redraw) Redraw();
    }

    // ---------- putting everything back ----------

    /// <summary>"Put everything back" (from the UI): queued for the framework thread.</summary>
    public void RequestPutBack(string why = "Everything is back to normal.") => Do(() => PutEverythingBack(why, notify: true));

    /// <summary>Removes every temporary setting with our key and redraws you. Safe to call any time.</summary>
    public void PutEverythingBack(string why, bool notify)
    {
        var any = Active || hidden.Count > 0;
        var cleared = false;
        if (HasPenumbra)
        {
            if (PlayerHere)
            {
                try { cleared |= penClearTemp.Invoke(0, Key) == PenumbraApiEc.Success; }
                catch (Exception e) { Plugin.Log.Debug(e, "ModTestBench: clear (player) failed"); }
            }
            foreach (var c in new[] { collection, Config.LastCollection }.Distinct())
            {
                if (c == Guid.Empty) continue;
                try { cleared |= penClearTempCollection.Invoke(c, Key) == PenumbraApiEc.Success; }
                catch (Exception e) { Plugin.Log.Debug(e, "ModTestBench: clear (collection) failed"); }
            }
        }
        hidden.Clear();
        Active = false;
        ModOn = true;
        TriedDir = string.Empty;
        TriedName = string.Empty;
        if (any || cleared) Redraw();
        if (any)
        {
            Plugin.Log.Information($"ModTestBench: put everything back ({why})");
            Say(why);
            if (notify) PutBack?.Invoke();
        }
    }

    /// <summary>At startup / login: clear anything with our key that an earlier session left behind.</summary>
    private void ClearLeftovers()
    {
        if (!HasPenumbra) return;
        var found = false;
        try { found |= penClearTemp.Invoke(0, Key) == PenumbraApiEc.Success; }
        catch (Exception e) { Plugin.Log.Debug(e, "ModTestBench: startup clear failed"); }
        if (Config.LastCollection != Guid.Empty)
            try { found |= penClearTempCollection.Invoke(Config.LastCollection, Key) == PenumbraApiEc.Success; }
            catch (Exception e) { Plugin.Log.Debug(e, "ModTestBench: startup clear (collection) failed"); }
        if (found)
        {
            Plugin.Log.Information("ModTestBench: cleared leftover temporary settings from an earlier session");
            Redraw();
        }
    }

    /// <summary>Logged out: put back, and clear leftovers again on the next login.</summary>
    public void OnLogout()
    {
        PutEverythingBack("Put back because you logged out.", notify: false);
        cleanedUp = false;
    }

    public void Dispose()
    {
        cancel.Cancel();
        try { PutEverythingBack("Plugin unloaded.", notify: false); }
        catch (Exception e) { Plugin.Log.Debug(e, "ModTestBench: put back on unload failed"); }
        modAdded?.Dispose();
        modDeleted?.Dispose();
        cancel.Dispose();
    }
}
