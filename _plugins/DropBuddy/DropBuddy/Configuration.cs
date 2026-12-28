using System;
using System.Collections.Generic;
using Dalamud.Configuration;

namespace DropBuddy;

public enum CombatMode
{
    None,
    Wrath,
    BossModPreset,
    BossModAI,
}

[Serializable]
public class FarmEntry
{
    public uint ItemId { get; set; }
    public int Goal { get; set; } = 10;
    public bool Enabled { get; set; } = true;
}

[Serializable]
public class MobGoal
{
    public uint NameId { get; set; }
    public int Goal { get; set; } = 10;
    public int Killed { get; set; }
    public bool Enabled { get; set; } = true;
}

[Serializable]
public class Configuration : IPluginConfiguration
{
    public int Version { get; set; } = 1;

    public List<FarmEntry> FarmList { get; set; } = new();
    /// <summary>"Kill N of this mob" goals, farmed next to the item goals.</summary>
    public List<MobGoal> MobGoals { get; set; } = new();
    /// <summary>Mobs marked to find: circled on screen, with an arrow at the screen edge when they're out of view.</summary>
    public HashSet<uint> MarkedMobs { get; set; } = new();
    public bool EdgeArrows { get; set; } = true;

    // Travel
    public bool UseLifestream { get; set; } = true;
    public bool UseMount { get; set; } = true;
    public bool FlyWhenPossible { get; set; } = false;
    public float MountDistance { get; set; } = 60f;

    // Display / data
    public bool HighlightMobs { get; set; } = true;
    public bool LearnDrops { get; set; } = true;
    public bool LearnSpawns { get; set; } = true;
    public bool ShowFateSpawns { get; set; } = false;

    // Auto-farm (experimental)
    public CombatMode CombatMode { get; set; } = CombatMode.BossModAI;
    public string BossModPreset { get; set; } = "VBM Default";
    public float AttackRange { get; set; } = 3f;
    public float ScanRadius { get; set; } = 45f;
    public bool StopWhenGoalsDone { get; set; } = true;
    public bool AutoAttackFallback { get; set; } = true;
    /// <summary>Gearset number (1-based, as in game) to fight with when you start on a crafter/gatherer; 0 = best combat gearset.</summary>
    public int CombatGearset { get; set; }
    /// <summary>Level sync to a FATE before fighting its mobs when you're above its level.</summary>
    public bool SyncFates { get; set; } = true;

    public void Save() => Plugin.PluginInterface.SavePluginConfig(this);
}
