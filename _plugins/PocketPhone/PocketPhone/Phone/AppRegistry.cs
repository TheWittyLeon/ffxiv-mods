using System;
using System.Collections.Generic;
using System.Linq;
using PocketPhone.Apps;

namespace PocketPhone.Phone;

/// <summary>Every app on the phone, in home-screen order: built-in apps, then other plugins' apps, then shortcuts.</summary>
public sealed class AppRegistry
{
    private readonly Plugin plugin;
    private readonly Dictionary<Guid, ShortcutApp> shortcuts = new();

    public IReadOnlyList<IPhoneApp> BuiltIn { get; }

    public AppRegistry(Plugin plugin)
    {
        this.plugin = plugin;
        BuiltIn = new List<IPhoneApp>
        {
            // Add new apps here: one line each.
            new ClockApp(plugin),
            new NotesApp(plugin),
            new CalculatorApp(plugin),
            new CalendarApp(plugin),
            new WalletApp(plugin),
            new JobsApp(plugin),
            new DropsApp(plugin),
            new GatherApp(plugin),
            new AutoDutyApp(plugin),
            new FarmApp(plugin),
            new TravelApp(plugin),
            new LookersApp(plugin),
            new BodyApp(plugin),
            new SlappyApp(plugin),
            new SyncApp(plugin),
            new ShellChatApp(plugin),
            new AetherCurrentsApp(plugin),
            new LooksApp(plugin),
            new ModsApp(plugin),
            new GPoseApp(plugin),
            new CameraApp(plugin),
            new StarCatcherApp(plugin),
            new SettingsApp(plugin),
            new StoreApp(plugin),
        };
        SetUpStore();
    }

    /// <summary>Always installed.</summary>
    public static readonly HashSet<string> Core = new() { "settings", "store" };
    /// <summary>What a brand-new phone comes with.</summary>
    private static readonly string[] Starter = { "clock", "notes", "calc" };

    private void SetUpStore()
    {
        var c = plugin.Config;
        if (c.StoreSet) return;
        // Someone who already used the phone keeps every app they had; a new phone starts with the basics.
        c.InstalledApps = c.HomeLayoutSet || c.WindowPosition != null ? BuiltIn.Select(a => a.Id).ToList() : Starter.ToList();
        c.StoreSet = true;
        c.Save();
    }

    public bool IsInstalled(IPhoneApp app) => app.External || Core.Contains(app.Id) || plugin.Config.InstalledApps.Contains(app.Id);

    public IEnumerable<IPhoneApp> InstalledBuiltIn => BuiltIn.Where(IsInstalled);

    public void Install(string id)
    {
        if (!plugin.Config.InstalledApps.Contains(id)) plugin.Config.InstalledApps.Add(id);
        plugin.Config.Save();
    }

    public void Uninstall(string id)
    {
        if (Core.Contains(id)) return;
        var c = plugin.Config;
        var app = BuiltIn.FirstOrDefault(a => a.Id == id);
        if (app != null && plugin.CurrentApp == app) plugin.CloseCurrentApp();
        if (app != null)
        {
            try { app.OnClosed(); app.OnUninstalled(); } catch (Exception e) { Plugin.Log.Warning(e, $"Uninstall {id}"); }
        }
        c.InstalledApps.Remove(id);
        foreach (var pg in c.HomePages) pg.Remove(id);
        c.Dock.Remove(id);
        c.HiddenApps.Remove(id);
        c.Save();
    }

    private IEnumerable<ShortcutApp> Shortcuts()
    {
        foreach (var sc in plugin.Config.Shortcuts)
        {
            if (!shortcuts.TryGetValue(sc.Id, out var app)) shortcuts[sc.Id] = app = new ShortcutApp(plugin, sc);
            yield return app;
        }
    }

    /// <summary>All tiles, rebuilt on each call (other plugins and shortcuts can come and go).</summary>
    public IReadOnlyList<IPhoneApp> All =>
        InstalledBuiltIn.Concat(plugin.Ipc?.Apps ?? Enumerable.Empty<IPhoneApp>()).Concat(Shortcuts()).ToList();

    public IPhoneApp? Find(string idOrName)
    {
        var all = All;
        return all.FirstOrDefault(a => a.Id.Equals(idOrName, StringComparison.OrdinalIgnoreCase))
            ?? all.FirstOrDefault(a => a.Name.Equals(idOrName, StringComparison.OrdinalIgnoreCase));
    }
}
