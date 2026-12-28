using System;
using Dalamud.Game.Command;
using Dalamud.Interface.ImGuiNotification;
using Dalamud.Interface.Windowing;
using Dalamud.IoC;
using Dalamud.Plugin;
using Dalamud.Plugin.Services;

namespace NodePlanner;

public sealed class Plugin : IDalamudPlugin
{
    [PluginService] internal static IDalamudPluginInterface PluginInterface { get; private set; } = null!;
    [PluginService] internal static ICommandManager CommandManager { get; private set; } = null!;
    [PluginService] internal static IClientState ClientState { get; private set; } = null!;
    [PluginService] internal static IDataManager DataManager { get; private set; } = null!;
    [PluginService] internal static IFramework Framework { get; private set; } = null!;
    [PluginService] internal static IChatGui ChatGui { get; private set; } = null!;
    [PluginService] internal static INotificationManager NotificationManager { get; private set; } = null!;
    [PluginService] internal static ITextureProvider TextureProvider { get; private set; } = null!;
    [PluginService] internal static IPluginLog Log { get; private set; } = null!;

    private const string Command = "/nodeplanner";

    public Configuration Config { get; }
    public Planner Planner { get; }

    public readonly WindowSystem WindowSystem = new("NodePlanner");
    private readonly MainWindow mainWindow;
    private readonly PhoneLink phoneLink;
    private DateTime nextPhoneUpdate = DateTime.MinValue;

    public Plugin()
    {
        Config = PluginInterface.GetPluginConfig() as Configuration ?? new Configuration();
        Planner = new Planner(this);
        mainWindow = new MainWindow(this);
        WindowSystem.AddWindow(mainWindow);
        phoneLink = new PhoneLink(this);

        CommandManager.AddHandler(Command, new CommandInfo(OnCommand)
        {
            HelpMessage = "Open NodePlanner (timed gathering node calendar). \"/nodeplanner settings\" opens the settings.",
        });

        PluginInterface.UiBuilder.Draw += WindowSystem.Draw;
        PluginInterface.UiBuilder.OpenMainUi += mainWindow.Toggle;
        PluginInterface.UiBuilder.OpenConfigUi += mainWindow.OpenSettings;
        Framework.Update += OnUpdate;
    }

    private void OnUpdate(IFramework _)
    {
        try { Planner.Update(); }
        catch (Exception e) { Log.Error(e, "NodePlanner update failed"); }

        if (DateTime.UtcNow < nextPhoneUpdate) return;
        nextPhoneUpdate = DateTime.UtcNow.AddSeconds(1);
        phoneLink.Update();
    }

    private void OnCommand(string command, string args)
    {
        if (args.Trim().Equals("settings", StringComparison.OrdinalIgnoreCase)) mainWindow.OpenSettings();
        else mainWindow.Toggle();
    }

    public void OpenMainWindow() => mainWindow.IsOpen = true;

    /// <summary>Phone banner if the phone is there, otherwise Dalamud's pop-up or a chat line.</summary>
    public void SendBanner(string title, string body)
    {
        if (phoneLink.Notify(title, body)) return;
        if (Config.FallbackStyle == BannerStyle.Chat)
        {
            ChatGui.Print($"{title}: {body}", "NodePlanner");
            return;
        }
        NotificationManager.AddNotification(new Notification
        {
            Title = title,
            Content = body,
            Type = NotificationType.Info,
            InitialDuration = TimeSpan.FromSeconds(10),
        });
    }

    public void Dispose()
    {
        Framework.Update -= OnUpdate;
        PluginInterface.UiBuilder.Draw -= WindowSystem.Draw;
        PluginInterface.UiBuilder.OpenMainUi -= mainWindow.Toggle;
        PluginInterface.UiBuilder.OpenConfigUi -= mainWindow.OpenSettings;
        CommandManager.RemoveHandler(Command);
        WindowSystem.RemoveAllWindows();
        phoneLink.Dispose();
        Planner.Dispose();
    }
}
