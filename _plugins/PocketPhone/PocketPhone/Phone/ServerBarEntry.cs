using System;
using Dalamud.Game.Gui.Dtr;
using Dalamud.Game.Text;
using Dalamud.Game.Text.SeStringHandling;

namespace PocketPhone.Phone;

/// <summary>
/// The phone's entry in the server info bar (top right of the game screen). Click it to open or close
/// the phone. The bar only shows game-font text, so the "icon" is the game's boxed-P glyph.
/// </summary>
public sealed class ServerBarEntry : IDisposable
{
    private readonly Plugin plugin;
    private IDtrBarEntry? entry;
    private string lastText = string.Empty;

    public ServerBarEntry(Plugin plugin) => this.plugin = plugin;

    public void Update()
    {
        var c = plugin.Config;
        if (!c.ShowInServerBar)
        {
            Remove();
            return;
        }

        if (entry == null)
        {
            entry = Plugin.DtrBar.Get("PocketPhone");
            entry.OnClick = _ => plugin.TogglePhone();
            entry.Tooltip = "PocketPhone: click to open or close your phone";
            lastText = string.Empty;
        }

        var unread = plugin.Notifications.PendingCount;
        var text = SeIconChar.BoxedLetterP.ToIconString() + " Phone";
        if (c.ServerBarShowsTime)
            text += " " + (c.Use24HourClock ? DateTime.Now.ToString("HH:mm") : DateTime.Now.ToString("h:mm tt"));
        if (unread > 0)
            text += " " + (unread <= 31 ? ((SeIconChar)((int)SeIconChar.BoxedNumber0 + unread)).ToIconString() : "+");
        if (text == lastText) return;
        lastText = text;
        entry.Text = new SeStringBuilder().AddText(text).Build();
        entry.Shown = true;
    }

    private void Remove()
    {
        entry?.Remove();
        entry = null;
    }

    public void Dispose() => Remove();
}
