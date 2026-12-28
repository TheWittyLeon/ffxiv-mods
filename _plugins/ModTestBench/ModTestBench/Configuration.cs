using System;
using Dalamud.Configuration;

namespace ModTestBench;

[Serializable]
public class Configuration : IPluginConfiguration
{
    public int Version { get; set; } = 1;

    /// <summary>Priority the tried mod gets while you test it (high, so it wins over your normal mods).</summary>
    public int TryPriority { get; set; } = 999;

    /// <summary>Put everything back when the ModTestBench window is closed.</summary>
    public bool UndoWhenClosed { get; set; } = true;

    /// <summary>Hide other enabled mods that change the same game files while trying.</summary>
    public bool HideOverlapping { get; set; }

    /// <summary>Folder searched for freshly built .pmp test packs (read only).</summary>
    public string PacksFolder { get; set; } = @"E:\custom14mods";

    /// <summary>The Penumbra collection we last put temporary settings in, so startup can clear leftovers there too.</summary>
    public Guid LastCollection { get; set; }

    public void Save() => Plugin.PluginInterface.SavePluginConfig(this);
}
