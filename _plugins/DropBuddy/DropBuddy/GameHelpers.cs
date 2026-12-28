using System;
using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using Dalamud.Game.ClientState.Conditions;
using Dalamud.Game.Inventory;
using DropBuddy.Data;
using FFXIVClientStructs.FFXIV.Client.Game;
using FFXIVClientStructs.FFXIV.Client.Game.UI;
using Lumina.Excel.Sheets;
using Map = Lumina.Excel.Sheets.Map;

namespace DropBuddy;

public static class GameHelpers
{
    // ---------- coordinates ----------

    private static float ToWorld(float mapCoord, ushort sizeFactor, short offset)
    {
        var c = sizeFactor / 100f;
        return (mapCoord - 1f) * 2048f / 41f - 1024f / c - offset;
    }

    private static float ToMap(float world, ushort sizeFactor, short offset)
    {
        var c = sizeFactor / 100f;
        return 41f / c * ((world + offset) * c + 1024f) / 2048f + 1f;
    }

    /// <summary>World X/Z for map coordinates; Y (height) is unknown and returned as NaN.</summary>
    public static Vector3 MapToWorld(uint mapId, float x, float y)
    {
        if (!Plugin.DataManager.GetExcelSheet<Map>().TryGetRow(mapId, out var map))
            return new Vector3(float.NaN);
        return new Vector3(ToWorld(x, map.SizeFactor, map.OffsetX), float.NaN, ToWorld(y, map.SizeFactor, map.OffsetY));
    }

    public static (float X, float Y) WorldToMap(uint mapId, Vector3 world)
    {
        if (!Plugin.DataManager.GetExcelSheet<Map>().TryGetRow(mapId, out var map))
            return (0, 0);
        return (ToMap(world.X, map.SizeFactor, map.OffsetX), ToMap(world.Z, map.SizeFactor, map.OffsetY));
    }

    /// <summary>World position of a spawn point, with height filled in from the navmesh or the player.</summary>
    public static Vector3 SpawnWorld(SpawnPoint s)
    {
        if (s.World is { } w) return w;
        var p = MapToWorld(s.Map, s.MapX, s.MapY);
        var playerY = Plugin.ObjectTable.LocalPlayer?.Position.Y ?? 0f;
        var guess = new Vector3(p.X, playerY, p.Z);
        var floor = Ipc.Vnavmesh.NearestPoint(guess, 5f, 2000f);
        return floor ?? guess;
    }

    public static string PlaceName(uint placeNameId)
        => Plugin.DataManager.GetExcelSheet<PlaceName>().TryGetRow(placeNameId, out var p) ? p.Name.ExtractText() : $"#{placeNameId}";

    public static string TerritoryName(uint territoryId)
        => Plugin.DataManager.GetExcelSheet<TerritoryType>().TryGetRow(territoryId, out var t) ? t.PlaceName.Value.Name.ExtractText() : $"#{territoryId}";

    public static uint DefaultMap(uint territoryId)
        => Plugin.DataManager.GetExcelSheet<TerritoryType>().TryGetRow(territoryId, out var t) ? t.Map.RowId : 0;

    /// <summary>Open-world territories whose zone name matches a PlaceName id (Garland zone ids are PlaceName ids).</summary>
    public static IEnumerable<uint> TerritoriesForPlaceName(uint placeNameId)
        => Plugin.DataManager.GetExcelSheet<TerritoryType>()
            .Where(t => t.PlaceName.RowId == placeNameId && t.Map.RowId != 0)
            .Select(t => t.RowId);

    // ---------- aetherytes ----------

    public sealed record AetheryteInfo(uint Id, uint Territory, string Name, Vector3? World);

    private static List<AetheryteInfo>? aetherytes;

    public static IReadOnlyList<AetheryteInfo> Aetherytes => aetherytes ??= BuildAetherytes();

    private static List<AetheryteInfo> BuildAetherytes()
    {
        var list = new List<AetheryteInfo>();
        var levels = Plugin.DataManager.GetExcelSheet<Level>();
        var markers = Plugin.DataManager.GetSubrowExcelSheet<MapMarker>();
        var maps = Plugin.DataManager.GetExcelSheet<Map>();
        foreach (var a in Plugin.DataManager.GetExcelSheet<Aetheryte>())
        {
            if (!a.IsAetheryte || a.Territory.RowId == 0) continue;
            Vector3? pos = null;

            // 1) the Level row placed for the aetheryte object
            var lvlId = a.Level[0].RowId;
            if (lvlId != 0 && levels.TryGetRow(lvlId, out var lvl))
                pos = new Vector3(lvl.X, lvl.Y, lvl.Z);

            // 2) the aetheryte's map marker
            if (pos == null && maps.TryGetRow(a.Map.RowId, out var map) && markers.TryGetRow(map.MapMarkerRange, out var subrows))
            {
                foreach (var mk in subrows)
                {
                    if (mk.DataType != 3 || mk.DataKey.RowId != a.RowId) continue;
                    var c = map.SizeFactor / 100f;
                    pos = new Vector3((mk.X - 1024f) / c - map.OffsetX, float.NaN, (mk.Y - 1024f) / c - map.OffsetY);
                    break;
                }
            }

            list.Add(new AetheryteInfo(a.RowId, a.Territory.RowId, a.PlaceName.Value.Name.ExtractText(), pos));
        }
        return list;
    }

    /// <summary>The aetheryte in a territory closest to a world position.</summary>
    public static AetheryteInfo? ClosestAetheryte(uint territory, Vector3? target)
    {
        var inZone = Aetherytes.Where(a => a.Territory == territory).ToList();
        if (inZone.Count == 0) return null;
        if (target is not { } t) return inZone[0];
        return inZone.OrderBy(a => a.World is { } w ? Flat(w, t) : float.MaxValue).First();
    }

    public static float Flat(Vector3 a, Vector3 b) => Vector2.Distance(new Vector2(a.X, a.Z), new Vector2(b.X, b.Z));

    public static unsafe bool TeleportDirect(uint aetheryteId)
    {
        var tp = Telepo.Instance();
        return tp != null && tp->Teleport(aetheryteId, 0);
    }

    // ---------- inventory ----------

    private static readonly GameInventoryType[] Bags =
    {
        GameInventoryType.Inventory1, GameInventoryType.Inventory2, GameInventoryType.Inventory3, GameInventoryType.Inventory4,
        GameInventoryType.Crystals,
    };

    /// <summary>NQ + HQ count in the main bags and crystal tab.</summary>
    public static unsafe int CountItem(uint itemId)
    {
        var im = InventoryManager.Instance();
        if (im == null) return 0;
        return im->GetInventoryItemCount(itemId, false, false, false) + im->GetInventoryItemCount(itemId, true, false, false);
    }

    /// <summary>Item id to quantity across the main bags (HQ folded into NQ id).</summary>
    public static Dictionary<uint, int> SnapshotBags()
    {
        var d = new Dictionary<uint, int>();
        foreach (var bag in Bags)
        {
            foreach (var it in Plugin.GameInventory.GetInventoryItems(bag))
            {
                if (it.IsEmpty) continue;
                var id = it.BaseItemId;
                d[id] = d.GetValueOrDefault(id) + (int)it.Quantity;
            }
        }
        return d;
    }

    // ---------- player state / actions ----------

    public static bool InCombat => Plugin.Condition[ConditionFlag.InCombat];
    public static bool Mounted => Plugin.Condition[ConditionFlag.Mounted];
    public static bool Flying => Plugin.Condition[ConditionFlag.InFlight];

    /// <summary>
    /// Can you fly in this zone? Needs the zone's aether currents (or, for older zones, the unlock quest),
    /// which the game tracks per zone as "AetherCurrentCompFlgSet complete". Zones without a set can't be flown in.
    /// </summary>
    public static unsafe bool CanFlyHere()
    {
        if (!Plugin.DataManager.GetExcelSheet<TerritoryType>().TryGetRow(Plugin.ClientState.TerritoryType, out var t)) return false;
        var set = t.AetherCurrentCompFlgSet.RowId;
        if (set == 0) return false;
        var ps = PlayerState.Instance();
        return ps != null && ps->IsAetherCurrentZoneComplete(set);
    }
    public static bool BetweenAreas => Plugin.Condition[ConditionFlag.BetweenAreas] || Plugin.Condition[ConditionFlag.BetweenAreas51];
    public static bool Casting => Plugin.Condition[ConditionFlag.Casting];
    /// <summary>True when your current job is a crafter or gatherer (ClassJobCategory 32 DoL / 33 DoH).</summary>
    public static bool OnCrafterOrGatherer()
    {
        var p = Plugin.ObjectTable.LocalPlayer;
        if (p == null) return false;
        return p.ClassJob.Value.ClassJobCategory.RowId is 32 or 33;
    }

    /// <summary>Equips the chosen combat gearset (1-based; 0 = highest item level combat set). Returns its job name, or null.</summary>
    public static unsafe string? EquipCombatGearset(int wanted)
    {
        var gm = FFXIVClientStructs.FFXIV.Client.UI.Misc.RaptureGearsetModule.Instance();
        if (gm == null) return null;
        var jobs = Plugin.DataManager.GetExcelSheet<ClassJob>();
        int best = -1, bestIlvl = -1;
        for (var i = 0; i < 100; i++)
        {
            if (!gm->IsValidGearset(i)) continue;
            var g = gm->GetGearset(i);
            if (g == null || !jobs.TryGetRow(g->ClassJob, out var job) || job.ClassJobCategory.RowId is 32 or 33 or 0) continue;
            if (wanted > 0)
            {
                if (i == wanted - 1) { best = i; break; }
                continue;
            }
            if (g->ItemLevel > bestIlvl) { best = i; bestIlvl = g->ItemLevel; }
        }
        if (best < 0) return null;
        var name = jobs.TryGetRow(gm->GetGearset(best)->ClassJob, out var j) ? j.Name.ExtractText() : "combat job";
        gm->EquipGearset(best);
        return name;
    }

    /// <summary>Your combat gearsets: 1-based number (as in game), label "12 · Paladin · My set (i700)".</summary>
    public static unsafe List<(int Number, string Label)> CombatGearsets()
    {
        var list = new List<(int, string)>();
        var gm = FFXIVClientStructs.FFXIV.Client.UI.Misc.RaptureGearsetModule.Instance();
        if (gm == null) return list;
        var jobs = Plugin.DataManager.GetExcelSheet<ClassJob>();
        for (var i = 0; i < 100; i++)
        {
            if (!gm->IsValidGearset(i)) continue;
            var g = gm->GetGearset(i);
            if (g == null || !jobs.TryGetRow(g->ClassJob, out var job) || job.ClassJobCategory.RowId is 32 or 33 or 0) continue;
            var jobName = job.Name.ExtractText();
            if (jobName.Length > 0) jobName = char.ToUpperInvariant(jobName[0]) + jobName[1..];
            list.Add((i + 1, $"{i + 1} · {jobName} · {g->NameString} (i{g->ItemLevel})"));
        }
        return list;
    }

    /// <summary>Your current gearset, 1-based, or 0.</summary>
    public static unsafe int CurrentGearset()
    {
        var gm = FFXIVClientStructs.FFXIV.Client.UI.Misc.RaptureGearsetModule.Instance();
        return gm == null ? 0 : gm->CurrentGearsetIndex + 1;
    }

    /// <summary>The FATE a mob belongs to, or 0.</summary>
    public static unsafe ushort FateOf(Dalamud.Game.ClientState.Objects.Types.IGameObject o)
        => o.Address == 0 ? (ushort)0 : ((FFXIVClientStructs.FFXIV.Client.Game.Character.Character*)o.Address)->FateId;

    /// <summary>
    /// Makes sure we may fight a FATE's mobs: true when no sync is needed or we're synced.
    /// Level syncs as soon as we're inside the FATE; false while still on the way.
    /// </summary>
    public static unsafe bool ReadyForFate(ushort fateId)
    {
        var fm = FFXIVClientStructs.FFXIV.Client.Game.Fate.FateManager.Instance();
        if (fm == null || fateId == 0) return true;
        var fate = fm->GetFateById(fateId);
        if (fate == null) return true;
        if (Plugin.PlayerState.Level <= fate->MaxLevel || fm->SyncedFateId == fateId) return true;
        if (fm->CurrentFate != null && fm->CurrentFate->FateId == fateId) fm->LevelSync();
        return false;
    }

    public static bool Busy => BetweenAreas || Casting || Plugin.Condition[ConditionFlag.OccupiedInCutSceneEvent]
                               || Plugin.Condition[ConditionFlag.OccupiedInEvent] || Plugin.Condition[ConditionFlag.Jumping];

    /// <summary>Last action DropBuddy itself tried, for the status bar and /xllog.</summary>
    public static string LastAction { get; private set; } = string.Empty;

    private static readonly Dictionary<string, DateTime> lastUse = new();

    private static bool RateLimited(string key, double seconds)
    {
        if (lastUse.TryGetValue(key, out var t) && (DateTime.UtcNow - t).TotalSeconds < seconds) return true;
        lastUse[key] = DateTime.UtcNow;
        return false;
    }

    private static bool PlayerCanAct
        => !Busy && !Plugin.Condition[ConditionFlag.Unconscious] && Plugin.ObjectTable.LocalPlayer is { IsDead: false };

    private static unsafe bool UseGeneralAction(uint id, string name, double cooldown)
    {
        if (!PlayerCanAct || RateLimited(name, cooldown)) return false;
        var am = ActionManager.Instance();
        if (am == null) return false;
        var status = am->GetActionStatus(ActionType.GeneralAction, id);
        if (status != 0)
        {
            LastAction = $"{name} skipped (game says not usable, code {status})";
            return false;
        }
        var ok = am->UseAction(ActionType.GeneralAction, id);
        LastAction = $"{name} {(ok ? "used" : "refused")} at {DateTime.Now:HH:mm:ss}";
        Plugin.Log.Debug($"DropBuddy: {LastAction}");
        return ok;
    }

    public static bool MountRoulette() => UseGeneralAction(9, "Mount Roulette", 6);
    public static bool Dismount() => UseGeneralAction(23, "Dismount", 2.5);
    public static bool Jump() => UseGeneralAction(2, "Jump", 1.5);

    /// <summary>Basic auto-attack on a target (Action 7), only when the game says it's usable.</summary>
    public static unsafe bool AutoAttack(ulong targetId)
    {
        if (!PlayerCanAct || RateLimited("Auto-attack", 5)) return false;
        var am = ActionManager.Instance();
        if (am == null) return false;
        var status = am->GetActionStatus(ActionType.Action, 7, targetId);
        if (status != 0)
        {
            LastAction = $"Auto-attack skipped (code {status})";
            return false;
        }
        var ok = am->UseAction(ActionType.Action, 7, targetId);
        LastAction = $"Auto-attack {(ok ? "used" : "refused")} at {DateTime.Now:HH:mm:ss}";
        return ok;
    }

    public static void NoteTeleport(string name, bool ok)
        => LastAction = $"Teleport to {name} {(ok ? "started" : "refused")} at {DateTime.Now:HH:mm:ss}";
}
