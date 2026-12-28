using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Lumina.Excel.Sheets;

namespace CraftPlanner.Data;

public sealed record ItemInfo(uint Id, string Name, uint Icon, uint VendorPrice, bool SoldByVendor);

public sealed record Ingredient(uint ItemId, int Amount);

public sealed record RecipeInfo(uint RecipeId, uint ItemId, int Yield, uint CraftTypeId, string Job, int Level, IReadOnlyList<Ingredient> Ingredients);

public sealed record Craftable(uint ItemId, string Name, uint Icon, IReadOnlyList<RecipeInfo> Recipes);

/// <summary>
/// Every recipe in the game, read once from Lumina on a background task. After loading, everything here is
/// read-only, so it can be used from any thread.
/// </summary>
public sealed class RecipeDb
{
    private readonly Task loader;
    private Dictionary<uint, List<RecipeInfo>> byItem = new();
    private Dictionary<uint, RecipeInfo> byId = new();
    private Dictionary<uint, ItemInfo> items = new();
    private List<Craftable> craftables = new();

    public bool Ready { get; private set; }
    public string? Error { get; private set; }

    public RecipeDb(CancellationToken token)
    {
        loader = Task.Run(() =>
        {
            try { Load(token); }
            catch (OperationCanceledException) { }
            catch (Exception e)
            {
                Error = e.Message;
                Plugin.Log.Error(e, "Loading recipes failed");
            }
        }, token);
    }

    public IReadOnlyList<Craftable> Craftables => craftables;

    public IReadOnlyList<RecipeInfo> RecipesFor(uint itemId) =>
        byItem.TryGetValue(itemId, out var l) ? l : Array.Empty<RecipeInfo>();

    public RecipeInfo? Recipe(uint recipeId) => byId.GetValueOrDefault(recipeId);

    public ItemInfo Item(uint itemId) =>
        items.TryGetValue(itemId, out var i) ? i : new ItemInfo(itemId, $"Item {itemId}", 0, 0, false);

    public static bool IsCrystal(uint itemId) => itemId is >= 2 and <= 19;

    private void Load(CancellationToken token)
    {
        var started = DateTime.Now;
        var dm = Plugin.DataManager;
        var itemSheet = dm.GetExcelSheet<Item>();
        var jobs = new Dictionary<uint, string>();
        foreach (var ct in dm.GetExcelSheet<CraftType>()) jobs[ct.RowId] = JobName(ct.RowId, ct.Name.ExtractText());

        var vendor = new HashSet<uint>();
        foreach (var row in dm.GetSubrowExcelSheet<GilShopItem>())
            foreach (var s in row)
                if (s.Item.RowId != 0) vendor.Add(s.Item.RowId);
        token.ThrowIfCancellationRequested();

        var newItems = new Dictionary<uint, ItemInfo>();
        ItemInfo Info(uint id)
        {
            if (newItems.TryGetValue(id, out var i)) return i;
            if (itemSheet.TryGetRow(id, out var it))
            {
                var name = it.Name.ExtractText();
                i = new ItemInfo(id, name.Length > 0 ? name : $"Item {id}", it.Icon, it.PriceMid, vendor.Contains(id));
            }
            else i = new ItemInfo(id, $"Item {id}", 0, 0, false);
            newItems[id] = i;
            return i;
        }

        var newByItem = new Dictionary<uint, List<RecipeInfo>>();
        var newById = new Dictionary<uint, RecipeInfo>();
        foreach (var r in dm.GetExcelSheet<Recipe>())
        {
            var result = r.ItemResult.RowId;
            if (result == 0 || r.AmountResult == 0) continue;
            var ings = new List<Ingredient>();
            for (var i = 0; i < r.Ingredient.Count && i < r.AmountIngredient.Count; i++)
            {
                var id = r.Ingredient[i].RowId;
                var amt = r.AmountIngredient[i];
                if (id == 0 || id == uint.MaxValue || amt == 0) continue;
                if (!itemSheet.HasRow(id)) continue;
                ings.Add(new Ingredient(id, amt));
                Info(id);
            }
            if (ings.Count == 0) continue;
            var info = Info(result);
            if (info.Name.StartsWith("Item ", StringComparison.Ordinal)) continue;
            var level = r.RecipeLevelTable.ValueNullable?.ClassJobLevel ?? 0;
            var rec = new RecipeInfo(r.RowId, result, r.AmountResult, r.CraftType.RowId,
                jobs.GetValueOrDefault(r.CraftType.RowId, "Crafter"), level, ings);
            newById[r.RowId] = rec;
            if (!newByItem.TryGetValue(result, out var list)) newByItem[result] = list = new List<RecipeInfo>();
            list.Add(rec);
        }
        token.ThrowIfCancellationRequested();

        var newCraftables = newByItem
            .Select(kv => new Craftable(kv.Key, newItems[kv.Key].Name, newItems[kv.Key].Icon, kv.Value))
            .OrderBy(c => c.Name, StringComparer.OrdinalIgnoreCase)
            .ToList();

        items = newItems;
        byItem = newByItem;
        byId = newById;
        craftables = newCraftables;
        Ready = true;
        Plugin.Log.Information($"CraftPlanner: loaded {newById.Count} recipes for {newCraftables.Count} items in {(DateTime.Now - started).TotalMilliseconds:0} ms");
    }

    private static string JobName(uint craftType, string fallback) => craftType switch
    {
        0 => "Carpenter",
        1 => "Blacksmith",
        2 => "Armorer",
        3 => "Goldsmith",
        4 => "Leatherworker",
        5 => "Weaver",
        6 => "Alchemist",
        7 => "Culinarian",
        _ => fallback.Length > 0 ? fallback : "Crafter",
    };

    public void Wait() { try { loader.Wait(2000); } catch { /* cancelled */ } }
}
