using System.Threading;
using CraftPlanner.Data;
using CraftPlanner.Links;
using CraftPlanner.Planning;
using CraftPlanner.Windows;
using Dalamud.Game.Command;
using Dalamud.Interface.Windowing;
using Dalamud.IoC;
using Dalamud.Plugin;
using Dalamud.Plugin.Services;

namespace CraftPlanner;

public sealed class Plugin : IDalamudPlugin
{
    [PluginService] internal static IDalamudPluginInterface PluginInterface { get; private set; } = null!;
    [PluginService] internal static ICommandManager CommandManager { get; private set; } = null!;
    [PluginService] internal static IClientState ClientState { get; private set; } = null!;
    [PluginService] internal static IDataManager DataManager { get; private set; } = null!;
    [PluginService] internal static IFramework Framework { get; private set; } = null!;
    [PluginService] internal static ITextureProvider TextureProvider { get; private set; } = null!;
    [PluginService] internal static IPluginLog Log { get; private set; } = null!;

    private const string Command = "/craftplanner";

    private readonly CancellationTokenSource cts = new();
    private readonly WindowSystem windowSystem = new("CraftPlanner");
    private readonly MainWindow mainWindow;

    public Configuration Config { get; }
    public RecipeDb Db { get; }
    public PlanService Plans { get; }
    public PlanUi Ui { get; }
    public PhoneLink Phone { get; }
    public ArtisanLink Artisan { get; }

    public Plugin()
    {
        Config = PluginInterface.GetPluginConfig() as Configuration ?? new Configuration();
        Db = new RecipeDb(cts.Token);
        Plans = new PlanService(this, cts.Token);
        Ui = new PlanUi(this);
        Artisan = new ArtisanLink(this);
        Phone = new PhoneLink(this);

        mainWindow = new MainWindow(this);
        windowSystem.AddWindow(mainWindow);

        CommandManager.AddHandler(Command, new CommandInfo(OnCommand)
        {
            HelpMessage = "Open CraftPlanner. Add an item name to plan it, e.g. /craftplanner Darksteel Ingot",
        });

        PluginInterface.UiBuilder.Draw += windowSystem.Draw;
        PluginInterface.UiBuilder.OpenMainUi += mainWindow.Toggle;
        Framework.Update += OnUpdate;
        Plans.Refresh();
    }

    private void OnUpdate(IFramework _)
    {
        if (!ClientState.IsLoggedIn) return;
        Plans.Update();
        Artisan.Update();
        Phone.Update();
    }

    private void OnCommand(string command, string args)
    {
        var a = args.Trim();
        mainWindow.IsOpen = a.Length > 0 || !mainWindow.IsOpen;
        if (a.Length > 0) Ui.SetQuery(a);
    }

    public void OpenMainWindow() => mainWindow.IsOpen = true;

    public void Dispose()
    {
        cts.Cancel();
        Framework.Update -= OnUpdate;
        PluginInterface.UiBuilder.Draw -= windowSystem.Draw;
        PluginInterface.UiBuilder.OpenMainUi -= mainWindow.Toggle;
        CommandManager.RemoveHandler(Command);
        windowSystem.RemoveAllWindows();
        Phone.Dispose();
        Db.Wait();
        cts.Dispose();
    }
}
