using System;
using System.Linq;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface.Utility.Raii;
using MarketHelper.Windows;
using PocketPhoneApi;

namespace MarketHelper;

/// <summary>
/// Optional PocketPhone app: undercut badge, banners, and a compact advice screen.
/// Does nothing at all when PocketPhone isn't installed.
/// </summary>
public sealed class PhoneLink : IDisposable
{
    private readonly Plugin plugin;
    private readonly PocketPhoneIpc phone;
    private string lastBadge = "?";
    private DateTime lastDrawn = DateTime.MinValue;

    public PhoneLink(Plugin plugin)
    {
        this.plugin = plugin;
        phone = new PocketPhoneIpc(Plugin.PluginInterface, "markethelper");
        // Gold coins tile (0xRRGGBBAA).
        phone.RegisterApp("Market", "Coins", 0xE8B93AFF, DrawApp);
    }

    /// <summary>True while the phone app is on screen (drawn in the last couple of seconds).</summary>
    public bool RecentlyShown => DateTime.Now - lastDrawn < TimeSpan.FromSeconds(2);

    public void Notify(string title, string body) => phone.Notify(title, body);

    public void Update()
    {
        var n = plugin.UndercutCount;
        var badge = n <= 0 ? string.Empty : n > 99 ? "99+" : n.ToString();
        if (badge == lastBadge) return;
        lastBadge = badge;
        phone.SetBadge(badge);
    }

    private void DrawApp(Vector2 pos, Vector2 size, float scale)
    {
        lastDrawn = DateTime.Now;
        var w = ImGui.GetContentRegionAvail().X;
        ImGui.TextColored(Ui.Gold, "Advice only.");
        ImGui.SameLine();
        ImGui.TextColored(Ui.Grey, "Nothing is listed or changed for you.");
        MainWindow.DrawToolbar(plugin, w);
        ImGui.Spacing();

        // Undercut / needs-a-look list.
        var under = plugin.ListingAdvices.Where(a => a.State == ListingState.Undercut).ToList();
        ImGui.TextColored(Ui.Grey, under.Count > 0 ? $"UNDERCUT ({under.Count})" : "YOUR LISTINGS");
        if (plugin.ListingAdvices.Count == 0)
        {
            ImGui.TextWrapped("Open a retainer's sell list once so I can see your listings.");
        }
        else if (under.Count == 0)
        {
            ImGui.TextColored(Ui.Green, $"All {plugin.ListingAdvices.Count} listings are lowest (or have no price yet).");
        }
        else
        {
            foreach (var a in under.Take(8))
            {
                using var id = ImRaii.PushId($"{a.Retainer.RetainerId}:{a.Listing.Slot}");
                Ui.ItemIcon(a.Listing.ItemId, ImGui.GetTextLineHeight());
                ImGui.SameLine();
                ImGui.TextUnformatted(Ui.ItemLabel(a.Listing.ItemId, a.Listing.Hq));
                ImGui.TextColored(Ui.Red, $"  {Advisor.Gil(a.Listing.UnitPrice)} -> lowest {Advisor.Gil(a.LowestOther)}");
                ImGui.SameLine();
                ImGui.TextColored(Ui.Grey, $"({a.Retainer.Name}, seen {Ui.Ago(a.Retainer.ListingsSeen)})");
            }
            if (under.Count > 8) ImGui.TextColored(Ui.Grey, $"...and {under.Count - 8} more.");
        }

        ImGui.Spacing();
        ImGui.TextColored(Ui.Grey, "WORTH LISTING");
        var sell = plugin.SellAdvices.Where(x => !x.NoData && x.EachPrice > 0 && x.Total >= plugin.Config.MinStackValue).Take(6).ToList();
        if (sell.Count == 0) ImGui.TextWrapped("Nothing worth listing found yet.");
        foreach (var x in sell)
        {
            Ui.ItemIcon(x.ItemId, ImGui.GetTextLineHeight());
            ImGui.SameLine();
            ImGui.TextUnformatted($"{Ui.ItemLabel(x.ItemId, x.Hq)} x{x.Quantity}");
            ImGui.TextColored(Ui.Gold, $"  ~{Advisor.Gil(x.EachPrice)} each, sells ~{x.PerDay:0.#}/day");
        }

        ImGui.Spacing();
        if (ImGui.Button("Open MarketHelper", new Vector2(w, 0))) plugin.OpenMainWindow();
    }

    public void Dispose() => phone.Dispose();
}
