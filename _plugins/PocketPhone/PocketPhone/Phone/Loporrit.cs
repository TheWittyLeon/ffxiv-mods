using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;

namespace PocketPhone.Phone;

/// <summary>
/// Read-only bits of Loporrit Sync for the Sync and Shell Chat apps. Only its public IPC and two harmless files
/// (syncshells.json: shell numbers; notes.json: your shell notes). Never its config.json/server.json (keys), never writes.
/// </summary>
public static class Loporrit
{
    public sealed record Shell(int Number, string Gid, string Note, bool Enabled);

    public static bool Loaded => Plugin.PluginInterface.InstalledPlugins.Any(p => p.IsLoaded && p.InternalName == "LoporritSync");

    private static string Dir => Path.Combine(Plugin.PluginInterface.ConfigFile.Directory!.FullName, "LoporritSync");

    private static List<Shell>? cache;
    private static DateTime cacheAt;

    /// <summary>Your syncshells as Loporrit numbers them, with your notes. Re-read at most every 30 seconds.</summary>
    public static List<Shell> Shells()
    {
        if (cache != null && (DateTime.Now - cacheAt).TotalSeconds < 30) return cache;
        cacheAt = DateTime.Now;
        var list = new List<Shell>();
        try
        {
            var notes = new Dictionary<string, string>();
            var np = Path.Combine(Dir, "notes.json");
            if (File.Exists(np))
                foreach (var server in (ReadJson(np)["ServerNotes"] as JObject)?.Properties() ?? Enumerable.Empty<JProperty>())
                    foreach (var g in (server.Value["GidServerComments"] as JObject)?.Properties() ?? Enumerable.Empty<JProperty>())
                        notes[g.Name] = (string?)g.Value ?? string.Empty;
            var sp = Path.Combine(Dir, "syncshells.json");
            if (File.Exists(sp))
                foreach (var server in (ReadJson(sp)["ServerShellStorage"] as JObject)?.Properties() ?? Enumerable.Empty<JProperty>())
                    foreach (var g in (server.Value["GidShellConfig"] as JObject)?.Properties() ?? Enumerable.Empty<JProperty>())
                        list.Add(new Shell((int?)g.Value["ShellNumber"] ?? 0, g.Name, notes.GetValueOrDefault(g.Name, string.Empty), (bool?)g.Value["Enabled"] ?? true));
        }
        catch (Exception e) { Plugin.Log.Warning(e, "Loporrit: couldn't read the shell list"); }
        return cache = list.Where(s => s.Number > 0).OrderBy(s => s.Number).ToList();
    }

    private static JObject ReadJson(string path)
    {
        using var fs = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
        using var sr = new StreamReader(fs);
        return JObject.Parse(sr.ReadToEnd());
    }

    /// <summary>How many characters Loporrit is syncing right now (its own IPC); null when it can't be asked.</summary>
    public static int? SyncedNearby()
    {
        if (!Loaded) return null;
        foreach (var gate in new[] { "LoporritSync.GetHandledAddresses", "MareSynchronos.GetHandledAddresses" })
        {
            try { return Plugin.PluginInterface.GetIpcSubscriber<List<nint>>(gate).InvokeFunc()?.Count ?? 0; }
            catch { /* try the next name */ }
        }
        return null;
    }

    /// <summary>The chat command for a shell: /ss2, or /lss2 when another plugin took /ss first.</summary>
    public static string? Command(int number)
    {
        foreach (var c in new[] { $"/ss{number}", $"/lss{number}" })
            if (GameChat.HasPluginCommand(c)) return c;
        return null;
    }
}
