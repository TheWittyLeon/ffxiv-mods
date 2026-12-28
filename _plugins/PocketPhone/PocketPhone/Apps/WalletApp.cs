using System;
using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface;
using Dalamud.Interface.Textures;
using Dalamud.Interface.Utility.Raii;
using FFXIVClientStructs.FFXIV.Client.Game;
using FFXIVClientStructs.FFXIV.Client.Game.UI;
using PocketPhone.Phone;

namespace PocketPhone.Apps;

/// <summary>Gil and every currency with its cap, this week's tomestones, and how much gil you made today.</summary>
public sealed class WalletApp : PhoneApp, IHomeWidget
{
    public WalletApp(Plugin plugin) : base(plugin) { }

    public override string Id => "wallet";
    public override string Name => "Wallet";
    public override FontAwesomeIcon Icon => FontAwesomeIcon.Wallet;
    public override Vector4 Accent => new(0.36f, 0.78f, 0.52f, 1f);

    private sealed record Currency(uint ItemId, string Group);

    // Item ids of currencies. Names, icons and caps (stack size) come from the game's own item list.
    private static readonly Currency[] Currencies =
    {
        new(29, "Gold Saucer & PvP"), new(25, "Gold Saucer & PvP"),
        new(27, "Hunts & seals"), new(10307, "Hunts & seals"), new(26533, "Hunts & seals"), new(26807, "Hunts & seals"),
        new(28063, "Hunts & seals"),
        new(33913, "Scrips"), new(33914, "Scrips"), new(41784, "Scrips"), new(41785, "Scrips"),
    };

    private sealed record Row(uint ItemId, string Name, uint Icon, int Have, int Cap, string Group);

    private readonly List<Row> rows = new();
    private readonly List<Row> tomes = new();
    private int gil;
    private int weeklyTomes, weeklyLimit;
    private int seals, sealCap;
    private string sealName = string.Empty;
    private DateTime nextPoll = DateTime.MinValue;
    private bool loggedIn;

    private static unsafe int Count(InventoryManager* im, uint id) => im->GetInventoryItemCount(id);

    public override unsafe void Update()
    {
        if (DateTime.Now < nextPoll) return;
        nextPoll = DateTime.Now.AddSeconds(2);
        var im = InventoryManager.Instance();
        loggedIn = im != null && Plugin.ClientState.IsLoggedIn;
        if (!loggedIn) return;
        var items = Plugin.DataManager.GetExcelSheet<Lumina.Excel.Sheets.Item>();
        Row Make(uint id, string group)
        {
            var name = items.TryGetRow(id, out var it) ? it.Name.ExtractText() : $"#{id}";
            return new Row(id, name, it.Icon, Count(im, id), (int)Math.Max(1, it.StackSize), group);
        }

        gil = Count(im, 1);
        rows.Clear();
        foreach (var c in Currencies)
        {
            var r = Make(c.ItemId, c.Group);
            if (r.Name.Length > 0 && !r.Name.StartsWith('#')) rows.Add(r);
        }

        tomes.Clear();
        foreach (var t in Plugin.DataManager.GetExcelSheet<Lumina.Excel.Sheets.TomestonesItem>())
            if (t.Item.RowId != 0 && t.Tomestones.RowId != 0)
                tomes.Add(Make(t.Item.RowId, "Tomestones"));
        weeklyTomes = im->GetWeeklyAcquiredTomestoneCount();
        weeklyLimit = InventoryManager.GetLimitedTomestoneWeeklyLimit();

        var ps = PlayerState.Instance();
        var gc = ps != null ? ps->GrandCompany : (byte)0;
        if (gc != 0)
        {
            seals = (int)im->GetCompanySeals(gc);
            sealCap = (int)im->GetMaxCompanySeals(gc);
            sealName = gc switch { 1 => "Storm Seals", 2 => "Serpent Seals", _ => "Flame Seals" };
        }

        // Gil made today (since the first time the phone saw you today, per character).
        var cfg = Plugin.Config;
        var key = ContentKey();
        var today = DateTime.Today.ToString("yyyy-MM-dd");
        if (gil > 0 && key != "0" && (!cfg.WalletDayStart.TryGetValue(key, out var start) || start.Day != today))
        {
            cfg.WalletDayStart[key] = new WalletDay { Day = today, Gil = gil };
            cfg.Save();
        }
    }

    private static unsafe string ContentKey()
    {
        var ps = PlayerState.Instance();
        return ps != null ? ps->ContentId.ToString() : "0";
    }

    private int GilToday =>
        Plugin.Config.WalletDayStart.TryGetValue(ContentKey(), out var d) ? gil - d.Gil : 0;

    public override string? Badge => loggedIn && rows.Concat(tomes).Any(r => r.Have >= r.Cap * 0.9 && r.Cap > 100) ? "!" : null;

    public override void Draw(AppRect rect)
    {
        var s = PhoneUi.Scale;
        using var scroll = ImRaii.Child("##wallet", new Vector2(-1, -1), false);
        if (!loggedIn) { ImGui.TextColored(PhoneUi.TextDim, "Log in to see your wallet."); return; }

        using (var c = new Card())
        {
            c.Custom((pos, w) =>
            {
                var dl = ImGui.GetWindowDrawList();
                PhoneUi.Text(dl, "Gil", pos, 13 * s, PhoneUi.U32(PhoneUi.TextDim));
                PhoneUi.Text(dl, gil.ToString("N0"), pos + new Vector2(0, 16 * s), 30 * s, PhoneUi.U32(Vector4.One));
                var t = GilToday;
                var txt = (t >= 0 ? "+" : "") + t.ToString("N0") + " today";
                PhoneUi.Text(dl, txt, pos + new Vector2(0, 52 * s), 13 * s, PhoneUi.U32(t >= 0 ? Accent : PhoneUi.Danger));
                return 70 * s;
            });
        }

        if (tomes.Count > 0)
            using (var c = new Card("Tomestones"))
            {
                foreach (var r in tomes) Bar(c, r, s);
                if (weeklyLimit > 0)
                    Bar(c, new Row(0, "This week (capped tome)", 0, weeklyTomes, weeklyLimit, ""), s, true);
            }

        if (sealCap > 0)
            using (var c = new Card("Grand Company"))
                Bar(c, new Row(0, sealName, 0, seals, sealCap, ""), s);

        foreach (var g in rows.GroupBy(r => r.Group))
        {
            using var c = new Card(g.Key);
            foreach (var r in g) Bar(c, r, s);
        }
        ImGui.PushTextWrapPos();
        ImGui.TextColored(PhoneUi.TextDim, "Bars turn orange near the cap. Weekly tomestones reset on Tuesday.");
        ImGui.PopTextWrapPos();
    }

    private void Bar(Card c, Row r, float s, bool weekly = false)
    {
        c.Custom((pos, w) =>
        {
            var dl = ImGui.GetWindowDrawList();
            var line = ImGui.GetTextLineHeight();
            var x = pos.X;
            if (r.Icon != 0 && Plugin.TextureProvider.GetFromGameIcon(new GameIconLookup(r.Icon)).GetWrapOrDefault() is { } tex)
            {
                dl.AddImage(tex.Handle, pos, pos + new Vector2(line * 1.5f));
                x += line * 1.5f + 6 * s;
            }
            var right = $"{r.Have:N0} / {r.Cap:N0}";
            var rw = ImGui.CalcTextSize(right).X;
            dl.AddText(new Vector2(x, pos.Y), PhoneUi.U32(Vector4.One), PhoneUi.Ellipsize(r.Name, pos.X + w - x - rw - 8 * s));
            var k = Math.Clamp(r.Have / (float)Math.Max(1, r.Cap), 0, 1);
            var full = k >= 0.9f && !weekly;
            dl.AddText(new Vector2(pos.X + w - rw, pos.Y), PhoneUi.U32(full ? new Vector4(1f, 0.65f, 0.3f, 1) : PhoneUi.TextDim), right);
            var by = pos.Y + line + 3 * s;
            dl.AddRectFilled(new Vector2(x, by), new Vector2(pos.X + w, by + 4 * s), PhoneUi.U32(new Vector4(1, 1, 1, 0.12f)), 2 * s);
            var col = full ? new Vector4(1f, 0.65f, 0.3f, 1) : (weekly && k >= 1 ? new Vector4(0.4f, 0.85f, 0.5f, 1) : Accent);
            dl.AddRectFilled(new Vector2(x, by), new Vector2(x + (pos.X + w - x) * k, by + 4 * s), PhoneUi.U32(col), 2 * s);
            return line + 10 * s;
        });
    }

    public float WidgetHeight => loggedIn && Plugin.Config.WalletWidget ? 44 : 0;

    public void DrawWidget(Vector2 min, Vector2 size)
    {
        var s = PhoneUi.Scale;
        var dl = ImGui.GetWindowDrawList();
        PhoneUi.Text(dl, $"{gil:N0} gil", min + new Vector2(14 * s, size.Y / 2 - 9 * s), 17 * s, PhoneUi.U32(Vector4.One));
        var t = GilToday;
        var txt = (t >= 0 ? "+" : "") + t.ToString("N0") + " today";
        var tw = ImGui.CalcTextSize(txt).X;
        dl.AddText(new Vector2(min.X + size.X - 14 * s - tw, min.Y + size.Y / 2 - ImGui.GetTextLineHeight() / 2), PhoneUi.U32(t >= 0 ? Accent : PhoneUi.Danger), txt);
        ImGui.SetCursorScreenPos(min);
        if (ImGui.InvisibleButton("##walletw", size)) Plugin.ShowApp(this);
    }
}
