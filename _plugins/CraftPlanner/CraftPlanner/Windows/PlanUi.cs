using System;
using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using CraftPlanner.Data;
using CraftPlanner.Planning;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface.Textures;
using Dalamud.Interface.Utility.Raii;

namespace CraftPlanner.Windows;

/// <summary>Drawing shared by the CraftPlanner window and the phone app.</summary>
public sealed class PlanUi
{
    private static readonly Vector4 Grey = new(0.7f, 0.72f, 0.78f, 1f);
    private static readonly Vector4 Red = new(1f, 0.5f, 0.45f, 1f);
    private static readonly Vector4 Green = new(0.5f, 0.9f, 0.55f, 1f);
    private static readonly Vector4 Copper = new(0.85f, 0.55f, 0.3f, 1f);

    private readonly Plugin plugin;
    private string query = string.Empty;
    private string lastQuery = "\0";
    private List<Craftable> results = new();
    private DateTime copiedAt = DateTime.MinValue;

    public PlanUi(Plugin plugin) => this.plugin = plugin;

    private Configuration Config => plugin.Config;

    // ------------------------------------------------------------------ picking

    public void SetQuery(string text)
    {
        query = text;
        lastQuery = "\0";
        if (!plugin.Db.Ready) return;
        var exact = plugin.Db.Craftables.FirstOrDefault(c => c.Name.Equals(text, StringComparison.OrdinalIgnoreCase));
        if (exact != null) Select(exact);
    }

    private void Select(Craftable c)
    {
        if (plugin.Db.Recipe(Config.RecipeId)?.ItemId == c.ItemId) return;
        Config.RecipeId = c.Recipes[0].RecipeId;
        Config.Save();
        plugin.Phone.ClearFarmResult();
        plugin.Plans.Refresh();
    }

    private void DrawPicker(int maxResults, float listHeight)
    {
        if (!plugin.Db.Ready)
        {
            ImGui.TextColored(Grey, plugin.Db.Error is { } err ? $"Couldn't read recipes: {err}" : "Reading recipes...");
            return;
        }
        ImGui.SetNextItemWidth(-1);
        ImGui.InputTextWithHint("##cpsearch", $"Search {plugin.Db.Craftables.Count} craftable items", ref query, 80);
        var q = query.Trim();
        if (q != lastQuery)
        {
            lastQuery = q;
            results = q.Length < 2
                ? new List<Craftable>()
                : plugin.Db.Craftables.Where(c => c.Name.Contains(q, StringComparison.OrdinalIgnoreCase))
                    .OrderBy(c => !c.Name.StartsWith(q, StringComparison.OrdinalIgnoreCase))
                    .Take(maxResults + 1).ToList();
        }
        if (results.Count == 0) return;

        using (var child = ImRaii.Child("##cpresults", new Vector2(-1, listHeight), true))
        {
            if (child)
            {
                var currentItem = plugin.Db.Recipe(Config.RecipeId)?.ItemId ?? 0;
                foreach (var c in results.Take(maxResults))
                {
                    Icon(c.Icon);
                    ImGui.SameLine();
                    if (ImGui.Selectable($"{c.Name}##r{c.ItemId}", c.ItemId == currentItem))
                    {
                        Select(c);
                        query = string.Empty;
                    }
                }
                if (results.Count > maxResults) ImGui.TextDisabled("Keep typing to narrow it down...");
            }
        }
    }

    private void DrawSettingsRow(float width)
    {
        var recipe = plugin.Db.Recipe(Config.RecipeId);
        if (recipe == null) return;
        var item = plugin.Db.Item(recipe.ItemId);

        Icon(item.Icon, 1.6f);
        ImGui.SameLine();
        ImGui.TextColored(Copper, item.Name);

        var amount = Config.Amount;
        ImGui.SetNextItemWidth(Math.Min(width * 0.45f, 160 * ImGui.GetIO().FontGlobalScale));
        if (ImGui.InputInt("How many##cpamount", ref amount, 1, 10))
        {
            Config.Amount = Math.Clamp(amount, 1, 9999);
            Config.Save();
            plugin.Phone.ClearFarmResult();
            plugin.Plans.Refresh();
        }

        var recipes = plugin.Db.RecipesFor(recipe.ItemId);
        if (recipes.Count > 1)
        {
            ImGui.SetNextItemWidth(Math.Min(width * 0.6f, 240 * ImGui.GetIO().FontGlobalScale));
            using var combo = ImRaii.Combo("Job##cpjob", RecipeLabel(recipe));
            if (combo)
            {
                foreach (var r in recipes)
                {
                    if (ImGui.Selectable($"{RecipeLabel(r)}##j{r.RecipeId}", r.RecipeId == recipe.RecipeId) && r.RecipeId != recipe.RecipeId)
                    {
                        Config.RecipeId = r.RecipeId;
                        Config.Save();
                        plugin.Plans.Refresh();
                    }
                }
            }
        }
        else ImGui.TextColored(Grey, RecipeLabel(recipe));

        var useOwned = Config.UseOwnedIntermediates;
        if (ImGui.Checkbox("Use what I have of intermediate crafts", ref useOwned))
        {
            Config.UseOwnedIntermediates = useOwned;
            Config.Save();
            plugin.Plans.Refresh();
        }
        if (ImGui.IsItemHovered())
            ImGui.SetTooltip("If you already own some of the in-between items (ingots, cloth, ...),\nuse those instead of crafting them again.");
    }

    private static string RecipeLabel(RecipeInfo r) =>
        $"{r.Job}{(r.Level > 0 ? $" (Lv {r.Level})" : "")}{(r.Yield > 1 ? $", makes {r.Yield} each" : "")}";

    // ------------------------------------------------------------------ status and actions

    private void DrawStatus(Plan? plan)
    {
        if (plan == null)
        {
            ImGui.TextColored(Grey, plugin.Plans.Busy ? "Working out the recipe tree..." : "Search for something to craft.");
            return;
        }
        if (plan.Ready) ImGui.TextColored(Green, $"Materials ready for {plan.Title}!");
        else ImGui.TextColored(Red, $"Missing {plan.MissingCount} material{(plan.MissingCount == 1 ? "" : "s")} for {plan.Title}");
    }

    private void DrawActions(Plan plan, float width)
    {
        var phone = plugin.Phone;
        var art = plugin.Artisan;
        var sp = ImGui.GetStyle().ItemSpacing.X;
        var half = (width - sp) / 2;

        if (!plan.Ready)
        {
            using (ImRaii.Disabled(!phone.Available))
            {
                if (ImGui.Button("Add missing to farm list", new Vector2(half, 0))) phone.RequestAddMissing();
            }
            if (!phone.Available && ImGui.IsItemHovered(ImGuiHoveredFlags.AllowWhenDisabled))
                ImGui.SetTooltip("Needs PocketPhone. Without it, use \"Copy as text\".");
            ImGui.SameLine();
            using (ImRaii.Disabled(!phone.Available || phone.FarmRunning))
            {
                if (ImGui.Button(phone.FarmRunning ? "Farming..." : "Start farming", new Vector2(half, 0))) phone.RequestRunFarm();
            }
            if (ImGui.IsItemHovered(ImGuiHoveredFlags.AllowWhenDisabled))
                ImGui.SetTooltip("Starts the phone's Farm list (everything on it, not just this plan).");
        }
        else if (art.Running)
        {
            if (ImGui.Button("Stop crafting", new Vector2(width, 0))) art.RequestStop();
        }
        else if (art.Available)
        {
            if (ImGui.Button($"Craft with Artisan ({plan.Steps.Count} step{(plan.Steps.Count == 1 ? "" : "s")})", new Vector2(width, 0)))
                art.RequestStart();
            if (ImGui.IsItemHovered())
                ImGui.SetTooltip("Re-checks your bags, then asks Artisan to craft the in-between items first and the final item last,\none recipe at a time. You need each job unlocked at the recipe level.");
        }
        else
        {
            ImGui.TextColored(Grey, "Artisan isn't loaded: start the crafts by hand (see Crafting order).");
        }

        if (ImGui.Button(DateTime.Now - copiedAt < TimeSpan.FromSeconds(2) ? "Copied!" : "Copy as text", new Vector2(width, 0)))
        {
            ImGui.SetClipboardText(plan.ToText());
            copiedAt = DateTime.Now;
        }

        if (art.Status.Length > 0) ImGui.TextWrapped(art.Status);
        if (phone.FarmMessage.Length > 0) ImGui.TextWrapped(phone.FarmMessage);

        var buy = phone.NotFarmable.Where(r => plan.Raw.Any(p => p.ItemId == r.ItemId && p.Missing > 0)).ToList();
        if (buy.Count > 0)
        {
            ImGui.TextColored(Copper, "Buy these (the phone can't farm them):");
            foreach (var r in buy)
            {
                var now = plan.Raw.First(p => p.ItemId == r.ItemId);
                Icon(r.Icon);
                ImGui.SameLine();
                ImGui.TextUnformatted($"{r.Name} x{now.Missing}");
                ImGui.SameLine();
                ImGui.TextColored(Grey, r.Vendor ? $"NPC vendors, ~{r.VendorPrice} gil each" : "not farmable: buy or get elsewhere");
            }
        }
    }

    // ------------------------------------------------------------------ lists

    private void DrawMaterials(Plan plan, bool compact)
    {
        var flags = ImGuiTableFlags.RowBg | ImGuiTableFlags.BordersInnerH | ImGuiTableFlags.SizingStretchProp;
        using var table = ImRaii.Table("##cpraw", compact ? 2 : 5, flags);
        if (!table) return;
        ImGui.TableSetupColumn("Material", ImGuiTableColumnFlags.WidthStretch, 3f);
        if (compact)
        {
            ImGui.TableSetupColumn("Have / need", ImGuiTableColumnFlags.WidthStretch, 1.2f);
        }
        else
        {
            ImGui.TableSetupColumn("Need", ImGuiTableColumnFlags.WidthStretch, 0.7f);
            ImGui.TableSetupColumn("Have", ImGuiTableColumnFlags.WidthStretch, 0.7f);
            ImGui.TableSetupColumn("Missing", ImGuiTableColumnFlags.WidthStretch, 0.7f);
            ImGui.TableSetupColumn("Notes", ImGuiTableColumnFlags.WidthStretch, 2f);
        }
        ImGui.TableHeadersRow();
        foreach (var r in plan.Raw)
        {
            ImGui.TableNextRow();
            ImGui.TableNextColumn();
            Icon(r.Icon);
            ImGui.SameLine();
            ImGui.TextUnformatted(r.Name);
            var col = r.Missing > 0 ? Red : Green;
            if (compact)
            {
                ImGui.TableNextColumn();
                ImGui.TextColored(col, $"{r.Have}/{r.Need}");
                continue;
            }
            ImGui.TableNextColumn();
            ImGui.TextUnformatted(r.Need.ToString());
            ImGui.TableNextColumn();
            ImGui.TextUnformatted(r.Have.ToString());
            ImGui.TableNextColumn();
            ImGui.TextColored(col, r.Missing > 0 ? r.Missing.ToString() : "-");
            ImGui.TableNextColumn();
            if (r.Crystal) ImGui.TextColored(Grey, "crystal");
            else if (r.Vendor) ImGui.TextColored(Grey, $"also sold by NPC vendors (~{r.VendorPrice} gil)");
        }
    }

    private void DrawTree(Plan plan)
    {
        DrawNode(plan.Root, true);
    }

    private void DrawNode(PlanNode n, bool root)
    {
        var flags = ImGuiTreeNodeFlags.SpanAvailWidth;
        if (n.Children.Count == 0) flags |= ImGuiTreeNodeFlags.Leaf | ImGuiTreeNodeFlags.NoTreePushOnOpen;
        if (root) flags |= ImGuiTreeNodeFlags.DefaultOpen;

        Icon(n.Icon);
        ImGui.SameLine();
        var open = ImGui.TreeNodeEx($"{n.Name}##n", flags);
        ImGui.SameLine();
        if (n.IsRaw)
        {
            var missing = Math.Max(0, n.Need - n.Have);
            ImGui.TextColored(Grey, $"need {n.Need}, have {n.Have}");
            if (n.Cycle) { ImGui.SameLine(); ImGui.TextColored(Red, "(loops back, treated as a material)"); }
            else if (missing > 0) { ImGui.SameLine(); ImGui.TextColored(Red, $"(missing {missing})"); }
        }
        else
        {
            var text = $"need {n.Need}";
            if (n.FromStock > 0) text += $", using {n.FromStock} you have";
            text += n.Crafts > 0
                ? $", {n.Crafts} craft{(n.Crafts == 1 ? "" : "s")}{(n.Yield > 1 ? $" (x{n.Yield} each)" : "")} as {n.Recipe!.Job}"
                : ", nothing to craft";
            ImGui.TextColored(n.Crafts > 0 ? Copper : Green, text);
            if (!root && n.RecipeCount > 1) DrawChoice(n);
        }

        if (open && n.Children.Count > 0)
        {
            for (var i = 0; i < n.Children.Count; i++)
            {
                using var id = ImRaii.PushId(i);
                DrawNode(n.Children[i], false);
            }
            ImGui.TreePop();
        }
    }

    private void DrawChoice(PlanNode n)
    {
        ImGui.SameLine();
        ImGui.SetNextItemWidth(130 * ImGui.GetIO().FontGlobalScale);
        using var combo = ImRaii.Combo("##choice", n.Recipe!.Job);
        if (!combo) return;
        foreach (var r in plugin.Db.RecipesFor(n.ItemId))
        {
            if (!ImGui.Selectable($"{RecipeLabel(r)}##c{r.RecipeId}", r.RecipeId == n.Recipe.RecipeId) || r.RecipeId == n.Recipe.RecipeId) continue;
            Config.RecipeChoice[n.ItemId] = r.RecipeId;
            Config.Save();
            plugin.Plans.Refresh();
        }
    }

    private static void DrawSteps(Plan plan)
    {
        var i = 0;
        foreach (var s in plan.Steps)
        {
            i++;
            ImGui.TextUnformatted($"{i}. {s.Name}");
            ImGui.SameLine();
            ImGui.TextColored(Grey, $"{s.Job}{(s.Level > 0 ? $" Lv {s.Level}" : "")}: {s.Crafts} craft{(s.Crafts == 1 ? "" : "s")}, makes {s.Makes}");
        }
    }

    // ------------------------------------------------------------------ layouts

    /// <summary>Main window.</summary>
    public void DrawFull()
    {
        var width = ImGui.GetContentRegionAvail().X;
        DrawPicker(40, 180 * ImGui.GetIO().FontGlobalScale);
        ImGui.Spacing();
        DrawSettingsRow(width);
        ImGui.Separator();
        var plan = plugin.Plans.Current;
        DrawStatus(plan);
        if (plan == null) return;
        DrawActions(plan, Math.Min(width, 520 * ImGui.GetIO().FontGlobalScale));
        ImGui.Spacing();

        using var tabs = ImRaii.TabBar("##cptabs");
        if (!tabs) return;
        using (var t = ImRaii.TabItem("Raw materials"))
        {
            if (t)
            {
                DrawMaterials(plan, false);
                ImGui.Spacing();
                ImGui.TextColored(Grey, "Counts your bags and crystals (NQ + HQ). Retainers, saddlebags and the armoury chest aren't counted.");
            }
        }
        using (var t = ImRaii.TabItem("Recipe tree"))
            if (t) DrawTree(plan);
        using (var t = ImRaii.TabItem("Crafting order"))
            if (t) DrawSteps(plan);
    }

    /// <summary>Phone app.</summary>
    public void DrawCompact(float scale)
    {
        var width = ImGui.GetContentRegionAvail().X;
        ImGui.TextColored(Grey, "CRAFT");
        DrawPicker(8, 150 * scale);
        DrawSettingsRow(width);
        ImGui.Spacing();
        var plan = plugin.Plans.Current;
        DrawStatus(plan);
        if (plan != null)
        {
            DrawActions(plan, width);
            ImGui.Spacing();
            ImGui.TextColored(Grey, "MATERIALS");
            DrawMaterials(plan, true);
        }
        ImGui.Spacing();
        if (ImGui.Button("Open CraftPlanner", new Vector2(width, 0))) plugin.OpenMainWindow();
    }

    private static void Icon(uint icon, float lines = 1f)
    {
        var sz = ImGui.GetTextLineHeight() * lines;
        if (icon == 0) { ImGui.Dummy(new Vector2(sz)); return; }
        var wrap = Plugin.TextureProvider.GetFromGameIcon(new GameIconLookup(icon)).GetWrapOrEmpty();
        ImGui.Image(wrap.Handle, new Vector2(sz));
    }
}
