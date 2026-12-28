using System;
using System.Numerics;
using Dalamud.Game.ClientState.Keys;
using Dalamud.Hooking;
using FFXIVClientStructs.FFXIV.Client.Game.Control;
using GameCamera = FFXIVClientStructs.FFXIV.Client.Game.Camera;
using GameObjectStruct = FFXIVClientStructs.FFXIV.Client.Game.Object.GameObject;

namespace PocketPhone.Phone;

/// <summary>
/// The phone's own camera engine (no other camera plugin's code). Two layers:
///
/// 1. Plain values on the game's camera (zoom range, field of view range, vertical angle range).
///    These are fields the game already has, so they keep working across patches. Originals are saved
///    the first time we change them and put back by <see cref="RestoreDefaults"/> / <see cref="Dispose"/>.
///
/// 2. Hooks, each switched on only when its feature is turned on, and each wrapped so a failure turns that
///    one feature off with a banner instead of crashing:
///    - the camera's Update (vtable slot 3, from FFXIVClientStructs): after the game moves the camera we
///      push it back out past walls (no collision), add a height offset, or replace it with the free camera;
///    - GetCameraTargetObject (vtable slot 18): returns your target instead of you (spectate).
/// </summary>
public sealed unsafe class CameraControl : IDisposable
{
    private delegate void UpdateDelegate(GameCamera* camera);
    private delegate GameObjectStruct* GetTargetDelegate(GameCamera* camera);

    private Hook<UpdateDelegate>? updateHook;
    private Hook<GetTargetDelegate>? targetHook;
    private bool updateHookFailed, targetHookFailed;

    // ---- feature switches (the app sets these) -----------------------------------------------------

    public bool NoCollision { get; private set; }
    public bool FreeCam { get; private set; }
    public bool Spectate { get; private set; }
    public float HeightOffset { get; set; }
    public float FreeCamSpeed { get; set; } = 8f;

    private ulong spectateId;
    private Vector3 freePos;
    private Vector3 lastLookDir = Vector3.UnitZ;

    public string? LastError { get; private set; }

    public static GameCamera* Active
    {
        get
        {
            var cm = CameraManager.Instance();
            return cm != null ? cm->Camera : null;
        }
    }

    // ---- layer 1: values -----------------------------------------------------------------------------

    private bool saved;
    private float origMinDist, origMaxDist, origMinFov, origMaxFov, origDirVMin, origDirVMax;

    private void SaveOriginals(GameCamera* c)
    {
        if (saved) return;
        origMinDist = c->MinDistance;
        origMaxDist = c->MaxDistance;
        origMinFov = c->MinFoV;
        origMaxFov = c->MaxFoV;
        origDirVMin = c->DirVMin;
        origDirVMax = c->DirVMax;
        saved = true;
    }

    public (float MinDist, float MaxDist, float MinFov, float MaxFov) Originals =>
        saved ? (origMinDist, origMaxDist, origMinFov, origMaxFov) : (1.5f, 20f, 0.69f, 0.78f);

    /// <summary>Set the zoom range, field-of-view range and vertical range (null = leave as is).</summary>
    public void SetLimits(float? minDist, float? maxDist, float? minFov, float? maxFov, bool? wideAngles)
    {
        var c = Active;
        if (c == null) return;
        SaveOriginals(c);
        if (minDist is { } a) c->MinDistance = Math.Clamp(a, 0f, 10f);
        if (maxDist is { } b) c->MaxDistance = Math.Clamp(b, Math.Max(c->MinDistance, 1f), 200f);
        if (minFov is { } d) c->MinFoV = Math.Clamp(d, 0.1f, 3f);
        if (maxFov is { } e) c->MaxFoV = Math.Clamp(e, c->MinFoV, 3f);
        if (wideAngles is { } w)
        {
            c->DirVMin = w ? -1.55f : origDirVMin;
            c->DirVMax = w ? 1.55f : origDirVMax;
        }
        c->Distance = Math.Clamp(c->Distance, c->MinDistance, c->MaxDistance);
        c->FoV = Math.Clamp(c->FoV, c->MinFoV, c->MaxFoV);
    }

    public void SetDistance(float d)
    {
        var c = Active;
        if (c == null) return;
        SaveOriginals(c);
        if (d > c->MaxDistance) c->MaxDistance = Math.Min(d, 200f);
        c->Distance = Math.Clamp(d, c->MinDistance, c->MaxDistance);
    }

    public void SetFov(float fov)
    {
        var c = Active;
        if (c == null) return;
        SaveOriginals(c);
        if (fov > c->MaxFoV) c->MaxFoV = Math.Min(fov, 3f);
        if (fov < c->MinFoV) c->MinFoV = Math.Max(fov, 0.1f);
        c->FoV = Math.Clamp(fov, c->MinFoV, c->MaxFoV);
    }

    /// <summary>Back to the game's own values, all hooks off.</summary>
    public void RestoreDefaults()
    {
        SetNoCollision(false);
        SetFreeCam(false);
        SetSpectate(false);
        HeightOffset = 0;
        var c = Active;
        if (c == null || !saved) return;
        c->MinDistance = origMinDist;
        c->MaxDistance = origMaxDist;
        c->MinFoV = origMinFov;
        c->MaxFoV = origMaxFov;
        c->DirVMin = origDirVMin;
        c->DirVMax = origDirVMax;
        c->Distance = Math.Clamp(c->Distance, origMinDist, origMaxDist);
        c->FoV = Math.Clamp(c->FoV, origMinFov, origMaxFov);
    }

    // ---- layer 2: hooks --------------------------------------------------------------------------------

    private bool EnsureUpdateHook()
    {
        if (updateHook != null) return true;
        if (updateHookFailed) return false;
        try
        {
            var c = Active;
            if (c == null) throw new InvalidOperationException("No game camera yet.");
            var vtable = *(nint**)c;
            updateHook = Plugin.GameInterop.HookFromAddress<UpdateDelegate>(vtable[3], UpdateDetour);
            updateHook.Enable();
            return true;
        }
        catch (Exception e)
        {
            Fail(ref updateHookFailed, "No collision, free cam and height", e);
            return false;
        }
    }

    private bool EnsureTargetHook()
    {
        if (targetHook != null) return true;
        if (targetHookFailed) return false;
        try
        {
            var c = Active;
            if (c == null) throw new InvalidOperationException("No game camera yet.");
            var vtable = *(nint**)c;
            targetHook = Plugin.GameInterop.HookFromAddress<GetTargetDelegate>(vtable[18], TargetDetour);
            targetHook.Enable();
            return true;
        }
        catch (Exception e)
        {
            Fail(ref targetHookFailed, "Spectate", e);
            return false;
        }
    }

    private void Fail(ref bool flag, string what, Exception e)
    {
        flag = true;
        LastError = $"{what} couldn't start: {e.Message}";
        Plugin.Log.Error(e, "Camera: " + what);
        Plugin.Instance.Notifications.Push(null, "Camera feature off", $"{what} isn't working on this game version and was turned off.");
    }

    public bool SetNoCollision(bool on)
    {
        if (on && !EnsureUpdateHook()) on = false;
        NoCollision = on;
        return on;
    }

    public bool SetFreeCam(bool on)
    {
        if (on)
        {
            var c = Active;
            if (c == null || !EnsureUpdateHook()) on = false;
            else freePos = (Vector3)c->SceneCamera.Position;
        }
        FreeCam = on;
        return on;
    }

    public bool SetSpectate(bool on, ulong targetId = 0)
    {
        if (on && (targetId == 0 || !EnsureTargetHook())) on = false;
        Spectate = on;
        spectateId = on ? targetId : 0;
        return on;
    }

    /// <summary>Needs the Update hook for a non-zero height.</summary>
    public bool HeightAvailable => updateHook != null || (!updateHookFailed && EnsureUpdateHook());

    public bool UpdateHookBroken => updateHookFailed;
    public bool TargetHookBroken => targetHookFailed;

    private void UpdateDetour(GameCamera* camera)
    {
        updateHook!.Original(camera);
        try
        {
            if (camera != Active) return;
            ref var scene = ref camera->SceneCamera;
            Vector3 pos = scene.Position;
            Vector3 look = scene.LookAtVector;
            var dir = look - pos;
            if (dir.LengthSquared() > 1e-6f) lastLookDir = Vector3.Normalize(dir);

            if (FreeCam)
            {
                scene.Position = freePos;
                scene.LookAtVector = freePos + lastLookDir;
                return;
            }
            if (NoCollision)
            {
                var back = pos - look;
                var len = back.Length();
                var want = camera->InterpDistance > 0 ? camera->InterpDistance : camera->Distance;
                if (len > 1e-4f && len < want - 0.01f) pos = look + back / len * want;
            }
            if (HeightOffset != 0)
            {
                pos.Y += HeightOffset;
                look.Y += HeightOffset;
            }
            scene.Position = pos;
            scene.LookAtVector = look;
        }
        catch (Exception e)
        {
            NoCollision = FreeCam = false;
            HeightOffset = 0;
            Plugin.Log.Error(e, "Camera update");
        }
    }

    private GameObjectStruct* TargetDetour(GameCamera* camera)
    {
        try
        {
            if (Spectate && spectateId != 0 && camera == Active)
            {
                var o = Plugin.ObjectTable.SearchById(spectateId);
                if (o != null) return (GameObjectStruct*)o.Address;
                Spectate = false; // they left
            }
        }
        catch (Exception e)
        {
            Spectate = false;
            Plugin.Log.Error(e, "Camera spectate");
        }
        return targetHook!.Original(camera);
    }

    // ---- free cam movement (called every frame) --------------------------------------------------------

    private static readonly VirtualKey[] MoveKeys =
        { VirtualKey.W, VirtualKey.A, VirtualKey.S, VirtualKey.D, VirtualKey.SPACE, VirtualKey.Q, VirtualKey.E };

    // The game's key state is cleared below so your character doesn't walk, which also means it can't tell us a key
    // is still held. So held keys are read from Windows directly, and only while the game window is in front.
    [System.Runtime.InteropServices.DllImport("user32.dll")] private static extern short GetAsyncKeyState(int key);
    [System.Runtime.InteropServices.DllImport("user32.dll")] private static extern nint GetForegroundWindow();
    [System.Runtime.InteropServices.DllImport("user32.dll")] private static extern uint GetWindowThreadProcessId(nint hwnd, out uint pid);

    private static bool GameInFront()
    {
        GetWindowThreadProcessId(GetForegroundWindow(), out var pid);
        return pid == (uint)Environment.ProcessId;
    }

    /// <summary>True while you're typing in the game's chat box or any other game text field.</summary>
    private static unsafe bool GameTyping()
    {
        var ram = FFXIVClientStructs.FFXIV.Client.UI.RaptureAtkModule.Instance();
        return ram != null && ram->IsTextInputActive();
    }

    private static bool Held(VirtualKey k) => (GetAsyncKeyState((int)k) & 0x8000) != 0;

    public void FrameUpdate(float dt)
    {
        if (!FreeCam) return;
        if (!Plugin.ClientState.IsLoggedIn) { FreeCam = false; return; }
        if (!GameInFront()) return;
        // Don't fly while you're typing in chat or a text box.
        if (Dalamud.Bindings.ImGui.ImGui.GetIO().WantTextInput || GameTyping()) return;
        var fwd = lastLookDir;
        var right = Vector3.Normalize(Vector3.Cross(fwd, Vector3.UnitY));
        var move = Vector3.Zero;
        if (Held(VirtualKey.W)) move += fwd;
        if (Held(VirtualKey.S)) move -= fwd;
        if (Held(VirtualKey.D)) move += right;
        if (Held(VirtualKey.A)) move -= right;
        if (Held(VirtualKey.SPACE) || Held(VirtualKey.E)) move += Vector3.UnitY;
        if (Held(VirtualKey.Q)) move -= Vector3.UnitY;
        var speed = FreeCamSpeed * (Held(VirtualKey.SHIFT) ? 3f : 1f);
        if (move.LengthSquared() > 0) freePos += Vector3.Normalize(move) * speed * dt;
        // Keep your character still while you fly the camera.
        var ks = Plugin.KeyState;
        foreach (var k in MoveKeys) ks[k] = false;
    }

    public void Dispose()
    {
        try { RestoreDefaults(); } catch { /* game shutting down */ }
        updateHook?.Dispose();
        targetHook?.Dispose();
        updateHook = null;
        targetHook = null;
    }
}
