using System;
using System.Collections.Generic;
using System.IO;
using Penumbra.Api.IpcSubscribers;

namespace CrashWitness;

/// <summary>
/// Listens to Penumbra's "resource path resolved for a game object" event. The handler can run on any thread and
/// very often, so it only drops the raw values into a ring buffer. The framework thread drains that buffer a few
/// times a second, works out who each file was for and where it came from, and hands the result to the log writer.
/// </summary>
public sealed class Recorder : IDisposable
{
    private const int RingSize = 2000;
    private const int LiveSize = 2000;

    private struct RawLoad
    {
        public long Ms;
        public nint Obj;
        public string Game;
        public string Local;
    }

    private static readonly string[] Extensions = [".mdl", ".tex", ".mtrl", ".sklb", ".pap", ".avfx"];

    private readonly Plugin plugin;
    private readonly object gate = new();
    private readonly RawLoad[] ring = new RawLoad[RingSize];
    private int head;
    private int count;
    private readonly List<RawLoad> drainBuf = new(RingSize);

    private readonly IDisposable? resolvedEvent;
    private readonly GetModDirectory getModDirectory;
    private string modDirectory = string.Empty;
    private DateTime nextModDirCheck = DateTime.MinValue;
    private DateTime nextDrain = DateTime.MinValue;

    private readonly object liveGate = new();
    private readonly LinkedList<LoadEntry> live = new();

    private volatile bool recordGameFiles;

    public long Recorded { get; private set; }
    public long Dropped { get; private set; }
    public bool PenumbraFound { get; private set; }
    public string ModDirectory => modDirectory;

    public Recorder(Plugin plugin)
    {
        this.plugin = plugin;
        recordGameFiles = plugin.Config.RecordGameFiles;
        getModDirectory = new GetModDirectory(Plugin.PluginInterface);
        try
        {
            resolvedEvent = GameObjectResourcePathResolved.Subscriber(Plugin.PluginInterface, OnResolved);
        }
        catch (Exception e)
        {
            Plugin.Log.Warning(e, "Could not subscribe to Penumbra's resolved-path event");
        }
    }

    public bool RecordGameFiles
    {
        get => recordGameFiles;
        set => recordGameFiles = value;
    }

    // Runs on whatever thread Penumbra resolves on. Keep it tiny.
    private void OnResolved(nint gameObject, string gamePath, string localPath)
    {
        if (gamePath == null || localPath == null || !IsInteresting(gamePath)) return;
        if (!recordGameFiles && string.Equals(gamePath, localPath, StringComparison.Ordinal)) return;

        var item = new RawLoad { Ms = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds(), Obj = gameObject, Game = gamePath, Local = localPath };
        lock (gate)
        {
            ring[(head + count) % RingSize] = item;
            if (count < RingSize) count++;
            else
            {
                head = (head + 1) % RingSize;
                Dropped++;
            }
        }
    }

    private static bool IsInteresting(string path)
    {
        foreach (var ext in Extensions)
            if (path.EndsWith(ext, StringComparison.OrdinalIgnoreCase)) return true;
        return false;
    }

    /// <summary>Framework thread only.</summary>
    public void Update()
    {
        var now = DateTime.UtcNow;
        if (now >= nextModDirCheck)
        {
            nextModDirCheck = now.AddSeconds(30);
            try
            {
                var dir = getModDirectory.Invoke() ?? string.Empty;
                modDirectory = dir.Length > 0 ? Path.TrimEndingDirectorySeparator(dir.Replace('/', '\\')) : string.Empty;
                PenumbraFound = true;
            }
            catch
            {
                PenumbraFound = false;
            }
        }

        if (now < nextDrain) return;
        nextDrain = now.AddMilliseconds(250);

        drainBuf.Clear();
        lock (gate)
        {
            for (var i = 0; i < count; i++)
            {
                var idx = (head + i) % RingSize;
                drainBuf.Add(ring[idx]);
                ring[idx] = default;
            }
            head = 0;
            count = 0;
        }
        if (drainBuf.Count == 0) return;

        // Map addresses to owners once per batch.
        var owners = BuildOwnerMap();
        var entries = new List<LoadEntry>(drainBuf.Count);
        foreach (var raw in drainBuf)
        {
            var local = CleanLocal(raw.Local);
            var e = new LoadEntry
            {
                Ms = raw.Ms,
                Owner = raw.Obj != nint.Zero && owners.TryGetValue(raw.Obj, out var o) ? o : "unknown",
                GamePath = raw.Game,
                LocalPath = local,
                Source = ClassifySource(local, raw.Game),
            };
            entries.Add(e);
        }
        drainBuf.Clear();

        Recorded += entries.Count;
        plugin.Store.Enqueue(entries);
        lock (liveGate)
        {
            foreach (var e in entries)
            {
                live.AddFirst(e);
                if (live.Count > LiveSize) live.RemoveLast();
            }
        }
    }

    private static Dictionary<nint, string> BuildOwnerMap()
    {
        var map = new Dictionary<nint, string>();
        var self = Plugin.ObjectTable.LocalPlayer?.Address ?? nint.Zero;
        foreach (var obj in Plugin.ObjectTable)
        {
            var addr = obj.Address;
            if (addr == nint.Zero || map.ContainsKey(addr)) continue;
            var idx = obj.ObjectIndex;
            if (addr == self || idx == 0) { map[addr] = "you"; continue; }
            var kind = obj.ObjectKind.ToString() switch
            {
                "Player" or "Pc" => "player",
                "Companion" => "minion",
                "MountType" or "Mount" => "mount",
                "Ornament" => "accessory",
                "Retainer" => "retainer",
                "BattleNpc" or "EventNpc" => "npc",
                "Housing" or "HousingEventObject" => "housing",
                "Cutscene" => "gpose",
                _ => "object",
            };
            // Slots 200+ hold cutscene and GPose copies of characters.
            if (idx is >= 200 and < 440 && (kind is "player" or "npc" or "minion" or "mount" or "accessory")) kind = "gpose";
            map[addr] = $"{kind}:{idx}";
        }
        return map;
    }

    /// <summary>Penumbra sometimes prefixes local paths with "|collection_data|". Strip that and normalise slashes.</summary>
    private static string CleanLocal(string local)
    {
        if (local.Length > 0 && local[0] == '|')
        {
            var end = local.IndexOf('|', 1);
            if (end > 0) local = local[(end + 1)..];
        }
        return local.Replace('/', '\\');
    }

    private string ClassifySource(string local, string game)
    {
        if (local.Length < 3 || !(local[1] == ':' || local.StartsWith("\\\\", StringComparison.Ordinal))
            || string.Equals(local.Replace('\\', '/'), game, StringComparison.OrdinalIgnoreCase))
            return "game";

        var md = modDirectory;
        if (md.Length > 0 && local.Length > md.Length + 1
            && local.StartsWith(md, StringComparison.OrdinalIgnoreCase) && local[md.Length] == '\\')
        {
            var rest = local[(md.Length + 1)..];
            var slash = rest.IndexOf('\\');
            return "mod:" + (slash > 0 ? rest[..slash] : rest);
        }

        var dir = Path.GetDirectoryName(local) ?? local;
        return "sync:" + dir;
    }

    /// <summary>Newest first. Safe from the draw thread.</summary>
    public List<LoadEntry> LiveSnapshot(int max, Func<LoadEntry, bool>? filter = null)
    {
        var list = new List<LoadEntry>(max);
        lock (liveGate)
        {
            foreach (var e in live)
            {
                if (filter != null && !filter(e)) continue;
                list.Add(e);
                if (list.Count >= max) break;
            }
        }
        return list;
    }

    public void Dispose()
    {
        try { resolvedEvent?.Dispose(); }
        catch { /* Penumbra gone */ }
    }
}
