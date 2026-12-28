using System;
using System.Collections.Generic;
using Dalamud.Game.ClientState.Objects.SubKinds;
using Dalamud.Game.ClientState.Objects.Types;
using FFXIVClientStructs.FFXIV.Client.Game.UI;

namespace PocketPhone.Phone;

/// <summary>
/// THE Lalafell check, in one place. Every app that keeps Lalafell out of something (Slappy's actions today,
/// an 18+ app like Spark later) asks here, so the rule lives in exactly one spot.
///
/// Race comes from the character's appearance data (Customize[0]); 3 is Lalafell.
/// Your own result is worked out when the phone opens (or the first time an app asks), and kept per character
/// (memory + config) so apps can read <see cref="SelfIsLalafell"/> instantly.
/// </summary>
public static class RaceCheck
{
    /// <summary>Lalafell in the game's Race sheet.</summary>
    public const byte LalafellRace = 3;

    private static readonly Dictionary<ulong, bool> Cache = new();
    private static Configuration? config;

    /// <summary>Called once by the plugin at start.</summary>
    public static void Init(Configuration c) => config = c;

    /// <summary>True if this object is a Lalafell character. Anything that isn't a character returns false.</summary>
    public static bool IsLalafell(IGameObject? o) =>
        o is ICharacter c && c.Customize.Length > 0 && c.Customize[0] == LalafellRace;

    /// <summary>Is your current character a Lalafell? Uses the stored answer; call <see cref="Refresh"/> to re-check.</summary>
    public static bool SelfIsLalafell
    {
        get
        {
            var id = ContentId();
            if (id == 0) return false;
            if (Cache.TryGetValue(id, out var v)) return v;
            if (config != null && config.LalafellCheck.TryGetValue(id.ToString(), out v)) return Cache[id] = v;
            return Refresh();
        }
    }

    /// <summary>
    /// Re-checks your own character and stores the result. Called every time the phone opens,
    /// so a fantasia or race change is picked up the next time you open the phone.
    /// </summary>
    public static bool Refresh()
    {
        var me = Plugin.ObjectTable.LocalPlayer;
        var id = ContentId();
        if (me == null || id == 0 || config == null) return false;
        var v = IsLalafell(me);
        Cache[id] = v;
        var key = id.ToString();
        if (!config!.LalafellCheck.TryGetValue(key, out var old) || old != v)
        {
            config!.LalafellCheck[key] = v;
            config!.Save();
        }
        return v;
    }

    private static unsafe ulong ContentId()
    {
        try
        {
            var ps = PlayerState.Instance();
            return ps != null ? ps->ContentId : 0;
        }
        catch (Exception) { return 0; }
    }
}
