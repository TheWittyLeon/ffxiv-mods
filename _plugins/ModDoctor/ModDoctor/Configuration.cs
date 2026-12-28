using System;
using Dalamud.Configuration;

namespace ModDoctor;

[Serializable]
public class Configuration : IPluginConfiguration
{
    public int Version { get; set; } = 1;

    /// <summary>Model check: only list mods that are switched on in your character's collection.</summary>
    public bool OnlyEnabledMods { get; set; }

    /// <summary>Model check: also list "unusual version" notes, not just real problems.</summary>
    public bool ShowNotes { get; set; } = true;

    /// <summary>Who wins: only list files that some mod changes.</summary>
    public bool OnlyModdedFiles { get; set; } = true;

    public void Save() => Plugin.PluginInterface.SavePluginConfig(this);
}
