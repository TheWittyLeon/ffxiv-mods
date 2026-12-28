using System;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface;
using PocketPhone.Phone;

namespace PocketPhone.Apps;

/// <summary>A home-screen tile the user made that runs one slash command (set up in Settings).</summary>
public sealed class ShortcutApp : PhoneApp
{
    private readonly Shortcut sc;
    private bool closeNext;
    private string result = string.Empty;

    public ShortcutApp(Plugin plugin, Shortcut sc) : base(plugin) => this.sc = sc;

    public override string Id => "shortcut-" + sc.Id.ToString("N")[..8];
    public override string Name => sc.Name.Length > 0 ? sc.Name : "Shortcut";
    public override FontAwesomeIcon Icon => Enum.TryParse<FontAwesomeIcon>(sc.Icon, true, out var i) ? i : FontAwesomeIcon.Bolt;
    public override Vector4 Accent => sc.Accent;
    public override bool External => true;

    /// <summary>Runs a user's command: a plugin command if one is registered, otherwise a game text command.</summary>
    public static string Run(string command)
    {
        var cmd = command.Trim();
        if (!cmd.StartsWith('/') || cmd.Contains('\n') || cmd.Length > 200) return "That isn't a single /command.";
        try
        {
            if (GameChat.PluginCommand(cmd)) return $"Ran {cmd}";
            GameChat.Command(cmd);
            return $"Ran {cmd}";
        }
        catch (Exception e)
        {
            Plugin.Log.Warning(e, "Shortcut command failed");
            return $"Could not run {cmd}";
        }
    }

    public override void OnOpened()
    {
        result = Run(sc.Command);
        closeNext = result.StartsWith("Ran ", StringComparison.Ordinal);
    }

    public override void Update()
    {
        if (!closeNext) return;
        closeNext = false;
        if (Plugin.CurrentApp == this) Plugin.CloseCurrentApp();
    }

    public override void Draw(AppRect rect)
    {
        ImGui.TextWrapped(result.Length > 0 ? result : sc.Command);
        if (ImGui.Button("Run again")) result = Run(sc.Command);
        ImGui.TextColored(PhoneUi.TextDim, "Edit shortcuts in Settings.");
    }
}
