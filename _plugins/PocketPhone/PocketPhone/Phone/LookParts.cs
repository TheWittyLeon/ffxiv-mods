using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Glamourer.Api.Enums;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using Penumbra.Api.Enums;

namespace PocketPhone.Phone;

/// <summary>A saved outfit: what each appearance plugin had on, plus a photo.</summary>
public sealed class Look
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string Name { get; set; } = "New look";
    /// <summary>Folder path for sorting looks, with "/" between levels (e.g. "Raid/Savage"); empty for none.</summary>
    public string Folder { get; set; } = string.Empty;
    public DateTime Saved { get; set; } = DateTime.Now;
    /// <summary>Photo file name inside the plugin's looks folder, or null.</summary>
    public string? Photo { get; set; }

    /// <summary>Camera preset to switch to when this look is worn (Camera app), or null.</summary>
    public Guid? CameraPreset { get; set; }
    /// <summary>Glamourer's "show weapon while sheathed" when this look is worn: null leaves it as it is.</summary>
    public bool? ShowWeapon { get; set; }

    public bool UseGlamourer { get; set; } = true;
    public string? Glamourer { get; set; }

    public bool UseMods { get; set; } = true;
    public List<LookMod> Mods { get; set; } = new();

    public bool UseCustomizePlus { get; set; }
    public string? CustomizePlus { get; set; }
    public string? CustomizePlusName { get; set; }
    /// <summary>The saved Customize+ profile this look switches to (its copy above is only a fallback).</summary>
    public Guid? CustomizePlusId { get; set; }

    /// <summary>Off by default: while a look holds your heels, Simple Heels ignores its own and temporary offsets.</summary>
    public bool UseHeels { get; set; }
    public string? Heels { get; set; }

    public bool UseHonorific { get; set; } = true;
    public string? Honorific { get; set; }
    public string? HonorificTitle { get; set; }

    public bool UseMoodles { get; set; }
    public string? Moodles { get; set; }

    public bool UseEmote { get; set; }
    public string Emote { get; set; } = string.Empty;

    /// <summary>Item and dyes per slot, read from the Glamourer data when saved.</summary>
    public List<GearSlot> Gear { get; set; } = new();
}

public sealed class LookMod
{
    public string Dir { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public bool Enabled { get; set; }
    public int Priority { get; set; }
    public Dictionary<string, List<string>> Options { get; set; } = new();
}

public sealed class GearSlot
{
    public string Slot { get; set; } = string.Empty;
    public uint Item { get; set; }
    public byte Stain1 { get; set; }
    public byte Stain2 { get; set; }
}

/// <summary>The looks file (kept apart from the main config, with its own schema version).</summary>
public sealed class LooksFile
{
    public int SchemaVersion { get; set; } = 3;
    public Guid? Wearing { get; set; }
    /// <summary>Customize+ profiles a worn look switched (on / off), kept on disk so "Game look" can switch them back after a reload.</summary>
    public Guid? CPlusEnabledByUs { get; set; }
    public Guid? CPlusDisabledByUs { get; set; }
    public List<Look> Looks { get; set; } = new();
    /// <summary>Folders made in the Looks app (paths like "Raid/Savage"), kept even while empty.</summary>
    public List<string> Folders { get; set; } = new();

    public static string Folder => Path.Combine(Plugin.PluginInterface.GetPluginConfigDirectory(), "looks");
    private static string FilePath => Path.Combine(Plugin.PluginInterface.GetPluginConfigDirectory(), "looks.json");

    public static LooksFile Load()
    {
        try
        {
            if (File.Exists(FilePath))
            {
                var f = JsonConvert.DeserializeObject<LooksFile>(File.ReadAllText(FilePath)) ?? new LooksFile();
                if (f.SchemaVersion < 2)
                {
                    // Version 2: heels are no longer held by looks unless you turn it on (it blocked Simple Heels' temp offsets).
                    foreach (var l in f.Looks) l.UseHeels = false;
                    f.SchemaVersion = 2;
                    f.Save();
                }
                if (f.SchemaVersion < 3)
                {
                    // Version 3: looks only switch to a saved Customize+ profile. Looks that captured a temporary body
                    // (no profile id) laid it over your profiles and hid every change you made in Customize+.
                    foreach (var l in f.Looks.Where(l => l.CustomizePlusId == null)) l.UseCustomizePlus = false;
                    f.SchemaVersion = 3;
                    f.Save();
                }
                return f;
            }
        }
        catch (Exception e)
        {
            Plugin.Log.Warning(e, "Looks: could not read looks.json");
        }
        return new LooksFile();
    }

    public void Save()
    {
        try
        {
            Directory.CreateDirectory(Path.GetDirectoryName(FilePath)!);
            var tmp = FilePath + ".tmp";
            File.WriteAllText(tmp, JsonConvert.SerializeObject(this, Formatting.Indented));
            File.Move(tmp, FilePath, true);
        }
        catch (Exception e)
        {
            Plugin.Log.Warning(e, "Looks: could not write looks.json");
        }
    }
}

/// <summary>
/// Talks to the appearance plugins through their own IPC. Every call is guarded: a plugin that is not
/// loaded (or answers differently) just makes its part unavailable.
/// </summary>
public sealed class LookParts
{
    private const int PenumbraKey = 0x50506F; // our temporary mod settings carry this key
    private const string Source = "PocketPhone";
    private const int AlwaysWinBoost = 100_000;
    /// <summary>Boost added to each worn mod's priority, by mod folder, so Update can take it off again.</summary>
    private readonly Dictionary<string, int> appliedBoost = new(StringComparer.OrdinalIgnoreCase);

    private readonly Configuration config;
    private int Boost => config.LooksAlwaysWin ? AlwaysWinBoost : Math.Clamp(config.LooksPriorityBoost, 0, 1000);
    private static readonly ApplyFlag GlamFlags = ApplyFlag.Equipment | ApplyFlag.Customization;

    public static readonly string[] SlotOrder =
        { "MainHand", "OffHand", "Head", "Body", "Hands", "Legs", "Feet", "Ears", "Neck", "Wrists", "RFinger", "LFinger" };

    // Penumbra
    private readonly Penumbra.Api.IpcSubscribers.GetModDirectory penModDir;
    private readonly Penumbra.Api.IpcSubscribers.GetModList penModList;
    private readonly Penumbra.Api.IpcSubscribers.GetGameObjectResourcePaths penPaths;
    private readonly Penumbra.Api.IpcSubscribers.GetCollectionForObject penCollection;
    private readonly Penumbra.Api.IpcSubscribers.GetCurrentModSettingsWithTemp penSettings;
    private readonly Penumbra.Api.IpcSubscribers.SetTemporaryModSettingsPlayer penSetTemp;
    private readonly Penumbra.Api.IpcSubscribers.RemoveAllTemporaryModSettingsPlayer penClearTemp;
    private readonly Penumbra.Api.IpcSubscribers.RemoveTemporaryModSettingsPlayer penRemoveOne;
    private readonly Penumbra.Api.IpcSubscribers.RedrawObject penRedraw;

    // Glamourer
    private readonly Glamourer.Api.IpcSubscribers.GetState glamGet;
    private readonly Glamourer.Api.IpcSubscribers.ApplyState glamApply;
    private readonly Glamourer.Api.IpcSubscribers.RevertState glamRevert;

    private DateTime loadedChecked = DateTime.MinValue;
    private HashSet<string> loaded = new(StringComparer.OrdinalIgnoreCase);

    public string LastProblem { get; private set; } = string.Empty;

    public LookParts(Configuration config)
    {
        this.config = config;
        var pi = Plugin.PluginInterface;
        penModDir = new(pi);
        penModList = new(pi);
        penPaths = new(pi);
        penCollection = new(pi);
        penSettings = new(pi);
        penSetTemp = new(pi);
        penClearTemp = new(pi);
        penRemoveOne = new(pi);
        penRedraw = new(pi);
        glamGet = new(pi);
        glamApply = new(pi);
        glamRevert = new(pi);
    }

    /// <summary>
    /// Run once in game (on the framework thread, with you loaded): a temporary Customize+ body left by the phone
    /// outlives a reload and hides every change you make in Customize+ itself, so start clean.
    /// </summary>
    public void StartupCleanup()
    {
        ReleaseHeels();
        ReleaseBodyProfile();
    }

    /// <summary>Plugin unloading: take off what would otherwise stay locked on you (mod settings, heels, title).</summary>
    public void ReleaseTemporary()
    {
        ClearPenumbra();
        ReleaseHeels();
        if (HasHonorific)
            TryDo("Honorific", () => Plugin.PluginInterface.GetIpcSubscriber<int, object>("Honorific.ClearCharacterTitle").InvokeAction(0));
    }

    /// <summary>Forget which Customize+ profiles a look switched (the Body app's Vanilla took over).</summary>
    public static Action? ForgetProfileSwitches;

    /// <summary>Hands your heels back to Simple Heels, so its own settings and temporary offsets work again.</summary>
    public void ReleaseHeels()
    {
        if (HasHeels)
            TryDo("Simple Heels", () => Plugin.PluginInterface.GetIpcSubscriber<int, object>("SimpleHeels.UnregisterPlayer").InvokeAction(0));
    }

    private bool IsLoaded(string internalName)
    {
        if (DateTime.Now - loadedChecked > TimeSpan.FromSeconds(2))
        {
            loadedChecked = DateTime.Now;
            loaded = Plugin.PluginInterface.InstalledPlugins.Where(p => p.IsLoaded)
                .Select(p => p.InternalName).ToHashSet(StringComparer.OrdinalIgnoreCase);
        }
        return loaded.Contains(internalName);
    }

    public bool HasGlamourer => IsLoaded("Glamourer");
    public bool HasPenumbra => IsLoaded("Penumbra");
    public bool HasCustomizePlus => IsLoaded("CustomizePlus");
    public bool HasHeels => IsLoaded("SimpleHeels");
    public bool HasHonorific => IsLoaded("Honorific");
    public bool HasMoodles => IsLoaded("Moodles");

    private T? Try<T>(string what, Func<T> call)
    {
        try { return call(); }
        catch (Exception e)
        {
            LastProblem = $"{what} did not answer.";
            Plugin.Log.Debug(e, $"Looks: {what} IPC failed");
            return default;
        }
    }

    private bool TryDo(string what, Action call)
    {
        try { call(); return true; }
        catch (Exception e)
        {
            LastProblem = $"{what} did not answer.";
            Plugin.Log.Debug(e, $"Looks: {what} IPC failed");
            return false;
        }
    }

    // ---------- Reading what you have on now ----------

    /// <summary>Fills a look with what the local player is wearing now. Turns off parts that could not be read.</summary>
    public void Capture(Look look)
    {
        LastProblem = string.Empty;

        look.Glamourer = HasGlamourer ? Try("Glamourer", () => glamGet.Invoke(0, 0).Item2?.ToString(Formatting.None)) : null;
        look.Gear = ReadGear(look.Glamourer);
        if (look.Glamourer == null) look.UseGlamourer = false;

        look.Mods = HasPenumbra ? Try("Penumbra", ReadMods) ?? new() : new();
        if (look.Mods.Count == 0) look.UseMods = false;

        look.CustomizePlus = null;
        look.CustomizePlusName = null;
        look.CustomizePlusId = null;
        if (HasCustomizePlus)
        {
            var id = Try("Customize+", () => Plugin.PluginInterface
                .GetIpcSubscriber<ushort, (int, Guid?)>("CustomizePlus.Profile.GetActiveProfileIdOnCharacter").InvokeFunc(0));
            // Only a saved profile counts: a temporary body (from the phone, a sync plugin...) is not part of a look.
            if (id.Item2 is { } guid && IsSavedProfile(guid))
            {
                var json = Try("Customize+", () => Plugin.PluginInterface
                    .GetIpcSubscriber<Guid, (int, string?)>("CustomizePlus.Profile.GetByUniqueId").InvokeFunc(guid));
                look.CustomizePlus = json.Item2;
                look.CustomizePlusId = guid;
                look.CustomizePlusName = ReadString(json.Item2, "Name") ?? "Active profile";
            }
        }
        look.UseCustomizePlus = look.CustomizePlus != null;

        look.Heels = HasHeels ? Try("Simple Heels", () => Plugin.PluginInterface.GetIpcSubscriber<string>("SimpleHeels.GetLocalPlayer").InvokeFunc()) : null;
        if (string.IsNullOrWhiteSpace(look.Heels)) look.Heels = null;
        look.UseHeels = false;

        look.Honorific = HasHonorific ? Try("Honorific", () => Plugin.PluginInterface.GetIpcSubscriber<string>("Honorific.GetLocalCharacterTitle").InvokeFunc()) : null;
        look.HonorificTitle = ReadString(look.Honorific, "Title");
        if (string.IsNullOrEmpty(look.HonorificTitle)) { look.Honorific = null; look.HonorificTitle = null; look.UseHonorific = false; }

        look.Moodles = HasMoodles ? ReadMoodles() : null;
        if (string.IsNullOrEmpty(look.Moodles)) { look.Moodles = null; look.UseMoodles = false; }

        look.Saved = DateTime.Now;
    }

    private static string? ReadString(string? json, string key)
    {
        if (string.IsNullOrWhiteSpace(json)) return null;
        try { return JObject.Parse(json)[key]?.ToString(); }
        catch { return null; }
    }

    public static List<GearSlot> ReadGear(string? glamourerJson)
    {
        var list = new List<GearSlot>();
        if (glamourerJson == null) return list;
        try
        {
            var eq = JObject.Parse(glamourerJson)["Equipment"] as JObject;
            if (eq == null) return list;
            foreach (var slot in SlotOrder)
            {
                if (eq[slot] is not JObject o) continue;
                var id = o["ItemId"]?.Value<ulong>() ?? 0;
                list.Add(new GearSlot
                {
                    Slot = slot,
                    Item = id is > 0 and < 2_000_000 ? (uint)id : 0,
                    Stain1 = (byte)(o["Stain"]?.Value<int>() ?? 0),
                    Stain2 = (byte)(o["Stain2"]?.Value<int>() ?? 0),
                });
            }
        }
        catch (Exception e)
        {
            Plugin.Log.Debug(e, "Looks: could not read gear from Glamourer data");
        }
        return list;
    }

    /// <summary>Mods whose files your character is using right now, with their current settings.</summary>
    private List<LookMod> ReadMods()
    {
        var result = new List<LookMod>();
        var modDir = penModDir.Invoke();
        if (string.IsNullOrEmpty(modDir)) return result;
        var root = Path.GetFullPath(modDir).TrimEnd('\\', '/') + Path.DirectorySeparatorChar;
        var (valid, _, collection) = penCollection.Invoke(0);
        if (!valid) return result;

        var dirs = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var trees = penPaths.Invoke(0);
        foreach (var tree in trees)
        {
            if (tree == null) continue;
            foreach (var actual in tree.Keys)
            {
                string full;
                try { full = Path.GetFullPath(actual); }
                catch { continue; }
                if (!full.StartsWith(root, StringComparison.OrdinalIgnoreCase)) continue;
                var rest = full[root.Length..];
                var cut = rest.IndexOfAny(new[] { '\\', '/' });
                if (cut > 0) dirs.Add(rest[..cut]);
            }
        }

        var names = penModList.Invoke();

        // Add-ons: an enabled mod that changes the same files as a mod in use and sits above it (like The Body SE-X
        // over The Body SE) is saved too, even if its parts aren't showing right now (e.g. under clothes).
        try
        {
            var used = new List<(int Priority, HashSet<string> Paths)>();
            foreach (var dir in dirs)
            {
                var (uec, ust) = penSettings.Invoke(collection.Id, dir, string.Empty, false, true, 0);
                if (uec == PenumbraApiEc.Success && ust is { } u && u.Item1) used.Add((u.Item2, PathsOf(modDir, dir)));
            }
            foreach (var dir in names.Keys)
            {
                if (dirs.Contains(dir) || NeverSave(dir)) continue;
                var paths = PathsOf(modDir, dir);
                if (paths.Count == 0 || !used.Any(x => x.Paths.Overlaps(paths))) continue;
                var (aec, ast) = penSettings.Invoke(collection.Id, dir, string.Empty, false, true, 0);
                if (aec != PenumbraApiEc.Success || ast is not { } a || !a.Item1) continue;
                if (used.Any(x => x.Paths.Overlaps(paths) && a.Item2 > x.Priority))
                {
                    dirs.Add(dir);
                    Plugin.Log.Information($"Looks: saving add-on mod {dir} with the look");
                }
            }
        }
        catch (Exception e) { Plugin.Log.Debug(e, "Looks: could not check add-on mods"); }

        foreach (var dir in dirs)
        {
            if (NeverSave(dir)) continue;
            var (ec, settings) = penSettings.Invoke(collection.Id, dir, string.Empty, false, false, PenumbraKey);
            if (ec != PenumbraApiEc.Success || settings is not { } st || !st.Item1) continue;
            // The mod's own priority, without the boost a worn look put on it (the boost record is lost on reload,
            // and saving the boosted number would make it climb every time).
            var (ec0, own) = penSettings.Invoke(collection.Id, dir, string.Empty, false, true, 0);
            var ownPriority = ec0 == PenumbraApiEc.Success && own is { } o ? o.Item2 : st.Item2 - (appliedBoost.TryGetValue(dir, out var b0) ? b0 : 0);
            result.Add(new LookMod
            {
                Dir = dir,
                Name = names.TryGetValue(dir, out var n) ? n : dir,
                Enabled = st.Item1,
                Priority = ownPriority,
                Options = st.Item3.ToDictionary(kv => kv.Key, kv => kv.Value.ToList()),
            });
        }
        return result.OrderBy(m => m.Name, StringComparer.OrdinalIgnoreCase).ToList();
    }

    private bool NeverSave(string dir) =>
        config.LooksNeverSave.Any(n => string.Equals(n.Trim(), dir, StringComparison.OrdinalIgnoreCase));

    // ---- which game files each mod changes (read from the mod's own json, read only, cached) ----

    private static readonly Dictionary<string, (DateTime Stamp, HashSet<string> Paths, long CheckedAt)> modPaths = new(StringComparer.OrdinalIgnoreCase);
    private static System.Threading.Tasks.Task? warming;

    /// <summary>True once the background read of mod file lists has finished (or never started).</summary>
    public static bool ModPathsReady => warming is null or { IsCompleted: true };

    /// <summary>
    /// Wearing a look checks every mod you have for overlapping files. Doing that from disk in the click made
    /// the game stutter (~120 ms), so the file lists are read ahead on a background thread and kept in memory.
    /// </summary>
    public void WarmModPaths()
    {
        if (warming is { IsCompleted: false } || !HasPenumbra) return;
        try
        {
            var root = penModDir.Invoke();
            if (string.IsNullOrEmpty(root)) return;
            var dirs = penModList.Invoke().Keys.ToList(); // IPC here, on the framework thread
            warming = System.Threading.Tasks.Task.Run(() =>
            {
                foreach (var d in dirs) PathsOf(root, d, maxAgeMs: 0);
            });
        }
        catch (Exception e) { Plugin.Log.Debug(e, "Looks: could not read mod file lists ahead"); }
    }

    private HashSet<string> PathsOf(string root, string dir) => PathsOf(root, dir, maxAgeMs: 10 * 60 * 1000);

    /// <summary>The game files a mod changes. Cached; the disk is only checked again once the entry is older than maxAgeMs.</summary>
    private static HashSet<string> PathsOf(string root, string dir, long maxAgeMs)
    {
        var now = Environment.TickCount64;
        lock (modPaths)
            if (modPaths.TryGetValue(dir, out var c0) && now - c0.CheckedAt < maxAgeMs) return c0.Paths;
        var full = Path.Combine(root, dir);
        var meta = Path.Combine(full, "meta.json");
        var stamp = System.IO.File.Exists(meta) ? System.IO.File.GetLastWriteTimeUtc(meta) : DateTime.MinValue;
        lock (modPaths)
            if (modPaths.TryGetValue(dir, out var c) && c.Stamp == stamp)
            {
                modPaths[dir] = (stamp, c.Paths, now);
                return c.Paths;
            }
        var set = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        void AddOptions(JToken? groups)
        {
            if (groups is not JArray arr) return;
            foreach (var g in arr)
                if (g["Options"] is JArray opts)
                    foreach (var o in opts)
                        if (o["Files"] is JObject f) foreach (var p in f.Properties()) set.Add(p.Name);
        }
        try
        {
            foreach (var f in Directory.EnumerateFiles(full, "*.json"))
            {
                var name = Path.GetFileName(f);
                if (!name.StartsWith("default_mod", StringComparison.OrdinalIgnoreCase) && !name.StartsWith("group_", StringComparison.OrdinalIgnoreCase)
                    && !name.Equals("meta.json", StringComparison.OrdinalIgnoreCase)) continue;
                var j = JObject.Parse(System.IO.File.ReadAllText(f));
                if (j["Files"] is JObject files) foreach (var p in files.Properties()) set.Add(p.Name);
                AddOptions(j["Options"] is JArray ? new JArray(j) : null);
                AddOptions(j["Groups"]);
            }
        }
        catch (Exception e) { Plugin.Log.Debug(e, $"Looks: could not read the files of mod {dir}"); }
        lock (modPaths) modPaths[dir] = (stamp, set, now);
        return set;
    }

    /// <summary>
    /// For each mod in a look: the highest priority it may be lifted to without passing an enabled mod (not in the
    /// look) that changes the same files and sat above it in your collection.
    /// </summary>
    private Dictionary<string, int> PriorityCaps(Look look)
    {
        var caps = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);
        try
        {
            var modDir = penModDir.Invoke();
            if (string.IsNullOrEmpty(modDir)) return caps;
            var (valid, _, collection) = penCollection.Invoke(0);
            if (!valid) return caps;
            var inLook = look.Mods.Select(m => m.Dir).ToHashSet(StringComparer.OrdinalIgnoreCase);
            var mine = look.Mods.Where(m => !NeverSave(m.Dir)).Select(m => (m, PathsOf(modDir, m.Dir))).Where(x => x.Item2.Count > 0).ToList();
            if (mine.Count == 0) return caps;
            foreach (var dir in penModList.Invoke().Keys)
            {
                if (inLook.Contains(dir)) continue;
                List<(LookMod, HashSet<string>)>? hits = null;
                var paths = PathsOf(modDir, dir);
                if (paths.Count == 0) continue;
                foreach (var x in mine)
                    if (x.Item2.Overlaps(paths)) (hits ??= new()).Add(x);
                if (hits == null) continue;
                var (ec, st) = penSettings.Invoke(collection.Id, dir, string.Empty, false, true, 0);
                if (ec != PenumbraApiEc.Success || st is not { } s || !s.Item1) continue;
                foreach (var (m, _) in hits)
                    if (s.Item2 > m.Priority)
                        caps[m.Dir] = Math.Min(caps.TryGetValue(m.Dir, out var c) ? c : int.MaxValue, s.Item2 - 1);
            }
        }
        catch (Exception e) { Plugin.Log.Debug(e, "Looks: could not work out mod order"); }
        return caps;
    }

    private string? moodlesGet;
    private string? moodlesSet;

    private unsafe nint PlayerAddress() => Plugin.ObjectTable.LocalPlayer?.Address ?? 0;

    private string? ReadMoodles()
    {
        var addr = PlayerAddress();
        if (addr == 0) return null;
        foreach (var label in new[] { "Moodles.GetStatusManagerByPtrV2", "Moodles.GetStatusManagerByPtr" })
        {
            try
            {
                var s = Plugin.PluginInterface.GetIpcSubscriber<nint, string>(label).InvokeFunc(addr);
                moodlesGet = label;
                moodlesSet = label.Replace("Get", "Set");
                return s;
            }
            catch (Exception e)
            {
                Plugin.Log.Debug(e, $"Looks: {label} not available");
            }
        }
        LastProblem = "Moodles did not answer.";
        return null;
    }

    public string? CurrentMoodles() => HasMoodles ? ReadMoodles() : null;

    /// <summary>Whether Glamourer shows your weapon while sheathed right now, or null if unknown.</summary>
    public bool? WeaponShown() => CurrentGlamourer()?["Equipment"]?["Weapon"]?["Show"]?.Value<bool>();

    /// <summary>Turns Glamourer's "show weapon while sheathed" on or off, keeping the rest of your look as it is.</summary>
    public void SetWeaponShown(bool show)
    {
        var state = CurrentGlamourer();
        if (state == null) return;
        // Only the weapon switch: everything else "don't apply", so your gear keeps following gearsets and automation.
        foreach (var sec in state.Properties().Select(p => p.Value).OfType<JObject>())
            foreach (var entry in sec.Properties().Select(p => p.Value).OfType<JObject>())
                if (entry.ContainsKey("Apply")) entry["Apply"] = false;
        ApplyGlamourer(WithWeaponToggle(state, show));
    }

    public JObject? CurrentGlamourer() => HasGlamourer ? Try("Glamourer", () => glamGet.Invoke(0, 0).Item2) : null;

    // ---------- Putting a look on ----------

    /// <summary>Puts on the parts of a look that are switched on. Everything is temporary: "Game look" takes it off.</summary>
    public void Apply(Look look, bool glamourer = true, bool emote = true, bool restoreOnly = false)
    {
        LastProblem = string.Empty;

        if (look.UseMods && look.Mods.Count > 0 && HasPenumbra)
        {
            TryDo("Penumbra", () =>
            {
                var caps = PriorityCaps(look);
                foreach (var m in look.Mods)
                {
                    if (NeverSave(m.Dir)) continue;
                    var opts = m.Options.ToDictionary(kv => kv.Key, kv => (IReadOnlyList<string>)kv.Value);
                    // Lift the look's mods by the boost from Settings (keeping their order), so they beat
                    // ordinary mods but not ones you set higher on purpose. Never past a mod that changes the
                    // same files and was above it before: that order is how mods like body add-ons are meant to stack.
                    var target = m.Priority + Boost;
                    if (caps.TryGetValue(m.Dir, out var cap) && cap < target)
                    {
                        Plugin.Log.Information($"Looks: \"{m.Name}\" kept below a mod it builds under (priority {cap} instead of {target})");
                        target = cap;
                    }
                    penSetTemp.Invoke(0, m.Dir, false, m.Enabled, target, opts, Source, PenumbraKey, m.Name);
                    appliedBoost[m.Dir] = target - m.Priority;
                }
                penRedraw.Invoke(0, RedrawType.Redraw);
            });
        }

        if (glamourer && look.UseGlamourer && look.Glamourer != null && HasGlamourer)
            TryDo("Glamourer", () => ApplyGlamourer(WithWeaponToggle(JObject.Parse(look.Glamourer), look.ShowWeapon)));

        // restoreOnly (plugin load): Customize+ switches and the camera are still as they were, leave them.
        if (!restoreOnly && look.UseCustomizePlus && look.CustomizePlus != null && HasCustomizePlus)
            TryDo("Customize+", () => ApplyCustomizePlus(look));
        if (!restoreOnly && look.CameraPreset != null)
            TryDo("Camera", () => PocketPhone.Apps.CameraApp.ApplyPresetById(look.CameraPreset, false));

        if (look.UseHeels && look.Heels != null && HasHeels)
            TryDo("Simple Heels", () => Plugin.PluginInterface.GetIpcSubscriber<int, string, object>("SimpleHeels.RegisterPlayer").InvokeAction(0, look.Heels));
        else ReleaseHeels();

        if (look.UseHonorific && look.Honorific != null && HasHonorific)
            TryDo("Honorific", () => Plugin.PluginInterface.GetIpcSubscriber<int, string, object>("Honorific.SetCharacterTitle").InvokeAction(0, look.Honorific));

        if (look.UseMoodles && look.Moodles != null && HasMoodles)
            SetMoodles(look.Moodles);

        if (emote && look.UseEmote && EmoteCommands.IsValid(look.Emote))
            TryDo("Emote", () => GameChat.Command(look.Emote.Trim()));
    }

    // Customize+: a look switches your saved profiles (turns its own on, the one you had off) instead of
    // laying a temporary profile on top, so Customize+'s own window keeps working while you wear it.
    /// <summary>Set by LooksApp so the switched profiles are remembered on disk.</summary>
    public LooksFile? File { get; set; }

    private Guid? cplusEnabledByUs { get => File?.CPlusEnabledByUs; set { if (File != null) { File.CPlusEnabledByUs = value; File.Save(); } } }
    private Guid? cplusDisabledByUs { get => File?.CPlusDisabledByUs; set { if (File != null) { File.CPlusDisabledByUs = value; File.Save(); } } }

    private static int CPlusToggle(string what, Guid id) => CPlusTemp.Toggle(id, what == "Enable");

    private static Guid? CPlusActive() =>
        Plugin.PluginInterface.GetIpcSubscriber<ushort, (int, Guid?)>("CustomizePlus.Profile.GetActiveProfileIdOnCharacter").InvokeFunc(0).Item2;

    private static bool IsSavedProfile(Guid id)
    {
        try
        {
            return Plugin.PluginInterface
                .GetIpcSubscriber<IList<(Guid, string, string, List<(string, ushort, byte, ushort)>, int, bool)>>("CustomizePlus.Profile.GetList")
                .InvokeFunc().Any(p => p.Item1 == id);
        }
        catch { return false; }
    }

    private static bool CPlusExists(Guid id) =>
        Plugin.PluginInterface.GetIpcSubscriber<Guid, (int, string?)>("CustomizePlus.Profile.GetByUniqueId").InvokeFunc(id).Item2 != null;

    private void ApplyCustomizePlus(Look look)
    {
        if (look.CustomizePlusId is { } id && CPlusExists(id))
        {
            ReleaseBodyProfile();
            // Undo an earlier look's switch first, so switches never pile up.
            UndoProfileSwitch();
            var active = CPlusActive();
            if (active == id) return;
            if (active is { } other && IsSavedProfile(other) && CPlusToggle("Disable", other) == 0) cplusDisabledByUs = other;
            if (CPlusToggle("Enable", id) == 0) cplusEnabledByUs = id;
            return;
        }
        // The saved profile is gone. Never lay a temporary body over your profiles for it.
        LastProblem = $"The Customize+ profile saved with \"{look.Name}\" no longer exists, so your body was left as it is.";
    }

    private void UndoCustomizePlus()
    {
        ReleaseBodyProfile();
        UndoProfileSwitch();
    }

    private void UndoProfileSwitch()
    {
        if (cplusEnabledByUs is { } on) CPlusToggle("Disable", on);
        if (cplusDisabledByUs is { } off) CPlusToggle("Enable", off);
        cplusEnabledByUs = null;
        cplusDisabledByUs = null;
    }

    /// <summary>Removes a temporary Customize+ profile on you (from a look, or an older PocketPhone), so your normal profiles show again.</summary>
    public void ReleaseBodyProfile()
    {
        CPlusTemp.Clear();
    }

    /// <summary>
    /// Looks save Glamourer's whole state, which includes the "show weapon while sheathed" switch as it was when you
    /// saved. Wearing a look leaves that switch alone unless the look says Show or Hide (the weapon itself always applies).
    /// </summary>
    public static JObject WithWeaponToggle(JObject state, bool? show)
    {
        if (state["Equipment"] is not JObject eq) return state;
        if (show == null)
        {
            if (eq["Weapon"] is JObject w) w["Apply"] = false;
        }
        else eq["Weapon"] = new JObject { ["Show"] = show.Value, ["Apply"] = true };
        return state;
    }

    public void ApplyGlamourer(JObject state) =>
        TryDo("Glamourer", () => glamApply.Invoke(state, 0, 0, GlamFlags));

    public void SetMoodles(string data)
    {
        var addr = PlayerAddress();
        if (addr == 0) return;
        if (moodlesSet == null) ReadMoodles();
        if (moodlesSet == null) return;
        TryDo("Moodles", () => Plugin.PluginInterface.GetIpcSubscriber<nint, string, object>(moodlesSet).InvokeAction(addr, data));
    }

    /// <summary>Removes the phone's temporary Penumbra mod settings (only ours, by key) and redraws you.</summary>
    // ---------- Edit mode: the look's mods stay on, but unlocked so Penumbra's own window can change them ----------

    private readonly List<(string Dir, string Name)> unlocked = new();

    /// <summary>
    /// Swaps the look's locked temporary mod settings for the same settings without a lock (Penumbra key 0), so you
    /// can change options or switch mods in Penumbra's window while wearing the look. Same values, so nothing jumps.
    /// </summary>
    public void UnlockMods(Look look)
    {
        if (!HasPenumbra || !look.UseMods) return;
        TryDo("Penumbra", () =>
        {
            var boosts = new Dictionary<string, int>(appliedBoost, StringComparer.OrdinalIgnoreCase);
            penClearTemp.Invoke(0, PenumbraKey);
            appliedBoost.Clear();
            unlocked.Clear();
            foreach (var m in look.Mods)
            {
                if (NeverSave(m.Dir)) continue;
                var opts = m.Options.ToDictionary(kv => kv.Key, kv => (IReadOnlyList<string>)kv.Value);
                var prio = m.Priority + (boosts.TryGetValue(m.Dir, out var b) ? b : Boost);
                var ec = penSetTemp.Invoke(0, m.Dir, false, m.Enabled, prio, opts, Source, 0, m.Name);
                if (ec == PenumbraApiEc.Success || ec == PenumbraApiEc.NothingChanged) unlocked.Add((m.Dir, m.Name));
                appliedBoost[m.Dir] = prio - m.Priority;
            }
            Plugin.Log.Information($"Looks: edit mode, {unlocked.Count} mod(s) unlocked for Penumbra's window");
        });
    }

    /// <summary>Removes the unlocked settings edit mode put on (the caller then wears a look, which locks again).</summary>
    public void DropUnlocked()
    {
        if (unlocked.Count == 0 || !HasPenumbra) return;
        TryDo("Penumbra", () =>
        {
            foreach (var (dir, name) in unlocked) penRemoveOne.Invoke(0, dir, 0, name);
            Plugin.Log.Information($"Looks: edit mode ended, removed {unlocked.Count} unlocked mod setting(s)");
        });
        unlocked.Clear();
    }

    public void ClearPenumbra()
    {
        if (!HasPenumbra) return;
        TryDo("Penumbra", () =>
        {
            var ec = penClearTemp.Invoke(0, PenumbraKey);
            appliedBoost.Clear();
            Plugin.Log.Information($"Looks: cleared the phone's temporary mod settings ({ec})");
            if (ec == PenumbraApiEc.Success) penRedraw.Invoke(0, RedrawType.Redraw);
        });
    }

    /// <summary>Takes off everything PocketPhone put on except Glamourer and Moodles.</summary>
    public void ClearOurs()
    {
        if (HasPenumbra)
            TryDo("Penumbra", () =>
            {
                penClearTemp.Invoke(0, PenumbraKey);
                appliedBoost.Clear();
                penRedraw.Invoke(0, RedrawType.Redraw);
            });
        if (HasCustomizePlus)
            TryDo("Customize+", UndoCustomizePlus);
        if (HasHeels)
            TryDo("Simple Heels", () => Plugin.PluginInterface.GetIpcSubscriber<int, object>("SimpleHeels.UnregisterPlayer").InvokeAction(0));
        if (HasHonorific)
            TryDo("Honorific", () => Plugin.PluginInterface.GetIpcSubscriber<int, object>("Honorific.ClearCharacterTitle").InvokeAction(0));
    }

    /// <summary>Back to the game's own look: our parts off, Glamourer reverted.</summary>
    public void GameLook()
    {
        LastProblem = string.Empty;
        ClearOurs();
        if (HasGlamourer)
            TryDo("Glamourer", () => glamRevert.Invoke(0, 0, GlamFlags));
    }
}

/// <summary>The emote commands the game knows, so a look can only ever run a real emote.</summary>
public static class EmoteCommands
{
    private static HashSet<string>? all;

    public static bool IsValid(string text)
    {
        var t = text.Trim();
        if (t.Length < 2 || !t.StartsWith('/') || t.Contains('\n')) return false;
        var cmd = t.Split(' ', 2)[0];
        // Allow an optional "motion" word only (e.g. "/dance motion").
        var rest = t.Length > cmd.Length ? t[cmd.Length..].Trim() : string.Empty;
        if (rest.Length > 0 && !rest.Equals("motion", StringComparison.OrdinalIgnoreCase)) return false;
        all ??= Load();
        return all.Contains(cmd);
    }

    private static HashSet<string> Load()
    {
        var set = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        try
        {
            foreach (var e in Plugin.DataManager.GetExcelSheet<Lumina.Excel.Sheets.Emote>())
            {
                if (e.TextCommand.ValueNullable is not { } tc) continue;
                foreach (var s in new[] { tc.Command.ExtractText(), tc.ShortCommand.ExtractText(), tc.Alias.ExtractText(), tc.ShortAlias.ExtractText() })
                    if (s.StartsWith('/')) set.Add(s);
            }
        }
        catch (Exception e)
        {
            Plugin.Log.Debug(e, "Looks: could not read emote commands");
        }
        return set;
    }
}
