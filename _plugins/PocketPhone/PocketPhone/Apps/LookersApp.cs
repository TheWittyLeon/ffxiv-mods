using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Text.Json;
using Dalamud.Bindings.ImGui;
using Dalamud.Game.ClientState.Conditions;
using Dalamud.Game.ClientState.Objects.Enums;
using Dalamud.Game.ClientState.Objects.SubKinds;
using Dalamud.Interface;
using Dalamud.Interface.Utility.Raii;
using PocketPhone.Phone;

namespace PocketPhone.Apps;

/// <summary>
/// Who is targeting you right now, and today's / earlier history. The phone sees this itself from the
/// object table, so it works with or without Peeping Tom. Everything stays on this PC.
/// </summary>
public sealed class LookersApp : PhoneApp, IHomeWidget
{
    public LookersApp(Plugin plugin) : base(plugin)
    {
        Load();
    }

    public override string Id => "lookers";
    public override string Name => "Lookers";
    public override FontAwesomeIcon Icon => FontAwesomeIcon.Eye;
    public override Vector4 Accent => new(0.96f, 0.62f, 0.55f, 1f);

    private sealed class Looker
    {
        public ulong ObjectId;
        public string Name = string.Empty;
        public string World = string.Empty;
        public DateTime Since;
        public float Distance;
        public string Key => $"{Name}@{World}";
    }

    public sealed class Seen
    {
        public string Name { get; set; } = string.Empty;
        public string World { get; set; } = string.Empty;
        public DateTime When { get; set; }
        public int Seconds { get; set; }
    }

    private readonly Dictionary<ulong, Looker> now = new();
    private readonly Dictionary<string, DateTime> lastBanner = new();
    private List<Seen> history = new();
    private DateTime nextPoll = DateTime.MinValue;
    private bool dirty;
    private DateTime nextSave = DateTime.MinValue;
    private int tab;
    private bool settings;
    private string message = string.Empty;
    private string newIgnore = string.Empty;

    private Configuration Cfg => Plugin.Config;
    private static string FilePath => Path.Combine(Plugin.PluginInterface.GetPluginConfigDirectory(), "lookers.json");

    public override string? Badge => now.Count > 0 ? now.Count.ToString() : null;

    private void Load()
    {
        try
        {
            if (File.Exists(FilePath)) history = JsonSerializer.Deserialize<List<Seen>>(File.ReadAllText(FilePath)) ?? new();
        }
        catch (Exception e) { Plugin.Log.Warning(e, "Lookers: could not read history"); }
        Prune();
    }

    private void Save()
    {
        try
        {
            Directory.CreateDirectory(Path.GetDirectoryName(FilePath)!);
            var tmp = FilePath + ".tmp";
            File.WriteAllText(tmp, JsonSerializer.Serialize(history));
            File.Move(tmp, FilePath, true);
        }
        catch (Exception e) { Plugin.Log.Warning(e, "Lookers: could not save history"); }
        dirty = false;
    }

    private void Prune()
    {
        var cut = DateTime.Now.AddDays(-Math.Clamp(Cfg.LookersKeepDays, 1, 90));
        history.RemoveAll(h => h.When < cut);
    }

    // ---- detection ----

    private static bool InCity()
    {
        var t = Plugin.DataManager.GetExcelSheet<Lumina.Excel.Sheets.TerritoryType>().GetRowOrDefault(Plugin.ClientState.TerritoryType);
        return t?.TerritoryIntendedUse.RowId == 0;
    }

    private static bool InHousing()
    {
        var t = Plugin.DataManager.GetExcelSheet<Lumina.Excel.Sheets.TerritoryType>().GetRowOrDefault(Plugin.ClientState.TerritoryType);
        var use = t?.TerritoryIntendedUse.RowId ?? 99;
        return use is 13 or 14; // residential areas and house / apartment interiors
    }

    private bool Quiet()
    {
        if (Cfg.LookersQuietInGPose && Plugin.ClientState.IsGPosing) return true;
        if (Cfg.LookersQuietInCombat && (Plugin.Condition[ConditionFlag.InCombat] || Plugin.Condition[ConditionFlag.BoundByDuty]
            || Plugin.Condition[ConditionFlag.BoundByDuty56] || Plugin.Condition[ConditionFlag.BoundByDuty95])) return true;
        var housing = InHousing();
        var city = !housing && InCity();
        if (housing) return !Cfg.LookersInHousing;
        if (city) return !Cfg.LookersInCities;
        return !Cfg.LookersElsewhere;
    }

    private bool Ignored(IPlayerCharacter p, IPlayerCharacter me, string key)
    {
        if (Cfg.LookersIgnore.Any(i => string.Equals(i, key, StringComparison.OrdinalIgnoreCase))) return true;
        if (Cfg.LookersIgnoreParty && (p.StatusFlags.HasFlag(StatusFlags.PartyMember) || p.StatusFlags.HasFlag(StatusFlags.AllianceMember))) return true;
        if (Cfg.LookersIgnoreFriends && p.StatusFlags.HasFlag(StatusFlags.Friend)) return true;
        if (Cfg.LookersIgnoreFc)
        {
            var tag = p.CompanyTag.TextValue;
            if (tag.Length > 0 && tag == me.CompanyTag.TextValue) return true;
        }
        return false;
    }

    public override void Update()
    {
        if (dirty && DateTime.Now >= nextSave) { Save(); nextSave = DateTime.Now.AddSeconds(30); }
        if (DateTime.Now < nextPoll) return;
        nextPoll = DateTime.Now.AddSeconds(0.5);

        var me = Plugin.ObjectTable.LocalPlayer;
        if (me == null) { now.Clear(); return; }
        var seen = new HashSet<ulong>();
        foreach (var o in Plugin.ObjectTable)
        {
            if (o is not IPlayerCharacter p || p.GameObjectId == me.GameObjectId) continue;
            if (p.TargetObjectId != me.GameObjectId) continue;
            var name = p.Name.TextValue;
            var world = p.HomeWorld.ValueNullable?.Name.ExtractText() ?? string.Empty;
            var key = $"{name}@{world}";
            if (Ignored(p, me, key)) continue;
            seen.Add(p.GameObjectId);
            if (!now.TryGetValue(p.GameObjectId, out var l))
            {
                l = new Looker { ObjectId = p.GameObjectId, Name = name, World = world, Since = DateTime.Now };
                now[p.GameObjectId] = l;
                history.Add(new Seen { Name = name, World = world, When = DateTime.Now });
                dirty = true;
                Announce(l);
            }
            l.Distance = Vector3.Distance(p.Position, me.Position);
        }
        foreach (var gone in now.Keys.Where(k => !seen.Contains(k)).ToList())
        {
            var l = now[gone];
            var entry = history.LastOrDefault(h => h.Name == l.Name && h.World == l.World);
            if (entry != null) { entry.Seconds = (int)(DateTime.Now - l.Since).TotalSeconds; dirty = true; }
            now.Remove(gone);
        }
    }

    private void Announce(Looker l)
    {
        if (!Cfg.LookersBanner || Quiet()) return;
        var cooldown = TimeSpan.FromMinutes(Math.Clamp(Cfg.LookersCooldownMinutes, 0, 120));
        if (lastBanner.TryGetValue(l.Key, out var last) && DateTime.Now - last < cooldown) return;
        lastBanner[l.Key] = DateTime.Now;
        Plugin.Notifications.Push(this, $"{l.Name} is looking at you", l.World);
        if (Cfg.LookersSound)
        {
            try { unsafe { FFXIVClientStructs.FFXIV.Client.UI.UIGlobals.PlayChatSoundEffect(2); } }
            catch { /* sound is a nice-to-have */ }
        }
    }

    // ---- actions ----

    private void TargetBack(Looker l)
    {
        var o = Plugin.ObjectTable.FirstOrDefault(x => x.GameObjectId == l.ObjectId);
        if (o == null) { message = $"{l.Name} isn't nearby any more."; return; }
        Plugin.TargetManager.Target = o;
        message = $"Targeted {l.Name}.";
    }

    private void Examine(Looker l)
    {
        TargetBack(l);
        if (Plugin.TargetManager.Target?.GameObjectId == l.ObjectId) GameChat.Command("/check <t>");
    }

    private void Tell(string name, string world)
    {
        ImGui.SetClipboardText($"/tell {name}@{world} ");
        message = $"Copied \"/tell {name}@{world}\": paste it in chat.";
    }

    private static string Initials(string name)
    {
        var parts = name.Split(' ', StringSplitOptions.RemoveEmptyEntries);
        return string.Concat(parts.Take(2).Select(p => char.ToUpperInvariant(p[0])));
    }

    private static Vector4 ColorFor(string key)
    {
        var h = (uint)key.GetHashCode();
        var hue = (h % 360) / 360f;
        // HSV (s 0.55, v 0.85) to RGB
        float v = 0.85f, sat = 0.55f;
        float f(float n) { var k = (n + hue * 6) % 6; return v - v * sat * Math.Max(0, Math.Min(Math.Min(k, 4 - k), 1)); }
        return new Vector4(f(5), f(3), f(1), 1f);
    }

    private static void Avatar(ImDrawListPtr dl, Vector2 center, float radius, string name, string key)
    {
        dl.AddCircleFilled(center, radius, PhoneUi.U32(ColorFor(key)));
        PhoneUi.TextCentered(dl, Initials(name), center, ImGui.GetFontSize() * 0.85f, PhoneUi.U32(Vector4.One));
    }

    private static string Ago(DateTime t)
    {
        var d = DateTime.Now - t;
        if (d.TotalMinutes < 1) return "just now";
        if (d.TotalHours < 1) return $"{(int)d.TotalMinutes} min ago";
        if (d.TotalDays < 1) return $"{(int)d.TotalHours} h ago";
        return t.ToString("ddd d MMM");
    }

    // ---- drawing ----

    public override void OnClosed() { settings = false; if (dirty) Save(); }

    public override void Draw(AppRect rect)
    {
        var s = PhoneUi.Scale;
        using var scroll = ImRaii.Child("##lookers", new Vector2(-1, -1), false);
        if (settings) { DrawSettings(); return; }

        using (var seg = new Card()) seg.Segmented("##tab", new[] { "Now", "Today", "Earlier" }, ref tab);
        if (tab == 0) DrawNow(s); else DrawHistory(s, tab == 1);
        if (message.Length > 0)
        {
            ImGui.PushTextWrapPos();
            ImGui.TextColored(PhoneUi.TextDim, message);
            ImGui.PopTextWrapPos();
        }
        using (var c = new Card())
            if (c.Link("Lookers settings", null, null, FontAwesomeIcon.Cog)) settings = true;
        ImGui.PushTextWrapPos();
        ImGui.TextColored(PhoneUi.TextDim, "Only on your PC: nothing is shared or uploaded.");
        ImGui.PopTextWrapPos();
    }

    private void DrawNow(float s)
    {
        var today = history.Count(h => h.When.Date == DateTime.Today);
        using (var c = new Card())
        {
            c.Value(now.Count == 1 ? "1 looking at you" : $"{now.Count} looking at you", $"{today} today", Accent);
        }
        if (now.Count == 0) return;
        using var list = new Card("Right now");
        foreach (var l in now.Values.OrderBy(x => x.Since).ToList())
        {
            list.Custom((pos, w) =>
            {
                var b = ImGui.GetFrameHeight();
                var h = b * 1.7f;
                var dl = ImGui.GetWindowDrawList();
                var r = h * 0.36f;
                Avatar(dl, pos + new Vector2(r, h / 2), r, l.Name, l.Key);
                var x = pos.X + r * 2 + 10 * s;
                var bw = b * 3 + 8 * s;
                var line = ImGui.GetTextLineHeight();
                var held = DateTime.Now - l.Since;
                dl.AddText(new Vector2(x, pos.Y + h / 2 - line), PhoneUi.U32(Vector4.One), PhoneUi.Ellipsize(l.Name, w - (x - pos.X) - bw - 6 * s));
                dl.AddText(new Vector2(x, pos.Y + h / 2 + 1 * s), PhoneUi.U32(PhoneUi.TextDim),
                    PhoneUi.Ellipsize($"{l.World} · {l.Distance:0} y · {(int)held.TotalMinutes}:{held.Seconds:00}", w - (x - pos.X) - bw - 6 * s));
                var bx = pos.X + w - bw;
                ImGui.SetCursorScreenPos(new Vector2(bx, pos.Y + (h - b) / 2));
                if (PhoneUi.IconButton(FontAwesomeIcon.Crosshairs, "t" + l.ObjectId, new Vector2(b))) TargetBack(l);
                if (ImGui.IsItemHovered()) ImGui.SetTooltip("Target back");
                ImGui.SameLine(0, 4 * s);
                if (PhoneUi.IconButton(FontAwesomeIcon.Search, "e" + l.ObjectId, new Vector2(b))) Examine(l);
                if (ImGui.IsItemHovered()) ImGui.SetTooltip("Examine");
                ImGui.SameLine(0, 4 * s);
                if (PhoneUi.IconButton(FontAwesomeIcon.CommentDots, "m" + l.ObjectId, new Vector2(b))) Tell(l.Name, l.World);
                if (ImGui.IsItemHovered()) ImGui.SetTooltip("Send a tell");
                return h;
            });
        }
    }

    private void DrawHistory(float s, bool todayOnly)
    {
        var rows = history.Where(h => todayOnly ? h.When.Date == DateTime.Today : h.When.Date < DateTime.Today).ToList();
        var people = rows.GroupBy(h => $"{h.Name}@{h.World}")
            .Select(g => (Name: g.First().Name, World: g.First().World, Count: g.Count(), Last: g.Max(x => x.When), Longest: g.Max(x => x.Seconds)))
            .OrderByDescending(p => p.Last).ToList();
        using (var c = new Card())
        {
            c.Value(todayOnly ? "Looks today" : "Looks before today", rows.Count.ToString());
            c.Value("Different people", people.Count.ToString());
            var longest = rows.Count == 0 ? 0 : rows.Max(r => r.Seconds);
            c.Value("Longest look", $"{longest / 60}:{longest % 60:00}");
        }
        if (people.Count == 0) return;
        using var list = new Card(todayOnly ? "Today · most recent first" : "Earlier · most recent first");
        foreach (var p in people.Take(80))
        {
            var key = $"{p.Name}@{p.World}";
            list.Custom((pos, w) =>
            {
                var b = ImGui.GetFrameHeight();
                var h = b * 1.6f;
                var dl = ImGui.GetWindowDrawList();
                var r = h * 0.34f;
                Avatar(dl, pos + new Vector2(r, h / 2), r, p.Name, key);
                var x = pos.X + r * 2 + 10 * s;
                var bw = b * 2 + 4 * s;
                var line = ImGui.GetTextLineHeight();
                dl.AddText(new Vector2(x, pos.Y + h / 2 - line), PhoneUi.U32(Vector4.One), PhoneUi.Ellipsize(p.Name, w - (x - pos.X) - bw - 6 * s));
                dl.AddText(new Vector2(x, pos.Y + h / 2 + 1 * s), PhoneUi.U32(PhoneUi.TextDim),
                    PhoneUi.Ellipsize($"{p.World} · {p.Count}x · {Ago(p.Last)}", w - (x - pos.X) - bw - 6 * s));
                ImGui.SetCursorScreenPos(new Vector2(pos.X + w - bw, pos.Y + (h - b) / 2));
                if (PhoneUi.IconButton(FontAwesomeIcon.CommentDots, "hm" + key, new Vector2(b))) Tell(p.Name, p.World);
                if (ImGui.IsItemHovered()) ImGui.SetTooltip("Send a tell");
                ImGui.SameLine(0, 4 * s);
                if (PhoneUi.IconButton(FontAwesomeIcon.EyeSlash, "hi" + key, new Vector2(b)))
                {
                    if (!Cfg.LookersIgnore.Contains(key)) { Cfg.LookersIgnore.Add(key); Cfg.Save(); }
                    message = $"{p.Name} won't show or alert any more.";
                }
                if (ImGui.IsItemHovered()) ImGui.SetTooltip("Ignore");
                return h;
            });
        }
    }

    private void DrawSettings()
    {
        if (PhoneUi.IconButton(FontAwesomeIcon.ChevronLeft, "lkback")) settings = false;
        ImGui.SameLine();
        ImGui.TextUnformatted("Lookers settings");
        var changed = false;
        using (var c = new Card("Alerts"))
        {
            var v = Cfg.LookersBanner; if (c.Toggle("Banner when someone looks", ref v)) { Cfg.LookersBanner = v; changed = true; }
            v = Cfg.LookersSound; if (c.Toggle("Sound", ref v)) { Cfg.LookersSound = v; changed = true; }
            var cd = Cfg.LookersCooldownMinutes;
            if (c.Stepper("Same person again after", ref cd, 0, 60, 1, m => $"{m} min")) { Cfg.LookersCooldownMinutes = cd; changed = true; }
            v = Cfg.LookersQuietInCombat; if (c.Toggle("Quiet in combat and duties", ref v)) { Cfg.LookersQuietInCombat = v; changed = true; }
            v = Cfg.LookersQuietInGPose; if (c.Toggle("Quiet while in GPose", ref v)) { Cfg.LookersQuietInGPose = v; changed = true; }
        }
        using (var c = new Card("Only alert in"))
        {
            var v = Cfg.LookersInHousing; if (c.Toggle("Housing and venues", ref v)) { Cfg.LookersInHousing = v; changed = true; }
            v = Cfg.LookersInCities; if (c.Toggle("Cities", ref v)) { Cfg.LookersInCities = v; changed = true; }
            v = Cfg.LookersElsewhere; if (c.Toggle("Everywhere else", ref v)) { Cfg.LookersElsewhere = v; changed = true; }
        }
        using (var c = new Card("People"))
        {
            var v = Cfg.LookersIgnoreParty; if (c.Toggle("Ignore party members", ref v)) { Cfg.LookersIgnoreParty = v; changed = true; }
            v = Cfg.LookersIgnoreFriends; if (c.Toggle("Ignore friends", ref v)) { Cfg.LookersIgnoreFriends = v; changed = true; }
            v = Cfg.LookersIgnoreFc; if (c.Toggle("Ignore my Free Company", ref v)) { Cfg.LookersIgnoreFc = v; changed = true; }
            var days = Cfg.LookersKeepDays;
            if (c.Stepper("Keep history for", ref days, 1, 90, 1, d => $"{d} days")) { Cfg.LookersKeepDays = days; changed = true; Prune(); dirty = true; }
            if (c.Button("Clear history", "Clear", PhoneUi.WithAlpha(PhoneUi.Danger, 0.6f))) { history.Clear(); Save(); message = "History cleared."; }
        }
        using (var c = new Card($"Ignore list ({Cfg.LookersIgnore.Count})"))
        {
            foreach (var who in Cfg.LookersIgnore.ToList())
                if (c.Button(who, "Remove", PhoneUi.WithAlpha(PhoneUi.Danger, 0.5f))) { Cfg.LookersIgnore.Remove(who); changed = true; }
        }
        ImGui.SetNextItemWidth(-1);
        if (ImGui.InputTextWithHint("##lkign", "Add: Name Surname@World, then Enter", ref newIgnore, 60, ImGuiInputTextFlags.EnterReturnsTrue)
            && newIgnore.Contains('@'))
        {
            Cfg.LookersIgnore.Add(newIgnore.Trim());
            newIgnore = string.Empty;
            changed = true;
        }
        if (changed) Cfg.Save();
    }

    // ---- home widget ----

    public float WidgetHeight => now.Count > 0 ? 50 : 0;

    public void DrawWidget(Vector2 min, Vector2 size)
    {
        var s = PhoneUi.Scale;
        var dl = ImGui.GetWindowDrawList();
        var r = 14 * s;
        var x = min.X + 12 * s + r;
        foreach (var l in now.Values.Take(3))
        {
            dl.AddCircle(new Vector2(x, min.Y + size.Y / 2), r + 1.5f * s, PhoneUi.U32(new Vector4(0.1f, 0.1f, 0.12f, 1)), 0, 3 * s);
            Avatar(dl, new Vector2(x, min.Y + size.Y / 2), r, l.Name, l.Key);
            x += r * 1.4f;
        }
        x += r + 8 * s;
        var line = ImGui.GetTextLineHeight();
        dl.AddText(new Vector2(x, min.Y + size.Y / 2 - line), PhoneUi.U32(Vector4.One), $"Looking at you: {now.Count}");
        dl.AddText(new Vector2(x, min.Y + size.Y / 2 + 1 * s), PhoneUi.U32(PhoneUi.TextDim),
            PhoneUi.Ellipsize(string.Join(", ", now.Values.Select(l => l.Name)), min.X + size.X - x - 8 * s));
        ImGui.SetCursorScreenPos(min);
        if (ImGui.InvisibleButton("##lkwidget", size)) Plugin.ShowApp(this);
    }
}
