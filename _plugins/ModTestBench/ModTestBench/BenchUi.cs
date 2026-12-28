using System;
using System.Diagnostics;
using System.Linq;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface.Utility.Raii;

namespace ModTestBench;

/// <summary>The one screen, drawn both in the ModTestBench window and inside the phone app.</summary>
public sealed class BenchUi
{
    private static readonly Vector4 Dim = new(0.7f, 0.72f, 0.78f, 1f);
    private static readonly Vector4 Good = new(0.55f, 0.85f, 0.6f, 1f);
    private static readonly Vector4 Warn = new(1f, 0.7f, 0.4f, 1f);
    private static readonly Vector4 Purple = new(0.55f, 0.36f, 0.85f, 1f);
    private static readonly Vector4 PurpleHover = new(0.63f, 0.45f, 0.92f, 1f);
    private static readonly Vector4 Grey = new(0.32f, 0.32f, 0.38f, 1f);

    private readonly Plugin plugin;
    private string search = string.Empty;

    public BenchUi(Plugin plugin) => this.plugin = plugin;

    private Bench Bench => plugin.Bench;

    /// <param name="s">Scale (the phone's scale, or the global UI scale in the window).</param>
    /// <param name="small">True inside the phone: shorter list, fewer extras.</param>
    public void Draw(float s, bool small, string idPrefix)
    {
        using var id = ImRaii.PushId(idPrefix);
        var b = Bench;

        if (!Bench.HasPenumbra)
        {
            ImGui.TextColored(Warn, "Penumbra isn't loaded.");
            ImGui.TextWrapped("ModTestBench tries Penumbra mods on you, so it needs Penumbra.");
            return;
        }

        DrawPicker(s, small);
        ImGui.Spacing();
        DrawOptions(s, small);
        ImGui.Spacing();
        DrawButtons(s);
        ImGui.Spacing();
        ImGui.PushTextWrapPos(0);
        ImGui.TextColored(b.StatusIsProblem ? Warn : b.Active ? Good : Dim, b.Status);
        ImGui.PopTextWrapPos();
        ImGui.Spacing();
        DrawPacks(s, small);
        DrawSettings(s);
    }

    private static void Header(string text) => ImGui.TextColored(Dim, text);

    private void DrawPicker(float s, bool small)
    {
        var b = Bench;
        Header("1. PICK A MOD");
        var refreshW = ImGui.CalcTextSize("Refresh").X + ImGui.GetStyle().FramePadding.X * 2;
        ImGui.SetNextItemWidth(ImGui.GetContentRegionAvail().X - refreshW - ImGui.GetStyle().ItemSpacing.X);
        ImGui.InputTextWithHint("##search", $"Search {b.Mods.Count} installed mods", ref search, 100);
        ImGui.SameLine();
        if (ImGui.Button("Refresh")) b.RequestModList();
        if (ImGui.IsItemHovered()) ImGui.SetTooltip("Read Penumbra's mod list again (after installing a new pack)");

        var rows = small ? 5 : 8;
        var height = rows * ImGui.GetTextLineHeightWithSpacing() + ImGui.GetStyle().WindowPadding.Y;
        using (var child = ImRaii.Child("##mods", new Vector2(-1, height), true))
        {
            if (child)
            {
                var q = search.Trim();
                var shown = 0;
                foreach (var (dir, name) in b.Mods)
                {
                    if (q.Length > 0 && !name.Contains(q, StringComparison.OrdinalIgnoreCase)
                        && !dir.Contains(q, StringComparison.OrdinalIgnoreCase)) continue;
                    if (++shown > 300) { ImGui.TextDisabled("Keep typing to narrow it down..."); break; }
                    var trying = b.Active && string.Equals(dir, b.TriedDir, StringComparison.OrdinalIgnoreCase);
                    var label = trying ? $"{name}  (trying)##{dir}" : $"{name}##{dir}";
                    if (ImGui.Selectable(label, string.Equals(dir, b.SelectedDir, StringComparison.OrdinalIgnoreCase)))
                        b.Select(dir, name);
                }
                if (shown == 0) ImGui.TextDisabled(b.Mods.Count == 0 ? "No mods yet (press Refresh)." : "No mod matches that.");
            }
        }
    }

    private void DrawOptions(float s, bool small)
    {
        var b = Bench;
        Header("2. OPTIONS");
        if (b.SelectedDir == null) { ImGui.TextDisabled("Pick a mod above."); return; }
        ImGui.TextUnformatted(b.SelectedName);
        var info = b.Info;
        if (info == null) { ImGui.TextDisabled("Reading the mod..."); return; }

        var changed = false;
        if (info.Groups.Count == 0) ImGui.TextDisabled("This mod has no options.");
        foreach (var g in info.Groups)
        {
            using var gid = ImRaii.PushId(g.Name);
            if (!b.Choice.TryGetValue(g.Name, out var picked)) b.Choice[g.Name] = picked = new();
            if (g.Options.Count == 0) continue;
            if (g.PickOne)
            {
                var current = picked.FirstOrDefault() ?? g.Options[0].Name;
                ImGui.SetNextItemWidth(small ? -1 : Math.Min(ImGui.GetContentRegionAvail().X, 320 * s));
                using (var combo = ImRaii.Combo($"##{g.Name}", current))
                {
                    if (combo)
                    {
                        foreach (var o in g.Options)
                            if (ImGui.Selectable(o.Name, o.Name == current) && o.Name != current)
                            {
                                picked.Clear();
                                picked.Add(o.Name);
                                changed = true;
                            }
                    }
                }
                if (!small) { ImGui.SameLine(); ImGui.TextColored(Dim, g.Name); }
                else ImGui.TextColored(Dim, $"  {g.Name}");
            }
            else
            {
                ImGui.TextColored(Dim, g.Name);
                foreach (var o in g.Options)
                {
                    var on = picked.Contains(o.Name);
                    if (ImGui.Checkbox($"{o.Name}##{g.Name}", ref on))
                    {
                        if (on) picked.Add(o.Name); else picked.Remove(o.Name);
                        changed = true;
                    }
                }
            }
        }
        if (changed) b.OptionsChanged();

        var lines = b.Changes;
        if (lines.Count > 0)
        {
            ImGui.Spacing();
            Header("WHAT IT CHANGES");
            ImGui.PushTextWrapPos(0);
            foreach (var l in lines) ImGui.TextUnformatted(l);
            ImGui.PopTextWrapPos();
        }

        ImGui.Spacing();
        var overlaps = b.Overlaps;
        if (b.OverlapBusy && overlaps.Count == 0) ImGui.TextDisabled("Checking your other mods...");
        else if (overlaps.Count == 0) ImGui.TextDisabled("No other enabled mod changes the same files.");
        else
        {
            using (var node = ImRaii.TreeNode($"{overlaps.Count} other enabled mod(s) change the same files###overlaps"))
            {
                if (node)
                    foreach (var (dir, name) in overlaps)
                        ImGui.TextColored(b.Hidden.ContainsKey(dir) ? Dim : Warn, b.Hidden.ContainsKey(dir) ? $"{name} (hidden)" : name);
            }
        }
        var hide = plugin.Config.HideOverlapping;
        if (ImGui.Checkbox("Hide other mods that touch the same files", ref hide)) b.SetHideOverlapping(hide);
        if (ImGui.IsItemHovered())
            ImGui.SetTooltip("While trying, those mods are switched off temporarily. Put everything back turns them on again.");
    }

    private void DrawButtons(float s)
    {
        var b = Bench;
        var w = ImGui.GetContentRegionAvail().X;
        var h = 34 * s;
        var gap = ImGui.GetStyle().ItemSpacing.X;
        var sameMod = b.Active && string.Equals(b.TriedDir, b.SelectedDir, StringComparison.OrdinalIgnoreCase);

        if (!sameMod)
        {
            using (ImRaii.Disabled(b.SelectedDir == null || b.Info == null))
            using (ImRaii.PushColor(ImGuiCol.Button, Purple).Push(ImGuiCol.ButtonHovered, PurpleHover))
            {
                if (ImGui.Button(b.Active ? "Try this one instead" : "Try on", new Vector2(w, h))) b.TryOn();
            }
        }

        if (b.Active)
        {
            var half = (w - gap) / 2;
            using (ImRaii.PushColor(ImGuiCol.Button, b.ModOn ? Purple : Grey).Push(ImGuiCol.ButtonHovered, PurpleHover))
            {
                if (ImGui.Button(b.ModOn ? "Mod: ON (tap for off)" : "Mod: OFF (tap for on)", new Vector2(half, h))) b.ToggleOn();
            }
            if (ImGui.IsItemHovered()) ImGui.SetTooltip("Flip between with and without the mod to compare");
            ImGui.SameLine();
            if (ImGui.Button("Put everything back", new Vector2(half, h))) b.RequestPutBack();
        }
    }

    private void DrawPacks(float s, bool small)
    {
        var packs = plugin.Packs;
        if (!ImGui.CollapsingHeader("New test packs")) return;
        if (!packs.Busy && DateTime.Now - packs.LastScan > TimeSpan.FromSeconds(30)) packs.Refresh(plugin.Config.PacksFolder);
        ImGui.PushTextWrapPos(0);
        ImGui.TextColored(Dim, "Install it in Penumbra (drag the file onto Penumbra's window), then pick it here.");
        ImGui.PopTextWrapPos();
        if (packs.Busy && packs.Packs.Count == 0) { ImGui.TextDisabled("Looking..."); return; }
        if (packs.Packs.Count == 0) { ImGui.TextDisabled($"No .pmp files found in {plugin.Config.PacksFolder}."); return; }

        var mods = Bench.Mods;
        var i = 0;
        foreach (var p in packs.Packs)
        {
            using var pid = ImRaii.PushId(i++);
            ImGui.TextUnformatted(p.File);
            ImGui.TextColored(Dim, $"  {p.Folder} · {Ago(p.Written)} · {p.Size / 1024.0 / 1024.0:0.0} MB");
            var installed = p.ModName.Length == 0 ? default : mods.FirstOrDefault(m => m.Name.Equals(p.ModName, StringComparison.OrdinalIgnoreCase));
            ImGui.Indent(10 * s);
            if (installed.Dir != null)
            {
                if (ImGui.SmallButton("Pick it")) { search = installed.Name; Bench.Select(installed.Dir, installed.Name); }
                if (ImGui.IsItemHovered()) ImGui.SetTooltip($"Installed in Penumbra as \"{installed.Name}\"");
            }
            else ImGui.TextDisabled("Not installed in Penumbra yet");
            if (!small)
            {
                ImGui.SameLine();
                if (ImGui.SmallButton("Show in folder")) ShowInFolder(p.Path);
            }
            ImGui.Unindent(10 * s);
        }
    }

    private void DrawSettings(float s)
    {
        if (!ImGui.CollapsingHeader("Settings")) return;
        var c = plugin.Config;
        var undo = c.UndoWhenClosed;
        if (ImGui.Checkbox("Put everything back when the window closes", ref undo)) { c.UndoWhenClosed = undo; c.Save(); }
        var prio = c.TryPriority;
        ImGui.SetNextItemWidth(120 * s);
        if (ImGui.InputInt("Priority while trying", ref prio, 10, 100)) { c.TryPriority = Math.Clamp(prio, 1, 1_000_000); c.Save(); }
        if (ImGui.IsItemHovered()) ImGui.SetTooltip("Higher wins over your other mods. Only used for the test, your real priority is not touched.");
        var folder = c.PacksFolder;
        ImGui.SetNextItemWidth(-1);
        if (ImGui.InputText("##packs", ref folder, 260)) { c.PacksFolder = folder; c.Save(); }
        if (ImGui.IsItemHovered()) ImGui.SetTooltip("Folder searched for .pmp test packs (only read, never changed)");
    }

    private static string Ago(DateTime t)
    {
        var d = DateTime.Now - t;
        if (d.TotalMinutes < 1) return "just now";
        if (d.TotalHours < 1) return $"{(int)d.TotalMinutes} min ago";
        if (d.TotalDays < 1) return $"{(int)d.TotalHours} h ago";
        if (d.TotalDays < 30) return $"{(int)d.TotalDays} days ago";
        return t.ToString("yyyy-MM-dd");
    }

    private static void ShowInFolder(string path)
    {
        try { Process.Start(new ProcessStartInfo("explorer.exe", $"/select,\"{path}\"") { UseShellExecute = true }); }
        catch (Exception e) { Plugin.Log.Debug(e, "ModTestBench: could not open Explorer"); }
    }
}
