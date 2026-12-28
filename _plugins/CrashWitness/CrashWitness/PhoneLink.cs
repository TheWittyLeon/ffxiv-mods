using System;
using System.Numerics;
using CrashWitness.Windows;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface.Utility.Raii;
using PocketPhoneApi;

namespace CrashWitness;

/// <summary>Optional PocketPhone app. Does nothing when PocketPhone isn't installed.</summary>
public sealed class PhoneLink : IDisposable
{
    private readonly Plugin plugin;
    private readonly PocketPhoneIpc phone;
    private string lastBadge = "?";
    private bool liveTab;

    public PhoneLink(Plugin plugin)
    {
        this.plugin = plugin;
        phone = new PocketPhoneIpc(Plugin.PluginInterface, "crashwitness");
        phone.RegisterApp("CrashWitness", "CarCrash", 0xE0533AFF, DrawApp);
    }

    public void Notify(string title, string body) => phone.Notify(title, body);

    /// <summary>Framework thread.</summary>
    public void Update()
    {
        var badge = plugin.CrashUnseen ? "!" : string.Empty;
        if (badge == lastBadge) return;
        lastBadge = badge;
        phone.SetBadge(badge);
    }

    private void DrawApp(Vector2 pos, Vector2 size, float scale)
    {
        var w = ImGui.GetContentRegionAvail().X;
        var half = (w - ImGui.GetStyle().ItemSpacing.X) / 2;
        using (ImRaii.PushColor(ImGuiCol.Button, ImGui.GetColorU32(ImGuiCol.ButtonActive), !liveTab))
            if (ImGui.Button("Last crash", new Vector2(half, 0))) liveTab = false;
        ImGui.SameLine();
        using (ImRaii.PushColor(ImGuiCol.Button, ImGui.GetColorU32(ImGuiCol.ButtonActive), liveTab))
            if (ImGui.Button("Live", new Vector2(half, 0))) liveTab = true;

        using (ImRaii.Child("##cwphone", new Vector2(w, Math.Max(50 * scale, ImGui.GetContentRegionAvail().Y - ImGui.GetFrameHeightWithSpacing()))))
        {
            if (liveTab) plugin.MainWindow.DrawLive(true);
            else ReportView.DrawCrash(plugin, true);
        }

        if (ImGui.Button("Open full window", new Vector2(w, 0)))
        {
            if (liveTab) plugin.MainWindow.IsOpen = true;
            else plugin.MainWindow.OpenCrash();
        }
    }

    public void Dispose() => phone.Dispose();
}
