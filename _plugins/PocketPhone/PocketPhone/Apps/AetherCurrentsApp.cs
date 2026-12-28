using System;
using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using System.Threading.Tasks;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface;
using Dalamud.Interface.Utility.Raii;
using FFXIVClientStructs.FFXIV.Client.Game;
using FFXIVClientStructs.FFXIV.Client.Game.UI;
using Lumina.Excel.Sheets;
using PocketPhone.Phone;

namespace PocketPhone.Apps;

/// <summary>
/// Aether current progress for every flying zone, read from game data and your own attunement state.
/// Field currents can be flagged on the map or walked to (vnavmesh); quest currents show the quest and its giver.
/// </summary>
public sealed class AetherCurrentsApp : PhoneApp
{
    public AetherCurrentsApp(Plugin plugin) : base(plugin) { }

    public override string Id => "aether";
    public override string Name => "Currents";
    public override FontAwesomeIcon Icon => FontAwesomeIcon.Wind;
    public override Vector4 Accent => new(0.37f, 0.85f, 0.78f, 1f);

    private static readonly string[] Expansions = { "HW", "SB", "ShB", "EW", "DT" };
    private static readonly string[] ExpansionNames = { "Heavensward", "Stormblood", "Shadowbringers", "Endwalker", "Dawntrail" };

    private sealed record Current(uint Id, bool FromQuest, uint QuestId, string Label, uint Territory, uint Map, Vector3 Pos, bool HasPos);

    private sealed class Zone
    {
        public uint SetId, Territory, Map;
        public string Name = string.Empty;
        public int Expansion; // index into Expansions
        public List<Current> Field = new();
        public List<Current> Quests = new();
        public int Total => Field.Count + Quests.Count;
        // Refreshed from the game every couple of seconds.
        public int Done;
        public bool Complete;
        public HashSet<uint> Unlocked = new();
        public HashSet<uint> QuestsDone = new();
    }

    private Task? loading;
    private string loadError = string.Empty;
    private List<Zone> zones = new();
    private Dictionary<uint, Zone> byTerritory = new();

    private int tab = -1;
    private bool notDoneOnly;
    private Zone? selected;
    private double lastRefresh = -10;
    private bool firstRefresh = true;

    /// <summary>Currents still missing in the zone you are standing in (0 when done or not a flying zone).</summary>
    public int LeftHere { get; private set; }

    public override string? Badge => LeftHere > 0 ? LeftHere.ToString() : null;

    public override void OnOpened() => loading ??= Task.Run(Load);
    public override void OnClosed() => selected = null;

    private void Load()
    {
        try
        {
            var data = Plugin.DataManager;
            var currents = data.GetExcelSheet<AetherCurrent>();
            var levels = data.GetExcelSheet<Level>();

            // Field currents are event objects whose data points at the AetherCurrent row; their Level row has the position.
            var eobjForCurrent = new Dictionary<uint, uint>();
            foreach (var e in data.GetExcelSheet<EObj>())
            {
                var d = e.Data.RowId;
                if (d != 0 && currents.HasRow(d) && !eobjForCurrent.ContainsKey(d)) eobjForCurrent[d] = e.RowId;
            }
            var levelForEObj = new Dictionary<uint, Level>();
            foreach (var l in levels)
                if (l.Type == 45 && !levelForEObj.ContainsKey(l.Object.RowId)) levelForEObj[l.Object.RowId] = l;

            var list = new List<Zone>();
            foreach (var set in data.GetExcelSheet<AetherCurrentCompFlgSet>())
            {
                if (set.Territory.RowId == 0 || set.Territory.ValueNullable is not { } terr) continue;
                var zone = new Zone
                {
                    SetId = set.RowId,
                    Territory = terr.RowId,
                    Map = terr.Map.RowId,
                    Name = terr.PlaceName.ValueNullable?.Name.ExtractText() ?? $"Zone {terr.RowId}",
                    // Mor Dhona's single quest current came with Heavensward.
                    Expansion = Math.Clamp((int)terr.ExVersion.RowId - 1, 0, Expansions.Length - 1),
                };
                var fieldNo = 0;
                foreach (var c in set.AetherCurrents)
                {
                    if (c.RowId == 0 || !currents.TryGetRow(c.RowId, out var ac)) continue;
                    if (ac.Quest.RowId != 0 && ac.Quest.ValueNullable is { } q)
                    {
                        var giver = q.IssuerLocation.ValueNullable;
                        zone.Quests.Add(new Current(c.RowId, true, q.RowId, q.Name.ExtractText(),
                            giver?.Territory.RowId ?? 0, giver?.Map.RowId ?? 0,
                            giver is { } g ? new Vector3(g.X, g.Y, g.Z) : Vector3.Zero, giver != null));
                    }
                    else
                    {
                        fieldNo++;
                        var has = eobjForCurrent.TryGetValue(c.RowId, out var eo) && levelForEObj.TryGetValue(eo, out _);
                        var lvl = has ? levelForEObj[eo] : default;
                        zone.Field.Add(new Current(c.RowId, false, 0, $"Current {fieldNo}",
                            has ? lvl.Territory.RowId : zone.Territory, has ? lvl.Map.RowId : zone.Map,
                            has ? new Vector3(lvl.X, lvl.Y, lvl.Z) : Vector3.Zero, has));
                    }
                }
                if (zone.Total > 0) list.Add(zone);
            }
            byTerritory = list.ToDictionary(z => z.Territory, z => z);
            zones = list;
        }
        catch (Exception e)
        {
            loadError = e.Message;
            Plugin.Log.Error(e, "Currents: could not read game data");
        }
    }

    public override void Update()
    {
        var now = Environment.TickCount64 / 1000.0;
        if (now - lastRefresh < 2.0) return;
        lastRefresh = now;
        if (loading == null) { loading = Task.Run(Load); return; }
        if (!loading.IsCompleted || !Plugin.ClientState.IsLoggedIn) return;
        RefreshState();
    }

    private unsafe void RefreshState()
    {
        var ps = PlayerState.Instance();
        if (ps == null) return;
        foreach (var z in zones)
        {
            var wasComplete = z.Complete;
            z.Unlocked.Clear();
            z.QuestsDone.Clear();
            foreach (var c in z.Field.Concat(z.Quests))
                if (ps->IsAetherCurrentUnlocked(c.Id)) z.Unlocked.Add(c.Id);
            foreach (var c in z.Quests)
                if (QuestManager.IsQuestComplete(c.QuestId)) z.QuestsDone.Add(c.Id);
            z.Done = z.Unlocked.Count;
            z.Complete = ps->IsAetherCurrentZoneComplete(z.SetId) || z.Done >= z.Total;
            if (!firstRefresh && z.Complete && !wasComplete)
                Plugin.Notifications.Push(this, $"Flying unlocked in {z.Name}!", $"All {z.Total} aether currents attuned");
        }
        firstRefresh = false;
        LeftHere = byTerritory.TryGetValue(Plugin.ClientState.TerritoryType, out var here) && !here.Complete ? here.Total - here.Done : 0;
    }

    // ---- Drawing ---------------------------------------------------------------------------------

    public override void Draw(AppRect rect)
    {
        if (loading is { IsCompleted: false } || loading == null)
        {
            ImGui.TextColored(PhoneUi.TextDim, "Reading aether currents...");
            return;
        }
        if (loadError.Length > 0)
        {
            ImGui.TextColored(PhoneUi.Danger, "Could not read aether current data:");
            ImGui.TextWrapped(loadError);
            return;
        }
        if (firstRefresh) RefreshState();

        using var scroll = ImRaii.Child("##currents", new Vector2(-1, -1), false);
        if (selected != null) DrawZone(selected);
        else DrawList();
    }

    private void DrawList()
    {
        var s = PhoneUi.Scale;
        if (tab < 0)
            tab = byTerritory.TryGetValue(Plugin.ClientState.TerritoryType, out var here) ? here.Expansion : Expansions.Length - 1;

        var group = zones.Where(z => z.Expansion == tab).ToList();
        var flying = group.Count(z => z.Complete);
        var left = group.Sum(z => z.Total - z.Done);

        using (var card = new Card())
        {
            card.Custom((pos, w) =>
            {
                var dl = ImGui.GetWindowDrawList();
                var d = 52 * s;
                Ring(dl, pos + new Vector2(d / 2), d / 2, group.Sum(z => z.Done), Math.Max(1, group.Sum(z => z.Total)), 5 * s);
                var x = pos.X + d + 14 * s;
                var lh = ImGui.GetTextLineHeight();
                dl.AddText(new Vector2(x, pos.Y + d / 2 - lh * 1.5f), PhoneUi.U32(PhoneUi.TextDim), ExpansionNames[tab]);
                dl.AddText(new Vector2(x, pos.Y + d / 2 - lh * 0.5f), PhoneUi.U32(Vector4.One), $"{flying} of {group.Count} zones flying");
                dl.AddText(new Vector2(x, pos.Y + d / 2 + lh * 0.5f), PhoneUi.U32(PhoneUi.TextDim), left == 0 ? "All currents attuned" : $"{left} currents to go");
                return d;
            });
            card.Segmented("", Expansions, ref tab);
            card.Toggle("Only zones not done", ref notDoneOnly);
        }

        using (var card = new Card())
        {
            var shown = notDoneOnly ? group.Where(z => !z.Complete).ToList() : group;
            if (shown.Count == 0) card.Value("Every zone here is done", string.Empty);
            foreach (var z in shown)
                if (ZoneRow(card, z)) selected = z;
        }
    }

    private bool ZoneRow(Card card, Zone z)
    {
        var s = PhoneUi.Scale;
        var clicked = false;
        card.Custom((pos, w) =>
        {
            var d = 36 * s;
            var dl = ImGui.GetWindowDrawList();
            ImGui.SetCursorScreenPos(pos - new Vector2(4 * s));
            clicked = ImGui.InvisibleButton($"##zone{z.SetId}", new Vector2(w + 8 * s, d + 8 * s));
            if (ImGui.IsItemHovered()) dl.AddRectFilled(pos - new Vector2(8 * s, 6 * s), pos + new Vector2(w + 8 * s, d + 6 * s), PhoneUi.U32(new Vector4(1, 1, 1, 0.05f)), 8 * s);
            Ring(dl, pos + new Vector2(d / 2), d / 2, z.Done, z.Total, 4 * s);
            var x = pos.X + d + 12 * s;
            var lh = ImGui.GetTextLineHeight();
            dl.AddText(new Vector2(x, pos.Y + d / 2 - lh), PhoneUi.U32(Vector4.One), PhoneUi.Ellipsize(z.Name, w - d - 40 * s));
            var here = Plugin.ClientState.TerritoryType == z.Territory;
            var sub = z.Complete ? "Flying unlocked" : $"{z.Total - z.Done} left" + (here ? " - you're here" : string.Empty);
            dl.AddText(new Vector2(x, pos.Y + d / 2), PhoneUi.U32(z.Complete ? new Vector4(0.45f, 0.85f, 0.55f, 1) : PhoneUi.TextDim), sub);
            PhoneUi.IconCentered(dl, FontAwesomeIcon.ChevronRight, new Vector2(pos.X + w - 4 * s, pos.Y + d / 2), ImGui.GetFontSize() * 0.75f, PhoneUi.U32(PhoneUi.TextDim));
            return d;
        });
        return clicked;
    }

    private void DrawZone(Zone z)
    {
        var s = PhoneUi.Scale;
        var here = Plugin.ClientState.TerritoryType == z.Territory;
        var player = Navigation.PlayerPosition;

        using (ImRaii.PushColor(ImGuiCol.Button, new Vector4(1, 1, 1, 0.12f)))
            if (ImGui.Button("All zones", new Vector2(ImGui.GetContentRegionAvail().X, 0))) { selected = null; return; }
        ImGui.Spacing();

        var missingField = z.Field.Where(c => !z.Unlocked.Contains(c.Id) && c.HasPos).ToList();
        using (var card = new Card())
        {
            card.Custom((pos, w) =>
            {
                var dl = ImGui.GetWindowDrawList();
                var d = 46 * s;
                Ring(dl, pos + new Vector2(d / 2), d / 2, z.Done, z.Total, 5 * s);
                var x = pos.X + d + 12 * s;
                var lh = ImGui.GetTextLineHeight();
                dl.AddText(new Vector2(x, pos.Y + d / 2 - lh), PhoneUi.U32(Vector4.One), PhoneUi.Ellipsize(z.Name, w - d - 12 * s));
                var sub = z.Complete ? "Flying unlocked" : $"{z.Total - z.Done} left to fly" + (here ? " - you're here" : string.Empty);
                dl.AddText(new Vector2(x, pos.Y + d / 2), PhoneUi.U32(PhoneUi.TextDim), sub);
                return d;
            });
            if (missingField.Count > 0 && card.Button("Nearest missing", "Flag"))
            {
                var from = here && player is { } p ? p : missingField[0].Pos;
                var near = missingField.OrderBy(c => Vector3.Distance(c.Pos, from)).First();
                Navigation.Flag(near.Territory, near.Map, near.Pos);
            }
            if (!z.Complete && missingField.Count > 0 && Navigation.NearestAetheryte(z.Territory, (here && player is { } pp ? missingField.OrderBy(c => Vector3.Distance(c.Pos, pp)).First() : missingField[0]).Pos) is { } ae)
            {
                if (card.Button($"Teleport closer##tp", PhoneUi.Ellipsize(ae.Name, 120 * s)))
                    Navigation.Teleport(ae.Id);
            }
        }

        var leftField = z.Field.Count(c => !z.Unlocked.Contains(c.Id));
        ImGui.SetCursorPosX(ImGui.GetCursorPosX() + 12 * s);
        ImGui.TextColored(PhoneUi.TextDim, $"FIELD CURRENTS - {leftField} OF {z.Field.Count} LEFT");
        using (var card = new Card())
        {
            if (z.Field.Count == 0) card.Value("None in this zone", string.Empty);
            foreach (var c in z.Field) CurrentRow(card, c, z.Unlocked.Contains(c.Id), here, player, walk: true);
        }

        var leftQuest = z.Quests.Count(c => !z.Unlocked.Contains(c.Id));
        ImGui.SetCursorPosX(ImGui.GetCursorPosX() + 12 * s);
        ImGui.TextColored(PhoneUi.TextDim, $"FROM QUESTS - {leftQuest} OF {z.Quests.Count} LEFT");
        using (var card = new Card())
        {
            foreach (var c in z.Quests) CurrentRow(card, c, z.Unlocked.Contains(c.Id) || z.QuestsDone.Contains(c.Id), here, player, walk: false);
        }
    }

    private void CurrentRow(Card card, Current c, bool done, bool here, Vector3? player, bool walk)
    {
        var s = PhoneUi.Scale;
        card.Custom((pos, w) =>
        {
            var dl = ImGui.GetWindowDrawList();
            var lh = ImGui.GetTextLineHeight();
            var h = lh * 2 + 2 * s;
            var b = ImGui.GetFrameHeight();
            var canWalk = walk && here && c.HasPos && Navigation.CanWalk;
            var buttons = done ? 0 : (c.HasPos ? 1 : 0) + (canWalk ? 1 : 0);
            var textW = w - buttons * (b + 6 * s) - 6 * s;

            dl.AddText(pos, PhoneUi.U32(done ? PhoneUi.TextDim : Vector4.One), PhoneUi.Ellipsize(c.Label, done ? w - 70 * s : textW));
            string sub;
            if (!c.HasPos) sub = c.FromQuest ? "Quest giver location unknown" : "Position unknown";
            else
            {
                var mc = Navigation.ToMapCoords(c.Pos, c.Map);
                sub = (c.FromQuest ? "Giver at " : string.Empty) + $"X {mc.X:0.0} Y {mc.Y:0.0}";
                if (!c.FromQuest && here && player is { } p) sub += $" - {Vector3.Distance(p, c.Pos):0} y";
            }
            dl.AddText(pos + new Vector2(0, lh + 2 * s), PhoneUi.U32(PhoneUi.TextDim), PhoneUi.Ellipsize(sub, done ? w - 70 * s : textW));

            if (done)
            {
                var label = c.FromQuest ? "Done" : "Got it";
                var tw = ImGui.CalcTextSize(label).X;
                dl.AddText(new Vector2(pos.X + w - tw, pos.Y + (h - lh) / 2), PhoneUi.U32(new Vector4(0.45f, 0.85f, 0.55f, 1)), label);
                return h;
            }
            var x = pos.X + w - b;
            var y = pos.Y + (h - b) / 2;
            using var col = ImRaii.PushColor(ImGuiCol.Button, PhoneUi.WithAlpha(Accent, 0.30f))
                .Push(ImGuiCol.ButtonHovered, PhoneUi.WithAlpha(Accent, 0.50f))
                .Push(ImGuiCol.Text, Accent);
            if (canWalk)
            {
                ImGui.SetCursorScreenPos(new Vector2(x, y));
                if (PhoneUi.IconButton(FontAwesomeIcon.Walking, $"walk{c.Id}", new Vector2(b))) Navigation.WalkTo(c.Pos);
                if (ImGui.IsItemHovered()) ImGui.SetTooltip("Walk there (vnavmesh)");
                x -= b + 6 * s;
            }
            if (c.HasPos)
            {
                ImGui.SetCursorScreenPos(new Vector2(x, y));
                if (PhoneUi.IconButton(FontAwesomeIcon.MapMarkerAlt, $"flag{c.Id}", new Vector2(b))) Navigation.Flag(c.Territory, c.Map, c.Pos);
                if (ImGui.IsItemHovered()) ImGui.SetTooltip(c.FromQuest ? "Flag the quest giver" : "Flag on map");
            }
            return h;
        });
    }

    /// <summary>Progress ring: a faint track, an accent arc, and the count (or a tick when complete) in the middle.</summary>
    private void Ring(ImDrawListPtr dl, Vector2 c, float r, int done, int total, float thick)
    {
        var complete = done >= total;
        var col = complete ? new Vector4(0.45f, 0.85f, 0.55f, 1) : Accent;
        var rr = r - thick / 2;
        dl.AddCircle(c, rr, PhoneUi.U32(new Vector4(1, 1, 1, 0.12f)), 48, thick);
        if (done > 0)
        {
            dl.PathArcTo(c, rr, -MathF.PI / 2, -MathF.PI / 2 + MathF.Tau * Math.Clamp(done / (float)total, 0, 1), 48);
            dl.PathStroke(PhoneUi.U32(col), ImDrawFlags.None, thick);
        }
        if (complete) PhoneUi.IconCentered(dl, FontAwesomeIcon.Check, c, r * 0.8f, PhoneUi.U32(col));
        else PhoneUi.TextCentered(dl, $"{done}/{total}", c, Math.Max(9f * PhoneUi.Scale, r * 0.62f), PhoneUi.U32(Vector4.One));
    }
}
