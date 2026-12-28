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
/// World and data-centre travel, home and housing shortcuts, all done by Lifestream through its own /li command.
/// The phone only says where to go; nothing moves until you tap a destination.
/// </summary>
public sealed class TravelApp : PhoneApp, IHomeWidget
{
    public TravelApp(Plugin plugin) : base(plugin) { }

    public override string Id => "travel";
    public override string Name => "Travel";
    public override FontAwesomeIcon Icon => FontAwesomeIcon.PlaneDeparture;
    public override Vector4 Accent => new(0.25f, 0.75f, 0.85f, 1f);

    private sealed record World(uint Id, string Name, uint Dc, string DcName, uint Region);

    private List<World>? worlds;
    private bool lifestream;
    private DateTime nextPoll = DateTime.MinValue;
    private bool busy, wasBusy;
    private string? goingTo;
    private DateTime tripStarted;
    private uint currentWorld, homeWorld;
    private int tab; // 0 worlds, 1 places
    private string query = string.Empty;

    private static List<World> LoadWorlds()
    {
        var list = new List<World>();
        foreach (var w in Plugin.DataManager.GetExcelSheet<Lumina.Excel.Sheets.World>())
        {
            if (!w.IsPublic || w.DataCenter.RowId == 0) continue;
            var dc = w.DataCenter.ValueNullable;
            if (dc == null) continue;
            var name = w.Name.ExtractText();
            if (name.Length == 0) continue;
            list.Add(new World(w.RowId, name, w.DataCenter.RowId, dc.Value.Name.ExtractText(), dc.Value.Region.RowId));
        }
        return list.OrderBy(x => x.DcName).ThenBy(x => x.Name).ToList();
    }

    private static bool? IsBusy()
    {
        try { return Plugin.PluginInterface.GetIpcSubscriber<bool>("Lifestream.IsBusy").InvokeFunc(); }
        catch { return null; }
    }

    public override void Update()
    {
        if (DateTime.Now < nextPoll) return;
        nextPoll = DateTime.Now.AddSeconds(1);
        lifestream = Plugin.PluginInterface.InstalledPlugins.Any(p => p.IsLoaded && p.InternalName == "Lifestream");
        var me = Plugin.ObjectTable.LocalPlayer;
        if (me != null)
        {
            currentWorld = me.CurrentWorld.RowId;
            homeWorld = me.HomeWorld.RowId;
        }
        if (!lifestream) { busy = false; return; }
        busy = IsBusy() ?? false;
        if (goingTo != null)
        {
            var arrived = me != null && worlds?.FirstOrDefault(w => w.Id == currentWorld)?.Name == goingTo;
            if (wasBusy && !busy && me != null)
            {
                Plugin.Notifications.Push(this, arrived ? $"Arrived on {goingTo}" : "Travel finished", arrived ? "Welcome!" : "Lifestream stopped.");
                goingTo = null;
            }
            else if (!busy && (DateTime.Now - tripStarted).TotalSeconds > 30 && !wasBusy)
                goingTo = null; // Lifestream never picked it up
        }
        wasBusy = busy;
    }

    private void Go(string args, string label)
    {
        if (!GameChat.PluginCommand(("/li " + args).TrimEnd()))
        {
            Plugin.Notifications.Push(this, "Couldn't start travel", "Lifestream didn't take the command.");
            return;
        }
        goingTo = label;
        tripStarted = DateTime.Now;
        var c = Plugin.Config;
        c.TravelRecent.Remove(label);
        c.TravelRecent.Insert(0, label);
        if (c.TravelRecent.Count > 5) c.TravelRecent.RemoveAt(5);
        c.Save();
    }

    private void GoWorld(World w)
    {
        if (w.Id == currentWorld) return;
        if (w.Id == homeWorld) { GameChat.PluginCommand("/li"); goingTo = w.Name; tripStarted = DateTime.Now; return; }
        Go(w.Name, w.Name);
    }

    public override string? Badge => busy ? "…" : null;

    public override void Draw(AppRect rect)
    {
        var s = PhoneUi.Scale;
        using var scroll = ImRaii.Child("##travel", new Vector2(-1, -1), false);
        if (!lifestream)
        {
            ImGui.PushTextWrapPos();
            ImGui.TextColored(PhoneUi.TextDim, "Travel needs Lifestream. Turn it on in /xlplugins.");
            ImGui.PopTextWrapPos();
            return;
        }
        worlds ??= LoadWorlds();
        var byId = worlds.ToDictionary(w => w.Id);
        var cur = byId.GetValueOrDefault(currentWorld);
        var home = byId.GetValueOrDefault(homeWorld);

        using (var c = new Card())
        {
            c.Value("You're on", cur != null ? $"{cur.Name} · {cur.DcName}" : "-", Accent);
            if (home != null && cur != null && home.Id != cur.Id && !busy)
                if (c.Button($"Home world: {home.Name}", "Go home")) GoWorld(home);
        }

        if (busy || goingTo != null)
        {
            using var c = new Card("Travelling");
            c.Value(goingTo ?? "Lifestream is busy", $"{(int)(DateTime.Now - tripStarted).TotalSeconds}s");
            if (c.Button("Stop travelling", "Cancel", PhoneUi.WithAlpha(PhoneUi.Danger, 0.6f)))
            {
                GameChat.PluginCommand("/li stop");
                goingTo = null;
            }
        }

        if (editPoint != null) { DrawPointEditor(editPoint); return; }
        using (var c = new Card()) c.Segmented("##traveltab", new[] { "Worlds", "Places" }, ref tab);
        if (tab == 1) { DrawPlaces(); return; }

        var fav = Plugin.Config.TravelFavourites;
        var recent = Plugin.Config.TravelRecent.Where(r => worlds.Any(w => w.Name == r)).ToList();
        if (fav.Count > 0 || recent.Count > 0)
            using (var c = new Card("Favourites & recent"))
            {
                foreach (var name in fav.Concat(recent.Where(r => !fav.Contains(r))).Take(8))
                    if (worlds.FirstOrDefault(w => w.Name == name) is { } w) WorldRow(c, w, "q", cur);
            }

        ImGui.SetNextItemWidth(-1);
        ImGui.InputTextWithHint("##worldq", "Search worlds", ref query, 30);
        var q = query.Trim();
        var region = cur?.Region ?? home?.Region ?? 0;
        foreach (var dc in worlds.Where(w => region == 0 || w.Region == region).GroupBy(w => w.Dc)
                     .OrderBy(g => g.Key == cur?.Dc ? 0 : 1).ThenBy(g => g.First().DcName))
        {
            var list = dc.Where(w => q.Length == 0 || w.Name.Contains(q, StringComparison.OrdinalIgnoreCase)).ToList();
            if (list.Count == 0) continue;
            var title = dc.First().DcName + (dc.Key == cur?.Dc ? " · your data centre" : " · data-centre travel");
            ImGui.PushID((int)dc.Key);
            using (var c = new Card(title))
                foreach (var w in list) WorldRow(c, w, "w", cur);
            ImGui.PopID();
        }
        ImGui.PushTextWrapPos();
        ImGui.TextColored(PhoneUi.TextDim, "Tap a world to go there; Lifestream does the travelling. Tap the star to keep a world at the top.");
        ImGui.PopTextWrapPos();
    }

    private void WorldRow(Card c, World w, string idPrefix, World? cur)
    {
        var s = PhoneUi.Scale;
        c.Custom((pos, width) =>
        {
            var dl = ImGui.GetWindowDrawList();
            var b = ImGui.GetFrameHeight();
            var line = ImGui.GetTextLineHeight();
            var isHere = w.Id == currentWorld;
            var isHome = w.Id == homeWorld;
            var fav = Plugin.Config.TravelFavourites.Contains(w.Name);

            ImGui.SetCursorScreenPos(pos);
            if (PhoneUi.IconButton(FontAwesomeIcon.Star, $"{idPrefix}fav{w.Id}", new Vector2(b)))
            {
                if (fav) Plugin.Config.TravelFavourites.Remove(w.Name); else Plugin.Config.TravelFavourites.Add(w.Name);
                Plugin.Config.Save();
            }
            if (fav) PhoneUi.IconCentered(dl, FontAwesomeIcon.Star, pos + new Vector2(b / 2), ImGui.GetFontSize() * 0.8f, PhoneUi.U32(new Vector4(1f, 0.8f, 0.3f, 1)));

            var x = pos.X + b + 6 * s;
            var tag = isHere ? "here" : isHome ? "home" : (cur != null && w.Dc != cur.Dc ? w.DcName : string.Empty);
            dl.AddText(new Vector2(x, pos.Y + (b - line) / 2), PhoneUi.U32(isHere ? Accent : Vector4.One), w.Name);
            if (tag.Length > 0)
                dl.AddText(new Vector2(x + ImGui.CalcTextSize(w.Name).X + 8 * s, pos.Y + (b - line) / 2), PhoneUi.U32(PhoneUi.TextDim), tag);

            var bw = ImGui.CalcTextSize("Go").X + 22 * s;
            ImGui.SetCursorScreenPos(new Vector2(pos.X + width - bw, pos.Y));
            using (ImRaii.Disabled(isHere || busy))
            using (ImRaii.PushColor(ImGuiCol.Button, PhoneUi.WithAlpha(Accent, 0.45f)))
                if (ImGui.Button($"Go##{idPrefix}{w.Id}", new Vector2(bw, b))) GoWorld(w);
            return b + 2 * s;
        });
    }

    // ---- custom points ---------------------------------------------------------------------------

    private static readonly string[] Districts = { "Mist", "Lavender Beds", "Goblet", "Shirogane", "Empyreum" };
    private static readonly string[] DistrictArgs = { "mist", "lavender", "goblet", "shirogane", "empyreum" };
    private static readonly uint[] DistrictTerritories = { 339, 340, 341, 641, 979 };
    private static readonly string[] Kinds = { "Aetheryte", "House", "Lifestream" };

    private TravelPoint? editPoint;
    private bool editIsNew;

    /// <summary>The /li arguments for a point.</summary>
    private string PointArgs(TravelPoint p)
    {
        var world = p.World.Trim();
        return p.Kind switch
        {
            0 => world.Length > 0 ? $"{world}, tp {p.Place.Trim()}" : p.Place.Trim(),
            1 => $"{(world.Length > 0 ? world + " " : "")}{DistrictArgs[Math.Clamp(p.District, 0, 4)]} {p.Ward} {p.Plot}",
            _ => p.Place.Trim(),
        };
    }

    /// <summary>Fill a new point from where you're standing: world, then the house you're at or the zone's aetheryte.</summary>
    private unsafe TravelPoint Here()
    {
        var w = worlds?.FirstOrDefault(x => x.Id == currentWorld)?.Name ?? string.Empty;
        var p = new TravelPoint { World = w };
        var terr = Plugin.ClientState.TerritoryType;
        var hm = FFXIVClientStructs.FFXIV.Client.Game.HousingManager.Instance();
        var district = Array.IndexOf(DistrictTerritories, (uint)terr);
        if (hm != null && hm->GetCurrentWard() >= 0 && hm->GetCurrentPlot() >= 0)
        {
            // Inside or at a house: housing interiors are their own territories, so take the district from the outdoor zone if known.
            p.Kind = 1;
            p.District = Math.Max(0, district);
            p.Ward = hm->GetCurrentWard() + 1;
            p.Plot = hm->GetCurrentPlot() + 1;
            p.Name = $"{Districts[p.District]} W{p.Ward} P{p.Plot}";
            return p;
        }
        // No aetheryte in this zone (housing, instances...): FirstOrDefault would give an empty row that throws on use.
        var name = Plugin.DataManager.GetExcelSheet<Lumina.Excel.Sheets.Aetheryte>()
            .Where(a => a.IsAetheryte && a.Territory.RowId == terr)
            .Select(a => a.PlaceName.ValueNullable?.Name.ExtractText())
            .FirstOrDefault(n => !string.IsNullOrEmpty(n)) ?? string.Empty;
        p.Kind = 0;
        p.Place = name;
        p.Name = name.Length > 0 ? $"{name} ({w})" : w;
        return p;
    }

    private void DrawPoints()
    {
        var pts = Plugin.Config.TravelPoints;
        using (var c = new Card("My points"))
        {
            foreach (var p in pts)
            {
                ImGui.PushID(p.Id.ToString());
                c.Custom((pos, width) =>
                {
                    var b = ImGui.GetFrameHeight();
                    var dl = ImGui.GetWindowDrawList();
                    var line = ImGui.GetTextLineHeight();
                    var s = PhoneUi.Scale;
                    var bw = ImGui.CalcTextSize("Go").X + 22 * s;
                    var tw = width - bw - b - 12 * s;
                    dl.AddText(pos, PhoneUi.U32(Vector4.One), PhoneUi.Ellipsize(p.Name.Length > 0 ? p.Name : "Point", tw));
                    dl.AddText(pos + new Vector2(0, line), PhoneUi.U32(PhoneUi.TextDim), PhoneUi.Ellipsize("/li " + PointArgs(p), tw));
                    ImGui.SetCursorScreenPos(new Vector2(pos.X + width - bw - b - 6 * s, pos.Y + (line * 2 - b) / 2));
                    if (PhoneUi.IconButton(FontAwesomeIcon.Pen, "edit", new Vector2(b))) { editPoint = p; editIsNew = false; }
                    ImGui.SameLine(0, 6 * s);
                    using (ImRaii.Disabled(busy || PointArgs(p).Length == 0))
                    using (ImRaii.PushColor(ImGuiCol.Button, PhoneUi.WithAlpha(Accent, 0.45f)))
                        if (ImGui.Button("Go", new Vector2(bw, b))) Go(PointArgs(p), p.Name);
                    return line * 2 + 4 * s;
                });
                ImGui.PopID();
            }
            if (pts.Count == 0) c.Value("No points yet", string.Empty);
            if (c.Link("Save where I am", null, Accent, FontAwesomeIcon.MapMarkerAlt)) { editPoint = Here(); editIsNew = true; }
            if (c.Link("Add a point", null, null, FontAwesomeIcon.Plus)) { editPoint = new TravelPoint(); editIsNew = true; }
        }
    }

    private void DrawPointEditor(TravelPoint p)
    {
        var s = PhoneUi.Scale;
        if (PhoneUi.IconButton(FontAwesomeIcon.ChevronLeft, "ptback")) { editPoint = null; return; }
        ImGui.SameLine();
        ImGui.TextUnformatted(editIsNew ? "New point" : "Edit point");
        var name = p.Name;
        ImGui.SetNextItemWidth(-1);
        if (ImGui.InputTextWithHint("##ptname", "Name (e.g. Venue, Friend's house)", ref name, 60)) p.Name = name;
        using (var c = new Card())
        {
            var k = p.Kind;
            if (c.Segmented("Type", Kinds, ref k)) p.Kind = k;
        }
        var world = p.World;
        ImGui.SetNextItemWidth(-1);
        if (ImGui.BeginCombo("##ptworld", world.Length > 0 ? world : "The world I'm on"))
        {
            if (ImGui.Selectable("The world I'm on", world.Length == 0)) p.World = string.Empty;
            foreach (var w in worlds ?? new List<World>())
                if (ImGui.Selectable($"{w.Name}  ({w.DcName})", w.Name == world)) p.World = w.Name;
            ImGui.EndCombo();
        }
        if (p.Kind == 1)
        {
            using var c = new Card("Address");
            var d = p.District;
            ImGui.SetNextItemWidth(-1);
            if (ImGui.Combo("##ptdistrict", ref d, Districts, Districts.Length)) p.District = d;
            var ward = p.Ward; if (c.Stepper("Ward", ref ward, 1, 30)) p.Ward = ward;
            var plot = p.Plot; if (c.Stepper("Plot", ref plot, 1, 60)) p.Plot = plot;
        }
        else
        {
            var place = p.Place;
            ImGui.SetNextItemWidth(-1);
            var hint = p.Kind == 0 ? "Aetheryte or aethernet shard (e.g. Limsa Lominsa)" : "Anything after /li (e.g. an alias)";
            if (ImGui.InputTextWithHint("##ptplace", hint, ref place, 80)) p.Place = place;
        }
        ImGui.TextColored(PhoneUi.TextDim, "Runs: /li " + PointArgs(p));

        var w2 = (ImGui.GetContentRegionAvail().X - 6 * s) / 2;
        if (!editIsNew)
        {
            using (ImRaii.PushColor(ImGuiCol.Button, PhoneUi.WithAlpha(PhoneUi.Danger, 0.5f)))
                if (ImGui.Button("Delete", new Vector2(w2, 0)))
                {
                    Plugin.Config.TravelPoints.Remove(p);
                    Plugin.Config.Save();
                    editPoint = null;
                    return;
                }
        }
        else if (ImGui.Button("Cancel", new Vector2(w2, 0))) { editPoint = null; return; }
        ImGui.SameLine(0, 6 * s);
        using (ImRaii.Disabled(PointArgs(p).Length == 0))
        using (ImRaii.PushColor(ImGuiCol.Button, PhoneUi.WithAlpha(Accent, 0.6f)))
            if (ImGui.Button("Save", new Vector2(w2, 0)))
            {
                if (p.Name.Trim().Length == 0) p.Name = PointArgs(p);
                if (editIsNew) Plugin.Config.TravelPoints.Add(p);
                Plugin.Config.Save();
                editPoint = null;
            }
    }

    private void DrawPlaces()
    {
        DrawPoints();
        using (var c = new Card("Housing"))
        {
            Place(c, "Your house", "home", FontAwesomeIcon.Home);
            Place(c, "Free Company house", "fc", FontAwesomeIcon.Users);
            Place(c, "FC workshop", "ws", FontAwesomeIcon.Hammer);
            Place(c, "Apartment", "apt", FontAwesomeIcon.Building);
        }
        using (var c = new Card("Around Eorzea"))
        {
            Place(c, "Inn room", "inn", FontAwesomeIcon.Bed);
            Place(c, "Grand Company", "gc", FontAwesomeIcon.Flag);
            Place(c, "Market board (nearest)", "mb", FontAwesomeIcon.Store);
            Place(c, "Island Sanctuary", "island", FontAwesomeIcon.Umbrella);
            Place(c, "The Firmament", "firmament", FontAwesomeIcon.Cloud);
            Place(c, "Cosmic Exploration", "cosmic", FontAwesomeIcon.Moon);
        }
        ImGui.PushTextWrapPos();
        ImGui.TextColored(PhoneUi.TextDim, "These use Lifestream's own shortcuts on your current world. More in /lifestream → Help.");
        ImGui.PopTextWrapPos();
    }

    private void Place(Card c, string label, string arg, FontAwesomeIcon icon)
    {
        using (ImRaii.Disabled(busy))
            if (c.Link(label, null, null, icon)) Go(arg, label);
    }

    public float WidgetHeight => busy || goingTo != null ? 44 : 0;

    public void DrawWidget(Vector2 min, Vector2 size)
    {
        var s = PhoneUi.Scale;
        var dl = ImGui.GetWindowDrawList();
        var line = ImGui.GetTextLineHeight();
        PhoneUi.IconCentered(dl, Icon, min + new Vector2(24 * s, size.Y / 2), 16 * s, PhoneUi.U32(Accent));
        dl.AddText(min + new Vector2(44 * s, size.Y / 2 - line), PhoneUi.U32(Vector4.One), PhoneUi.Ellipsize("Travelling to " + (goingTo ?? "..."), size.X - 56 * s));
        dl.AddText(min + new Vector2(44 * s, size.Y / 2), PhoneUi.U32(PhoneUi.TextDim), $"Lifestream · {(int)(DateTime.Now - tripStarted).TotalSeconds}s");
        ImGui.SetCursorScreenPos(min);
        if (ImGui.InvisibleButton("##travelw", size)) Plugin.ShowApp(this);
    }
}
