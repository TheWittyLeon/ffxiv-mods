using System;
using System.Linq;
using System.Numerics;

namespace DropBuddy.Ipc;

internal static class IpcUtil
{
    public static bool IsLoaded(string internalName)
        => Plugin.PluginInterface.InstalledPlugins.Any(p => p.InternalName == internalName && p.IsLoaded);

    public static T? Try<T>(Func<T> f, T? fallback = default)
    {
        try { return f(); }
        catch (Exception e)
        {
            Plugin.Log.Verbose($"IPC call failed: {e.Message}");
            return fallback;
        }
    }

    public static bool TryAction(Action a)
    {
        try { a(); return true; }
        catch (Exception e)
        {
            Plugin.Log.Verbose($"IPC call failed: {e.Message}");
            return false;
        }
    }
}

/// <summary>vnavmesh by awgil: pathfinding and movement.</summary>
public static class Vnavmesh
{
    public static bool Available => IpcUtil.IsLoaded("vnavmesh");

    public static bool IsReady => IpcUtil.Try(() => Plugin.PluginInterface.GetIpcSubscriber<bool>("vnavmesh.Nav.IsReady").InvokeFunc());

    public static bool MoveCloseTo(Vector3 dest, bool fly, float range)
        => IpcUtil.Try(() => Plugin.PluginInterface.GetIpcSubscriber<Vector3, bool, float, bool>("vnavmesh.SimpleMove.PathfindAndMoveCloseTo").InvokeFunc(dest, fly, range));

    public static bool PathfindInProgress => IpcUtil.Try(() => Plugin.PluginInterface.GetIpcSubscriber<bool>("vnavmesh.SimpleMove.PathfindInProgress").InvokeFunc());

    public static bool IsRunning => IpcUtil.Try(() => Plugin.PluginInterface.GetIpcSubscriber<bool>("vnavmesh.Path.IsRunning").InvokeFunc());

    public static bool Busy => PathfindInProgress || IsRunning;

    public static void Stop() => IpcUtil.TryAction(() => Plugin.PluginInterface.GetIpcSubscriber<object>("vnavmesh.Path.Stop").InvokeAction());

    public static Vector3? NearestPoint(Vector3 p, float halfExtentXZ, float halfExtentY)
        => Available
            ? IpcUtil.Try(() => Plugin.PluginInterface.GetIpcSubscriber<Vector3, float, float, Vector3?>("vnavmesh.Query.Mesh.NearestPoint").InvokeFunc(p, halfExtentXZ, halfExtentY))
            : null;
}

/// <summary>Lifestream by NightmareXIV: teleports.</summary>
public static class Lifestream
{
    public static bool Available => IpcUtil.IsLoaded("Lifestream");

    public static bool Teleport(uint aetheryteId, byte subIndex = 0)
        => IpcUtil.Try(() => Plugin.PluginInterface.GetIpcSubscriber<uint, byte, bool>("Lifestream.Teleport").InvokeFunc(aetheryteId, subIndex));

    public static bool IsBusy => IpcUtil.Try(() => Plugin.PluginInterface.GetIpcSubscriber<bool>("Lifestream.IsBusy").InvokeFunc());
}

/// <summary>BossMod / BossMod Reborn autorotation presets (both register under "BossMod.").</summary>
public static class BossMod
{
    public static bool Available => IpcUtil.IsLoaded("BossMod") || IpcUtil.IsLoaded("BossModReborn");

    public static string? GetActive()
        => IpcUtil.Try(() => Plugin.PluginInterface.GetIpcSubscriber<string?>("BossMod.Presets.GetActive").InvokeFunc());

    public static bool SetActive(string name)
        => IpcUtil.Try(() => Plugin.PluginInterface.GetIpcSubscriber<string, bool>("BossMod.Presets.SetActive").InvokeFunc(name));

    public static bool ClearActive()
        => IpcUtil.Try(() => Plugin.PluginInterface.GetIpcSubscriber<bool>("BossMod.Presets.ClearActive").InvokeFunc());

    /// <summary>Turn on AI mode (automovement) with a preset, like /bmrai on. Returns false if the call failed.</summary>
    public static bool AIEnable(string preset)
    {
        if (!IpcUtil.TryAction(() => Plugin.PluginInterface.GetIpcSubscriber<string, object>("BossMod.AI.SetPreset").InvokeAction(preset)))
            return false;
        var now = IpcUtil.Try(() => Plugin.PluginInterface.GetIpcSubscriber<string?>("BossMod.AI.GetPreset").InvokeFunc());
        return now == null || string.Equals(now, preset, StringComparison.OrdinalIgnoreCase);
    }

    /// <summary>Turn AI mode off (a preset that doesn't exist switches automovement to idle).</summary>
    public static void AIDisable()
        => IpcUtil.TryAction(() => Plugin.PluginInterface.GetIpcSubscriber<string, object>("BossMod.AI.SetPreset").InvokeAction(string.Empty));

    public static void PauseMovement(bool pause)
        => IpcUtil.TryAction(() => Plugin.PluginInterface.GetIpcSubscriber<bool, object>("BossMod.AI.PauseMovement").InvokeAction(pause));
}

/// <summary>WrathCombo auto-rotation, controlled through its lease IPC.</summary>
public static class Wrath
{
    private static Guid? lease;

    public static bool Available => IpcUtil.IsLoaded("WrathCombo");

    public static bool HasControl => lease != null;

    /// <summary>Turn on Wrath's auto-rotation and make sure the current job is set up for it.</summary>
    public static bool TakeControl()
    {
        if (!Available) return false;
        lease ??= IpcUtil.Try(() => Plugin.PluginInterface.GetIpcSubscriber<string, string, Guid?>("WrathCombo.RegisterForLease").InvokeFunc("DropBuddy", "DropBuddy"));
        if (lease is not { } l)
        {
            Plugin.Log.Warning("DropBuddy: WrathCombo refused the lease (IPC control may be off in Wrath's settings).");
            return false;
        }
        var a = IpcUtil.Try(() => Plugin.PluginInterface.GetIpcSubscriber<Guid, bool, int>("WrathCombo.SetAutoRotationState").InvokeFunc(l, true), -1);
        var b = IpcUtil.Try(() => Plugin.PluginInterface.GetIpcSubscriber<Guid, int>("WrathCombo.SetCurrentJobAutoRotationReady").InvokeFunc(l), -1);
        Plugin.Log.Information($"DropBuddy: WrathCombo auto-rotation on (results {a}, {b}).");
        return true;
    }

    public static void Release()
    {
        if (lease is not { } l) return;
        IpcUtil.TryAction(() => Plugin.PluginInterface.GetIpcSubscriber<Guid, object>("WrathCombo.ReleaseControl").InvokeAction(l));
        lease = null;
    }
}
