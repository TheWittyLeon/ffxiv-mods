using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;

namespace ModDoctor.PenumbraLink;

public sealed class Contender
{
    public string Dir = string.Empty;
    public string Name = string.Empty;
    public int Priority;
}

public sealed class WinRow
{
    public string GamePath = string.Empty;
    /// <summary>What actually loads: a path inside the winning mod, or the game path itself.</summary>
    public string Source = string.Empty;
    /// <summary>Winning mod, or null for an unmodded game file / a file from outside your mod folder.</summary>
    public Contender? Winner;
    public bool FromOutside;
    /// <summary>Other enabled mods that change the same game path, highest priority first.</summary>
    public List<Contender> HiddenUnder = new();
}

public sealed class LayerIssue
{
    public Contender AddOn = new();
    public Contender Base = new();
    public int SharedFiles;
    public string Why = string.Empty;
    public string Fix => Base.Priority == AddOn.Priority
        ? $"In Penumbra, raise \"{AddOn.Name}\" above \"{Base.Name}\" (both are at priority {Base.Priority}; set the add-on to {Base.Priority + 1} or more)."
        : $"In Penumbra, raise \"{AddOn.Name}\" above \"{Base.Name}\" (set its priority to {Base.Priority + 1} or more; it is {AddOn.Priority} now).";
}

public sealed class AnalysisResult
{
    public string Error = string.Empty;
    public string CollectionName = string.Empty;
    public DateTime Taken;
    public int EnabledMods;
    public List<WinRow> Rows = new();
    public List<LayerIssue> Layers = new();
}

/// <summary>Works out who wins each file on your character and which layered mods are in the wrong order. Read-only.</summary>
public sealed class Analyzer : IDisposable
{
    public const int MinNameLengthForMention = 4;
    private const string BodySeX = "The Body SE-X";
    private const string BodySe = "The Body SE";

    private readonly PenumbraBridge penumbra;
    private CancellationTokenSource? cts;
    private Task? task;
    private volatile AnalysisResult? last;
    private volatile string status = string.Empty;

    public Analyzer(PenumbraBridge penumbra) => this.penumbra = penumbra;

    public bool Running => task is { IsCompleted: false };
    public AnalysisResult? Last => last;
    public string Status => status;

    public void Start()
    {
        if (Running) return;
        cts?.Dispose();
        cts = new CancellationTokenSource();
        var token = cts.Token;
        status = "Asking Penumbra...";
        task = Task.Run(async () =>
        {
            try
            {
                var snap = await penumbra.TakeAsync(true, true).ConfigureAwait(false);
                if (token.IsCancellationRequested) return;
                if (!snap.Ok)
                {
                    status = snap.Error;
                    return;
                }
                status = "Reading mod file lists...";
                last = Analyze(snap, token);
                status = string.Empty;
            }
            catch (Exception e)
            {
                Plugin.Log.Error(e, "ModDoctor: analysis failed");
                status = $"Stopped with an error: {e.Message}";
            }
        }, token);
    }

    private static AnalysisResult Analyze(PenumbraSnapshot snap, CancellationToken token)
    {
        var result = new AnalysisResult { CollectionName = snap.CollectionName, Taken = snap.Taken };
        var root = Path.GetFullPath(snap.ModRoot).TrimEnd('\\', '/') + Path.DirectorySeparatorChar;

        // Enabled mods and what they change.
        var enabled = new List<(Contender Mod, ModContent Content)>();
        foreach (var (dir, st) in snap.Settings)
        {
            if (token.IsCancellationRequested) return result;
            if (!st.Enabled) continue;
            var c = ModFiles.Read(snap.ModRoot, dir, st);
            enabled.Add((new Contender { Dir = dir, Name = snap.NameOf(dir), Priority = st.Priority }, c));
        }
        result.EnabledMods = enabled.Count;

        var byPath = new Dictionary<string, List<Contender>>(StringComparer.OrdinalIgnoreCase);
        foreach (var (mod, content) in enabled)
            foreach (var p in content.Paths)
            {
                if (!byPath.TryGetValue(p, out var list)) byPath[p] = list = new();
                list.Add(mod);
            }

        // Who wins.
        var byDir = enabled.ToDictionary(e => e.Mod.Dir, e => e.Mod, StringComparer.OrdinalIgnoreCase);
        var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var (actual, games) in snap.InUse)
        {
            Contender? winner = null;
            var outside = false;
            var source = actual;
            string full;
            try { full = Path.IsPathRooted(actual) ? Path.GetFullPath(actual) : actual; }
            catch { full = actual; }
            if (Path.IsPathRooted(full))
            {
                if (full.StartsWith(root, StringComparison.OrdinalIgnoreCase))
                {
                    var rest = full[root.Length..];
                    var cut = rest.IndexOfAny(new[] { '\\', '/' });
                    var dir = cut > 0 ? rest[..cut] : rest;
                    winner = byDir.TryGetValue(dir, out var w) ? w : new Contender { Dir = dir, Name = snap.NameOf(dir), Priority = snap.Settings.TryGetValue(dir, out var ws) ? ws.Priority : 0 };
                    source = cut > 0 ? rest[(cut + 1)..] : rest;
                }
                else
                {
                    outside = true;
                }
            }

            foreach (var g in games)
            {
                var gp = ModFiles.Norm(g);
                if (!seen.Add(gp + "|" + actual)) continue;
                var row = new WinRow { GamePath = gp, Source = source, Winner = winner, FromOutside = outside };
                if (byPath.TryGetValue(gp, out var mods))
                    row.HiddenUnder = mods.Where(m => winner == null || !m.Dir.Equals(winner.Dir, StringComparison.OrdinalIgnoreCase))
                        .OrderByDescending(m => m.Priority).ThenBy(m => m.Name, StringComparer.OrdinalIgnoreCase).ToList();
                result.Rows.Add(row);
            }
        }
        result.Rows = result.Rows
            .OrderByDescending(r => r.HiddenUnder.Count > 0)
            .ThenByDescending(r => r.Winner != null || r.FromOutside)
            .ThenBy(r => r.GamePath, StringComparer.OrdinalIgnoreCase)
            .ToList();

        // Layer order.
        var pairs = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        void AddIssue(Contender addOn, ModContent addOnContent, Contender baseMod, ModContent baseContent, string why)
        {
            if (!pairs.Add(addOn.Dir + "|" + baseMod.Dir)) return;
            result.Layers.Add(new LayerIssue
            {
                AddOn = addOn,
                Base = baseMod,
                SharedFiles = addOnContent.Paths.Count(baseContent.Paths.Contains),
                Why = why,
            });
        }

        // (a) Built-in rule: The Body SE-X must sit above The Body SE.
        foreach (var a in enabled.Where(e => e.Mod.Name.Contains(BodySeX, StringComparison.OrdinalIgnoreCase)))
            foreach (var b in enabled.Where(e => e.Mod.Name.Contains(BodySe, StringComparison.OrdinalIgnoreCase)
                                                 && !e.Mod.Name.Contains(BodySeX, StringComparison.OrdinalIgnoreCase)))
                if (b.Mod.Priority >= a.Mod.Priority)
                    AddIssue(a.Mod, a.Content, b.Mod, b.Content, "The Body SE-X is an add-on for The Body SE and has to sit above it.");

        // (b) Heuristic: A's description names B, they change the same files, and B is not below A.
        foreach (var a in enabled)
        {
            if (token.IsCancellationRequested) break;
            if (a.Content.Description.Length == 0) continue;
            foreach (var b in enabled)
            {
                if (ReferenceEquals(a.Mod, b.Mod)) continue;
                var bName = b.Mod.Name.Trim();
                if (bName.Length < MinNameLengthForMention) continue;
                if (b.Mod.Priority < a.Mod.Priority) continue;
                var at = a.Content.Description.IndexOf(bName, StringComparison.OrdinalIgnoreCase);
                if (at < 0) continue;
                if (!a.Content.Paths.Overlaps(b.Content.Paths)) continue;
                var near = a.Content.Description.Substring(Math.Max(0, at - 80), Math.Min(a.Content.Description.Length - Math.Max(0, at - 80), bName.Length + 160));
                var why = near.Contains("requir", StringComparison.OrdinalIgnoreCase)
                    ? $"\"{a.Mod.Name}\" says \"{bName}\" is required, and they change the same files."
                    : $"\"{a.Mod.Name}\" mentions \"{bName}\" in its description, and they change the same files.";
                AddIssue(a.Mod, a.Content, b.Mod, b.Content, why);
            }
        }
        result.Layers = result.Layers.OrderBy(l => l.AddOn.Name, StringComparer.OrdinalIgnoreCase).ToList();
        return result;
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
