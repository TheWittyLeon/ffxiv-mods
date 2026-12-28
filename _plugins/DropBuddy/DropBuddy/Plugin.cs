using System.IO;
using System.Linq;
using Dalamud.Game.Command;
using Dalamud.Interface.Windowing;
using Dalamud.IoC;
using Dalamud.Plugin;
using Dalamud.Plugin.Services;
using DropBuddy.Data;
using DropBuddy.Farming;
using DropBuddy.Windows;

namespace DropBuddy;

public sealed class Plugin : IDalamudPlugin
{
    [PluginService] internal static IDalamudPluginInterface PluginInterface { get; private set; } = null!;
    [PluginService] internal static ICommandManager CommandManager { get; private set; } = null!;
    [PluginService] internal static IClientState ClientState { get; private set; } = null!;
    [PluginService] internal static IPlayerState PlayerState { get; private set; } = null!;
    [PluginService] internal static IDataManager DataManager { get; private set; } = null!;
    [PluginService] internal static IObjectTable ObjectTable { get; private set; } = null!;
    [PluginService] internal static ITargetManager TargetManager { get; private set; } = null!;
    [PluginService] internal static ICondition Condition { get; private set; } = null!;
    [PluginService] internal static IFramework Framework { get; private set; } = null!;
    [PluginService] internal static IGameGui GameGui { get; private set; } = null!;
    [PluginService] internal static IChatGui ChatGui { get; private set; } = null!;
    [PluginService] internal static ITextureProvider TextureProvider { get; private set; } = null!;
    [PluginService] internal static IGameInventory GameInventory { get; private set; } = null!;
    [PluginService] internal static IPluginLog Log { get; private set; } = null!;

    private const string Command = "/dropbuddy";
    private const string ShortCommand = "/dbuddy";

    public Configuration Config { get; }
    public DropDatabase Db { get; }
    public KillTracker Kills { get; }
    public Farmer Farmer { get; }

    public readonly WindowSystem WindowSystem = new("DropBuddy");
    private readonly MainWindow mainWindow;
    private readonly Overlay overlay;
    private readonly PhoneLink phoneLink;
    private readonly DropBuddy.Ipc.DropBuddyApi api;

    public Plugin()
    {
        Config = PluginInterface.GetPluginConfig() as Configuration ?? new Configuration();

        var dir = PluginInterface.AssemblyLocation.Directory?.FullName ?? ".";
        Db = new DropDatabase(Path.Combine(dir, "drops.json"), Path.Combine(PluginInterface.GetPluginConfigDirectory(), "learned.json"));
        System.Threading.Tasks.Task.Run(() => { try { _ = Db.AllNames; } catch { } }); // mob names for the search, built once off the game thread
        Kills = new KillTracker(this);
        Farmer = new Farmer(this);
        Kills.OnKill += Farmer.OnKill;

        mainWindow = new MainWindow(this);
        overlay = new Overlay(this);
        WindowSystem.AddWindow(mainWindow);
        phoneLink = new PhoneLink(this);
        api = new DropBuddy.Ipc.DropBuddyApi(this);

        var help = new CommandInfo(OnCommand)
        {
            HelpMessage = "Open DropBuddy. Subcommands: farm (start auto-farm), stop, <item name> (search).",
        };
        CommandManager.AddHandler(Command, help);
        CommandManager.AddHandler(ShortCommand, new CommandInfo(OnCommand) { ShowInHelp = false });

        PluginInterface.UiBuilder.Draw += Draw;
        PluginInterface.UiBuilder.OpenMainUi += mainWindow.Toggle;
        PluginInterface.UiBuilder.OpenConfigUi += mainWindow.OpenSettings;
        Framework.Update += OnUpdate;
    }

    private void Draw()
    {
        WindowSystem.Draw();
        overlay.Draw();
    }

    private void OnUpdate(IFramework _)
    {
        if (!ClientState.IsLoggedIn) return;
        Kills.Update();
        try { Farmer.Update(); }
        catch (System.Exception e)
        {
            Log.Error(e, "Farmer update failed");
            try { Farmer.Stop($"Stopped after an error: {e.Message}"); } catch { }
        }
        phoneLink.Update();
    }

    private void OnCommand(string command, string args)
    {
        var a = args.Trim();
        switch (a.ToLowerInvariant())
        {
            case "":
                mainWindow.Toggle();
                break;
            case "farm":
            case "start":
                Farmer.StartFarming();
                break;
            case "stop":
                Farmer.Stop("Stopped.");
                break;
            default:
                mainWindow.IsOpen = true;
                mainWindow.Search(a);
                break;
        }
    }

    public void OpenMainWindow() => mainWindow.IsOpen = true;

    /// <summary>Adds an item to the farm list (or updates its goal). Returns false for an unknown item.</summary>
    public bool AddToFarmList(uint itemId, int goal)
    {
        if (itemId == 0 || !Db.SearchableItems.Any(i => i.Id == itemId)) return false;
        goal = System.Math.Clamp(goal, 1, 99999);
        var entry = Config.FarmList.FirstOrDefault(e => e.ItemId == itemId);
        if (entry == null) Config.FarmList.Add(new FarmEntry { ItemId = itemId, Goal = goal });
        else { entry.Goal = goal; entry.Enabled = true; }
        Config.Save();
        phoneLink.Notify("Added to DropBuddy", $"{Db.ItemName(itemId)} x{goal}");
        return true;
    }

    /// <summary>Mobs whose name contains the text (from the drop data and spawns you've seen).</summary>
    public System.Collections.Generic.IEnumerable<MobInfo> SearchMobs(string query, int max)
    {
        var q = query.Trim();
        if (q.Length < 2) return System.Array.Empty<MobInfo>();
        // "Dragonets" finds "Dragonet": also try without a plural ending.
        var forms = new System.Collections.Generic.List<string> { q };
        if (q.Length > 3 && q.EndsWith("es", System.StringComparison.OrdinalIgnoreCase)) forms.Add(q[..^2]);
        if (q.Length > 3 && q.EndsWith('s')) forms.Add(q[..^1]);
        bool Match(string n) => forms.Any(f => n.Contains(f, System.StringComparison.OrdinalIgnoreCase));
        bool Starts(string n) => forms.Any(f => n.StartsWith(f, System.StringComparison.OrdinalIgnoreCase));
        return Db.AllNames.Where(x => Match(x.Name))
            .OrderBy(x => Starts(x.Name) ? 0 : 1)
            .ThenBy(x => Db.Mobs.TryGetValue(x.Id, out var m) && m.Spawns.Count > 0 ? 0 : 1)
            .ThenBy(x => x.Name.Length)
            .Take(max)
            .Select(x => Db.EnsureMob(x.Id)).Where(m => m != null).Select(m => m!).ToList();
    }

    /// <summary>Marks or unmarks a mob to find. Marking also flags its nearest known spawn on the map.</summary>
    public bool ToggleMark(uint nameId)
    {
        if (Db.EnsureMob(nameId) is not { } mob) return false;
        if (!Config.MarkedMobs.Remove(nameId))
        {
            Config.MarkedMobs.Add(nameId);
            var best = Windows.MainWindow.BestSpawn(mob.Spawns.Where(s => s.Territory != 0 && (Config.ShowFateSpawns || !s.Fate || s.Learned)).ToList());
            if (best != null) Windows.MainWindow.FlagMap(best);
            else ChatGui.Print($"[DropBuddy] Marked {mob.Name}. No known spawn yet: go near one and it will be remembered (no map flag until then).");
        }
        Config.Save();
        return Config.MarkedMobs.Contains(nameId);
    }

    /// <summary>Adds "kill N of this mob" (or changes the number). Returns false for an unknown mob.</summary>
    public bool AddMobGoal(uint nameId, int goal)
    {
        if (Db.EnsureMob(nameId) is not { } mob) return false;
        goal = System.Math.Clamp(goal, 1, 99999);
        var g = Config.MobGoals.FirstOrDefault(x => x.NameId == nameId);
        if (g == null) Config.MobGoals.Add(new MobGoal { NameId = nameId, Goal = goal });
        else { g.Goal = goal; g.Enabled = true; if (g.Killed >= goal) g.Killed = 0; }
        Config.Save();
        phoneLink.Notify("Kill goal added", $"{mob.Name} x{goal}");
        return true;
    }

    public bool RemoveFromFarmList(uint itemId)
    {
        var removed = Config.FarmList.RemoveAll(e => e.ItemId == itemId) > 0;
        if (removed) Config.Save();
        return removed;
    }

    public void Dispose()
    {
        Farmer.Stop(null);
        api.Dispose();
        phoneLink.Dispose();
        Db.SaveLearnedIfDirty(true);
        Framework.Update -= OnUpdate;
        PluginInterface.UiBuilder.Draw -= Draw;
        PluginInterface.UiBuilder.OpenMainUi -= mainWindow.Toggle;
        PluginInterface.UiBuilder.OpenConfigUi -= mainWindow.OpenSettings;
        WindowSystem.RemoveAllWindows();
        CommandManager.RemoveHandler(Command);
        CommandManager.RemoveHandler(ShortCommand);
    }
}
