using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;

namespace ModDoctor.PenumbraLink;

/// <summary>What one mod changes, read from its own json files (read-only).</summary>
public sealed class ModContent
{
    public string Dir = string.Empty;
    public string Description = string.Empty;
    /// <summary>Game paths changed by the options that are switched on.</summary>
    public HashSet<string> Paths = new(StringComparer.OrdinalIgnoreCase);
}

/// <summary>
/// Reads a mod's file list the way Penumbra stores it: meta.json (DefaultData + Groups, newer mods) or
/// default_mod.json + group_*.json (older mods). Only options that are switched on count; option conditions
/// are ignored, so a few paths may be listed that the mod doesn't actually use at the moment.
/// </summary>
public static class ModFiles
{
    public static ModContent Read(string modRoot, string dir, ModSetting? setting)
    {
        var c = new ModContent { Dir = dir };
        var full = Path.Combine(modRoot, dir);
        try
        {
            var metaPath = Path.Combine(full, "meta.json");
            if (File.Exists(metaPath))
            {
                var meta = JObject.Parse(File.ReadAllText(metaPath));
                c.Description = meta["Description"]?.ToString() ?? string.Empty;
                AddFiles(c.Paths, meta["DefaultData"]);
                if (meta["Groups"] is JArray groups)
                    foreach (var g in groups.OfType<JObject>()) AddGroup(c.Paths, g, setting);
            }

            var def = Path.Combine(full, "default_mod.json");
            if (File.Exists(def)) AddFiles(c.Paths, JObject.Parse(File.ReadAllText(def)));

            foreach (var f in Directory.EnumerateFiles(full, "group_*.json"))
                AddGroup(c.Paths, JObject.Parse(File.ReadAllText(f)), setting);
        }
        catch (Exception e)
        {
            Plugin.Log.Debug(e, $"ModDoctor: could not read the files of mod {dir}");
        }
        return c;
    }

    private static void AddFiles(HashSet<string> set, JToken? data)
    {
        if (data is not JObject o) return;
        if (o["Files"] is JObject files) foreach (var p in files.Properties()) set.Add(Norm(p.Name));
        if (o["FileSwaps"] is JObject swaps) foreach (var p in swaps.Properties()) set.Add(Norm(p.Name));
    }

    private static void AddGroup(HashSet<string> set, JObject g, ModSetting? setting)
    {
        var name = g["Name"]?.ToString() ?? string.Empty;
        var type = g["Type"]?.ToString() ?? "Single";
        var options = (g["Options"] as JArray)?.OfType<JObject>().ToList() ?? new();
        if (options.Count == 0 && g["Containers"] == null) return;

        // Which options are on: from the collection's settings, or the mod's defaults.
        var on = new bool[options.Count];
        if (setting != null && setting.Options.TryGetValue(name, out var chosen))
        {
            for (var i = 0; i < options.Count; i++)
                on[i] = chosen.Contains(options[i]["Name"]?.ToString() ?? string.Empty, StringComparer.Ordinal);
        }
        else
        {
            var def = g["DefaultSettings"]?.Value<long?>() ?? 0;
            for (var i = 0; i < options.Count; i++)
                on[i] = type == "Single" ? def == i : (def & (1L << i)) != 0;
        }

        if (type == "Combining" && g["Containers"] is JArray containers)
        {
            var mask = 0;
            for (var i = 0; i < on.Length && i < 30; i++) if (on[i]) mask |= 1 << i;
            if (mask < containers.Count) AddFiles(set, containers[mask]);
            return;
        }

        for (var i = 0; i < options.Count; i++)
            if (on[i]) AddFiles(set, options[i]);
    }

    public static string Norm(string gamePath) => gamePath.Replace('\\', '/').Trim().ToLowerInvariant();
}
