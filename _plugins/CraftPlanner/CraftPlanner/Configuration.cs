using System;
using System.Collections.Generic;
using Dalamud.Configuration;

namespace CraftPlanner;

[Serializable]
public class Configuration : IPluginConfiguration
{
    public int Version { get; set; } = 1;

    /// <summary>Recipe of the item being planned (0 = nothing picked yet).</summary>
    public uint RecipeId { get; set; }
    /// <summary>How many of the final item you want to make.</summary>
    public int Amount { get; set; } = 1;
    /// <summary>Count intermediate crafts you already own instead of crafting them again.</summary>
    public bool UseOwnedIntermediates { get; set; } = true;
    /// <summary>Item id -> recipe id, for intermediates that more than one job can make.</summary>
    public Dictionary<uint, uint> RecipeChoice { get; set; } = new();

    public void Save() => Plugin.PluginInterface.SavePluginConfig(this);
}
