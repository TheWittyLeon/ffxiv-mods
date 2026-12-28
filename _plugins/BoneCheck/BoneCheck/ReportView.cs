using System;
using System.Linq;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface.Utility.Raii;

namespace BoneCheck;

/// <summary>Draws a report. Shared by the BoneCheck window and the phone app (compact).</summary>
public sealed class ReportView
{
    private static readonly Vector4 Muted = new(0.7f, 0.72f, 0.78f, 1f);
    private static readonly Vector4 Bad = new(1f, 0.45f, 0.4f, 1f);
    private static readonly Vector4 Warn = new(1f, 0.8f, 0.35f, 1f);
    private static readonly Vector4 Good = new(0.45f, 0.9f, 0.55f, 1f);

    private readonly Plugin plugin;

    public ReportView(Plugin plugin) => this.plugin = plugin;

    public void Draw(bool compact)
    {
        var r = plugin.Checker.Current;
        var problems = r.ProblemCount;
        var color = !r.Ready ? Muted : problems > 0 ? Bad : r.OddCount > 0 ? Warn : Good;
        ImGui.PushTextWrapPos(0);
        ImGui.TextColored(color, r.Status);
        ImGui.PopTextWrapPos();

        if (r.ProfileName.Length > 0) Row("Profile", r.ProfileName);
        if (r.SkeletonBoneCount > 0) Row("Your bones", r.SkeletonBoneCount.ToString());
        if (r.Ready) Row("Checked", $"{(int)(DateTime.Now - r.Time).TotalSeconds}s ago");

        var w = ImGui.GetContentRegionAvail().X;
        if (ImGui.Button("Check now", new Vector2(compact ? w : 0, 0))) plugin.Checker.Now();

        foreach (var t in r.Templates)
        {
            if (t.Ignored && compact) continue;
            ImGui.Spacing();
            ImGui.Separator();
            using var id = ImRaii.PushId(t.Id.ToString());
            DrawTemplate(r, t, compact);
        }

        var hidden = r.Templates.Count(t => t.Ignored);
        if (compact && hidden > 0)
        {
            ImGui.Spacing();
            ImGui.TextDisabled($"{hidden} ignored template{(hidden == 1 ? "" : "s")} hidden.");
        }

        if (!compact && r.Penumbra is { } f)
        {
            ImGui.Spacing();
            ImGui.Separator();
            ImGui.TextColored(Muted, "WHERE YOUR BODY COMES FROM (Penumbra)");
            Row("Body model", f.BodyModelFrom == null ? "no bare-body file loaded right now" : WithPrio(f.BodyModelFrom, f.BodyModelPriority));
            Row("Body skeleton", f.BodySkeletonFrom == null ? "not reported" : WithPrio(f.BodySkeletonFrom, f.BodySkeletonPriority));
            if (f.IvcsMods.Count > 0)
            {
                ImGui.TextColored(Muted, "IVCS mods found:");
                foreach (var m in f.IvcsMods)
                    ImGui.BulletText($"{m.Name}: {(m.Enabled ? $"on, priority {m.Priority}" : "off")}");
            }
            ImGui.TextDisabled($"Penumbra info from {(int)(DateTime.Now - f.Read).TotalSeconds}s ago.");
        }
    }

    private void DrawTemplate(Report r, TemplateResult t, bool compact)
    {
        var tColor = t.Ignored ? Muted : t.HasMissing ? Bad : t.OddBones.Count > 0 ? Warn : Good;
        ImGui.TextColored(tColor, t.Name);
        ImGui.SameLine();
        ImGui.TextDisabled(t.Ignored ? "(ignored)" : $"({t.ChangedBones} bone{(t.ChangedBones == 1 ? "" : "s")} changed)");

        if (t.HasMissing)
        {
            ImGui.PushTextWrapPos(0);
            ImGui.TextUnformatted($"{t.MissingBones.Count} of them {(t.MissingBones.Count == 1 ? "is" : "are")} not on your body, so that part does nothing:");
            foreach (var (key, text, bones) in Hints.Explain(t.MissingBones))
            {
                var shown = compact ? bones.Take(6).ToList() : bones;
                ImGui.Indent();
                ImGui.TextColored(Bad, string.Join(", ", shown) + (shown.Count < bones.Count ? $" and {bones.Count - shown.Count} more" : string.Empty));
                ImGui.TextColored(Muted, text);
                if (key == "ivcs" && Hints.IvcsAdvice(r.Penumbra) is { } advice) ImGui.TextUnformatted(advice);
                ImGui.Unindent();
            }
            ImGui.PopTextWrapPos();
        }
        else if (!t.Ignored)
        {
            ImGui.TextColored(Muted, "All its bones are on your body.");
        }

        if (t.OddBones.Count > 0)
        {
            ImGui.PushTextWrapPos(0);
            ImGui.TextColored(Warn, "Odd scaling:");
            foreach (var o in compact ? t.OddBones.Take(5) : t.OddBones) ImGui.BulletText(o);
            ImGui.PopTextWrapPos();
        }

        if (t.HasMissing || t.OddBones.Count > 0 || t.Ignored)
        {
            if (ImGui.SmallButton(t.Ignored ? "Warn me again" : "Ignore this template"))
                plugin.SetIgnored(t.Id, !t.Ignored);
            if (ImGui.IsItemHovered())
                ImGui.SetTooltip(t.Ignored ? "Count this template again." : "Stop warning about this template (you can undo this).");
        }
    }

    private static string WithPrio(string name, int? prio) => prio is { } p ? $"{name} (priority {p})" : name;

    private static void Row(string label, string value)
    {
        ImGui.TextColored(Muted, label);
        ImGui.SameLine(ImGui.GetFontSize() * 6.5f);
        ImGui.TextUnformatted(value);
    }
}
