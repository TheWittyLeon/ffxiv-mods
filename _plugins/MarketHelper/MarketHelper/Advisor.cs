using System;
using System.Collections.Generic;
using System.Linq;
using Lumina.Excel.Sheets;

namespace MarketHelper;

public enum ListingState
{
    NoPrices,
    Undercut,
    Lowest,
}

public sealed record ListingAdvice(
    RetainerSnapshot Retainer,
    ListingEntry Listing,
    ListingState State,
    uint LowestOther,
    string LowestWhere,
    string Text,
    bool Overpriced,
    bool Slow,
    float Velocity);

public sealed record SellAdvice(
    uint ItemId,
    bool Hq,
    int Quantity,
    string Where,
    uint EachPrice,
    float PerDay,
    long Total,
    int AlreadyListed,
    bool NoData);

/// <summary>Turns cached listings + Universalis prices into plain advice. Pure calculations, no game access.</summary>
public static class Advisor
{
    private static readonly Dictionary<uint, (string Name, bool Sellable, ushort Icon)> ItemInfo = new();

    public static string ItemName(uint id) => Info(id).Name;
    public static bool Sellable(uint id) => Info(id).Sellable;
    public static ushort Icon(uint id) => Info(id).Icon;

    private static (string Name, bool Sellable, ushort Icon) Info(uint id)
    {
        if (ItemInfo.TryGetValue(id, out var v)) return v;
        var row = Plugin.DataManager.GetExcelSheet<Item>().GetRowOrDefault(id);
        v = row is { } r
            ? (r.Name.ExtractText(), !r.IsUntradable && r.ItemSearchCategory.RowId != 0, r.Icon)
            : ($"Item #{id}", false, (ushort)0);
        if (string.IsNullOrEmpty(v.Name)) v.Name = $"Item #{id}";
        ItemInfo[id] = v;
        return v;
    }

    public static string Gil(long n) => n.ToString("N0");

    public static ListingAdvice ForListing(RetainerSnapshot r, ListingEntry l, MarketData? m, HashSet<string> ownNames, int abovePercent)
    {
        if (m == null || m.NoData)
            return new ListingAdvice(r, l, ListingState.NoPrices, 0, string.Empty,
                m == null ? "Waiting for prices..." : "No market data for this item.", false, false, 0);

        var others = m.Listings.Where(x => x.Hq == l.Hq && !ownNames.Contains(x.Retainer)).OrderBy(x => x.Price).ToList();
        var lowest = others.FirstOrDefault();
        var vel = l.Hq ? m.VelocityHq : m.VelocityNq;
        var avg = l.Hq ? m.AvgSoldHq : m.AvgSoldNq;
        var notes = new List<string>();
        ListingState state;

        if (lowest == null)
        {
            state = ListingState.Lowest;
            notes.Add("No one else is selling this quality right now.");
        }
        else if (lowest.Price < l.UnitPrice)
        {
            state = ListingState.Undercut;
            notes.Add($"Undercut by {Gil(l.UnitPrice - lowest.Price)} gil (lowest {Gil(lowest.Price)}{Where(lowest)}).");
        }
        else
        {
            state = ListingState.Lowest;
            notes.Add(lowest.Price == l.UnitPrice ? "You're tied for lowest." : $"You're lowest. Next is {Gil(lowest.Price)}.");
        }

        var over = false;
        if (avg > 0 && l.UnitPrice > avg * (1 + abovePercent / 100f))
        {
            over = true;
            var pct = (int)Math.Round((l.UnitPrice / avg - 1) * 100);
            notes.Add($"Price is {pct}% above recent sales (~{Gil((long)avg)}), consider lowering.");
        }

        var slow = vel < 1f;
        if (slow) notes.Add(vel <= 0 ? "No recent sales, sells slowly." : $"Sells slowly (~{vel:0.#}/day).");

        return new ListingAdvice(r, l, state, lowest?.Price ?? 0, lowest == null ? string.Empty : Where(lowest),
            string.Join(" ", notes), over, slow, vel);
    }

    private static string Where(MarketListing l) => string.IsNullOrEmpty(l.World) ? string.Empty : $" on {l.World}";

    /// <summary>Price each for something you could sell: the cheapest other listing, else the recent average sale.</summary>
    public static SellAdvice ForHeld(uint itemId, bool hq, int qty, string where, MarketData? m, HashSet<string> ownNames, int listed)
    {
        if (m == null || m.NoData) return new SellAdvice(itemId, hq, qty, where, 0, 0, 0, listed, true);
        var lowest = m.Listings.Where(x => x.Hq == hq && !ownNames.Contains(x.Retainer)).Select(x => x.Price).DefaultIfEmpty(0u).Min();
        var avg = hq ? m.AvgSoldHq : m.AvgSoldNq;
        var each = lowest > 0 ? lowest : (uint)Math.Max(0, avg);
        var vel = hq ? m.VelocityHq : m.VelocityNq;
        return new SellAdvice(itemId, hq, qty, where, each, vel, (long)each * qty, listed, false);
    }
}
