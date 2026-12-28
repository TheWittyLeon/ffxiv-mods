using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Penumbra.Api.Enums;
using Penumbra.Api.IpcSubscribers;

namespace ModDoctor.PenumbraLink;

public sealed class ModSetting
{
    public bool Enabled;
    public int Priority;
    public Dictionary<string, List<string>> Options = new();
}

/// <summary>What Penumbra told us at one moment. Built on the framework thread, then only read.</summary>
public sealed class PenumbraSnapshot
{
    public string Error = string.Empty;
    public string ModRoot = string.Empty;
    /// <summary>Mod folder name -> display name.</summary>
    public Dictionary<string, string> Mods = new(StringComparer.OrdinalIgnoreCase);
    public Guid Collection;
    public string CollectionName = string.Empty;
    /// <summary>Mod folder name -> settings in your character's collection (only filled when asked for).</summary>
    public Dictionary<string, ModSetting> Settings = new(StringComparer.OrdinalIgnoreCase);
    /// <summary>Actual file -> game paths it serves on your character (only filled when asked for).</summary>
    public Dictionary<string, HashSet<string>> InUse = new(StringComparer.OrdinalIgnoreCase);
    public DateTime Taken = DateTime.Now;

    public bool Ok => Error.Length == 0;
    public bool HasMods => ModRoot.Length > 0 && Mods.Count > 0;

    public string NameOf(string dir) => Mods.TryGetValue(dir, out var n) && !string.IsNullOrWhiteSpace(n) ? n : dir;
}

/// <summary>Read-only Penumbra IPC. Every call is guarded; nothing here ever changes a setting.</summary>
public sealed class PenumbraBridge
{
    private readonly GetModDirectory getModDirectory;
    private readonly GetModList getModList;
    private readonly GetCollectionForObject getCollection;
    private readonly GetCurrentModSettings getSettings;
    private readonly GetGameObjectResourcePaths getResourcePaths;

    public PenumbraBridge()
    {
        var pi = Plugin.PluginInterface;
        getModDirectory = new GetModDirectory(pi);
        getModList = new GetModList(pi);
        getCollection = new GetCollectionForObject(pi);
        getSettings = new GetCurrentModSettings(pi);
        getResourcePaths = new GetGameObjectResourcePaths(pi);
    }

    /// <summary>Asks Penumbra on the framework thread (safe to call from anywhere).</summary>
    public Task<PenumbraSnapshot> TakeAsync(bool settings, bool resources)
        => Plugin.Framework.RunOnFrameworkThread(() => Take(settings, resources));

    private PenumbraSnapshot Take(bool withSettings, bool withResources)
    {
        var s = new PenumbraSnapshot();
        try
        {
            s.ModRoot = getModDirectory.Invoke() ?? string.Empty;
            foreach (var (dir, name) in getModList.Invoke()) s.Mods[dir] = name;
        }
        catch (Exception e)
        {
            Plugin.Log.Debug(e, "ModDoctor: Penumbra mod list unavailable");
            s.Error = "Penumbra is not running (or is too old).";
            return s;
        }
        if (string.IsNullOrEmpty(s.ModRoot))
        {
            s.Error = "Penumbra has no mod folder set.";
            s.Mods.Clear();
            return s;
        }
        if (!withSettings && !withResources) return s;

        try
        {
            var (valid, _, effective) = getCollection.Invoke(0);
            if (!valid)
            {
                s.Error = "Log in to a character first.";
                return s;
            }
            s.Collection = effective.Id;
            s.CollectionName = effective.Name;
        }
        catch (Exception e)
        {
            Plugin.Log.Debug(e, "ModDoctor: Penumbra collection unavailable");
            s.Error = "Could not ask Penumbra which collection your character uses.";
            return s;
        }

        if (withSettings)
        {
            foreach (var dir in s.Mods.Keys)
            {
                try
                {
                    var (ec, st) = getSettings.Invoke(s.Collection, dir, string.Empty, false);
                    if (ec != PenumbraApiEc.Success || st is not { } v) continue;
                    s.Settings[dir] = new ModSetting { Enabled = v.Item1, Priority = v.Item2, Options = v.Item3 ?? new() };
                }
                catch (Exception e)
                {
                    Plugin.Log.Debug(e, $"ModDoctor: settings of {dir} unavailable");
                }
            }
        }

        if (withResources)
        {
            try
            {
                foreach (var tree in getResourcePaths.Invoke(0))
                {
                    if (tree == null) continue;
                    foreach (var (actual, games) in tree)
                    {
                        if (!s.InUse.TryGetValue(actual, out var set))
                            s.InUse[actual] = set = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
                        set.UnionWith(games);
                    }
                }
            }
            catch (Exception e)
            {
                Plugin.Log.Debug(e, "ModDoctor: resource paths unavailable");
                s.Error = "Could not ask Penumbra which files your character uses.";
            }
        }
        return s;
    }
}
