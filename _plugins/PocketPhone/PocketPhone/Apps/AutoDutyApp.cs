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
/// AutoDuty on the phone: running/stopped status from AutoDuty's IPC, Stop, and a duty picker that
/// starts runs with AutoDuty's own "/autoduty run Mode TerritoryId Loops" command.
/// </summary>
public sealed class AutoDutyApp : PhoneApp, IHomeWidget
{
    public AutoDutyApp(Plugin plugin) : base(plugin) { }

    public override string Id => "autoduty";
    public override string Name => "AutoDuty";
    public override FontAwesomeIcon Icon => FontAwesomeIcon.Dungeon;
    public override Vector4 Accent => new(0.62f, 0.48f, 0.95f, 1f);

    private static readonly string[] Modes = { "Support", "Trust", "Regular", "Trial", "Raid" };

    private sealed record Duty(uint Territory, string Name, int Level, int Kind);

    private List<Duty>? duties;
    private readonly Dictionary<uint, bool> hasPath = new();
    private string query = string.Empty;
    private int kind; // 0 dungeons, 1 trials, 2 raids
    private int mode;
    private int loops = 1;
    private Duty? picked;
    private string message = string.Empty;

    private DateTime loadedChecked = DateTime.MinValue;
    private bool loaded;
    private DateTime nextPoll = DateTime.MinValue;
    private bool running;
    private bool looping;
    private bool navigating;
    private bool? wasRunning;
    private DateTime startedAt;

    private bool Loaded
    {
        get
        {
            if (DateTime.Now - loadedChecked > TimeSpan.FromSeconds(3))
            {
                loadedChecked = DateTime.Now;
                loaded = Plugin.PluginInterface.InstalledPlugins.Any(p => p.IsLoaded && p.InternalName == "AutoDuty");
            }
            return loaded;
        }
    }

    /// <summary>AutoDuty answers these with bool? (null when it can't tell).</summary>
    internal static bool? Ask(string label)
    {
        // Remember which signature worked, so we don't throw (and catch) an exception several times a second.
        var plainFirst = plainBool.Contains(label);
        for (var round = 0; round < 2; round++, plainFirst = !plainFirst)
        {
            try
            {
                var r = plainFirst
                    ? Plugin.PluginInterface.GetIpcSubscriber<bool>(label).InvokeFunc()
                    : Plugin.PluginInterface.GetIpcSubscriber<bool?>(label).InvokeFunc();
                if (plainFirst) plainBool.Add(label); else plainBool.Remove(label);
                return r;
            }
            catch (Dalamud.Plugin.Ipc.Exceptions.IpcNotReadyError) { return null; }
            catch { }
        }
        return null;
    }

    private static readonly HashSet<string> plainBool = new();

    private bool PathFor(uint territory)
    {
        if (hasPath.TryGetValue(territory, out var v)) return v;
        bool? r;
        try { r = Plugin.PluginInterface.GetIpcSubscriber<uint, bool?>("AutoDuty.ContentHasPath").InvokeFunc(territory); }
        catch
        {
            try { r = Plugin.PluginInterface.GetIpcSubscriber<uint, bool>("AutoDuty.ContentHasPath").InvokeFunc(territory); }
            catch { r = null; }
        }
        hasPath[territory] = r ?? true; // unknown: let AutoDuty decide
        return hasPath[territory];
    }

    public override string? Badge => Loaded && running ? "on" : null;

    public override void Update()
    {
        if (DateTime.Now < nextPoll) return;
        nextPoll = DateTime.Now.AddSeconds(1);
        if (!Loaded) { running = false; wasRunning = null; return; }
        var stopped = Ask("AutoDuty.IsStopped");
        running = stopped == false;
        looping = Ask("AutoDuty.IsLooping") == true;
        navigating = Ask("AutoDuty.IsNavigating") == true;
        if (wasRunning is { } before && before != running)
        {
            if (running) startedAt = DateTime.Now;
            Plugin.Notifications.Push(this, running ? "AutoDuty started" : "AutoDuty stopped",
                running ? (picked?.Name ?? string.Empty) : $"Ran for {Elapsed()}");
        }
        if (wasRunning == null && running) startedAt = DateTime.Now;
        wasRunning = running;
    }

    private string Elapsed()
    {
        var t = DateTime.Now - startedAt;
        return t.TotalHours >= 1 ? $"{(int)t.TotalHours}h {t.Minutes:00}m" : $"{t.Minutes}m {t.Seconds:00}s";
    }

    private void LoadDuties()
    {
        duties = new List<Duty>();
        foreach (var c in Plugin.DataManager.GetExcelSheet<Lumina.Excel.Sheets.ContentFinderCondition>())
        {
            var type = c.ContentType.RowId; // 2 dungeon, 4 trial, 5 raid
            var k = type switch { 2 => 0, 4 => 1, 5 => 2, _ => -1 };
            if (k < 0 || c.TerritoryType.RowId == 0) continue;
            var name = c.Name.ExtractText();
            if (name.Length == 0) continue;
            name = char.ToUpperInvariant(name[0]) + name[1..];
            duties.Add(new Duty(c.TerritoryType.RowId, name, c.ClassJobLevelRequired, k));
        }
        duties = duties.GroupBy(d => d.Territory).Select(g => g.First()).OrderBy(d => d.Level).ThenBy(d => d.Name).ToList();
    }

    private void Run(Duty d)
    {
        message = StartRun(d.Territory, Modes[mode], Math.Clamp(loops, 1, 999))
            ? $"Started {d.Name} x{loops} ({Modes[mode]})."
            : "AutoDuty didn't answer. Is it on?";
        picked = d;
    }

    /// <summary>
    /// Starts AutoDuty on one duty. Its chat command only takes a loop count for the duty already picked in its
    /// window, so this sets the mode with AutoDuty.SetConfig and starts with AutoDuty.Run(territory, loops, bareMode).
    /// </summary>
    public static bool StartRun(uint territory, string mode, int loops)
    {
        try
        {
            try { Plugin.PluginInterface.GetIpcSubscriber<string, object, object>("AutoDuty.SetConfig").InvokeAction("DutyModeEnum", mode); }
            catch (Exception e)
            {
                Plugin.Log.Warning(e, "AutoDuty: SetConfig failed, using the cfg command");
                GameChat.PluginCommand($"/autoduty cfg DutyModeEnum {mode}");
            }
            Plugin.PluginInterface.GetIpcSubscriber<uint, int, bool, object>("AutoDuty.Run").InvokeAction(territory, loops, false);
            Plugin.Log.Information($"AutoDuty: run territory {territory} x{loops} ({mode})");
            return true;
        }
        catch (Exception e)
        {
            Plugin.Log.Warning(e, "AutoDuty: Run failed");
            return false;
        }
    }

    private void Stop()
    {
        try
        {
            Plugin.PluginInterface.GetIpcSubscriber<object>("AutoDuty.Stop").InvokeAction();
            message = "Stopped.";
        }
        catch
        {
            message = GameChat.PluginCommand("/autoduty stop") ? "Stopped." : "AutoDuty did not answer.";
        }
        nextPoll = DateTime.Now.AddSeconds(0.3);
    }

    public override void Draw(AppRect rect)
    {
        var s = PhoneUi.Scale;
        using var scroll = ImRaii.Child("##autoduty", new Vector2(-1, -1), false);
        if (!Loaded)
        {
            ImGui.PushTextWrapPos();
            ImGui.TextColored(PhoneUi.TextDim, "This app needs AutoDuty. Install or turn it on in /xlplugins, and it lights up here.");
            ImGui.PopTextWrapPos();
            return;
        }

        using (var card = new Card("Now"))
        {
            card.Value("State", running ? (navigating ? "Running (moving)" : "Running") : "Stopped", running ? Accent : null);
            if (running)
            {
                card.Value("Looping", looping ? "Yes" : "No");
                card.Value("Time", Elapsed());
                if (picked != null) card.Value("Duty", picked.Name);
                if (card.Button("AutoDuty", "Stop", PhoneUi.WithAlpha(PhoneUi.Danger, 0.7f))) Stop();
            }
            if (card.Link("Open AutoDuty", null, null, FontAwesomeIcon.ExternalLinkAlt)) GameChat.PluginCommand("/autoduty");
        }
        if (message.Length > 0) ImGui.TextColored(PhoneUi.TextDim, message);

        if (duties == null) LoadDuties();
        using (var card = new Card("Start a run"))
        {
            card.Segmented("##kind", new[] { "Dungeons", "Trials", "Raids" }, ref kind);
            card.Segmented("Mode", Modes, ref mode);
            card.Stepper("Runs", ref loops, 1, 99);
        }
        ImGui.SetNextItemWidth(-1);
        ImGui.InputTextWithHint("##adq", "Search duties", ref query, 60);

        var q = query.Trim();
        var shown = 0;
        using var list = new Card();
        foreach (var d in duties!)
        {
            if (d.Kind != kind) continue;
            if (q.Length > 0 && !d.Name.Contains(q, StringComparison.OrdinalIgnoreCase)) continue;
            if (!PathFor(d.Territory)) continue;
            if (++shown > 60) break;
            list.Custom((pos, w) =>
            {
                var b = ImGui.GetFrameHeight();
                var dl = ImGui.GetWindowDrawList();
                var bw = ImGui.CalcTextSize("Run").X + 18 * s;
                var lvl = $"Lv {d.Level}";
                var lw = ImGui.CalcTextSize(lvl).X;
                dl.AddText(pos + new Vector2(0, (b - ImGui.GetTextLineHeight()) / 2), PhoneUi.U32(Vector4.One), PhoneUi.Ellipsize(d.Name, w - bw - lw - 18 * s));
                dl.AddText(new Vector2(pos.X + w - bw - lw - 8 * s, pos.Y + (b - ImGui.GetTextLineHeight()) / 2), PhoneUi.U32(PhoneUi.TextDim), lvl);
                ImGui.SetCursorScreenPos(new Vector2(pos.X + w - bw, pos.Y));
                using (ImRaii.Disabled(running))
                using (ImRaii.PushColor(ImGuiCol.Button, PhoneUi.WithAlpha(Accent, 0.6f)))
                    if (ImGui.Button($"Run##r{d.Territory}", new Vector2(bw, b))) Run(d);
                return b;
            });
        }
        if (shown == 0) list.Value("No duty with an AutoDuty path", string.Empty);
    }

    public float WidgetHeight => Loaded && running ? 54 : 0;

    public void DrawWidget(Vector2 min, Vector2 size)
    {
        var s = PhoneUi.Scale;
        var dl = ImGui.GetWindowDrawList();
        PhoneUi.AppTile(dl, min + new Vector2(10 * s, (size.Y - 34 * s) / 2), 34 * s, Accent, Icon);
        var x = min.X + 54 * s;
        var line = ImGui.GetTextLineHeight();
        dl.AddText(new Vector2(x, min.Y + size.Y / 2 - line), PhoneUi.U32(Vector4.One), PhoneUi.Ellipsize("AutoDuty: " + (picked?.Name ?? "running"), size.X - 64 * s));
        dl.AddText(new Vector2(x, min.Y + size.Y / 2 + 1 * s), PhoneUi.U32(PhoneUi.TextDim), $"{(looping ? "Looping · " : "")}{Elapsed()}");
        ImGui.SetCursorScreenPos(min);
        if (ImGui.InvisibleButton("##adwidget", size)) Plugin.ShowApp(this);
    }
}
