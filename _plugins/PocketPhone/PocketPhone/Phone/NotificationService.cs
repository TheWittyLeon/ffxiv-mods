using System;
using System.Collections.Generic;
using Dalamud.Interface;

namespace PocketPhone.Phone;

/// <summary>
/// Phone notifications. Any app can call <see cref="Push"/>; the phone shows a banner that slides down
/// from the top. If the phone is closed the notice is also printed to chat (Settings), and the banner
/// waits until the phone opens.
/// </summary>
public sealed class NotificationService
{
    public sealed record Notice(IPhoneApp? App, string Title, string Body, DateTime Time)
    {
        public FontAwesomeIcon Icon => App?.Icon ?? FontAwesomeIcon.Bell;
    }

    private static readonly TimeSpan MaxAge = TimeSpan.FromMinutes(10);

    private readonly Plugin plugin;
    private readonly Queue<Notice> pending = new();

    public NotificationService(Plugin plugin) => this.plugin = plugin;

    /// <param name="echoToChat">False for notices that already came from game chat (Shell Chat), so they aren't printed twice.</param>
    public void Push(IPhoneApp? app, string title, string body = "", bool echoToChat = true)
    {
        var notice = new Notice(app, title, body, DateTime.Now);
        pending.Enqueue(notice);
        while (pending.Count > 8) pending.Dequeue();

        if (echoToChat && plugin.Config.ChatWhenPhoneClosed && !plugin.PhoneOpen)
        {
            var who = app?.Name ?? "PocketPhone";
            Plugin.ChatGui.Print(body.Length > 0 ? $"[{who}] {title}: {body}" : $"[{who}] {title}", "PocketPhone");
        }
    }

    /// <summary>Takes the next notice to show, dropping stale ones.</summary>
    internal Notice? TakeNext()
    {
        while (pending.Count > 0)
        {
            var n = pending.Dequeue();
            if (DateTime.Now - n.Time < MaxAge) return n;
        }
        return null;
    }

    public int PendingCount => pending.Count;
}
