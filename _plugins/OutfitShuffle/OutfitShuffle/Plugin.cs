using Dalamud.Game.Command;
using Dalamud.Interface.Windowing;
using Dalamud.IoC;
using Dalamud.Plugin;
using Dalamud.Plugin.Services;
using OutfitShuffle.Windows;

namespace OutfitShuffle;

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

    private const string Command = "/outfitshuffle";

    public Configuration Config { get; }
    public Shuffler Shuffler { get; }

    public readonly WindowSystem WindowSystem = new("OutfitShuffle");
    private readonly MainWindow mainWindow;
    private PhoneLink phoneLink;

    public Plugin()
    {
        Config = PluginInterface.GetPluginConfig() as Configuration ?? new Configuration();
        Config.EveryMinutes = System.Math.Max(15, Config.EveryMinutes);

        Shuffler = new Shuffler(this);
        mainWindow = new MainWindow(this);
        WindowSystem.AddWindow(mainWindow);
        phoneLink = new PhoneLink(this);
        Shuffler.Shuffled += OnShuffled;

        CommandManager.AddHandler(Command, new CommandInfo(OnCommand)
        {
            HelpMessage = "Open OutfitShuffle. \"/outfitshuffle now\" wears a random look, \"on\" / \"off\" flips the master switch.",
        });

        PluginInterface.UiBuilder.Draw += WindowSystem.Draw;
        PluginInterface.UiBuilder.OpenMainUi += mainWindow.Toggle;
        PluginInterface.UiBuilder.OpenConfigUi += mainWindow.Toggle;
        Framework.Update += OnUpdate;
    }

    private void OnUpdate(IFramework _)
    {
        try { Shuffler.Update(); }
        catch (System.Exception e) { Log.Error(e, "OutfitShuffle update failed"); }
    }

    private void OnShuffled(LookInfo look) => phoneLink.Notify("Shuffled: " + look.Name);

    /// <summary>Turns the phone widget on or off (the phone has no "remove widget", so the link is rebuilt).</summary>
    public void SetWidget(bool on)
    {
        Config.ShowWidget = on;
        Config.Save();
        phoneLink.Dispose();
        phoneLink = new PhoneLink(this);
    }

    private void OnCommand(string command, string args)
    {
        switch (args.Trim().ToLowerInvariant())
        {
            case "now":
            case "shuffle":
                Shuffler.ShuffleNow();
                break;
            case "on":
                Config.Enabled = true;
                Config.Save();
                ChatGui.Print("[OutfitShuffle] Shuffle my outfit: on");
                break;
            case "off":
                Config.Enabled = false;
                Config.Save();
                ChatGui.Print("[OutfitShuffle] Shuffle my outfit: off");
                break;
            default:
                mainWindow.Toggle();
                break;
        }
    }

    public void OpenMainWindow() => mainWindow.IsOpen = true;

    public void Dispose()
    {
        Framework.Update -= OnUpdate;
        Shuffler.Shuffled -= OnShuffled;
        phoneLink.Dispose();
        Shuffler.Dispose();
        PluginInterface.UiBuilder.Draw -= WindowSystem.Draw;
        PluginInterface.UiBuilder.OpenMainUi -= mainWindow.Toggle;
        PluginInterface.UiBuilder.OpenConfigUi -= mainWindow.Toggle;
        WindowSystem.RemoveAllWindows();
        CommandManager.RemoveHandler(Command);
    }
}
