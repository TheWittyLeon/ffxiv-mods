using Dalamud.Game.Command;
using Dalamud.Interface.Windowing;
using Dalamud.IoC;
using Dalamud.Plugin;
using Dalamud.Plugin.Services;

namespace ModTestBench;

public sealed class Plugin : IDalamudPlugin
{
    [PluginService] internal static IDalamudPluginInterface PluginInterface { get; private set; } = null!;
    [PluginService] internal static ICommandManager CommandManager { get; private set; } = null!;
    [PluginService] internal static IClientState ClientState { get; private set; } = null!;
    [PluginService] internal static IObjectTable ObjectTable { get; private set; } = null!;
    [PluginService] internal static IDataManager DataManager { get; private set; } = null!;
    [PluginService] internal static IFramework Framework { get; private set; } = null!;
    [PluginService] internal static IPluginLog Log { get; private set; } = null!;

    private const string Command = "/testbench";

    public Configuration Config { get; }
    public Bench Bench { get; }
    public TestPacks Packs { get; } = new();
    public BenchUi Ui { get; }

    public readonly WindowSystem WindowSystem = new("ModTestBench");
    private readonly MainWindow mainWindow;
    private readonly PhoneLink phoneLink;

    public Plugin()
    {
        Config = PluginInterface.GetPluginConfig() as Configuration ?? new Configuration();
        Bench = new Bench(this);
        Ui = new BenchUi(this);
        mainWindow = new MainWindow(this);
        WindowSystem.AddWindow(mainWindow);
        phoneLink = new PhoneLink(this);

        CommandManager.AddHandler(Command, new CommandInfo(OnCommand)
        {
            HelpMessage = "Open the Mod Test Bench. \"/testbench back\" puts everything back.",
        });

        PluginInterface.UiBuilder.Draw += WindowSystem.Draw;
        PluginInterface.UiBuilder.OpenMainUi += mainWindow.Toggle;
        Framework.Update += OnUpdate;
        ClientState.Logout += OnLogout;
    }

    private void OnUpdate(IFramework _)
    {
        Bench.Update();
        phoneLink.Update();
    }

    private void OnLogout(int type, int code) => Bench.OnLogout();

    private void OnCommand(string command, string args)
    {
        switch (args.Trim().ToLowerInvariant())
        {
            case "back":
            case "off":
            case "reset":
                Bench.RequestPutBack();
                break;
            default:
                mainWindow.Toggle();
                break;
        }
    }

    public void Dispose()
    {
        Framework.Update -= OnUpdate;
        ClientState.Logout -= OnLogout;
        PluginInterface.UiBuilder.Draw -= WindowSystem.Draw;
        PluginInterface.UiBuilder.OpenMainUi -= mainWindow.Toggle;
        CommandManager.RemoveHandler(Command);
        WindowSystem.RemoveAllWindows();
        Bench.Dispose(); // puts everything back
        phoneLink.Dispose();
    }
}
