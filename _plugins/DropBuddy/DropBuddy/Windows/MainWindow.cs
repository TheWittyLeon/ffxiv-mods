using System;
using System.Linq;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface.Textures;
using Dalamud.Interface.Utility;
using Dalamud.Interface.Utility.Raii;
using Dalamud.Interface.Windowing;
using DropBuddy.Data;
using DropBuddy.Farming;
using DropBuddy.Ipc;

namespace DropBuddy.Windows;

public sealed class MainWindow : Window
{
    private readonly Plugin plugin;
    private string query = string.Empty;
    private bool focusSettings;
    private int addGoal = 10;

    public static uint SelectedItem { get; private set; }

    public MainWindow(Plugin plugin) : base("DropBuddy##main")
    {
        this.plugin = plugin;
        SizeConstraints = new WindowSizeConstraints { MinimumSize = new Vector2(620, 420), MaximumSize = new Vector2(4000, 4000) };
        Size = new Vector2(820, 560);
        SizeCondition = ImGuiCond.FirstUseEver;
    }

    public void Search(string text)
    {
        query = text;
        var exact = plugin.Db.SearchableItems.FirstOrDefault(i => i.Name.Equals(text, StringComparison.OrdinalIgnoreCase))
                    ?? plugin.Db.SearchableItems.FirstOrDefault(i => i.Name.Contains(text, StringComparison.OrdinalIgnoreCase));
        if (exact != null) SelectedItem = exact.Id;
    }

    public void OpenSettings()
    {
        IsOpen = true;
        focusSettings = true;
    }

    public override void Draw()
    {
        DrawStatusBar();
        using var tabs = ImRaii.TabBar("##tabs");
        if (!tabs) return;

        using (var t = ImRaii.TabItem("Find drops"))
            if (t) DrawFind();
        using (var t = ImRaii.TabItem("Farm list"))
            if (t) DrawFarmList();
        using (var t = ImRaii.TabItem("Loot log"))
            if (t) DrawLog();
        var flags = focusSettings ? ImGuiTabItemFlags.SetSelected : ImGuiTabItemFlags.None;
        using (var t = ImRaii.TabItem("Settings", flags))
        {
            focusSettings = false;
            if (t) DrawSettings();
        }
    }

    // ------------------------------------------------------------------ status

    private void DrawStatusBar()
    {
        var f = plugin.Farmer;
        var color = f.Running ? new Vector4(0.4f, 1f, 0.5f, 1f) : new Vector4(0.7f, 0.7f, 0.7f, 1f);
        ImGui.TextColored(color, f.Running ? $"{(f.FarmMode ? "Auto-farm" : "Travel")}: {f.Status}" : "Idle");
        if (f.Running)
        {
            ImGui.SameLine();
            if (ImGui.SmallButton("Stop")) f.Stop("Stopped.");
        }
        ImGui.SameLine(ImGui.GetContentRegionAvail().X - 370 * ImGuiHelpers.GlobalScale);
        Dep("Lifestream", Lifestream.Available);
        ImGui.SameLine();
        Dep("vnavmesh", Vnavmesh.Available);
        ImGui.SameLine();
        Dep("BossMod", BossMod.Available);
        ImGui.SameLine();
        Dep("Wrath", Wrath.Available);
        if (GameHelpers.LastAction.Length > 0)
            ImGui.TextDisabled($"Last action: {GameHelpers.LastAction}");
        if (!string.IsNullOrEmpty(plugin.Db.LoadError))
            ImGui.TextColored(new Vector4(1, 0.4f, 0.4f, 1), plugin.Db.LoadError);
        ImGui.Separator();
    }

    private static void Dep(string name, bool ok)
        => ImGui.TextColored(ok ? new Vector4(0.4f, 1f, 0.5f, 1f) : new Vector4(1f, 0.5f, 0.4f, 1f), ok ? $"{name} ✓" : $"{name} ✗");

    // ------------------------------------------------------------------ find

    private void DrawFind()
    {
        ImGui.SetNextItemWidth(260 * ImGuiHelpers.GlobalScale);
        ImGui.InputTextWithHint("##q", $"Search {plugin.Db.SearchableItems.Count} droppable items...", ref query, 100);

        var avail = ImGui.GetContentRegionAvail();
        using (var left = ImRaii.Child("##items", new Vector2(260 * ImGuiHelpers.GlobalScale, avail.Y), true))
        {
            if (left)
            {
                var shown = 0;
                foreach (var it in plugin.Db.SearchableItems)
                {
                    if (query.Length > 0 && !it.Name.Contains(query, StringComparison.OrdinalIgnoreCase)) continue;
                    if (++shown > 300) { ImGui.TextDisabled("Keep typing to narrow the list..."); break; }
                    Icon(it.Icon, 20);
                    ImGui.SameLine();
                    if (ImGui.Selectable($"{it.Name}##{it.Id}", SelectedItem == it.Id))
                        SelectedItem = it.Id;
                }
            }
        }

        ImGui.SameLine();
        using var right = ImRaii.Child("##mobs", Vector2.Zero, true);
        if (!right) return;
        if (SelectedItem == 0)
        {
            ImGui.TextWrapped("Pick an item on the left to see which mobs drop it and where they spawn. Mobs that drop it are circled in green when they're near you.");
            return;
        }
        DrawItemDetail(SelectedItem);
    }

    private static void Icon(uint iconId, float size)
    {
        var tex = Plugin.TextureProvider.GetFromGameIcon(new GameIconLookup(iconId)).GetWrapOrEmpty();
        ImGui.Image(tex.Handle, new Vector2(size, size) * ImGuiHelpers.GlobalScale);
    }

    private void DrawItemDetail(uint itemId)
    {
        var name = plugin.Db.ItemName(itemId);
        ImGui.TextUnformatted(name);
        ImGui.SameLine();
        ImGui.TextDisabled($"(you have {GameHelpers.CountItem(itemId)})");

        var entry = plugin.Config.FarmList.FirstOrDefault(e => e.ItemId == itemId);
        if (entry == null)
        {
            ImGui.SetNextItemWidth(80 * ImGuiHelpers.GlobalScale);
            ImGui.InputInt("##goal", ref addGoal, 1, 10);
            addGoal = Math.Max(1, addGoal);
            ImGui.SameLine();
            if (ImGui.Button("Add to farm list"))
            {
                plugin.Config.FarmList.Add(new FarmEntry { ItemId = itemId, Goal = addGoal });
                plugin.Config.Save();
            }
        }
        else
        {
            ImGui.TextDisabled($"On your farm list (goal {entry.Goal}).");
        }
        ImGui.Separator();

        var mobs = plugin.Db.MobsForItem(itemId).ToList();
        using var table = ImRaii.Table("##mobtable", 5, ImGuiTableFlags.RowBg | ImGuiTableFlags.BordersInnerH | ImGuiTableFlags.ScrollY | ImGuiTableFlags.Resizable);
        if (!table) return;
        ImGui.TableSetupColumn("Mob", ImGuiTableColumnFlags.WidthStretch, 1.3f);
        ImGui.TableSetupColumn("Lv", ImGuiTableColumnFlags.WidthFixed, 40 * ImGuiHelpers.GlobalScale);
        ImGui.TableSetupColumn("Where", ImGuiTableColumnFlags.WidthStretch, 1.5f);
        ImGui.TableSetupColumn("Spawns", ImGuiTableColumnFlags.WidthFixed, 55 * ImGuiHelpers.GlobalScale);
        ImGui.TableSetupColumn("##act", ImGuiTableColumnFlags.WidthFixed, 250 * ImGuiHelpers.GlobalScale);
        ImGui.TableSetupScrollFreeze(0, 1);
        ImGui.TableHeadersRow();

        foreach (var mob in mobs)
        {
            using var id = ImRaii.PushId((int)mob.NameId);
            var spawns = mob.Spawns.Where(s => plugin.Config.ShowFateSpawns || !s.Fate || s.Learned).ToList();
            var zones = spawns.Select(s => s.Territory).Where(t => t != 0).Distinct().Select(GameHelpers.TerritoryName).ToList();
            if (zones.Count == 0) zones = mob.PlaceNames.Select(GameHelpers.PlaceName).ToList();

            ImGui.TableNextRow();
            ImGui.TableNextColumn();
            ImGui.TextUnformatted(mob.Name);
            if (mob.Spawns.Any(s => s.Fate) && spawns.Count == 0)
            {
                ImGui.SameLine();
                ImGui.TextDisabled("(FATE)");
            }
            ImGui.TableNextColumn();
            ImGui.TextUnformatted(mob.Level);
            ImGui.TableNextColumn();
            ImGui.TextWrapped(zones.Count > 0 ? string.Join(", ", zones) : "unknown");
            ImGui.TableNextColumn();
            ImGui.TextUnformatted(spawns.Count.ToString());
            if (spawns.Any(s => s.Learned))
            {
                ImGui.SameLine();
                ImGui.TextDisabled("*");
                if (ImGui.IsItemHovered()) ImGui.SetTooltip("Includes spawns you saw yourself.");
            }
            ImGui.TableNextColumn();

            var best = BestSpawn(spawns);
            using (ImRaii.Disabled(best == null))
            {
                if (ImGui.SmallButton("Flag") && best != null) FlagMap(best);
                if (ImGui.IsItemHovered()) ImGui.SetTooltip("Open the map with a flag on the nearest spawn.");
                ImGui.SameLine();
                if (ImGui.SmallButton("Go") && best != null)
                {
                    FlagMap(best);
                    plugin.Farmer.GoTo(mob, best);
                }
                if (ImGui.IsItemHovered()) ImGui.SetTooltip("Teleport to the closest aetheryte and walk to the spawn.");
            }
            ImGui.SameLine();
            MobButtons(mob);
            if (best == null && mob.PlaceNames.Count > 0)
            {
                ImGui.SameLine();
                if (ImGui.SmallButton("Teleport"))
                {
                    var terr = mob.PlaceNames.SelectMany(GameHelpers.TerritoriesForPlaceName).FirstOrDefault();
                    var a = terr == 0 ? null : GameHelpers.ClosestAetheryte(terr, null);
                    if (a != null)
                    {
                        if (!(plugin.Config.UseLifestream && Lifestream.Available ? Lifestream.Teleport(a.Id) : GameHelpers.TeleportDirect(a.Id)))
                            Plugin.ChatGui.PrintError($"[DropBuddy] Couldn't teleport to {a.Name}.");
                    }
                    else Plugin.ChatGui.PrintError("[DropBuddy] No aetheryte found for that zone (it may be a dungeon).");
                }
            }
        }
    }

    internal static SpawnPoint? BestSpawn(System.Collections.Generic.List<SpawnPoint> spawns)
    {
        if (spawns.Count == 0) return null;
        var here = Plugin.ClientState.TerritoryType;
        var player = Plugin.ObjectTable.LocalPlayer;
        var local = spawns.Where(s => s.Territory == here).ToList();
        if (local.Count > 0 && player != null)
            return local.OrderBy(s => GameHelpers.Flat(s.World ?? GameHelpers.MapToWorld(s.Map, s.MapX, s.MapY), player.Position)).First();
        var zone = spawns.Where(s => s.Territory != 0).GroupBy(s => s.Territory).OrderByDescending(g => g.Count()).FirstOrDefault();
        return zone?.First() ?? spawns[0];
    }

    internal static void FlagMap(SpawnPoint s)
    {
        var map = s.Map != 0 ? s.Map : GameHelpers.DefaultMap(s.Territory);
        var world = s.World ?? GameHelpers.MapToWorld(map, s.MapX, s.MapY);
        if (float.IsNaN(world.Y)) world.Y = 0;
        Plugin.GameGui.OpenMapWithMapLink(s.Territory, map, world);
    }

    // ------------------------------------------------------------------ farm list

    private void DrawFarmList()
    {
        var f = plugin.Farmer;
        using (ImRaii.Disabled(f.Running && f.FarmMode))
        {
            if (ImGui.Button("Start auto-farm")) f.StartFarming();
        }
        ImGui.SameLine();
        using (ImRaii.Disabled(!f.Running))
        {
            if (ImGui.Button("Stop")) f.Stop("Stopped.");
        }
        ImGui.SameLine();
        ImGui.TextDisabled("(experimental, see Settings)");
        if (f.Running && f.FarmMode)
        {
            ImGui.TextUnformatted($"Zone: {GameHelpers.TerritoryName(f.PlanTerritory)}   Target: {(f.CurrentTargetName.Length > 0 ? f.CurrentTargetName : "-")}   Kills this session: {plugin.Kills.Kills}   Unstuck: {f.StuckEvents}");
        }
        ImGui.Separator();
        DrawMobGoals();
        ImGui.Separator();

        if (plugin.Config.FarmList.Count == 0)
        {
            ImGui.TextWrapped("Your farm list is empty. Find an item in \"Find drops\" and add it with a goal.");
            return;
        }

        using var table = ImRaii.Table("##farm", 5, ImGuiTableFlags.RowBg | ImGuiTableFlags.BordersInnerH);
        if (!table) return;
        ImGui.TableSetupColumn("On", ImGuiTableColumnFlags.WidthFixed, 30 * ImGuiHelpers.GlobalScale);
        ImGui.TableSetupColumn("Item", ImGuiTableColumnFlags.WidthStretch);
        ImGui.TableSetupColumn("Have / goal", ImGuiTableColumnFlags.WidthFixed, 160 * ImGuiHelpers.GlobalScale);
        ImGui.TableSetupColumn("Progress", ImGuiTableColumnFlags.WidthFixed, 140 * ImGuiHelpers.GlobalScale);
        ImGui.TableSetupColumn("##x", ImGuiTableColumnFlags.WidthFixed, 60 * ImGuiHelpers.GlobalScale);
        ImGui.TableHeadersRow();

        FarmEntry? remove = null;
        foreach (var e in plugin.Config.FarmList)
        {
            using var id = ImRaii.PushId((int)e.ItemId);
            var have = GameHelpers.CountItem(e.ItemId);
            ImGui.TableNextRow();
            ImGui.TableNextColumn();
            var en = e.Enabled;
            if (ImGui.Checkbox("##en", ref en)) { e.Enabled = en; plugin.Config.Save(); }
            ImGui.TableNextColumn();
            if (ImGui.Selectable(plugin.Db.ItemName(e.ItemId))) SelectedItem = e.ItemId;
            ImGui.TableNextColumn();
            ImGui.TextUnformatted($"{have} /");
            ImGui.SameLine();
            ImGui.SetNextItemWidth(90 * ImGuiHelpers.GlobalScale);
            var goal = e.Goal;
            if (ImGui.InputInt("##g", ref goal, 1, 10)) { e.Goal = Math.Max(1, goal); plugin.Config.Save(); }
            ImGui.TableNextColumn();
            ImGui.ProgressBar(Math.Clamp(have / (float)e.Goal, 0f, 1f), new Vector2(-1, 0), have >= e.Goal ? "Done" : $"{have}/{e.Goal}");
            ImGui.TableNextColumn();
            if (ImGui.SmallButton("Remove")) remove = e;
        }
        if (remove != null)
        {
            plugin.Config.FarmList.Remove(remove);
            plugin.Config.Save();
        }
    }

    // ------------------------------------------------------------------ mob goals and marks

    private string mobQuery = string.Empty;
    private int mobGoalInput = 10;

    /// <summary>Mark (find on screen) and "kill N" buttons for one mob.</summary>
    private void MobButtons(MobInfo mob)
    {
        var marked = plugin.Config.MarkedMobs.Contains(mob.NameId);
        if (ImGui.SmallButton(marked ? "Unmark" : "Mark")) plugin.ToggleMark(mob.NameId);
        if (ImGui.IsItemHovered()) ImGui.SetTooltip(marked ? "Stop showing this mob" : "Circle this mob on screen, show an arrow when it's out of view, and flag its nearest spawn on the map");
        ImGui.SameLine();
        var goal = plugin.Config.MobGoals.FirstOrDefault(g => g.NameId == mob.NameId);
        using (ImRaii.Disabled(goal != null))
            if (ImGui.SmallButton(goal != null ? $"Goal {goal.Killed}/{goal.Goal}" : "Kill goal")) plugin.AddMobGoal(mob.NameId, mobGoalInput);
        if (ImGui.IsItemHovered() && goal == null) ImGui.SetTooltip($"Add \"kill {mobGoalInput}\" to your farm list (change the number on the Farm list tab)");
    }

    private void DrawMobGoals()
    {
        ImGui.TextUnformatted("Kill goals");
        ImGui.SameLine();
        ImGui.TextDisabled("(a kill counts when the mob you have targeted dies)");
        ImGui.SetNextItemWidth(200 * ImGuiHelpers.GlobalScale);
        ImGui.InputTextWithHint("##mobq", "Find a mob by name...", ref mobQuery, 64);
        ImGui.SameLine();
        ImGui.SetNextItemWidth(90 * ImGuiHelpers.GlobalScale);
        if (ImGui.InputInt("kills##mobn", ref mobGoalInput, 1, 10)) mobGoalInput = Math.Clamp(mobGoalInput, 1, 99999);
        if (mobQuery.Trim().Length >= 2)
            foreach (var mob in plugin.SearchMobs(mobQuery, 8))
            {
                using var id = ImRaii.PushId((int)mob.NameId + 100000);
                ImGui.TextUnformatted($"{mob.Name}  ");
                ImGui.SameLine();
                ImGui.TextDisabled($"Lv {mob.Level} · {(mob.Spawns.Count > 0 ? $"{mob.Spawns.Count} spawn points" : "no known spawn yet: go near one and it will be remembered")}");
                ImGui.SameLine();
                MobButtons(mob);
            }

        MobGoal? remove = null;
        foreach (var g in plugin.Config.MobGoals)
        {
            using var id = ImRaii.PushId((int)g.NameId);
            var en = g.Enabled;
            if (ImGui.Checkbox("##mgen", ref en)) { g.Enabled = en; plugin.Config.Save(); }
            ImGui.SameLine();
            var m = plugin.Db.EnsureMob(g.NameId);
            ImGui.TextUnformatted(m?.Name ?? $"#{g.NameId}");
            ImGui.SameLine(260 * ImGuiHelpers.GlobalScale);
            ImGui.ProgressBar(Math.Clamp(g.Killed / (float)g.Goal, 0f, 1f), new Vector2(140 * ImGuiHelpers.GlobalScale, 0), g.Killed >= g.Goal ? "Done" : $"{g.Killed}/{g.Goal}");
            ImGui.SameLine();
            ImGui.SetNextItemWidth(90 * ImGuiHelpers.GlobalScale);
            var goal = g.Goal;
            if (ImGui.InputInt("##mgg", ref goal, 1, 10)) { g.Goal = Math.Max(1, goal); plugin.Config.Save(); }
            ImGui.SameLine();
            if (ImGui.SmallButton("Reset")) { g.Killed = 0; plugin.Config.Save(); }
            ImGui.SameLine();
            using (ImRaii.Disabled(plugin.Farmer.Running))
                if (ImGui.SmallButton("Hunt")) plugin.Farmer.StartHunting(g.NameId, g.Goal, restartCount: false);
            if (ImGui.IsItemHovered()) ImGui.SetTooltip("Farm just this mob until the goal");
            ImGui.SameLine();
            if (m != null) MobButtonsMarkOnly(m);
            ImGui.SameLine();
            if (ImGui.SmallButton("Remove")) remove = g;
        }
        if (remove != null) { plugin.Config.MobGoals.Remove(remove); plugin.Config.Save(); }
    }

    private void MobButtonsMarkOnly(MobInfo mob)
    {
        var marked = plugin.Config.MarkedMobs.Contains(mob.NameId);
        if (ImGui.SmallButton(marked ? "Unmark" : "Mark")) plugin.ToggleMark(mob.NameId);
    }

    // ------------------------------------------------------------------ loot log

    private void DrawLog()
    {
        ImGui.TextWrapped($"Kills this session: {plugin.Kills.Kills}. Learned so far: {plugin.Db.LearnedDropCount} drops and {plugin.Db.LearnedSpawnCount} spawn points (saved in learned.json in the plugin's config folder).");
        ImGui.Separator();
        if (plugin.Kills.RecentLog.Count == 0)
            ImGui.TextDisabled("Kill something you have targeted and the items it drops show up here.");
        foreach (var line in plugin.Kills.RecentLog)
            ImGui.TextUnformatted(line);
    }

    // ------------------------------------------------------------------ settings

    private void DrawSettings()
    {
        var c = plugin.Config;
        var changed = false;

        ImGui.TextUnformatted("Travel");
        changed |= Check("Teleport with Lifestream (falls back to the game's teleport)", c.UseLifestream, v => c.UseLifestream = v);
        changed |= Check("Mount up for long walks", c.UseMount, v => c.UseMount = v);
        changed |= Check("Fly when mounted (zone must allow flying)", c.FlyWhenPossible, v => c.FlyWhenPossible = v);
        changed |= Slider("Mount if farther than (yalms)", c.MountDistance, 20, 200, v => c.MountDistance = v);

        ImGui.Separator();
        ImGui.TextUnformatted("Data");
        changed |= Check("Circle wanted mobs on screen", c.HighlightMobs, v => c.HighlightMobs = v);
        changed |= Check("Learn drops from my kills", c.LearnDrops, v => c.LearnDrops = v);
        changed |= Check("Learn spawn points from mobs I see", c.LearnSpawns, v => c.LearnSpawns = v);
        changed |= Check("Include FATE-only spawns", c.ShowFateSpawns, v => c.ShowFateSpawns = v);

        ImGui.Separator();
        ImGui.TextUnformatted("Auto-farm (experimental)");
        ImGui.TextWrapped("Auto-farm teleports, walks between spawn points with vnavmesh, targets wanted mobs (anything attacking you first) and closes in. Pick who does the fighting below. With BossMod AI mode, vnavmesh does the travelling and BossMod only moves you during fights, where it also dodges. Botting is against the game's terms, so use it at your own risk and stay at the keyboard.");
        ImGui.SetNextItemWidth(260 * ImGuiHelpers.GlobalScale);
        var modes = new[] { "Nothing (auto-attack only)", "WrathCombo auto-rotation", "BossMod preset (rotation only)", "BossMod AI mode + preset (moves and dodges)" };
        var mode = (int)c.CombatMode;
        if (ImGui.Combo("Who fights", ref mode, modes, modes.Length)) { c.CombatMode = (CombatMode)mode; changed = true; }
        if (c.CombatMode is CombatMode.BossModAI or CombatMode.BossModPreset)
        {
            var preset = c.BossModPreset;
            ImGui.SetNextItemWidth(220 * ImGuiHelpers.GlobalScale);
            if (ImGui.InputTextWithHint("BossMod preset", "VBM Default", ref preset, 64)) { c.BossModPreset = preset; changed = true; }
        }
        changed |= Slider("Attack range (3 melee, 20-25 ranged/caster)", c.AttackRange, 2, 25, v => c.AttackRange = v);
        changed |= Slider("Look for targets within (yalms)", c.ScanRadius, 15, 400, v => c.ScanRadius = v);
        if (ImGui.IsItemHovered()) ImGui.SetTooltip("The game only loads mobs within roughly 100 yalms of you, so higher values can't see further than that. They just stop anything in view from being ignored.");
        changed |= Check("Auto-attack if the rotation plugin doesn't start the fight", c.AutoAttackFallback, v => c.AutoAttackFallback = v);
        changed |= Check("Stop when every goal is reached", c.StopWhenGoalsDone, v => c.StopWhenGoalsDone = v);
        changed |= Check("Join FATEs (level sync) before fighting their mobs", c.SyncFates, v => c.SyncFates = v);
        if (ImGui.IsItemHovered()) ImGui.SetTooltip("Off: mobs that belong to a FATE are left alone unless they attack you.");
        var sets = GameHelpers.CombatGearsets();
        var current = c.CombatGearset == 0 ? "Keep my job (best combat set if I'm on a crafter/gatherer)"
            : sets.FirstOrDefault(x => x.Number == c.CombatGearset).Label ?? $"Gearset {c.CombatGearset} (not found)";
        ImGui.SetNextItemWidth(320 * ImGuiHelpers.GlobalScale);
        if (ImGui.BeginCombo("Farm with", current))
        {
            if (ImGui.Selectable("Keep my job (best combat set if I'm on a crafter/gatherer)", c.CombatGearset == 0)) { c.CombatGearset = 0; changed = true; }
            foreach (var (num, label) in sets)
                if (ImGui.Selectable(label, c.CombatGearset == num)) { c.CombatGearset = num; changed = true; }
            ImGui.EndCombo();
        }
        if (ImGui.IsItemHovered()) ImGui.SetTooltip("The job auto-farm changes to when it starts. Your rotation plugin needs to support that job.");

        if (changed) c.Save();
    }

    private static bool Check(string label, bool value, Action<bool> set)
    {
        if (!ImGui.Checkbox(label, ref value)) return false;
        set(value);
        return true;
    }

    private static bool Slider(string label, float value, float min, float max, Action<float> set)
    {
        ImGui.SetNextItemWidth(220 * ImGuiHelpers.GlobalScale);
        if (!ImGui.SliderFloat(label, ref value, min, max, "%.0f")) return false;
        set(value);
        return true;
    }
}
