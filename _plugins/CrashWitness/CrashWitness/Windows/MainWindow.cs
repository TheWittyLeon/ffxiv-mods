using System;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface.Utility.Raii;
using Dalamud.Interface.Windowing;

namespace CrashWitness.Windows;

public sealed class MainWindow : Window
{
    private readonly Plugin plugin;
    private string filter = string.Empty;
    private bool modelsOnly;
    private bool selectCrashTab;

    public MainWindow(Plugin plugin) : base("CrashWitness##main")
    {
        this.plugin = plugin;
        SizeConstraints = new WindowSizeConstraints { MinimumSize = new Vector2(560, 360), MaximumSize = new Vector2(4000, 4000) };
        Size = new Vector2(900, 600);
        SizeCondition = ImGuiCond.FirstUseEver;
    }

    public void OpenCrash()
    {
        IsOpen = true;
        selectCrashTab = true;
    }

    public override void Draw()
    {
        using var tabs = ImRaii.TabBar("##cwtabs");
        if (!tabs) return;

        var flags = selectCrashTab ? ImGuiTabItemFlags.SetSelected : ImGuiTabItemFlags.None;
        selectCrashTab = false;
        using (var t = ImRaii.TabItem("Last crash", flags))
            if (t)
            {
                using var child = ImRaii.Child("##crash", Vector2.Zero);
                ReportView.DrawCrash(plugin, false);
            }
        using (var t = ImRaii.TabItem("Live"))
            if (t) DrawLive(false);
        using (var t = ImRaii.TabItem("Settings"))
            if (t) DrawSettings();
    }

    public void DrawLive(bool compact)
    {
        var rec = plugin.Recorder;
        if (!rec.PenumbraFound)
            ImGui.TextColored(ReportView.Orange, "Penumbra isn't answering, so nothing is being recorded right now.");

        ImGui.SetNextItemWidth(compact ? -1 : 300 * Dalamud.Interface.Utility.ImGuiHelpers.GlobalScale);
        ImGui.InputTextWithHint("##cwfilter", "Filter: file, mod, player #...", ref filter, 120);
        if (!compact) ImGui.SameLine();
        ImGui.Checkbox("Models only", ref modelsOnly);

        var f = filter.Trim();
        var rows = rec.LiveSnapshot(200, e =>
            (!modelsOnly || e.IsModel)
            && (f.Length == 0
                || e.GamePath.Contains(f, StringComparison.OrdinalIgnoreCase)
                || e.SourceText.Contains(f, StringComparison.OrdinalIgnoreCase)
                || e.OwnerText.Contains(f, StringComparison.OrdinalIgnoreCase)
                || e.LocalPath.Contains(f, StringComparison.OrdinalIgnoreCase)));

        ImGui.TextColored(ReportView.Grey, $"Last {rows.Count} loads, newest first. {rec.Recorded} recorded this session.");
        using var child = ImRaii.Child("##live", Vector2.Zero);
        ReportView.DrawRows(rows, compact, "live");
    }

    private void DrawSettings()
    {
        var cfg = plugin.Config;
        var game = cfg.RecordGameFiles;
        if (ImGui.Checkbox("Also record unmodded game files", ref game))
        {
            cfg.RecordGameFiles = game;
            plugin.Recorder.RecordGameFiles = game;
            cfg.Save();
        }
        ImGui.TextColored(ReportView.Grey, "Off: only files replaced by a mod or synced from another player (these are what usually crash the game).");

        var chat = cfg.ChatNotice;
        if (ImGui.Checkbox("Say so in chat when the last session crashed", ref chat))
        {
            cfg.ChatNotice = chat;
            cfg.Save();
        }

        ImGui.Separator();
        var rec = plugin.Recorder;
        ImGui.TextUnformatted($"Penumbra: {(rec.PenumbraFound ? "connected" : "not found")}");
        ImGui.TextUnformatted($"Penumbra mod folder: {(rec.ModDirectory.Length > 0 ? rec.ModDirectory : "-")}");
        ImGui.TextUnformatted($"Recorded this session: {rec.Recorded}   Skipped (too many at once): {rec.Dropped}");
        ImGui.TextUnformatted($"Log folder: {plugin.Store.Folder}");
        if (plugin.Store.LastError is { } err) ImGui.TextColored(ReportView.Red, $"Last write problem: {err}");
        if (ImGui.Button("Open log folder")) plugin.OpenLogFolder();
        ImGui.Spacing();
        ImGui.TextColored(ReportView.Grey, "Everything stays on this PC. Other players are stored by their slot number only, never by name.");
    }
}
