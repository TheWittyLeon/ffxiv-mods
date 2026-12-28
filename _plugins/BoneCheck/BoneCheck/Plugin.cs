using System;
using Dalamud.Game.Command;
using Dalamud.Interface.Windowing;
using Dalamud.IoC;
using Dalamud.Plugin;
using Dalamud.Plugin.Services;

namespace BoneCheck;

public sealed class Plugin : IDalamudPlugin
{
    [PluginService] internal static IDalamudPluginInterface PluginInterface { get; private set; } = null!;
    [PluginService] internal static ICommandManager CommandManager { get; private set; } = null!;
    [PluginService] internal static IClientState ClientState { get; private set; } = null!;
    [PluginService] internal static IObjectTable ObjectTable { get; private set; } = null!;
    [PluginService] internal static ICondition Condition { get; private set; } = null!;
    [PluginService] internal static IFramework Framework { get; private set; } = null!;
    [PluginService] internal static IChatGui ChatGui { get; private set; } = null!;
    [PluginService] internal static IPluginLog Log { get; private set; } = null!;

    private const string Command = "/bonecheck";

    public Configuration Config { get; }
    public Checker Checker { get; }
    public ReportView View { get; }

    public readonly WindowSystem WindowSystem = new("BoneCheck");
    private readonly MainWindow mainWindow;
    private readonly PhoneLink phoneLink;

    public Plugin()
    {
        Config = PluginInterface.GetPluginConfig() as Configuration ?? new Configuration();
        Checker = new Checker(Config);
        View = new ReportView(this);

        mainWindow = new MainWindow(this);
        WindowSystem.AddWindow(mainWindow);
        phoneLink = new PhoneLink(this);

        CommandManager.AddHandler(Command, new CommandInfo(OnCommand)
        {
            HelpMessage = "Open BoneCheck: shows Customize+ templates that change bones your body doesn't have.",
        });

        PluginInterface.UiBuilder.Draw += WindowSystem.Draw;
        PluginInterface.UiBuilder.OpenMainUi += mainWindow.Toggle;
        PluginInterface.UiBuilder.OpenConfigUi += mainWindow.Toggle;
        Framework.Update += OnUpdate;
    }

    private void OnUpdate(IFramework _)
    {
        try { Checker.Update(); }
        catch (Exception e) { Log.Error(e, "BoneCheck: update failed"); }
    }

    private void OnCommand(string command, string args) => mainWindow.Toggle();

    public void OpenMainWindow() => mainWindow.IsOpen = true;

    public void SetIgnored(Guid templateId, bool ignored)
    {
        lock (Config.IgnoredTemplates)
        {
            if (ignored) Config.IgnoredTemplates.Add(templateId);
            else Config.IgnoredTemplates.Remove(templateId);
            Config.Save();
        }
        Checker.Now();
    }

    public void Dispose()
    {
        Framework.Update -= OnUpdate;
        phoneLink.Dispose();
        Checker.Dispose();
        PluginInterface.UiBuilder.Draw -= WindowSystem.Draw;
        PluginInterface.UiBuilder.OpenMainUi -= mainWindow.Toggle;
        PluginInterface.UiBuilder.OpenConfigUi -= mainWindow.Toggle;
        WindowSystem.RemoveAllWindows();
        CommandManager.RemoveHandler(Command);
    }
}
