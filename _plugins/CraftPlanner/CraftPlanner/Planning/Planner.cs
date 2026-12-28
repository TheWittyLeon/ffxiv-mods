using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using CraftPlanner.Data;

namespace CraftPlanner.Planning;

/// <summary>What to plan: one recipe, how many items, and choices for intermediates.</summary>
public sealed record PlanRequest(uint RecipeId, int Amount, bool UseOwnedIntermediates, IReadOnlyDictionary<uint, uint> Choices, int Version);

public sealed class PlanNode
{
    public uint ItemId;
    public string Name = string.Empty;
    public uint Icon;
    /// <summary>How many of this item the parent needs.</summary>
    public int Need;
    public int Have;
    /// <summary>Owned copies used instead of crafting (only with "use what I have").</summary>
    public int FromStock;
    public int Crafts;
    public int Yield = 1;
    public RecipeInfo? Recipe;
    public int RecipeCount;
    public bool Cycle;
    public List<PlanNode> Children = new();
    public bool IsRaw => Recipe == null;
}

public sealed class RawLine
{
    public uint ItemId;
    public string Name = string.Empty;
    public uint Icon;
    public int Need;
    public int Have;
    public int Missing => Math.Max(0, Need - Have);
    public bool Crystal;
    public bool Vendor;
    public uint VendorPrice;
}

public sealed record CraftStep(uint RecipeId, uint ItemId, string Name, string Job, int Level, int Crafts, int Makes, int Depth);

public sealed class Plan
{
    public PlanRequest Request = null!;
    public PlanNode Root = null!;
    public List<RawLine> Raw = new();
    /// <summary>Crafts in order: deepest intermediates first, the final item last.</summary>
    public List<CraftStep> Steps = new();
    public int MissingCount => Raw.Count(r => r.Missing > 0);
    public bool Ready => MissingCount == 0;
    public string Title => $"{Request.Amount}x {Root.Name}";

    public string ToText()
    {
        var sb = new StringBuilder();
        sb.AppendLine($"CraftPlanner: {Title} ({Root.Recipe?.Job})");
        sb.AppendLine();
        sb.AppendLine("Raw materials (need / have / missing):");
        foreach (var r in Raw)
            sb.AppendLine($"  {r.Name}: {r.Need} / {r.Have} / {r.Missing}{(r.Missing > 0 && r.Vendor ? $"  (sold by vendors, ~{r.VendorPrice} gil)" : "")}");
        sb.AppendLine();
        sb.AppendLine("Crafting order:");
        foreach (var s in Steps)
            sb.AppendLine($"  {s.Job}: {s.Name} x{s.Crafts} craft{(s.Crafts == 1 ? "" : "s")} (makes {s.Makes})");
        return sb.ToString();
    }
}

/// <summary>Pure recipe-tree maths. Uses only the read-only RecipeDb and a count snapshot, so it runs on any thread.</summary>
public static class Planner
{
    private const int MaxDepth = 16;

    /// <summary>Picks the recipe for an item: the user's choice if valid, else the first one.</summary>
    public static RecipeInfo? Choose(RecipeDb db, uint itemId, IReadOnlyDictionary<uint, uint> choices)
    {
        var list = db.RecipesFor(itemId);
        if (list.Count == 0) return null;
        if (choices.TryGetValue(itemId, out var rid))
            foreach (var r in list)
                if (r.RecipeId == rid) return r;
        return list[0];
    }

    /// <summary>Every item id in the tree (for counting), ignoring stock.</summary>
    public static HashSet<uint> CollectItems(RecipeDb db, PlanRequest req)
    {
        var set = new HashSet<uint>();
        var root = db.Recipe(req.RecipeId);
        if (root == null) return set;
        var path = new HashSet<uint>();
        void Walk(uint item, RecipeInfo? recipe, int depth)
        {
            if (!set.Add(item) && recipe == null) return;
            if (recipe == null || depth > MaxDepth || !path.Add(item)) return;
            foreach (var ing in recipe.Ingredients)
                Walk(ing.ItemId, Choose(db, ing.ItemId, req.Choices), depth + 1);
            path.Remove(item);
        }
        Walk(root.ItemId, root, 0);
        return set;
    }

    public static Plan? Build(RecipeDb db, PlanRequest req, IReadOnlyDictionary<uint, int> counts)
    {
        var rootRecipe = db.Recipe(req.RecipeId);
        if (rootRecipe == null) return null;

        var stock = counts.ToDictionary(kv => kv.Key, kv => kv.Value);
        var rawNeed = new Dictionary<uint, int>();
        var rawOrder = new List<uint>();
        var steps = new Dictionary<uint, (RecipeInfo R, int Crafts, int Depth)>();
        var path = new HashSet<uint>();

        PlanNode Expand(uint itemId, int need, RecipeInfo? forced, int depth, bool isRoot)
        {
            var info = db.Item(itemId);
            var node = new PlanNode
            {
                ItemId = itemId, Name = info.Name, Icon = info.Icon, Need = need,
                Have = counts.GetValueOrDefault(itemId), RecipeCount = db.RecipesFor(itemId).Count,
            };
            var recipe = forced ?? Choose(db, itemId, req.Choices);
            var cycle = recipe != null && (path.Contains(itemId) || depth > MaxDepth);
            if (recipe == null || cycle)
            {
                node.Cycle = cycle;
                if (!rawNeed.ContainsKey(itemId)) rawOrder.Add(itemId);
                rawNeed[itemId] = rawNeed.GetValueOrDefault(itemId) + need;
                return node;
            }

            node.Recipe = recipe;
            node.Yield = Math.Max(1, recipe.Yield);
            var toMake = need;
            if (!isRoot && req.UseOwnedIntermediates)
            {
                var take = Math.Min(stock.GetValueOrDefault(itemId), toMake);
                if (take > 0)
                {
                    stock[itemId] -= take;
                    node.FromStock = take;
                    toMake -= take;
                }
            }
            node.Crafts = (toMake + node.Yield - 1) / node.Yield;
            if (node.Crafts == 0) return node;

            var prev = steps.GetValueOrDefault(recipe.RecipeId);
            steps[recipe.RecipeId] = (recipe, prev.Crafts + node.Crafts, Math.Max(prev.R == null ? 0 : prev.Depth, depth));

            path.Add(itemId);
            foreach (var ing in recipe.Ingredients)
                node.Children.Add(Expand(ing.ItemId, node.Crafts * ing.Amount, null, depth + 1, false));
            path.Remove(itemId);
            return node;
        }

        var root = Expand(rootRecipe.ItemId, Math.Max(1, req.Amount), rootRecipe, 0, true);

        var plan = new Plan { Request = req, Root = root };
        foreach (var id in rawOrder)
        {
            var info = db.Item(id);
            plan.Raw.Add(new RawLine
            {
                ItemId = id, Name = info.Name, Icon = info.Icon, Need = rawNeed[id], Have = counts.GetValueOrDefault(id),
                Crystal = RecipeDb.IsCrystal(id), Vendor = info.SoldByVendor, VendorPrice = info.VendorPrice,
            });
        }
        // Crystals last, the rest by name.
        plan.Raw = plan.Raw.OrderBy(r => r.Crystal).ThenBy(r => r.Name, StringComparer.OrdinalIgnoreCase).ToList();

        plan.Steps = steps.Values
            .OrderByDescending(s => s.Depth)
            .Select(s => new CraftStep(s.R.RecipeId, s.R.ItemId, db.Item(s.R.ItemId).Name, s.R.Job, s.R.Level, s.Crafts,
                s.Crafts * Math.Max(1, s.R.Yield), s.Depth))
            .ToList();
        return plan;
    }
}
