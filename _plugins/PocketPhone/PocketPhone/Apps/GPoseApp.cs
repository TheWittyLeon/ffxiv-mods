using System;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Game.ClientState.Conditions;
using Dalamud.Interface;
using Dalamud.Interface.Utility.Raii;
using PocketPhone.Phone;

namespace PocketPhone.Apps;

/// <summary>Photo helpers: GPose toggle, quick poses, golden-hour times and shortcuts to posing plugins.</summary>
public sealed class GPoseApp : PhoneApp
{
    public GPoseApp(Plugin plugin) : base(plugin) { }

    public override string Id => "gpose";
    public override string Name => "GPose";
    public override FontAwesomeIcon Icon => FontAwesomeIcon.Camera;
    public override Vector4 Accent => new(0.98f, 0.42f, 0.55f, 1f);

    // Emotes good for photos. "motion" plays them without the chat log line.
    private static readonly (string Label, string Command)[] Poses =
    {
        ("Idle pose", "/cpose"), ("Sit", "/sit motion"), ("Ground sit", "/groundsit motion"), ("Doze", "/doze motion"),
        ("Wave", "/wave motion"), ("Cheer", "/cheer motion"), ("Dance", "/dance motion"), ("Thumbs up", "/thumbsup motion"),
        ("Think", "/think motion"), ("Salute", "/salute motion"), ("Bow", "/bow motion"), ("Kneel", "/kneel motion"),
    };

    private static readonly (string Label, string Command)[] Tools =
    {
        ("Brio", "/brio"), ("Ktisis", "/ktisis"), ("Glamourer", "/glamourer"), ("Customize+", "/customize"),
        ("Penumbra", "/penumbra"), ("Simple Heels", "/heels"),
    };

    private string? lastError;

    private static bool InGPose => Plugin.ClientState.IsGPosing;

    private void Run(string command)
    {
        try { GameChat.Command(command); lastError = null; }
        catch (Exception e) { lastError = e.Message; Plugin.Log.Warning(e, $"GPose: {command} failed"); }
    }

    public override void Draw(AppRect rect)
    {
        var s = PhoneUi.Scale;
        using var scroll = ImRaii.Child("##gpose", new Vector2(-1, -1), false);

        // Big toggle button.
        var label = InGPose ? "Leave GPose" : "Enter GPose";
        using (ImRaii.PushColor(ImGuiCol.Button, InGPose ? PhoneUi.WithAlpha(PhoneUi.Danger, 0.7f) : PhoneUi.WithAlpha(Accent, 0.7f)))
            if (ImGui.Button(label, new Vector2(ImGui.GetContentRegionAvail().X, 38 * s))) Run("/gpose");
        ImGui.Spacing();

        // Pose grid.
        using (var card = new Card("Quick poses"))
        {
            card.Custom((pos, w) =>
            {
                const int cols = 3;
                var sp = ImGui.GetStyle().ItemSpacing.X;
                var bw = (w - sp * (cols - 1)) / cols;
                var bh = ImGui.GetFrameHeight();
                for (var i = 0; i < Poses.Length; i++)
                {
                    ImGui.SetCursorScreenPos(pos + new Vector2(i % cols * (bw + sp), i / cols * (bh + sp)));
                    if (ImGui.Button($"{Poses[i].Label}##pose{i}", new Vector2(bw, bh))) Run(Poses[i].Command);
                }
                var rows = (Poses.Length + cols - 1) / cols;
                return rows * bh + (rows - 1) * sp;
            });
        }

        // Golden hours, in real time.
        using (var card = new Card("Light (Eorzea time)"))
        {
            card.Value("Now", EorzeaTime.Format(Plugin.Config.Use24HourClock));
            card.Value("Sunrise glow (5:00)", Until(5));
            card.Value("Midday (12:00)", Until(12));
            card.Value("Sunset glow (17:00)", Until(17));
            card.Value("Night (21:00)", Until(21));
        }

        // Plugins.
        using (var card = new Card("Posing tools"))
        {
            var any = false;
            foreach (var (name, cmd) in Tools)
            {
                if (!GameChat.HasPluginCommand(cmd)) continue;
                any = true;
                if (card.Link(name, cmd)) GameChat.PluginCommand(cmd);
            }
            if (!any) card.Value("No posing plugins found", string.Empty);
        }

        if (lastError != null) ImGui.TextColored(PhoneUi.Danger, lastError);
        ImGui.PushTextWrapPos();
        ImGui.TextColored(PhoneUi.TextDim, "Poses need the emote unlocked. Times show how long until that Eorzea hour, in real minutes.");
        ImGui.PopTextWrapPos();
    }

    /// <summary>Real time until the given Eorzea hour (one Eorzea hour = 175 real seconds).</summary>
    private static string Until(int bell)
    {
        var (h, m) = EorzeaTime.Now();
        var nowMin = h * 60 + m;
        var diff = bell * 60 - nowMin;
        if (diff <= 0) diff += 24 * 60;
        if (diff == 24 * 60 || diff <= 0) return "now";
        var real = TimeSpan.FromSeconds(diff * 175.0 / 60.0);
        return real.TotalMinutes >= 1 ? $"in {(int)real.TotalMinutes}m {real.Seconds:00}s" : $"in {real.Seconds}s";
    }
}
