using System;
using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface.Utility.Raii;

namespace OutfitShuffle;

/// <summary>Bits of UI shared by the window and the phone app.</summary>
public static class Ui
{
    public static readonly Vector4 Grey = new(0.7f, 0.72f, 0.78f, 1f);
    public static readonly Vector4 Pink = new(1f, 0.55f, 0.78f, 1f);
    public static readonly Vector4 Warn = new(1f, 0.75f, 0.4f, 1f);
    public const string NeedsPhone = "Needs PocketPhone's Looks app";

    public static string FolderLabel(string f) => f.Length == 0 ? "(Top level)" : f;

    public static string WearingName(Plugin p)
    {
        var id = p.Shuffler.WearingId;
        if (id.Length == 0) return "-";
        return p.Shuffler.Looks.FirstOrDefault(l => l.Id == id)?.Name ?? "-";
    }

    /// <summary>Status lines: current look, what's waiting and when the next shuffle is.</summary>
    public static void Status(Plugin p)
    {
        var s = p.Shuffler;
        if (!s.PhoneReady)
        {
            ImGui.TextColored(Warn, NeedsPhone);
            return;
        }
        ImGui.TextColored(Grey, "Wearing");
        ImGui.SameLine();
        ImGui.TextUnformatted(WearingName(p));
        if (s.Pending != null)
            ImGui.TextColored(Warn, s.WaitReason.Length > 0 ? $"{s.WaitReason} ({s.Pending})" : $"Shuffling... ({s.Pending})");
        else if (s.LastMessage.Length > 0)
            ImGui.TextColored(Grey, s.LastMessage);

        if (!p.Config.Enabled) return;
        var next = new[] { s.NextInterval, s.NextDaily }.Min();
        if (next != DateTime.MaxValue)
        {
            ImGui.TextColored(Grey, "Next shuffle");
            ImGui.SameLine();
            ImGui.TextUnformatted(next.Date == DateTime.Today ? next.ToString("HH:mm") : next.ToString("ddd HH:mm"));
        }
        else if (!p.Config.OnLogin)
            ImGui.TextColored(Grey, "No \"when\" is ticked yet.");
    }

    public static bool MasterSwitch(Plugin p)
    {
        var on = p.Config.Enabled;
        using (ImRaii.PushColor(ImGuiCol.Text, Pink, on))
        {
            if (!ImGui.Checkbox("Shuffle my outfit", ref on)) return false;
        }
        p.Config.Enabled = on;
        p.Config.Save();
        return true;
    }

    public static void ShuffleButton(Plugin p, float width)
    {
        using var dis = ImRaii.Disabled(!p.Shuffler.PhoneReady);
        if (ImGui.Button("Shuffle now", new Vector2(width, 0))) p.Shuffler.ShuffleNow();
    }

    /// <summary>Which looks match the rules right now.</summary>
    public static void Preview(Plugin p, float height)
    {
        var s = p.Shuffler;
        if (!s.PhoneReady) return;
        var (pool, rule) = s.CurrentPool();
        var cands = s.Candidates(pool).Select(l => l.Id).ToHashSet();
        ImGui.TextColored(Grey, $"Matching now: {pool.Count} look{(pool.Count == 1 ? "" : "s")} ({rule})");
        using var child = ImRaii.Child("##preview", new Vector2(-1, height), true);
        if (!child) return;
        if (pool.Count == 0) ImGui.TextWrapped(s.Looks.Count == 0 ? "No looks saved in the phone yet." : "No looks in these folders.");
        foreach (var l in pool)
        {
            var tag = l.Id == s.WearingId ? "  (wearing)" : cands.Contains(l.Id) ? "" : "  (worn recently)";
            if (tag.Length > 0) ImGui.TextDisabled(l.Name + tag);
            else ImGui.TextUnformatted(l.Name);
            if (l.Folder.Length > 0)
            {
                ImGui.SameLine();
                ImGui.TextColored(Grey, $"- {l.Folder}");
            }
        }
    }

    /// <summary>Tick-box folder tree. Returns true when the list changed.</summary>
    public static bool FolderPicker(Plugin p, string id, List<string> chosen, float height)
    {
        var changed = false;
        var tree = p.Shuffler.FolderTree;
        using var push = ImRaii.PushId(id);
        using var child = ImRaii.Child("##folders", new Vector2(-1, height), true);
        if (!child) return false;
        if (!p.Shuffler.PhoneReady)
        {
            ImGui.TextColored(Warn, NeedsPhone);
        }
        // Folders saved before but gone from the phone still show, so they can be unticked.
        var all = tree.Concat(chosen.Where(c => !tree.Contains(c, StringComparer.OrdinalIgnoreCase))).ToList();
        foreach (var f in all)
        {
            var depth = f.Length == 0 ? 0 : f.Count(ch => ch == '/');
            var name = f.Length == 0 ? "(Top level)" : f[(f.LastIndexOf('/') + 1)..];
            var missing = !tree.Contains(f, StringComparer.OrdinalIgnoreCase);
            var on = chosen.Contains(f, StringComparer.OrdinalIgnoreCase);
            if (depth > 0) ImGui.Indent(depth * ImGui.GetFontSize());
            var count = p.Shuffler.Looks.Count(l => string.Equals(l.Folder, f, StringComparison.OrdinalIgnoreCase));
            if (ImGui.Checkbox($"{name}{(missing ? "  (gone)" : $"  ({count})")}##{f}", ref on))
            {
                chosen.RemoveAll(c => string.Equals(c, f, StringComparison.OrdinalIgnoreCase));
                if (on) chosen.Add(f);
                changed = true;
            }
            if (depth > 0) ImGui.Unindent(depth * ImGui.GetFontSize());
        }
        if (changed) p.Config.Save();
        return changed;
    }

    public static string Summary(List<string> folders) =>
        folders.Count == 0 ? "none" : string.Join(", ", folders.Select(FolderLabel));
}
