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
/// The phone's app store: built-in apps start uninstalled (except a few basics) and you "download" the ones
/// you want. Removing an app takes it off the phone and stops it running; its saved data stays.
/// </summary>
public sealed class StoreApp : PhoneApp
{
    public StoreApp(Plugin plugin) : base(plugin) { }

    public override string Id => "store";
    public override string Name => "Store";
    public override FontAwesomeIcon Icon => FontAwesomeIcon.Store;
    public override Vector4 Accent => new(0.30f, 0.62f, 1f, 1f);

    private sealed record Listing(string Category, string Blurb, string[] Needs, string NeedsName);

    private static readonly string[] Categories = { "Everyday", "Style & RP", "Game helpers", "Plugin links", "Fun" };

    // Store text for each built-in app. Needs = plugin InternalNames (any one is enough).
    private static readonly Dictionary<string, Listing> Catalog = new()
    {
        ["clock"] = new("Everyday", "Local and Eorzea time, timers and alarms.", Array.Empty<string>(), ""),
        ["notes"] = new("Everyday", "Quick notes that stay on your PC.", Array.Empty<string>(), ""),
        ["calc"] = new("Everyday", "A calculator for gil maths.", Array.Empty<string>(), ""),
        ["calendar"] = new("Everyday", "Daily and weekly resets, your own events and reminders.", Array.Empty<string>(), ""),
        ["wallet"] = new("Game helpers", "Gil, tomestones, scrips and seals, with weekly caps.", Array.Empty<string>(), ""),
        ["jobs"] = new("Game helpers", "Every job's level at a glance, and your gearsets.", Array.Empty<string>(), ""),
        ["aether"] = new("Game helpers", "Which aether currents you still need, zone by zone.", Array.Empty<string>(), ""),
        ["drops"] = new("Game helpers", "Look up which monsters drop an item.", Array.Empty<string>(), ""),
        ["farm"] = new("Game helpers", "A shopping list of items that farms itself: gathering, mobs and dungeons.", new[] { "GatherBuddyReborn", "DropBuddy", "AutoDuty" }, "GatherBuddy Reborn, DropBuddy or AutoDuty"),
        ["travel"] = new("Plugin links", "World and data-centre travel, home and housing shortcuts.", new[] { "Lifestream" }, "Lifestream"),
        ["gather"] = new("Plugin links", "Auto-gather on/off and item search.", new[] { "GatherBuddyReborn" }, "GatherBuddy Reborn"),
        ["autoduty"] = new("Plugin links", "Start and stop dungeon runs.", new[] { "AutoDuty" }, "AutoDuty"),
        ["mods"] = new("Plugin links", "Turn Penumbra mods on and off.", new[] { "Penumbra" }, "Penumbra"),
        ["looks"] = new("Style & RP", "Save whole outfits with photos and wear them in one tap.", new[] { "Glamourer" }, "Glamourer"),
        ["body"] = new("Style & RP", "Customize+ profiles, templates and quick sliders.", new[] { "CustomizePlus" }, "Customize+"),
        ["lookers"] = new("Style & RP", "Who's looking at you, with history. Stays on your PC.", Array.Empty<string>(), ""),
        ["slappy"] = new("Style & RP", "Slappy & Grabby actions with its own consent rules.", new[] { "GrabbySlappy", "SlappyGrabby" }, "Slappy & Grabby"),
        ["sync"] = new("Style & RP", "Loporrit Sync: who's synced near you and your syncshells.", new[] { "LoporritSync" }, "Loporrit Sync"),
        ["shellchat"] = new("Style & RP", "Chat in your Loporrit syncshells (/ss1, /ss2...).", new[] { "LoporritSync" }, "Loporrit Sync"),
        ["camera"] = new("Style & RP", "Zoom further, field of view, presets, free cam, no collision, spectate.", Array.Empty<string>(), ""),
        ["gpose"] = new("Style & RP", "GPose helpers.", Array.Empty<string>(), ""),
        ["stars"] = new("Fun", "Catch falling stars. Beat your best.", Array.Empty<string>(), ""),
    };

    private int tab; // 0 discover, 1 installed
    private string query = string.Empty;
    private readonly Dictionary<string, double> installing = new();
    private string? expanded;
    private const double InstallTime = 1.4;

    private static bool PluginLoaded(string[] names) =>
        names.Length == 0 || Plugin.PluginInterface.InstalledPlugins.Any(p => p.IsLoaded && names.Contains(p.InternalName));

    public override void Update()
    {
        var now = Environment.TickCount64 / 1000.0;
        foreach (var (id, start) in installing.ToList())
        {
            if (now - start < InstallTime) continue;
            installing.Remove(id);
            Plugin.Apps.Install(id);
            var app = Plugin.Apps.BuiltIn.FirstOrDefault(a => a.Id == id);
            Plugin.Notifications.Push(this, $"{app?.Name ?? id} installed", "It's on your home screen.");
        }
    }

    public override void Draw(AppRect rect)
    {
        var s = PhoneUi.Scale;
        using var scroll = ImRaii.Child("##store", new Vector2(-1, -1), false);
        using (var c = new Card()) c.Segmented("##storetab", new[] { "Discover", "Installed" }, ref tab);
        ImGui.SetNextItemWidth(-1);
        ImGui.InputTextWithHint("##storeq", "Search apps", ref query, 40);
        var q = query.Trim();

        var apps = Plugin.Apps.BuiltIn.Where(a => !AppRegistry.Core.Contains(a.Id) && Catalog.ContainsKey(a.Id))
            .Where(a => q.Length == 0 || a.Name.Contains(q, StringComparison.OrdinalIgnoreCase)
                || Catalog[a.Id].Blurb.Contains(q, StringComparison.OrdinalIgnoreCase))
            .ToList();

        if (tab == 1)
        {
            var mine = apps.Where(Plugin.Apps.IsInstalled).ToList();
            using var card = new Card($"On this phone ({mine.Count + AppRegistry.Core.Count})");
            foreach (var a in mine) Row(card, a, s);
            if (mine.Count == 0) card.Value("Only the basics so far", string.Empty);
            ImGui.PushTextWrapPos();
            ImGui.TextColored(PhoneUi.TextDim, "Removing an app stops it and takes it off the home screen. Its saved data stays, so getting it again brings everything back.");
            ImGui.PopTextWrapPos();
            return;
        }

        // Suggested: apps that fit plugins you have but aren't installed yet.
        var fits = apps.Where(a => !Plugin.Apps.IsInstalled(a) && Catalog[a.Id].Needs.Length > 0 && PluginLoaded(Catalog[a.Id].Needs)).ToList();
        if (fits.Count > 0 && q.Length == 0)
        {
            ImGui.PushID("fits");
            using (var card = new Card("For your plugins"))
                foreach (var a in fits) Row(card, a, s);
            ImGui.PopID();
        }

        foreach (var cat in Categories)
        {
            var list = apps.Where(a => Catalog[a.Id].Category == cat).OrderBy(a => a.Name).ToList();
            if (list.Count == 0) continue;
            ImGui.PushID(cat);
            using (var card = new Card(cat))
                foreach (var a in list) Row(card, a, s);
            ImGui.PopID();
        }
    }

    private void Row(Card card, IPhoneApp app, float s)
    {
        var l = Catalog[app.Id];
        var installed = Plugin.Apps.IsInstalled(app);
        var busy = installing.TryGetValue(app.Id, out var started);
        var needsMissing = !PluginLoaded(l.Needs);
        var open = expanded == app.Id;
        card.Custom((pos, w) =>
        {
            var b = ImGui.GetFrameHeight();
            var tile = b * 1.45f;
            var h = tile + 6 * s;
            var dl = ImGui.GetWindowDrawList();
            PhoneUi.AppTile(dl, pos + new Vector2(0, (h - tile) / 2), tile, app.Accent, app.Icon);
            var x = pos.X + tile + 10 * s;
            var bw = ImGui.CalcTextSize("Remove").X + 16 * s;
            var textW = w - (x - pos.X) - bw - 8 * s;
            var line = ImGui.GetTextLineHeight();
            dl.AddText(new Vector2(x, pos.Y + h / 2 - line), PhoneUi.U32(Vector4.One), PhoneUi.Ellipsize(app.Name, textW));
            var sub = needsMissing ? $"Needs {l.NeedsName}" : l.Blurb;
            dl.AddText(new Vector2(x, pos.Y + h / 2 + 1 * s), PhoneUi.U32(needsMissing ? new Vector4(1f, 0.75f, 0.45f, 1) : PhoneUi.TextDim), PhoneUi.Ellipsize(sub, textW));
            ImGui.SetCursorScreenPos(new Vector2(x, pos.Y));
            if (ImGui.InvisibleButton($"##exp{app.Id}", new Vector2(textW, h))) expanded = open ? null : app.Id;

            var bpos = new Vector2(pos.X + w - bw, pos.Y + (h - b) / 2);
            ImGui.SetCursorScreenPos(bpos);
            if (busy)
            {
                // Download ring.
                var k = (float)Math.Clamp((Environment.TickCount64 / 1000.0 - started) / InstallTime, 0, 1);
                var cpos = bpos + new Vector2(bw / 2, b / 2);
                var r = b * 0.4f;
                dl.AddCircle(cpos, r, PhoneUi.U32(new Vector4(1, 1, 1, 0.2f)), 32, 2.5f * s);
                dl.PathArcTo(cpos, r, -MathF.PI / 2, -MathF.PI / 2 + MathF.Tau * k, 32);
                dl.PathStroke(PhoneUi.U32(Accent), ImDrawFlags.None, 2.5f * s);
                dl.AddRectFilled(cpos - new Vector2(r * 0.3f), cpos + new Vector2(r * 0.3f), PhoneUi.U32(Accent), 1.5f * s);
            }
            else if (!installed)
            {
                using (ImRaii.PushColor(ImGuiCol.Button, new Vector4(1, 1, 1, 0.12f)))
                using (ImRaii.PushColor(ImGuiCol.Text, Accent))
                    if (ImGui.Button($"Get##g{app.Id}", new Vector2(bw, b))) installing[app.Id] = Environment.TickCount64 / 1000.0;
            }
            else if (tab == 1)
            {
                using (ImRaii.PushColor(ImGuiCol.Button, PhoneUi.WithAlpha(PhoneUi.Danger, 0.45f)))
                    if (ImGui.Button($"Remove##r{app.Id}", new Vector2(bw, b))) Plugin.Apps.Uninstall(app.Id);
            }
            else
            {
                using (ImRaii.PushColor(ImGuiCol.Button, new Vector4(1, 1, 1, 0.12f)))
                    if (ImGui.Button($"Open##o{app.Id}", new Vector2(bw, b))) Plugin.ShowApp(app);
            }
            return h;
        });
        if (open)
        {
            card.Custom((pos, w) =>
            {
                ImGui.SetCursorScreenPos(pos);
                ImGui.PushTextWrapPos(pos.X + w);
                ImGui.TextColored(PhoneUi.TextDim, l.Blurb + (l.Needs.Length > 0 ? $"\nWorks with {l.NeedsName}." : string.Empty));
                ImGui.PopTextWrapPos();
                return ImGui.GetCursorScreenPos().Y - pos.Y;
            });
        }
    }
}
