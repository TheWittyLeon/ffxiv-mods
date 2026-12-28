using System;
using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using System.Threading.Tasks;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface;
using Dalamud.Interface.Textures;
using Dalamud.Interface.Utility.Raii;
using PocketPhone.Phone;

namespace PocketPhone.Apps;

/// <summary>
/// GatherBuddy Reborn on the phone: auto-gather on/off and status (GBR's own IPC), and a search over
/// gatherable items and fish that hands off to GBR's /gather and /gatherfish commands.
/// </summary>
public sealed class GatherApp : PhoneApp, IHomeWidget
{
    public GatherApp(Plugin plugin) : base(plugin) { }

    public override string Id => "gather";
    public override string Name => "Gather";
    public override FontAwesomeIcon Icon => FontAwesomeIcon.Leaf;
    public override Vector4 Accent => new(0.45f, 0.78f, 0.38f, 1f);

    private sealed record GatherItem(uint Id, string Name, uint Icon, bool Fish);

    private Task<List<GatherItem>>? items;
    private string query = string.Empty;
    private string message = string.Empty;

    // GBR state, polled.
    private DateTime nextPoll = DateTime.MinValue;
    private DateTime loadedChecked = DateTime.MinValue;
    private bool gbrLoaded;
    private bool autoOn;
    private bool waiting;
    private string status = string.Empty;
    private bool? lastAutoOn;

    private bool GbrLoaded
    {
        get
        {
            if (DateTime.Now - loadedChecked > TimeSpan.FromSeconds(3))
            {
                loadedChecked = DateTime.Now;
                gbrLoaded = Plugin.PluginInterface.InstalledPlugins.Any(p => p.IsLoaded && p.InternalName == "GatherBuddyReborn");
            }
            return gbrLoaded;
        }
    }

    private static T? Ipc<T>(string label, T? fallback = default)
    {
        try { return Plugin.PluginInterface.GetIpcSubscriber<T>(label).InvokeFunc(); }
        catch { return fallback; }
    }

    public override string? Badge => GbrLoaded && autoOn ? (waiting ? "z" : "on") : null;

    public override void Update()
    {
        if (DateTime.Now < nextPoll) return;
        nextPoll = DateTime.Now.AddSeconds(1);
        if (!GbrLoaded) { lastAutoOn = null; autoOn = false; return; }
        autoOn = Ipc<bool>("GatherBuddyReborn.IsAutoGatherEnabled");
        waiting = Ipc<bool>("GatherBuddyReborn.IsAutoGatherWaiting");
        status = Ipc<string>("GatherBuddyReborn.GetAutoGatherStatusText") ?? string.Empty;
        if (lastAutoOn is { } before && before != autoOn)
            Plugin.Notifications.Push(this, autoOn ? "Auto-gather started" : "Auto-gather stopped", status);
        lastAutoOn = autoOn;
    }

    private void SetAuto(bool on)
    {
        try
        {
            Plugin.PluginInterface.GetIpcSubscriber<bool, object>("GatherBuddyReborn.SetAutoGatherEnabled").InvokeAction(on);
            autoOn = on;
            nextPoll = DateTime.Now.AddSeconds(0.5);
        }
        catch (Exception e)
        {
            message = "GatherBuddy Reborn did not answer.";
            Plugin.Log.Debug(e, "GBR SetAutoGatherEnabled failed");
        }
    }

    private static List<GatherItem> LoadItems()
    {
        var dm = Plugin.DataManager;
        var itemSheet = dm.GetExcelSheet<Lumina.Excel.Sheets.Item>();
        var found = new Dictionary<uint, GatherItem>();
        void Add(uint id, bool fish)
        {
            if (id == 0 || found.ContainsKey(id)) return;
            if (itemSheet.GetRowOrDefault(id) is not { } it) return;
            var name = it.Name.ExtractText();
            if (name.Length == 0) return;
            found[id] = new GatherItem(id, name, it.Icon, fish);
        }
        foreach (var g in dm.GetExcelSheet<Lumina.Excel.Sheets.GatheringItem>()) Add(g.Item.RowId, false);
        foreach (var f in dm.GetExcelSheet<Lumina.Excel.Sheets.FishParameter>()) Add(f.Item.RowId, true);
        foreach (var f in dm.GetExcelSheet<Lumina.Excel.Sheets.SpearfishingItem>()) Add(f.Item.RowId, true);
        return found.Values.OrderBy(i => i.Name, StringComparer.OrdinalIgnoreCase).ToList();
    }

    private void Gather(GatherItem item)
    {
        var cmd = (item.Fish ? "/gatherfish " : "/gather ") + item.Name;
        message = GameChat.PluginCommand(cmd) ? $"Sent {cmd}" : "GatherBuddy Reborn's commands aren't available.";
    }

    public override void Draw(AppRect rect)
    {
        var s = PhoneUi.Scale;
        using var scroll = ImRaii.Child("##gather", new Vector2(-1, -1), false);
        if (!GbrLoaded)
        {
            ImGui.PushTextWrapPos();
            ImGui.TextColored(PhoneUi.TextDim, "This app needs GatherBuddy Reborn. Install or turn it on in /xlplugins, and it lights up here.");
            ImGui.PopTextWrapPos();
            return;
        }

        using (var card = new Card("Auto-gather"))
        {
            var on = autoOn;
            if (card.Toggle("Auto-gather", ref on)) SetAuto(on);
            card.Value("Status", status.Length > 0 ? status : waiting ? "Waiting" : on ? "Running" : "Off");
            if (card.Link("Open GatherBuddy", null, null, FontAwesomeIcon.ExternalLinkAlt))
                if (!GameChat.PluginCommand("/gatherbuddy")) GameChat.PluginCommand("/gbr");
        }

        items ??= Task.Run(LoadItems);
        ImGui.SetCursorPosX(ImGui.GetCursorPosX() + 12 * s);
        ImGui.TextColored(PhoneUi.TextDim, "FIND SOMETHING TO GATHER");
        ImGui.SetNextItemWidth(-1);
        ImGui.InputTextWithHint("##gq", "Item or fish name", ref query, 60);
        if (message.Length > 0) ImGui.TextColored(PhoneUi.TextDim, message);
        if (!items.IsCompleted) { ImGui.TextColored(PhoneUi.TextDim, "Reading item list..."); return; }
        if (items.IsFaulted) { ImGui.TextColored(PhoneUi.Danger, "Could not read the item list."); return; }
        var q = query.Trim();
        if (q.Length < 2)
        {
            ImGui.PushTextWrapPos();
            ImGui.TextColored(PhoneUi.TextDim, "Type at least two letters. \"Gather\" hands the item to GatherBuddy Reborn, which flags or goes to the best node.");
            ImGui.PopTextWrapPos();
            return;
        }

        var shown = 0;
        using var list = new Card();
        foreach (var it in items.Result)
        {
            if (!it.Name.Contains(q, StringComparison.OrdinalIgnoreCase)) continue;
            if (++shown > 40) break;
            list.Custom((pos, w) =>
            {
                var b = ImGui.GetFrameHeight();
                var tex = Plugin.TextureProvider.GetFromGameIcon(new GameIconLookup(it.Icon)).GetWrapOrEmpty();
                var dl = ImGui.GetWindowDrawList();
                dl.AddImageRounded(tex.Handle, pos, pos + new Vector2(b), Vector2.Zero, Vector2.One, 0xFFFFFFFF, 5 * s);
                var bw = ImGui.CalcTextSize("Gather").X + 16 * s;
                var label = PhoneUi.Ellipsize(it.Name, w - b - bw - 18 * s);
                dl.AddText(pos + new Vector2(b + 8 * s, (b - ImGui.GetTextLineHeight()) / 2), PhoneUi.U32(Vector4.One), label);
                if (it.Fish) PhoneUi.IconCentered(dl, FontAwesomeIcon.Fish, pos + new Vector2(b + 14 * s + ImGui.CalcTextSize(label).X, b / 2), 11 * s, PhoneUi.U32(PhoneUi.TextDim));
                ImGui.SetCursorScreenPos(new Vector2(pos.X + w - bw, pos.Y));
                using (ImRaii.PushColor(ImGuiCol.Button, PhoneUi.WithAlpha(Accent, 0.55f)))
                    if (ImGui.Button($"Gather##g{it.Id}", new Vector2(bw, b))) Gather(it);
                return b;
            });
        }
        if (shown == 0) list.Value("No gatherable item found", string.Empty);
    }

    // Home-screen widget: auto-gather status, only while it's on.
    public float WidgetHeight => GbrLoaded && autoOn ? 54 : 0;

    public void DrawWidget(Vector2 min, Vector2 size)
    {
        var s = PhoneUi.Scale;
        var dl = ImGui.GetWindowDrawList();
        PhoneUi.AppTile(dl, min + new Vector2(10 * s, (size.Y - 34 * s) / 2), 34 * s, Accent, Icon);
        var x = min.X + 54 * s;
        var line = ImGui.GetTextLineHeight();
        dl.AddText(new Vector2(x, min.Y + size.Y / 2 - line), PhoneUi.U32(Vector4.One), waiting ? "Auto-gather: waiting" : "Auto-gather: on");
        dl.AddText(new Vector2(x, min.Y + size.Y / 2 + 1 * s), PhoneUi.U32(PhoneUi.TextDim), PhoneUi.Ellipsize(status, size.X - 64 * s));
        ImGui.SetCursorScreenPos(min);
        if (ImGui.InvisibleButton("##gatherwidget", size)) Plugin.ShowApp(this);
    }
}
