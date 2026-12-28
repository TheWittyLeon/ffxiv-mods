using System;
using System.Diagnostics;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface;
using Dalamud.Interface.Utility.Raii;
using PocketPhone.Phone;

namespace PocketPhone.Apps;

/// <summary>Eorzea time, local time and a countdown timer.</summary>
public sealed class ClockApp : PhoneApp
{
    public ClockApp(Plugin plugin) : base(plugin) { }

    public override string Id => "clock";
    public override string Name => "Clock";
    public override FontAwesomeIcon Icon => FontAwesomeIcon.Clock;
    public override Vector4 Accent => new(0.95f, 0.60f, 0.20f, 1f);
    public override string? Badge => running ? "1" : null;

    private readonly Stopwatch watch = new();
    private TimeSpan length = TimeSpan.Zero;
    private bool running;
    private bool finished;
    private int setMinutes = -1;
    private int setSeconds;

    private TimeSpan Remaining => length - watch.Elapsed is var r && r > TimeSpan.Zero ? r : TimeSpan.Zero;

    public override void Update()
    {
        if (!running || Remaining > TimeSpan.Zero) return;
        running = false;
        finished = true;
        watch.Stop();
        Plugin.Notifications.Push(this, "Timer finished", $"Your {Describe(length)} timer is done.");
    }

    private static string Describe(TimeSpan t) =>
        t.TotalMinutes >= 1 && t.Seconds == 0 ? $"{(int)t.TotalMinutes} min" : t.TotalMinutes >= 1 ? $"{(int)t.TotalMinutes}m {t.Seconds}s" : $"{t.Seconds}s";

    public override void Draw(AppRect rect)
    {
        if (setMinutes < 0)
        {
            setMinutes = Plugin.Config.TimerSeconds / 60;
            setSeconds = Plugin.Config.TimerSeconds % 60;
        }

        var s = PhoneUi.Scale;
        using var scroll = ImRaii.Child("##clock", new Vector2(-1, -1), false);
        var twentyFour = Plugin.Config.Use24HourClock;
        var fs = ImGui.GetFontSize();

        // Big clocks card.
        using (var card = new Card())
        {
            card.Custom((pos, w) =>
            {
                var dl = ImGui.GetWindowDrawList();
                var cx = pos.X + w / 2;
                PhoneUi.TextCentered(dl, "EORZEA", new Vector2(cx, pos.Y + fs * 0.5f), fs * 0.8f, PhoneUi.U32(PhoneUi.TextDim));
                PhoneUi.ClockText(dl, EorzeaTime.Format(twentyFour), new Vector2(cx, pos.Y + fs * 0.5f + 30 * s), 46 * s, PhoneUi.U32(Accent));
                var local = twentyFour ? DateTime.Now.ToString("HH:mm:ss") : DateTime.Now.ToString("h:mm:ss tt");
                PhoneUi.TextCentered(dl, "LOCAL", new Vector2(cx, pos.Y + 80 * s), fs * 0.8f, PhoneUi.U32(PhoneUi.TextDim));
                PhoneUi.ClockText(dl, local, new Vector2(cx, pos.Y + 106 * s), 32 * s, PhoneUi.U32(Vector4.One));
                return 126 * s;
            });
            card.Value("Date", DateTime.Now.ToString("ddd d MMM yyyy"));
            card.Value("UTC", DateTime.UtcNow.ToString(twentyFour ? "HH:mm" : "h:mm tt"));
        }

        var idle = !running && watch.Elapsed == TimeSpan.Zero;
        using (var card = new Card("Timer"))
        {
            card.Custom((pos, w) =>
            {
                var dl = ImGui.GetWindowDrawList();
                var shown = idle ? TimeSpan.FromSeconds(setMinutes * 60 + setSeconds) : Remaining;
                var text = shown.TotalHours >= 1 ? shown.ToString(@"h\:mm\:ss") : shown.ToString(@"mm\:ss");
                var col = finished && (DateTime.Now.Millisecond / 400) % 2 == 0 ? PhoneUi.Danger : Vector4.One;
                PhoneUi.ClockText(dl, finished ? "Done!" : text, new Vector2(pos.X + w / 2, pos.Y + 22 * s), 46 * s, PhoneUi.U32(col));
                if (!idle && length > TimeSpan.Zero)
                {
                    var frac = (float)Math.Clamp(watch.Elapsed.TotalSeconds / length.TotalSeconds, 0, 1);
                    var a = new Vector2(pos.X, pos.Y + 50 * s);
                    var b = new Vector2(pos.X + w, a.Y + 5 * s);
                    dl.AddRectFilled(a, b, PhoneUi.U32(new Vector4(1, 1, 1, 0.1f)), 3 * s);
                    dl.AddRectFilled(a, new Vector2(a.X + w * frac, b.Y), PhoneUi.U32(Accent), 3 * s);
                }
                return 58 * s;
            });

            if (idle)
            {
                card.Stepper("Minutes", ref setMinutes, 0, 999, 1);
                card.Stepper("Seconds", ref setSeconds, 0, 55, 5, v => v.ToString("00"));
                var preset = -1;
                if (card.Segmented("", new[] { "1m", "5m", "10m", "30m" }, ref preset))
                {
                    var secs = new[] { 60, 300, 600, 1800 }[preset];
                    setMinutes = secs / 60;
                    setSeconds = 0;
                }
            }
        }

        var spacing = ImGui.GetStyle().ItemSpacing.X;
        var full = new Vector2(ImGui.GetContentRegionAvail().X, 34 * s);
        var half = new Vector2((ImGui.GetContentRegionAvail().X - spacing) / 2, 34 * s);
        if (idle)
        {
            var total = setMinutes * 60 + setSeconds;
            using (ImRaii.Disabled(total <= 0))
            {
                if (ImGui.Button("Start", full))
                {
                    length = TimeSpan.FromSeconds(total);
                    Plugin.Config.TimerSeconds = total;
                    Plugin.Config.Save();
                    finished = false;
                    watch.Restart();
                    running = true;
                }
            }
        }
        else
        {
            if (ImGui.Button(running ? "Pause" : finished ? "Again" : "Resume", half))
            {
                if (running) { watch.Stop(); running = false; }
                else if (finished) { finished = false; watch.Restart(); running = true; }
                else { watch.Start(); running = true; }
            }
            ImGui.SameLine();
            using (ImRaii.PushColor(ImGuiCol.Button, new Vector4(1, 1, 1, 0.12f)))
            {
                if (ImGui.Button("Reset", half))
                {
                    watch.Reset();
                    running = false;
                    finished = false;
                    length = TimeSpan.Zero;
                }
            }
        }
    }
}
