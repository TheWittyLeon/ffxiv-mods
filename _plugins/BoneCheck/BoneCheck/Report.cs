using System;
using System.Collections.Generic;

namespace BoneCheck;

/// <summary>One template in the active Customize+ profile and what is wrong with it.</summary>
public sealed record TemplateResult(
    Guid Id,
    string Name,
    int ChangedBones,
    IReadOnlyList<string> MissingBones,
    IReadOnlyList<string> OddBones,
    bool Ignored)
{
    public bool HasMissing => MissingBones.Count > 0;
}

/// <summary>A Penumbra mod that looks like an IVCS body, and how it is set in your collection.</summary>
public sealed record IvcsMod(string Directory, string Name, bool Enabled, int Priority);

/// <summary>What Penumbra says about where your body files come from.</summary>
public sealed record PenumbraFacts(
    string? BodyModelFrom,
    int? BodyModelPriority,
    string? BodySkeletonFrom,
    int? BodySkeletonPriority,
    IReadOnlyList<IvcsMod> IvcsMods,
    DateTime Read);

/// <summary>
/// The result of one check. Built on the framework thread, then swapped in whole, so the windows only ever read a
/// finished, never-changing report.
/// </summary>
public sealed class Report
{
    public static readonly Report Empty = new() { Status = "Not checked yet.", Ready = false };

    public DateTime Time { get; init; } = DateTime.Now;

    /// <summary>False when the check couldn't run (not logged in, Customize+ missing, skeleton not loaded...).</summary>
    public bool Ready { get; init; }

    /// <summary>One plain sentence about the overall state.</summary>
    public string Status { get; init; } = string.Empty;

    public string ProfileName { get; init; } = string.Empty;
    public int SkeletonBoneCount { get; init; }
    public IReadOnlyList<TemplateResult> Templates { get; init; } = Array.Empty<TemplateResult>();
    public PenumbraFacts? Penumbra { get; init; }

    /// <summary>Templates (not ignored) with bones the skeleton lacks: this is the badge number.</summary>
    public int ProblemCount
    {
        get
        {
            var n = 0;
            foreach (var t in Templates) if (!t.Ignored && t.HasMissing) n++;
            return n;
        }
    }

    public int OddCount
    {
        get
        {
            var n = 0;
            foreach (var t in Templates) if (!t.Ignored && t.OddBones.Count > 0) n++;
            return n;
        }
    }
}
