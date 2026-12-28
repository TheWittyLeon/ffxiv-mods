using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Threading.Tasks;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface;
using Dalamud.Interface.Textures;
using Dalamud.Interface.Utility.Raii;
using Lumina.Excel.Sheets;
using PocketPhone.Phone;

namespace PocketPhone.Apps;

/// <summary>Look up which mobs drop an item (data shared with DropBuddy) and flag them on the map.</summary>
public sealed class DropsApp : PhoneApp
{
    public DropsApp(Plugin plugin) : base(plugin) { }

    public override string Id => "drops";
    public override string Name => "Drops";
    public override FontAwesomeIcon Icon => FontAwesomeIcon.Paw;
    public override Vector4 Accent => new(0.30f, 0.78f, 0.45f, 1f);

    private sealed record ItemRow(uint Id, string Name, uint Icon);
    private sealed record Spawn(uint Territory, uint Map, float X, float Y, bool Fate);
    private sealed class Mob
    {
        public uint NameId;
        public string Name = string.Empty;
        public string Level = string.Empty;
        public List<string> Zones = new();
        public List<Spawn> Spawns = new();
    }

    private sealed class RawFile
    {
        [JsonPropertyName("mobs")] public Dictionary<string, RawMob> Mobs { get; set; } = new();
        [JsonPropertyName("items")] public Dictionary<string, List<uint>> Items { get; set; } = new();
    }

    private sealed class RawMob
    {
        [JsonPropertyName("l")] public string L { get; set; } = string.Empty;
        [JsonPropertyName("z")] public List<uint> Z { get; set; } = new();
        [JsonPropertyName("p")] public List<List<float>> P { get; set; } = new();
    }

    private Task? loading;
    private string loadError = string.Empty;
    private List<ItemRow> items = new();
    private Dictionary<uint, List<uint>> itemToMobs = new();
    private Dictionary<uint, Mob> mobs = new();

    private string query = string.Empty;
    private List<ItemRow> results = new();
    private string lastQuery = "\0";
    private ItemRow? selected;

    public override void OnOpened()
    {
        loading ??= Task.Run(Load);
    }

    public override void OnClosed() => selected = null;

    private void Load()
    {
        try
        {
            var dir = Plugin.PluginInterface.AssemblyLocation.Directory?.FullName ?? ".";
            var raw = JsonSerializer.Deserialize<RawFile>(File.ReadAllText(Path.Combine(dir, "drops.json"))) ?? new RawFile();
            var maps = Plugin.DataManager.GetExcelSheet<Map>();
            var places = Plugin.DataManager.GetExcelSheet<PlaceName>();
            var names = Plugin.DataManager.GetExcelSheet<BNpcName>();
            var itemSheet = Plugin.DataManager.GetExcelSheet<Item>();

            var m = new Dictionary<uint, Mob>();
            foreach (var (key, rm) in raw.Mobs)
            {
                if (!uint.TryParse(key, out var id)) continue;
                var mob = new Mob
                {
                    NameId = id,
                    Level = rm.L,
                    Name = names.TryGetRow(id, out var n) ? Capitalize(n.Singular.ExtractText()) : $"Mob #{id}",
                };
                foreach (var z in rm.Z)
                    if (places.TryGetRow(z, out var pn) && pn.Name.ExtractText() is { Length: > 0 } zn && !mob.Zones.Contains(zn))
                        mob.Zones.Add(zn);
                foreach (var p in rm.P)
                {
                    if (p.Count < 3) continue;
                    var mapId = (uint)p[0];
                    if (!maps.TryGetRow(mapId, out var map)) continue;
                    mob.Spawns.Add(new Spawn(map.TerritoryType.RowId, mapId, p[1], p[2], p.Count > 3 && p[3] > 0));
                    if (mob.Zones.Count == 0 && map.PlaceName.ValueNullable?.Name.ExtractText() is { Length: > 0 } mz)
                        mob.Zones.Add(mz);
                }
                m[id] = mob;
            }

            var i2m = new Dictionary<uint, List<uint>>();
            var list = new List<ItemRow>();
            foreach (var (key, mobIds) in raw.Items)
            {
                if (!uint.TryParse(key, out var itemId) || !itemSheet.TryGetRow(itemId, out var it)) continue;
                var name = it.Name.ExtractText();
                if (name.Length == 0) continue;
                i2m[itemId] = mobIds.Where(m.ContainsKey).Distinct().ToList();
                list.Add(new ItemRow(itemId, name, it.Icon));
            }
            list.Sort((a, b) => string.Compare(a.Name, b.Name, StringComparison.OrdinalIgnoreCase));

            mobs = m;
            itemToMobs = i2m;
            items = list;
        }
        catch (Exception e)
        {
            loadError = e.Message;
            Plugin.Log.Error(e, "Drops: could not load drops.json");
        }
    }

    private static string Capitalize(string s) =>
        string.Join(' ', s.Split(' ').Select(w => w.Length > 0 && char.IsLower(w[0]) && w is not ("of" or "the" or "and") ? char.ToUpper(w[0]) + w[1..] : w));

    public override void Draw(AppRect rect)
    {
        var s = PhoneUi.Scale;
        if (loading is { IsCompleted: false })
        {
            ImGui.TextColored(PhoneUi.TextDim, "Loading drop data...");
            return;
        }
        if (loadError.Length > 0)
        {
            ImGui.TextColored(PhoneUi.Danger, "Could not load drop data:");
            ImGui.TextWrapped(loadError);
            return;
        }

        if (selected != null)
        {
            DrawItem(selected, s);
            return;
        }

        ImGui.SetNextItemWidth(-1);
        ImGui.InputTextWithHint("##q", $"Search {items.Count} items", ref query, 100);
        if (query != lastQuery)
        {
            lastQuery = query;
            var q = query.Trim();
            results = q.Length < 2
                ? new List<ItemRow>()
                : items.Where(i => i.Name.Contains(q, StringComparison.OrdinalIgnoreCase))
                    .OrderBy(i => i.Name.StartsWith(q, StringComparison.OrdinalIgnoreCase) ? 0 : 1)
                    .Take(60).ToList();
        }
        ImGui.Spacing();

        using var list = ImRaii.Child("##results", new Vector2(-1, -1), false);
        if (query.Trim().Length < 2)
        {
            ImGui.PushTextWrapPos();
            ImGui.TextColored(PhoneUi.TextDim, "Type an item name to see which mobs drop it and where they spawn.");
            ImGui.PopTextWrapPos();
            return;
        }
        using var card = new Card();
        if (results.Count == 0) card.Value("No drops found", string.Empty);
        foreach (var it in results)
        {
            var count = itemToMobs.TryGetValue(it.Id, out var ms) ? ms.Count : 0;
            if (card.Link($"{it.Name}##{it.Id}", count == 1 ? "1 mob" : $"{count} mobs"))
                { selected = it; dropBuddyNote = string.Empty; }
        }
    }

    private int dropBuddyGoal = 10;
    private string dropBuddyNote = string.Empty;

    private void DrawItem(ItemRow item, float s)
    {
        // Header with icon and name.
        var icon = Plugin.TextureProvider.GetFromGameIcon(new GameIconLookup(item.Icon)).GetWrapOrEmpty();
        var sz = 40 * s;
        ImGui.Image(icon.Handle, new Vector2(sz));
        ImGui.SameLine();
        var y = ImGui.GetCursorPosY();
        ImGui.PushTextWrapPos();
        ImGui.SetCursorPosY(y + (sz - ImGui.GetTextLineHeight()) / 2);
        ImGui.TextUnformatted(item.Name);
        ImGui.PopTextWrapPos();
        ImGui.Spacing();

        var hasDropBuddy = Plugin.CommandManager.Commands.ContainsKey("/dropbuddy");
        var spacing = ImGui.GetStyle().ItemSpacing.X;
        var w = hasDropBuddy ? (ImGui.GetContentRegionAvail().X - spacing) / 2 : ImGui.GetContentRegionAvail().X;
        using (ImRaii.PushColor(ImGuiCol.Button, new Vector4(1, 1, 1, 0.12f)))
            if (ImGui.Button("Back to search", new Vector2(w, 0))) { selected = null; return; }
        if (hasDropBuddy)
        {
            ImGui.SameLine();
            if (ImGui.Button("Open in DropBuddy", new Vector2(w, 0)))
                Plugin.CommandManager.ProcessCommand("/dropbuddy " + item.Name);

            // Add straight to DropBuddy's farm list.
            var full = ImGui.GetContentRegionAvail().X;
            ImGui.SetNextItemWidth(full * 0.38f);
            ImGui.InputInt("##dbgoal", ref dropBuddyGoal, 1, 10);
            dropBuddyGoal = Math.Clamp(dropBuddyGoal, 1, 9999);
            ImGui.SameLine();
            using (ImRaii.PushColor(ImGuiCol.Button, PhoneUi.WithAlpha(Accent, 0.6f)))
            {
                if (ImGui.Button("Add to DropBuddy list", new Vector2(ImGui.GetContentRegionAvail().X, 0)))
                {
                    try
                    {
                        dropBuddyNote = Plugin.PluginInterface.GetIpcSubscriber<uint, int, bool>("DropBuddy.AddToFarmList").InvokeFunc(item.Id, dropBuddyGoal)
                            ? $"Added {item.Name} x{dropBuddyGoal}."
                            : "DropBuddy doesn't know this item.";
                    }
                    catch (Exception e)
                    {
                        dropBuddyNote = "DropBuddy needs updating to add items from here.";
                        Plugin.Log.Debug(e, "DropBuddy.AddToFarmList failed");
                    }
                }
            }
            if (dropBuddyNote.Length > 0) ImGui.TextColored(PhoneUi.TextDim, dropBuddyNote);
        }
        ImGui.Spacing();

        using var list = ImRaii.Child("##mobs", new Vector2(-1, -1), false);
        var mobIds = itemToMobs.TryGetValue(item.Id, out var ids) ? ids : new List<uint>();
        if (mobIds.Count == 0)
        {
            ImGui.TextColored(PhoneUi.TextDim, "No mob data for this item.");
            return;
        }
        foreach (var id in mobIds)
        {
            var mob = mobs[id];
            using var card = new Card();
            card.Value(mob.Name, mob.Level.Length > 0 ? $"Lv {mob.Level}" : string.Empty, Accent);
            var zone = mob.Zones.Count > 0 ? string.Join(", ", mob.Zones.Take(2)) : "Unknown zone";
            var spawn = mob.Spawns.FirstOrDefault(sp => !sp.Fate) ?? mob.Spawns.FirstOrDefault();
            if (spawn != null)
            {
                var where = $"({spawn.X:0.0}, {spawn.Y:0.0})";
                if (card.Link($"{zone}##{id}", spawn.Fate ? "FATE " + where : where, null, FontAwesomeIcon.MapMarkerAlt))
                    Flag(spawn);
            }
            else card.Value(zone, "no spawn data");
        }
    }

    private static void Flag(Spawn sp) => Navigation.FlagMapCoords(sp.Territory, sp.Map, sp.X, sp.Y);
}
