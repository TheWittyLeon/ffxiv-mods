using System;
using System.Collections.Generic;
using Dalamud.Configuration;

namespace BoneCheck;

[Serializable]
public class Configuration : IPluginConfiguration
{
    public int Version { get; set; } = 1;

    /// <summary>Banner on the phone when a new problem shows up.</summary>
    public bool PhoneBanners { get; set; } = true;

    /// <summary>A chat line when a new problem shows up and the phone isn't there to show it.</summary>
    public bool ChatWhenNoPhone { get; set; } = true;

    /// <summary>Also warn about bones scaled to 0 or to more than 10x.</summary>
    public bool WarnOddScale { get; set; } = true;

    /// <summary>Templates the user told BoneCheck to stop warning about.</summary>
    public HashSet<Guid> IgnoredTemplates { get; set; } = new();

    public void Save() => Plugin.PluginInterface.SavePluginConfig(this);
}
