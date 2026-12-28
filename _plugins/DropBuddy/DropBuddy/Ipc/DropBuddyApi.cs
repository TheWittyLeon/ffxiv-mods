using System;
using System.Linq;
using Dalamud.Plugin.Ipc;

namespace DropBuddy.Ipc;

/// <summary>
/// DropBuddy's own IPC: lets PocketPhone (or anything else) edit the farm list.
/// DropBuddy.AddToFarmList(uint itemId, int goal) -> bool, DropBuddy.RemoveFromFarmList(uint) -> bool,
/// DropBuddy.SetGoal(uint, int) -> bool, DropBuddy.StartFarming() -> bool, DropBuddy.StopFarming(),
/// DropBuddy.IsFarming() -> bool.
/// </summary>
public sealed class DropBuddyApi : IDisposable
{
    private readonly ICallGateProvider<uint, int, bool> add;
    private readonly ICallGateProvider<uint, bool> remove;
    private readonly ICallGateProvider<uint, int, bool> setGoal;
    private readonly ICallGateProvider<bool> start;
    private readonly ICallGateProvider<object> stop;
    private readonly ICallGateProvider<bool> isFarming;
    private readonly ICallGateProvider<uint, int, bool> farmOnly;
    private readonly ICallGateProvider<uint, int, bool> addMobGoal;
    private readonly ICallGateProvider<uint, int, bool> huntMob;
    private readonly ICallGateProvider<uint, int> mobKills;
    private readonly ICallGateProvider<uint, bool> markMob;
    private readonly ICallGateProvider<string, string> searchMobs;

    public DropBuddyApi(Plugin plugin)
    {
        var pi = Plugin.PluginInterface;
        add = pi.GetIpcProvider<uint, int, bool>("DropBuddy.AddToFarmList");
        remove = pi.GetIpcProvider<uint, bool>("DropBuddy.RemoveFromFarmList");
        setGoal = pi.GetIpcProvider<uint, int, bool>("DropBuddy.SetGoal");
        start = pi.GetIpcProvider<bool>("DropBuddy.StartFarming");
        stop = pi.GetIpcProvider<object>("DropBuddy.StopFarming");
        isFarming = pi.GetIpcProvider<bool>("DropBuddy.IsFarming");
        start.RegisterFunc(() =>
        {
            if (plugin.Farmer.Running && plugin.Farmer.FarmMode) return true;
            plugin.Farmer.StartFarming();
            return plugin.Farmer.Running && plugin.Farmer.FarmMode;
        });
        stop.RegisterAction(() => plugin.Farmer.Stop("Stopped by PocketPhone's farm list."));
        isFarming.RegisterFunc(() => plugin.Farmer.Running && plugin.Farmer.FarmMode);
        // DropBuddy.FarmOnly(uint itemId, int goal) -> bool: hunt just this item, without touching the farm list.
        farmOnly = pi.GetIpcProvider<uint, int, bool>("DropBuddy.FarmOnly");
        farmOnly.RegisterFunc((item, goal) =>
        {
            if (item == 0 || !plugin.Db.SearchableItems.Any(i => i.Id == item)) return false;
            plugin.Farmer.StartFarmingOnly(item, goal);
            return plugin.Farmer.Running;
        });
        add.RegisterFunc((item, goal) => plugin.AddToFarmList(item, goal));

        // Mob kill goals. DropBuddy.AddMobGoal(uint nameId, int kills) -> bool; DropBuddy.HuntMob(uint nameId, int kills) -> bool
        // (hunts just that mob, keeping the kills already counted); DropBuddy.MobKills(uint nameId) -> int (-1: no goal);
        // DropBuddy.MarkMob(uint nameId) -> bool (toggles, returns marked); DropBuddy.SearchMobs(string) -> JSON [{id,name,level,spawns}].
        addMobGoal = pi.GetIpcProvider<uint, int, bool>("DropBuddy.AddMobGoal");
        addMobGoal.RegisterFunc(plugin.AddMobGoal);
        huntMob = pi.GetIpcProvider<uint, int, bool>("DropBuddy.HuntMob");
        huntMob.RegisterFunc((id, n) => plugin.Farmer.StartHunting(id, n, restartCount: false));
        mobKills = pi.GetIpcProvider<uint, int>("DropBuddy.MobKills");
        mobKills.RegisterFunc(id => plugin.Config.MobGoals.FirstOrDefault(g => g.NameId == id)?.Killed ?? -1);
        markMob = pi.GetIpcProvider<uint, bool>("DropBuddy.MarkMob");
        markMob.RegisterFunc(plugin.ToggleMark);
        searchMobs = pi.GetIpcProvider<string, string>("DropBuddy.SearchMobs");
        searchMobs.RegisterFunc(q => System.Text.Json.JsonSerializer.Serialize(plugin.SearchMobs(q, 20)
            .Select(m => new { id = m.NameId, name = m.Name, level = m.Level, spawns = m.Spawns.Count })));
        remove.RegisterFunc(plugin.RemoveFromFarmList);
        setGoal.RegisterFunc((item, goal) =>
        {
            var e = plugin.Config.FarmList.FirstOrDefault(x => x.ItemId == item);
            if (e == null) return false;
            e.Goal = Math.Clamp(goal, 1, 99999);
            plugin.Config.Save();
            return true;
        });
    }

    public void Dispose()
    {
        add.UnregisterFunc();
        remove.UnregisterFunc();
        setGoal.UnregisterFunc();
        start.UnregisterFunc();
        stop.UnregisterAction();
        isFarming.UnregisterFunc();
        farmOnly.UnregisterFunc();
        addMobGoal.UnregisterFunc();
        huntMob.UnregisterFunc();
        mobKills.UnregisterFunc();
        markMob.UnregisterFunc();
        searchMobs.UnregisterFunc();
    }
}
