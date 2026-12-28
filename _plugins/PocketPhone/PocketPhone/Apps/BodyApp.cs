using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Numerics;
using System.Text;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface;
using Dalamud.Interface.Utility.Raii;
using Newtonsoft.Json.Linq;
using PocketPhone.Phone;

namespace PocketPhone.Apps;

/// <summary>
/// Customize+ on the phone: profiles (on/off, who for, priority, quick switch) through C+'s own IPC, and
/// quick-adjust sliders that preview on you with a temporary profile that is always taken off again.
/// Saving keeps the body on the phone (for Looks) and copies it in C+'s template import format.
/// </summary>
public sealed class BodyApp : PhoneApp, IDisposable
{
    private readonly Dalamud.Plugin.Ipc.ICallGateSubscriber<ushort, Guid, object?> onUpdate;

    public BodyApp(Plugin plugin) : base(plugin)
    {
        // Customize+ tells every plugin when a profile changes on a character, including changes made in its
        // own window. The phone follows along: the list refreshes and you get redrawn, so nothing stays stuck.
        onUpdate = Plugin.PluginInterface.GetIpcSubscriber<ushort, Guid, object?>("CustomizePlus.Profile.OnUpdate");
        Listen(true);
    }

    private bool listening;

    private void Listen(bool on)
    {
        if (on == listening) return;
        try
        {
            if (on) onUpdate.Subscribe(OnCPlusUpdate); else onUpdate.Unsubscribe(OnCPlusUpdate);
            listening = on;
        }
        catch (Exception e) { Plugin.Log.Debug(e, "Body: could not (un)listen to Customize+ changes"); }
    }

    private DateTime lastAutoRedraw = DateTime.MinValue;

    private void OnCPlusUpdate(ushort objectIndex, Guid profile)
    {
        if (objectIndex != 0) return;
        nextPoll = DateTime.MinValue;
        tplNextRead = DateTime.MinValue;
        // Not while sliding (the preview changes all the time), and at most every few seconds: a redraw can make
        // Customize+ report the profile again, and that must not turn into a loop.
        if (previewing || adjusting || DateTime.Now - lastAutoRedraw < TimeSpan.FromSeconds(4)) return;
        lastAutoRedraw = DateTime.Now;
        PocketPhone.Phone.CPlusTemp.RedrawSoon();
    }

    public override string Id => "body";
    public override string Name => "Body";
    public override FontAwesomeIcon Icon => FontAwesomeIcon.Child;
    public override Vector4 Accent => new(0.75f, 0.52f, 0.99f, 1f);

    private sealed record Profile(Guid Id, string Name, string For, int Priority, bool Enabled, bool ForMe);

    private sealed record Group(string Name, string[] Bones, bool HeightOnly = false);

    private static readonly Group[] Groups =
    {
        new("Overall size", new[] { "n_root" }),
        new("Height", new[] { "n_root" }, true),
        new("Head", new[] { "j_kao" }),
        new("Neck", new[] { "j_kubi" }),
        new("Shoulders", new[] { "j_sako_l", "j_sako_r" }),
        new("Arms", new[] { "j_ude_a_l", "j_ude_a_r" }),
        new("Chest", new[] { "j_mune_l", "j_mune_r" }),
        new("Waist", new[] { "j_kosi" }),
        new("Legs", new[] { "j_asi_a_l", "j_asi_a_r" }),
    };

    private List<Profile> profiles = new();
    private Guid? active;
    private Guid? selected;
    private DateTime nextPoll = DateTime.MinValue;
    private string message = string.Empty;
    private bool loaded;
    private DateTime loadedChecked = DateTime.MinValue;

    // Quick adjust
    private bool adjusting;
    private JObject? baseBody;
    private string baseName = string.Empty;
    private readonly float[] mult = Enumerable.Repeat(100f, Groups.Length).ToArray();
    private bool previewDirty;
    private DateTime nextPreview = DateTime.MinValue;
    private bool previewing;
    private string saveName = string.Empty;

    private bool Loaded
    {
        get
        {
            if (DateTime.Now - loadedChecked > TimeSpan.FromSeconds(3))
            {
                loadedChecked = DateTime.Now;
                loaded = Plugin.PluginInterface.InstalledPlugins.Any(p => p.IsLoaded && p.InternalName == "CustomizePlus");
            }
            return loaded;
        }
    }

    // ---- Customize+ IPC ----

    private void Refresh()
    {
        try
        {
            var list = Plugin.PluginInterface
                .GetIpcSubscriber<IList<(Guid, string, string, List<(string, ushort, byte, ushort)>, int, bool)>>("CustomizePlus.Profile.GetList")
                .InvokeFunc();
            var me = Plugin.ObjectTable.LocalPlayer?.Name.TextValue ?? string.Empty;
            profiles = list.Select(p =>
            {
                var chars = p.Item4 ?? new();
                var forMe = chars.Count == 0 || chars.Any(c => c.Item1 == me);
                var who = chars.Count == 0 ? "Everyone" : string.Join(", ", chars.Select(c => c.Item1 == me ? "You" : c.Item1));
                return new Profile(p.Item1, p.Item2, who, p.Item5, p.Item6, forMe);
            }).OrderByDescending(p => p.ForMe).ThenBy(p => p.Name).ToList();
        }
        catch (Exception e)
        {
            profiles = new();
            message = "Customize+ didn't answer the profile list.";
            Plugin.Log.Debug(e, "Body: GetList failed");
        }
        try
        {
            active = Plugin.PluginInterface.GetIpcSubscriber<ushort, (int, Guid?)>("CustomizePlus.Profile.GetActiveProfileIdOnCharacter").InvokeFunc(0).Item2;
        }
        catch { active = null; }
    }

    private int Toggle(Guid id, bool on) => PocketPhone.Phone.CPlusTemp.Toggle(id, on);

    /// <summary>
    /// Back to the game's own body: every Customize+ profile on you off (remembered, so "Restore" turns them back
    /// on), any temporary body removed, then a redraw. Customize+'s own files are only changed through its IPC.
    /// </summary>
    private void Vanilla()
    {
        ReleaseTemplates();
        LookParts.ForgetProfileSwitches?.Invoke(); // a worn look must not switch these back later
        var on = profiles.Where(p => p.ForMe && p.Enabled).Select(p => p.Id).ToList();
        foreach (var id in on) Toggle(id, false);
        if (on.Count > 0) { Plugin.Config.VanillaRestore = on; Plugin.Config.Save(); }
        PocketPhone.Phone.CPlusTemp.Clear();
        PocketPhone.Phone.CPlusTemp.RedrawSoon();
        message = on.Count > 0 ? $"Vanilla body: {on.Count} profile{(on.Count == 1 ? "" : "s")} off. \"Restore\" turns them back on." : "Vanilla body: nothing from Customize+ is on you.";
        nextPoll = DateTime.MinValue;
    }

    private void RestoreFromVanilla()
    {
        foreach (var id in Plugin.Config.VanillaRestore) Toggle(id, true);
        message = "Your profiles are back on.";
        Plugin.Config.VanillaRestore = new();
        Plugin.Config.Save();
        nextPoll = DateTime.MinValue;
    }

    private void SetPriority(Guid id, int priority)
    {
        try { Plugin.PluginInterface.GetIpcSubscriber<Guid, int, int>("CustomizePlus.Profile.SetPriorityByUniqueId").InvokeFunc(id, priority); }
        catch { message = "Customize+ didn't take the priority."; }
    }

    private void SwitchTo(Profile p)
    {
        ReleaseTemplates();
        foreach (var other in profiles.Where(o => o.ForMe && o.Enabled && o.Id != p.Id)) Toggle(other.Id, false);
        message = Toggle(p.Id, true) == 0 ? $"Switched to {p.Name}." : "Customize+ didn't switch.";
        nextPoll = DateTime.MinValue;
    }

    private void AllOff()
    {
        foreach (var other in profiles.Where(o => o.ForMe && o.Enabled)) Toggle(other.Id, false);
        message = "Your profiles are off.";
        nextPoll = DateTime.MinValue;
    }

    private static JObject? ProfileJson(Guid id)
    {
        try
        {
            var json = Plugin.PluginInterface.GetIpcSubscriber<Guid, (int, string?)>("CustomizePlus.Profile.GetByUniqueId").InvokeFunc(id).Item2;
            return json == null ? null : JObject.Parse(json);
        }
        catch { return null; }
    }

    private void StopPreview()
    {
        if (!previewing) return;
        PocketPhone.Phone.CPlusTemp.Clear();
        previewing = false;
    }

    // ---- adjust ----

    private void StartAdjust()
    {
        baseBody = active is { } id ? ProfileJson(id) : null;
        baseName = active is { } a ? profiles.FirstOrDefault(p => p.Id == a)?.Name ?? "Current profile" : "Your normal body";
        baseBody ??= new JObject { ["Bones"] = new JObject() };
        for (var i = 0; i < mult.Length; i++) mult[i] = 100f;
        saveName = baseName == "Your normal body" ? "My body" : baseName + " (phone)";
        adjusting = true;
    }

    private void EndAdjust()
    {
        StopPreview();
        adjusting = false;
        previewDirty = false;
        baseBody = null;
        PocketPhone.Phone.CPlusTemp.RedrawSoon();
    }

    // ---- templates ----
    // The switches flip the real template checkboxes inside your active Customize+ profile, through its IPC,
    // so the phone and Customize+ always agree and nothing is laid on top of your profile.

    private sealed record Template(Guid Id, string Name, bool Enabled);

    private List<Template> profileTemplates = new();
    private Guid? templatesOf;
    private DateTime tplNextRead = DateTime.MinValue;

    private void ReadProfileTemplates()
    {
        tplNextRead = DateTime.Now.AddSeconds(3);
        templatesOf = active is { } a && profiles.Any(p => p.Id == a) ? a : null;
        profileTemplates = new();
        if (templatesOf is not { } id) return;
        try
        {
            var (code, list) = Plugin.PluginInterface
                .GetIpcSubscriber<Guid, (int, List<(Guid, string, List<(string, Vector3, Vector3, Vector3, bool, bool, bool, (Vector3, bool))>, bool)>?)>("CustomizePlus.Profile.GetTemplates")
                .InvokeFunc(id);
            if (code == 0 && list != null)
                profileTemplates = list.Select(t => new Template(t.Item1, t.Item2, t.Item4)).ToList();
        }
        catch (Exception e) { Plugin.Log.Debug(e, "Body: GetTemplates failed"); }
    }

    private void SetTemplate(Guid profile, Template t, bool on)
    {
        try
        {
            var code = Plugin.PluginInterface.GetIpcSubscriber<Guid, Guid, int>($"CustomizePlus.Profile.{(on ? "Enable" : "Disable")}TemplateByUniqueId")
                .InvokeFunc(profile, t.Id);
            Plugin.Log.Information($"Body: template \"{t.Name}\" {(on ? "on" : "off")} (code {code})");
            if (code != 0) message = $"Customize+ didn't switch \"{t.Name}\" (code {code}).";
            PocketPhone.Phone.CPlusTemp.RedrawSoon();
        }
        catch { message = "Customize+ didn't answer."; }
        tplNextRead = DateTime.MinValue;
    }

    private void ReleaseTemplates()
    {
        previewing = true; // make StopPreview remove whatever temporary body is on
        StopPreview();
    }

    private static Vector3 V(JToken? t, Vector3 dflt) => t is JObject o
        ? new Vector3(o.Value<float?>("X") ?? dflt.X, o.Value<float?>("Y") ?? dflt.Y, o.Value<float?>("Z") ?? dflt.Z) : dflt;

    private JObject Build()
    {
        var body = (JObject)baseBody!.DeepClone();
        if (body["Bones"] is not JObject bones) body["Bones"] = bones = new JObject();
        var touched = new Dictionary<string, Vector3>();
        for (var i = 0; i < Groups.Length; i++)
        {
            if (Math.Abs(mult[i] - 100f) < 0.01f) continue;
            var m = mult[i] / 100f;
            foreach (var b in Groups[i].Bones)
            {
                var v = touched.TryGetValue(b, out var t) ? t : Vector3.One;
                v = Groups[i].HeightOnly ? v with { Y = v.Y * m } : v * m;
                touched[b] = v;
            }
        }
        foreach (var (name, m) in touched)
        {
            if (bones[name] is not JObject bone)
            {
                bone = new JObject
                {
                    ["Translation"] = Vec(Vector3.Zero),
                    ["Rotation"] = Vec(Vector3.Zero),
                    ["Scaling"] = Vec(Vector3.One),
                };
                bones[name] = bone;
            }
            var sc = bone["Scaling"] as JObject;
            var cur = sc == null ? Vector3.One : new Vector3(sc.Value<float?>("X") ?? 1, sc.Value<float?>("Y") ?? 1, sc.Value<float?>("Z") ?? 1);
            bone["Scaling"] = Vec(cur * m);
        }
        return body;
    }

    private static JObject Vec(Vector3 v) => new() { ["X"] = Math.Round(v.X, 4), ["Y"] = Math.Round(v.Y, 4), ["Z"] = Math.Round(v.Z, 4) };

    private void Preview()
    {
        try
        {
            PocketPhone.Phone.CPlusTemp.Set(Build().ToString(Newtonsoft.Json.Formatting.None));
            previewing = true;
        }
        catch { message = "Customize+ didn't take the preview."; }
    }

    private void SaveBody()
    {
        var body = Build();
        var name = saveName.Trim().Length > 0 ? saveName.Trim() : "My body";
        var existing = Plugin.Config.PhoneBodies.FirstOrDefault(b => b.Name == name);
        if (existing != null) { existing.Json = body.ToString(Newtonsoft.Json.Formatting.None); existing.Saved = DateTime.Now; }
        else Plugin.Config.PhoneBodies.Add(new PhoneBody { Name = name, Json = body.ToString(Newtonsoft.Json.Formatting.None) });
        Plugin.Config.Save();
        ImGui.SetClipboardText(TemplateCode(name, body));
        message = existing != null ? $"Updated \"{name}\"." : $"Saved \"{name}\".";
        message += " Pick it in Looks, or paste into Customize+: Templates, then Import from clipboard.";
        EndAdjust();
    }

    /// <summary>Customize+ template import text: base64 of gzip(version byte + template JSON).</summary>
    private static string TemplateCode(string name, JObject body)
    {
        var bones = new JObject();
        if (body["Bones"] is JObject src)
            foreach (var (code, token) in src)
            {
                if (token is not JObject b) continue;
                bones[code] = new JObject
                {
                    ["PropagateTranslation"] = false,
                    ["PropagateRotation"] = false,
                    ["PropagateScale"] = false,
                    ["ChildScalingIndependent"] = false,
                    ["Translation"] = b["Translation"] ?? Vec(Vector3.Zero),
                    ["Rotation"] = b["Rotation"] ?? Vec(Vector3.Zero),
                    ["Scaling"] = b["Scaling"] ?? Vec(Vector3.One),
                };
            }
        var now = DateTimeOffset.Now;
        var template = new JObject
        {
            ["Version"] = 7,
            ["UniqueId"] = Guid.NewGuid(),
            ["CreationDate"] = now,
            ["ModifiedDate"] = now,
            ["Name"] = name,
            ["Bones"] = bones,
            ["IsWriteProtected"] = false,
        };
        var json = Encoding.UTF8.GetBytes(template.ToString(Newtonsoft.Json.Formatting.None));
        using var ms = new MemoryStream();
        using (var gz = new GZipStream(ms, CompressionMode.Compress))
        {
            gz.WriteByte(7);
            gz.Write(json);
        }
        return Convert.ToBase64String(ms.ToArray());
    }

    // ---- lifecycle ----

    public override void OnOpened() { nextPoll = DateTime.MinValue; }

    public override void OnUninstalled() => Dispose();

    public void Dispose()
    {
        Listen(false);
        previewing = true;
        StopPreview();
    }

    public override void OnClosed()
    {
        if (adjusting) { EndAdjust(); message = "Adjusting cancelled: the preview is off."; }
    }

    public override void Update()
    {
        Listen(true); // again after a reinstall
        if (adjusting && !Plugin.PhoneOpen) EndAdjust();
        if (previewDirty && DateTime.Now >= nextPreview)
        {
            previewDirty = false;
            nextPreview = DateTime.Now.AddSeconds(0.15);
            Preview();
        }
    }

    public override void Draw(AppRect rect)
    {
        using var scroll = ImRaii.Child("##body", new Vector2(-1, -1), false);
        if (!Loaded)
        {
            ImGui.PushTextWrapPos();
            ImGui.TextColored(PhoneUi.TextDim, "This app needs Customize+. Install or turn it on in /xlplugins, and it lights up here.");
            ImGui.PopTextWrapPos();
            return;
        }
        if (DateTime.Now >= nextPoll) { nextPoll = DateTime.Now.AddSeconds(3); Refresh(); }
        if (adjusting) DrawAdjust(); else DrawProfiles();
        if (message.Length > 0)
        {
            ImGui.PushTextWrapPos();
            ImGui.TextColored(PhoneUi.TextDim, message);
            ImGui.PopTextWrapPos();
        }
    }

    private void DrawProfiles()
    {
        var s = PhoneUi.Scale;
        var on = active is { } a ? profiles.FirstOrDefault(p => p.Id == a) : null;
        using (var c = new Card("Now on you"))
        {
            c.Value(on?.Name ?? (active != null ? "A temporary body" : "Your normal body"), on != null ? $"priority {on.Priority}" : string.Empty, Accent);
            if (Plugin.Config.VanillaRestore.Count > 0)
            {
                if (c.Button("Turn my profiles back on", "Restore", PhoneUi.WithAlpha(Accent, 0.7f))) RestoreFromVanilla();
            }
            else if (c.Button("Back to vanilla body (all off)", "Vanilla", PhoneUi.WithAlpha(PhoneUi.Danger, 0.55f))) Vanilla();
            if (c.Button("Quick adjust (preview live)", "Adjust")) StartAdjust();
            if (on != null && c.Button("Turn this profile off", "Off", PhoneUi.WithAlpha(PhoneUi.Danger, 0.55f)))
            {
                Toggle(on.Id, false);
                nextPoll = DateTime.MinValue;
            }
        }

        var mine = profiles.Where(p => p.ForMe).ToList();
        if (mine.Count > 0)
        {
            ImGui.TextColored(PhoneUi.TextDim, "QUICK SWITCH");
            var avail = ImGui.GetContentRegionAvail().X;
            var x = 0f;
            foreach (var p in mine.Take(12))
            {
                var w = ImGui.CalcTextSize(p.Name).X + 20 * s;
                if (x > 0 && x + w > avail) x = 0; else if (x > 0) ImGui.SameLine(0, 6 * s);
                using (ImRaii.PushColor(ImGuiCol.Button, p.Id == active ? PhoneUi.WithAlpha(Accent, 0.75f) : new Vector4(1, 1, 1, 0.1f)))
                    if (ImGui.Button($"{p.Name}##qs{p.Id}", new Vector2(w, 0))) SwitchTo(p);
                x += w + 6 * s;
            }
            if (x > 0) ImGui.SameLine(0, 6 * s);
            using (ImRaii.PushColor(ImGuiCol.Button, new Vector4(1, 1, 1, 0.1f)))
                if (ImGui.Button("None##qsnone")) AllOff();
        }

        using (var list = new Card("All profiles"))
        {
            foreach (var p in profiles)
            {
                list.Custom((pos, w) =>
                {
                    var b = ImGui.GetFrameHeight();
                    var h = b * 1.6f;
                    var dl = ImGui.GetWindowDrawList();
                    var line = ImGui.GetTextLineHeight();
                    var tw = b * 1.8f;
                    ImGui.SetCursorScreenPos(pos);
                    if (ImGui.InvisibleButton($"##pr{p.Id}", new Vector2(w - tw - 8 * s, h))) selected = selected == p.Id ? null : p.Id;
                    dl.AddText(new Vector2(pos.X, pos.Y + h / 2 - line), PhoneUi.U32(Vector4.One), PhoneUi.Ellipsize(p.Name, w - tw - 12 * s));
                    dl.AddText(new Vector2(pos.X, pos.Y + h / 2 + 1 * s), PhoneUi.U32(PhoneUi.TextDim),
                        PhoneUi.Ellipsize($"{p.For} · priority {p.Priority}", w - tw - 12 * s));
                    ImGui.SetCursorScreenPos(new Vector2(pos.X + w - tw, pos.Y + (h - b) / 2));
                    var v = p.Enabled;
                    if (PhoneUi.ToggleSwitch($"pt{p.Id}", ref v, Accent)) { Toggle(p.Id, v); nextPoll = DateTime.MinValue; }
                    return h;
                });
                if (selected == p.Id)
                {
                    var pr = p.Priority;
                    if (list.Stepper($"Priority##{p.Id}", ref pr, -100, 100)) { SetPriority(p.Id, pr); nextPoll = DateTime.MinValue; }
                }
            }
            if (profiles.Count == 0) list.Value("No profiles found", string.Empty);
            if (list.Link("Open in Customize+", null, null, FontAwesomeIcon.ExternalLinkAlt)) GameChat.PluginCommand("/customize");
        }

        if (DateTime.Now >= tplNextRead || templatesOf != (active is { } ac && profiles.Any(p => p.Id == ac) ? ac : null)) ReadProfileTemplates();
        if (templatesOf is { } tp && profileTemplates.Count > 0)
            using (var c = new Card($"Templates in {profiles.FirstOrDefault(p => p.Id == tp)?.Name ?? "this profile"}"))
            {
                foreach (var t in profileTemplates)
                {
                    var v = t.Enabled;
                    if (c.Toggle($"{t.Name}##tpl{t.Id}", ref v)) SetTemplate(tp, t, v);
                }
                c.Value("Same switches as in Customize+", "add templates there", Accent);
            }

        if (Plugin.Config.PhoneBodies.Count > 0)
            using (var c = new Card("Bodies saved on the phone"))
            {
                foreach (var body in Plugin.Config.PhoneBodies.ToList())
                {
                    if (c.Button(body.Name, "Copy"))
                    {
                        ImGui.SetClipboardText(TemplateCode(body.Name, JObject.Parse(body.Json)));
                        message = $"Copied \"{body.Name}\" for Customize+'s Import.";
                    }
                }
                if (c.Button("Remove the last one", "Remove", PhoneUi.WithAlpha(PhoneUi.Danger, 0.5f)))
                {
                    Plugin.Config.PhoneBodies.RemoveAt(Plugin.Config.PhoneBodies.Count - 1);
                    Plugin.Config.Save();
                }
            }

        ImGui.PushTextWrapPos();
        ImGui.TextColored(PhoneUi.TextDim, "Switching here turns profiles on and off in Customize+ itself, the same as its own checkboxes.");
        ImGui.PopTextWrapPos();
    }

    private void DrawAdjust()
    {
        var s = PhoneUi.Scale;
        using (var c = new Card())
            c.Value("Starting from", baseName, Accent);
        using (var c = new Card())
        {
            for (var i = 0; i < Groups.Length; i++)
            {
                var idx = i;
                c.Custom((pos, w) =>
                {
                    var b = ImGui.GetFrameHeight();
                    var dl = ImGui.GetWindowDrawList();
                    dl.AddText(new Vector2(pos.X, pos.Y + (b - ImGui.GetTextLineHeight()) / 2), PhoneUi.U32(Vector4.One), Groups[idx].Name);
                    var changedHere = Math.Abs(mult[idx] - 100f) > 0.01f;
                    ImGui.SetCursorScreenPos(new Vector2(pos.X + w - b, pos.Y));
                    using (ImRaii.Disabled(!changedHere))
                        if (PhoneUi.IconButton(FontAwesomeIcon.Undo, "rs" + idx, new Vector2(b))) { mult[idx] = 100f; previewDirty = true; }
                    ImGui.SetCursorScreenPos(new Vector2(pos.X, pos.Y + b + 4 * s));
                    ImGui.SetNextItemWidth(w);
                    using (ImRaii.PushColor(ImGuiCol.SliderGrab, Accent))
                        if (ImGui.SliderFloat($"##sl{idx}", ref mult[idx], 50f, 150f, "%.0f%%")) previewDirty = true;
                    return b * 2 + 4 * s;
                });
            }
        }
        ImGui.SetNextItemWidth(-1);
        ImGui.InputTextWithHint("##bodyname", "Name for this body", ref saveName, 40);
        var half = (ImGui.GetContentRegionAvail().X - 6 * s) / 2;
        using (ImRaii.PushColor(ImGuiCol.Button, PhoneUi.WithAlpha(Accent, 0.6f)))
            if (ImGui.Button("Save", new Vector2(half, 0))) SaveBody();
        ImGui.SameLine(0, 6 * s);
        if (ImGui.Button("Cancel", new Vector2(half, 0))) { EndAdjust(); message = "Cancelled: the preview is off."; }
        if (ImGui.Button("Reset all", new Vector2(-1, 0))) { for (var i = 0; i < mult.Length; i++) mult[i] = 100f; previewDirty = true; }
        ImGui.PushTextWrapPos();
        ImGui.TextColored(PhoneUi.TextDim, "The preview is a short-lived layer; Save or Cancel takes it off again. Saving keeps the body on the phone (pick it in Looks) and copies it for Customize+'s Import.");
        ImGui.PopTextWrapPos();
    }
}
