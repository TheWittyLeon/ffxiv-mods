using System;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using PocketPhoneApi;

namespace OutfitShuffle;

/// <summary>OutfitShuffle's app tile, banner and optional widget on PocketPhone.</summary>
public sealed class PhoneLink : IDisposable
{
    private readonly Plugin plugin;
    private readonly PocketPhoneIpc phone;

    public PhoneLink(Plugin plugin)
    {
        this.plugin = plugin;
        phone = new PocketPhoneIpc(Plugin.PluginInterface, "outfitshuffle");
        phone.RegisterApp("Shuffle", "Random", 0xF27AB8FF, DrawApp);
        if (plugin.Config.ShowWidget) phone.RegisterWidget(56, DrawWidget);
        phone.SetBadge(string.Empty);
    }

    public void Dispose() => phone.Dispose();

    public void Notify(string title, string body = "") => phone.Notify(title, body);

    private void DrawApp(Vector2 pos, Vector2 size, float s)
    {
        var p = plugin;
        if (!p.Shuffler.PhoneReady)
        {
            ImGui.TextWrapped(Ui.NeedsPhone);
            return;
        }
        Ui.MasterSwitch(p);
        Ui.Status(p);
        ImGui.Spacing();

        var w = ImGui.GetContentRegionAvail().X;
        var half = (w - ImGui.GetStyle().ItemSpacing.X) / 2;
        Ui.ShuffleButton(p, half);
        ImGui.SameLine();
        if (ImGui.Button("Settings", new Vector2(half, 0))) p.OpenMainWindow();

        ImGui.Spacing();
        ImGui.TextColored(Ui.Grey, "WHEN");
        var c = p.Config;
        var when = new System.Collections.Generic.List<string>();
        if (c.OnLogin) when.Add("at login");
        if (c.Every) when.Add(c.EveryMinutes % 60 == 0 ? $"every {c.EveryMinutes / 60}h" : $"every {c.EveryMinutes}m");
        if (c.AtTime) when.Add($"daily {c.AtHour:00}:{c.AtMinute:00}");
        ImGui.TextWrapped(when.Count == 0 ? "Only when you press Shuffle now." : string.Join(", ", when));

        ImGui.Spacing();
        var left = ImGui.GetContentRegionAvail().Y;
        Ui.Preview(p, Math.Max(80 * s, left - 4 * s));
    }

    private void DrawWidget(Vector2 pos, Vector2 size, float s)
    {
        var dl = ImGui.GetWindowDrawList();
        var pad = 12 * s;
        var line = ImGui.GetTextLineHeight();
        var ready = plugin.Shuffler.PhoneReady;
        dl.AddText(pos + new Vector2(pad, pad * 0.7f), 0xFFFFFFFF, plugin.Config.Enabled ? "Outfit (shuffle on)" : "Outfit");
        var sub = !ready ? Ui.NeedsPhone
            : plugin.Shuffler.Pending != null && plugin.Shuffler.WaitReason.Length > 0 ? plugin.Shuffler.WaitReason
            : Ui.WearingName(plugin);
        dl.AddText(pos + new Vector2(pad, pad * 0.7f + line + 2 * s), 0xFFC7BCB3, sub);

        // Shuffle button on the right, the rest of the widget opens the app.
        var bw = 70 * s;
        var bh = line + 8 * s;
        var bpos = new Vector2(pos.X + size.X - pad - bw, pos.Y + (size.Y - bh) / 2);
        ImGui.SetCursorScreenPos(pos);
        if (ImGui.InvisibleButton("##osopen", new Vector2(Math.Max(1, size.X - bw - pad * 1.5f), size.Y))) phone.OpenApp();
        ImGui.SetCursorScreenPos(bpos);
        using (Dalamud.Interface.Utility.Raii.ImRaii.Disabled(!ready))
        {
            if (ImGui.Button("Shuffle##oswidget", new Vector2(bw, bh))) plugin.Shuffler.ShuffleNow();
        }
    }
}
