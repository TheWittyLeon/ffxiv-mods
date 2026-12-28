using System;
using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface;
using Dalamud.Interface.Textures;
using Dalamud.Interface.Utility.Raii;
using FFXIVClientStructs.FFXIV.Client.Game.UI;
using FFXIVClientStructs.FFXIV.Client.UI.Misc;
using PocketPhone.Phone;

namespace PocketPhone.Apps;

/// <summary>Every job's level at a glance, grouped by role, with the item level of its gearset. Tap a job to change into it.</summary>
public sealed class JobsApp : PhoneApp
{
    public JobsApp(Plugin plugin) : base(plugin) { }

    public override string Id => "jobs";
    public override string Name => "Jobs";
    public override FontAwesomeIcon Icon => FontAwesomeIcon.UserShield;
    public override Vector4 Accent => new(0.55f, 0.6f, 1f, 1f);

    private const int MaxLevel = 100;

    private sealed record Job(uint Id, string Abbr, string Name, int ExpIndex, string Group, int Order);

    private List<Job>? jobs;
    private int filter; // 0 all, 1 combat, 2 crafting & gathering
    private DateTime nextPoll = DateTime.MinValue;
    private readonly Dictionary<uint, int> levels = new();
    private readonly Dictionary<uint, (int Index, int ItemLevel, string Name)> sets = new();
    private uint currentJob;

    private static List<Job> LoadJobs()
    {
        var sheet = Plugin.DataManager.GetExcelSheet<Lumina.Excel.Sheets.ClassJob>();
        var parents = sheet.Where(c => c.ClassJobParent.RowId != c.RowId).Select(c => c.ClassJobParent.RowId).ToHashSet();
        var list = new List<Job>();
        foreach (var c in sheet)
        {
            if (c.RowId == 0 || c.ExpArrayIndex < 0 || parents.Contains(c.RowId)) continue;
            var abbr = c.Abbreviation.ExtractText();
            if (abbr.Length == 0) continue;
            var cat = c.ClassJobCategory.RowId;
            var group = cat == 33 ? "Crafting" : cat == 32 ? "Gathering" : c.Role switch
            {
                1 => "Tanks", 4 => "Healers", 2 => "Melee", 3 => "Ranged", _ => "Other",
            };
            if (group == "Other") continue;
            var order = group switch { "Tanks" => 0, "Healers" => 1, "Melee" => 2, "Ranged" => 3, "Crafting" => 4, _ => 5 };
            var name = c.Name.ExtractText();
            name = name.Length > 0 ? char.ToUpperInvariant(name[0]) + name[1..] : abbr;
            list.Add(new Job(c.RowId, abbr, name, c.ExpArrayIndex, group, order));
        }
        return list.OrderBy(j => j.Order).ThenBy(j => j.Id).ToList();
    }

    private unsafe void Poll()
    {
        jobs ??= LoadJobs();
        var ps = PlayerState.Instance();
        if (ps == null || !Plugin.ClientState.IsLoggedIn) return;
        foreach (var j in jobs) levels[j.Id] = ps->ClassJobLevels[j.ExpIndex];
        currentJob = Plugin.ObjectTable.LocalPlayer?.ClassJob.RowId ?? 0;

        sets.Clear();
        var gm = RaptureGearsetModule.Instance();
        if (gm == null) return;
        for (var i = 0; i < 100; i++)
        {
            if (!gm->IsValidGearset(i)) continue;
            var g = gm->GetGearset(i);
            if (g == null) continue;
            var job = (uint)g->ClassJob;
            // Keep the best-geared set per job.
            if (!sets.TryGetValue(job, out var cur) || g->ItemLevel > cur.ItemLevel)
                sets[job] = (i, g->ItemLevel, g->NameString);
        }
    }

    public override void Update()
    {
        if (DateTime.Now < nextPoll) return;
        nextPoll = DateTime.Now.AddSeconds(3);
        try { Poll(); } catch (Exception e) { Plugin.Log.Debug(e, "Jobs poll"); }
    }

    public override void OnOpened() => nextPoll = DateTime.MinValue;

    private static unsafe void Equip(int index)
    {
        var gm = RaptureGearsetModule.Instance();
        if (gm != null) gm->EquipGearset(index);
    }

    public override void Draw(AppRect rect)
    {
        var s = PhoneUi.Scale;
        using var scroll = ImRaii.Child("##jobs", new Vector2(-1, -1), false);
        if (jobs == null || levels.Count == 0) { ImGui.TextColored(PhoneUi.TextDim, "Log in to see your jobs."); return; }

        var maxed = jobs.Count(j => levels.GetValueOrDefault(j.Id) >= MaxLevel);
        var unlocked = jobs.Count(j => levels.GetValueOrDefault(j.Id) > 0);
        using (var c = new Card())
        {
            c.Value("Unlocked", $"{unlocked} / {jobs.Count}");
            c.Value($"At level {MaxLevel}", maxed.ToString(), Accent);
            c.Segmented("##jobfilter", new[] { "All", "Combat", "Craft & gather" }, ref filter);
        }

        foreach (var g in jobs.GroupBy(j => j.Group))
        {
            var crafty = g.Key is "Crafting" or "Gathering";
            if ((filter == 1 && crafty) || (filter == 2 && !crafty)) continue;
            using var card = new Card(g.Key);
            foreach (var j in g) JobRow(card, j, s);
        }
        ImGui.PushTextWrapPos();
        ImGui.TextColored(PhoneUi.TextDim, "Tap a job with a gearset to change into it. Item level is the gearset's.");
        ImGui.PopTextWrapPos();
    }

    private void JobRow(Card card, Job j, float s)
    {
        var lvl = levels.GetValueOrDefault(j.Id);
        var has = sets.TryGetValue(j.Id, out var set);
        card.Custom((pos, w) =>
        {
            var dl = ImGui.GetWindowDrawList();
            var line = ImGui.GetTextLineHeight();
            var icon = line * 1.6f;
            var h = icon + 4 * s;
            var dim = lvl == 0;
            if (Plugin.TextureProvider.GetFromGameIcon(new GameIconLookup(62100 + j.Id)).GetWrapOrDefault() is { } tex)
                dl.AddImage(tex.Handle, pos, pos + new Vector2(icon), Vector2.Zero, Vector2.One, PhoneUi.U32(new Vector4(1, 1, 1, dim ? 0.35f : 1)));
            var x = pos.X + icon + 8 * s;
            var lvTxt = lvl == 0 ? "-" : lvl >= MaxLevel ? $"{lvl} ★" : lvl.ToString();
            var lw = ImGui.CalcTextSize(lvTxt).X;
            var col = dim ? new Vector4(1, 1, 1, 0.4f) : (j.Id == currentJob ? Accent : Vector4.One);
            dl.AddText(new Vector2(x, pos.Y), PhoneUi.U32(col), PhoneUi.Ellipsize(j.Name, w - (x - pos.X) - lw - 8 * s));
            dl.AddText(new Vector2(pos.X + w - lw, pos.Y), PhoneUi.U32(lvl >= MaxLevel ? Accent : col), lvTxt);
            var sub = has ? $"i{set.ItemLevel} · {set.Name}" : (lvl > 0 ? "No gearset" : "Not unlocked");
            dl.AddText(new Vector2(x, pos.Y + line), PhoneUi.U32(PhoneUi.TextDim), PhoneUi.Ellipsize(sub, w - (x - pos.X)));
            if (lvl > 0 && lvl < MaxLevel)
            {
                var by = pos.Y + line * 2 + 2 * s;
                var bw = w - (x - pos.X);
                dl.AddRectFilled(new Vector2(x, by), new Vector2(x + bw, by + 2 * s), PhoneUi.U32(new Vector4(1, 1, 1, 0.1f)));
                dl.AddRectFilled(new Vector2(x, by), new Vector2(x + bw * lvl / MaxLevel, by + 2 * s), PhoneUi.U32(PhoneUi.WithAlpha(Accent, 0.7f)));
            }
            ImGui.SetCursorScreenPos(pos);
            var hh = Math.Max(h, line * 2 + 6 * s);
            if (ImGui.InvisibleButton($"##job{j.Id}", new Vector2(w, hh)) && has && j.Id != currentJob)
            {
                Equip(set.Index);
                nextPoll = DateTime.Now.AddSeconds(1);
            }
            if (has && ImGui.IsItemHovered()) ImGui.SetTooltip(j.Id == currentJob ? "You're on this job" : $"Change to {j.Name}");
            return hh;
        });
    }
}
