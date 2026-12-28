using System;
using System.Collections.Generic;

namespace PocketPhone.Phone;

/// <summary>
/// The one place the phone puts a temporary Customize+ body on you and takes it off again.
/// Every id Customize+ hands back is remembered in the config, so a body can still be removed after a reload.
/// </summary>
public static class CPlusTemp
{
    public static bool Set(string profileJson)
    {
        var (code, id) = Plugin.PluginInterface.GetIpcSubscriber<ushort, string, (int, Guid?)>("CustomizePlus.Profile.SetTemporaryProfileOnCharacter")
            .InvokeFunc(0, profileJson);
        Plugin.Log.Debug($"Customize+: temporary body set (code {code}, id {id})");
        if (id is { } g)
        {
            // A new temporary body replaces the old one on you, so only the latest id matters. Save to disk only
            // when going from none to one (previews set a body several times a second).
            var ids = Plugin.Instance.Config.CPlusTempIds;
            var first = ids.Count == 0;
            ids.Clear();
            ids.Add(g);
            if (first) Plugin.Instance.Config.Save();
        }
        return code == 0;
    }

    private static bool redrawQueued;

    /// <summary>
    /// Redraws you through Penumbra a moment later, so every bone is rebuilt at its new size (Customize+ can
    /// otherwise keep the old scaling). Several changes in a row give one redraw.
    /// </summary>
    public static void RedrawSoon()
    {
        if (redrawQueued) return;
        redrawQueued = true;
        Plugin.Framework.RunOnTick(() =>
        {
            redrawQueued = false;
            try { new Penumbra.Api.IpcSubscribers.RedrawObject(Plugin.PluginInterface).Invoke(0, Penumbra.Api.Enums.RedrawType.Redraw); }
            catch (Exception e) { Plugin.Log.Debug(e, "Customize+: redraw failed"); }
        }, delayTicks: 10);
    }

    /// <summary>Turns a saved Customize+ profile on or off, then redraws you.</summary>
    public static int Toggle(Guid id, bool on)
    {
        try
        {
            var code = Plugin.PluginInterface.GetIpcSubscriber<Guid, int>($"CustomizePlus.Profile.{(on ? "Enable" : "Disable")}ByUniqueId").InvokeFunc(id);
            RedrawSoon();
            return code;
        }
        catch { return -1; }
    }

    /// <summary>Removes every temporary Customize+ body the phone ever put on you.</summary>
    public static void Clear()
    {
        try
        {
            var code = Plugin.PluginInterface.GetIpcSubscriber<ushort, int>("CustomizePlus.Profile.DeleteTemporaryProfileOnCharacter").InvokeFunc(0);
            Plugin.Log.Information($"Customize+: remove temporary body on you (code {code})");
            if (code == 0) RedrawSoon();
        }
        catch (Exception e) { Plugin.Log.Debug(e, "Customize+: remove on character failed"); }

        var ids = Plugin.Instance.Config.CPlusTempIds;
        foreach (var id in new List<Guid>(ids))
        {
            try
            {
                var code = Plugin.PluginInterface.GetIpcSubscriber<Guid, int>("CustomizePlus.Profile.DeleteTemporaryProfileByUniqueId").InvokeFunc(id);
                Plugin.Log.Information($"Customize+: remove temporary body {id} (code {code})");
            }
            catch (Exception e) { Plugin.Log.Debug(e, "Customize+: remove by id failed"); }
        }
        if (ids.Count > 0) { ids.Clear(); Plugin.Instance.Config.Save(); }
    }
}
