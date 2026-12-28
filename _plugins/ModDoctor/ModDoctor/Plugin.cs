using Dalamud.Game.Command;
using Dalamud.Interface.Windowing;
using Dalamud.IoC;
using Dalamud.Plugin;
using Dalamud.Plugin.Services;
using ModDoctor.Checks;
using ModDoctor.PenumbraLink;
using ModDoctor.Windows;

namespace ModDoctor;

public sealed class Plugin : IDalamudPlugin
{
    [PluginService] internal static IDalamudPluginInterface PluginInterface { get; private set; } = null!;
    [PluginService] internal static ICommandManager CommandManager { get; private set; } = null!;
    [PluginService] internal static IDataManager DataManager { get; private set; } = null!;
    [PluginService] internal static IFramework Framework { get; private set; } = null!;
    [PluginService] internal static IPluginLog Log { get; private set; } = null!;

    private const string Command = "/moddoctor";

    public Configuration Config { get; }
    public PenumbraBridge Penumbra { get; }
    public ModelScanner Scanner { get; }
    public Analyzer Analyzer { get; }

    public readonly WindowSystem WindowSystem = new("ModDoctor");
    private readonly MainWindow mainWindow;
    private readonly PhoneLink phoneLink;

    public Plugin()
    {
        Config = PluginInterface.GetPluginConfig() as Configuration ?? new Configuration();
        Penumbra = new PenumbraBridge();
        Scanner = new ModelScanner(Penumbra);
        Analyzer = new Analyzer(Penumbra);

        var views = new Views(this);
        mainWindow = new MainWindow(views);
        WindowSystem.AddWindow(mainWindow);
        phoneLink = new PhoneLink(this, views);

        CommandManager.AddHandler(Command, new CommandInfo(OnCommand)
        {
            HelpMessage = "Open ModDoctor. \"/moddoctor scan\" starts a model check.",
        });
        PluginInterface.UiBuilder.Draw += WindowSystem.Draw;
        PluginInterface.UiBuilder.OpenMainUi += mainWindow.Toggle;
    }

    private void OnCommand(string command, string args)
    {
        if (args.Trim().Equals("scan", System.StringComparison.OrdinalIgnoreCase))
        {
            mainWindow.IsOpen = true;
            Scanner.Start();
            return;
        }
        mainWindow.Toggle();
    }

    public void OpenMainWindow() => mainWindow.IsOpen = true;

    public void Dispose()
    {
        CommandManager.RemoveHandler(Command);
        PluginInterface.UiBuilder.Draw -= WindowSystem.Draw;
        PluginInterface.UiBuilder.OpenMainUi -= mainWindow.Toggle;
        WindowSystem.RemoveAllWindows();
        phoneLink.Dispose();
        Scanner.Dispose();
        Analyzer.Dispose();
    }
}
