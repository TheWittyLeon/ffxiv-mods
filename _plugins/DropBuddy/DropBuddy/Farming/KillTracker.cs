using System;
using System.Collections.Generic;
using Dalamud.Game.ClientState.Objects.Enums;
using Dalamud.Game.ClientState.Objects.Types;

namespace DropBuddy.Farming;

/// <summary>
/// Watches what you kill and what lands in your bags right after, to learn drops.
/// Also records where droppers stand, to fill in spawn points. Works in manual play and in auto-farm.
/// </summary>
public sealed class KillTracker
{
    private readonly Plugin plugin;
    private ulong trackedId;
    private uint trackedName;
    private Dictionary<uint, int>? before;

    private readonly List<(DateTime Due, uint NameId, Dictionary<uint, int> Before)> pending = new();
    private DateTime nextSpawnScan = DateTime.MinValue;

    public int Kills { get; private set; }
    public List<string> RecentLog { get; } = new();
    public event Action<uint>? OnKill;

    public KillTracker(Plugin plugin) => this.plugin = plugin;

    public void Update()
    {
        var player = Plugin.ObjectTable.LocalPlayer;
        if (player == null) return;

        // Track the current hostile target and snapshot bags when it changes.
        if (Plugin.TargetManager.Target is IBattleNpc npc && npc.BattleNpcKind == BattleNpcSubKind.Combatant)
        {
            if (npc.GameObjectId != trackedId)
            {
                trackedId = npc.GameObjectId;
                trackedName = npc.NameId;
                before = GameHelpers.SnapshotBags();
            }
        }

        if (trackedId != 0)
        {
            var obj = Plugin.ObjectTable.SearchById(trackedId) as IBattleChara;
            var dead = obj == null ? false : obj.IsDead || obj.CurrentHp == 0;
            if (dead && before != null)
            {
                Kills++;
                pending.Add((DateTime.UtcNow.AddSeconds(3), trackedName, before));
                OnKill?.Invoke(trackedName);
                trackedId = 0;
                before = null;
            }
            else if (obj == null)
            {
                trackedId = 0;
                before = null;
            }
        }

        for (var i = pending.Count - 1; i >= 0; i--)
        {
            if (DateTime.UtcNow < pending[i].Due) continue;
            var (_, nameId, snap) = pending[i];
            pending.RemoveAt(i);
            if (!plugin.Config.LearnDrops) continue;
            var after = GameHelpers.SnapshotBags();
            foreach (var (item, qty) in after)
            {
                if (item <= 1) continue; // gil
                if (qty <= snap.GetValueOrDefault(item)) continue;
                var mobName = plugin.Db.EnsureMob(nameId) is { } m ? m.Name : $"#{nameId}";
                var line = $"{DateTime.Now:HH:mm} {mobName}: +{qty - snap.GetValueOrDefault(item)} {plugin.Db.ItemName(item)}";
                RecentLog.Insert(0, line);
                if (RecentLog.Count > 50) RecentLog.RemoveAt(RecentLog.Count - 1);
                if (plugin.Db.LearnDrop(nameId, item))
                    Plugin.ChatGui.Print($"[DropBuddy] New drop learned: {mobName} drops {plugin.Db.ItemName(item)}.");
            }
        }

        if (plugin.Config.LearnSpawns && DateTime.UtcNow >= nextSpawnScan)
        {
            nextSpawnScan = DateTime.UtcNow.AddSeconds(2);
            var terr = Plugin.ClientState.TerritoryType;
            var map = Plugin.ClientState.MapId;
            foreach (var o in Plugin.ObjectTable)
            {
                if (o is IBattleNpc b && b.BattleNpcKind == BattleNpcSubKind.Combatant && !b.IsDead)
                    plugin.Db.LearnSpawn(b.NameId, terr, map, b.Position);
            }
        }

        plugin.Db.SaveLearnedIfDirty();
    }
}
