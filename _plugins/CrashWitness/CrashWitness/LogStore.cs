using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Threading;

namespace CrashWitness;

/// <summary>
/// Append-only log on disk, written by a background thread in small batches with a hard flush, so the last
/// second or two before a crash is still there next time. Two files: current and previous (~2 MB each).
/// Before the first write of a session it checks whether the previous session ended cleanly.
///
/// Lines (tab separated):
///   S  ms  session        session opened
///   C  ms  session        same session continues in a freshly rotated file
///   X  ms  session        clean exit
///   L  ms  owner  gamePath  localPath  source
/// </summary>
public sealed class LogStore : IDisposable
{
    private const long MaxFileSize = 2L * 1024 * 1024;

    private readonly string currentPath;
    private readonly string previousPath;
    private readonly string reportPath;
    private readonly ConcurrentQueue<string> queue = new();
    private readonly AutoResetEvent wake = new(false);
    private readonly Thread thread;
    private volatile bool stopping;

    public string Folder { get; }
    public string SessionId { get; } = Guid.NewGuid().ToString("N")[..12];

    /// <summary>Set once by the writer thread after the start-up check.</summary>
    public volatile bool CheckDone;
    /// <summary>The crash report to show (new or remembered from an earlier crash), or null.</summary>
    public volatile CrashReport? Report;
    /// <summary>True when the report is about the session right before this one.</summary>
    public volatile bool ReportIsNew;
    public volatile string? LastError;

    public LogStore(string folder)
    {
        Folder = folder;
        Directory.CreateDirectory(folder);
        currentPath = Path.Combine(folder, "loads.log");
        previousPath = Path.Combine(folder, "loads.prev.log");
        reportPath = Path.Combine(folder, "last-crash.json");
        thread = new Thread(Run) { IsBackground = true, Name = "CrashWitness writer", Priority = ThreadPriority.BelowNormal };
        thread.Start();
    }

    public void Enqueue(List<LoadEntry> entries)
    {
        foreach (var e in entries) queue.Enqueue(e.ToLine());
    }

    private static long Now => DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();

    private void Run()
    {
        // 1) Look at what the last session left behind, before writing anything new.
        try
        {
            var (report, isNew) = CrashAnalyzer.Analyze(previousPath, currentPath, reportPath);
            Report = report;
            ReportIsNew = isNew;
        }
        catch (Exception e)
        {
            LastError = e.Message;
            Plugin.Log.Warning(e, "CrashWitness: start-up check failed");
        }
        CheckDone = true;

        // 2) Open this session.
        WriteLines([$"S\t{Now}\t{SessionId}"]);

        // 3) Write batches every ~1.5 s until told to stop.
        var batch = new List<string>(512);
        while (!stopping)
        {
            wake.WaitOne(1500);
            Drain(batch);
        }
        Drain(batch);
    }

    private void Drain(List<string> batch)
    {
        batch.Clear();
        while (queue.TryDequeue(out var line)) batch.Add(line);
        if (batch.Count > 0) WriteLines(batch);
    }

    private void WriteLines(IReadOnlyList<string> lines)
    {
        try
        {
            var sb = new StringBuilder(lines.Count * 120);
            foreach (var l in lines) sb.Append(l).Append('\n');
            var bytes = Encoding.UTF8.GetBytes(sb.ToString());

            long length;
            using (var fs = new FileStream(currentPath, FileMode.Append, FileAccess.Write, FileShare.Read))
            {
                fs.Write(bytes, 0, bytes.Length);
                fs.Flush(true);
                length = fs.Length;
            }

            if (length > MaxFileSize)
            {
                File.Move(currentPath, previousPath, true);
                var cont = Encoding.UTF8.GetBytes($"C\t{Now}\t{SessionId}\n");
                using var fs = new FileStream(currentPath, FileMode.Append, FileAccess.Write, FileShare.Read);
                fs.Write(cont, 0, cont.Length);
                fs.Flush(true);
            }
        }
        catch (Exception e)
        {
            if (LastError == null) Plugin.Log.Warning(e, "CrashWitness: could not write the log");
            LastError = e.Message;
        }
    }

    /// <summary>Writes the clean-exit marker and waits (briefly) for the writer to finish.</summary>
    public void Dispose()
    {
        queue.Enqueue($"X\t{Now}\t{SessionId}");
        stopping = true;
        wake.Set();
        if (!thread.Join(TimeSpan.FromSeconds(5)))
            Plugin.Log.Warning("CrashWitness: writer did not finish in time; the clean-exit marker may be missing");
        wake.Dispose();
    }
}
