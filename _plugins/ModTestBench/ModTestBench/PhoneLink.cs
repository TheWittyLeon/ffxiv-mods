using System;
using System.Numerics;
using PocketPhoneApi;

namespace ModTestBench;

/// <summary>
/// Optional link to PocketPhone: a Test Bench app tile, an "on" badge while a mod is being tried, and a
/// banner when everything is put back. Does nothing at all when PocketPhone isn't installed.
/// </summary>
public sealed class PhoneLink : IDisposable
{
    private readonly Plugin plugin;
    private readonly PocketPhoneIpc phone;
    private string lastBadge = "?";

    public PhoneLink(Plugin plugin)
    {
        this.plugin = plugin;
        phone = new PocketPhoneIpc(Plugin.PluginInterface, "modtestbench");
        phone.RegisterApp("Test Bench", "Flask", 0x9B5DE5FF, DrawApp);
        plugin.Bench.PutBack += OnPutBack;
    }

    private void OnPutBack() => phone.Notify("Test Bench", "Everything is put back. Your mods are as normal.");

    /// <summary>Framework tick: keep the badge in step.</summary>
    public void Update()
    {
        var b = plugin.Bench;
        var badge = b.Active || b.Hidden.Count > 0 ? "on" : string.Empty;
        if (badge == lastBadge) return;
        lastBadge = badge;
        phone.SetBadge(badge);
    }

    private void DrawApp(Vector2 pos, Vector2 size, float scale)
    {
        plugin.Bench.RequestModListOnce();
        plugin.Ui.Draw(scale, small: true, "phone");
    }

    public void Dispose()
    {
        plugin.Bench.PutBack -= OnPutBack;
        phone.Dispose();
    }
}
