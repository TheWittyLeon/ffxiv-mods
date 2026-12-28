using System;
using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using System.Text;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface.Utility.Raii;

namespace CrashWitness.Windows;

/// <summary>Draws the crash report and the live list; shared by the main window and the phone app.</summary>
public static class ReportView
{
    public static readonly Vector4 Grey = new(0.7f, 0.72f, 0.78f, 1f);
    public static readonly Vector4 Red = new(1f, 0.38f, 0.33f, 1f);
    public static readonly Vector4 Orange = new(1f, 0.66f, 0.3f, 1f);
    public static readonly Vector4 Green = new(0.45f, 0.85f, 0.5f, 1f);

    public static void DrawCrash(Plugin plugin, bool compact)
    {
        var store = plugin.Store;
        if (!store.CheckDone)
        {
            ImGui.TextColored(Grey, "Checking how the last session ended...");
            return;
        }

        var report = store.Report;
        if (report == null)
        {
            ImGui.TextColored(Green, "The last session closed cleanly.");
            ImGui.TextWrapped("Nothing to show. If the game ever crashes, come back here after restarting to see what loaded last.");
            return;
        }

        plugin.MarkCrashSeen();

        if (store.ReportIsNew)
            ImGui.TextColored(Red, "Last session ended without a clean exit");
        else
            ImGui.TextColored(Orange, "Last detected crash (an earlier session)");

        ImGui.TextWrapped($"Session from {CrashReport.ToLocal(report.SessionStartMs):ddd HH:mm} to about {CrashReport.ToLocal(report.LastActivityMs):HH:mm:ss}. " +
                          $"Showing the last {report.Loads.Count} files that loaded, newest first.");

        // Suspicious models up front.
        var broken = report.Loads.Where(l => l.Problem != null).GroupBy(l => l.LocalPath, StringComparer.OrdinalIgnoreCase).Select(g => g.First()).ToList();
        if (broken.Count > 0)
        {
            ImGui.Spacing();
            ImGui.TextColored(Red, broken.Count == 1 ? "1 model file looks broken:" : $"{broken.Count} model files look broken:");
            foreach (var b in broken)
            {
                ImGui.Bullet();
                ImGui.SameLine();
                ImGui.TextColored(Red, $"{b.OwnerText}: {b.SourceText}");
                ImGui.Indent();
                ImGui.TextWrapped(b.GamePath);
                ImGui.TextColored(Grey, b.Problem!);
                if (!compact) ImGui.TextColored(Grey, b.LocalPath);
                ImGui.Unindent();
            }
        }
        else if (report.Loads.Any(l => l.IsModel && l.IsReplaced))
        {
            ImGui.TextColored(Grey, "No model file failed the quick check, but the newest models below are still the best suspects.");
        }

        if (report.CrashHandlerSummary.Count > 0)
        {
            ImGui.Spacing();
            using var node = ImRaii.TreeNode("What the game's crash report says##ch");
            if (node)
            {
                foreach (var l in report.CrashHandlerSummary.Take(compact ? 8 : 40))
                {
                    var col = l.Contains("ModelResourceHandle", StringComparison.Ordinal) ? Orange : Grey;
                    ImGui.TextColored(col, l);
                }
                if (!compact) ImGui.TextColored(Grey, report.CrashHandlerFile);
            }
        }

        if (!compact && report.DalamudLog.Count > 0)
        {
            using var node = ImRaii.TreeNode($"Errors in Dalamud's log around that time ({report.DalamudLog.Count})##dl");
            if (node)
                foreach (var l in report.DalamudLog)
                    ImGui.TextWrapped(l);
        }

        ImGui.Spacing();
        ImGui.TextColored(Grey, "LAST LOADS BY WHO THEY WERE FOR");
        var groups = report.Loads.GroupBy(l => l.Owner).ToList(); // order follows the newest load of each owner
        for (var gi = 0; gi < groups.Count; gi++)
        {
            var g = groups[gi];
            var list = g.ToList();
            var models = list.Count(l => l.IsModel);
            var bad = list.Count(l => l.Problem != null);
            var label = $"{Describe.Owner(g.Key)}  ({list.Count} files, {models} models{(bad > 0 ? $", {bad} broken" : "")})##{g.Key}";
            bool open;
            using (ImRaii.PushColor(ImGuiCol.Text, Red, bad > 0))
                open = ImGui.CollapsingHeader(label, gi == 0 || bad > 0 ? ImGuiTreeNodeFlags.DefaultOpen : ImGuiTreeNodeFlags.None);
            if (!open) continue;
            DrawRows(list, compact, $"crash{g.Key}");
        }

        if (!compact)
        {
            ImGui.Spacing();
            if (ImGui.Button("Copy report as text")) ImGui.SetClipboardText(ToText(report));
            ImGui.SameLine();
            if (ImGui.Button("Open log folder")) plugin.OpenLogFolder();
        }
    }

    public static void DrawRows(List<LoadEntry> rows, bool compact, string id)
    {
        var flags = ImGuiTableFlags.RowBg | ImGuiTableFlags.BordersInnerV | ImGuiTableFlags.SizingStretchProp;
        var cols = compact ? 3 : 5;
        using var table = ImRaii.Table($"##{id}", cols, flags);
        if (!table) return;
        ImGui.TableSetupColumn("Time", ImGuiTableColumnFlags.WidthFixed);
        if (!compact) ImGui.TableSetupColumn("For", ImGuiTableColumnFlags.WidthFixed);
        ImGui.TableSetupColumn("File", ImGuiTableColumnFlags.WidthStretch, 3f);
        ImGui.TableSetupColumn("From", ImGuiTableColumnFlags.WidthStretch, compact ? 1.2f : 2f);
        if (!compact) ImGui.TableSetupColumn("Check", ImGuiTableColumnFlags.WidthStretch, 1.5f);
        ImGui.TableHeadersRow();

        foreach (var e in rows)
        {
            ImGui.TableNextRow();
            var color = e.Problem != null ? Red : e.IsModel ? Orange : (Vector4?)null;

            ImGui.TableNextColumn();
            ImGui.TextColored(Grey, e.LocalTime.ToString("HH:mm:ss"));
            if (!compact)
            {
                ImGui.TableNextColumn();
                ImGui.TextUnformatted(e.OwnerText);
            }
            ImGui.TableNextColumn();
            var file = compact ? ShortPath(e.GamePath) : e.GamePath;
            if (color is { } c) ImGui.TextColored(c, file);
            else ImGui.TextUnformatted(file);
            if (ImGui.IsItemHovered())
                ImGui.SetTooltip($"{e.GamePath}\nFor: {e.OwnerText}\nFrom: {e.SourceText}\nFile on disk: {e.LocalPath}{(e.Problem != null ? "\nProblem: " + e.Problem : "")}");
            ImGui.TableNextColumn();
            ImGui.TextUnformatted(compact ? Describe.Short(e.Source) : e.SourceText);
            if (!compact)
            {
                ImGui.TableNextColumn();
                if (e.Problem != null) ImGui.TextColored(Red, e.Problem);
            }
        }
    }

    private static string ShortPath(string p)
    {
        var slash = p.LastIndexOf('/');
        return slash >= 0 ? p[(slash + 1)..] : p;
    }

    public static string ToText(CrashReport r)
    {
        var sb = new StringBuilder();
        sb.AppendLine($"CrashWitness report: session {CrashReport.ToLocal(r.SessionStartMs):yyyy-MM-dd HH:mm} to {CrashReport.ToLocal(r.LastActivityMs):HH:mm:ss}, no clean exit.");
        foreach (var l in r.CrashHandlerSummary) sb.AppendLine(l);
        sb.AppendLine();
        foreach (var e in r.Loads)
            sb.AppendLine($"{e.LocalTime:HH:mm:ss.fff}  {e.OwnerText}  {e.GamePath}  [{e.SourceText}]{(e.Problem != null ? "  BROKEN: " + e.Problem : "")}  {e.LocalPath}");
        return sb.ToString();
    }
}
