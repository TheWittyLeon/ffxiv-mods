using System;
using System.Collections.Generic;
using System.Globalization;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface.Utility;
using Dalamud.Interface.Utility.Raii;
using Dalamud.Interface.Windowing;

namespace OutfitShuffle.Windows;

public sealed class MainWindow : Window
{
    private readonly Plugin plugin;
    private int month = DateTime.Now.Month;
    private int period; // 0 day, 1 evening, 2 night

    public MainWindow(Plugin plugin) : base("OutfitShuffle##main")
    {
        this.plugin = plugin;
        SizeConstraints = new WindowSizeConstraints { MinimumSize = new Vector2(460, 420), MaximumSize = new Vector2(4000, 4000) };
        Size = new Vector2(560, 640);
        SizeCondition = ImGuiCond.FirstUseEver;
    }

    public override void OnOpen() => plugin.Shuffler.RequestRefresh();

    private Configuration Cfg => plugin.Config;
    private static float S => ImGuiHelpers.GlobalScale;

    public override void Draw()
    {
        Ui.MasterSwitch(plugin);
        ImGui.SameLine(ImGui.GetContentRegionAvail().X - 120 * S + ImGui.GetCursorPosX() - ImGui.GetStyle().ItemSpacing.X);
        Ui.ShuffleButton(plugin, 120 * S);
        Ui.Status(plugin);
        ImGui.Separator();

        using var tabs = ImRaii.TabBar("##tabs");
        if (!tabs) return;
        using (var t = ImRaii.TabItem("Folders"))
            if (t) DrawFolders();
        using (var t = ImRaii.TabItem("When"))
            if (t) DrawWhen();
        using (var t = ImRaii.TabItem("Seasons"))
            if (t) DrawSeasons();
        using (var t = ImRaii.TabItem("Time of day"))
            if (t) DrawTimeOfDay();
        using (var t = ImRaii.TabItem("Preview"))
            if (t) DrawPreview();
    }

    private void Save() => Cfg.Save();

    private void DrawFolders()
    {
        ImGui.TextWrapped("Pick the Looks folders to choose from. Nothing ticked = any look in the phone.");
        var sub = Cfg.IncludeSubfolders;
        if (ImGui.Checkbox("Include sub-folders", ref sub)) { Cfg.IncludeSubfolders = sub; Save(); }
        Ui.FolderPicker(plugin, "base", Cfg.Folders, -1);
    }

    private void DrawWhen()
    {
        ImGui.TextWrapped("When should it shuffle? Tick as many as you like. It never changes your outfit in combat, duties, "
                          + "loading screens, cutscenes, GPose, crafting, gathering or fishing: it waits and tries again once you're free.");
        ImGui.Spacing();

        var b = Cfg.OnLogin;
        if (ImGui.Checkbox("When I log in", ref b)) { Cfg.OnLogin = b; Save(); }

        b = Cfg.Every;
        if (ImGui.Checkbox("Every", ref b)) { Cfg.Every = b; Save(); plugin.Shuffler.ArmTimers(DateTime.Now); }
        ImGui.SameLine();
        var hours = Cfg.EveryMinutes / 60;
        var mins = Cfg.EveryMinutes % 60;
        ImGui.SetNextItemWidth(90 * S);
        var changed = ImGui.InputInt("hours##h", ref hours, 1, 1);
        ImGui.SameLine();
        ImGui.SetNextItemWidth(90 * S);
        changed |= ImGui.InputInt("minutes##m", ref mins, 5, 15);
        if (changed)
        {
            Cfg.EveryMinutes = Math.Clamp(Math.Max(0, hours) * 60 + Math.Clamp(mins, 0, 59), 15, 7 * 24 * 60);
            Save();
            plugin.Shuffler.ArmTimers(DateTime.Now);
        }
        ImGui.TextDisabled("   (at least 15 minutes; Shuffle now restarts the count)");

        b = Cfg.AtTime;
        if (ImGui.Checkbox("Every day at", ref b)) { Cfg.AtTime = b; Save(); plugin.Shuffler.ArmTimers(DateTime.Now); }
        ImGui.SameLine();
        var h = Cfg.AtHour;
        var m = Cfg.AtMinute;
        ImGui.SetNextItemWidth(90 * S);
        changed = ImGui.InputInt("##ath", ref h, 1, 1);
        ImGui.SameLine();
        ImGui.TextUnformatted(":");
        ImGui.SameLine();
        ImGui.SetNextItemWidth(90 * S);
        changed |= ImGui.InputInt("(your PC's clock)##atm", ref m, 5, 15);
        if (changed)
        {
            Cfg.AtHour = (h % 24 + 24) % 24;
            Cfg.AtMinute = (m % 60 + 60) % 60;
            Save();
            plugin.Shuffler.ArmTimers(DateTime.Now);
        }

        ImGui.Spacing();
        ImGui.Separator();
        ImGui.TextColored(Ui.Grey, "No repeats");
        ImGui.TextWrapped("It never picks the look you're already wearing. You can also skip the last few looks it put on.");
        var avoid = Cfg.AvoidLast;
        ImGui.SetNextItemWidth(160 * S);
        if (ImGui.SliderInt("Skip the last N looks", ref avoid, 0, 20)) { Cfg.AvoidLast = avoid; Save(); }
        if (Cfg.History.Count > 0)
        {
            ImGui.SameLine();
            if (ImGui.SmallButton("Forget history")) { Cfg.History.Clear(); Save(); }
        }

        ImGui.Spacing();
        ImGui.Separator();
        ImGui.TextColored(Ui.Grey, "Extra care");
        b = Cfg.WaitWhileMounted;
        if (ImGui.Checkbox("Also wait while I'm on a mount", ref b)) { Cfg.WaitWhileMounted = b; Save(); }
        ImGui.TextDisabled("   (it always waits while you ride as someone's passenger)");

        ImGui.Spacing();
        ImGui.Separator();
        ImGui.TextColored(Ui.Grey, "Phone");
        b = Cfg.ShowWidget;
        if (ImGui.Checkbox("Show a small widget on the phone's home screen", ref b)) plugin.SetWidget(b);
    }

    private void DrawSeasons()
    {
        var b = Cfg.Seasonal;
        if (ImGui.Checkbox("Use seasonal folders", ref b)) { Cfg.Seasonal = b; Save(); }
        ImGui.TextWrapped("For a month with folders ticked here, those folders are used instead of the normal ones "
                          + "(and instead of the time-of-day folders). Months with nothing ticked use the normal rules.");
        ImGui.Spacing();

        var names = CultureInfo.CurrentCulture.DateTimeFormat;
        ImGui.SetNextItemWidth(180 * S);
        using (var combo = ImRaii.Combo("Month", names.GetMonthName(month)))
        {
            if (combo)
            {
                for (var i = 1; i <= 12; i++)
                {
                    var has = Cfg.MonthFolders.TryGetValue(i, out var l) && l.Count > 0;
                    if (ImGui.Selectable($"{names.GetMonthName(i)}{(has ? "  *" : "")}", i == month)) month = i;
                }
            }
        }
        if (!Cfg.MonthFolders.TryGetValue(month, out var list))
        {
            list = new List<string>();
            Cfg.MonthFolders[month] = list;
        }
        ImGui.TextColored(Ui.Grey, $"{names.GetMonthName(month)}: {Ui.Summary(list)}");
        Ui.FolderPicker(plugin, $"month{month}", list, -1);
    }

    private void DrawTimeOfDay()
    {
        var b = Cfg.TimeOfDay;
        if (ImGui.Checkbox("Use day / evening / night folders", ref b)) { Cfg.TimeOfDay = b; Save(); }
        var et = Cfg.UseEorzeaTime ? 1 : 0;
        ImGui.TextUnformatted("Clock:");
        ImGui.SameLine();
        if (ImGui.RadioButton("My real time", ref et, 0)) { Cfg.UseEorzeaTime = false; Save(); }
        ImGui.SameLine();
        if (ImGui.RadioButton("Eorzea time", ref et, 1)) { Cfg.UseEorzeaTime = true; Save(); }
        var (now, _) = plugin.Shuffler.CurrentPeriod();
        ImGui.TextColored(Ui.Grey, $"It's {now.ToLowerInvariant()} now ({(Cfg.UseEorzeaTime ? $"Eorzea {Shuffler.EorzeaHour():00}:00" : DateTime.Now.ToString("HH:mm"))}).");
        if (Cfg.UseEorzeaTime) ImGui.TextDisabled("An Eorzea day is 70 real minutes, so pair this with \"Every\" for changes during play.");

        Hour("Day starts at", Cfg.DayStart, v => Cfg.DayStart = v);
        Hour("Evening starts at", Cfg.EveningStart, v => Cfg.EveningStart = v);
        Hour("Night starts at", Cfg.NightStart, v => Cfg.NightStart = v);
        ImGui.TextWrapped("A part of the day with no folders ticked uses your normal folders.");
        ImGui.Spacing();

        ImGui.RadioButton("Day", ref period, 0);
        ImGui.SameLine();
        ImGui.RadioButton("Evening", ref period, 1);
        ImGui.SameLine();
        ImGui.RadioButton("Night", ref period, 2);
        var list = period switch { 0 => Cfg.DayFolders, 1 => Cfg.EveningFolders, _ => Cfg.NightFolders };
        ImGui.TextColored(Ui.Grey, Ui.Summary(list));
        Ui.FolderPicker(plugin, $"period{period}", list, -1);
    }

    private void Hour(string label, int value, Action<int> set)
    {
        ImGui.SetNextItemWidth(120 * S);
        if (ImGui.SliderInt(label, ref value, 0, 23, "%d:00"))
        {
            set(value);
            Save();
        }
    }

    private void DrawPreview()
    {
        ImGui.TextWrapped("These are the looks the rules would pick from right now. Greyed ones are skipped this time.");
        Ui.Preview(plugin, -1);
    }
}
