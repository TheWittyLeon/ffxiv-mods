using System;
using System.Linq;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface.Utility;
using Dalamud.Interface.Utility.Raii;
using Dalamud.Interface.Windowing;

namespace NodePlanner;

public sealed class MainWindow : Window
{
    private readonly Plugin plugin;
    private string query = string.Empty;
    private bool openSettings;

    public MainWindow(Plugin plugin) : base("NodePlanner###NodePlannerMain")
    {
        this.plugin = plugin;
        SizeConstraints = new WindowSizeConstraints { MinimumSize = new Vector2(420, 300), MaximumSize = new Vector2(2000, 2000) };
        Size = new Vector2(640, 520);
        SizeCondition = ImGuiCond.FirstUseEver;
    }

    public void OpenSettings()
    {
        IsOpen = true;
        openSettings = true;
    }

    public override void Draw()
    {
        var p = plugin.Planner;
        ImGui.TextColored(Ui.Amber, $"Eorzea time {EorzeaClock.Hhmm((int)EorzeaClock.Minute)}");
        ImGui.SameLine();
        ImGui.TextColored(Ui.Dim, p.PhoneListSeen
            ? $"  ·  Phone Farm list: {p.FarmCount} item(s)"
            : "  ·  Phone not found: showing pinned items only");
        if (p.Data == null) ImGui.TextColored(Ui.Dim, "Reading gathering data...");

        using var bar = ImRaii.TabBar("##np");
        if (!bar) return;
        using (var tab = ImRaii.TabItem("Calendar"))
            if (tab) DrawCalendar();
        using (var tab = ImRaii.TabItem("Pin items"))
            if (tab) DrawPins();
        var flags = openSettings ? ImGuiTabItemFlags.SetSelected : ImGuiTabItemFlags.None;
        openSettings = false;
        using (var tab = ImRaii.TabItem("Settings", flags))
            if (tab) DrawSettings();
    }

    private void DrawCalendar()
    {
        var items = plugin.Planner.Active;
        if (items.Count == 0)
        {
            ImGui.TextWrapped("No timed items to watch. Add timed items to the phone's Farm list, or pin some in the \"Pin items\" tab.");
            return;
        }
        ImGui.TextColored(Ui.Dim, "24-HOUR EORZEA TIMELINE (red line = now, hover a row for details)");
        Ui.Timeline(items, 150 * ImGuiHelpers.GlobalScale, ImGui.GetTextLineHeight() + 4, ImGuiHelpers.GlobalScale);
        ImGui.Spacing();
        ImGui.TextColored(Ui.Dim, "NEXT UP");
        using var child = ImRaii.Child("##nextup", new Vector2(0, 0));
        Ui.NextUp(items, ImGuiHelpers.GlobalScale, compact: false);
    }

    private void DrawPins()
    {
        var cfg = plugin.Config;
        var data = plugin.Planner.Data;
        if (data == null) { ImGui.TextUnformatted("Still reading gathering data..."); return; }

        if (!cfg.IncludePinned)
            ImGui.TextColored(Ui.Amber, "Pinned items are hidden right now (Settings: \"Only Farm list items\").");

        ImGui.TextColored(Ui.Dim, "PINNED");
        if (cfg.Pinned.Count == 0) ImGui.TextColored(Ui.Dim, "Nothing pinned yet.");
        uint unpin = 0;
        foreach (var id in cfg.Pinned)
        {
            using var _ = ImRaii.PushId((int)id);
            if (ImGui.SmallButton("Unpin")) unpin = id;
            ImGui.SameLine();
            ImGui.TextUnformatted(data.ItemById.TryGetValue(id, out var gi) ? gi.Name : $"Item #{id}");
        }
        if (unpin != 0) { cfg.Pinned.Remove(unpin); cfg.Save(); plugin.Planner.Refresh(); }

        ImGui.Spacing();
        ImGui.TextColored(Ui.Dim, "FIND AN ITEM");
        ImGui.SetNextItemWidth(-1);
        ImGui.InputTextWithHint("##npsearch", $"Search {data.Items.Count} gatherable items", ref query, 60);
        var q = query.Trim();
        if (q.Length < 2) { ImGui.TextColored(Ui.Dim, "Type at least 2 letters."); return; }

        using var child = ImRaii.Child("##results", new Vector2(0, 0));
        var shown = 0;
        // Timed items first: they are the ones the calendar can show.
        foreach (var it in data.Items.Where(i => i.Name.Contains(q, StringComparison.OrdinalIgnoreCase)).OrderBy(i => i.Timed ? 0 : 1))
        {
            if (++shown > 40) { ImGui.TextColored(Ui.Dim, "Keep typing to narrow it down..."); break; }
            using var _ = ImRaii.PushId((int)it.Id);
            var icon = Plugin.TextureProvider.GetFromGameIcon(new Dalamud.Interface.Textures.GameIconLookup(it.Icon)).GetWrapOrEmpty();
            ImGui.Image(icon.Handle, new Vector2(ImGui.GetTextLineHeight() + 4));
            ImGui.SameLine();
            var pinned = cfg.Pinned.Contains(it.Id);
            if (!it.Timed)
            {
                ImGui.TextUnformatted(it.Name);
                ImGui.SameLine();
                ImGui.TextColored(Ui.Dim, "(normal node, always up)");
                continue;
            }
            if (ImGui.SmallButton(pinned ? "Unpin" : "Pin"))
            {
                if (pinned) cfg.Pinned.Remove(it.Id); else cfg.Pinned.Add(it.Id);
                cfg.Save();
                plugin.Planner.Refresh();
            }
            ImGui.SameLine();
            ImGui.TextUnformatted(it.Name);
            if (data.Windows.TryGetValue(it.Id, out var w))
            {
                ImGui.SameLine();
                ImGui.TextColored(Ui.Dim, "ET " + string.Join(", ", w.Select(x => $"{EorzeaClock.Hhmm(x.Start)}-{EorzeaClock.Hhmm(x.Start + x.Length)}")));
            }
        }
        if (shown == 0) ImGui.TextColored(Ui.Dim, "No gatherable item matches that.");
    }

    private void DrawSettings()
    {
        var cfg = plugin.Config;
        var changed = false;

        ImGui.TextColored(Ui.Dim, "WHICH ITEMS");
        if (ImGui.RadioButton("Only Farm list items", !cfg.IncludePinned)) { cfg.IncludePinned = false; changed = true; }
        if (ImGui.RadioButton("Farm list and pinned items", cfg.IncludePinned)) { cfg.IncludePinned = true; changed = true; }

        ImGui.Spacing();
        ImGui.TextColored(Ui.Dim, "BANNERS");
        var on = cfg.BannersOn;
        if (ImGui.Checkbox("Show a banner before a node opens", ref on)) { cfg.BannersOn = on; changed = true; }
        var lead = cfg.LeadMinutes;
        ImGui.SetNextItemWidth(200 * ImGuiHelpers.GlobalScale);
        if (ImGui.SliderInt("minutes ahead (real time)", ref lead, 1, 15)) { cfg.LeadMinutes = lead; changed = true; }
        ImGui.TextColored(Ui.Dim, "Without the phone, show banners as:");
        if (ImGui.RadioButton("Pop-up in the corner", cfg.FallbackStyle == BannerStyle.Popup)) { cfg.FallbackStyle = BannerStyle.Popup; changed = true; }
        ImGui.SameLine();
        if (ImGui.RadioButton("Chat message", cfg.FallbackStyle == BannerStyle.Chat)) { cfg.FallbackStyle = BannerStyle.Chat; changed = true; }
        if (ImGui.Button("Test banner")) plugin.SendBanner("Timed node soon", "Test: this is how a NodePlanner banner looks");

        ImGui.Spacing();
        ImGui.TextColored(Ui.Dim, "ITEMS (untick to hide one and stop its banners)");
        if (plugin.Planner.All.Count == 0) ImGui.TextColored(Ui.Dim, "No timed items yet.");
        foreach (var t in plugin.Planner.All)
        {
            using var _ = ImRaii.PushId((int)t.ItemId);
            var en = !cfg.Disabled.Contains(t.ItemId);
            if (ImGui.Checkbox($"{t.Name}  ({t.Zone})", ref en))
            {
                if (en) cfg.Disabled.Remove(t.ItemId); else cfg.Disabled.Add(t.ItemId);
                changed = true;
            }
        }

        if (changed)
        {
            cfg.Save();
            plugin.Planner.Refresh();
        }
    }
}
