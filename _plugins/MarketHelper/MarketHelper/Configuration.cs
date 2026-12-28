using System;
using System.Collections.Generic;
using Dalamud.Configuration;

namespace MarketHelper;

/// <summary>One of your listings on a retainer's market board, as last seen in the game.</summary>
[Serializable]
public class ListingEntry
{
    public int Slot { get; set; }
    public uint ItemId { get; set; }
    public bool Hq { get; set; }
    public int Quantity { get; set; }
    public uint UnitPrice { get; set; }
}

/// <summary>An item stack you own (bags or a retainer's inventory).</summary>
[Serializable]
public class HeldItem
{
    public uint ItemId { get; set; }
    public bool Hq { get; set; }
    public int Quantity { get; set; }
}

/// <summary>What we last saw for one retainer. Stored only on this PC.</summary>
[Serializable]
public class RetainerSnapshot
{
    public ulong RetainerId { get; set; }
    public string Name { get; set; } = string.Empty;

    public DateTime ListingsSeen { get; set; } = DateTime.MinValue;
    public List<ListingEntry> Listings { get; set; } = new();

    public DateTime InventorySeen { get; set; } = DateTime.MinValue;
    public List<HeldItem> Inventory { get; set; } = new();
}

[Serializable]
public class Configuration : IPluginConfiguration
{
    public int Version { get; set; } = 1;

    /// <summary>World or data-centre name to compare against. Empty = your home world.</summary>
    public string Scope { get; set; } = string.Empty;

    public bool NotifyUndercut { get; set; } = true;
    public bool IncludeBags { get; set; } = true;
    public bool IncludeRetainerInventories { get; set; } = true;
    /// <summary>"Worth listing" hides stacks worth less than this in total.</summary>
    public int MinStackValue { get; set; } = 1000;
    /// <summary>Notes a listing as "above recent sales" when it is this many percent above the average sale price.</summary>
    public int AbovePercent { get; set; } = 25;

    public List<RetainerSnapshot> Retainers { get; set; } = new();

    public void Save() => Plugin.PluginInterface.SavePluginConfig(this);
}
