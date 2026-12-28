using System;
using System.IO;
using System.Linq;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Game.ClientState.Objects.Enums;
using Dalamud.Game.ClientState.Objects.SubKinds;
using Dalamud.Game.ClientState.Objects.Types;
using Dalamud.Interface;
using Dalamud.Interface.Utility.Raii;
using Newtonsoft.Json.Linq;
using PocketPhone.Phone;

namespace PocketPhone.Apps;

/// <summary>
/// Slappy &amp; Grabby (any version: the original, the forks) on the phone. Every button runs the plugin's own
/// /slappy command, so its pairing and "ask first" rules always apply; the phone never changes who may do what.
/// Explicit actions and freezing other players are left to the plugin's own window. Lalafell can be picked for the friendly actions; Kiss stays off for them.
/// </summary>
public sealed class SlappyApp : PhoneApp
{
    public SlappyApp(Plugin plugin) : base(plugin) { }

    public override string Id => "slappy";
    public override string Name => "Slappy";
    public override FontAwesomeIcon Icon => FontAwesomeIcon.HandHoldingHeart;
    public override Vector4 Accent => new(0.98f, 0.44f, 0.52f, 1f);


    private string? found;      // display name of the loaded version
    private string version = string.Empty;
    private DateTime checkedAt = DateTime.MinValue;
    private bool people;
    private string message = string.Empty;
    private JObject? consent;
    private DateTime consentRead = DateTime.MinValue;

    private void Detect()
    {
        if (DateTime.Now - checkedAt < TimeSpan.FromSeconds(3)) return;
        checkedAt = DateTime.Now;
        var p = Plugin.PluginInterface.InstalledPlugins.FirstOrDefault(x => x.IsLoaded &&
            (x.InternalName is "GrabbySlappy" or "SlappyGrabby" || x.InternalName.Contains("Slappy", StringComparison.OrdinalIgnoreCase)));
        found = p?.Name;
        enabledCached = p != null ? IsOn() : null;
        version = p?.Version.ToString() ?? string.Empty;
    }

    private bool? enabledCached;

    private static bool? IsOn()
    {
        try { return Plugin.PluginInterface.GetIpcSubscriber<bool>("GrabbySlappy.IsEnabled").InvokeFunc(); }
        catch { return null; }
    }

    /// <summary>Reads the plugin's own consent defaults (read only; the phone never writes them).</summary>
    private JObject? Consent()
    {
        if (DateTime.Now - consentRead < TimeSpan.FromSeconds(10)) return consent;
        consentRead = DateTime.Now;
        try
        {
            var dir = Directory.GetParent(Plugin.PluginInterface.GetPluginConfigDirectory())!.FullName;
            var file = new[] { "GrabbySlappy.json", "SlappyGrabby.json" }.Select(n => Path.Combine(dir, n)).FirstOrDefault(File.Exists);
            consent = file == null ? null : JObject.Parse(File.ReadAllText(file));
        }
        catch { consent = null; }
        return consent;
    }

    private static bool IsLalafell(IGameObject? o) => RaceCheck.IsLalafell(o); // the one shared check

    private void Run(string args, string done)
    {
        message = GameChat.PluginCommand("/slappy " + args) ? done : "Slappy & Grabby didn't take the command.";
    }

    public override void OnClosed() => people = false;

    public override void Draw(AppRect rect)
    {
        var s = PhoneUi.Scale;
        Detect();
        using var scroll = ImRaii.Child("##slappy", new Vector2(-1, -1), false);
        if (found == null)
        {
            ImGui.PushTextWrapPos();
            ImGui.TextColored(PhoneUi.TextDim, "This app needs Slappy & Grabby (any version). Turn it on in /xlplugins and it lights up here.");
            ImGui.PopTextWrapPos();
            return;
        }
        if (people) { DrawPeople(s); return; }

        var on = enabledCached;
        using (var c = new Card())
        {
            c.Value($"Found: {found}", on == false ? "Off" : "On", on == false ? PhoneUi.TextDim : new Vector4(0.45f, 0.87f, 0.5f, 1));
            c.Value("Version", version);
        }

        var target = Plugin.TargetManager.Target;
        var lala = IsLalafell(target);
        // Friendly actions (hold hands, hug, carry) work on anyone; only Kiss stays off for Lalafell.
        var usable = target is ICharacter && target.GameObjectId != Plugin.ObjectTable.LocalPlayer?.GameObjectId;
        using (var c = new Card("Target"))
        {
            if (target == null) c.Value("Nobody targeted", "pick someone below");
            else if (lala) c.Value(target.Name.TextValue, "Lalafell: hold hands, hug and carry only");
            else c.Value(target.Name.TextValue, target is IPlayerCharacter ? "player: asked first if not your pair" : "NPC");
        }

        var bw = (ImGui.GetContentRegionAvail().X - 12 * s) / 3;
        var bh = ImGui.GetFrameHeight() * 1.9f;
        void Act(string label, FontAwesomeIcon icon, string args, string done, bool needsTarget, bool last = false, bool notLala = false)
        {
            using (ImRaii.Disabled((needsTarget && !usable) || (notLala && (lala || RaceCheck.SelfIsLalafell))))
            using (ImRaii.PushColor(ImGuiCol.Button, new Vector4(1, 1, 1, 0.09f)))
            {
                var p = ImGui.GetCursorScreenPos();
                if (ImGui.Button($"##{label}", new Vector2(bw, bh))) Run(args, done);
                var dl = ImGui.GetWindowDrawList();
                PhoneUi.IconCentered(dl, icon, p + new Vector2(bw / 2, bh * 0.36f), ImGui.GetFontSize() * 1.1f, PhoneUi.U32(Accent));
                PhoneUi.TextCentered(dl, label, p + new Vector2(bw / 2, bh * 0.74f), ImGui.GetFontSize() * 0.9f, PhoneUi.U32(Vector4.One));
            }
            if (!last) ImGui.SameLine(0, 6 * s);
        }
        Act("Hold hands", FontAwesomeIcon.Handshake, "hold", "Asked to hold hands (again: let go).", true);
        Act("Hug", FontAwesomeIcon.Heart, "hug", "Hugging (again: let go).", true);
        Act("Kiss", FontAwesomeIcon.KissWinkHeart, "kiss target", "Kiss: a pair is asked first.", true, true, notLala: false);
        Act("Carry", FontAwesomeIcon.ArrowUp, "carry", "Carry: they're asked first.", true);
        Act("Leash", FontAwesomeIcon.Link, "leash", "Leash menu open.", false);
        using (ImRaii.PushColor(ImGuiCol.Button, PhoneUi.WithAlpha(PhoneUi.Danger, 0.45f)))
        {
            var p = ImGui.GetCursorScreenPos();
            if (ImGui.Button("##letgo", new Vector2(bw, bh))) Run("stop", "Let go of everything.");
            var dl = ImGui.GetWindowDrawList();
            PhoneUi.IconCentered(dl, FontAwesomeIcon.Stop, p + new Vector2(bw / 2, bh * 0.36f), ImGui.GetFontSize() * 1.1f, PhoneUi.U32(Vector4.One));
            PhoneUi.TextCentered(dl, "Let go", p + new Vector2(bw / 2, bh * 0.74f), ImGui.GetFontSize() * 0.9f, PhoneUi.U32(Vector4.One));
        }

        if (message.Length > 0)
        {
            ImGui.PushTextWrapPos();
            ImGui.TextColored(PhoneUi.TextDim, message);
            ImGui.PopTextWrapPos();
        }

        using (var c = new Card())
        {
            if (c.Link("Pick someone nearby", null, null, FontAwesomeIcon.Users)) people = true;
            if (c.Link("Leashes", null, null, FontAwesomeIcon.Link)) Run("leashes", "Leash window open.");
            if (c.Link("Open its settings", null, null, FontAwesomeIcon.Cog)) Run("settings", "Settings open.");
        }
        ImGui.PushTextWrapPos();
        ImGui.TextColored(PhoneUi.TextDim, "Buttons run the plugin's own /slappy commands, so its pairing and \"ask first\" rules still apply.");
        ImGui.PopTextWrapPos();
    }

    private void DrawPeople(float s)
    {
        if (PhoneUi.IconButton(FontAwesomeIcon.ChevronLeft, "slback")) people = false;
        ImGui.SameLine();
        ImGui.TextUnformatted("Nearby");

        var me = Plugin.ObjectTable.LocalPlayer;
        if (me == null) return;
        var near = Plugin.ObjectTable.OfType<IPlayerCharacter>()
            .Where(p => p.GameObjectId != me.GameObjectId)
            .Select(p => (P: p, D: Vector3.Distance(p.Position, me.Position)))
            .Where(x => x.D < 30)
            .OrderByDescending(x => x.P.StatusFlags.HasFlag(StatusFlags.PartyMember) || x.P.StatusFlags.HasFlag(StatusFlags.Friend))
            .ThenBy(x => x.D)
            .Take(30).ToList();

        using (var list = new Card("Nearby · party and friends first"))
        {
            foreach (var (p, d) in near)
            {

                var tag = p.StatusFlags.HasFlag(StatusFlags.PartyMember) ? "party" : p.StatusFlags.HasFlag(StatusFlags.Friend) ? "friend" : "";
                var sub = $"{d:0} y{(tag.Length > 0 ? " · " + tag : "")}";
                list.Custom((pos, w) =>
                {
                    var b = ImGui.GetFrameHeight();
                    var h = b * 1.6f;
                    var dl = ImGui.GetWindowDrawList();
                    var line = ImGui.GetTextLineHeight();
                    var col = Vector4.One;
                    var bw = ImGui.CalcTextSize("Target").X + 16 * s;
                    dl.AddText(new Vector2(pos.X, pos.Y + h / 2 - line), PhoneUi.U32(col), PhoneUi.Ellipsize(p.Name.TextValue, w - bw - 8 * s));
                    dl.AddText(new Vector2(pos.X, pos.Y + h / 2 + 1 * s), PhoneUi.U32(PhoneUi.TextDim), sub);
                    {
                        ImGui.SetCursorScreenPos(new Vector2(pos.X + w - bw, pos.Y + (h - b) / 2));
                        using (ImRaii.PushColor(ImGuiCol.Button, PhoneUi.WithAlpha(Accent, 0.55f)))
                            if (ImGui.Button($"Target##sl{p.GameObjectId}", new Vector2(bw, b)))
                            {
                                Plugin.TargetManager.Target = p;
                                people = false;
                                message = $"Targeted {p.Name.TextValue}.";
                            }
                    }
                    return h;
                });
            }
            if (near.Count == 0) list.Value("Nobody close by", string.Empty);
        }

        var cfg = Consent();
        using (var c = new Card("What new pairs may do without asking you"))
        {
            if (cfg == null) c.Value("Couldn't read its settings", string.Empty);
            else
            {
                string Rule(string ok, string deny) =>
                    cfg.Value<bool?>(deny) == true ? "Always no" : cfg.Value<bool?>(ok) == true ? "Allowed" : "Ask";
                c.Value("Hold hands", Rule("DefHandsOk", "AutoDenyHands"));
                c.Value("Leash", Rule("DefLeashOk", "AutoDenyLeash"));
                c.Value("Carry", Rule("DefCarryOk", "AutoDenyCarry"));
                c.Value("Kiss", Rule("DefKissOk", "AutoDenyKiss"));
            }
            if (c.Link("Change in its settings")) Run("settings", "Settings open.");
        }
        ImGui.PushTextWrapPos();
        ImGui.TextColored(PhoneUi.TextDim, "Read from the plugin's own settings; the phone never changes who may do what.");
        ImGui.PopTextWrapPos();
    }
}
