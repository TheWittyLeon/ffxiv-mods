using System;
using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface.Utility.Raii;
using ModDoctor.Checks;
using ModDoctor.PenumbraLink;

namespace ModDoctor.Windows;

/// <summary>The three ModDoctor screens. Used by the main window and (more compact) by the phone app.</summary>
public sealed class Views
{
    public static readonly Vector4 Grey = new(0.7f, 0.72f, 0.78f, 1f);
    public static readonly Vector4 Red = new(1f, 0.42f, 0.42f, 1f);
    public static readonly Vector4 Orange = new(1f, 0.7f, 0.3f, 1f);
    public static readonly Vector4 Blue = new(0.55f, 0.75f, 1f, 1f);
    public static readonly Vector4 Green = new(0.45f, 0.9f, 0.6f, 1f);

    private const int MaxWinRows = 400;

    private readonly Plugin plugin;
    private string winSearch = string.Empty;
    private string modSearch = string.Empty;

    public Views(Plugin plugin) => this.plugin = plugin;

    public static Vector4 ColorOf(Severity s) => s switch
    {
        Severity.Broken => Red,
        Severity.Suspicious => Orange,
        Severity.Note => Blue,
        _ => Green,
    };

    public static string LabelOf(Severity s) => s switch
    {
        Severity.Broken => "BROKEN",
        Severity.Suspicious => "SUSPICIOUS",
        Severity.Note => "NOTE",
        _ => "OK",
    };

    // ---------------- Model check ----------------

    public void DrawScanControls()
    {
        var sc = plugin.Scanner;
        if (sc.Running)
        {
            var total = sc.Total;
            var frac = total > 0 ? sc.Done / (float)total : 0f;
            ImGui.ProgressBar(frac, new Vector2(-1, 0), total > 0 ? $"{sc.Done} / {total}" : "Starting...");
            if (ImGui.Button("Cancel")) sc.Cancel();
            ImGui.SameLine();
            ImGui.TextDisabled(sc.CurrentFile.Length > 0 ? sc.CurrentFile : sc.Status);
        }
        else
        {
            if (ImGui.Button(sc.Last == null ? "Scan my mods" : "Scan again")) sc.Start();
            if (ImGui.IsItemHovered()) ImGui.SetTooltip("Reads every model file in your Penumbra mods. Nothing is changed.\nFiles that didn't change since last time are remembered, so later scans are quick.");
            if (sc.Status.Length > 0)
            {
                ImGui.SameLine();
                ImGui.TextColored(Orange, sc.Status);
            }
        }
    }

    public void DrawSummary(ScanReport r)
    {
        var broken = r.Count(Severity.Broken);
        var susp = r.Count(Severity.Suspicious);
        var notes = r.Count(Severity.Note);
        ImGui.TextWrapped($"Checked {r.FilesChecked:N0} models in {r.ModsChecked} mods ({r.FromCache:N0} remembered from last time), {r.Finished:HH:mm}, took {r.Took.TotalSeconds:0.0}s.");
        ImGui.TextColored(broken > 0 ? Red : Green, $"{broken} broken");
        ImGui.SameLine();
        ImGui.TextColored(susp > 0 ? Orange : Grey, $"{susp} suspicious");
        ImGui.SameLine();
        ImGui.TextColored(Grey, $"{notes} notes");
    }

    public void DrawModelCheck()
    {
        DrawScanControls();
        var r = plugin.Scanner.Last;

        if (ImGui.CollapsingHeader("What do the words mean?"))
        {
            ImGui.TextColored(Red, "BROKEN");
            ImGui.SameLine();
            ImGui.TextWrapped("The file is damaged: its own header points past the end of the file, or its parts don't fit together. " +
                              "The game copies that much data anyway and can crash while loading it. A model whose buffer sizes ran past the end of " +
                              "the file is exactly what crashed your game earlier (in ModelResourceHandle.Load). Turn the mod off or reinstall/update it.");
            ImGui.TextColored(Orange, "SUSPICIOUS");
            ImGui.SameLine();
            ImGui.TextWrapped("The file loads, but has numbers far outside what the game normally uses (too many bones in one table, no materials, " +
                              "a million+ vertices...). It may look wrong, lag, or misbehave. Worth a look if you have problems with that mod.");
            ImGui.TextColored(Blue, "NOTE");
            ImGui.SameLine();
            ImGui.TextWrapped("Something unusual that is probably fine, like an unusual file version or unused bytes at the end.");
        }

        if (r == null)
        {
            if (!plugin.Scanner.Running) ImGui.TextWrapped("Press \"Scan my mods\" to check every model in your Penumbra mods for damage. Read-only: nothing is changed.");
            return;
        }

        DrawSummary(r);

        var c = plugin.Config;
        var only = c.OnlyEnabledMods;
        using (ImRaii.Disabled(r.Enabled == null))
        {
            if (ImGui.Checkbox("Only show mods enabled in my current collection", ref only)) { c.OnlyEnabledMods = only; c.Save(); }
        }
        if (r.Enabled == null && ImGui.IsItemHovered(ImGuiHoveredFlags.AllowWhenDisabled))
            ImGui.SetTooltip("Log in to a character and scan again to use this.");
        else if (r.Enabled != null && ImGui.IsItemHovered())
            ImGui.SetTooltip($"Collection: {r.CollectionName} (as it was when the scan ran)");
        ImGui.SameLine();
        var notes = c.ShowNotes;
        if (ImGui.Checkbox("Show notes", ref notes)) { c.ShowNotes = notes; c.Save(); }

        ImGui.SetNextItemWidth(-1);
        ImGui.InputTextWithHint("##modsearch", "Filter by mod name or file...", ref modSearch, 100);

        IEnumerable<FileReport> list = r.Problems;
        if (c.OnlyEnabledMods && r.Enabled != null) list = list.Where(p => r.Enabled.Contains(p.ModDir));
        if (!c.ShowNotes) list = list.Where(p => p.Severity != Severity.Note);
        var q = modSearch.Trim();
        if (q.Length > 0) list = list.Where(p => p.ModName.Contains(q, StringComparison.OrdinalIgnoreCase) || p.RelPath.Contains(q, StringComparison.OrdinalIgnoreCase));

        var groups = list.GroupBy(p => p.ModDir, StringComparer.OrdinalIgnoreCase)
            .Select(g => (Name: g.First().ModName, Dir: g.Key, Files: g.ToList(), Worst: g.Max(p => p.Severity)))
            .OrderByDescending(g => g.Worst).ThenBy(g => g.Name, StringComparer.OrdinalIgnoreCase)
            .ToList();

        using var child = ImRaii.Child("##modlist", Vector2.Zero, false);
        if (!child) return;
        if (groups.Count == 0)
        {
            ImGui.TextColored(Green, r.Problems.Count == 0 ? "All models look fine." : "Nothing to show with these filters.");
            return;
        }

        foreach (var g in groups)
        {
            using var id = ImRaii.PushId(g.Dir);
            var counts = string.Join(", ", g.Files.GroupBy(f => f.Severity).OrderByDescending(x => x.Key)
                .Select(x => $"{x.Count()} {LabelOf(x.Key).ToLowerInvariant()}"));
            using (ImRaii.PushColor(ImGuiCol.Text, ColorOf(g.Worst)))
            {
                if (!ImGui.CollapsingHeader($"{g.Name}  ({counts})###hdr", g.Worst == Severity.Broken ? ImGuiTreeNodeFlags.DefaultOpen : ImGuiTreeNodeFlags.None))
                    continue;
            }
            using var table = ImRaii.Table("##files", 2, ImGuiTableFlags.RowBg | ImGuiTableFlags.BordersInnerH | ImGuiTableFlags.SizingStretchProp);
            if (!table) continue;
            ImGui.TableSetupColumn("Severity", ImGuiTableColumnFlags.WidthFixed, ImGui.CalcTextSize("SUSPICIOUS").X + 8);
            ImGui.TableSetupColumn("File and reason", ImGuiTableColumnFlags.WidthStretch);
            foreach (var f in g.Files)
            {
                ImGui.TableNextRow();
                ImGui.TableNextColumn();
                ImGui.TextColored(ColorOf(f.Severity), LabelOf(f.Severity));
                ImGui.TableNextColumn();
                ImGui.TextUnformatted(f.RelPath);
                foreach (var reason in f.Reasons)
                {
                    using (ImRaii.PushColor(ImGuiCol.Text, Grey))
                        ImGui.TextWrapped(reason);
                }
            }
        }
    }

    // ---------------- Who wins ----------------

    private void DrawAnalyzeControls()
    {
        var a = plugin.Analyzer;
        using (ImRaii.Disabled(a.Running))
        {
            if (ImGui.Button(a.Last == null ? "Check my character" : "Refresh")) a.Start();
        }
        if (ImGui.IsItemHovered()) ImGui.SetTooltip("Asks Penumbra which files your character uses right now and reads the file lists of your enabled mods. Nothing is changed.");
        ImGui.SameLine();
        if (a.Running) ImGui.TextDisabled(a.Status);
        else if (a.Status.Length > 0) ImGui.TextColored(Orange, a.Status);
        else if (a.Last is { } l) ImGui.TextDisabled($"Collection \"{l.CollectionName}\", {l.EnabledMods} mods on, checked {l.Taken:HH:mm:ss}");
    }

    public void DrawWhoWins()
    {
        DrawAnalyzeControls();
        ImGui.TextWrapped("Every file your character is using right now, which mod it comes from, and which other enabled mods also change it but lose (hidden under it). The mod with the higher priority in Penumbra wins.");
        var r = plugin.Analyzer.Last;
        if (r == null) return;

        var c = plugin.Config;
        var only = c.OnlyModdedFiles;
        if (ImGui.Checkbox("Only files changed by a mod", ref only)) { c.OnlyModdedFiles = only; c.Save(); }
        ImGui.SameLine();
        ImGui.SetNextItemWidth(-1);
        ImGui.InputTextWithHint("##winsearch", "Search game path or mod name...", ref winSearch, 120);

        var q = winSearch.Trim();
        IEnumerable<WinRow> rows = r.Rows;
        if (c.OnlyModdedFiles) rows = rows.Where(x => x.Winner != null || x.FromOutside || x.HiddenUnder.Count > 0);
        if (q.Length > 0)
            rows = rows.Where(x => x.GamePath.Contains(q, StringComparison.OrdinalIgnoreCase)
                                   || (x.Winner?.Name.Contains(q, StringComparison.OrdinalIgnoreCase) ?? false)
                                   || x.HiddenUnder.Any(h => h.Name.Contains(q, StringComparison.OrdinalIgnoreCase)));
        var shown = rows.Take(MaxWinRows + 1).ToList();
        var clashes = r.Rows.Count(x => x.HiddenUnder.Count > 0);
        ImGui.TextColored(Grey, $"{r.Rows.Count} files in use, {clashes} with mods hidden underneath.");

        using var table = ImRaii.Table("##wins", 3, ImGuiTableFlags.RowBg | ImGuiTableFlags.BordersInnerH | ImGuiTableFlags.ScrollY | ImGuiTableFlags.Resizable);
        if (!table) return;
        ImGui.TableSetupScrollFreeze(0, 1);
        ImGui.TableSetupColumn("Game file", ImGuiTableColumnFlags.WidthStretch, 3f);
        ImGui.TableSetupColumn("Comes from", ImGuiTableColumnFlags.WidthStretch, 2f);
        ImGui.TableSetupColumn("Hidden under it", ImGuiTableColumnFlags.WidthStretch, 2f);
        ImGui.TableHeadersRow();
        for (var i = 0; i < shown.Count && i < MaxWinRows; i++)
        {
            var row = shown[i];
            ImGui.TableNextRow();
            ImGui.TableNextColumn();
            ImGui.TextUnformatted(row.GamePath);
            if (ImGui.IsItemHovered() && row.Source != row.GamePath) ImGui.SetTooltip(row.Source);
            ImGui.TableNextColumn();
            if (row.Winner != null) ImGui.TextWrapped($"{row.Winner.Name}  (priority {row.Winner.Priority})");
            else if (row.FromOutside) ImGui.TextColored(Blue, "Outside your mod folder (temporary or sync mod)");
            else ImGui.TextDisabled("Game's own file");
            ImGui.TableNextColumn();
            foreach (var h in row.HiddenUnder)
                ImGui.TextColored(Orange, $"{h.Name}  (priority {h.Priority})");
        }
        if (shown.Count > MaxWinRows)
        {
            ImGui.TableNextRow();
            ImGui.TableNextColumn();
            ImGui.TextDisabled($"Showing the first {MaxWinRows}. Use the search box to narrow it down.");
        }
    }

    // ---------------- Layer order ----------------

    public void DrawLayerOrder()
    {
        DrawAnalyzeControls();
        ImGui.TextWrapped("Add-on mods (like The Body SE-X on top of The Body SE) only work when they sit ABOVE the mod they build on. " +
                          "This lists add-ons that are switched on but sit at the same or a lower priority, so the base mod covers them. " +
                          "Advice only: ModDoctor never changes your settings.");
        var r = plugin.Analyzer.Last;
        if (r == null) return;
        ImGui.Spacing();
        if (r.Layers.Count == 0)
        {
            ImGui.TextColored(Green, $"No layering problems found among your {r.EnabledMods} enabled mods.");
            return;
        }

        using var child = ImRaii.Child("##layers", Vector2.Zero, false);
        if (!child) return;
        var n = 0;
        foreach (var l in r.Layers)
        {
            using var id = ImRaii.PushId(n++);
            ImGui.Separator();
            ImGui.TextColored(Orange, $"{l.AddOn.Name}  (priority {l.AddOn.Priority})");
            ImGui.TextColored(Grey, "is covered by");
            ImGui.SameLine();
            ImGui.TextUnformatted($"{l.Base.Name}  (priority {l.Base.Priority})");
            ImGui.TextColored(Grey, $"Why: {l.Why} {l.SharedFiles} shared files.");
            ImGui.TextColored(Green, "Fix:");
            ImGui.SameLine();
            ImGui.TextWrapped(l.Fix);
        }
    }
}
