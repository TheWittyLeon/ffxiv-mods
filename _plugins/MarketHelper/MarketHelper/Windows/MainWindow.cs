using System;
using System.Linq;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface.Utility;
using Dalamud.Interface.Utility.Raii;
using Dalamud.Interface.Windowing;

namespace MarketHelper.Windows;

public sealed class MainWindow : Window
{
    private readonly Plugin plugin;
    private bool focusSettings;
    private bool onlyProblems;

    public MainWindow(Plugin plugin) : base("MarketHelper##main")
    {
        this.plugin = plugin;
        SizeConstraints = new WindowSizeConstraints { MinimumSize = new Vector2(560, 360), MaximumSize = new Vector2(4000, 4000) };
        Size = new Vector2(780, 520);
        SizeCondition = ImGuiCond.FirstUseEver;
    }

    public void OpenSettings()
    {
        IsOpen = true;
        focusSettings = true;
    }

    public override void Draw()
    {
        ImGui.TextColored(Ui.Gold, Plugin.Disclaimer);
        DrawToolbar(plugin);
        ImGui.Separator();

        using var tabs = ImRaii.TabBar("##tabs");
        if (!tabs) return;
        using (var t = ImRaii.TabItem($"My listings ({plugin.UndercutCount} undercut)###listings"))
            if (t) DrawListings();
        using (var t = ImRaii.TabItem("Worth listing###sell"))
            if (t) DrawSell();
        var flags = focusSettings ? ImGuiTabItemFlags.SetSelected : ImGuiTabItemFlags.None;
        using (var t = ImRaii.TabItem("Settings###settings", flags))
        {
            focusSettings = false;
            if (t) DrawSettings();
        }
    }

    /// <summary>Compare-against picker, refresh button and status. Shared with the phone app.</summary>
    public static void DrawToolbar(Plugin plugin, float width = 0)
    {
        var scope = plugin.Scope;
        var label = scope.Length == 0 ? "Log in first" : string.IsNullOrWhiteSpace(plugin.Config.Scope) ? $"{scope} (home world)" : scope;
        ImGui.SetNextItemWidth(width > 0 ? width * 0.55f : 220 * ImGuiHelpers.GlobalScale);
        using (var combo = ImRaii.Combo("##scope", label))
        {
            if (combo)
            {
                if (plugin.HomeWorld.Length > 0 && ImGui.Selectable($"{plugin.HomeWorld} (home world)", string.IsNullOrWhiteSpace(plugin.Config.Scope)))
                    SetScope(plugin, string.Empty);
                if (plugin.DataCentre.Length > 0 && ImGui.Selectable($"{plugin.DataCentre} (whole data centre)", plugin.Config.Scope == plugin.DataCentre))
                    SetScope(plugin, plugin.DataCentre);
                foreach (var w in plugin.DcWorlds)
                    if (ImGui.Selectable(w, plugin.Config.Scope == w)) SetScope(plugin, w);
            }
        }
        if (ImGui.IsItemHovered())
            ImGui.SetTooltip("Which market to compare with. Your listings sell on your home world, so that's the best\n" +
                             "choice for undercut checks. A whole data centre shows the cheapest price anywhere on it.");
        ImGui.SameLine();
        using (ImRaii.Disabled(!plugin.CanRefreshNow || scope.Length == 0))
            if (ImGui.Button("Refresh prices")) plugin.RefreshNow();
        if (ImGui.IsItemHovered(ImGuiHoveredFlags.AllowWhenDisabled))
            ImGui.SetTooltip("Fetch current prices from Universalis (only item numbers and the world name are sent).\n" +
                             "Also refreshes by itself every 15 minutes while this window or the phone app is open.");
        var pending = plugin.Prices.Pending;
        ImGui.TextColored(Ui.Grey, pending > 0 ? $"{plugin.Prices.Status} ({pending} waiting)" : plugin.Prices.Status);
    }

    private static void SetScope(Plugin plugin, string scope)
    {
        plugin.Config.Scope = scope;
        plugin.Config.Save();
        plugin.MarkDirty();
    }

    private void DrawListings()
    {
        var c = plugin.Config;
        if (c.Retainers.All(r => r.ListingsSeen == DateTime.MinValue))
        {
            ImGui.TextWrapped("No listings seen yet. Talk to a retainer bell, pick a retainer and open \"Sell items in your inventory on the market\". " +
                              "MarketHelper only reads what the game shows you and remembers it here.");
            return;
        }
        ImGui.Checkbox("Only show listings that need a look", ref onlyProblems);

        using var child = ImRaii.Child("##listings", Vector2.Zero);
        foreach (var r in c.Retainers.Where(r => r.ListingsSeen != DateTime.MinValue).OrderBy(r => r.Name))
        {
            var advices = plugin.ListingAdvices.Where(a => a.Retainer == r).ToList();
            var under = advices.Count(a => a.State == ListingState.Undercut);
            var header = $"{(r.Name.Length > 0 ? r.Name : "Retainer")}  -  {r.Listings.Count} listing{(r.Listings.Count == 1 ? "" : "s")}" +
                         $"{(under > 0 ? $", {under} undercut" : "")}  -  last seen {Ui.Ago(r.ListingsSeen)}###ret{r.RetainerId}";
            if (!ImGui.CollapsingHeader(header, ImGuiTreeNodeFlags.DefaultOpen)) continue;
            if ((DateTime.Now - r.ListingsSeen).TotalHours >= 12)
                ImGui.TextColored(Ui.Orange, "This was a while ago: open this retainer's sell list again to update it.");

            var shown = onlyProblems ? advices.Where(a => a.State == ListingState.Undercut || a.Overpriced).ToList() : advices;
            if (shown.Count == 0) { ImGui.TextColored(Ui.Green, "Nothing to do here."); continue; }

            using var table = ImRaii.Table($"##t{r.RetainerId}", 5, ImGuiTableFlags.RowBg | ImGuiTableFlags.BordersInnerH | ImGuiTableFlags.Resizable);
            if (!table) continue;
            var s = ImGuiHelpers.GlobalScale;
            ImGui.TableSetupColumn("Item", ImGuiTableColumnFlags.WidthStretch, 1.2f);
            ImGui.TableSetupColumn("Qty", ImGuiTableColumnFlags.WidthFixed, 40 * s);
            ImGui.TableSetupColumn("Your price", ImGuiTableColumnFlags.WidthFixed, 85 * s);
            ImGui.TableSetupColumn("Lowest other", ImGuiTableColumnFlags.WidthFixed, 95 * s);
            ImGui.TableSetupColumn("Advice", ImGuiTableColumnFlags.WidthStretch, 2f);
            ImGui.TableHeadersRow();
            foreach (var a in shown)
            {
                ImGui.TableNextRow();
                ImGui.TableNextColumn();
                Ui.ItemIcon(a.Listing.ItemId, ImGui.GetTextLineHeight());
                ImGui.SameLine();
                ImGui.TextUnformatted(Ui.ItemLabel(a.Listing.ItemId, a.Listing.Hq));
                ImGui.TableNextColumn();
                ImGui.TextUnformatted(a.Listing.Quantity.ToString());
                ImGui.TableNextColumn();
                ImGui.TextUnformatted(Advisor.Gil(a.Listing.UnitPrice));
                ImGui.TableNextColumn();
                ImGui.TextUnformatted(a.LowestOther > 0 ? Advisor.Gil(a.LowestOther) : "-");
                ImGui.TableNextColumn();
                ImGui.TextColored(Ui.StateColour(a), Ui.StateWord(a));
                ImGui.SameLine();
                ImGui.TextWrapped(a.Text);
            }
        }
    }

    private void DrawSell()
    {
        var c = plugin.Config;
        ImGui.TextWrapped("Things you own that sell on the market board, most valuable (and fastest selling) first. " +
                          "Prices are the cheapest current listing of the same quality, else the recent average sale.");
        var min = c.MinStackValue;
        ImGui.SetNextItemWidth(120 * ImGuiHelpers.GlobalScale);
        if (ImGui.InputInt("Hide stacks worth less than (gil)", ref min, 500, 5000)) { c.MinStackValue = Math.Clamp(min, 0, 100_000_000); c.Save(); }

        var rows = plugin.SellAdvices.Where(x => x.NoData || x.Total >= c.MinStackValue).ToList();
        var priced = rows.Where(x => !x.NoData && x.EachPrice > 0).ToList();
        var waiting = plugin.SellAdvices.Count(x => x.NoData);
        if (waiting > 0) ImGui.TextColored(Ui.Grey, $"{waiting} item(s) without prices yet (waiting, or not on the market).");
        if (priced.Count == 0)
        {
            ImGui.TextWrapped(c.IncludeRetainerInventories
                ? "Nothing to suggest yet. Your bags are read automatically; retainer bags are read when you open a retainer's inventory."
                : "Nothing to suggest yet.");
            return;
        }

        using var table = ImRaii.Table("##sell", 6, ImGuiTableFlags.RowBg | ImGuiTableFlags.BordersInnerH | ImGuiTableFlags.Resizable | ImGuiTableFlags.ScrollY);
        if (!table) return;
        var s = ImGuiHelpers.GlobalScale;
        ImGui.TableSetupColumn("Item", ImGuiTableColumnFlags.WidthStretch, 1.4f);
        ImGui.TableSetupColumn("Have", ImGuiTableColumnFlags.WidthFixed, 45 * s);
        ImGui.TableSetupColumn("~Each", ImGuiTableColumnFlags.WidthFixed, 75 * s);
        ImGui.TableSetupColumn("~Total", ImGuiTableColumnFlags.WidthFixed, 90 * s);
        ImGui.TableSetupColumn("Sells/day", ImGuiTableColumnFlags.WidthFixed, 65 * s);
        ImGui.TableSetupColumn("Where", ImGuiTableColumnFlags.WidthStretch, 1f);
        ImGui.TableSetupScrollFreeze(0, 1);
        ImGui.TableHeadersRow();
        foreach (var x in priced)
        {
            ImGui.TableNextRow();
            ImGui.TableNextColumn();
            Ui.ItemIcon(x.ItemId, ImGui.GetTextLineHeight());
            ImGui.SameLine();
            ImGui.TextUnformatted(Ui.ItemLabel(x.ItemId, x.Hq));
            if (ImGui.IsItemHovered())
                ImGui.SetTooltip($"Worth listing: ~{Advisor.Gil(x.EachPrice)} gil each, sells ~{x.PerDay:0.#}/day" +
                                 (x.AlreadyListed > 0 ? $"\nYou already have {x.AlreadyListed} of these listed." : ""));
            ImGui.TableNextColumn();
            ImGui.TextUnformatted(x.Quantity.ToString());
            ImGui.TableNextColumn();
            ImGui.TextUnformatted(Advisor.Gil(x.EachPrice));
            ImGui.TableNextColumn();
            ImGui.TextColored(Ui.Gold, Advisor.Gil(x.Total));
            ImGui.TableNextColumn();
            ImGui.TextColored(x.PerDay < 1 ? Ui.Orange : Ui.Grey, x.PerDay.ToString("0.#"));
            ImGui.TableNextColumn();
            ImGui.TextUnformatted(x.Where + (x.AlreadyListed > 0 ? $" ({x.AlreadyListed} listed)" : ""));
        }
    }

    private void DrawSettings()
    {
        var c = plugin.Config;
        var changed = false;
        var b = c.NotifyUndercut;
        if (ImGui.Checkbox("Phone banner when a listing gets undercut (at most once per item per hour)", ref b)) { c.NotifyUndercut = b; changed = true; }
        b = c.IncludeBags;
        if (ImGui.Checkbox("Suggest items from my bags", ref b)) { c.IncludeBags = b; changed = true; }
        b = c.IncludeRetainerInventories;
        if (ImGui.Checkbox("Suggest items from my retainers' bags (read when I open them)", ref b)) { c.IncludeRetainerInventories = b; changed = true; }
        var pct = c.AbovePercent;
        ImGui.SetNextItemWidth(120 * ImGuiHelpers.GlobalScale);
        if (ImGui.SliderInt("Warn when my price is this % above recent sales", ref pct, 5, 200)) { c.AbovePercent = pct; changed = true; }
        if (changed) { c.Save(); plugin.MarkDirty(); }

        ImGui.Spacing();
        ImGui.TextColored(Ui.Grey, "REMEMBERED RETAINERS (stored only on this PC)");
        ulong forget = 0;
        foreach (var r in c.Retainers.OrderBy(r => r.Name))
        {
            using var id = ImRaii.PushId(r.RetainerId.ToString());
            ImGui.TextUnformatted($"{(r.Name.Length > 0 ? r.Name : "Retainer")}: listings seen {Ui.Ago(r.ListingsSeen)}, bags seen {Ui.Ago(r.InventorySeen)}");
            ImGui.SameLine();
            if (ImGui.SmallButton("Forget")) forget = r.RetainerId;
        }
        if (forget != 0) plugin.ForgetRetainer(forget);
        if (c.Retainers.Count == 0) ImGui.TextWrapped("None yet.");

        ImGui.Spacing();
        ImGui.TextWrapped("Prices come from Universalis (universalis.app), which only knows what players with an uploader have seen. " +
                          "Only item numbers and the world or data-centre name are sent; never your character or retainer names. " +
                          Plugin.Disclaimer);
    }
}
