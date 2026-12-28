using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Text.Json;
using System.Text.Json.Serialization;
using Lumina.Excel.Sheets;

namespace DropBuddy.Data;

/// <summary>One place a mob was seen. Map coordinates are the in-game map numbers (e.g. 21.4, 18.0).</summary>
public sealed class SpawnPoint
{
    public uint Territory { get; init; }
    public uint Map { get; init; }
    public float MapX { get; init; }
    public float MapY { get; init; }
    public bool Fate { get; init; }
    /// <summary>Exact world position, only for spawns we recorded ourselves.</summary>
    public Vector3? World { get; init; }
    public bool Learned { get; init; }
}

public sealed class MobInfo
{
    public uint NameId { get; init; }
    public string Name { get; set; } = string.Empty;
    public string Level { get; set; } = string.Empty;
    public List<uint> PlaceNames { get; } = new();
    public List<SpawnPoint> Spawns { get; } = new();
    public HashSet<uint> Drops { get; } = new();
}

public sealed class ItemEntry
{
    public uint Id { get; init; }
    public string Name { get; init; } = string.Empty;
    public uint Icon { get; init; }
}

/// <summary>Learned data saved in the plugin config folder.</summary>
public sealed class LearnedData
{
    [JsonPropertyName("drops")] public Dictionary<uint, HashSet<uint>> Drops { get; set; } = new();
    [JsonPropertyName("spawns")] public Dictionary<uint, List<LearnedSpawn>> Spawns { get; set; } = new();
}

public sealed class LearnedSpawn
{
    public uint T { get; set; }
    public uint M { get; set; }
    public float X { get; set; }
    public float Y { get; set; }
    public float Z { get; set; }
}

public sealed class DropDatabase
{
    private sealed class RawFile
    {
        [JsonPropertyName("mobs")] public Dictionary<string, RawMob> Mobs { get; set; } = new();
        [JsonPropertyName("items")] public Dictionary<string, List<uint>> Items { get; set; } = new();
    }

    private sealed class RawMob
    {
        [JsonPropertyName("l")] public string L { get; set; } = string.Empty;
        [JsonPropertyName("z")] public List<uint> Z { get; set; } = new();
        [JsonPropertyName("p")] public List<List<float>> P { get; set; } = new();
    }

    public Dictionary<uint, MobInfo> Mobs { get; } = new();
    public Dictionary<uint, HashSet<uint>> ItemToMobs { get; } = new();
    public List<ItemEntry> SearchableItems { get; private set; } = new();
    public string LoadError { get; private set; } = string.Empty;

    private readonly string learnedPath;
    private LearnedData learned = new();
    private DateTime lastLearnedSave = DateTime.MinValue;
    private bool learnedDirty;

    public DropDatabase(string bundledPath, string learnedPath)
    {
        this.learnedPath = learnedPath;
        try
        {
            LoadBundled(bundledPath);
        }
        catch (Exception e)
        {
            LoadError = $"Could not read {bundledPath}: {e.Message}";
            Plugin.Log.Error(e, "DropBuddy: failed to load drop data");
        }

        try
        {
            if (File.Exists(learnedPath))
                learned = JsonSerializer.Deserialize<LearnedData>(File.ReadAllText(learnedPath)) ?? new LearnedData();
        }
        catch (Exception e)
        {
            Plugin.Log.Warning(e, "DropBuddy: learned.json unreadable, starting fresh");
        }

        ApplyLearned();
        ResolveNames();
    }

    private void LoadBundled(string path)
    {
        var raw = JsonSerializer.Deserialize<RawFile>(File.ReadAllText(path)) ?? new RawFile();
        var maps = Plugin.DataManager.GetExcelSheet<Map>();
        foreach (var (key, rm) in raw.Mobs)
        {
            if (!uint.TryParse(key, out var id)) continue;
            var mob = GetOrAddMob(id);
            mob.Level = rm.L;
            mob.PlaceNames.AddRange(rm.Z);
            foreach (var p in rm.P)
            {
                if (p.Count < 3) continue;
                var mapId = (uint)p[0];
                uint terr = 0;
                if (maps.TryGetRow(mapId, out var map)) terr = map.TerritoryType.RowId;
                mob.Spawns.Add(new SpawnPoint
                {
                    Map = mapId,
                    Territory = terr,
                    MapX = p[1],
                    MapY = p[2],
                    Fate = p.Count > 3 && p[3] > 0,
                });
            }
        }

        foreach (var (key, mobIds) in raw.Items)
        {
            if (!uint.TryParse(key, out var itemId)) continue;
            foreach (var m in mobIds) AddDrop(m, itemId);
        }
    }

    private MobInfo GetOrAddMob(uint nameId)
    {
        if (!Mobs.TryGetValue(nameId, out var mob))
        {
            mob = new MobInfo { NameId = nameId };
            Mobs[nameId] = mob;
        }
        return mob;
    }

    private bool AddDrop(uint mobId, uint itemId)
    {
        var mob = GetOrAddMob(mobId);
        if (!ItemToMobs.TryGetValue(itemId, out var set))
        {
            set = new HashSet<uint>();
            ItemToMobs[itemId] = set;
        }
        var added = set.Add(mobId);
        mob.Drops.Add(itemId);
        return added;
    }

    private void ApplyLearned()
    {
        foreach (var (mob, items) in learned.Drops)
            foreach (var it in items) AddDrop(mob, it);
        foreach (var (mob, spawns) in learned.Spawns)
        {
            var m = GetOrAddMob(mob);
            foreach (var s in spawns) m.Spawns.Add(ToSpawn(s));
        }
    }

    private static SpawnPoint ToSpawn(LearnedSpawn s)
    {
        var world = new Vector3(s.X, s.Y, s.Z);
        var (mx, my) = GameHelpers.WorldToMap(s.M, world);
        return new SpawnPoint { Territory = s.T, Map = s.M, MapX = mx, MapY = my, World = world, Learned = true };
    }

    private void ResolveNames()
    {
        var names = Plugin.DataManager.GetExcelSheet<BNpcName>();
        foreach (var mob in Mobs.Values)
            mob.Name = names.TryGetRow(mob.NameId, out var row) ? Capitalize(row.Singular.ExtractText()) : $"Mob #{mob.NameId}";

        var itemSheet = Plugin.DataManager.GetExcelSheet<Item>();
        var list = new List<ItemEntry>();
        foreach (var id in ItemToMobs.Keys)
        {
            if (!itemSheet.TryGetRow(id, out var it)) continue;
            var name = it.Name.ExtractText();
            if (string.IsNullOrWhiteSpace(name)) continue;
            list.Add(new ItemEntry { Id = id, Name = name, Icon = it.Icon });
        }
        SearchableItems = list.OrderBy(i => i.Name, StringComparer.OrdinalIgnoreCase).ToList();
    }

    private static string Capitalize(string s)
        => string.Join(' ', s.Split(' ').Select(w => w.Length > 0 && char.IsLower(w[0]) && w is not ("of" or "the" or "de") ? char.ToUpper(w[0]) + w[1..] : w));

    public IEnumerable<MobInfo> MobsForItem(uint itemId)
        => ItemToMobs.TryGetValue(itemId, out var set)
            ? set.Select(id => Mobs[id]).OrderBy(m => ParseLevel(m.Level))
            : Enumerable.Empty<MobInfo>();

    public static int ParseLevel(string lvl)
        => int.TryParse(lvl.Split('-')[0], out var v) ? v : 999;

    public string ItemName(uint id)
        => Plugin.DataManager.GetExcelSheet<Item>().TryGetRow(id, out var it) ? it.Name.ExtractText() : $"Item #{id}";

    // ---- learning ----

    /// <summary>Record that a mob dropped an item. Returns true when this is new information.</summary>
    public bool LearnDrop(uint mobNameId, uint itemId)
    {
        if (!learned.Drops.TryGetValue(mobNameId, out var set))
        {
            set = new HashSet<uint>();
            learned.Drops[mobNameId] = set;
        }
        if (!set.Add(itemId)) return false;
        learnedDirty = true;
        var isNew = AddDrop(mobNameId, itemId);
        if (isNew && SearchableItems.All(i => i.Id != itemId))
            ResolveNames();
        return isNew;
    }

    /// <summary>Every mob name in the game (BNpcName), one id per name: ids DropBuddy has data for win.</summary>
    public IReadOnlyList<(uint Id, string Name)> AllNames => allNames ??= BuildAllNames();
    private List<(uint Id, string Name)>? allNames;

    private List<(uint Id, string Name)> BuildAllNames()
    {
        var byName = new Dictionary<string, uint>(StringComparer.OrdinalIgnoreCase);
        foreach (var row in Plugin.DataManager.GetExcelSheet<BNpcName>())
        {
            var n = row.Singular.ExtractText().Trim();
            if (n.Length < 2) continue;
            if (!byName.TryGetValue(n, out var have)
                || (!HasSpawns(have) && HasSpawns(row.RowId)))
                byName[n] = row.RowId;
        }
        return byName.Select(kv => (kv.Value, Capitalize(kv.Key))).ToList();
    }

    private bool HasSpawns(uint id) => Mobs.TryGetValue(id, out var m) && m.Spawns.Count > 0;

    /// <summary>The mob for a name id, added (with its name, no spawns yet) if DropBuddy had no data for it.</summary>
    public MobInfo? EnsureMob(uint nameId)
    {
        if (Mobs.TryGetValue(nameId, out var mob)) return mob;
        if (!Plugin.DataManager.GetExcelSheet<BNpcName>().TryGetRow(nameId, out var row)) return null;
        var n = row.Singular.ExtractText().Trim();
        if (n.Length == 0) return null;
        mob = GetOrAddMob(nameId);
        mob.Name = Capitalize(n);
        return mob;
    }

    public void LearnSpawn(uint mobNameId, uint territory, uint map, Vector3 world)
    {
        // Any mob you see is remembered, so mobs without bundled spawn points get them as you meet them.
        if (EnsureMob(mobNameId) is not { } mob) return;
        if (mob.Spawns.Any(s => s.World is { } w && s.Territory == territory && Vector3.DistanceSquared(w, world) < 15 * 15))
            return;
        var ls = new LearnedSpawn { T = territory, M = map, X = world.X, Y = world.Y, Z = world.Z };
        if (!learned.Spawns.TryGetValue(mobNameId, out var list))
        {
            list = new List<LearnedSpawn>();
            learned.Spawns[mobNameId] = list;
        }
        if (list.Count >= 200) return;
        list.Add(ls);
        mob.Spawns.Add(ToSpawn(ls));
        learnedDirty = true;
    }

    public int LearnedDropCount => learned.Drops.Sum(d => d.Value.Count);
    public int LearnedSpawnCount => learned.Spawns.Sum(d => d.Value.Count);

    public void SaveLearnedIfDirty(bool force = false)
    {
        if (!learnedDirty) return;
        if (!force && DateTime.UtcNow - lastLearnedSave < TimeSpan.FromSeconds(30)) return;
        try
        {
            File.WriteAllText(learnedPath, JsonSerializer.Serialize(learned));
            learnedDirty = false;
            lastLearnedSave = DateTime.UtcNow;
        }
        catch (Exception e)
        {
            Plugin.Log.Warning(e, "DropBuddy: could not save learned.json");
        }
    }
}
