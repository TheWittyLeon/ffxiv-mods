using System;
using Dalamud.Configuration;

namespace CrashWitness;

[Serializable]
public class Configuration : IPluginConfiguration
{
    public int Version { get; set; } = 1;

    /// <summary>Also record files that come straight from the game (not changed by any mod). Off = only modded/synced files.</summary>
    public bool RecordGameFiles { get; set; } = false;

    /// <summary>Session id of the crash report the user has already looked at (clears the "!" badge).</summary>
    public string SeenCrashSession { get; set; } = string.Empty;

    /// <summary>Print a chat line on start when a crash was detected.</summary>
    public bool ChatNotice { get; set; } = true;

    public void Save() => Plugin.PluginInterface.SavePluginConfig(this);
}
