using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using CraftPlanner.Data;
using FFXIVClientStructs.FFXIV.Client.Game;

namespace CraftPlanner.Planning;

/// <summary>
/// Keeps the current plan up to date. Bag counts are read on the framework thread (Update), the tree maths runs
/// on a background task, and the finished plan is swapped in with a volatile write.
/// </summary>
public sealed class PlanService
{
    private readonly Plugin plugin;
    private readonly CancellationToken token;

    private PlanRequest? request;
    private int version;
    private volatile HashSet<uint>? itemSet;
    private int itemSetVersion = -1;
    private Task? setTask;
    private Task? buildTask;
    private Dictionary<uint, int>? lastCounts;
    private bool dirty = true;
    private DateTime nextCount = DateTime.MinValue;

    private volatile Plan? current;

    /// <summary>The latest finished plan for the current request (null while working or with nothing picked).</summary>
    public Plan? Current => current is { } p && p.Request.Version == version ? p : null;

    public bool Busy => request != null && Current == null;

    public PlanService(Plugin plugin, CancellationToken token)
    {
        this.plugin = plugin;
        this.token = token;
    }

    /// <summary>Call whenever the item, amount or options change (any thread that the UI runs on).</summary>
    public void Refresh()
    {
        var c = plugin.Config;
        var v = Interlocked.Increment(ref version);
        request = c.RecipeId == 0
            ? null
            : new PlanRequest(c.RecipeId, Math.Clamp(c.Amount, 1, 9999), c.UseOwnedIntermediates,
                new Dictionary<uint, uint>(c.RecipeChoice), v);
        dirty = true;
        nextCount = DateTime.MinValue;
    }

    /// <summary>Framework thread.</summary>
    public void Update()
    {
        var req = request;
        if (req == null || !plugin.Db.Ready) return;

        if (itemSetVersion != req.Version)
        {
            if (setTask is { IsCompleted: false }) return;
            setTask = Task.Run(() =>
            {
                var set = Planner.CollectItems(plugin.Db, req);
                itemSet = set;
                itemSetVersion = req.Version;
            }, token);
            return;
        }

        if (DateTime.Now < nextCount || buildTask is { IsCompleted: false }) return;
        nextCount = DateTime.Now.AddSeconds(1.5);

        var set = itemSet;
        if (set == null) return;
        var counts = Count(set);
        if (!dirty && lastCounts != null && Same(counts, lastCounts)) return;
        lastCounts = counts;
        dirty = false;

        buildTask = Task.Run(() =>
        {
            try
            {
                var plan = Planner.Build(plugin.Db, req, counts);
                if (plan != null && req.Version == version) current = plan;
            }
            catch (Exception e) { Plugin.Log.Error(e, "Building the craft plan failed"); }
        }, token);
    }

    /// <summary>Framework thread: rebuilds the plan right now from fresh counts (used before handing off to Artisan).</summary>
    public Plan? BuildNow()
    {
        var req = request;
        if (req == null || !plugin.Db.Ready) return null;
        var set = Planner.CollectItems(plugin.Db, req);
        var plan = Planner.Build(plugin.Db, req, Count(set));
        if (plan != null) current = plan;
        return plan;
    }

    private static bool Same(Dictionary<uint, int> a, Dictionary<uint, int> b) =>
        a.Count == b.Count && a.All(kv => b.TryGetValue(kv.Key, out var v) && v == kv.Value);

    /// <summary>NQ + HQ in the main bags and the crystal tab. Framework thread only.</summary>
    public static unsafe Dictionary<uint, int> Count(IEnumerable<uint> ids)
    {
        var d = new Dictionary<uint, int>();
        var im = InventoryManager.Instance();
        foreach (var id in ids)
        {
            if (im == null) { d[id] = 0; continue; }
            d[id] = im->GetInventoryItemCount(id, false, false, false) + im->GetInventoryItemCount(id, true, false, false);
        }
        return d;
    }
}
