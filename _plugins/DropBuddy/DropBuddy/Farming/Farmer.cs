using System;
using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using Dalamud.Game.ClientState.Objects.Enums;
using Dalamud.Game.ClientState.Objects.SubKinds;
using Dalamud.Game.ClientState.Objects.Types;
using DropBuddy.Data;
using DropBuddy.Ipc;

namespace DropBuddy.Farming;

public enum FarmState
{
    Idle,
    Teleporting,
    Traveling,
    Searching,
    Engaging,
    Fighting,
    Looting,
}

/// <summary>
/// Travel to a mob's spawn (manual "Go") or run the experimental auto-farm loop:
/// teleport, walk between spawn points, pick a target, close in, let the rotation plugin fight, repeat.
/// </summary>
public sealed class Farmer
{
    private readonly Plugin plugin;

    public FarmState State { get; private set; } = FarmState.Idle;
    public bool FarmMode { get; private set; }
    private string status = "Idle";

    /// <summary>What the farmer is doing; every change is also written to /xllog so problems can be traced.</summary>
    public string Status
    {
        get => status;
        private set
        {
            if (value == status) return;
            status = value;
            Plugin.Log.Information($"[{State}] {value}");
        }
    }
    public uint PlanTerritory { get; private set; }
    public string CurrentTargetName { get; private set; } = string.Empty;

    private readonly HashSet<uint> targetNames = new();
    private readonly List<Vector3> points = new();
    private readonly HashSet<int> visited = new();
    private readonly Dictionary<ulong, DateTime> blacklist = new();

    // stuck detection
    private Vector3 stuckSample = new(float.NaN);
    private DateTime nextStuckSample = DateTime.MinValue;
    private int stuckSeconds;
    private int unstickTries;
    public int StuckEvents { get; private set; }

    private DateTime stateSince = DateTime.UtcNow;
    private DateTime stateEntered = DateTime.UtcNow; // never moved back, unlike stateSince
    private int repaths, lastPick = -1;
    private DateTime nextAction = DateTime.MinValue;
    private ulong targetId;
    private Vector3 lastMoveDest = new(float.NaN);
    private int teleportTries;
    private string? previousPreset;
    private bool presetApplied;
    private int mountAttempts;
    private int dismountAttempts;

    public IReadOnlyCollection<uint> TargetNames => targetNames;
    public bool Running => State != FarmState.Idle;

    /// <summary>Raised when farming or travel stops with a reason (for the PocketPhone banner).</summary>
    public event Action<string>? Stopped;

    public Farmer(Plugin plugin) => this.plugin = plugin;

    // ------------------------------------------------------------------ public commands

    /// <summary>Travel to a spawn point of one mob (no fighting).</summary>
    public void GoTo(MobInfo mob, SpawnPoint? spawn = null)
    {
        Stop(null);
        FarmMode = false;
        targetNames.Clear();
        targetNames.Add(mob.NameId);
        var spawns = UsableSpawns(mob).ToList();
        if (spawn != null)
        {
            spawns = mob.Spawns.Where(s => s.Territory == spawn.Territory).ToList();
            PlanTerritory = spawn.Territory;
        }
        else
        {
            PlanTerritory = PickTerritory(spawns);
        }

        if (PlanTerritory == 0)
        {
            Plugin.ChatGui.PrintError($"[DropBuddy] No known spawn location for {mob.Name}.");
            return;
        }

        BuildPoints(spawns.Where(s => s.Territory == PlanTerritory), spawn);
        BeginTravel();
    }

    /// <summary>When set, farm only this one item (PocketPhone's farm list), not the whole DropBuddy list.</summary>
    private FarmEntry? only;

    private IEnumerable<FarmEntry> Entries() => onlyMob != null ? Array.Empty<FarmEntry>() : only != null ? new[] { only } : plugin.Config.FarmList.Where(e => e.Enabled);

    /// <summary>When set, hunt only this mob to its kill goal.</summary>
    private MobGoal? onlyMob;

    private IEnumerable<MobGoal> MobEntries() => onlyMob != null ? new[] { onlyMob } : only != null ? Array.Empty<MobGoal>() : plugin.Config.MobGoals.Where(g => g.Enabled);

    private IEnumerable<MobInfo> OpenMobGoals()
        => MobEntries().Where(g => g.Killed < g.Goal).Select(g => plugin.Db.Mobs.GetValueOrDefault(g.NameId)).Where(m => m != null)!;

    /// <summary>Kill a number of one mob (adds or updates its goal; the count starts from 0).</summary>
    public bool StartHunting(uint nameId, int count, bool restartCount = true)
    {
        if (plugin.Db.EnsureMob(nameId) is not { } huntMob) return false;
        if (!huntMob.Spawns.Any(s => s.Territory != 0))
        {
            Plugin.ChatGui.PrintError($"[DropBuddy] No known spawn for {huntMob.Name} yet: go near one and it will be remembered, then Hunt can take you there.");
            return false;
        }
        var g = plugin.Config.MobGoals.FirstOrDefault(x => x.NameId == nameId);
        if (g == null) { g = new MobGoal { NameId = nameId }; plugin.Config.MobGoals.Add(g); }
        g.Goal = Math.Clamp(count, 1, 99999);
        if (restartCount || g.Killed >= g.Goal) g.Killed = 0;
        g.Enabled = true;
        plugin.Config.Save();
        Stop(null);
        onlyMob = g;
        announcedDone.Clear();
        if (!PlanFarm()) { onlyMob = null; return false; }
        FarmMode = true;
        StartFighting();
        return Running;
    }

    /// <summary>Counts a kill towards a mob goal (from KillTracker: the mob you had targeted died).</summary>
    public void OnKill(uint nameId)
    {
        var g = plugin.Config.MobGoals.FirstOrDefault(x => x.NameId == nameId && x.Enabled && x.Killed < x.Goal);
        if (g == null) return;
        g.Killed++;
        plugin.Config.Save();
        var name = plugin.Db.EnsureMob(nameId) is { } m ? m.Name : $"#{nameId}";
        if (g.Killed >= g.Goal) Plugin.ChatGui.Print($"[DropBuddy] {name}: {g.Killed}/{g.Goal} killed, goal reached.");
        GoalProgress?.Invoke(name, g.Killed, g.Goal);
    }

    /// <summary>Raised on each counted kill of a mob goal (name, killed, goal).</summary>
    public event Action<string, int, int>? GoalProgress;

    /// <summary>Farm just one item to a goal, leaving DropBuddy's own list alone.</summary>
    public void StartFarmingOnly(uint itemId, int goal)
    {
        StartFarming(new FarmEntry { ItemId = itemId, Goal = Math.Clamp(goal, 1, 99999) });
    }

    /// <summary>Start the auto-farm loop for the enabled farm list entries.</summary>
    public void StartFarming() => StartFarming(null);

    private void StartFarming(FarmEntry? single)
    {
        Stop(null);
        only = single;
        announcedDone.Clear();
        if (!PlanFarm())
            return;
        FarmMode = true;
        StartFighting();
    }

    private void StartFighting()
    {

        // Crafter or gatherer on? Put on a combat gearset first, and give the game a moment before the rotation plugin starts.
        var wanted = plugin.Config.CombatGearset;
        if (GameHelpers.OnCrafterOrGatherer() || (wanted > 0 && GameHelpers.CurrentGearset() != wanted))
        {
            var job = GameHelpers.EquipCombatGearset(plugin.Config.CombatGearset);
            if (job == null)
            {
                Stop("You're on a crafter or gatherer and I couldn't find a combat gearset to change to.");
                return;
            }
            Plugin.ChatGui.Print($"[DropBuddy] Changing to {job} to fight.");
            helperStartAt = DateTime.UtcNow.AddSeconds(2.5);
        }
        else StartCombatHelper();
        BeginTravel();
        if (helperStartAt != DateTime.MaxValue) nextAction = DateTime.UtcNow.AddSeconds(2.5);
    }

    public void Stop(string? reason)
    {
        only = null;
        onlyMob = null;
        if (State == FarmState.Idle && reason == null) return;
        helperStartAt = DateTime.MaxValue;
        Vnavmesh.Stop();
        StopCombatHelper();
        SetState(FarmState.Idle, reason ?? "Stopped");
        if (reason != null)
        {
            Plugin.ChatGui.Print($"[DropBuddy] {reason}");
            Stopped?.Invoke(reason);
        }
        FarmMode = false;
        targetId = 0;
        CurrentTargetName = string.Empty;
    }

    // ------------------------------------------------------------------ combat helper plugins

    private bool aiActive;
    private DateTime helperStartAt = DateTime.MaxValue;

    private void StartCombatHelper()
    {
        var c = plugin.Config;
        switch (c.CombatMode)
        {
            case CombatMode.Wrath:
                if (!Wrath.Available || !Wrath.TakeControl())
                    Plugin.ChatGui.PrintError("[DropBuddy] WrathCombo isn't loaded or didn't accept control (check IPC control in Wrath's settings).");
                break;
            case CombatMode.BossModAI:
            case CombatMode.BossModPreset:
                if (!BossMod.Available)
                {
                    Plugin.ChatGui.PrintError("[DropBuddy] BossMod isn't loaded, so nothing will fight for you.");
                    break;
                }
                var name = string.IsNullOrWhiteSpace(c.BossModPreset) ? "VBM Default" : c.BossModPreset;
                previousPreset = BossMod.GetActive();
                if (c.CombatMode == CombatMode.BossModAI)
                {
                    aiActive = BossMod.AIEnable(name);
                    BossMod.PauseMovement(true); // vnavmesh drives until we're in the fight
                    presetApplied = aiActive;
                }
                else
                {
                    presetApplied = BossMod.SetActive(name);
                }
                if (!presetApplied)
                    Plugin.ChatGui.PrintError($"[DropBuddy] BossMod preset \"{name}\" not found. Check the name in BossMod's autorotation presets.");
                break;
            default:
                Plugin.ChatGui.Print("[DropBuddy] No combat plugin selected, so I can only auto-attack.");
                break;
        }
    }

    private void StopCombatHelper()
    {
        Wrath.Release();
        if (aiActive)
        {
            BossMod.PauseMovement(false);
            BossMod.AIDisable();
            aiActive = false;
        }
        if (presetApplied)
        {
            if (!string.IsNullOrEmpty(previousPreset)) BossMod.SetActive(previousPreset);
            else BossMod.ClearActive();
            presetApplied = false;
        }
    }

    // ------------------------------------------------------------------ planning

    private IEnumerable<SpawnPoint> UsableSpawns(MobInfo mob)
        => mob.Spawns.Where(s => s.Territory != 0 && (plugin.Config.ShowFateSpawns || !s.Fate || s.Learned));

    private uint PickTerritory(List<SpawnPoint> spawns)
    {
        if (spawns.Count == 0) return 0;
        var here = Plugin.ClientState.TerritoryType;
        if (spawns.Any(s => s.Territory == here)) return here;
        return spawns.GroupBy(s => s.Territory).OrderByDescending(g => g.Count()).First().Key;
    }

    private bool PlanFarm()
    {
        var open = Entries().Where(e => GameHelpers.CountItem(e.ItemId) < e.Goal).ToList();
        var openMobs = OpenMobGoals().ToList();
        if (open.Count == 0 && openMobs.Count == 0)
        {
            Plugin.ChatGui.Print("[DropBuddy] Nothing to farm: every enabled entry has reached its goal.");
            return false;
        }

        var playerLevel = Plugin.PlayerState.Level;
        var candidates = open
            .SelectMany(e => plugin.Db.MobsForItem(e.ItemId))
            .Concat(openMobs)
            .DistinctBy(m => m.NameId)
            .ToList();
        var spawnsByMob = candidates.ToDictionary(m => m.NameId, m => UsableSpawns(m).ToList());

        var here = Plugin.ClientState.TerritoryType;
        uint terr = 0;
        if (spawnsByMob.Values.Any(l => l.Any(s => s.Territory == here)))
            terr = here;
        else
        {
            // Zone with the most spawn points of mobs we can fight (level <= ours + 2).
            terr = candidates
                .Where(m => string.IsNullOrWhiteSpace(m.Level) || DropDatabase.ParseLevel(m.Level) <= playerLevel + 2)
                .SelectMany(m => spawnsByMob[m.NameId])
                .GroupBy(s => s.Territory)
                .OrderByDescending(g => g.Count())
                .Select(g => g.Key)
                .FirstOrDefault();
        }

        if (terr == 0)
        {
            Plugin.ChatGui.PrintError("[DropBuddy] No known spawn points for the mobs on your farm list (or they are above your level).");
            return false;
        }

        PlanTerritory = terr;
        targetNames.Clear();
        foreach (var m in candidates.Where(m => spawnsByMob[m.NameId].Any(s => s.Territory == terr)))
            targetNames.Add(m.NameId);
        BuildPoints(candidates.SelectMany(m => spawnsByMob[m.NameId]).Where(s => s.Territory == terr), null);
        return true;
    }

    private void BuildPoints(IEnumerable<SpawnPoint> spawns, SpawnPoint? first)
    {
        points.Clear();
        visited.Clear();
        var list = spawns.ToList();
        if (first != null) list.Insert(0, first);
        foreach (var s in list)
        {
            var w = s.World ?? GameHelpers.MapToWorld(s.Map, s.MapX, s.MapY);
            if (float.IsNaN(w.X)) continue;
            if (points.Any(p => GameHelpers.Flat(p, w) < 25f)) continue; // cluster nearby points
            points.Add(w);
        }
    }

    // ------------------------------------------------------------------ main loop

    private void SetState(FarmState s, string status)
    {
        // BossMod AI moves you itself: let it only while fighting, vnavmesh drives the rest of the time.
        if (aiActive && (s == FarmState.Fighting) != (State == FarmState.Fighting))
            BossMod.PauseMovement(s != FarmState.Fighting);
        State = s;
        stateEntered = DateTime.UtcNow;
        repaths = 0;
        lastPick = -1;
        Status = status;
        stateSince = DateTime.UtcNow;
    }

    private double InState => (DateTime.UtcNow - stateSince).TotalSeconds;

    private void BeginTravel()
    {
        teleportTries = 0;
        mountAttempts = 0;
        if (Plugin.ClientState.TerritoryType == PlanTerritory)
            SetState(FarmMode ? FarmState.Searching : FarmState.Traveling, "Heading to spawn");
        else
            SetState(FarmState.Teleporting, $"Teleporting to {GameHelpers.TerritoryName(PlanTerritory)}");
    }

    public void Update()
    {
        if (State == FarmState.Idle) return;
        var player = Plugin.ObjectTable.LocalPlayer;
        if (player == null) return;
        if (player.IsDead)
        {
            Stop("You died, auto-farm stopped.");
            return;
        }
        if (DateTime.UtcNow < nextAction) return;
        nextAction = DateTime.UtcNow.AddMilliseconds(150);
        // Left the zone mid-farm (duty pop, manual teleport, death warp): don't keep hunting the old zone's points.
        if (State is not FarmState.Teleporting && PlanTerritory != 0 && Plugin.ClientState.TerritoryType != PlanTerritory
            && !GameHelpers.Busy)
        {
            Stop("You left the farming zone, so I stopped.");
            return;
        }
        if (DateTime.UtcNow >= helperStartAt)
        {
            helperStartAt = DateTime.MaxValue;
            if (GameHelpers.OnCrafterOrGatherer()) { Stop("Couldn't change to a combat job."); return; }
            StartCombatHelper();
        }
        if (GameHelpers.Mounted) mountAttempts = 0; // a mount that worked doesn't count against the retry limit

        if (CheckStuck(player)) return;

        switch (State)
        {
            case FarmState.Teleporting: TickTeleport(); break;
            case FarmState.Traveling: TickTravel(player); break;
            case FarmState.Searching: TickSearch(player); break;
            case FarmState.Engaging: TickEngage(player); break;
            case FarmState.Fighting: TickFight(player); break;
            case FarmState.Looting: TickLoot(); break;
        }
    }

    private void TickTeleport()
    {
        if (GameHelpers.Busy || (Lifestream.Available && Lifestream.IsBusy)) return;
        if (Plugin.ClientState.TerritoryType == PlanTerritory)
        {
            SetState(FarmMode ? FarmState.Searching : FarmState.Traveling, "Arrived, waiting for navmesh");
            nextAction = DateTime.UtcNow.AddSeconds(2);
            return;
        }

        if (teleportTries > 0 && InState < 12) return; // a teleport is probably casting
        if (teleportTries >= 3)
        {
            Stop("Teleport failed three times. Is the aetheryte attuned?");
            return;
        }

        if (GameHelpers.InCombat) return;
        var aeth = GameHelpers.ClosestAetheryte(PlanTerritory, points.Count > 0 ? points[0] : null);
        if (aeth == null)
        {
            Stop($"No aetheryte found in {GameHelpers.TerritoryName(PlanTerritory)}.");
            return;
        }

        var ok = plugin.Config.UseLifestream && Lifestream.Available
            ? Lifestream.Teleport(aeth.Id)
            : GameHelpers.TeleportDirect(aeth.Id);
        teleportTries++;
        GameHelpers.NoteTeleport(aeth.Name, ok);
        stateSince = DateTime.UtcNow;
        Status = ok ? $"Teleporting to {aeth.Name}" : $"Teleport to {aeth.Name} refused, retrying";
    }

    /// <summary>
    /// Notices when vnavmesh is pushing us into a wall or a rock: jump and re-path,
    /// then give up on that destination if it keeps happening. Returns true when it acted this tick.
    /// </summary>
    private bool CheckStuck(IGameObject player)
    {
        var moving = State is FarmState.Traveling or FarmState.Searching or FarmState.Engaging && Vnavmesh.IsRunning;
        if (!moving || GameHelpers.Casting)
        {
            stuckSeconds = 0;
            stuckSample = new Vector3(float.NaN);
            return false;
        }
        if (DateTime.UtcNow < nextStuckSample) return false;
        nextStuckSample = DateTime.UtcNow.AddSeconds(1);

        var moved = float.IsNaN(stuckSample.X) ? 99f : Vector3.Distance(stuckSample, player.Position);
        stuckSample = player.Position;
        stuckSeconds = moved < 0.8f ? stuckSeconds + 1 : 0;
        if (moved >= 0.8f && unstickTries > 0 && stuckSeconds == 0) unstickTries = 0;
        if (stuckSeconds < 3) return false;

        StuckEvents++;
        stuckSeconds = 0;
        unstickTries++;
        Plugin.Log.Debug($"DropBuddy: stuck in {State}, try {unstickTries}");

        if (unstickTries <= 2)
        {
            // Hop and ask vnavmesh for a fresh path; the state tick re-issues the move.
            Vnavmesh.Stop();
            GameHelpers.Jump();
            Status = "Stuck, jumping and re-pathing";
            nextAction = DateTime.UtcNow.AddSeconds(0.8);
            return true;
        }

        // Still stuck: drop this destination.
        unstickTries = 0;
        Vnavmesh.Stop();
        switch (State)
        {
            case FarmState.Engaging when targetId != 0:
                blacklist[targetId] = DateTime.UtcNow.AddMinutes(2);
                targetId = 0;
                SetState(FarmState.Searching, "Couldn't path to that target, skipping it");
                break;
            case FarmState.Searching:
                var near = Enumerable.Range(0, points.Count).OrderBy(i => GameHelpers.Flat(points[i], lastMoveDest)).FirstOrDefault();
                if (points.Count > 0) visited.Add(near);
                Status = "Couldn't reach that spawn point, trying the next one";
                break;
            case FarmState.Traveling:
                Stop("Got stuck on the way. The map is flagged, take it from here.");
                break;
        }
        return true;
    }

    private bool MoveTo(Vector3 dest, float range)
    {
        if (!Vnavmesh.Available)
        {
            Stop("vnavmesh isn't loaded, so I can't walk. The map is flagged instead.");
            return false;
        }
        if (!Vnavmesh.IsReady) { Status = "Waiting for navmesh to build"; return false; }

        var player = Plugin.ObjectTable.LocalPlayer!;
        var dist = GameHelpers.Flat(player.Position, dest);
        if (plugin.Config.UseMount && mountAttempts < 2 && !GameHelpers.Mounted && !GameHelpers.InCombat && dist > plugin.Config.MountDistance)
        {
            mountAttempts++; // after two tries this run, just walk
            if (GameHelpers.MountRoulette())
            {
                nextAction = DateTime.UtcNow.AddSeconds(2.5);
                return false;
            }
        }

        if (float.IsNaN(dest.Y) || Math.Abs(dest.Y - player.Position.Y) > 500)
            dest = Vnavmesh.NearestPoint(new Vector3(dest.X, player.Position.Y, dest.Z), 10f, 2000f) ?? new Vector3(dest.X, player.Position.Y, dest.Z);

        var fly = plugin.Config.FlyWhenPossible && GameHelpers.Mounted && GameHelpers.CanFlyHere();
        lastMoveDest = dest;
        return Vnavmesh.MoveCloseTo(dest, fly, range);
    }

    private void TickTravel(IGameObject player)
    {
        if (points.Count == 0)
        {
            Stop("Arrived in the zone. No exact spawn points known, look around!");
            return;
        }
        var dest = points[0];
        var flat = GameHelpers.Flat(player.Position, dest);
        if (flat < 8f)
        {
            Stop("Arrived at the spawn area.");
            return;
        }
        if (!Vnavmesh.Busy && InState > 1)
        {
            if (++repaths > 8)
            {
                Stop("Couldn't find a path to the spawn area.");
                return;
            }
            MoveTo(dest, 5f);
            stateSince = DateTime.UtcNow;
            Status = $"Walking to spawn ({flat:0} y)";
        }
    }

    private bool ValidTarget(IBattleNpc b, IGameObject player)
    {
        if (b.IsDead || !b.IsTargetable || b.CurrentHp == 0) return false;
        if (b.BattleNpcKind != BattleNpcSubKind.Combatant) return false;
        if (blacklist.TryGetValue(b.GameObjectId, out var until) && until > DateTime.UtcNow) return false;
        // FATE mobs: only when we'll join the FATE, or when they're already on us.
        if (!plugin.Config.SyncFates && GameHelpers.FateOf(b) != 0 && b.TargetObjectId != player.GameObjectId) return false;
        // Claimed by someone else: it's targeting a player who isn't us.
        var t = b.TargetObjectId;
        if (t != 0 && t != player.GameObjectId && Plugin.ObjectTable.SearchById(t) is IPlayerCharacter) return false;
        return true;
    }

    private IBattleNpc? FindTarget(IGameObject player)
    {
        // Anything already fighting us comes first, whatever it is.
        var aggro = Plugin.ObjectTable.OfType<IBattleNpc>()
            .Where(b => b.TargetObjectId == player.GameObjectId && ValidTarget(b, player))
            .OrderBy(b => Vector3.Distance(b.Position, player.Position))
            .FirstOrDefault();
        if (aggro != null) return aggro;

        return Plugin.ObjectTable.OfType<IBattleNpc>()
            .Where(b => targetNames.Contains(b.NameId) && ValidTarget(b, player)
                        && Vector3.Distance(b.Position, player.Position) <= Math.Max(plugin.Config.ScanRadius, 10f))
            .OrderBy(b => Vector3.Distance(b.Position, player.Position))
            .FirstOrDefault();
    }

    private void TickSearch(IGameObject player)
    {
        if (CheckGoals()) return;

        var t = FindTarget(player);
        if (t != null)
        {
            Vnavmesh.Stop();
            targetId = t.GameObjectId;
            CurrentTargetName = t.Name.TextValue;
            if (!GameHelpers.Mounted) Plugin.TargetManager.Target = t;
            SetState(FarmState.Engaging, $"Engaging {CurrentTargetName}");
            return;
        }

        if (points.Count == 0)
        {
            Status = "No spawn points known here; waiting for mobs to show up";
            return;
        }

        // Mark points we've reached; move to the nearest unvisited one.
        for (var i = 0; i < points.Count; i++)
            if (GameHelpers.Flat(points[i], player.Position) < 12f) visited.Add(i);
        if (visited.Count >= points.Count) visited.Clear();

        if (Vnavmesh.Busy) return;
        var next = Enumerable.Range(0, points.Count)
            .Where(i => !visited.Contains(i))
            .OrderBy(i => GameHelpers.Flat(points[i], player.Position))
            .First();
        if (next == lastPick && ++repaths > 5)
        {
            // Picked the same point again and again without reaching it: vnavmesh can't get there.
            visited.Add(next);
            repaths = 0;
            return;
        }
        if (next != lastPick) repaths = 0;
        lastPick = next;
        if (MoveTo(points[next], 6f))
            Status = $"Searching: walking to spawn point {visited.Count + 1}/{points.Count}";
    }

    private IBattleNpc? CurrentTarget => targetId == 0 ? null : Plugin.ObjectTable.SearchById(targetId) as IBattleNpc;

    private void TickEngage(IGameObject player)
    {
        var t = CurrentTarget;
        if (t == null || !ValidTarget(t, player))
        {
            Vnavmesh.Stop();
            SetState(FarmState.Searching, "Target lost");
            return;
        }
        if (InState > 45)
        {
            blacklist[t.GameObjectId] = DateTime.UtcNow.AddMinutes(1);
            Vnavmesh.Stop();
            SetState(FarmState.Searching, "Couldn't reach target, skipping it");
            return;
        }

        var range = plugin.Config.AttackRange + t.HitboxRadius;
        var dist = Vector3.Distance(player.Position, t.Position);

        // Get off the mount (landing first if flying) before targeting, or the rotation plugin
        // starts firing skills while mounted and the game answers "cannot execute at this time".
        if (GameHelpers.Mounted && dist < 30f)
        {
            if (Plugin.TargetManager.Target?.GameObjectId == t.GameObjectId)
                Plugin.TargetManager.Target = null;
            Vnavmesh.Stop();
            GameHelpers.Dismount();
            if (++dismountAttempts > 15)
            {
                Stop("Couldn't get off the mount here. Land somewhere flat and start again.");
                return;
            }
            Status = GameHelpers.Flying ? "Landing" : "Dismounting";
            stateSince = DateTime.UtcNow.AddSeconds(-Math.Min(InState, 20)); // don't let landing eat the reach timeout
            nextAction = DateTime.UtcNow.AddSeconds(1);
            return;
        }

        if (!GameHelpers.Mounted) dismountAttempts = 0;
        if (!GameHelpers.Mounted && Plugin.TargetManager.Target?.GameObjectId != t.GameObjectId)
            Plugin.TargetManager.Target = t;

        var fateId = GameHelpers.FateOf(t);
        if (fateId != 0 && plugin.Config.SyncFates && !GameHelpers.Mounted && !GameHelpers.ReadyForFate(fateId))
        {
            Status = $"Joining the FATE for {CurrentTargetName} (level sync)";
            if (dist <= range) { nextAction = DateTime.UtcNow.AddSeconds(1); return; } // inside the FATE, syncing
        }
        else if (dist <= range && !GameHelpers.Mounted)
        {
            Vnavmesh.Stop();
            SetState(FarmState.Fighting, $"Fighting {CurrentTargetName}");
            return;
        }

        if (!Vnavmesh.Busy || Vector3.Distance(lastMoveDest, t.Position) > 4f)
            MoveTo(t.Position, Math.Max(range - 0.5f, 1f));
    }

    private void TickFight(IGameObject player)
    {
        var t = CurrentTarget;
        if (t == null || t.IsDead || t.CurrentHp == 0)
        {
            SetState(FarmState.Looting, "Looting");
            return;
        }

        if (GameHelpers.Mounted)
        {
            SetState(FarmState.Engaging, "Dismounting");
            return;
        }

        if (Plugin.TargetManager.Target?.GameObjectId != t.GameObjectId)
            Plugin.TargetManager.Target = t;

        var range = plugin.Config.AttackRange + t.HitboxRadius;
        if (Vector3.Distance(player.Position, t.Position) > range + (aiActive ? 15f : 2f) && !GameHelpers.Casting)
        {
            SetState(FarmState.Engaging, $"Chasing {CurrentTargetName}");
            return;
        }

        // If the rotation plugin hasn't started the fight, poke it with an auto-attack.
        if (plugin.Config.AutoAttackFallback && !GameHelpers.InCombat && InState > 3)
        {
            GameHelpers.AutoAttack(t.GameObjectId);
            stateSince = DateTime.UtcNow.AddSeconds(-1);
        }

        if ((DateTime.UtcNow - stateEntered).TotalSeconds > 120 && !GameHelpers.InCombat)
        {
            blacklist[t.GameObjectId] = DateTime.UtcNow.AddMinutes(2);
            SetState(FarmState.Searching, "Fight never started, skipping");
        }
    }

    private void TickLoot()
    {
        // KillTracker diffs the bags about 3 seconds after the kill; wait for it before checking goals.
        if (InState < 3.2) return;
        targetId = 0;
        CurrentTargetName = string.Empty;
        if (!CheckGoals())
            SetState(FarmState.Searching, "Looking for the next target");
    }

    private readonly HashSet<uint> announcedDone = new();

    /// <summary>
    /// Stops when every goal is reached. Before that, an item that reaches its goal is dropped from the hunt: its
    /// mobs are no longer targeted, and when no mob for an unfinished item lives here, it moves on to the next zone.
    /// </summary>
    private bool CheckGoals()
    {
        // A single item asked for by the phone always stops at its goal, whatever the setting says.
        if (!FarmMode || (only == null && onlyMob == null && !plugin.Config.StopWhenGoalsDone)) return false;
        var enabled = Entries().ToList();
        var open = enabled.Where(e => GameHelpers.CountItem(e.ItemId) < e.Goal).ToList();
        foreach (var e in enabled.Where(e => !open.Contains(e) && announcedDone.Add(e.ItemId)))
            Plugin.ChatGui.Print($"[DropBuddy] {plugin.Db.ItemName(e.ItemId)}: goal of {e.Goal} reached.");
        var openMobs = OpenMobGoals().ToList();
        if (open.Count == 0 && openMobs.Count == 0)
        {
            Stop(onlyMob != null ? "Kill goal reached!" : "All farm goals reached!");
            return true;
        }

        var wanted = open.SelectMany(e => plugin.Db.MobsForItem(e.ItemId)).Concat(openMobs).Select(m => m.NameId).ToHashSet();
        if (targetNames.All(wanted.Contains)) return false;
        targetNames.IntersectWith(wanted);
        Plugin.Log.Information($"[DropBuddy] Hunting {targetNames.Count} mob type(s) for the {open.Count} unfinished item(s).");
        if (targetNames.Count > 0) return false;

        // Nothing left to hunt in this zone: plan again for what's still open (may travel elsewhere).
        Vnavmesh.Stop();
        if (!PlanFarm()) { Stop("Nothing left I can farm for the rest of the list."); return true; }
        Plugin.ChatGui.Print($"[DropBuddy] Moving on to {GameHelpers.TerritoryName(PlanTerritory)} for the rest of the list.");
        BeginTravel();
        return true;
    }
}
