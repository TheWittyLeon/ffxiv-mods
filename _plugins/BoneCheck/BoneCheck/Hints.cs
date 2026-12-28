using System;
using System.Collections.Generic;
using System.Linq;

namespace BoneCheck;

/// <summary>Plain-language hints about where missing bones normally come from.</summary>
public static class Hints
{
    private sealed record Hint(string Key, Func<string, bool> Match, string Text);

    private static readonly Hint[] Table =
    {
        new("ivcs", b => b.StartsWith("iv_", StringComparison.OrdinalIgnoreCase),
            "IVCS bones. They only exist while an IVCS body (like The Body SE-X IVCS2) is turned on in Penumbra and sits above your other body mods."),
        new("hair", b => b.StartsWith("n_hair", StringComparison.OrdinalIgnoreCase) || b.StartsWith("j_kami", StringComparison.OrdinalIgnoreCase),
            "Hair bones. They come from your current hairstyle (or a hair mod) and change when you change hair."),
        new("extra", b => b.StartsWith("j_ex_", StringComparison.OrdinalIgnoreCase),
            "Extra bones from a hair, tail, ear or accessory mod. They only exist while that item or hairstyle is on you."),
        new("face", b => b.StartsWith("j_f_", StringComparison.OrdinalIgnoreCase),
            "Face bones. They come from your face; a different race, face or face mod can lack them."),
        new("weapon", b => b.Contains("buki", StringComparison.OrdinalIgnoreCase),
            "Weapon bones. They only exist while a weapon is drawn or sheathed on you."),
        new("tail", b => b.StartsWith("n_sippo", StringComparison.OrdinalIgnoreCase) || b.StartsWith("j_sippo", StringComparison.OrdinalIgnoreCase),
            "Tail bones. Only races with a tail (or a tail mod) have them."),
    };

    /// <summary>Groups missing bones by kind; bones no hint knows go under "other".</summary>
    public static List<(string Key, string Text, List<string> Bones)> Explain(IEnumerable<string> bones)
    {
        var groups = new List<(string Key, string Text, List<string> Bones)>();
        foreach (var bone in bones)
        {
            var hint = Table.FirstOrDefault(h => h.Match(bone));
            var key = hint?.Key ?? "other";
            var idx = groups.FindIndex(g => g.Key == key);
            if (idx < 0)
            {
                groups.Add((key, hint?.Text ?? "Bones from a skeleton mod that isn't active on you right now.", new List<string>()));
                idx = groups.Count - 1;
            }
            groups[idx].Bones.Add(bone);
        }
        return groups;
    }

    /// <summary>
    /// For IVCS bones: what to do in Penumbra, using what Penumbra told us. Null when we know nothing useful.
    /// </summary>
    public static string? IvcsAdvice(PenumbraFacts? f)
    {
        if (f == null) return null;
        var winner = f.BodySkeletonFrom ?? f.BodyModelFrom;
        var winnerPrio = f.BodySkeletonFrom != null ? f.BodySkeletonPriority : f.BodyModelPriority;
        var on = f.IvcsMods.Where(m => m.Enabled).ToList();
        if (f.IvcsMods.Count == 0)
            return "No mod with \"IVCS\" in its name was found in Penumbra. Install an IVCS body to get these bones.";
        if (on.Count == 0)
            return $"\"{f.IvcsMods[0].Name}\" is turned off in your Penumbra collection. Turn it on, then redraw.";
        var best = on[0];
        if (winner != null && !winner.Equals(best.Name, StringComparison.OrdinalIgnoreCase) && !winner.Equals(best.Directory, StringComparison.OrdinalIgnoreCase))
        {
            var prio = winnerPrio is { } p ? $" (priority {p})" : string.Empty;
            return $"Your body files come from \"{winner}\"{prio}, but the IVCS bones come from \"{best.Name}\" (priority {best.Priority}). "
                 + $"Give \"{best.Name}\" a higher priority than \"{winner}\" in Penumbra, then redraw.";
        }
        return $"\"{best.Name}\" is on and wins your body files. If bones are still missing, redraw, or check that the right option of the mod is picked.";
    }
}
