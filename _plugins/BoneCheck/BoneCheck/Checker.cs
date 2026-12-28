using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Numerics;
using Dalamud.Game.ClientState.Conditions;
using Dalamud.Plugin.Ipc;
using FFXIVClientStructs.FFXIV.Client.Graphics.Scene;
using Penumbra.Api.Enums;
using GameObjectStruct = FFXIVClientStructs.FFXIV.Client.Game.Object.GameObject;

namespace BoneCheck;

/// <summary>
/// Does the actual checking. Everything here runs on the framework thread (game memory and other plugins' IPC);
/// the result is a finished <see cref="Report"/> swapped in with a volatile write for the windows to read.
/// </summary>
public sealed class Checker : IDisposable
{
    private static readonly TimeSpan Interval = TimeSpan.FromSeconds(5);
    private static readonly TimeSpan AfterChange = TimeSpan.FromSeconds(1.5);
    private static readonly TimeSpan PenumbraInterval = TimeSpan.FromSeconds(20);
    private const int MinBonesForLoaded = 40;

    private readonly Configuration config;

    private readonly ICallGateSubscriber<ushort, Guid, object?> cplusOnUpdate;
    private bool cplusListening;
    private readonly IDisposable? redrawnSub;

    private readonly Penumbra.Api.IpcSubscribers.GetModDirectory penModDir;
    private readonly Penumbra.Api.IpcSubscribers.GetModList penModList;
    private readonly Penumbra.Api.IpcSubscribers.GetGameObjectResourcePaths penPaths;
    private readonly Penumbra.Api.IpcSubscribers.GetCollectionForObject penCollection;
    private readonly Penumbra.Api.IpcSubscribers.GetCurrentModSettingsWithTemp penSettings;

    private volatile Report current = Report.Empty;
    private DateTime nextCheck = DateTime.MinValue;
    private DateTime nextPenumbra = DateTime.MinValue;
    private bool forcePenumbra = true;
    private PenumbraFacts? lastFacts;

    public Report Current => current;

    /// <summary>Raised (framework thread) after every finished check.</summary>
    public event Action<Report>? Checked;

    public Checker(Configuration config)
    {
        this.config = config;
        var pi = Plugin.PluginInterface;
        cplusOnUpdate = pi.GetIpcSubscriber<ushort, Guid, object?>("CustomizePlus.Profile.OnUpdate");
        ListenCPlus();

        penModDir = new(pi);
        penModList = new(pi);
        penPaths = new(pi);
        penCollection = new(pi);
        penSettings = new(pi);
        try { redrawnSub = Penumbra.Api.IpcSubscribers.GameObjectRedrawn.Subscriber(pi, OnRedrawn); }
        catch (Exception e) { Plugin.Log.Debug(e, "BoneCheck: could not listen to Penumbra redraws"); }
    }

    public void Dispose()
    {
        if (cplusListening)
        {
            try { cplusOnUpdate.Unsubscribe(OnCPlusUpdate); } catch { /* C+ gone */ }
            cplusListening = false;
        }
        try { redrawnSub?.Dispose(); } catch { /* Penumbra gone */ }
    }

    private void ListenCPlus()
    {
        if (cplusListening) return;
        try
        {
            cplusOnUpdate.Subscribe(OnCPlusUpdate);
            cplusListening = true;
        }
        catch (Exception e) { Plugin.Log.Debug(e, "BoneCheck: could not listen to Customize+ changes"); }
    }

    private void OnCPlusUpdate(ushort objectIndex, Guid profileId)
    {
        if (objectIndex != 0) return;
        Soon(false);
    }

    private void OnRedrawn(nint address, int objectIndex)
    {
        if (objectIndex != 0) return;
        Soon(true);
    }

    /// <summary>Check again shortly (after a change; gives a redraw time to settle).</summary>
    public void Soon(bool penumbraToo)
    {
        var at = DateTime.Now + AfterChange;
        if (at < nextCheck) nextCheck = at;
        if (penumbraToo) forcePenumbra = true;
    }

    /// <summary>Check on the next frame, with fresh Penumbra info.</summary>
    public void Now()
    {
        nextCheck = DateTime.MinValue;
        forcePenumbra = true;
    }

    public void Update()
    {
        if (DateTime.Now < nextCheck) return;
        nextCheck = DateTime.Now + Interval;
        if (!cplusListening) ListenCPlus();

        if (!Plugin.ClientState.IsLoggedIn || Plugin.ObjectTable.LocalPlayer == null)
        {
            Publish(new Report { Status = "Log in to a character to check your bones.", Ready = false });
            return;
        }
        if (Plugin.Condition[ConditionFlag.BetweenAreas] || Plugin.Condition[ConditionFlag.BetweenAreas51]
            || Plugin.Condition[ConditionFlag.WatchingCutscene] || Plugin.Condition[ConditionFlag.OccupiedInCutSceneEvent])
            return; // keep the last report; the skeleton is in flux

        Report report;
        try { report = Run(); }
        catch (Exception e)
        {
            Plugin.Log.Error(e, "BoneCheck: check failed");
            report = new Report { Status = $"The check failed: {e.Message}", Ready = false };
        }
        Publish(report);
    }

    private void Publish(Report r)
    {
        current = r;
        try { Checked?.Invoke(r); }
        catch (Exception e) { Plugin.Log.Error(e, "BoneCheck: report handler failed"); }
    }

    // ---------------------------------------------------------------- the check

    private Report Run()
    {
        if (!Plugin.PluginInterface.InstalledPlugins.Any(p => p.IsLoaded && p.InternalName == "CustomizePlus"))
            return new Report { Status = "Customize+ isn't loaded, so there is nothing to check.", Ready = false };

        var bones = ReadSkeletonBones();
        if (bones == null || bones.Count < MinBonesForLoaded)
            return new Report { Status = "Your character isn't fully drawn right now. Checking again in a moment.", Ready = false };

        Guid? active;
        try
        {
            var (code, id) = Plugin.PluginInterface
                .GetIpcSubscriber<ushort, (int, Guid?)>("CustomizePlus.Profile.GetActiveProfileIdOnCharacter").InvokeFunc(0);
            active = code == 0 ? id : null;
        }
        catch (Exception e)
        {
            Plugin.Log.Debug(e, "BoneCheck: GetActiveProfileIdOnCharacter failed");
            return new Report { Status = "Customize+ didn't answer. Is it up to date?", Ready = false, SkeletonBoneCount = bones.Count };
        }

        if (active is not { } profileId)
            return new Report
            {
                Status = "No Customize+ profile is active on you, so no bones are being changed.",
                Ready = true,
                SkeletonBoneCount = bones.Count,
                Penumbra = MaybePenumbra(false),
            };

        var profileName = ProfileName(profileId);

        List<(Guid, string, List<(string, Vector3, Vector3, Vector3, bool, bool, bool, (Vector3, bool))>, bool)>? list;
        try
        {
            var (code, l) = Plugin.PluginInterface
                .GetIpcSubscriber<Guid, (int, List<(Guid, string, List<(string, Vector3, Vector3, Vector3, bool, bool, bool, (Vector3, bool))>, bool)>?)>("CustomizePlus.Profile.GetTemplates")
                .InvokeFunc(profileId);
            list = code == 0 ? l : null;
        }
        catch (Exception e)
        {
            Plugin.Log.Debug(e, "BoneCheck: GetTemplates failed");
            list = null;
        }
        if (list == null)
            return new Report
            {
                Status = "A Customize+ body is on you, but its templates can't be read (it may be a temporary one from another plugin).",
                Ready = true,
                ProfileName = profileName,
                SkeletonBoneCount = bones.Count,
                Penumbra = MaybePenumbra(false),
            };

        var results = new List<TemplateResult>();
        foreach (var (tid, tname, tbones, enabled) in list)
        {
            if (!enabled || tbones == null) continue;
            var changed = 0;
            var missing = new List<string>();
            var odd = new List<string>();
            foreach (var b in tbones)
            {
                var (name, translation, rotation, scale, _, _, _, child) = b;
                if (string.IsNullOrEmpty(name) || !Changes(translation, rotation, scale, child)) continue;
                changed++;
                if (!bones.Contains(name)) missing.Add(name);
                else if (config.WarnOddScale && OddScale(scale) is { } why) odd.Add($"{name}: {why}");
            }
            missing.Sort(StringComparer.OrdinalIgnoreCase);
            results.Add(new TemplateResult(tid, string.IsNullOrWhiteSpace(tname) ? "(unnamed template)" : tname, changed, missing, odd,
                IsIgnored(tid)));
        }

        var problems = results.Count(t => !t.Ignored && t.HasMissing);
        var oddCount = results.Count(t => !t.Ignored && t.OddBones.Count > 0);
        var status = problems > 0
            ? $"{problems} template{(problems == 1 ? " changes bones" : "s change bones")} your body doesn't have right now."
            : results.Count == 0
                ? $"Profile \"{profileName}\" has no templates switched on."
                : oddCount > 0
                    ? "All bones are there, but some are scaled oddly."
                    : "All good: every bone your templates change is on your body.";

        return new Report
        {
            Status = status,
            Ready = true,
            ProfileName = profileName,
            SkeletonBoneCount = bones.Count,
            Templates = results,
            Penumbra = MaybePenumbra(problems > 0),
        };
    }

    private bool IsIgnored(Guid id)
    {
        lock (config.IgnoredTemplates) return config.IgnoredTemplates.Contains(id);
    }

    private static bool Changes(Vector3 t, Vector3 r, Vector3 s, (Vector3 Scale, bool Independent) child)
    {
        const float eps = 0.0005f;
        static bool Off(Vector3 v, float target) =>
            MathF.Abs(v.X - target) > eps || MathF.Abs(v.Y - target) > eps || MathF.Abs(v.Z - target) > eps;
        if (Off(t, 0) || Off(r, 0) || Off(s, 1)) return true;
        // Child scaling only does something when it is set apart from the bone's own scale.
        return child.Independent && child.Scale != Vector3.Zero && Off(child.Scale, 1);
    }

    private static string? OddScale(Vector3 s)
    {
        var min = MathF.Min(s.X, MathF.Min(s.Y, s.Z));
        var max = MathF.Max(s.X, MathF.Max(s.Y, s.Z));
        if (MathF.Abs(min) < 0.001f || MathF.Abs(max) < 0.001f) return "scaled to 0 (the bone vanishes)";
        if (min < 0) return $"negative scale ({min:0.##})";
        if (max > 10f) return $"scaled very large ({max:0.#}x)";
        return null;
    }

    private static string ProfileName(Guid id)
    {
        try
        {
            var list = Plugin.PluginInterface
                .GetIpcSubscriber<IList<(Guid, string, string, List<(string, ushort, byte, ushort)>, int, bool)>>("CustomizePlus.Profile.GetList")
                .InvokeFunc();
            foreach (var p in list)
                if (p.Item1 == id) return string.IsNullOrWhiteSpace(p.Item2) ? "(unnamed profile)" : p.Item2;
        }
        catch (Exception e) { Plugin.Log.Debug(e, "BoneCheck: GetList failed"); }
        return "(temporary profile)";
    }

    // ---------------------------------------------------------------- skeleton

    /// <summary>Every bone name in every part of your character's current skeleton (body, face, hair, extras).</summary>
    private static unsafe HashSet<string>? ReadSkeletonBones()
    {
        var player = Plugin.ObjectTable.LocalPlayer;
        if (player == null || player.Address == nint.Zero) return null;
        var go = (GameObjectStruct*)player.Address;
        var draw = go->DrawObject;
        if (draw == null || draw->GetObjectType() != ObjectType.CharacterBase) return null;
        var cb = (CharacterBase*)draw;
        var sk = cb->Skeleton;
        if (sk == null || sk->PartialSkeletons == null) return null;

        var names = new HashSet<string>(StringComparer.Ordinal);
        for (var i = 0; i < sk->PartialSkeletonCount; i++)
        {
            var partial = &sk->PartialSkeletons[i];
            var pose = partial->GetHavokPose(0);
            if (pose == null || pose->Skeleton == null) continue;
            var hk = pose->Skeleton;
            var data = hk->Bones.Data;
            var count = hk->Bones.Length;
            if (data == null || count <= 0 || count > 4096) continue;
            for (var j = 0; j < count; j++)
            {
                var name = data[j].Name.String;
                if (!string.IsNullOrEmpty(name)) names.Add(name);
            }
        }
        return names;
    }

    // ---------------------------------------------------------------- Penumbra

    private PenumbraFacts? MaybePenumbra(bool hasProblems)
    {
        // Only worth the IPC when something is wrong (or someone asked), and not every few seconds.
        if (!hasProblems && !forcePenumbra) return lastFacts;
        if (!forcePenumbra && DateTime.Now < nextPenumbra) return lastFacts;
        forcePenumbra = false;
        nextPenumbra = DateTime.Now + PenumbraInterval;
        lastFacts = ReadPenumbra();
        return lastFacts;
    }

    private PenumbraFacts? ReadPenumbra()
    {
        if (!Plugin.PluginInterface.InstalledPlugins.Any(p => p.IsLoaded && p.InternalName == "Penumbra")) return null;
        try
        {
            var modDir = penModDir.Invoke();
            if (string.IsNullOrEmpty(modDir)) return null;
            var root = Path.GetFullPath(modDir).TrimEnd('\\', '/') + Path.DirectorySeparatorChar;
            var names = penModList.Invoke() ?? new Dictionary<string, string>();
            var (valid, _, collection) = penCollection.Invoke(0);

            string? modelDir = null, modelFrom = null, skelDir = null, skelFrom = null;
            var trees = penPaths.Invoke(0);
            var tree = trees != null && trees.Length > 0 ? trees[0] : null;
            if (tree != null)
            {
                foreach (var (actual, gamePaths) in tree)
                {
                    if (gamePaths == null) continue;
                    foreach (var raw in gamePaths)
                    {
                        var g = raw.Replace('\\', '/').ToLowerInvariant();
                        if (!g.StartsWith("chara/human/c")) continue;
                        var isModel = g.Contains("/obj/body/") && g.EndsWith(".mdl");
                        var isSkel = g.Contains("/skeleton/base/b0001/") && g.EndsWith(".sklb");
                        if (!isModel && !isSkel) continue;
                        var dir = ModDirOf(actual, root);
                        var label = dir == null ? "the game's own files" : names.TryGetValue(dir, out var n) && !string.IsNullOrWhiteSpace(n) ? n : dir;
                        if (isModel && (modelFrom == null || (modelDir == null && dir != null))) { modelFrom = label; modelDir = dir; }
                        if (isSkel && (skelFrom == null || (skelDir == null && dir != null))) { skelFrom = label; skelDir = dir; }
                    }
                }
            }

            int? Priority(string? dir)
            {
                if (dir == null || !valid) return null;
                var (ec, st) = penSettings.Invoke(collection.Id, dir, string.Empty, false, true, 0);
                return ec == PenumbraApiEc.Success && st is { } s ? s.Item2 : null;
            }

            var ivcs = new List<IvcsMod>();
            if (valid)
            {
                foreach (var (dir, name) in names)
                {
                    if (!LooksLikeIvcs(dir) && !LooksLikeIvcs(name)) continue;
                    var (ec, st) = penSettings.Invoke(collection.Id, dir, string.Empty, false, true, 0);
                    var on = ec == PenumbraApiEc.Success && st is { } s && s.Item1;
                    var prio = ec == PenumbraApiEc.Success && st is { } s2 ? s2.Item2 : 0;
                    ivcs.Add(new IvcsMod(dir, string.IsNullOrWhiteSpace(name) ? dir : name, on, prio));
                    if (ivcs.Count >= 12) break;
                }
            }
            ivcs.Sort((a, b) => b.Enabled != a.Enabled ? (b.Enabled ? 1 : -1) : b.Priority.CompareTo(a.Priority));

            return new PenumbraFacts(modelFrom, Priority(modelDir), skelFrom, Priority(skelDir), ivcs, DateTime.Now);
        }
        catch (Exception e)
        {
            Plugin.Log.Debug(e, "BoneCheck: Penumbra didn't answer");
            return null;
        }
    }

    private static bool LooksLikeIvcs(string? s) => !string.IsNullOrEmpty(s) && s.Contains("ivcs", StringComparison.OrdinalIgnoreCase);

    private static string? ModDirOf(string actual, string root)
    {
        string full;
        try { full = Path.GetFullPath(actual); }
        catch { return null; }
        if (!full.StartsWith(root, StringComparison.OrdinalIgnoreCase)) return null;
        var rest = full[root.Length..];
        var cut = rest.IndexOfAny(new[] { '\\', '/' });
        return cut > 0 ? rest[..cut] : null;
    }
}
