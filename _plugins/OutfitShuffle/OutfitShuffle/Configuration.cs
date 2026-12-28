using System;
using System.Collections.Generic;
using Dalamud.Configuration;

namespace OutfitShuffle;

[Serializable]
public class Configuration : IPluginConfiguration
{
    public int Version { get; set; } = 1;

    /// <summary>Master switch: "Shuffle my outfit". Shuffle now still works when this is off.</summary>
    public bool Enabled { get; set; } = false;

    // Folders to pick from ("" = top level). Empty list = every look.
    public List<string> Folders { get; set; } = new();
    public bool IncludeSubfolders { get; set; } = true;

    // When
    public bool OnLogin { get; set; } = false;
    public bool Every { get; set; } = false;
    public int EveryMinutes { get; set; } = 60;
    public bool AtTime { get; set; } = false;
    public int AtHour { get; set; } = 18;
    public int AtMinute { get; set; } = 0;

    // Seasonal: month (1-12) -> folders used instead of the normal ones.
    public bool Seasonal { get; set; } = false;
    public Dictionary<int, List<string>> MonthFolders { get; set; } = new();

    // Time of day
    public bool TimeOfDay { get; set; } = false;
    public bool UseEorzeaTime { get; set; } = false;
    public int DayStart { get; set; } = 6;
    public int EveningStart { get; set; } = 17;
    public int NightStart { get; set; } = 21;
    public List<string> DayFolders { get; set; } = new();
    public List<string> EveningFolders { get; set; } = new();
    public List<string> NightFolders { get; set; } = new();

    // Repeats
    public int AvoidLast { get; set; } = 0;
    public List<string> History { get; set; } = new();

    // Safety
    public bool WaitWhileMounted { get; set; } = true;

    // Phone
    public bool ShowWidget { get; set; } = false;

    public void Save() => Plugin.PluginInterface.SavePluginConfig(this);
}
