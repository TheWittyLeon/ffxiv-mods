using System;
using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using PocketPhoneApi;

namespace DropBuddy;

/// <summary>
/// Optional link to PocketPhone: banners for farm events, a badge with goals left, and a DropBuddy app
/// and widget on the phone. Does nothing at all when PocketPhone isn't installed.
/// </summary>
public sealed class PhoneLink : IDisposable
{
    private readonly Plugin plugin;
    private readonly PocketPhoneIpc phone;

    private bool wasRunning;
    private string addQuery = string.Empty;
    private uint addItem;
    private int addGoal = 10;
    private DateTime farmStarted;
    private DateTime nextCheck = DateTime.MinValue;
    private readonly Dictionary<uint, bool> goalDone = new();
    private string lastBadge = "?";

    public PhoneLink(Plugin plugin)
    {
        this.plugin = plugin;
        phone = new PocketPhoneIpc(Plugin.PluginInterface, "dropbuddy");
        phone.RegisterApp("DropBuddy", "Skull", 0xE09A3EFF, DrawApp);
        phone.RegisterWidget(62, DrawWidget);
        plugin.Farmer.Stopped += OnStopped;
    }

    public void Dispose()
    {
        plugin.Farmer.Stopped -= OnStopped;
        phone.Dispose();
    }

    public void Notify(string title, string body) => phone.Notify(title, body);

    private void OnStopped(string reason) => phone.Notify("DropBuddy stopped", reason);

    private static string Zone(uint territory) => territory == 0 ? "-" : GameHelpers.TerritoryName(territory);

    public void Update()
    {
        var f = plugin.Farmer;
        if (f.Running && !wasRunning)
        {
            farmStarted = DateTime.Now;
            if (f.FarmMode) phone.Notify("Farm started", $"Heading to {Zone(f.PlanTerritory)}");
        }
        wasRunning = f.Running;

        if (DateTime.Now < nextCheck) return;
        nextCheck = DateTime.Now.AddSeconds(2);

        var open = 0;
        foreach (var e in plugin.Config.FarmList.Where(e => e.Enabled))
        {
            var have = GameHelpers.CountItem(e.ItemId);
            var done = have >= e.Goal;
            if (!done) open++;
            if (goalDone.TryGetValue(e.ItemId, out var before) && !before && done)
                phone.Notify("Goal reached", $"{plugin.Db.ItemName(e.ItemId)} {have}/{e.Goal}");
            goalDone[e.ItemId] = done;
        }
        var badge = open > 0 ? open.ToString() : string.Empty;
        if (badge != lastBadge)
        {
            lastBadge = badge;
            phone.SetBadge(badge);
        }
    }

    private string mobQuery = string.Empty;
    private int mobGoal = 10;

    /// <summary>Kill goals and marked mobs, on the phone.</summary>
    private void DrawMobsOnPhone(float w)
    {
        var dim = new Vector4(0.7f, 0.72f, 0.78f, 1f);
        var f = plugin.Farmer;
        ImGui.Spacing();
        ImGui.TextColored(dim, "KILL GOALS & MARKED MOBS");
        MobGoal? remove = null;
        foreach (var g in plugin.Config.MobGoals)
        {
            using var id = Dalamud.Interface.Utility.Raii.ImRaii.PushId((int)g.NameId + 200000);
            var name = plugin.Db.EnsureMob(g.NameId) is { } m ? m.Name : $"#{g.NameId}";
            var on = g.Enabled;
            if (ImGui.Checkbox("##mon", ref on)) { g.Enabled = on; plugin.Config.Save(); }
            ImGui.SameLine();
            ImGui.TextUnformatted(name);
            ImGui.ProgressBar(Math.Clamp(g.Killed / (float)g.Goal, 0f, 1f), new Vector2(w * 0.4f, 0), g.Killed >= g.Goal ? "Done" : $"{g.Killed}/{g.Goal}");
            ImGui.SameLine();
            using (Dalamud.Interface.Utility.Raii.ImRaii.Disabled(f.Running))
                if (ImGui.Button("Hunt")) f.StartHunting(g.NameId, g.Goal, restartCount: false);
            if (ImGui.IsItemHovered()) ImGui.SetTooltip("Farm just this mob until the goal");
            ImGui.SameLine();
            var marked = plugin.Config.MarkedMobs.Contains(g.NameId);
            if (ImGui.Button(marked ? "Unmark" : "Mark")) plugin.ToggleMark(g.NameId);
            ImGui.SameLine();
            if (ImGui.Button("0")) { g.Killed = 0; plugin.Config.Save(); }
            if (ImGui.IsItemHovered()) ImGui.SetTooltip("Reset the kill count");
            ImGui.SameLine();
            if (ImGui.Button("X")) remove = g;
        }
        if (remove != null) { plugin.Config.MobGoals.Remove(remove); plugin.Config.Save(); }
        foreach (var nameId in plugin.Config.MarkedMobs.Where(n => plugin.Config.MobGoals.All(g => g.NameId != n)).ToList())
        {
            using var id = Dalamud.Interface.Utility.Raii.ImRaii.PushId((int)nameId + 300000);
            ImGui.TextUnformatted($"Marked: {(plugin.Db.EnsureMob(nameId) is { } m ? m.Name : $"#{nameId}")}");
            ImGui.SameLine();
            if (ImGui.Button("Unmark")) plugin.ToggleMark(nameId);
        }

        ImGui.SetNextItemWidth(w * 0.62f);
        ImGui.InputTextWithHint("##dbmob", "Find a mob to mark or kill", ref mobQuery, 60);
        ImGui.SameLine();
        ImGui.SetNextItemWidth(-1);
        if (ImGui.InputInt("##dbmobn", ref mobGoal, 1, 10)) mobGoal = Math.Clamp(mobGoal, 1, 9999);
        if (ImGui.IsItemHovered()) ImGui.SetTooltip("How many to kill");
        foreach (var mob in plugin.SearchMobs(mobQuery, 6))
        {
            using var id = Dalamud.Interface.Utility.Raii.ImRaii.PushId((int)mob.NameId + 400000);
            ImGui.TextUnformatted(mob.Name);
            ImGui.SameLine();
            ImGui.TextDisabled(mob.Spawns.Count > 0 ? $"Lv {mob.Level}" : "no known spawn yet");
            if (mob.Spawns.Count == 0 && ImGui.IsItemHovered()) ImGui.SetTooltip("Go near one and it will be remembered.");
            ImGui.SameLine();
            if (ImGui.Button(plugin.Config.MarkedMobs.Contains(mob.NameId) ? "Unmark" : "Mark")) plugin.ToggleMark(mob.NameId);
            if (ImGui.IsItemHovered()) ImGui.SetTooltip("Circle it on screen, arrow when out of view, flag its spawn on the map");
            ImGui.SameLine();
            if (ImGui.Button($"Kill {mobGoal}")) plugin.AddMobGoal(mob.NameId, mobGoal);
            if (ImGui.IsItemHovered()) ImGui.SetTooltip("Add a kill goal (then tap Hunt, or Start farm to do it with the rest)");
        }
    }

    private string Elapsed() => wasRunning ? $"{(int)(DateTime.Now - farmStarted).TotalMinutes}m {(DateTime.Now - farmStarted).Seconds:00}s" : "-";

    private void DrawApp(Vector2 pos, Vector2 size, float scale)
    {
        var f = plugin.Farmer;
        ImGui.TextColored(new Vector4(0.7f, 0.72f, 0.78f, 1f), f.Running ? (f.FarmMode ? "FARMING" : "TRAVELLING") : "IDLE");
        ImGui.TextWrapped(f.Status);
        ImGui.Spacing();
        Row("Zone", Zone(f.PlanTerritory));
        Row("Target", f.CurrentTargetName.Length > 0 ? f.CurrentTargetName : "-");
        Row("Kills", plugin.Kills.Kills.ToString());
        Row("Time", Elapsed());
        ImGui.Spacing();

        var w = ImGui.GetContentRegionAvail().X;
        if (f.Running)
        {
            if (ImGui.Button("Stop", new Vector2(w, 0))) f.Stop("Stopped.");
        }
        else
        {
            var half = (w - ImGui.GetStyle().ItemSpacing.X) / 2;
            if (ImGui.Button("Start farm", new Vector2(half, 0))) f.StartFarming();
            ImGui.SameLine();
            if (ImGui.Button("Open DropBuddy", new Vector2(half, 0))) plugin.OpenMainWindow();
        }

        ImGui.Spacing();
        ImGui.TextColored(new Vector4(0.7f, 0.72f, 0.78f, 1f), "FARM LIST");
        FarmEntry? remove = null;
        foreach (var e in plugin.Config.FarmList)
        {
            using var id = Dalamud.Interface.Utility.Raii.ImRaii.PushId((int)e.ItemId);
            var have = GameHelpers.CountItem(e.ItemId);
            var on = e.Enabled;
            if (ImGui.Checkbox("##on", ref on)) { e.Enabled = on; plugin.Config.Save(); }
            ImGui.SameLine();
            ImGui.TextUnformatted(plugin.Db.ItemName(e.ItemId));
            ImGui.ProgressBar(Math.Clamp(have / (float)e.Goal, 0f, 1f), new Vector2(w * 0.45f, 0), have >= e.Goal ? "Done" : $"{have}/{e.Goal}");
            ImGui.SameLine();
            var goal = e.Goal;
            ImGui.SetNextItemWidth(w * 0.3f);
            if (ImGui.InputInt("##goal", ref goal, 1, 10)) { e.Goal = Math.Clamp(goal, 1, 9999); plugin.Config.Save(); }
            ImGui.SameLine();
            if (ImGui.Button("X")) remove = e;
            if (ImGui.IsItemHovered()) ImGui.SetTooltip("Remove from the farm list");
        }
        if (remove != null) { plugin.Config.FarmList.Remove(remove); plugin.Config.Save(); }
        if (plugin.Config.FarmList.Count == 0) ImGui.TextWrapped("Nothing on your farm list yet.");

        DrawMobsOnPhone(w);

        // Add an item.
        ImGui.Spacing();
        ImGui.TextColored(new Vector4(0.7f, 0.72f, 0.78f, 1f), "ADD AN ITEM");
        ImGui.SetNextItemWidth(-1);
        ImGui.InputTextWithHint("##dbadd", $"Search {plugin.Db.SearchableItems.Count} droppable items", ref addQuery, 60);
        if (addQuery.Trim().Length >= 2)
        {
            var shown = 0;
            foreach (var it in plugin.Db.SearchableItems)
            {
                if (!it.Name.Contains(addQuery.Trim(), StringComparison.OrdinalIgnoreCase)) continue;
                if (++shown > 8) { ImGui.TextDisabled("Keep typing to narrow it down..."); break; }
                var icon = Plugin.TextureProvider.GetFromGameIcon(new Dalamud.Interface.Textures.GameIconLookup(it.Icon)).GetWrapOrEmpty();
                var sz = ImGui.GetTextLineHeight() + 4;
                ImGui.Image(icon.Handle, new Vector2(sz));
                ImGui.SameLine();
                var onList = plugin.Config.FarmList.Any(e => e.ItemId == it.Id);
                if (ImGui.Selectable($"{it.Name}{(onList ? "  (on list)" : "")}##add{it.Id}", addItem == it.Id)) addItem = it.Id;
            }
        }
        if (addItem != 0)
        {
            ImGui.TextUnformatted($"{plugin.Db.ItemName(addItem)}  (you have {GameHelpers.CountItem(addItem)})");
            ImGui.SetNextItemWidth(w * 0.4f);
            ImGui.InputInt("Goal##addgoal", ref addGoal, 1, 10);
            addGoal = Math.Clamp(addGoal, 1, 9999);
            ImGui.SameLine();
            if (ImGui.Button("Add to list") && plugin.AddToFarmList(addItem, addGoal))
            {
                addItem = 0;
                addQuery = string.Empty;
            }
        }
    }

    private static void Row(string label, string value)
    {
        ImGui.TextColored(new Vector4(0.7f, 0.72f, 0.78f, 1f), label);
        ImGui.SameLine(ImGui.GetFontSize() * 4.5f);
        ImGui.TextUnformatted(value);
    }

    private void DrawWidget(Vector2 pos, Vector2 size, float scale)
    {
        var f = plugin.Farmer;
        var dl = ImGui.GetWindowDrawList();
        var pad = 12 * scale;
        var line = ImGui.GetTextLineHeight();
        var title = f.Running ? $"DropBuddy: {(f.FarmMode ? "farming" : "travelling")}" : "DropBuddy";
        dl.AddText(pos + new Vector2(pad, pad * 0.7f), 0xFFFFFFFF, title);

        var entries = plugin.Config.FarmList.Where(e => e.Enabled).ToList();
        var done = entries.Count(e => GameHelpers.CountItem(e.ItemId) >= e.Goal);
        var sub = f.Running
            ? $"{Zone(f.PlanTerritory)} · {plugin.Kills.Kills} kills · {Elapsed()}"
            : entries.Count == 0 ? "Farm list is empty" : $"{done}/{entries.Count} goals done";
        dl.AddText(pos + new Vector2(pad, pad * 0.7f + line + 2 * scale), 0xFFC7BCB3, sub);

        if (entries.Count > 0)
        {
            var barMin = new Vector2(pos.X + pad, pos.Y + size.Y - pad * 0.8f - 5 * scale);
            var barMax = new Vector2(pos.X + size.X - pad, barMin.Y + 5 * scale);
            dl.AddRectFilled(barMin, barMax, 0x33FFFFFF, 3 * scale);
            var frac = done / (float)entries.Count;
            if (frac > 0) dl.AddRectFilled(barMin, new Vector2(barMin.X + (barMax.X - barMin.X) * frac, barMax.Y), 0xFF3E9AE0, 3 * scale);
        }

        // Tap the widget to open the app.
        ImGui.SetCursorScreenPos(pos);
        if (ImGui.InvisibleButton("##dropbuddywidget", size)) phone.OpenApp();
    }
}
