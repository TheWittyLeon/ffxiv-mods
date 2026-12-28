using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using Newtonsoft.Json.Linq;

namespace ModTestBench;

public sealed class ModOption
{
    public string Name { get; init; } = string.Empty;
    public HashSet<string> Files { get; } = new(StringComparer.OrdinalIgnoreCase);
}

public sealed class ModGroup
{
    public string Name { get; init; } = string.Empty;
    /// <summary>Penumbra group type: Single, Multi, Imc or Combining.</summary>
    public string Type { get; init; } = "Single";
    public bool PickOne => Type.Equals("Single", StringComparison.OrdinalIgnoreCase);
    public ulong Default { get; init; }
    public List<ModOption> Options { get; } = new();
    /// <summary>Files of a combining group (they depend on the mix of options, so all of them count).</summary>
    public HashSet<string> ComboFiles { get; } = new(StringComparer.OrdinalIgnoreCase);

    /// <summary>The options switched on by default, by name.</summary>
    public HashSet<string> DefaultChoice()
    {
        var set = new HashSet<string>();
        if (Options.Count == 0) return set;
        if (PickOne)
        {
            var i = (int)Math.Min(Default, (ulong)(Options.Count - 1));
            set.Add(Options[i].Name);
        }
        else
        {
            for (var i = 0; i < Options.Count && i < 64; i++)
                if ((Default & (1UL << i)) != 0) set.Add(Options[i].Name);
        }
        return set;
    }
}

/// <summary>What a mod folder holds, read from its own json files (read only).</summary>
public sealed class ModInfo
{
    public string Dir { get; init; } = string.Empty;
    public List<ModGroup> Groups { get; } = new();
    public HashSet<string> BaseFiles { get; } = new(StringComparer.OrdinalIgnoreCase);
    public HashSet<string> AllFiles { get; } = new(StringComparer.OrdinalIgnoreCase);

    /// <summary>Game files changed with the given options (group name to chosen option names).</summary>
    public HashSet<string> FilesFor(IReadOnlyDictionary<string, List<string>>? choice)
    {
        var set = new HashSet<string>(BaseFiles, StringComparer.OrdinalIgnoreCase);
        foreach (var g in Groups)
        {
            HashSet<string> picked;
            if (choice != null && choice.TryGetValue(g.Name, out var c)) picked = c.ToHashSet();
            else picked = g.DefaultChoice();
            if (picked.Count == 0) continue;
            foreach (var o in g.Options)
                if (picked.Contains(o.Name)) set.UnionWith(o.Files);
            set.UnionWith(g.ComboFiles);
        }
        return set;
    }
}

/// <summary>
/// Reads mod folders (only reads, never writes) and works out which equipment a set of game files belongs to.
/// Everything here is safe to call from a background task.
/// </summary>
public static class ModFiles
{
    private static readonly Dictionary<string, (DateTime Stamp, long CheckedAt, ModInfo Info)> cache = new(StringComparer.OrdinalIgnoreCase);

    /// <summary>Reads one mod. Cached: the disk is looked at again after maxAgeMs, and re-parsed only if a json changed.</summary>
    public static ModInfo Read(string root, string dir, long maxAgeMs = 5 * 60 * 1000)
    {
        var now = Environment.TickCount64;
        lock (cache)
            if (cache.TryGetValue(dir, out var c0) && now - c0.CheckedAt < maxAgeMs) return c0.Info;

        var full = Path.Combine(root, dir);
        var jsons = new List<string>();
        var stamp = DateTime.MinValue;
        try
        {
            foreach (var f in Directory.EnumerateFiles(full, "*.json"))
            {
                var name = Path.GetFileName(f);
                if (!name.EndsWith(".json", StringComparison.OrdinalIgnoreCase)) continue;
                if (!name.StartsWith("default_mod", StringComparison.OrdinalIgnoreCase)
                    && !name.StartsWith("group_", StringComparison.OrdinalIgnoreCase)) continue;
                jsons.Add(f);
                var t = File.GetLastWriteTimeUtc(f);
                if (t > stamp) stamp = t;
            }
        }
        catch (Exception e) { Plugin.Log.Debug(e, $"ModTestBench: could not list the files of mod {dir}"); }

        lock (cache)
            if (cache.TryGetValue(dir, out var c) && c.Stamp == stamp)
            {
                cache[dir] = (stamp, now, c.Info);
                return c.Info;
            }

        var info = new ModInfo { Dir = dir };
        foreach (var f in jsons.OrderBy(Path.GetFileName, StringComparer.OrdinalIgnoreCase))
        {
            try
            {
                var j = JObject.Parse(File.ReadAllText(f));
                if (Path.GetFileName(f).StartsWith("default_mod", StringComparison.OrdinalIgnoreCase))
                {
                    AddFiles(j, info.BaseFiles);
                    continue;
                }
                var g = new ModGroup
                {
                    Name = j["Name"]?.ToString() ?? Path.GetFileNameWithoutExtension(f),
                    Type = j["Type"]?.ToString() ?? "Single",
                    Default = ReadDefault(j["DefaultSettings"]),
                };
                if (j["Options"] is JArray opts)
                    foreach (var o in opts.OfType<JObject>())
                    {
                        var opt = new ModOption { Name = o["Name"]?.ToString() ?? "?" };
                        AddFiles(o, opt.Files);
                        g.Options.Add(opt);
                    }
                if (j["Containers"] is JArray containers)
                    foreach (var ct in containers.OfType<JObject>())
                        AddFiles(ct, g.ComboFiles);
                info.Groups.Add(g);
            }
            catch (Exception e) { Plugin.Log.Debug(e, $"ModTestBench: could not read {f}"); }
        }

        info.AllFiles.UnionWith(info.BaseFiles);
        foreach (var g in info.Groups)
        {
            info.AllFiles.UnionWith(g.ComboFiles);
            foreach (var o in g.Options) info.AllFiles.UnionWith(o.Files);
        }

        lock (cache) cache[dir] = (stamp, now, info);
        return info;
    }

    private static ulong ReadDefault(JToken? t)
    {
        try { return t == null ? 0 : t.Value<ulong>(); }
        catch { return 0; }
    }

    private static void AddFiles(JObject o, HashSet<string> into)
    {
        if (o["Files"] is JObject files) foreach (var p in files.Properties()) into.Add(Norm(p.Name));
        if (o["FileSwaps"] is JObject swaps) foreach (var p in swaps.Properties()) into.Add(Norm(p.Name));
    }

    private static string Norm(string gamePath) => gamePath.Replace('\\', '/').ToLowerInvariant();

    // ---------- Which gear a set of game files changes ----------

    private static readonly Regex GearRx = new(@"[ea](\d{4})_(met|top|glv|dwn|sho|ear|nek|wrs|rir|ril)", RegexOptions.Compiled);
    private static readonly Regex GearDirRx = new(@"^chara/(equipment|accessory)/([ea])(\d{4})/", RegexOptions.Compiled);
    private static readonly Regex WeaponRx = new(@"^chara/weapon/w(\d{4})/obj/body/b(\d{4})/", RegexOptions.Compiled);

    private static readonly Dictionary<string, string> SlotNames = new()
    {
        ["met"] = "Head", ["top"] = "Body", ["glv"] = "Hands", ["dwn"] = "Legs", ["sho"] = "Feet",
        ["ear"] = "Ears", ["nek"] = "Neck", ["wrs"] = "Wrists", ["rir"] = "Right ring", ["ril"] = "Left ring",
    };

    private static volatile Dictionary<string, List<string>>? itemIndex;
    private static System.Threading.Tasks.Task? indexTask;

    /// <summary>Builds the item lookup (slot + model to item names) on a background task, once.</summary>
    public static void WarmItemIndex()
    {
        if (itemIndex != null || indexTask != null) return;
        indexTask = System.Threading.Tasks.Task.Run(BuildIndex);
    }

    private static void BuildIndex()
    {
        var idx = new Dictionary<string, List<string>>();
        void Add(string key, string name)
        {
            if (!idx.TryGetValue(key, out var l)) idx[key] = l = new List<string>();
            if (!l.Contains(name)) l.Add(name);
        }
        try
        {
            foreach (var item in Plugin.DataManager.GetExcelSheet<Lumina.Excel.Sheets.Item>())
            {
                if (item.ModelMain == 0) continue;
                var name = item.Name.ExtractText();
                if (string.IsNullOrWhiteSpace(name)) continue;
                if (item.EquipSlotCategory.ValueNullable is not { } cat) continue;
                var set = (ushort)(item.ModelMain & 0xFFFF);
                if (cat.MainHand == 1 || cat.OffHand == 1)
                {
                    var body = (ushort)((item.ModelMain >> 16) & 0xFFFF);
                    Add($"w{set:D4}b{body:D4}", name);
                    continue;
                }
                if (cat.Head == 1) Add($"met{set}", name);
                if (cat.Body == 1) Add($"top{set}", name);
                if (cat.Gloves == 1) Add($"glv{set}", name);
                if (cat.Legs == 1) Add($"dwn{set}", name);
                if (cat.Feet == 1) Add($"sho{set}", name);
                if (cat.Ears == 1) Add($"ear{set}", name);
                if (cat.Neck == 1) Add($"nek{set}", name);
                if (cat.Wrists == 1) Add($"wrs{set}", name);
                if (cat.FingerR == 1 || cat.FingerL == 1) { Add($"rir{set}", name); Add($"ril{set}", name); }
            }
            itemIndex = idx;
        }
        catch (Exception e)
        {
            Plugin.Log.Debug(e, "ModTestBench: could not build the item list");
            itemIndex = new Dictionary<string, List<string>>();
        }
    }

    /// <summary>Plain lines saying what the files change, e.g. "Body: Smallclothes Body (+3 more)". Cheap, call it any time.</summary>
    public static List<string> Describe(IEnumerable<string> files)
    {
        var gear = new SortedDictionary<string, SortedSet<int>>(); // slot name -> model ids
        var weapons = new SortedSet<string>();
        var other = new SortedSet<string>();
        foreach (var p in files)
        {
            var m = GearRx.Match(p);
            if (m.Success && (p.StartsWith("chara/equipment/") || p.StartsWith("chara/accessory/")))
            {
                var key = m.Groups[2].Value;
                if (!gear.TryGetValue(key, out var ids)) gear[key] = ids = new SortedSet<int>();
                ids.Add(int.Parse(m.Groups[1].Value));
                continue;
            }
            var w = WeaponRx.Match(p);
            if (w.Success) { weapons.Add($"w{w.Groups[1].Value}b{w.Groups[2].Value}"); continue; }
            if (GearDirRx.IsMatch(p)) { other.Add("Gear files (no slot in the name)"); continue; }
            other.Add(Category(p));
        }

        var idx = itemIndex;
        var lines = new List<string>();
        foreach (var suffix in new[] { "met", "top", "glv", "dwn", "sho", "ear", "nek", "wrs", "rir", "ril" })
        {
            if (!gear.TryGetValue(suffix, out var ids)) continue;
            var names = new List<string>();
            foreach (var id in ids)
            {
                if (idx != null && idx.TryGetValue($"{suffix}{id}", out var l) && l.Count > 0)
                    names.Add(l.Count == 1 ? l[0] : $"{l[0]} (+{l.Count - 1} more)");
                else names.Add($"model {(suffix is "ear" or "nek" or "wrs" or "rir" or "ril" ? "a" : "e")}{id:D4}");
            }
            lines.Add($"{SlotNames[suffix]}: {string.Join(", ", names.Take(4))}{(names.Count > 4 ? $" and {names.Count - 4} more" : "")}");
        }
        foreach (var wk in weapons.Take(4))
        {
            if (idx != null && idx.TryGetValue(wk, out var l) && l.Count > 0)
                lines.Add($"Weapon: {l[0]}{(l.Count > 1 ? $" (+{l.Count - 1} more)" : "")}");
            else lines.Add($"Weapon: model {wk}");
        }
        if (weapons.Count > 4) lines.Add($"Weapons: {weapons.Count - 4} more");
        if (other.Count > 0) lines.Add("Also: " + string.Join(", ", other));
        return lines;
    }

    private static string Category(string p)
    {
        if (p.StartsWith("chara/human/"))
        {
            if (p.Contains("/obj/hair/")) return "hair";
            if (p.Contains("/obj/face/")) return "face";
            if (p.Contains("/obj/tail/")) return "tail";
            if (p.Contains("/obj/zear/")) return "ears";
            if (p.Contains("/obj/body/")) return "body / skin";
            if (p.Contains("/skeleton/")) return "skeleton";
            if (p.Contains("/animation/")) return "animations";
            return "character files";
        }
        if (p.EndsWith(".pap") || p.EndsWith(".tmb")) return "animations";
        if (p.StartsWith("vfx/") || p.EndsWith(".avfx")) return "effects";
        if (p.StartsWith("sound/") || p.EndsWith(".scd")) return "sounds";
        if (p.StartsWith("ui/")) return "interface";
        if (p.StartsWith("chara/monster/") || p.StartsWith("chara/demihuman/")) return "monsters / mounts";
        if (p.StartsWith("bg/")) return "world";
        if (p.StartsWith("shader/")) return "shaders";
        return "other files";
    }
}
