using System;
using System.Diagnostics;
using CrashWitness.Windows;
using Dalamud.Game.Command;
using Dalamud.Interface.Windowing;
using Dalamud.IoC;
using Dalamud.Plugin;
using Dalamud.Plugin.Services;

namespace CrashWitness;

public sealed class Plugin : IDalamudPlugin
{
    [PluginService] internal static IDalamudPluginInterface PluginInterface { get; private set; } = null!;
    [PluginService] internal static ICommandManager CommandManager { get; private set; } = null!;
    [PluginService] internal static IObjectTable ObjectTable { get; private set; } = null!;
    [PluginService] internal static IFramework Framework { get; private set; } = null!;
    [PluginService] internal static IChatGui ChatGui { get; private set; } = null!;
    [PluginService] internal static IPluginLog Log { get; private set; } = null!;

    private const string Command = "/crashwitness";

    public Configuration Config { get; }
    public LogStore Store { get; }
    public Recorder Recorder { get; }
    public MainWindow MainWindow { get; }

    private readonly WindowSystem windowSystem = new("CrashWitness");
    private readonly PhoneLink phoneLink;
    private bool startNoticeDone;

    public Plugin()
    {
        Config = PluginInterface.GetPluginConfig() as Configuration ?? new Configuration();
        Store = new LogStore(PluginInterface.GetPluginConfigDirectory());
        Recorder = new Recorder(this);

        MainWindow = new MainWindow(this);
        windowSystem.AddWindow(MainWindow);
        phoneLink = new PhoneLink(this);

        CommandManager.AddHandler(Command, new CommandInfo(OnCommand)
        {
            HelpMessage = "Show what loaded right before the last crash. Add \"live\" for the live list.",
        });

        PluginInterface.UiBuilder.Draw += windowSystem.Draw;
        PluginInterface.UiBuilder.OpenMainUi += OpenCrash;
        PluginInterface.UiBuilder.OpenConfigUi += OpenCrash;
        Framework.Update += OnUpdate;
    }

    /// <summary>A crash report exists that the user hasn't opened yet.</summary>
    public bool CrashUnseen => Store.CheckDone && Store.Report is { } r && r.SessionId != Config.SeenCrashSession;

    public void MarkCrashSeen()
    {
        if (Store.Report is not { } r || r.SessionId == Config.SeenCrashSession) return;
        Config.SeenCrashSession = r.SessionId;
        Config.Save();
    }

    private void OpenCrash() => MainWindow.OpenCrash();

    public void OpenLogFolder()
    {
        try { Process.Start(new ProcessStartInfo("explorer.exe", $"\"{Store.Folder}\"") { UseShellExecute = true }); }
        catch (Exception e) { Log.Warning(e, "Could not open the log folder"); }
    }

    private void OnUpdate(IFramework _)
    {
        Recorder.Update();

        if (!startNoticeDone && Store.CheckDone)
        {
            startNoticeDone = true;
            if (Store.ReportIsNew && Store.Report is { } r)
            {
                phoneLink.Notify("Last session crashed", "The game didn't close cleanly last time. Tap to see what loaded last.");
                if (Config.ChatNotice)
                {
                    var bad = r.BrokenModels > 0 ? $" {r.BrokenModels} model file(s) look broken." : string.Empty;
                    ChatGui.Print($"The game didn't close cleanly last time.{bad} Type {Command} to see what loaded last.", "CrashWitness");
                }
            }
        }

        phoneLink.Update();
    }

    private void OnCommand(string command, string args)
    {
        if (args.Trim().Equals("live", StringComparison.OrdinalIgnoreCase)) MainWindow.IsOpen = true;
        else if (MainWindow.IsOpen && args.Trim().Length == 0) MainWindow.IsOpen = false;
        else MainWindow.OpenCrash();
    }

    public void Dispose()
    {
        Framework.Update -= OnUpdate;
        Recorder.Dispose();
        phoneLink.Dispose();
        PluginInterface.UiBuilder.Draw -= windowSystem.Draw;
        PluginInterface.UiBuilder.OpenMainUi -= OpenCrash;
        PluginInterface.UiBuilder.OpenConfigUi -= OpenCrash;
        windowSystem.RemoveAllWindows();
        CommandManager.RemoveHandler(Command);

        // Last: flush everything that was recorded and write the clean-exit marker.
        Store.Dispose();
    }
}
