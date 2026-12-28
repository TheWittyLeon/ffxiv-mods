using System;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using PocketPhoneApi;

namespace NodePlanner;

/// <summary>
/// NodePlanner on PocketPhone: an app tile (badge = items up right now), a small home widget with the next
/// window, and banners. Does nothing when PocketPhone isn't installed.
/// </summary>
public sealed class PhoneLink : IDisposable
{
    private readonly Plugin plugin;
    private readonly PocketPhoneIpc phone;
    private string lastBadge = "?";

    public PhoneLink(Plugin plugin)
    {
        this.plugin = plugin;
        phone = new PocketPhoneIpc(Plugin.PluginInterface, "nodeplanner");
        phone.RegisterApp("Nodes", "CalendarAlt", 0xF5A623FF, DrawApp);
        phone.RegisterWidget(60, DrawWidget);
    }

    public void Dispose() => phone.Dispose();

    /// <summary>False when the phone isn't there (caller falls back to Dalamud's own banners).</summary>
    public bool Notify(string title, string body) => phone.Notify(title, body);

    /// <summary>Called once a second from the framework thread.</summary>
    public void Update()
    {
        var up = plugin.Planner.UpCount;
        var badge = up > 0 ? up.ToString() : string.Empty;
        if (badge == lastBadge) return;
        lastBadge = badge;
        phone.SetBadge(badge);
    }

    private void DrawApp(Vector2 pos, Vector2 size, float scale)
    {
        var p = plugin.Planner;
        ImGui.TextColored(Ui.Amber, $"Eorzea time {EorzeaClock.Hhmm((int)EorzeaClock.Minute)}");
        var items = p.Active;
        if (items.Count == 0)
        {
            ImGui.TextWrapped(p.Data == null ? "Reading gathering data..." : "No timed items on your Farm list or pinned.");
        }
        else
        {
            ImGui.Spacing();
            Ui.Timeline(items, 0, Math.Max(6f, 8f * scale), scale);
            ImGui.Spacing();
            ImGui.TextColored(Ui.Dim, "NEXT UP");
            Ui.NextUp(items, scale, compact: true);
        }
        ImGui.Spacing();
        if (ImGui.Button("Open NodePlanner", new Vector2(ImGui.GetContentRegionAvail().X, 0))) plugin.OpenMainWindow();
    }

    private void DrawWidget(Vector2 pos, Vector2 size, float scale)
    {
        var dl = ImGui.GetWindowDrawList();
        var pad = 12 * scale;
        var line = ImGui.GetTextLineHeight();
        var items = plugin.Planner.Active;
        string text, sub;
        if (items.Count == 0)
        {
            text = "Nothing to watch";
            sub = "Pin items or add timed ones to Farm";
        }
        else
        {
            // Next to open (or the one up now if nothing else is coming sooner).
            Tracked next = items[0];
            foreach (var t in items)
                if (!t.Up) { next = t; break; }
            text = next.Short;
            sub = plugin.Planner.UpCount > 0 ? $"{next.Zone} · {plugin.Planner.UpCount} up now" : $"Next timed node · {next.Zone}";
        }
        var y = pos.Y + (size.Y - 2 * line - 2 * scale) / 2;
        dl.AddText(new Vector2(pos.X + pad, y), 0xFF23A6F5, text);
        dl.AddText(new Vector2(pos.X + pad, y + line + 2 * scale), 0xFFC7BCB3, sub);

        ImGui.SetCursorScreenPos(pos);
        if (ImGui.InvisibleButton("##nodeplannerwidget", size)) phone.OpenApp();
    }
}
