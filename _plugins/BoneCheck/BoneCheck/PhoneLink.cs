using System;
using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using PocketPhoneApi;

namespace BoneCheck;

/// <summary>
/// BoneCheck on PocketPhone: an app tile with a badge (templates with missing bones) and one banner per new problem.
/// Does nothing when PocketPhone isn't installed; then a chat line stands in for the banner (if switched on).
/// </summary>
public sealed class PhoneLink : IDisposable
{
    private readonly Plugin plugin;
    private readonly PocketPhoneIpc phone;

    private string lastBadge = "?";
    // A problem must show up in two checks in a row before we tell anyone (a redraw briefly drops bones).
    private HashSet<string> seenLastTime = new();
    private readonly HashSet<string> told = new();

    public PhoneLink(Plugin plugin)
    {
        this.plugin = plugin;
        phone = new PocketPhoneIpc(Plugin.PluginInterface, "bonecheck");
        phone.RegisterApp("BoneCheck", "Bone", 0xE8DCC0FF, DrawApp);
        plugin.Checker.Checked += OnChecked;
    }

    public void Dispose()
    {
        plugin.Checker.Checked -= OnChecked;
        phone.Dispose();
    }

    private void OnChecked(Report r)
    {
        if (!r.Ready) return; // not loaded / between areas: keep badge and memory as they are

        var badge = r.ProblemCount > 0 ? r.ProblemCount.ToString() : string.Empty;
        if (badge != lastBadge)
        {
            lastBadge = badge;
            phone.SetBadge(badge);
        }

        var now = new Dictionary<string, TemplateResult>();
        foreach (var t in r.Templates.Where(t => !t.Ignored && t.HasMissing))
            now[$"{t.Id}|{string.Join(",", t.MissingBones)}"] = t;

        foreach (var (key, t) in now)
        {
            if (told.Contains(key) || !seenLastTime.Contains(key)) continue;
            told.Add(key);
            var first = t.MissingBones.First();
            var more = t.MissingBones.Count > 1 ? $" and {t.MissingBones.Count - 1} more" : string.Empty;
            var title = "Bones missing";
            var body = $"\"{t.Name}\" changes {first}{more}, but your body doesn't have {(t.MissingBones.Count == 1 ? "it" : "them")}.";
            Plugin.Log.Information($"BoneCheck: {t.Name} is missing {t.MissingBones.Count} bone(s): {string.Join(", ", t.MissingBones.Take(10))}");
            Tell(title, body);
        }

        // Fixed problems are forgotten, so they're reported again if they come back.
        told.RemoveWhere(k => !now.ContainsKey(k));
        seenLastTime = now.Keys.ToHashSet();
    }

    private void Tell(string title, string body)
    {
        var cfg = plugin.Config;
        var shown = cfg.PhoneBanners && phone.Notify(title, body);
        if (!shown && cfg.ChatWhenNoPhone && !(cfg.PhoneBanners && phone.Available))
            Plugin.ChatGui.Print($"{body} Type /bonecheck for details.", "BoneCheck");
    }

    private void DrawApp(Vector2 pos, Vector2 size, float scale)
    {
        plugin.View.Draw(true);
        ImGui.Spacing();
        if (ImGui.Button("Open BoneCheck window", new Vector2(ImGui.GetContentRegionAvail().X, 0))) plugin.OpenMainWindow();
    }
}
