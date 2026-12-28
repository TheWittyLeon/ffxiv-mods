using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using ModDoctor.PenumbraLink;
using Newtonsoft.Json;

namespace ModDoctor.Checks;

public sealed class FileReport
{
    public string ModDir = string.Empty;
    public string ModName = string.Empty;
    public string RelPath = string.Empty;
    public Severity Severity;
    public List<string> Reasons = new();
}

public sealed class ScanReport
{
    public DateTime Finished;
    public bool Cancelled;
    public int ModsChecked;
    public int FilesChecked;
    public int FromCache;
    public TimeSpan Took;
    /// <summary>Only files with something to say (not Ok).</summary>
    public List<FileReport> Problems = new();
    /// <summary>Mod folders switched on in your character's collection when the scan ran; null if unknown.</summary>
    public HashSet<string>? Enabled;
    public string CollectionName = string.Empty;

    public int Count(Severity s) => Problems.Count(p => p.Severity == s);
}

/// <summary>Checks every .mdl in Penumbra's mods on a background task. Results are cached by path, size and time.</summary>
public sealed class ModelScanner : IDisposable
{
    /// <summary>Bump when the checks change, so old cached answers are thrown away.</summary>
    private const int CacheVersion = 2;

    private sealed class CacheEntry
    {
        public long Size { get; set; }
        public long Mtime { get; set; }
        public Severity Severity { get; set; }
        public List<string> Reasons { get; set; } = new();
    }

    private sealed class CacheFile
    {
        public int Version { get; set; }
        public Dictionary<string, CacheEntry> Entries { get; set; } = new(StringComparer.OrdinalIgnoreCase);
    }

    private readonly PenumbraBridge penumbra;
    private readonly string cachePath;
    private CancellationTokenSource? cts;
    private Task? task;

    private volatile ScanReport? last;
    private volatile string status = string.Empty;
    private volatile string currentFile = string.Empty;
    private int done;
    private int total;

    public event Action<ScanReport>? Finished;

    public ModelScanner(PenumbraBridge penumbra)
    {
        this.penumbra = penumbra;
        cachePath = Path.Combine(Plugin.PluginInterface.GetPluginConfigDirectory(), "model-cache.json");
    }

    public bool Running => task is { IsCompleted: false };
    public ScanReport? Last => last;
    public string Status => status;
    public string CurrentFile => currentFile;
    public int Done => Volatile.Read(ref done);
    public int Total => Volatile.Read(ref total);

    public void Start()
    {
        if (Running) return;
        cts?.Dispose();
        cts = new CancellationTokenSource();
        var token = cts.Token;
        status = "Asking Penumbra for your mods...";
        Interlocked.Exchange(ref done, 0);
        Interlocked.Exchange(ref total, 0);
        task = Task.Run(async () =>
        {
            try
            {
                var snap = await penumbra.TakeAsync(true, false).ConfigureAwait(false);
                if (!snap.HasMods)
                {
                    status = snap.Error.Length > 0 ? snap.Error : "Penumbra lists no mods.";
                    return;
                }
                var report = Scan(snap, token);
                last = report;
                status = report.Cancelled ? "Scan cancelled (partial results below)." : string.Empty;
                Plugin.Log.Information($"ModDoctor: scan {(report.Cancelled ? "cancelled" : "done")}: {report.FilesChecked} models in {report.ModsChecked} mods, " +
                                       $"{report.Count(Severity.Broken)} broken, {report.Count(Severity.Suspicious)} suspicious, {report.FromCache} from cache, {report.Took.TotalSeconds:0.0}s");
                if (!token.IsCancellationRequested) Finished?.Invoke(report);
            }
            catch (Exception e)
            {
                Plugin.Log.Error(e, "ModDoctor: scan failed");
                status = $"The scan stopped with an error: {e.Message}";
            }
            finally
            {
                currentFile = string.Empty;
            }
        }, token);
    }

    public void Cancel() => cts?.Cancel();

    private ScanReport Scan(PenumbraSnapshot snap, CancellationToken token)
    {
        var started = DateTime.Now;
        var report = new ScanReport();
        if (snap.Ok)
        {
            report.Enabled = snap.Settings.Where(kv => kv.Value.Enabled).Select(kv => kv.Key).ToHashSet(StringComparer.OrdinalIgnoreCase);
            report.CollectionName = snap.CollectionName;
        }
        status = "Looking for model files...";

        var files = new List<(string Dir, string Path)>();
        foreach (var dir in snap.Mods.Keys)
        {
            if (token.IsCancellationRequested) break;
            var full = Path.Combine(snap.ModRoot, dir);
            if (!Directory.Exists(full)) continue;
            report.ModsChecked++;
            try
            {
                foreach (var f in Directory.EnumerateFiles(full, "*.mdl", SearchOption.AllDirectories)) files.Add((dir, f));
            }
            catch (Exception e)
            {
                Plugin.Log.Debug(e, $"ModDoctor: could not list files of {dir}");
            }
        }
        Interlocked.Exchange(ref total, files.Count);
        status = "Checking models...";

        var cache = LoadCache();
        var newCache = new CacheFile { Version = CacheVersion };
        // Keep entries of files we didn't get to (cancel), so the next scan still benefits.
        foreach (var (k, v) in cache.Entries) newCache.Entries[k] = v;

        foreach (var (dir, path) in files)
        {
            if (token.IsCancellationRequested)
            {
                report.Cancelled = true;
                break;
            }
            var root = Path.Combine(snap.ModRoot, dir);
            currentFile = $"{snap.NameOf(dir)}: {Path.GetRelativePath(root, path)}";

            CacheEntry? entry = null;
            long size = 0, mtime = 0;
            try
            {
                var fi = new FileInfo(path);
                size = fi.Length;
                mtime = fi.LastWriteTimeUtc.Ticks;
                if (cache.Entries.TryGetValue(path, out var c) && c.Size == size && c.Mtime == mtime)
                {
                    entry = c;
                    report.FromCache++;
                }
            }
            catch
            {
                // Checked (and reported) below.
            }

            if (entry == null)
            {
                var r = ModelChecker.Check(path, LuminaParse);
                entry = new CacheEntry { Size = size, Mtime = mtime, Severity = r.Severity, Reasons = r.Reasons };
                newCache.Entries[path] = entry;
            }

            report.FilesChecked++;
            Interlocked.Increment(ref done);
            if (entry.Severity != Severity.Ok)
                report.Problems.Add(new FileReport
                {
                    ModDir = dir,
                    ModName = snap.NameOf(dir),
                    RelPath = Path.GetRelativePath(root, path),
                    Severity = entry.Severity,
                    Reasons = entry.Reasons,
                });
        }

        // Forget files that no longer exist (only after a full scan, so a cancel doesn't drop good entries).
        if (!report.Cancelled)
        {
            var seen = files.Select(f => f.Path).ToHashSet(StringComparer.OrdinalIgnoreCase);
            foreach (var k in newCache.Entries.Keys.Where(k => !seen.Contains(k)).ToList()) newCache.Entries.Remove(k);
        }
        SaveCache(newCache);

        report.Problems = report.Problems
            .OrderByDescending(p => p.Severity)
            .ThenBy(p => p.ModName, StringComparer.OrdinalIgnoreCase)
            .ThenBy(p => p.RelPath, StringComparer.OrdinalIgnoreCase)
            .ToList();
        report.Finished = DateTime.Now;
        report.Took = report.Finished - started;
        return report;
    }

    private static Lumina.Data.Files.MdlFile LuminaParse(string path)
        => Plugin.DataManager.GameData.GetFileFromDisk<Lumina.Data.Files.MdlFile>(path)
           ?? throw new InvalidDataException("Lumina returned nothing.");

    private CacheFile LoadCache()
    {
        try
        {
            if (File.Exists(cachePath))
            {
                var c = JsonConvert.DeserializeObject<CacheFile>(File.ReadAllText(cachePath));
                if (c != null && c.Version == CacheVersion)
                {
                    c.Entries = new Dictionary<string, CacheEntry>(c.Entries, StringComparer.OrdinalIgnoreCase);
                    return c;
                }
            }
        }
        catch (Exception e)
        {
            Plugin.Log.Debug(e, "ModDoctor: model cache unreadable, starting fresh");
        }
        return new CacheFile { Version = CacheVersion };
    }

    private void SaveCache(CacheFile c)
    {
        try
        {
            Directory.CreateDirectory(Path.GetDirectoryName(cachePath)!);
            var tmp = cachePath + ".tmp";
            File.WriteAllText(tmp, JsonConvert.SerializeObject(c));
            File.Move(tmp, cachePath, true);
        }
        catch (Exception e)
        {
            Plugin.Log.Warning(e, "ModDoctor: could not save the model cache");
        }
    }

    public void ClearCache()
    {
        if (Running) return;
        try { File.Delete(cachePath); }
        catch (Exception e) { Plugin.Log.Debug(e, "ModDoctor: could not delete the model cache"); }
    }

    public void Dispose()
    {
        try
        {
            cts?.Cancel();
            task?.Wait(TimeSpan.FromSeconds(1));
        }
        catch
        {
            // Cancelled or faulted: nothing more to do.
        }
        cts?.Dispose();
    }
}
