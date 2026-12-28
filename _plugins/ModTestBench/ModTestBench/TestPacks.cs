using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Threading.Tasks;
using Newtonsoft.Json.Linq;

namespace ModTestBench;

public sealed record TestPack(string Path, string File, string Folder, DateTime Written, long Size, string ModName);

/// <summary>
/// Finds .pmp test packs in the custom mods folder (read only, newest first). Installing them is up to you:
/// this never calls Penumbra's install.
/// </summary>
public sealed class TestPacks
{
    private const int MaxShown = 12;
    private volatile IReadOnlyList<TestPack> packs = Array.Empty<TestPack>();
    private Task? scan;

    public IReadOnlyList<TestPack> Packs => packs;
    public bool Busy => scan is { IsCompleted: false };
    public DateTime LastScan { get; private set; } = DateTime.MinValue;

    public void Refresh(string folder)
    {
        if (Busy) return;
        LastScan = DateTime.Now;
        scan = Task.Run(() =>
        {
            var found = new List<TestPack>();
            try
            {
                if (Directory.Exists(folder)) Walk(new DirectoryInfo(folder), 0, found);
            }
            catch (Exception e) { Plugin.Log.Debug(e, "ModTestBench: could not look for test packs"); }
            var top = found.OrderByDescending(p => p.Written).Take(MaxShown)
                .Select(p => p with { ModName = ReadModName(p.Path) }).ToList();
            packs = top;
        });
    }

    private static void Walk(DirectoryInfo dir, int depth, List<TestPack> found)
    {
        try
        {
            foreach (var f in dir.EnumerateFiles("*.pmp"))
                found.Add(new TestPack(f.FullName, f.Name, dir.Name, f.LastWriteTime, f.Length, string.Empty));
            if (depth >= 3) return;
            foreach (var d in dir.EnumerateDirectories())
            {
                // Skip work folders, tools, plugins and build output.
                if (d.Name.StartsWith('_') || d.Name.StartsWith('.') || d.Name is "bin" or "obj" or "node_modules") continue;
                if ((d.Attributes & FileAttributes.ReparsePoint) != 0) continue;
                Walk(d, depth + 1, found);
            }
        }
        catch (Exception e) { Plugin.Log.Debug(e, $"ModTestBench: could not read {dir.FullName}"); }
    }

    /// <summary>The mod name inside the pack (meta.json), so it can be found in Penumbra's list once installed.</summary>
    private static string ReadModName(string path)
    {
        try
        {
            using var zip = ZipFile.OpenRead(path);
            var meta = zip.Entries.FirstOrDefault(e => e.FullName.Equals("meta.json", StringComparison.OrdinalIgnoreCase));
            if (meta == null || meta.Length > 1_000_000) return string.Empty;
            using var r = new StreamReader(meta.Open());
            return JObject.Parse(r.ReadToEnd())["Name"]?.ToString() ?? string.Empty;
        }
        catch { return string.Empty; }
    }
}
