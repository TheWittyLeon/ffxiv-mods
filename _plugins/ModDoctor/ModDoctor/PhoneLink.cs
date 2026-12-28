using System;
using System.Linq;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using ModDoctor.Checks;
using ModDoctor.Windows;
using PocketPhoneApi;

namespace ModDoctor;

/// <summary>
/// Optional link to PocketPhone: a ModDoctor app tile, a badge with the number of broken models and a banner
/// when a scan finishes. Does nothing at all when PocketPhone isn't installed.
/// </summary>
public sealed class PhoneLink : IDisposable
{
    private const int MaxListed = 12;

    private readonly Plugin plugin;
    private readonly Views views;
    private readonly PocketPhoneIpc phone;

    public PhoneLink(Plugin plugin, Views views)
    {
        this.plugin = plugin;
        this.views = views;
        phone = new PocketPhoneIpc(Plugin.PluginInterface, "moddoctor");
        phone.RegisterApp("ModDoctor", "Stethoscope", 0x2EC4A6FF, DrawApp);
        plugin.Scanner.Finished += OnScanFinished;
    }

    public void Dispose()
    {
        plugin.Scanner.Finished -= OnScanFinished;
        phone.Dispose();
    }

    // Raised on the scan's background task: IPC belongs on the framework thread.
    private void OnScanFinished(ScanReport r)
    {
        var broken = r.Count(Severity.Broken);
        var warnings = r.Count(Severity.Suspicious) + r.Count(Severity.Note);
        Plugin.Framework.RunOnFrameworkThread(() =>
        {
            phone.SetBadge(broken > 0 ? Math.Min(broken, 999).ToString() : string.Empty);
            phone.Notify($"Scan done: {broken} broken model{(broken == 1 ? "" : "s")}, {warnings} warning{(warnings == 1 ? "" : "s")}",
                         broken > 0 ? "Open ModDoctor to see which mods." : "No damaged models found.");
        });
    }

    private void DrawApp(Vector2 pos, Vector2 size, float scale)
    {
        ImGui.TextColored(Views.Grey, "MODEL CHECK");
        views.DrawScanControls();
        var r = plugin.Scanner.Last;
        if (r != null)
        {
            views.DrawSummary(r);
            var bad = r.Problems.Where(p => p.Severity == Severity.Broken).Take(MaxListed).ToList();
            if (bad.Count > 0)
            {
                ImGui.Spacing();
                ImGui.TextColored(Views.Grey, "BROKEN MODELS");
                foreach (var b in bad)
                {
                    ImGui.TextColored(Views.Red, b.ModName);
                    ImGui.TextWrapped(b.RelPath);
                    if (ImGui.IsItemHovered()) ImGui.SetTooltip(string.Join("\n", b.Reasons));
                }
                var more = r.Count(Severity.Broken) - bad.Count;
                if (more > 0) ImGui.TextDisabled($"...and {more} more.");
            }
        }
        else if (!plugin.Scanner.Running)
        {
            ImGui.TextWrapped("Checks every model in your Penumbra mods for damage that can crash the game.");
        }

        var a = plugin.Analyzer.Last;
        ImGui.Spacing();
        ImGui.TextColored(Views.Grey, "LAYER ORDER");
        if (a == null) ImGui.TextWrapped("Not checked yet.");
        else if (a.Layers.Count == 0) ImGui.TextColored(Views.Green, "No add-ons in the wrong order.");
        else
            foreach (var l in a.Layers.Take(5))
                ImGui.TextWrapped($"Raise \"{l.AddOn.Name}\" above \"{l.Base.Name}\".");
        if (!plugin.Analyzer.Running && ImGui.Button(a == null ? "Check layer order" : "Check again")) plugin.Analyzer.Start();

        ImGui.Spacing();
        if (ImGui.Button("Open ModDoctor", new Vector2(ImGui.GetContentRegionAvail().X, 0))) plugin.OpenMainWindow();
    }
}
