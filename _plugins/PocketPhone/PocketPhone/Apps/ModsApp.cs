using System;
using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface;
using Dalamud.Interface.Utility.Raii;
using Penumbra.Api.Enums;
using Penumbra.Api.IpcSubscribers;
using PocketPhone.Phone;

namespace PocketPhone.Apps;

/// <summary>Browse Penumbra mods and switch them on or off for your character's collection.</summary>
public sealed class ModsApp : PhoneApp
{
    public ModsApp(Plugin plugin) : base(plugin)
    {
        var pi = Plugin.PluginInterface;
        apiVersion = new ApiVersion(pi);
        getModList = new GetModList(pi);
        getCollectionForObject = new GetCollectionForObject(pi);
        getSettings = new GetCurrentModSettings(pi);
        trySetMod = new TrySetMod(pi);
        redraw = new RedrawObject(pi);
        openMain = new OpenMainWindow(pi);
    }

    public override string Id => "mods";
    public override string Name => "Mods";
    public override FontAwesomeIcon Icon => FontAwesomeIcon.Tshirt;
    public override Vector4 Accent => new(0.85f, 0.40f, 0.95f, 1f);

    private readonly ApiVersion apiVersion;
    private readonly GetModList getModList;
    private readonly GetCollectionForObject getCollectionForObject;
    private readonly GetCurrentModSettings getSettings;
    private readonly TrySetMod trySetMod;
    private readonly RedrawObject redraw;
    private readonly OpenMainWindow openMain;

    private string error = string.Empty;
    private Guid collection;
    private string collectionName = string.Empty;
    private List<(string Dir, string Name)> modList = new();
    private readonly Dictionary<string, bool?> enabled = new();
    private string filter = string.Empty;
    private int tab; // 0 = all, 1 = enabled
    private const int MaxRows = 150;

    public override void OnOpened() => Refresh();

    private void Refresh()
    {
        error = string.Empty;
        enabled.Clear();
        try
        {
            apiVersion.Invoke();
            var (valid, _, effective) = getCollectionForObject.Invoke(0);
            if (!valid)
            {
                error = "Log in to a character first.";
                return;
            }
            collection = effective.Id;
            collectionName = effective.Name;
            modList = getModList.Invoke()
                .Select(kv => (kv.Key, kv.Value))
                .OrderBy(m => m.Value, StringComparer.OrdinalIgnoreCase)
                .ToList();
        }
        catch (Exception e)
        {
            error = "Penumbra is not running (or is too old).";
            Plugin.Log.Debug(e, "Mods: Penumbra IPC unavailable");
        }
    }

    private bool? IsEnabled(string dir)
    {
        if (enabled.TryGetValue(dir, out var v)) return v;
        try
        {
            var (ec, settings) = getSettings.Invoke(collection, dir, string.Empty, false);
            v = ec == PenumbraApiEc.Success && settings.HasValue && settings.Value.Item1;
        }
        catch
        {
            v = null;
        }
        enabled[dir] = v;
        return v;
    }

    private void SetEnabled(string dir, bool value)
    {
        try
        {
            var ec = trySetMod.Invoke(collection, dir, value, string.Empty);
            if (ec is PenumbraApiEc.Success or PenumbraApiEc.NothingChanged)
            {
                enabled[dir] = value;
                if (Plugin.Config.RedrawAfterModToggle) redraw.Invoke(0, RedrawType.Redraw);
            }
            else Plugin.Notifications.Push(this, "Could not change mod", ec.ToString());
        }
        catch (Exception e)
        {
            Plugin.Log.Warning(e, "Mods: TrySetMod failed");
        }
    }

    public override void Draw(AppRect rect)
    {
        var s = PhoneUi.Scale;
        if (error.Length > 0)
        {
            ImGui.PushTextWrapPos();
            ImGui.TextColored(PhoneUi.TextDim, error);
            ImGui.PopTextWrapPos();
            if (ImGui.Button("Try again", new Vector2(-1, 0))) Refresh();
            return;
        }

        ImGui.TextColored(PhoneUi.TextDim, PhoneUi.Ellipsize($"Collection: {collectionName}", rect.Size.X));
        var spacing = ImGui.GetStyle().ItemSpacing.X;
        var btn = ImGui.GetFrameHeight();
        ImGui.SetNextItemWidth(rect.Size.X - (btn + spacing) * 2);
        ImGui.InputTextWithHint("##filter", $"Search {modList.Count} mods", ref filter, 100);
        ImGui.SameLine();
        if (PhoneUi.IconButton(FontAwesomeIcon.Redo, "redraw", new Vector2(btn))) redraw.Invoke(0, RedrawType.Redraw);
        if (ImGui.IsItemHovered()) ImGui.SetTooltip("Redraw my character");
        ImGui.SameLine();
        if (PhoneUi.IconButton(FontAwesomeIcon.ExternalLinkAlt, "open", new Vector2(btn)))
            openMain.Invoke(TabType.Mods, string.Empty, string.Empty);
        if (ImGui.IsItemHovered()) ImGui.SetTooltip("Open Penumbra");

        using (var seg = new Card())
            seg.Segmented("", new[] { "All", "Enabled" }, ref tab);

        using var list = ImRaii.Child("##mods", new Vector2(-1, -1), false);
        if (!list) return;

        var q = filter.Trim();
        IEnumerable<(string Dir, string Name)> rows = modList;
        if (q.Length > 0)
            rows = rows.Where(m => m.Name.Contains(q, StringComparison.OrdinalIgnoreCase) || m.Dir.Contains(q, StringComparison.OrdinalIgnoreCase));

        var shown = 0;
        var more = 0;
        using (var card = new Card())
        {
            foreach (var (dir, name) in rows)
            {
                if (tab == 1 && IsEnabled(dir) != true) continue;
                if (shown >= MaxRows) { more++; continue; }
                var on = IsEnabled(dir) ?? false;
                if (card.Toggle($"{name}##{dir}", ref on)) SetEnabled(dir, on);
                if (ImGui.IsItemHovered() && ImGui.IsMouseClicked(ImGuiMouseButton.Right))
                    openMain.Invoke(TabType.Mods, dir, name);
                shown++;
            }
            if (shown == 0) card.Value(tab == 1 ? "No enabled mods" : "No mods found", string.Empty);
        }
        if (more > 0) ImGui.TextColored(PhoneUi.TextDim, $"{more} more: refine the search.");

        using (var card = new Card("Options"))
        {
            var r = Plugin.Config.RedrawAfterModToggle;
            if (card.Toggle("Redraw after toggling", ref r)) { Plugin.Config.RedrawAfterModToggle = r; Plugin.Config.Save(); }
            if (card.Link("Reload mod list")) Refresh();
        }
        ImGui.PushTextWrapPos();
        ImGui.TextColored(PhoneUi.TextDim, "Right-click a mod's switch to open it in Penumbra.");
        ImGui.PopTextWrapPos();
    }
}
