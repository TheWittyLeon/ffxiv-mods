using System;
using System.Linq;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Game.ClientState.Conditions;
using Dalamud.Interface;
using Dalamud.Interface.Utility.Raii;
using PocketPhone.Phone;

namespace PocketPhone.Apps;

/// <summary>
/// The phone's own camera app: zoom and field-of-view range, wider up/down angles, height, presets
/// (one tap, or automatic per Look / in duties), plus no collision, free cam and spectate.
/// All camera work is in <see cref="CameraControl"/>.
/// </summary>
public sealed class CameraApp : PhoneApp, IDisposable
{
    public CameraApp(Plugin plugin) : base(plugin) { }

    public override string Id => "camera";
    public override string Name => "Camera";
    public override FontAwesomeIcon Icon => FontAwesomeIcon.Video;
    public override Vector4 Accent => new(0.95f, 0.55f, 0.25f, 1f);

    public static CameraControl Engine { get; } = new();

    private static float Deg(float rad) => rad * 180f / MathF.PI;
    private static float Rad(float deg) => deg * MathF.PI / 180f;

    private int screen; // 0 main, 1 edit preset
    private CameraPreset? editing;
    private bool editIsNew;
    private bool? wasInDuty;
    private DateTime nextTick = DateTime.MinValue;
    private bool cammyLoaded;

    public override string? Badge => Engine.FreeCam ? "free" : Engine.Spectate ? "spec" : null;

    // ---- presets ---------------------------------------------------------------------------------------

    private static Plugin P => PocketPhone.Plugin.Instance;

    public static void ApplyPreset(CameraPreset p, bool banner = true)
    {
        var e = Engine;
        e.SetLimits(p.MinDistance, p.MaxDistance, null, null, p.WideAngles);
        e.SetDistance(p.Distance);
        e.SetFov(Rad(p.FovDegrees));
        e.SetNoCollision(p.NoCollision);
        e.HeightOffset = p.Height != 0 && e.HeightAvailable ? p.Height : 0;
        P.Config.CameraActivePreset = p.Id;
        P.Config.Save();
        if (banner) P.Notifications.Push(null, "Camera", $"Preset: {p.Name}");
    }

    public static void ApplyPresetById(Guid? id, bool banner = true)
    {
        if (id is not { } g) return;
        var p = P.Config.CameraPresets.FirstOrDefault(x => x.Id == g);
        if (p != null) ApplyPreset(p, banner);
    }

    private static CameraPreset FromNow(string name)
    {
        var p = new CameraPreset { Name = name };
        unsafe
        {
            var c = CameraControl.Active;
            if (c != null)
            {
                p.Distance = c->Distance;
                p.MinDistance = c->MinDistance;
                p.MaxDistance = c->MaxDistance;
                p.FovDegrees = Deg(c->FoV);
                p.WideAngles = c->DirVMax > 1.4f;
            }
        }
        p.NoCollision = Engine.NoCollision;
        p.Height = Engine.HeightOffset;
        return p;
    }

    public override void Update()
    {
        Engine.FrameUpdate((float)Plugin.Framework.UpdateDelta.TotalSeconds);
        if (DateTime.Now < nextTick) return;
        nextTick = DateTime.Now.AddSeconds(1);
        cammyLoaded = Plugin.PluginInterface.InstalledPlugins.Any(p => p.IsLoaded && p.InternalName == "Cammy");
        if (!Plugin.ClientState.IsLoggedIn) { wasInDuty = null; return; }

        // Automatic switch when you enter or leave a duty.
        var inDuty = Plugin.Condition[ConditionFlag.BoundByDuty];
        if (wasInDuty != inDuty && wasInDuty != null)
        {
            var id = inDuty ? Plugin.Config.CameraDutyPreset : Plugin.Config.CameraOutsidePreset;
            if (id != null) ApplyPresetById(id);
            if (inDuty && Engine.FreeCam) Engine.SetFreeCam(false);
        }
        wasInDuty = inDuty;
    }

    public override void OnClosed() => screen = 0;

    public void Dispose() => Engine.Dispose();

    public override void OnUninstalled()
    {
        Engine.Dispose(); // puts the normal camera back and removes the hooks; they come back if reinstalled
        Plugin.Config.CameraActivePreset = null;
    }

    // ---- drawing ---------------------------------------------------------------------------------------

    public override void Draw(AppRect rect)
    {
        var s = PhoneUi.Scale;
        using var scroll = ImRaii.Child("##camera", new Vector2(-1, -1), false);
        if (screen == 1 && editing != null) { DrawEdit(editing, s); return; }

        if (cammyLoaded)
        {
            ImGui.PushTextWrapPos();
            ImGui.TextColored(new Vector4(1f, 0.7f, 0.35f, 1), "Cammy is also on. Two camera plugins fight each other; turn Cammy off in /xlplugins to use this app.");
            ImGui.PopTextWrapPos();
        }
        if (!Plugin.ClientState.IsLoggedIn) { ImGui.TextColored(PhoneUi.TextDim, "Log in to use the camera."); return; }

        DrawPresets(s);
        unsafe { DrawLive(s); }
        DrawSpecial(s);
        DrawAuto();

        using (var c = new Card())
            if (c.Button("Put everything back to the game's normal camera", "Reset", PhoneUi.WithAlpha(PhoneUi.Danger, 0.55f)))
            {
                Engine.RestoreDefaults();
                Plugin.Config.CameraActivePreset = null;
                Plugin.Config.Save();
            }
        if (Engine.LastError != null)
        {
            ImGui.PushTextWrapPos();
            ImGui.TextColored(PhoneUi.TextDim, Engine.LastError);
            ImGui.PopTextWrapPos();
        }
    }

    private void DrawPresets(float s)
    {
        var list = Plugin.Config.CameraPresets;
        using var card = new Card("Presets");
        card.Custom((pos, w) =>
        {
            var cols = 3;
            var gap = 6 * s;
            var bw = (w - gap * (cols - 1)) / cols;
            var bh = ImGui.GetFrameHeight() * 1.5f;
            var dl = ImGui.GetWindowDrawList();
            var n = list.Count + 1;
            for (var i = 0; i < n; i++)
            {
                var p = new Vector2(pos.X + i % cols * (bw + gap), pos.Y + i / cols * (bh + gap));
                var isAdd = i == list.Count;
                var active = !isAdd && Plugin.Config.CameraActivePreset == list[i].Id;
                dl.AddRectFilled(p, p + new Vector2(bw, bh), PhoneUi.U32(active ? PhoneUi.WithAlpha(Accent, 0.55f) : new Vector4(1, 1, 1, 0.08f)), 10 * s);
                var label = isAdd ? "+ Save now" : list[i].Name;
                var ts = ImGui.CalcTextSize(PhoneUi.Ellipsize(label, bw - 8 * s));
                dl.AddText(p + new Vector2((bw - ts.X) / 2, (bh - ts.Y) / 2), PhoneUi.U32(Vector4.One), PhoneUi.Ellipsize(label, bw - 8 * s));
                ImGui.SetCursorScreenPos(p);
                if (ImGui.InvisibleButton($"##campre{i}", new Vector2(bw, bh)))
                {
                    if (isAdd) { editing = FromNow($"Preset {list.Count + 1}"); editIsNew = true; screen = 1; }
                    else ApplyPreset(list[i]);
                }
                if (!isAdd && ImGui.IsItemClicked(ImGuiMouseButton.Right)) { editing = list[i]; editIsNew = false; screen = 1; }
                if (!isAdd && ImGui.IsItemHovered()) ImGui.SetTooltip("Tap to use · right-click to edit");
            }
            var rows = (n + cols - 1) / cols;
            return rows * bh + (rows - 1) * gap;
        });
    }

    private unsafe void DrawLive(float s)
    {
        var c = CameraControl.Active;
        if (c == null) return;
        using var card = new Card("Right now");
        var maxD = c->MaxDistance;
        if (card.Slider("Zoom out up to", ref maxD, 5f, 100f, "%.0f")) Engine.SetLimits(null, maxD, null, null, null);
        var minD = c->MinDistance;
        if (card.Slider("Zoom in down to", ref minD, 0f, 5f, "%.1f")) Engine.SetLimits(minD, null, null, null, null);
        var dist = c->Distance;
        if (card.Slider("Distance", ref dist, c->MinDistance, c->MaxDistance, "%.1f")) Engine.SetDistance(dist);
        var fov = Deg(c->FoV);
        if (card.Slider("Field of view", ref fov, 10f, 120f, "%.0f°")) Engine.SetFov(Rad(fov));
        var wide = c->DirVMax > 1.4f;
        if (card.Toggle("Look further up and down", ref wide)) Engine.SetLimits(null, null, null, null, wide);
        var h = Engine.HeightOffset;
        using (ImRaii.Disabled(Engine.UpdateHookBroken))
            if (card.Slider("Camera height", ref h, -2f, 3f, "%.1f") && Engine.HeightAvailable) Engine.HeightOffset = h;
    }

    private void DrawSpecial(float s)
    {
        using var card = new Card("Special");
        var nc = Engine.NoCollision;
        using (ImRaii.Disabled(Engine.UpdateHookBroken))
            if (card.Toggle("No collision (see through walls)", ref nc)) Engine.SetNoCollision(nc);

        var fc = Engine.FreeCam;
        var inDuty = Plugin.Condition[ConditionFlag.BoundByDuty];
        using (ImRaii.Disabled(Engine.UpdateHookBroken || (inDuty && !fc)))
            if (card.Toggle("Free camera", ref fc)) Engine.SetFreeCam(fc);
        if (Engine.FreeCam)
        {
            var sp = Engine.FreeCamSpeed;
            if (card.Slider("Free cam speed", ref sp, 1f, 40f, "%.0f")) Engine.FreeCamSpeed = sp;
        }

        var target = Plugin.TargetManager.Target;
        var spec = Engine.Spectate;
        using (ImRaii.Disabled(Engine.TargetHookBroken || (!spec && target == null)))
            if (card.Toggle(spec ? "Spectating your target" : target != null ? $"Spectate {target.Name.TextValue}" : "Spectate (target someone)", ref spec))
                Engine.SetSpectate(spec, target?.GameObjectId ?? 0);

        ImGui.PushTextWrapPos();
        ImGui.TextColored(PhoneUi.TextDim, Engine.FreeCam
            ? "Free cam: W/A/S/D to fly, Space or E up, Q down, Shift for speed. Your character stays put. Turn off in duties."
            : "No collision, free cam and spectate hook the game's camera. If a patch breaks one, it turns itself off with a banner.");
        ImGui.PopTextWrapPos();
    }

    private void DrawAuto()
    {
        var list = Plugin.Config.CameraPresets;
        if (list.Count == 0) return;
        using var card = new Card("Switch automatically");
        PresetCombo("In duties", Plugin.Config.CameraDutyPreset, v => Plugin.Config.CameraDutyPreset = v);
        PresetCombo("Outside duties", Plugin.Config.CameraOutsidePreset, v => Plugin.Config.CameraOutsidePreset = v);
        ImGui.TextColored(PhoneUi.TextDim, "Looks can pick a preset too (in the Looks app).");
    }

    public static void PresetCombo(string label, Guid? current, Action<Guid?> set)
    {
        var list = P.Config.CameraPresets;
        var name = list.FirstOrDefault(p => p.Id == current)?.Name ?? "Don't change";
        ImGui.TextUnformatted(label);
        ImGui.SetNextItemWidth(-1);
        if (ImGui.BeginCombo("##cp" + label, name))
        {
            if (ImGui.Selectable("Don't change", current == null)) { set(null); P.Config.Save(); }
            foreach (var p in list)
                if (ImGui.Selectable(p.Name + "##" + p.Id, p.Id == current)) { set(p.Id); P.Config.Save(); }
            ImGui.EndCombo();
        }
    }

    private void DrawEdit(CameraPreset p, float s)
    {
        if (PhoneUi.IconButton(FontAwesomeIcon.ChevronLeft, "camback")) { screen = 0; return; }
        ImGui.SameLine();
        ImGui.TextUnformatted(editIsNew ? "New preset" : "Edit preset");
        var name = p.Name;
        ImGui.SetNextItemWidth(-1);
        if (ImGui.InputTextWithHint("##cpname", "Name (e.g. Close RP, Wide combat)", ref name, 30)) p.Name = name;
        using (var c = new Card())
        {
            var v = p.MaxDistance; if (c.Slider("Zoom out up to", ref v, 5f, 100f, "%.0f")) p.MaxDistance = v;
            v = p.MinDistance; if (c.Slider("Zoom in down to", ref v, 0f, 5f, "%.1f")) p.MinDistance = v;
            v = p.Distance; if (c.Slider("Start distance", ref v, p.MinDistance, p.MaxDistance, "%.1f")) p.Distance = v;
            v = p.FovDegrees; if (c.Slider("Field of view", ref v, 10f, 120f, "%.0f°")) p.FovDegrees = v;
            v = p.Height; if (c.Slider("Camera height", ref v, -2f, 3f, "%.1f")) p.Height = v;
            var b = p.WideAngles; if (c.Toggle("Look further up and down", ref b)) p.WideAngles = b;
            b = p.NoCollision; if (c.Toggle("No collision", ref b)) p.NoCollision = b;
        }
        var w2 = (ImGui.GetContentRegionAvail().X - 6 * s) / 2;
        if (!editIsNew)
        {
            using (ImRaii.PushColor(ImGuiCol.Button, PhoneUi.WithAlpha(PhoneUi.Danger, 0.5f)))
                if (ImGui.Button("Delete", new Vector2(w2, 0)))
                {
                    Plugin.Config.CameraPresets.Remove(p);
                    if (Plugin.Config.CameraActivePreset == p.Id) Plugin.Config.CameraActivePreset = null;
                    Plugin.Config.Save();
                    screen = 0;
                    return;
                }
        }
        else if (ImGui.Button("Cancel", new Vector2(w2, 0))) { screen = 0; return; }
        ImGui.SameLine(0, 6 * s);
        using (ImRaii.PushColor(ImGuiCol.Button, PhoneUi.WithAlpha(Accent, 0.6f)))
            if (ImGui.Button("Save", new Vector2(w2, 0)))
            {
                if (p.Name.Trim().Length == 0) p.Name = "Preset";
                if (editIsNew) Plugin.Config.CameraPresets.Add(p);
                Plugin.Config.Save();
                ApplyPreset(p, false);
                screen = 0;
            }
    }
}
