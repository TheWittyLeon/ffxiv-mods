using System.Linq;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface;
using Dalamud.Interface.Utility.Raii;
using PocketPhone.Phone;

namespace PocketPhone.Apps;

/// <summary>Phone settings: size, wallpaper, clock, motion, notifications.</summary>
public sealed class SettingsApp : PhoneApp
{
    private string neverSaveInput = string.Empty;

    public SettingsApp(Plugin plugin) : base(plugin) { }

    public override string Id => "settings";
    public override string Name => "Settings";
    public override FontAwesomeIcon Icon => FontAwesomeIcon.Cog;
    public override Vector4 Accent => new(0.45f, 0.62f, 1f, 1f);

    private float pendingScale = -1;

    public override void Draw(AppRect rect)
    {
        var c = Plugin.Config;
        var changed = false;
        using var scroll = ImRaii.Child("##settings", new Vector2(-1, -1), false);

        using (var card = new Card("Display"))
        {
            // Apply the size when the slider is released, so the phone doesn't resize under the mouse.
            var scale = pendingScale >= 0 ? pendingScale : c.Scale;
            card.Slider("Size", ref scale, PhoneWindow.MinScale, PhoneWindow.MaxScale, "%.2fx");
            if (ImGui.IsItemActive()) pendingScale = scale;
            else if (pendingScale >= 0) { c.Scale = pendingScale; pendingScale = -1; changed = true; }

            var wp = c.Wallpaper;
            if (card.Swatches("Wallpaper", Wallpapers.All.Select(w => (w.Top, w.Glows[0])).ToList(), ref wp)) { c.Wallpaper = wp; changed = true; }
            var h24 = c.Use24HourClock;
            if (card.Toggle("24-hour clock", ref h24)) { c.Use24HourClock = h24; changed = true; }
            var rm = c.ReduceMotion;
            if (card.Toggle("Reduce motion", ref rm)) { c.ReduceMotion = rm; changed = true; }
            var gp = c.ShowInGPose;
            if (card.Toggle("Show in GPose", ref gp))
            {
                c.ShowInGPose = gp;
                Plugin.PluginInterface.UiBuilder.DisableGposeUiHide = gp;
                changed = true;
            }
        }

        using (var card = new Card("Home screen & position"))
        {
            if (card.Link("Edit home screen", "move, hide, dock"))
            {
                PhoneWindow.EditRequested = true;
                Plugin.CloseCurrentApp();
            }
            var locked = c.PositionLocked;
            if (card.Toggle("Lock position and size", ref locked)) { c.PositionLocked = locked; changed = true; }
            var ms = c.MiniScale;
            if (card.Slider("Mini phone size", ref ms, PhoneWindow.MinScale, PhoneWindow.MaxScale, "%.2fx")) { c.MiniScale = System.MathF.Round(ms / 0.05f) * 0.05f; changed = true; }
            if (c.HiddenWidgets.Count > 0 && card.Button($"Hidden widgets ({c.HiddenWidgets.Count})", "Show"))
            {
                c.HiddenWidgets.Clear();
                changed = true;
            }
            if (card.Button("Reset home layout", "Reset", PhoneUi.WithAlpha(PhoneUi.Danger, 0.5f))) Plugin.ResetHomeLayout();
        }

        using (var card = new Card("Power & launch"))
        {
            var sm = c.StartMinimized;
            if (card.Toggle("Start as mini phone", ref sm)) { c.StartMinimized = sm; changed = true; }
            var bar = c.ShowInServerBar;
            if (card.Toggle("Button in server info bar", ref bar)) { c.ShowInServerBar = bar; changed = true; }
            if (c.ShowInServerBar)
            {
                var bt = c.ServerBarShowsTime;
                if (card.Toggle("Show time in that button", ref bt)) { c.ServerBarShowsTime = bt; changed = true; }
            }
        }

        using (var card = new Card("Notifications"))
        {
            var chat = c.ChatWhenPhoneClosed;
            if (card.Toggle("Chat when phone closed", ref chat)) { c.ChatWhenPhoneClosed = chat; changed = true; }
            if (card.Button("Test banner", "Send"))
                Plugin.Notifications.Push(this, "Hello!", "This is what a notification looks like.");
        }

        using (var card = new Card("Looks"))
        {
            var always = c.LooksAlwaysWin;
            using (Dalamud.Interface.Utility.Raii.ImRaii.Disabled(always))
            {
                var boost = c.LooksPriorityBoost;
                if (card.Stepper("Mod priority boost", ref boost, 0, 1000, 5, v => $"+{v}")) { c.LooksPriorityBoost = boost; changed = true; }
            }
            if (card.Toggle("Look mods always win", ref always)) { c.LooksAlwaysWin = always; changed = true; }
            foreach (var m in c.LooksNeverSave.ToList())
                if (card.Button($"Never in looks: {m}##ns{m}", "Remove", PhoneUi.WithAlpha(PhoneUi.Danger, 0.45f))) { c.LooksNeverSave.Remove(m); changed = true; }
            card.Custom((pos, w) =>
            {
                ImGui.SetNextItemWidth(w - 70 * PhoneUi.Scale);
                ImGui.InputTextWithHint("##nsadd", "Mod folder name to never save", ref neverSaveInput, 200);
                ImGui.SameLine();
                if (ImGui.Button("Add##nsadd", new System.Numerics.Vector2(62 * PhoneUi.Scale, 0)) && neverSaveInput.Trim().Length > 0
                    && !c.LooksNeverSave.Contains(neverSaveInput.Trim(), System.StringComparer.OrdinalIgnoreCase))
                {
                    c.LooksNeverSave.Add(neverSaveInput.Trim());
                    neverSaveInput = string.Empty;
                    changed = true;
                }
                return ImGui.GetFrameHeight();
            });
        }

        DrawShortcuts(ref changed);

        using (var card = new Card("Phone"))
        {
            if (card.Link("Move to screen centre")) PhoneWindow.RecenterRequested = true;
            card.Value("Version", typeof(Plugin).Assembly.GetName().Version?.ToString(3) ?? "?");
            card.Value("Apps", Plugin.Apps.All.Count.ToString());
        }

        ImGui.PushTextWrapPos();
        ImGui.TextColored(PhoneUi.TextDim, "Right side button: click to shrink to the mini phone, hold to power off. Left switch: lock its place and size. Drag the frame to move, the bottom-right corner to resize; hold an app to arrange the home screen. Esc goes back, then closes. /pphone <app> opens an app.");
        ImGui.PopTextWrapPos();

        if (changed) c.Save();
    }

    private static readonly FontAwesomeIcon[] ShortcutIcons =
    {
        FontAwesomeIcon.Bolt, FontAwesomeIcon.Star, FontAwesomeIcon.Heart, FontAwesomeIcon.Home,
        FontAwesomeIcon.Music, FontAwesomeIcon.Camera, FontAwesomeIcon.Map, FontAwesomeIcon.Terminal,
    };

    private static readonly Vector4[] ShortcutColours =
    {
        new(0.45f, 0.62f, 1f, 1f), new(0.95f, 0.45f, 0.55f, 1f), new(0.40f, 0.80f, 0.55f, 1f),
        new(0.98f, 0.72f, 0.30f, 1f), new(0.70f, 0.50f, 0.95f, 1f), new(0.40f, 0.80f, 0.85f, 1f),
    };

    private string newName = string.Empty;
    private string newCommand = string.Empty;
    private int newIcon;
    private int newColour;

    private void DrawShortcuts(ref bool changed)
    {
        var c = Plugin.Config;
        var s = PhoneUi.Scale;
        using var card = new Card("Shortcut tiles");
        Shortcut? remove = null;
        foreach (var sc in c.Shortcuts)
        {
            if (card.Button($"{sc.Name}  {sc.Command}##sc{sc.Id}", "Remove", PhoneUi.WithAlpha(PhoneUi.Danger, 0.5f))) remove = sc;
        }
        if (remove != null) { c.Shortcuts.Remove(remove); changed = true; }

        var localChanged = false;
        card.Custom((pos, w) =>
        {
            var y0 = ImGui.GetCursorPosY();
            ImGui.SetNextItemWidth(w);
            ImGui.InputTextWithHint("##scname", "Tile name, e.g. Dance", ref newName, 16);
            ImGui.SetCursorScreenPos(new Vector2(pos.X, ImGui.GetCursorScreenPos().Y));
            ImGui.SetNextItemWidth(w);
            ImGui.InputTextWithHint("##sccmd", "/command, e.g. /dance or /xllog", ref newCommand, 200);
            var b = ImGui.GetFrameHeight();
            for (var i = 0; i < ShortcutIcons.Length; i++)
            {
                ImGui.SetCursorScreenPos(new Vector2(pos.X + i * (b + 4 * s), ImGui.GetCursorScreenPos().Y));
                using (Dalamud.Interface.Utility.Raii.ImRaii.PushColor(ImGuiCol.Button, i == newIcon ? PhoneUi.WithAlpha(ShortcutColours[newColour], 0.8f) : new Vector4(1, 1, 1, 0.08f)))
                    if (PhoneUi.IconButton(ShortcutIcons[i], $"scicon{i}", new Vector2(b))) newIcon = i;
                if (i < ShortcutIcons.Length - 1) ImGui.SameLine();
            }
            var d = b * 0.8f;
            var rowY = ImGui.GetCursorScreenPos().Y + 2 * s;
            var dl = ImGui.GetWindowDrawList();
            for (var i = 0; i < ShortcutColours.Length; i++)
            {
                var cMin = new Vector2(pos.X + i * (d + 8 * s), rowY);
                ImGui.SetCursorScreenPos(cMin);
                if (ImGui.InvisibleButton($"##sccol{i}", new Vector2(d))) newColour = i;
                dl.AddCircleFilled(cMin + new Vector2(d / 2), d / 2, PhoneUi.U32(ShortcutColours[i]));
                if (i == newColour) dl.AddCircle(cMin + new Vector2(d / 2), d / 2 + 3 * s, PhoneUi.U32(Vector4.One), 24, 2 * s);
            }
            ImGui.SetCursorScreenPos(new Vector2(pos.X, rowY + d + 8 * s));
            var ok = newName.Trim().Length > 0 && newCommand.Trim().StartsWith('/');
            using (Dalamud.Interface.Utility.Raii.ImRaii.Disabled(!ok))
            {
                if (ImGui.Button("Add tile to home screen", new Vector2(w, 0)))
                {
                    c.Shortcuts.Add(new Shortcut
                    {
                        Name = newName.Trim(),
                        Command = newCommand.Trim(),
                        Icon = ShortcutIcons[newIcon].ToString(),
                        Accent = ShortcutColours[newColour],
                    });
                    newName = string.Empty;
                    newCommand = string.Empty;
                    localChanged = true;
                }
            }
            return ImGui.GetCursorPosY() - y0;
        });
        changed |= localChanged;
    }
}
