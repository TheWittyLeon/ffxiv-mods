using System;
using System.IO;

namespace CrashWitness;

/// <summary>One recorded file load, already resolved to an owner and a source.</summary>
public sealed class LoadEntry
{
    /// <summary>Unix time in milliseconds (UTC).</summary>
    public long Ms { get; set; }
    /// <summary>Owner code: "you", "player:12", "minion:13", "housing:300", "unknown", ...</summary>
    public string Owner { get; set; } = "unknown";
    public string GamePath { get; set; } = string.Empty;
    public string LocalPath { get; set; } = string.Empty;
    /// <summary>Source code: "mod:Name", "sync:C:\folder", or "game".</summary>
    public string Source { get; set; } = "game";
    /// <summary>Set by the crash report's model check when the file looks broken.</summary>
    public string? Problem { get; set; }

    public DateTime LocalTime => DateTimeOffset.FromUnixTimeMilliseconds(Ms).LocalDateTime;

    public string Extension => Path.GetExtension(GamePath).ToLowerInvariant();

    public bool IsModel => GamePath.EndsWith(".mdl", StringComparison.OrdinalIgnoreCase);

    public bool IsReplaced => !Source.Equals("game", StringComparison.Ordinal);

    public string OwnerText => Describe.Owner(Owner);

    public string SourceText => Describe.Source(Source, Owner);

    // ---- File line format (tab separated) ----
    // L  ms  owner  gamePath  localPath  source
    public string ToLine() => $"L\t{Ms}\t{Clean(Owner)}\t{Clean(GamePath)}\t{Clean(LocalPath)}\t{Clean(Source)}";

    public static LoadEntry? FromLine(string[] parts)
    {
        if (parts.Length < 6 || parts[0] != "L" || !long.TryParse(parts[1], out var ms)) return null;
        return new LoadEntry { Ms = ms, Owner = parts[2], GamePath = parts[3], LocalPath = parts[4], Source = parts[5] };
    }

    private static string Clean(string s) => s.Replace('\t', ' ').Replace('\r', ' ').Replace('\n', ' ');
}

/// <summary>Turns the short codes into friendly text.</summary>
public static class Describe
{
    public static string Owner(string code)
    {
        var colon = code.IndexOf(':');
        var kind = colon < 0 ? code : code[..colon];
        var idx = colon < 0 ? string.Empty : " #" + code[(colon + 1)..];
        return kind switch
        {
            "you" => "You",
            "player" => "Nearby player" + idx,
            "minion" => "Minion" + idx,
            "mount" => "Mount" + idx,
            "accessory" => "Fashion accessory" + idx,
            "npc" => "NPC" + idx,
            "retainer" => "Retainer" + idx,
            "housing" => "Housing / furniture" + idx,
            "gpose" => "GPose / cutscene actor" + idx,
            "object" => "Other object" + idx,
            _ => "Unknown (gone before it could be checked)",
        };
    }

    public static string Source(string code, string owner)
    {
        if (code.StartsWith("mod:", StringComparison.Ordinal)) return "Mod: " + code[4..];
        if (code.StartsWith("sync:", StringComparison.Ordinal))
        {
            var who = owner.StartsWith("player:", StringComparison.Ordinal) ? $" from nearby player #{owner[7..]}" : string.Empty;
            return $"Synced or temporary file{who} ({code[5..]})";
        }
        return "Game file (not modded)";
    }

    public static string Short(string code)
    {
        if (code.StartsWith("mod:", StringComparison.Ordinal)) return code[4..];
        if (code.StartsWith("sync:", StringComparison.Ordinal)) return "synced/temp file";
        return "game file";
    }
}
