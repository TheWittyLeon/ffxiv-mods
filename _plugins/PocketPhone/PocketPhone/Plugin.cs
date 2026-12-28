using System;
using Dalamud.Game.Command;
using Dalamud.Interface.Windowing;
using Dalamud.IoC;
using Dalamud.Plugin;
using Dalamud.Plugin.Services;
using PocketPhone.Phone;

namespace PocketPhone;

public sealed class Plugin : IDalamudPlugin
{
    [PluginService] internal static IDalamudPluginInterface PluginInterface { get; private set; } = null!;
    [PluginService] internal static ICommandManager CommandManager { get; private set; } = null!;
    [PluginService] internal static IFramework Framework { get; private set; } = null!;
    [PluginService] internal static IChatGui ChatGui { get; private set; } = null!;
    [PluginService] internal static IPluginLog Log { get; private set; } = null!;
    [PluginService] internal static IDataManager DataManager { get; private set; } = null!;
    [PluginService] internal static IGameGui GameGui { get; private set; } = null!;
    [PluginService] internal static IClientState ClientState { get; private set; } = null!;
    [PluginService] internal static IObjectTable ObjectTable { get; private set; } = null!;
    [PluginService] internal static ITextureProvider TextureProvider { get; private set; } = null!;
    [PluginService] internal static ITextureReadbackProvider TextureReadback { get; private set; } = null!;
    [PluginService] internal static IDtrBar DtrBar { get; private set; } = null!;
    [PluginService] internal static ITargetManager TargetManager { get; private set; } = null!;
    [PluginService] internal static ICondition Condition { get; private set; } = null!;
    [PluginService] internal static IGameInteropProvider GameInterop { get; private set; } = null!;
    [PluginService] internal static IKeyState KeyState { get; private set; } = null!;

    private const string Command = "/pphone";

    public Configuration Config { get; }

    /// <summary>The running plugin, for static helpers (camera engine, Looks hook). Set in the constructor.</summary>
    internal static Plugin Instance { get; private set; } = null!;
    public AppRegistry Apps { get; }
    public NotificationService Notifications { get; }
    public PhoneIpc? Ipc { get; private set; }
    private PocketPhone.Phone.DataIpc? dataIpc;
    public IPhoneApp? CurrentApp => phone.Current;
    public void CloseCurrentApp() => phone.CloseApp();
    public void ResetHomeLayout() => phone.ResetLayout();
    public bool PhoneOpen => phone.IsOpen;

    public readonly WindowSystem WindowSystem = new("PocketPhone");
    private readonly PhoneWindow phone;
    private readonly ServerBarEntry serverBar;

    public Plugin()
    {
        Config = PluginInterface.GetPluginConfig() as Configuration ?? new Configuration();
        PhoneUi.Fonts = new PhoneFonts();
        Notifications = new NotificationService(this);
        Instance = this;
        RaceCheck.Init(Config);
        Apps = new AppRegistry(this);
        phone = new PhoneWindow(this);
        WindowSystem.AddWindow(phone);
        serverBar = new ServerBarEntry(this);
        Ipc = new PhoneIpc(this);
        dataIpc = new PocketPhone.Phone.DataIpc();

        CommandManager.AddHandler(Command, new CommandInfo(OnCommand)
        {
            HelpMessage = "Toggle your phone. /pphone mini shrinks it. /pphone <app> opens an app (e.g. /pphone notes).",
        });

        // Keep the phone visible in GPose (the GPose app lives there). It can still be closed with /pphone.
        PluginInterface.UiBuilder.DisableGposeUiHide = Config.ShowInGPose;
        PluginInterface.UiBuilder.Draw += WindowSystem.Draw;
        PluginInterface.UiBuilder.OpenMainUi += TogglePhone;
        PluginInterface.UiBuilder.OpenConfigUi += OpenSettings;
        Framework.Update += OnUpdate;
    }

    private DateTime nextUpdateErrorLog;

    private void OnUpdate(IFramework _)
    {
        foreach (var app in Apps.All)
        {
            // One app failing must not stop the others (the free camera's key handling lives here too).
            try { app.Update(); }
            catch (Exception e)
            {
                if (DateTime.Now >= nextUpdateErrorLog) { Log.Error(e, $"{app.Id}: Update failed"); nextUpdateErrorLog = DateTime.Now.AddSeconds(30); }
            }
        }
        serverBar.Update();
        Ipc?.Update();
    }

    /// <summary>Opens the phone (full size), or closes it if it is already open at full size.</summary>
    public void TogglePhone()
    {
        if (phone.IsOpen && phone.Minimized) { phone.SetMinimized(false); return; }
        phone.Toggle();
    }

    /// <summary>Opens the phone at full size (restoring the mini phone).</summary>
    /// <summary>Opens the phone at full size on one app.</summary>
    public void ShowApp(IPhoneApp app)
    {
        ShowPhone();
        phone.OpenApp(app);
    }

    private void ShowPhone()
    {
        phone.IsOpen = true;
        if (phone.Minimized) phone.SetMinimized(false);
    }

    private void OpenSettings()
    {
        ShowPhone();
        if (Apps.Find("settings") is { } settings) phone.OpenApp(settings);
    }

    private void OnCommand(string command, string args)
    {
        var a = args.Trim();
        if (a.Length == 0)
        {
            TogglePhone();
            return;
        }
        if (a.Equals("mini", StringComparison.OrdinalIgnoreCase))
        {
            phone.IsOpen = true;
            phone.SetMinimized(!phone.Minimized);
            return;
        }
        var app = Apps.Find(a);
        if (app == null)
        {
            ChatGui.PrintError($"[PocketPhone] No app called \"{a}\".");
            return;
        }
        ShowPhone();
        phone.OpenApp(app);
    }

    /// <summary>Opens a built-in app by id (if installed).</summary>
    public void OpenAppById(string id)
    {
        var app = Apps.Find(id);
        if (app == null || !Apps.IsInstalled(app)) return;
        ShowPhone();
        phone.OpenApp(app);
    }

    public void Dispose()
    {
        Framework.Update -= OnUpdate;
        PluginInterface.UiBuilder.Draw -= WindowSystem.Draw;
        PluginInterface.UiBuilder.OpenMainUi -= TogglePhone;
        serverBar.Dispose();
        Ipc?.Dispose();
        Ipc = null;
        dataIpc?.Dispose();
        dataIpc = null;
        PluginInterface.UiBuilder.OpenConfigUi -= OpenSettings;
        phone.CloseApp(false);
        foreach (var app in Apps.BuiltIn)
        {
            try { (app as IDisposable)?.Dispose(); }
            catch (Exception e) { Log.Warning(e, $"{app.Id}: Dispose failed"); }
        }
        Config.Save();
        WindowSystem.RemoveAllWindows();
        PhoneUi.Fonts?.Dispose();
        PhoneUi.Fonts = null;
        CommandManager.RemoveHandler(Command);
    }
}
