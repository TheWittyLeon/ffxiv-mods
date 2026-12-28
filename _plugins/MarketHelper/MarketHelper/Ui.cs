using System;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface.Textures;

namespace MarketHelper;

/// <summary>Small drawing helpers shared by the window and the phone app.</summary>
public static class Ui
{
    public static readonly Vector4 Gold = new(0.96f, 0.78f, 0.26f, 1f);
    public static readonly Vector4 Red = new(1f, 0.45f, 0.4f, 1f);
    public static readonly Vector4 Green = new(0.45f, 0.9f, 0.5f, 1f);
    public static readonly Vector4 Grey = new(0.7f, 0.72f, 0.78f, 1f);
    public static readonly Vector4 Orange = new(1f, 0.7f, 0.35f, 1f);

    public static string Ago(DateTime t)
    {
        if (t == DateTime.MinValue) return "never";
        var d = DateTime.Now - t;
        if (d.TotalSeconds < 60) return "just now";
        if (d.TotalMinutes < 60) return $"{(int)d.TotalMinutes} min ago";
        if (d.TotalHours < 24) return $"{(int)d.TotalHours} h ago";
        return $"{(int)d.TotalDays} day{((int)d.TotalDays == 1 ? "" : "s")} ago";
    }

    public static void ItemIcon(uint itemId, float size)
    {
        var icon = Advisor.Icon(itemId);
        if (icon == 0) { ImGui.Dummy(new Vector2(size)); return; }
        var tex = Plugin.TextureProvider.GetFromGameIcon(new GameIconLookup(icon)).GetWrapOrEmpty();
        ImGui.Image(tex.Handle, new Vector2(size));
    }

    public static string ItemLabel(uint itemId, bool hq) => Advisor.ItemName(itemId) + (hq ? " (HQ)" : "");

    public static Vector4 StateColour(ListingAdvice a)
        => a.State switch
        {
            ListingState.Undercut => Red,
            ListingState.Lowest when a.Overpriced => Orange,
            ListingState.Lowest => Green,
            _ => Grey,
        };

    public static string StateWord(ListingAdvice a)
        => a.State switch
        {
            ListingState.Undercut => "Undercut",
            ListingState.Lowest => "Lowest",
            _ => "-",
        };
}
