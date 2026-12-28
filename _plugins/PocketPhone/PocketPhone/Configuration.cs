using System;
using System.Collections.Generic;
using System.Numerics;
using Dalamud.Configuration;

namespace PocketPhone;

[Serializable]
public class Note
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string Title { get; set; } = string.Empty;
    public string Body { get; set; } = string.Empty;
    public DateTime Modified { get; set; } = DateTime.Now;
}

[Serializable]
public class Shortcut
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string Name { get; set; } = string.Empty;
    public string Icon { get; set; } = "Bolt";
    public Vector4 Accent { get; set; } = new(0.45f, 0.62f, 1f, 1f);
    public string Command { get; set; } = string.Empty;
}

[Serializable]
public class PhoneBody
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string Name { get; set; } = string.Empty;
    /// <summary>Customize+ profile data in its IPC format (what SetTemporaryProfileOnCharacter takes).</summary>
    public string Json { get; set; } = string.Empty;
    public DateTime Saved { get; set; } = DateTime.Now;
}

[Serializable]
public class FarmEntry
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public uint ItemId { get; set; }
    public string Name { get; set; } = string.Empty;
    public uint Icon { get; set; }
    public int Goal { get; set; } = 1;
    /// <summary>gather, fish, mob or duty.</summary>
    public string Source { get; set; } = "gather";
    public uint Territory { get; set; }
    public string DutyName { get; set; } = string.Empty;
}

[Serializable]
public class SavedFarmList
{
    public string Name { get; set; } = string.Empty;
    public DateTime Saved { get; set; } = DateTime.Now;
    public List<FarmEntry> Entries { get; set; } = new();
}

[Serializable]
public class TravelPoint
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string Name { get; set; } = string.Empty;
    /// <summary>World name, or empty for "the world you're on".</summary>
    public string World { get; set; } = string.Empty;
    /// <summary>0 aetheryte / aethernet, 1 housing address, 2 any Lifestream text.</summary>
    public int Kind { get; set; }
    public string Place { get; set; } = string.Empty;
    public int District { get; set; }
    public int Ward { get; set; } = 1;
    public int Plot { get; set; } = 1;
}

[Serializable]
public class CameraPreset
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string Name { get; set; } = string.Empty;
    public float MinDistance { get; set; } = 1.5f;
    public float MaxDistance { get; set; } = 20f;
    public float Distance { get; set; } = 6f;
    public float FovDegrees { get; set; } = 45f;
    public float Height { get; set; }
    public bool WideAngles { get; set; }
    public bool NoCollision { get; set; }
}

[Serializable]
public class WalletDay
{
    public string Day { get; set; } = string.Empty;
    public int Gil { get; set; }
}

[Serializable]
public class CalendarEvent
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string Title { get; set; } = string.Empty;
    public DateTime When { get; set; }
    /// <summary>0 once, 1 daily, 2 weekly.</summary>
    public int Repeat { get; set; }
    public int RemindMinutes { get; set; } = 15;
    public DateTime LastReminded { get; set; }
}

[Serializable]
public class Configuration : IPluginConfiguration
{
    public int Version { get; set; } = 1;

    // Phone window
    public Vector2? WindowPosition { get; set; }
    public float Scale { get; set; } = 1f;
    public bool Use24HourClock { get; set; } = true;
    public int Wallpaper { get; set; } = 0;
    public bool ReduceMotion { get; set; } = false;
    public bool ShowInGPose { get; set; } = true;

    // Position lock (left side button) and the mini phone's own size.
    public bool PositionLocked { get; set; } = false;
    public float MiniScale { get; set; } = 1f;

    // App Store: which built-in apps are installed. Settings and the Store itself always are.
    public bool StoreSet { get; set; } = false;
    public List<string> InstalledApps { get; set; } = new();

    // Home screen layout: pages of app ids, the dock (up to 4), apps hidden to the All apps page,
    // and widget order / hidden widgets. New apps land in the first free slot.
    public bool HomeLayoutSet { get; set; } = false;
    public List<List<string>> HomePages { get; set; } = new();
    public List<string> Dock { get; set; } = new();
    public List<string> HiddenApps { get; set; } = new();
    public List<string> WidgetOrder { get; set; } = new();
    public List<string> HiddenWidgets { get; set; } = new();

    // Mini phone (power button tap)
    public bool Minimized { get; set; } = false;
    public bool StartMinimized { get; set; } = false;
    public Vector2? MiniPosition { get; set; }

    // Server info bar entry
    public bool ShowInServerBar { get; set; } = true;
    public bool ServerBarShowsTime { get; set; } = false;

    // Notifications
    public bool ChatWhenPhoneClosed { get; set; } = true;

    // Notes app
    public List<Note> Notes { get; set; } = new();
    /// <summary>Your own names for Loporrit syncshells, by shell number (Shell Chat app).</summary>
    public Dictionary<int, string> ShellLabels { get; set; } = new();
    public bool ShellChatBanners { get; set; } = true;

    // Clock app: last timer length in seconds
    public int TimerSeconds { get; set; } = 300;

    // Mods app
    public bool RedrawAfterModToggle { get; set; } = true;

    // Looks app: priority added to a worn look's mods (Penumbra temporary settings).
    public int LooksPriorityBoost { get; set; } = 20;
    public bool LooksAlwaysWin { get; set; } = false;
    /// <summary>Mod folders a look never saves or puts on (base mods other mods build on, like The Body SE).</summary>
    public List<string> LooksNeverSave { get; set; } = new() { "The Body SE" };

    // Shortcut tiles: run a slash command from the home screen.
    public List<Shortcut> Shortcuts { get; set; } = new();

    // Lookers app (who's targeting you). Local only.
    public bool LookersBanner { get; set; } = true;
    public bool LookersSound { get; set; } = false;
    public int LookersCooldownMinutes { get; set; } = 5;
    public bool LookersIgnoreParty { get; set; } = true;
    public bool LookersIgnoreFriends { get; set; } = false;
    public bool LookersIgnoreFc { get; set; } = false;
    public bool LookersQuietInCombat { get; set; } = true;
    public bool LookersQuietInGPose { get; set; } = true;
    public bool LookersInHousing { get; set; } = true;
    public bool LookersInCities { get; set; } = true;
    public bool LookersElsewhere { get; set; } = false;
    public int LookersKeepDays { get; set; } = 7;
    public List<string> LookersIgnore { get; set; } = new();

    // Body app: bodies saved from the quick-adjust sliders.
    public List<PhoneBody> PhoneBodies { get; set; } = new();

    // Wallet
    public Dictionary<string, WalletDay> WalletDayStart { get; set; } = new();
    public bool WalletWidget { get; set; } = true;

    // Shared Lalafell check (Phone/RaceCheck.cs): character content id -> is Lalafell
    public Dictionary<string, bool> LalafellCheck { get; set; } = new();

    // Camera
    public List<CameraPreset> CameraPresets { get; set; } = new();
    public Guid? CameraActivePreset { get; set; }
    /// <summary>Ids of temporary Customize+ bodies the phone made, so they can be removed even after a reload.</summary>
    public List<Guid> CPlusTempIds { get; set; } = new();
    /// <summary>Customize+ profiles "Vanilla body" turned off, for its Restore button.</summary>
    public List<Guid> VanillaRestore { get; set; } = new();
    public Guid? CameraDutyPreset { get; set; }
    public Guid? CameraOutsidePreset { get; set; }

    // Travel
    public List<string> TravelFavourites { get; set; } = new();
    public List<string> TravelRecent { get; set; } = new();
    public List<TravelPoint> TravelPoints { get; set; } = new();

    // Calendar
    public List<CalendarEvent> CalendarEvents { get; set; } = new();
    public bool CalendarResetBanners { get; set; } = true;
    public DateTime CalendarLastDaily { get; set; }
    public DateTime CalendarLastWeekly { get; set; }

    // Farm list app
    public List<FarmEntry> FarmList { get; set; } = new();
    /// <summary>Named farm lists saved for later (Farm app > Saved lists).</summary>
    public List<SavedFarmList> FarmSavedLists { get; set; } = new();
    public int FarmDutyMode { get; set; } = 0; // 0 Support, 1 Trust, 2 Regular
    public int FarmMaxRuns { get; set; } = 20;
    public bool FarmCountArmoury { get; set; } = true;
    public bool FarmCountSaddlebag { get; set; } = false;
    public bool FarmStopWhenFull { get; set; } = true;

    // Star Catcher game
    public int StarCatcherBest { get; set; } = 0;

    public void Save() => Plugin.PluginInterface.SavePluginConfig(this);
}
