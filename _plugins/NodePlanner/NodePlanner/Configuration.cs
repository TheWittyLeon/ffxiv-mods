using System;
using System.Collections.Generic;
using Dalamud.Configuration;

namespace NodePlanner;

public enum BannerStyle
{
    /// <summary>Dalamud's pop-up notification in the corner of the screen.</summary>
    Popup,
    /// <summary>A line in the chat log.</summary>
    Chat,
}

[Serializable]
public class Configuration : IPluginConfiguration
{
    public int Version { get; set; } = 1;

    /// <summary>Items Leon pinned himself (item ids).</summary>
    public List<uint> Pinned { get; set; } = new();

    /// <summary>Items switched off (no row, no banner).</summary>
    public HashSet<uint> Disabled { get; set; } = new();

    /// <summary>False = only the phone's Farm list items.</summary>
    public bool IncludePinned { get; set; } = true;

    public bool BannersOn { get; set; } = true;

    /// <summary>Real minutes before a window opens to show the banner.</summary>
    public int LeadMinutes { get; set; } = 3;

    /// <summary>How to show banners when PocketPhone isn't there.</summary>
    public BannerStyle FallbackStyle { get; set; } = BannerStyle.Popup;

    public void Save() => Plugin.PluginInterface.SavePluginConfig(this);
}
