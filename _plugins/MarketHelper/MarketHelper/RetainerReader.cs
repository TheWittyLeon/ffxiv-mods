using System;
using System.Collections.Generic;
using System.Linq;
using Dalamud.Game.Inventory;
using FFXIVClientStructs.FFXIV.Client.Game;

namespace MarketHelper;

/// <summary>
/// Reads (never changes) your retainer listings and inventories while the game has them open, and your bags.
/// Everything here runs on the framework thread. No hooks, no clicks, no game functions that act.
/// </summary>
public sealed class RetainerReader
{
    private static readonly GameInventoryType[] BagTypes =
    {
        GameInventoryType.Inventory1, GameInventoryType.Inventory2, GameInventoryType.Inventory3,
        GameInventoryType.Inventory4, GameInventoryType.Crystals,
    };

    private static readonly GameInventoryType[] RetainerTypes =
    {
        GameInventoryType.RetainerPage1, GameInventoryType.RetainerPage2, GameInventoryType.RetainerPage3,
        GameInventoryType.RetainerPage4, GameInventoryType.RetainerPage5, GameInventoryType.RetainerPage6,
        GameInventoryType.RetainerPage7, GameInventoryType.RetainerCrystals,
    };

    private readonly Plugin plugin;
    private DateTime nextRetainerCheck = DateTime.MinValue;
    private DateTime nextBagCheck = DateTime.MinValue;

    /// <summary>Your bags right now (not saved). Only touched on the framework thread.</summary>
    public List<HeldItem> Bags { get; private set; } = new();

    /// <summary>True when something saved in the config changed and should be written soon.</summary>
    public bool Dirty { get; set; }

    /// <summary>Raised when a retainer's listings were read and differ from what we had.</summary>
    public event Action? ListingsChanged;

    public RetainerReader(Plugin plugin) => this.plugin = plugin;

    public void Update()
    {
        var now = DateTime.Now;
        if (now >= nextRetainerCheck)
        {
            nextRetainerCheck = now.AddSeconds(1);
            try { ReadRetainer(now); }
            catch (Exception e) { Plugin.Log.Debug(e, "Reading retainer failed"); }
        }
        if (now >= nextBagCheck)
        {
            nextBagCheck = now.AddSeconds(5);
            try { Bags = plugin.Config.IncludeBags ? ReadContainers(BagTypes) : new List<HeldItem>(); }
            catch (Exception e) { Plugin.Log.Debug(e, "Reading bags failed"); }
        }
    }

    private static bool Visible(string addon)
    {
        var a = Plugin.GameGui.GetAddonByName(addon);
        return !a.IsNull && a.IsVisible;
    }

    private unsafe void ReadRetainer(DateTime now)
    {
        var sellList = Visible("RetainerSellList");
        var invOpen = Visible("InventoryRetainer") || Visible("InventoryRetainerLarge");
        if (!sellList && !invOpen) return;

        var rm = RetainerManager.Instance();
        if (rm == null) return;
        var id = rm->LastSelectedRetainerId;
        if (id == 0) return;

        RetainerManager.Retainer* info = null;
        for (var i = 0; i < rm->Retainers.Length; i++)
        {
            if (rm->Retainers[i].RetainerId != id) continue;
            info = (RetainerManager.Retainer*)System.Runtime.CompilerServices.Unsafe.AsPointer(ref rm->Retainers[i]);
            break;
        }
        if (info == null) return;

        var snap = plugin.Config.Retainers.FirstOrDefault(r => r.RetainerId == id);
        if (snap == null)
        {
            snap = new RetainerSnapshot { RetainerId = id };
            plugin.Config.Retainers.Add(snap);
            Dirty = true;
        }
        var name = info->NameString;
        if (!string.IsNullOrEmpty(name) && name != snap.Name) { snap.Name = name; Dirty = true; }

        if (sellList) ReadListings(snap, info->MarketItemCount, now);
        if ((sellList || invOpen) && plugin.Config.IncludeRetainerInventories)
        {
            var inv = ReadContainers(RetainerTypes);
            // The retainer's bags can be briefly empty while the game loads them: don't wipe a full cache with that.
            if (inv.Count > 0 || info->ItemCount == 0)
            {
                if (!SameItems(inv, snap.Inventory)) { snap.Inventory = inv; Dirty = true; }
                if ((now - snap.InventorySeen).TotalSeconds > 30) Dirty = true;
                snap.InventorySeen = now;
            }
        }
    }

    private unsafe void ReadListings(RetainerSnapshot snap, int expectedCount, DateTime now)
    {
        var im = InventoryManager.Instance();
        if (im == null) return;
        var prices = im->RetainerMarketPrices;
        var list = new List<ListingEntry>();
        foreach (var it in Plugin.GameInventory.GetInventoryItems(GameInventoryType.RetainerMarket))
        {
            if (it.IsEmpty || it.BaseItemId == 0) continue;
            var slot = (int)it.InventorySlot;
            var price = slot >= 0 && slot < prices.Length ? prices[slot] : 0UL;
            list.Add(new ListingEntry
            {
                Slot = slot,
                ItemId = it.BaseItemId,
                Hq = it.IsHq,
                Quantity = it.Quantity,
                UnitPrice = (uint)Math.Min(price, uint.MaxValue),
            });
        }
        // Only trust the read once the game has loaded every listing (count matches the retainer's own count)
        // and every listing has a price.
        if (list.Count != expectedCount || list.Any(l => l.UnitPrice == 0)) return;

        var changed = list.Count != snap.Listings.Count
                      || list.Zip(snap.Listings).Any(p => p.First.ItemId != p.Second.ItemId || p.First.Hq != p.Second.Hq
                                                          || p.First.Quantity != p.Second.Quantity || p.First.UnitPrice != p.Second.UnitPrice
                                                          || p.First.Slot != p.Second.Slot);
        if (changed)
        {
            snap.Listings = list;
            Dirty = true;
            Plugin.Log.Information($"Read {list.Count} market listings for a retainer.");
        }
        if ((now - snap.ListingsSeen).TotalSeconds > 30) Dirty = true;
        snap.ListingsSeen = now;
        if (changed) ListingsChanged?.Invoke();
    }

    private static List<HeldItem> ReadContainers(IEnumerable<GameInventoryType> types)
    {
        var sum = new Dictionary<(uint, bool), int>();
        foreach (var t in types)
        {
            foreach (var it in Plugin.GameInventory.GetInventoryItems(t))
            {
                if (it.IsEmpty || it.BaseItemId == 0) continue;
                var key = (it.BaseItemId, it.IsHq);
                sum[key] = sum.GetValueOrDefault(key) + it.Quantity;
            }
        }
        return sum.Select(kv => new HeldItem { ItemId = kv.Key.Item1, Hq = kv.Key.Item2, Quantity = kv.Value })
                  .OrderBy(h => h.ItemId).ThenBy(h => h.Hq).ToList();
    }

    private static bool SameItems(List<HeldItem> a, List<HeldItem> b)
        => a.Count == b.Count && a.Zip(b).All(p => p.First.ItemId == p.Second.ItemId && p.First.Hq == p.Second.Hq && p.First.Quantity == p.Second.Quantity);
}
