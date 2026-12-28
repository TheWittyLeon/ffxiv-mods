using System;
using System.Collections.Generic;
using System.Linq;

namespace NodePlanner;

/// <summary>A gatherable item for the pin search.</summary>
public sealed record GatherItem(uint Id, string Name, uint Icon, bool Timed);

/// <summary>
/// Timed-node windows read straight from the game data, the same way PocketPhone's Farm app does it,
/// so the plugin works without the phone. Built once on a background task.
/// </summary>
public sealed class NodeData
{
    /// <summary>Items only found on timed nodes -> daily windows (Eorzea minutes from midnight, length in Eorzea minutes).</summary>
    public readonly Dictionary<uint, List<(int Start, int Length)>> Windows = new();

    /// <summary>Timed items -> a territory where one of their timed nodes is.</summary>
    public readonly Dictionary<uint, uint> Territory = new();

    /// <summary>Territory -> zone name.</summary>
    public readonly Dictionary<uint, string> ZoneNames = new();

    /// <summary>Every item that can be gathered on a node, sorted by name.</summary>
    public readonly List<GatherItem> Items = new();
    public readonly Dictionary<uint, GatherItem> ItemById = new();

    public static NodeData Load()
    {
        try { return LoadInner(); }
        catch (Exception e)
        {
            Plugin.Log.Error(e, "NodePlanner: could not read gathering data");
            return new NodeData();
        }
    }

    private static int Hm(int v) => v / 100 * 60 + v % 100;

    private static NodeData LoadInner()
    {
        var d = new NodeData();
        var dm = Plugin.DataManager;

        var gItem = new Dictionary<uint, uint>();
        foreach (var g in dm.GetExcelSheet<Lumina.Excel.Sheets.GatheringItem>()) gItem[g.RowId] = g.Item.RowId;

        var realZone = new HashSet<uint>();
        foreach (var t in dm.GetExcelSheet<Lumina.Excel.Sheets.TerritoryType>())
        {
            if (t.RowId <= 1 || t.PlaceName.RowId == 0 || t.Map.RowId == 0) continue;
            realZone.Add(t.RowId);
            if (t.PlaceName.ValueNullable is { } pn) d.ZoneNames[t.RowId] = pn.Name.ExtractText();
        }

        var transient = dm.GetExcelSheet<Lumina.Excel.Sheets.GatheringPointTransient>();
        var untimed = new HashSet<uint>();
        var timed = new Dictionary<uint, List<(int, int)>>();
        var timedTerritory = new Dictionary<uint, uint>();
        foreach (var p in dm.GetExcelSheet<Lumina.Excel.Sheets.GatheringPoint>())
        {
            if (!realZone.Contains(p.TerritoryType.RowId) || p.GatheringPointBase.ValueNullable is not { } b) continue;
            var wins = new List<(int, int)>();
            if (transient.TryGetRow(p.RowId, out var tr))
            {
                if (tr.GatheringRarePopTimeTable.ValueNullable is { } pop)
                    for (var i = 0; i < pop.StartTime.Count; i++)
                        if (pop.Duration[i] > 0 && pop.StartTime[i] != 65535)
                            wins.Add((Hm(pop.StartTime[i]) % 1440, Hm(pop.Duration[i])));
                if (tr.EphemeralStartTime != 65535 && tr.EphemeralEndTime != 65535 && tr.EphemeralStartTime != tr.EphemeralEndTime)
                {
                    var st = Hm(tr.EphemeralStartTime);
                    var en = Hm(tr.EphemeralEndTime);
                    wins.Add((st % 1440, ((en - st) % 1440 + 1440) % 1440));
                }
            }
            foreach (var r in b.Item)
            {
                if (!gItem.TryGetValue(r.RowId, out var item) || item == 0) continue;
                if (wins.Count == 0) untimed.Add(item);
                else
                {
                    (timed.TryGetValue(item, out var l) ? l : timed[item] = new()).AddRange(wins);
                    timedTerritory.TryAdd(item, p.TerritoryType.RowId);
                }
            }
        }
        foreach (var (item, wins) in timed)
        {
            if (untimed.Contains(item)) continue;
            d.Windows[item] = wins.Distinct().OrderBy(w => w.Item1).ToList();
            d.Territory[item] = timedTerritory[item];
        }

        // Search list: every item that shows up on a real gathering node.
        var itemSheet = dm.GetExcelSheet<Lumina.Excel.Sheets.Item>();
        foreach (var id in untimed.Concat(d.Windows.Keys).Distinct())
        {
            if (!itemSheet.TryGetRow(id, out var it)) continue;
            var name = it.Name.ExtractText();
            if (name.Length == 0) continue;
            var gi = new GatherItem(id, name, it.Icon, d.Windows.ContainsKey(id));
            d.Items.Add(gi);
            d.ItemById[id] = gi;
        }
        d.Items.Sort((a, b) => string.Compare(a.Name, b.Name, StringComparison.OrdinalIgnoreCase));

        Plugin.Log.Information($"NodePlanner: {d.Windows.Count} timed items, {d.Items.Count} gatherable items");
        return d;
    }
}
