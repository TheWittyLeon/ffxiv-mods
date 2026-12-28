using System;
using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface;
using Dalamud.Interface.Utility.Raii;
using PocketPhone.Phone;

namespace PocketPhone.Apps;

/// <summary>
/// A month view with the game's resets and your own events (RP nights, raids, venue openings), with reminder banners.
/// Resets use the game's fixed times: daily 15:00 UTC, weekly Tuesday 08:00 UTC, Grand Company supply 20:00 UTC.
/// </summary>
public sealed class CalendarApp : PhoneApp, IHomeWidget
{
    public CalendarApp(Plugin plugin) : base(plugin) { }

    public override string Id => "calendar";
    public override string Name => "Calendar";
    public override FontAwesomeIcon Icon => FontAwesomeIcon.CalendarAlt;
    public override Vector4 Accent => new(1f, 0.38f, 0.36f, 1f);

    private static readonly string[] RepeatNames = { "Once", "Daily", "Weekly" };

    // ---- times ---------------------------------------------------------------------------------

    public static DateTime NextDailyReset(DateTime utcNow)
    {
        var t = utcNow.Date.AddHours(15);
        return t > utcNow ? t : t.AddDays(1);
    }

    public static DateTime NextWeeklyReset(DateTime utcNow)
    {
        var t = utcNow.Date.AddHours(8);
        var days = ((int)DayOfWeek.Tuesday - (int)t.DayOfWeek + 7) % 7;
        t = t.AddDays(days);
        return t > utcNow ? t : t.AddDays(7);
    }

    public static DateTime NextGcReset(DateTime utcNow)
    {
        var t = utcNow.Date.AddHours(20);
        return t > utcNow ? t : t.AddDays(1);
    }

    /// <summary>The next time (local) at or after <paramref name="from"/> that this event happens, or null if it's over.</summary>
    private static DateTime? NextOf(CalendarEvent e, DateTime from)
    {
        var t = e.When;
        if (e.Repeat == 0) return t >= from ? t : null;
        var step = e.Repeat == 1 ? TimeSpan.FromDays(1) : TimeSpan.FromDays(7);
        if (t >= from) return t;
        var n = Math.Ceiling((from - t).Ticks / (double)step.Ticks);
        return t + TimeSpan.FromTicks(step.Ticks * (long)n);
    }

    private static bool OnDay(CalendarEvent e, DateTime day)
    {
        if (day.Date < e.When.Date) return false;
        return e.Repeat switch
        {
            0 => e.When.Date == day.Date,
            1 => true,
            _ => (day.Date - e.When.Date).Days % 7 == 0,
        };
    }

    private sealed record Upcoming(string Title, DateTime When, bool Game, CalendarEvent? Event);

    private List<Upcoming> UpcomingList(int days)
    {
        var now = DateTime.Now;
        var until = now.AddDays(days);
        var list = new List<Upcoming>();
        var utc = DateTime.UtcNow;
        list.Add(new("Daily reset", NextDailyReset(utc).ToLocalTime(), true, null));
        list.Add(new("Weekly reset", NextWeeklyReset(utc).ToLocalTime(), true, null));
        list.Add(new("Grand Company supply reset", NextGcReset(utc).ToLocalTime(), true, null));
        foreach (var e in Plugin.Config.CalendarEvents)
        {
            var t = NextOf(e, now.AddMinutes(-30));
            while (t is { } tt && tt <= until)
            {
                list.Add(new(e.Title, tt, false, e));
                if (e.Repeat == 0) break;
                t = tt.AddDays(e.Repeat == 1 ? 1 : 7);
                if (list.Count > 60) break;
            }
        }
        return list.Where(u => u.When <= until).OrderBy(u => u.When).ToList();
    }

    // ---- reminders -----------------------------------------------------------------------------

    private DateTime nextTick = DateTime.MinValue;

    public override void Update()
    {
        if (DateTime.Now < nextTick) return;
        nextTick = DateTime.Now.AddSeconds(5);
        var cfg = Plugin.Config;
        var now = DateTime.Now;
        var changed = false;

        foreach (var e in cfg.CalendarEvents)
        {
            if (NextOf(e, now.AddMinutes(-1)) is not { } t) continue;
            var remindAt = t.AddMinutes(-e.RemindMinutes);
            if (now >= remindAt && now < t.AddMinutes(1) && e.LastReminded < remindAt)
            {
                var mins = (int)Math.Round((t - now).TotalMinutes);
                Plugin.Notifications.Push(this, e.Title, mins <= 0 ? "Starting now" : $"In {mins} min · {t:t}");
                e.LastReminded = now;
                changed = true;
            }
        }

        if (cfg.CalendarResetBanners && Plugin.ClientState.IsLoggedIn)
        {
            var utc = DateTime.UtcNow;
            var lastDaily = NextDailyReset(utc).AddDays(-1);
            if (cfg.CalendarLastDaily < lastDaily)
            {
                if (cfg.CalendarLastDaily != default) Plugin.Notifications.Push(this, "Daily reset", "Roulettes, beast tribe quests and more are back.");
                cfg.CalendarLastDaily = lastDaily;
                changed = true;
            }
            var lastWeekly = NextWeeklyReset(utc).AddDays(-7);
            if (cfg.CalendarLastWeekly < lastWeekly)
            {
                if (cfg.CalendarLastWeekly != default) Plugin.Notifications.Push(this, "Weekly reset", "Tomestone cap, raids and Wondrous Tails are reset.");
                cfg.CalendarLastWeekly = lastWeekly;
                changed = true;
            }
        }
        if (changed) cfg.Save();
    }

    // ---- drawing -------------------------------------------------------------------------------

    private DateTime month = new(DateTime.Today.Year, DateTime.Today.Month, 1);
    private DateTime selected = DateTime.Today;
    private int screen; // 0 calendar, 1 edit
    private CalendarEvent? editing;
    private string eTitle = string.Empty;
    private int eHour = 20, eMinute, eRepeat, eRemind = 15;
    private DateTime eDay = DateTime.Today;

    public override void OnClosed() => screen = 0;

    public override void Draw(AppRect rect)
    {
        var s = PhoneUi.Scale;
        using var scroll = ImRaii.Child("##cal", new Vector2(-1, -1), false);
        if (screen == 1) { DrawEdit(s); return; }

        using (var c = new Card())
            c.Custom((pos, w) => DrawMonth(pos, w, s));

        var dayEvents = Plugin.Config.CalendarEvents.Where(e => OnDay(e, selected)).OrderBy(e => e.When.TimeOfDay).ToList();
        using (var c = new Card(selected.Date == DateTime.Today ? "Today" : selected.ToString("dddd d MMMM")))
        {
            foreach (var e in dayEvents)
                if (c.Link($"{e.Title}##{e.Id:N}", e.When.ToString("t") + (e.Repeat > 0 ? $" · {RepeatNames[e.Repeat]}" : ""), null, FontAwesomeIcon.CalendarDay))
                    StartEdit(e);
            if (selected.DayOfWeek == DayOfWeek.Tuesday || (selected.DayOfWeek == DayOfWeek.Monday && NextWeeklyReset(DateTime.UtcNow).ToLocalTime().DayOfWeek == DayOfWeek.Monday))
            {
                var wr = NextWeeklyReset(DateTime.UtcNow).ToLocalTime();
                if (wr.DayOfWeek == selected.DayOfWeek) c.Value("Weekly reset", wr.ToString("t"), PhoneUi.TextDim);
            }
            if (dayEvents.Count == 0) c.Value("Nothing planned", string.Empty);
            if (c.Link("Add an event", null, Accent, FontAwesomeIcon.Plus)) StartEdit(null);
        }

        using (var c = new Card("Coming up"))
        {
            foreach (var u in UpcomingList(7).Take(8))
            {
                var span = u.When - DateTime.Now;
                var when = span.TotalHours < 24 ? (span.TotalMinutes < 60 ? $"in {Math.Max(0, (int)span.TotalMinutes)} min" : $"in {(int)span.TotalHours} h {span.Minutes} min")
                    : u.When.ToString("ddd t");
                c.Value(u.Title, when, u.Game ? PhoneUi.TextDim : Accent);
            }
        }

        using (var c = new Card("Settings"))
        {
            var v = Plugin.Config.CalendarResetBanners;
            if (c.Toggle("Banner at daily and weekly reset", ref v)) { Plugin.Config.CalendarResetBanners = v; Plugin.Config.Save(); }
        }
    }

    private float DrawMonth(Vector2 pos, float w, float s)
    {
        var dl = ImGui.GetWindowDrawList();
        var line = ImGui.GetTextLineHeight();
        var b = ImGui.GetFrameHeight();
        ImGui.SetCursorScreenPos(pos);
        if (PhoneUi.IconButton(FontAwesomeIcon.ChevronLeft, "calprev", new Vector2(b))) month = month.AddMonths(-1);
        var title = month.ToString("MMMM yyyy");
        dl.AddText(new Vector2(pos.X + (w - ImGui.CalcTextSize(title).X) / 2, pos.Y + (b - line) / 2), PhoneUi.U32(Vector4.One), title);
        ImGui.SetCursorScreenPos(new Vector2(pos.X + w - b, pos.Y));
        if (PhoneUi.IconButton(FontAwesomeIcon.ChevronRight, "calnext", new Vector2(b))) month = month.AddMonths(1);

        var cell = w / 7;
        var y = pos.Y + b + 6 * s;
        var first = (int)System.Globalization.CultureInfo.CurrentCulture.DateTimeFormat.FirstDayOfWeek;
        for (var i = 0; i < 7; i++)
        {
            var dn = System.Globalization.CultureInfo.CurrentCulture.DateTimeFormat.ShortestDayNames[(first + i) % 7];
            dl.AddText(new Vector2(pos.X + i * cell + (cell - ImGui.CalcTextSize(dn).X) / 2, y), PhoneUi.U32(PhoneUi.TextDim), dn);
        }
        y += line + 4 * s;
        var offset = ((int)month.DayOfWeek - first + 7) % 7;
        var days = DateTime.DaysInMonth(month.Year, month.Month);
        var rowH = line + 10 * s;
        var events = Plugin.Config.CalendarEvents;
        var weekly = NextWeeklyReset(DateTime.UtcNow).ToLocalTime().DayOfWeek;
        for (var d = 1; d <= days; d++)
        {
            var idx = offset + d - 1;
            var c = new Vector2(pos.X + idx % 7 * cell + cell / 2, y + idx / 7 * rowH + rowH / 2 - 2 * s);
            var day = new DateTime(month.Year, month.Month, d);
            var isSel = day == selected.Date;
            var isToday = day == DateTime.Today;
            if (isSel) dl.AddCircleFilled(c, line * 0.8f, PhoneUi.U32(isToday ? Accent : new Vector4(1, 1, 1, 0.2f)));
            else if (isToday) dl.AddCircle(c, line * 0.8f, PhoneUi.U32(Accent), 24, 1.5f * s);
            var txt = d.ToString();
            dl.AddText(c - ImGui.CalcTextSize(txt) / 2, PhoneUi.U32(Vector4.One), txt);
            var dotY = c.Y + line * 0.55f + 2 * s;
            var dots = 0;
            if (events.Any(e => OnDay(e, day))) { dl.AddCircleFilled(new Vector2(c.X - 3 * s, dotY), 1.8f * s, PhoneUi.U32(Accent)); dots++; }
            if (day.DayOfWeek == weekly) dl.AddCircleFilled(new Vector2(c.X + (dots > 0 ? 3 : 0) * s, dotY), 1.8f * s, PhoneUi.U32(PhoneUi.TextDim));
            ImGui.SetCursorScreenPos(c - new Vector2(cell / 2, rowH / 2));
            if (ImGui.InvisibleButton($"##d{d}", new Vector2(cell, rowH))) selected = day;
        }
        var rows = (offset + days + 6) / 7;
        return b + 6 * s + line + 4 * s + rows * rowH;
    }

    private void StartEdit(CalendarEvent? e)
    {
        editing = e;
        eTitle = e?.Title ?? string.Empty;
        eDay = e?.When.Date ?? selected.Date;
        eHour = e?.When.Hour ?? 20;
        eMinute = e?.When.Minute ?? 0;
        eRepeat = e?.Repeat ?? 0;
        eRemind = e?.RemindMinutes ?? 15;
        screen = 1;
    }

    private void DrawEdit(float s)
    {
        if (PhoneUi.IconButton(FontAwesomeIcon.ChevronLeft, "calback")) { screen = 0; return; }
        ImGui.SameLine();
        ImGui.TextUnformatted(editing == null ? "New event" : "Edit event");
        ImGui.SetNextItemWidth(-1);
        ImGui.InputTextWithHint("##evtitle", "What's happening?", ref eTitle, 80);
        using (var c = new Card())
        {
            c.Custom((pos, w) =>
            {
                var b = ImGui.GetFrameHeight();
                ImGui.SetCursorScreenPos(pos);
                if (PhoneUi.IconButton(FontAwesomeIcon.ChevronLeft, "evdprev", new Vector2(b))) eDay = eDay.AddDays(-1);
                var t = eDay.ToString("ddd d MMM yyyy");
                ImGui.GetWindowDrawList().AddText(new Vector2(pos.X + (w - ImGui.CalcTextSize(t).X) / 2, pos.Y + (b - ImGui.GetTextLineHeight()) / 2), PhoneUi.U32(Vector4.One), t);
                ImGui.SetCursorScreenPos(new Vector2(pos.X + w - b, pos.Y));
                if (PhoneUi.IconButton(FontAwesomeIcon.ChevronRight, "evdnext", new Vector2(b))) eDay = eDay.AddDays(1);
                return b;
            });
            c.Stepper("Hour", ref eHour, 0, 23, 1, h => DateTime.Today.AddHours(h).ToString("htt").ToLowerInvariant() is var x && Plugin.Config.Use24HourClock ? $"{h:00}" : x);
            c.Stepper("Minute", ref eMinute, 0, 55, 5, m => $":{m:00}");
            c.Segmented("Repeat", RepeatNames, ref eRepeat);
            c.Stepper("Remind me", ref eRemind, 0, 240, 5, m => m == 0 ? "at start" : $"{m} min before");
        }
        var w2 = (ImGui.GetContentRegionAvail().X - 6 * s) / 2;
        if (editing != null)
        {
            using (ImRaii.PushColor(ImGuiCol.Button, PhoneUi.WithAlpha(PhoneUi.Danger, 0.5f)))
                if (ImGui.Button("Delete", new Vector2(w2, 0)))
                {
                    Plugin.Config.CalendarEvents.Remove(editing);
                    Plugin.Config.Save();
                    screen = 0;
                    return;
                }
        }
        else if (ImGui.Button("Cancel", new Vector2(w2, 0))) { screen = 0; return; }
        ImGui.SameLine(0, 6 * s);
        using (ImRaii.Disabled(eTitle.Trim().Length == 0))
        using (ImRaii.PushColor(ImGuiCol.Button, PhoneUi.WithAlpha(Accent, 0.6f)))
            if (ImGui.Button("Save", new Vector2(w2, 0)))
            {
                var e = editing ?? new CalendarEvent();
                e.Title = eTitle.Trim();
                e.When = eDay.Date.AddHours(eHour).AddMinutes(eMinute);
                e.Repeat = eRepeat;
                e.RemindMinutes = eRemind;
                e.LastReminded = default;
                if (editing == null) Plugin.Config.CalendarEvents.Add(e);
                Plugin.Config.Save();
                selected = eDay;
                screen = 0;
            }
    }

    // ---- home widget: the next thing today ----------------------------------------------------

    private Upcoming? NextToday()
    {
        var u = UpcomingList(1).FirstOrDefault(x => !x.Game && x.When >= DateTime.Now.AddMinutes(-30));
        return u != null && u.When.Date == DateTime.Today ? u : null;
    }

    public float WidgetHeight => NextToday() != null ? 44 : 0;

    public void DrawWidget(Vector2 min, Vector2 size)
    {
        if (NextToday() is not { } u) return;
        var s = PhoneUi.Scale;
        var dl = ImGui.GetWindowDrawList();
        var line = ImGui.GetTextLineHeight();
        dl.AddRectFilled(min + new Vector2(12 * s, 10 * s), min + new Vector2(15 * s, size.Y - 10 * s), PhoneUi.U32(Accent), 2 * s);
        dl.AddText(min + new Vector2(22 * s, size.Y / 2 - line), PhoneUi.U32(Vector4.One), PhoneUi.Ellipsize(u.Title, size.X - 40 * s));
        dl.AddText(min + new Vector2(22 * s, size.Y / 2), PhoneUi.U32(PhoneUi.TextDim), "Today " + u.When.ToString("t"));
        ImGui.SetCursorScreenPos(min);
        if (ImGui.InvisibleButton("##calw", size)) Plugin.ShowApp(this);
    }
}
