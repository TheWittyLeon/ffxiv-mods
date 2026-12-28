using System;
using System.Buffers.Binary;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json;

namespace CrashWitness;

public sealed class CrashReport
{
    public string SessionId { get; set; } = string.Empty;
    public long SessionStartMs { get; set; }
    public long LastActivityMs { get; set; }
    public long DetectedMs { get; set; }
    /// <summary>Last loads before the end, newest first.</summary>
    public List<LoadEntry> Loads { get; set; } = new();
    /// <summary>Matching lines from dalamud.log in the crashed session's time window (read-only, local).</summary>
    public List<string> DalamudLog { get; set; } = new();
    /// <summary>Dalamud crash handler file for this crash, if one was written.</summary>
    public string CrashHandlerFile { get; set; } = string.Empty;
    /// <summary>Exception line, code and call stack from that file.</summary>
    public List<string> CrashHandlerSummary { get; set; } = new();

    public int BrokenModels => Loads.Count(l => l.Problem != null);

    public static DateTime ToLocal(long ms) => DateTimeOffset.FromUnixTimeMilliseconds(ms).LocalDateTime;
}

/// <summary>Runs on the writer thread at start-up: reads the old log files, never touches the game.</summary>
public static class CrashAnalyzer
{
    private const int KeepLoads = 100;

    public static (CrashReport? Report, bool IsNew) Analyze(string previousPath, string currentPath, string reportPath)
    {
        var lines = new List<string[]>();
        ReadInto(previousPath, lines);
        ReadInto(currentPath, lines);

        // Find the last session marker.
        var lastMarker = -1;
        for (var i = lines.Count - 1; i >= 0; i--)
        {
            if (lines[i][0] is "S" or "C" && lines[i].Length >= 3) { lastMarker = i; break; }
        }

        if (lastMarker >= 0)
        {
            var session = lines[lastMarker][2];
            var clean = false;
            for (var i = lastMarker + 1; i < lines.Count; i++)
                if (lines[i][0] == "X" && lines[i].Length >= 3 && lines[i][2] == session) { clean = true; break; }

            if (!clean)
            {
                var report = Build(lines, session);
                try { File.WriteAllText(reportPath, JsonSerializer.Serialize(report)); }
                catch (Exception e) { Plugin.Log.Warning(e, "CrashWitness: could not save the crash report"); }
                Plugin.Log.Information($"CrashWitness: last session {session} ended without a clean exit; {report.Loads.Count} recent loads, {report.BrokenModels} suspicious model(s).");
                return (report, true);
            }
        }

        // No new crash: bring back the last one we saw, if any.
        try
        {
            if (File.Exists(reportPath))
                return (JsonSerializer.Deserialize<CrashReport>(File.ReadAllText(reportPath)), false);
        }
        catch (Exception e)
        {
            Plugin.Log.Debug($"CrashWitness: old report unreadable: {e.Message}");
        }
        return (null, false);
    }

    private static void ReadInto(string path, List<string[]> into)
    {
        if (!File.Exists(path)) return;
        using var fs = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
        using var sr = new StreamReader(fs, Encoding.UTF8);
        while (sr.ReadLine() is { } line)
        {
            if (line.Length < 3) continue;
            into.Add(line.Split('\t'));
        }
    }

    private static CrashReport Build(List<string[]> lines, string session)
    {
        var report = new CrashReport { SessionId = session, DetectedMs = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() };

        // The session's lines start at its first S/C marker.
        var first = lines.FindIndex(l => l[0] is "S" or "C" && l.Length >= 3 && l[2] == session);
        if (first < 0) first = 0;
        if (long.TryParse(lines[first].ElementAtOrDefault(1), out var start)) report.SessionStartMs = start;

        var loads = new List<LoadEntry>();
        for (var i = first; i < lines.Count; i++)
        {
            var e = LoadEntry.FromLine(lines[i]);
            if (e != null) loads.Add(e);
        }
        report.LastActivityMs = loads.Count > 0 ? loads[^1].Ms : report.SessionStartMs;

        var recent = loads.Skip(Math.Max(0, loads.Count - KeepLoads)).Reverse().ToList();
        var checkedFiles = new Dictionary<string, string?>(StringComparer.OrdinalIgnoreCase);
        foreach (var e in recent)
        {
            if (!e.IsModel || !e.IsReplaced || e.LocalPath.Length < 3) continue;
            if (!checkedFiles.TryGetValue(e.LocalPath, out var problem))
            {
                problem = ModelCheck.Check(e.LocalPath);
                checkedFiles[e.LocalPath] = problem;
            }
            e.Problem = problem;
        }
        report.Loads = recent;

        try { report.DalamudLog = DalamudLogScan.Scan(report.SessionStartMs, report.LastActivityMs); }
        catch (Exception ex) { Plugin.Log.Debug($"CrashWitness: dalamud.log scan skipped: {ex.Message}"); }
        try { DalamudLogScan.ReadCrashHandler(report); }
        catch (Exception ex) { Plugin.Log.Debug($"CrashWitness: crash handler file skipped: {ex.Message}"); }
        return report;
    }
}

/// <summary>Quick read-only sanity check of an FFXIV .mdl header.</summary>
public static class ModelCheck
{
    private const int HeaderSize = 0x44;

    /// <returns>Null when the file looks fine, else a plain-language description of the problem.</returns>
    public static string? Check(string path)
    {
        try
        {
            var fi = new FileInfo(path);
            if (!fi.Exists) return "File is missing now (it may have been a temporary file)";
            var len = fi.Length;
            if (len < HeaderSize) return $"File is too small to be a model ({len} bytes)";

            Span<byte> h = stackalloc byte[HeaderSize];
            using (var fs = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
                fs.ReadExactly(h);

            var version = BinaryPrimitives.ReadUInt32LittleEndian(h);
            long stackSize = BinaryPrimitives.ReadUInt32LittleEndian(h[4..]);
            long runtimeSize = BinaryPrimitives.ReadUInt32LittleEndian(h[8..]);
            int lodCount = h[64];

            if (version is not (0x01000005 or 0x01000006))
                return $"Unusual model version 0x{version:X8} (expected 0x01000005 or 0x01000006)";

            var dataStart = HeaderSize + stackSize + runtimeSize;
            if (dataStart > len)
                return $"Header says model data starts at {dataStart} but the file is only {len} bytes (cut short or corrupt)";
            if (lodCount is 0 or > 3)
                return $"Header says {lodCount} detail levels (should be 1 to 3)";

            for (var i = 0; i < lodCount; i++)
            {
                long vOff = BinaryPrimitives.ReadUInt32LittleEndian(h[(16 + 4 * i)..]);
                long iOff = BinaryPrimitives.ReadUInt32LittleEndian(h[(28 + 4 * i)..]);
                long vSize = BinaryPrimitives.ReadUInt32LittleEndian(h[(40 + 4 * i)..]);
                long iSize = BinaryPrimitives.ReadUInt32LittleEndian(h[(52 + 4 * i)..]);
                if (vOff + vSize > len)
                    return $"Detail level {i}: vertex data runs past the end of the file ({vOff}+{vSize} > {len})";
                if (iOff + iSize > len)
                    return $"Detail level {i}: index data runs past the end of the file ({iOff}+{iSize} > {len})";
                if ((vSize > 0 && vOff < dataStart) || (iSize > 0 && iOff < dataStart))
                    return $"Detail level {i}: data points back inside the header (corrupt offsets)";
            }
            return null;
        }
        catch (Exception e)
        {
            return $"Couldn't read the file: {e.Message}";
        }
    }
}

/// <summary>Read-only look at Dalamud's own log for errors in the crashed session's time window.</summary>
public static class DalamudLogScan
{
    private const long MaxRead = 16L * 1024 * 1024;
    private static readonly string[] Keys =
        ["[ERR]", "[FTL]", "AccessViolation", "access violation", "crash", "Unhandled", "ModelResourceHandle", "Penumbra"];

    private static bool IsModelishLine(string line)
        => line.Contains(".mdl", StringComparison.OrdinalIgnoreCase) || line.Contains(".tex", StringComparison.OrdinalIgnoreCase)
           || line.Contains(".mtrl", StringComparison.OrdinalIgnoreCase) || line.Contains(".sklb", StringComparison.OrdinalIgnoreCase)
           || line.Contains(".pap", StringComparison.OrdinalIgnoreCase) || line.Contains(".avfx", StringComparison.OrdinalIgnoreCase);

    /// <summary>Finds a dalamud_appcrash_*.log written around the end of the crashed session and pulls the key lines.</summary>
    public static void ReadCrashHandler(CrashReport report)
    {
        if (report.SessionStartMs <= 0) return;
        var dir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "XIVLauncher");
        if (!Directory.Exists(dir)) return;
        var from = CrashReport.ToLocal(report.SessionStartMs);
        var to = CrashReport.ToLocal(report.LastActivityMs).AddMinutes(30);
        var file = new DirectoryInfo(dir).GetFiles("dalamud_appcrash_*.log")
            .Where(f => f.LastWriteTime >= from && f.LastWriteTime <= to)
            .OrderByDescending(f => f.LastWriteTime)
            .FirstOrDefault();
        if (file == null) return;

        report.CrashHandlerFile = file.FullName;
        using var fs = new FileStream(file.FullName, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
        using var sr = new StreamReader(fs, Encoding.UTF8);
        var inStack = false;
        var read = 0;
        while (sr.ReadLine() is { } line && read++ < 400)
        {
            if (line.StartsWith("Unhandled", StringComparison.Ordinal) || line.StartsWith("Code:", StringComparison.Ordinal)
                || line.StartsWith("System Time:", StringComparison.Ordinal))
                report.CrashHandlerSummary.Add(line.Trim());
            else if (line.StartsWith("Call Stack", StringComparison.Ordinal)) inStack = true;
            else if (inStack && line.StartsWith('}')) break;
            else if (inStack && line.Trim() != "{" && report.CrashHandlerSummary.Count < 40)
                report.CrashHandlerSummary.Add("  " + line.Trim().Replace('\t', ' '));
        }
    }

    public static List<string> Scan(long fromMs, long toMs)
    {
        var result = new List<string>();
        var path = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "XIVLauncher", "dalamud.log");
        if (!File.Exists(path) || fromMs <= 0) return result;

        var from = CrashReport.ToLocal(fromMs).AddMinutes(-1);
        var to = CrashReport.ToLocal(toMs).AddMinutes(3);

        using var fs = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
        if (fs.Length > MaxRead) fs.Seek(-MaxRead, SeekOrigin.End);
        using var sr = new StreamReader(fs, Encoding.UTF8);
        if (fs.Position > 0) sr.ReadLine(); // partial line

        var inWindow = false;
        while (sr.ReadLine() is { } line)
        {
            if (line.Length >= 19 && char.IsDigit(line[0])
                && DateTime.TryParseExact(line[..19], "yyyy-MM-dd HH:mm:ss", CultureInfo.InvariantCulture, DateTimeStyles.None, out var t))
            {
                if (t > to) break;
                inWindow = t >= from;
            }
            if (!inWindow) continue;
            // Penumbra lines are only interesting when they are warnings/errors.
            var hit = false;
            foreach (var k in Keys)
            {
                if (!line.Contains(k, StringComparison.OrdinalIgnoreCase)) continue;
                if (k == "Penumbra" && !line.Contains("[ERR]") && !(line.Contains("[WRN]") && IsModelishLine(line))) continue;
                hit = true;
                break;
            }
            if (!hit) continue;
            result.Add(line.Length > 300 ? line[..300] + "..." : line);
            if (result.Count > 200) result.RemoveAt(0);
        }
        return result.Count > 40 ? result.Skip(result.Count - 40).ToList() : result;
    }
}
