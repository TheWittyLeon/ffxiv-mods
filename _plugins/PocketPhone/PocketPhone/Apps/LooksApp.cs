using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Threading.Tasks;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface;
using Dalamud.Interface.ImGuiFileDialog;
using Dalamud.Interface.Textures;
using Dalamud.Interface.Utility.Raii;
using Newtonsoft.Json.Linq;
using PocketPhone.Phone;

namespace PocketPhone.Apps;

/// <summary>
/// Saved looks: Glamourer, Penumbra mods, Customize+, Simple Heels, Honorific and Moodles together,
/// each with a photo. Wear one, try one on for a few seconds, or go back to the game look.
/// </summary>
public sealed class LooksApp : PhoneApp, IDisposable
{
    public LooksApp(Plugin plugin) : base(plugin)
    {
        file = LooksFile.Load();
        parts = new LookParts(plugin.Config) { File = file };
        LookParts.ForgetProfileSwitches = () => { file.CPlusEnabledByUs = null; file.CPlusDisabledByUs = null; file.Save(); };
        Plugin.PluginInterface.UiBuilder.Draw += fileDialog.Draw;
        Plugin.ClientState.Logout += OnLogout;
    }

    private bool startedUp;
    private bool warmStarted;
    private readonly DateTime warmStartedAt = DateTime.Now;

    /// <summary>First tick in game: clean up after the last session, and put the worn look's temporary parts back.</summary>
    private void StartUp()
    {
        if (startedUp || Plugin.ObjectTable.LocalPlayer == null) return;
        if (!warmStarted)
        {
            // Read the mods' file lists in the background first; putting the look back needs them (no load hitch).
            warmStarted = true;
            parts.StartupCleanup();
            parts.WarmModPaths();
            return;
        }
        if (!LookParts.ModPathsReady && (DateTime.Now - warmStartedAt).TotalSeconds < 20) return;
        startedUp = true;
        if (file.Wearing != null && file.Looks.All(l => l.Id != file.Wearing)) { file.Wearing = null; file.Save(); }
        if (Wearing is { } worn) parts.Apply(worn, glamourer: false, emote: false, restoreOnly: true);
        else parts.ClearPenumbra();
    }

    public void Dispose()
    {
        Plugin.PluginInterface.UiBuilder.Draw -= fileDialog.Draw;
        LookParts.ForgetProfileSwitches = null;
        try
        {
            Plugin.ClientState.Logout -= OnLogout;
            if (trying != null) EndTryOn(undo: true);
            if (editing != null) { parts.DropUnlocked(); editing = null; }
            parts.ReleaseTemporary(); // put back by StartUp when the plugin loads again
        }
        catch (Exception e) { Plugin.Log.Warning(e, "Looks: cleanup on unload failed"); }
    }

    public override void OnUninstalled()
    {
        if (trying != null) EndTryOn(undo: true);
        if (editing != null) EndEdit(keep: false);
    }

    // ---------- Edit mode ----------

    /// <summary>The worn look being edited: its mods are unlocked so Penumbra's window can change them.</summary>
    private Look? editing;

    private void OnLogout(int type, int code)
    {
        if (editing == null) return;
        parts.DropUnlocked();
        editing = null;
    }

    private void StartEdit(Look look)
    {
        if (trying != null) EndTryOn(undo: true);
        if (file.Wearing != look.Id) Wear(look);
        parts.UnlockMods(look);
        editing = look;
        message = "Editing: change the outfit in Glamourer and the mods in Penumbra. Tap Done when it looks right.";
    }

    /// <summary>Ends edit mode. keep: write what you're wearing now into the look; otherwise put the saved look back.</summary>
    private void EndEdit(bool keep)
    {
        if (editing is not { } look) return;
        if (keep)
        {
            parts.Capture(look); // reads the mods while still unlocked, so option changes are kept
            look.Saved = DateTime.Now;
            file.Save();
        }
        parts.DropUnlocked();
        editing = null;
        parts.ClearOurs();
        parts.Apply(look, glamourer: !keep, emote: false);
        file.Wearing = look.Id;
        file.Save();
        message = keep ? $"Updated {look.Name}." : $"Put {look.Name} back as it was saved.";
    }

    /// <summary>Save as new: captures into a new look (the normal Save screen), edit mode ends when that screen does.</summary>
    private void EditSaveAsNew()
    {
        if (editing == null) return;
        StartSave();
        if (draft != null) draft.Name = $"{editing.Name} (new)";
    }

    private void DrawEditBar(float s, float barH)
    {
        var look = editing!;
        var dl = ImGui.GetWindowDrawList();
        var p = ImGui.GetCursorScreenPos() + new Vector2(0, 4 * s);
        var w = ImGui.GetContentRegionAvail().X;
        var h = barH - 8 * s;
        dl.AddRectFilled(p, p + new Vector2(w, h), PhoneUi.U32(new Vector4(0.30f, 0.17f, 0.10f, 0.97f)), 14 * s);
        var line = ImGui.GetTextLineHeight();
        dl.AddText(p + new Vector2(10 * s, 6 * s), PhoneUi.U32(Vector4.One), PhoneUi.Ellipsize($"Editing {look.Name}", w - 20 * s));
        dl.AddText(p + new Vector2(10 * s, 6 * s + line), PhoneUi.U32(PhoneUi.TextDim), PhoneUi.Ellipsize("Change it in Glamourer / Penumbra, then pick one:", w - 20 * s));
        var bh = ImGui.GetFrameHeight();
        var gap = 5 * s;
        var bw = (w - 20 * s - gap * 3) / 4;
        ImGui.SetCursorScreenPos(new Vector2(p.X + 10 * s, p.Y + h - bh - 6 * s));
        if (Pill("Glamourer##ed", new Vector2(bw, bh), Soft)) GameChat.PluginCommand("/glamourer");
        if (ImGui.IsItemHovered()) ImGui.SetTooltip("Open Glamourer's window");
        ImGui.SameLine(0, gap);
        if (Pill("Update##ed", new Vector2(bw, bh), PhoneUi.WithAlpha(Accent, 0.85f))) EndEdit(keep: true);
        if (ImGui.IsItemHovered()) ImGui.SetTooltip("Save what you're wearing now into this look and lock it again");
        ImGui.SameLine(0, gap);
        if (Pill("As new##ed", new Vector2(bw, bh), Soft)) EditSaveAsNew();
        if (ImGui.IsItemHovered()) ImGui.SetTooltip("Save it as a new look (with a photo); this one stays as it was");
        ImGui.SameLine(0, gap);
        if (Pill("Discard##ed", new Vector2(bw, bh), Soft)) EndEdit(keep: false);
        if (ImGui.IsItemHovered()) ImGui.SetTooltip("Throw the changes away and put the saved look back");
    }

    public override string Id => "looks";
    public override string Name => "Looks";
    public override FontAwesomeIcon Icon => FontAwesomeIcon.UserTie;
    public override Vector4 Accent => new(0.91f, 0.47f, 0.35f, 1f);

    private enum Screen { List, Detail, Save, Crop }

    private const float TryOnSeconds = 15f;

    private readonly LooksFile file;
    private readonly LookParts parts;
    private readonly FileDialogManager fileDialog = new();

    private Screen screen = Screen.List;
    private Look? open;          // the look shown on the detail screen
    private Look? draft;         // the look being saved on the save sheet
    private bool confirmDelete;
    private string message = string.Empty;

    // Photo jobs (taking or copying a picture runs in the background).
    private Task<string>? photoJob;
    private Look? photoFor;
    private string photoError = string.Empty;

    // Crop screen.
    private string cropPath = string.Empty;
    private Look? cropFor;
    private Screen cropBack;
    private Vector2 cropPan;
    private float cropZoom = 1f;

    // Try on.
    private Look? trying;
    private DateTime tryEnds;
    private JObject? beforeGlamourer;
    private string? beforeMoodles;

    public override string? Badge => trying != null ? "!" : null;

    private Look? Wearing => file.Wearing is { } id ? file.Looks.FirstOrDefault(l => l.Id == id) : null;

    // ---------- Actions ----------

    private void Wear(Look look)
    {
        if (editing != null) { parts.DropUnlocked(); editing = null; }
        if (trying != null) EndTryOn(undo: trying != look);
        parts.ClearOurs();
        parts.Apply(look);
        file.Wearing = look.Id;
        file.Save();
        message = parts.LastProblem.Length > 0 ? parts.LastProblem : $"Wearing {look.Name}.";
    }

    // ---- for other plugins (PocketPhone.Looks.* IPC, see Phone/DataIpc.cs) ---------------------------

    /// <summary>All looks as JSON: [{id,name,folder,wearing}].</summary>
    public string ApiList() => new Newtonsoft.Json.Linq.JArray(file.Looks.Select(l => new Newtonsoft.Json.Linq.JObject
    {
        ["id"] = l.Id.ToString(), ["name"] = l.Name, ["folder"] = CleanPath(l.Folder), ["wearing"] = l.Id == file.Wearing,
    })).ToString(Newtonsoft.Json.Formatting.None);

    public string ApiWearing() => file.Wearing?.ToString() ?? string.Empty;

    /// <summary>Wears a look by id. Refused (false) in combat, in a duty, while loading, or during a try-on.</summary>
    public bool ApiWear(string id)
    {
        if (!Guid.TryParse(id, out var g) || file.Looks.FirstOrDefault(l => l.Id == g) is not { } look) return false;
        if (trying != null || Plugin.Condition[Dalamud.Game.ClientState.Conditions.ConditionFlag.InCombat]
            || Plugin.Condition[Dalamud.Game.ClientState.Conditions.ConditionFlag.BoundByDuty]
            || Plugin.Condition[Dalamud.Game.ClientState.Conditions.ConditionFlag.BetweenAreas]
            || Plugin.ObjectTable.LocalPlayer == null) return false;
        if (file.Wearing == look.Id) return true;
        Wear(look);
        Plugin.Log.Information($"Looks: wearing {look.Name} for another plugin");
        return true;
    }

    private void TryOn(Look look)
    {
        if (editing != null) EndEdit(keep: false);
        if (trying != null) EndTryOn(undo: true);
        beforeGlamourer = parts.CurrentGlamourer();
        beforeMoodles = look.UseMoodles ? parts.CurrentMoodles() : null;
        parts.ClearOurs();
        parts.Apply(look, emote: false);
        trying = look;
        tryEnds = DateTime.Now.AddSeconds(TryOnSeconds);
        message = parts.LastProblem;
    }

    private void EndTryOn(bool undo)
    {
        var look = trying;
        trying = null;
        if (look == null) return;
        if (!undo)
        {
            file.Wearing = look.Id;
            file.Save();
            message = $"Wearing {look.Name}.";
            return;
        }
        parts.ClearOurs();
        if (Wearing is { } worn) parts.Apply(worn, glamourer: false, emote: false);
        if (beforeGlamourer != null) parts.ApplyGlamourer(beforeGlamourer);
        if (beforeMoodles != null) parts.SetMoodles(beforeMoodles);
        beforeGlamourer = null;
        beforeMoodles = null;
        message = "Put your look back.";
    }

    private void GameLook()
    {
        if (editing != null) { parts.DropUnlocked(); editing = null; }
        trying = null;
        parts.GameLook();
        file.Wearing = null;
        file.Save();
        message = parts.LastProblem.Length > 0 ? parts.LastProblem : "Back to your game look.";
    }

    private void StartSave()
    {
        draft = new Look { Name = $"Look {file.Looks.Count + 1}", Folder = currentFolder }; // saved into the folder you are in
        parts.Capture(draft);
        TakePhoto(draft);
        screen = Screen.Save;
    }

    private void TakePhoto(Look look)
    {
        if (photoJob is { IsCompleted: false }) return;
        photoError = string.Empty;
        photoFor = look;
        try { photoJob = LookPhotos.Capture(look.Id); }
        catch (Exception e)
        {
            photoError = "Could not take a photo.";
            Plugin.Log.Warning(e, "Looks: photo capture failed");
        }
    }

    private void OpenCrop(string path, Look look, Screen back)
    {
        cropPath = path;
        cropFor = look;
        cropBack = back;
        cropPan = Vector2.Zero;
        cropZoom = 1f;
        screen = Screen.Crop;
    }

    private void PickFile(Look look, Screen back)
    {
        var start = LookPhotos.ScreenshotFolder() ?? Environment.GetFolderPath(Environment.SpecialFolder.MyPictures);
        fileDialog.OpenFileDialog("Choose a photo", "Pictures{.png,.jpg,.jpeg,.webp,.bmp}", (ok, paths) =>
        {
            if (ok && paths.Count > 0 && LookPhotos.IsPicture(paths[0]) && File.Exists(paths[0]))
                OpenCrop(paths[0], look, back);
        }, 1, start, false);
    }

    private void UseLatestScreenshot(Look look, Screen back)
    {
        var latest = LookPhotos.LatestScreenshot();
        if (latest == null) { photoError = "No screenshots found."; return; }
        OpenCrop(latest, look, back);
    }

    private void FinishPhotoJob()
    {
        if (photoJob is not { IsCompleted: true } job) return;
        photoJob = null;
        var look = photoFor;
        photoFor = null;
        if (job.IsCompletedSuccessfully && look != null)
        {
            var old = look.Photo;
            look.Photo = job.Result;
            if (old != null && old != look.Photo) LookPhotos.Delete(old);
            if (file.Looks.Contains(look)) file.Save();
        }
        else
        {
            photoError = "Could not make the photo.";
            Plugin.Log.Warning(job.Exception, "Looks: photo job failed");
        }
    }

    public override void OnOpened()
    {
        parts.WarmModPaths();
        if (screen == Screen.Detail) screen = Screen.List;
    }

    /// <summary>One piece of a saved look, put on over what you are wearing now.</summary>
    private static readonly (string Label, string Tip, string Section, string[] Keys)[] Pieces =
    {
        ("Hair", "Hairstyle only", "Customize", new[] { "Hairstyle" }),
        ("Hair colour", "Hair colour and highlights", "Customize", new[] { "HairColor", "Highlights", "HighlightsColor" }),
        ("Outfit", "Gear and dyes, keeping your body and face", "Equipment", Array.Empty<string>()),
        ("Face & body", "Face, skin, eyes, body; keeps your outfit and hair", "Customize", Array.Empty<string>()),
    };

    private void TakePiece(Look look, int index)
    {
        message = string.Empty;
        if (look.Glamourer == null || !parts.HasGlamourer) { message = "This look has no Glamourer data."; return; }
        var current = parts.CurrentGlamourer();
        if (current == null) { message = "Glamourer did not answer."; return; }
        var source = JObject.Parse(look.Glamourer);
        var (label, _, section, keys) = Pieces[index];
        if (source[section] is not JObject from) { message = "Nothing to take."; return; }
        if (current[section] is not JObject to) current[section] = to = new JObject();
        var hairKeys = Pieces[0].Keys.Concat(Pieces[1].Keys).ToHashSet();
        var copied = 0;
        foreach (var prop in from.Properties())
        {
            var take = keys.Length > 0
                ? keys.Contains(prop.Name)
                : section != "Customize" || !hairKeys.Contains(prop.Name);
            if (!take) continue;
            var v = prop.Value.DeepClone();
            if (v is JObject o && o.ContainsKey("Apply")) o["Apply"] = true; // a value saved with Apply off would show in Glamourer but not on you
            to[prop.Name] = v;
            copied++;
        }
        if (copied == 0) { message = "Nothing to take."; return; }
        // Send Glamourer only what changes: everything else is marked "don't apply", so the piece goes through the
        // same path as changing it in Glamourer's own window (which also rebuilds the model when it has to).
        var patch = (JObject)current.DeepClone();
        foreach (var sec in patch.Properties().Select(p => p.Value).OfType<JObject>())
            foreach (var entry in sec.Properties().Select(p => p.Value).OfType<JObject>())
                if (entry.ContainsKey("Apply")) entry["Apply"] = false;
        if (patch[section] is JObject target)
            foreach (var prop in to.Properties())
            {
                var take = keys.Length > 0 ? keys.Contains(prop.Name) : section != "Customize" || !hairKeys.Contains(prop.Name);
                if (take && target[prop.Name] is JObject t && t.ContainsKey("Apply")) t["Apply"] = true;
            }
        Plugin.Log.Information($"Looks: taking {label} from {look.Name}: " + string.Join(", ", keys.Select(k => $"{k}={to[k]?["Value"]}")));
        parts.ApplyGlamourer(patch);
        // Hair colour and highlights live in the hair's material: redraw so a modded hair picks them up.
        if (section == "Customize") PocketPhone.Phone.CPlusTemp.RedrawSoon();
        message = parts.LastProblem.Length > 0 ? parts.LastProblem : $"Took the {label.ToLowerInvariant()} from {look.Name}.";
    }

    // ---------- Folders (paths like "Raid/Savage/Tier 1") ----------

    private string currentFolder = string.Empty;
    private bool newFolderOpen;
    private string newFolderName = string.Empty;
    private string? renaming;
    private string renameText = string.Empty;

    public static string CleanPath(string path) =>
        string.Join('/', path.Split('/', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries));

    private static string Parent(string path) => path.Contains('/') ? path[..path.LastIndexOf('/')] : string.Empty;
    private static string LeafName(string path) => path.Contains('/') ? path[(path.LastIndexOf('/') + 1)..] : path;
    private static bool Inside(string path, string folder) =>
        path.Equals(folder, StringComparison.OrdinalIgnoreCase) || path.StartsWith(folder + "/", StringComparison.OrdinalIgnoreCase);

    /// <summary>Every folder there is, including the parents of nested ones, sorted.</summary>
    private List<string> AllFolders()
    {
        var set = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var f in file.Folders.Concat(file.Looks.Select(l => l.Folder)))
        {
            var p = CleanPath(f);
            while (p.Length > 0) { set.Add(p); p = Parent(p); }
        }
        return set.OrderBy(x => x, StringComparer.OrdinalIgnoreCase).ToList();
    }

    private List<string> SubFolders(string parent) =>
        AllFolders().Where(f => Parent(f).Equals(parent, StringComparison.OrdinalIgnoreCase)).ToList();

    private int CountIn(string folder) => file.Looks.Count(l => Inside(CleanPath(l.Folder), folder));

    private void MakeFolder(string parent, string name)
    {
        var leaf = CleanPath(name.Replace('/', ' '));
        if (leaf.Length == 0) return;
        var path = parent.Length > 0 ? parent + "/" + leaf : leaf;
        if (!file.Folders.Contains(path, StringComparer.OrdinalIgnoreCase)) file.Folders.Add(path);
        file.Save();
    }

    private void RenameFolder(string path, string newLeaf)
    {
        newLeaf = CleanPath(newLeaf.Replace('/', ' '));
        if (newLeaf.Length == 0) return;
        var parent = Parent(path);
        var to = parent.Length > 0 ? parent + "/" + newLeaf : newLeaf;
        string Move(string p) => Inside(p, path) ? to + p[path.Length..] : p;
        foreach (var l in file.Looks) l.Folder = Move(CleanPath(l.Folder));
        file.Folders = file.Folders.Select(f => Move(CleanPath(f))).Distinct(StringComparer.OrdinalIgnoreCase).ToList();
        if (Inside(currentFolder, path)) currentFolder = Move(currentFolder);
        file.Save();
    }

    /// <summary>Removes a folder; its looks and folders move up one level. No look is deleted.</summary>
    private void DeleteFolder(string path)
    {
        var parent = Parent(path);
        string Up(string p) => p.Equals(path, StringComparison.OrdinalIgnoreCase) ? parent
            : Inside(p, path) ? (parent.Length > 0 ? parent + "/" : "") + p[(path.Length + 1)..] : p;
        foreach (var l in file.Looks) l.Folder = Up(CleanPath(l.Folder));
        file.Folders = file.Folders.Select(f => Up(CleanPath(f))).Where(f => f.Length > 0)
            .Distinct(StringComparer.OrdinalIgnoreCase).ToList();
        if (Inside(currentFolder, path)) currentFolder = parent;
        file.Save();
    }

    private void DrawBreadcrumb(float s)
    {
        var parts = currentFolder.Length > 0 ? currentFolder.Split('/') : Array.Empty<string>();
        var w = ImGui.GetContentRegionAvail().X;
        var x0 = ImGui.GetCursorPosX();
        void Crumb(string label, string path, bool last, bool first)
        {
            var bw = ImGui.CalcTextSize(label).X + 18 * s;
            if (!first)
            {
                ImGui.SameLine(0, 4 * s);
                if (ImGui.GetCursorPosX() + bw + 14 * s > x0 + w) ImGui.NewLine();
                ImGui.TextColored(PhoneUi.TextDim, "›");
                ImGui.SameLine(0, 4 * s);
            }
            if (Pill($"{label}##crumb{path}", new Vector2(bw, 0), last ? PhoneUi.WithAlpha(Accent, 0.75f) : Soft)) currentFolder = path;
        }
        Crumb("All looks", string.Empty, parts.Length == 0, true);
        for (var i = 0; i < parts.Length; i++) Crumb(parts[i], string.Join('/', parts[..(i + 1)]), i == parts.Length - 1, false);
    }

    private void DrawFolderTiles(float s, float w)
    {
        var subs = SubFolders(currentFolder);
        var gap = 12 * s;
        var cw = (w - gap) / 2;
        var th = ImGui.GetFrameHeight() * 1.9f;
        var dl = ImGui.GetWindowDrawList();
        for (var i = 0; i < subs.Count; i++)
        {
            var f = subs[i];
            if (i % 2 == 1) ImGui.SameLine(0, gap);
            var p = ImGui.GetCursorScreenPos();
            if (ImGui.InvisibleButton($"##folder{f}", new Vector2(cw, th))) currentFolder = f;
            var hov = ImGui.IsItemHovered();
            if (ImGui.IsItemClicked(ImGuiMouseButton.Right)) ImGui.OpenPopup($"##fmenu{f}");
            dl.AddRectFilled(p, p + new Vector2(cw, th), PhoneUi.U32(new Vector4(1, 1, 1, hov ? 0.14f : 0.08f)), 12 * s);
            PhoneUi.IconCentered(dl, FontAwesomeIcon.Folder, p + new Vector2(18 * s, th / 2), 18 * s, PhoneUi.U32(Accent));
            var line = ImGui.GetTextLineHeight();
            var tx = p.X + 34 * s;
            dl.AddText(new Vector2(tx, p.Y + th / 2 - line), PhoneUi.U32(Vector4.One), PhoneUi.Ellipsize(LeafName(f), cw - 40 * s));
            var n = CountIn(f);
            dl.AddText(new Vector2(tx, p.Y + th / 2), PhoneUi.U32(PhoneUi.TextDim), $"{n} look{(n == 1 ? "" : "s")}");
            if (hov) ImGui.SetTooltip("Tap to open · right-click to rename or delete");
            if (ImGui.BeginPopup($"##fmenu{f}"))
            {
                if (ImGui.Selectable("Rename")) { renaming = f; renameText = LeafName(f); }
                if (ImGui.Selectable("Delete folder (looks move up)")) DeleteFolder(f);
                ImGui.EndPopup();
            }
        }
        if (subs.Count > 0) ImGui.Dummy(new Vector2(1, 4 * s));

        if (renaming != null)
        {
            ImGui.SetNextItemWidth(w * 0.62f);
            var enter = ImGui.InputTextWithHint("##renfolder", "New name", ref renameText, 30, ImGuiInputTextFlags.EnterReturnsTrue);
            ImGui.SameLine(0, 6 * s);
            if (Pill("Rename##rf", new Vector2(ImGui.GetContentRegionAvail().X, 0), PhoneUi.WithAlpha(Accent, 0.7f)) || enter)
            {
                RenameFolder(renaming, renameText);
                renaming = null;
            }
        }
    }

    /// <summary>Folder picker for one look: every folder, indented, plus "New folder here".</summary>
    private void FolderPicker(Look look, float s)
    {
        var cur = CleanPath(look.Folder);
        ImGui.SetNextItemWidth(-1);
        if (ImGui.BeginCombo("##lookfolderpick", cur.Length > 0 ? "Folder: " + cur.Replace("/", " › ") : "Folder: none"))
        {
            if (ImGui.Selectable("None (top level)", cur.Length == 0)) { look.Folder = string.Empty; file.Save(); }
            foreach (var f in AllFolders())
            {
                var depth = f.Count(ch => ch == '/');
                if (ImGui.Selectable(new string(' ', depth * 3) + LeafName(f) + "##pick" + f, f.Equals(cur, StringComparison.OrdinalIgnoreCase)))
                {
                    look.Folder = f;
                    file.Save();
                }
            }
            ImGui.EndCombo();
        }
    }

    public override void Update()
    {
        StartUp();
        if (trying != null && DateTime.Now >= tryEnds) EndTryOn(undo: true);
    }

    public override void OnClosed()
    {
        if (screen is Screen.Save or Screen.Crop && draft != null && !file.Looks.Contains(draft))
        {
            if (photoJob == null) LookPhotos.Delete(draft.Photo);
            draft = null;
        }
        if (screen is Screen.Save or Screen.Crop) screen = Screen.List;
    }

    // ---------- Drawing ----------

    public override void Draw(AppRect rect)
    {
        FinishPhotoJob();
        var s = PhoneUi.Scale;
        var barH = trying != null ? 58 * s : editing != null ? 72 * s : 0;
        using (ImRaii.Child("##looks", new Vector2(-1, -1 - barH), false))
        {
            switch (screen)
            {
                case Screen.Detail when open != null: DrawDetail(open, s); break;
                case Screen.Save when draft != null: DrawSave(draft, s); break;
                case Screen.Crop when cropFor != null: DrawCrop(s); break;
                default: screen = Screen.List; DrawList(s); break;
            }
        }
        if (trying != null) DrawTryOnBar(s, barH);
        else if (editing != null) DrawEditBar(s, barH);
    }

    private static bool Pill(string label, Vector2 size, Vector4 color)
    {
        using var c = ImRaii.PushColor(ImGuiCol.Button, color)
            .Push(ImGuiCol.ButtonHovered, PhoneUi.WithAlpha(color, Math.Min(1, color.W + 0.15f)))
            .Push(ImGuiCol.ButtonActive, PhoneUi.WithAlpha(color, Math.Min(1, color.W + 0.3f)));
        using var r = ImRaii.PushStyle(ImGuiStyleVar.FrameRounding, 10 * PhoneUi.Scale);
        return ImGui.Button(label, size);
    }

    private Vector4 Soft => new(1, 1, 1, 0.12f);

    private bool? weaponShown;
    private long weaponCheckedAt;

    /// <summary>Quick switch for Glamourer's "show weapon while sheathed", right now.</summary>
    private void DrawWeaponSwitch(float s, float w)
    {
        var now = Environment.TickCount64;
        if (now - weaponCheckedAt > 2000) { weaponShown = parts.WeaponShown(); weaponCheckedAt = now; }
        if (weaponShown == null) return;
        var on = weaponShown.Value;
        if (Pill(on ? "Sheathed weapon: showing  (tap to hide)" : "Sheathed weapon: hidden  (tap to show)",
                new Vector2(w, 0), on ? Soft : PhoneUi.WithAlpha(Accent, 0.45f)))
        {
            parts.SetWeaponShown(!on);
            weaponShown = !on;
            weaponCheckedAt = now;
        }
    }

    private void DrawMessage()
    {
        var text = message.Length > 0 ? message : photoError;
        if (text.Length == 0) return;
        ImGui.PushTextWrapPos();
        ImGui.TextColored(PhoneUi.TextDim, text);
        ImGui.PopTextWrapPos();
    }

    private void DrawList(float s)
    {
        var w = ImGui.GetContentRegionAvail().X;
        var h = ImGui.GetFrameHeight() + 6 * s;
        if (Pill("Save current look", new Vector2(w * 0.62f, h), PhoneUi.WithAlpha(Accent, 0.7f))) StartSave();
        ImGui.SameLine(0, 8 * s);
        if (Pill("Game look", new Vector2(ImGui.GetContentRegionAvail().X, h), Soft)) GameLook();
        DrawWeaponSwitch(s, w);
        DrawMessage();
        ImGui.Dummy(new Vector2(1, 4 * s));

        if (file.Looks.Count == 0)
        {
            ImGui.PushTextWrapPos();
            ImGui.TextColored(PhoneUi.TextDim, "No looks yet. Put on an outfit, then tap \"Save current look\". The phone takes a photo of you and remembers your Glamourer design, mods and the rest.");
            ImGui.PopTextWrapPos();
            return;
        }

        // Folders: breadcrumb, then this folder's sub-folders, then the looks right in it.
        if (currentFolder.Length > 0 && !AllFolders().Contains(currentFolder, StringComparer.OrdinalIgnoreCase)) currentFolder = string.Empty;
        DrawBreadcrumb(s);
        ImGui.SameLine(0, 6 * s);
        var nfw = ImGui.CalcTextSize("+ Folder").X + 18 * s;
        if (ImGui.GetContentRegionAvail().X < nfw) ImGui.NewLine();
        else ImGui.SetCursorPosX(ImGui.GetCursorPosX() + ImGui.GetContentRegionAvail().X - nfw);
        if (Pill("+ Folder##newfolder", new Vector2(nfw, 0), Soft)) { newFolderOpen = !newFolderOpen; newFolderName = string.Empty; }
        if (newFolderOpen)
        {
            ImGui.SetNextItemWidth(w * 0.62f);
            var enter = ImGui.InputTextWithHint("##newfoldername", currentFolder.Length > 0 ? $"New folder in {LeafName(currentFolder)}" : "New folder name", ref newFolderName, 30, ImGuiInputTextFlags.EnterReturnsTrue);
            ImGui.SameLine(0, 6 * s);
            if (Pill("Make##mkfolder", new Vector2(ImGui.GetContentRegionAvail().X, 0), PhoneUi.WithAlpha(Accent, 0.7f)) || enter)
            {
                MakeFolder(currentFolder, newFolderName);
                newFolderOpen = false;
            }
        }
        ImGui.Dummy(new Vector2(1, 2 * s));
        DrawFolderTiles(s, w);
        var shown = file.Looks.Where(l => CleanPath(l.Folder).Equals(currentFolder, StringComparison.OrdinalIgnoreCase)).ToList();
        if (shown.Count == 0 && SubFolders(currentFolder).Count == 0)
            ImGui.TextColored(PhoneUi.TextDim, "This folder is empty. Open a look and pick this folder to move it here.");

        var gap = 12 * s;
        var cw = (w - gap) / 2;
        var ph = cw * 1.15f;
        var dl = ImGui.GetWindowDrawList();
        var worn = file.Wearing;
        for (var i = 0; i < shown.Count; i++)
        {
            var look = shown[i];
            if (i % 2 == 1) ImGui.SameLine(0, gap);
            var p = ImGui.GetCursorScreenPos();
            var nameH = ImGui.GetFrameHeight() + 6 * s;
            ImGui.BeginGroup();
            if (ImGui.InvisibleButton($"##look{look.Id}", new Vector2(cw, ph)))
            {
                open = look;
                confirmDelete = false;
                message = string.Empty;
                screen = Screen.Detail;
            }
            var hov = ImGui.IsItemHovered();
            DrawPhoto(dl, look, p, p + new Vector2(cw, ph), 14 * s, small: true);
            if (hov) dl.AddRectFilled(p, p + new Vector2(cw, ph), PhoneUi.U32(new Vector4(1, 1, 1, 0.07f)), 14 * s);
            if (look.Id == worn || look == trying)
            {
                var tag = look == trying ? "Trying on" : "Wearing";
                var tw = ImGui.CalcTextSize(tag).X;
                var tp = p + new Vector2(6 * s);
                dl.AddRectFilled(tp, tp + new Vector2(tw + 10 * s, ImGui.GetTextLineHeight() + 4 * s), PhoneUi.U32(new Vector4(0, 0, 0, 0.55f)), 6 * s);
                dl.AddText(tp + new Vector2(5 * s, 2 * s), PhoneUi.U32(Vector4.One), tag);
            }
            // Name with a quick Wear button.
            var wearW = ImGui.CalcTextSize("Wear").X + 14 * s;
            var rowY = p.Y + ph + 4 * s;
            dl.AddText(new Vector2(p.X + 2 * s, rowY + (ImGui.GetFrameHeight() - ImGui.GetTextLineHeight()) / 2), PhoneUi.U32(Vector4.One), PhoneUi.Ellipsize(look.Name, cw - wearW - 8 * s));
            ImGui.SetCursorScreenPos(new Vector2(p.X + cw - wearW, rowY));
            var isWorn = look.Id == worn && trying == null;
            if (Pill($"{(isWorn ? "On" : "Wear")}##qw{look.Id}", new Vector2(wearW, 0), isWorn ? Soft : PhoneUi.WithAlpha(Accent, 0.7f)) && !isWorn) Wear(look);
            ImGui.SetCursorScreenPos(new Vector2(p.X, p.Y + ph + nameH));
            ImGui.Dummy(new Vector2(cw, 1));
            ImGui.EndGroup();
        }
        ImGui.Dummy(new Vector2(1, 8 * s));
    }

    /// <summary>The look's photo (cropped to fit), or its gear icons when it has none.</summary>
    private void DrawPhoto(ImDrawListPtr dl, Look look, Vector2 min, Vector2 max, float rounding, bool small)
    {
        var s = PhoneUi.Scale;
        var busy = photoFor == look && photoJob != null;
        var wrap = look.Photo != null && !busy
            ? Plugin.TextureProvider.GetFromFileAbsolute(LookPhotos.PathOf(look.Photo)).GetWrapOrDefault()
            : null;
        if (wrap != null)
        {
            var size = max - min;
            var a = size.X / size.Y;
            Vector2 uv0, uv1;
            if (a > LookPhotos.Aspect)
            {
                var frac = LookPhotos.Aspect / a;
                var v0 = Math.Min(0.06f, 1 - frac);
                (uv0, uv1) = (new Vector2(0, v0), new Vector2(1, v0 + frac));
            }
            else
            {
                var frac = a / LookPhotos.Aspect;
                (uv0, uv1) = (new Vector2((1 - frac) / 2, 0), new Vector2((1 + frac) / 2, 1));
            }
            dl.AddImageRounded(wrap.Handle, min, max, uv0, uv1, 0xFFFFFFFF, rounding);
            return;
        }

        dl.AddRectFilled(min, max, PhoneUi.U32(new Vector4(1, 1, 1, 0.07f)), rounding);
        if (busy)
        {
            PhoneUi.TextCentered(dl, "Taking photo...", (min + max) / 2, ImGui.GetFontSize(), PhoneUi.U32(PhoneUi.TextDim));
            return;
        }
        var inner = max.X - min.X - 16 * s;
        var gearH = DrawGear(dl, look.Gear, new Vector2(min.X + 8 * s, min.Y + 10 * s), inner, small ? 4 : 6, measureOnly: false);
        var hint = look.Gear.Count == 0 ? "No photo" : "No photo yet";
        PhoneUi.TextCentered(dl, hint, new Vector2((min.X + max.X) / 2, Math.Max(min.Y + gearH + 24 * s, max.Y - 14 * s)), ImGui.GetFontSize() * 0.85f, PhoneUi.U32(PhoneUi.TextDim));
    }

    private static readonly Dictionary<uint, (uint Icon, string Name)> ItemCache = new();
    private static readonly Dictionary<byte, uint> StainCache = new();

    private static (uint Icon, string Name) ItemInfo(uint id)
    {
        if (ItemCache.TryGetValue(id, out var v)) return v;
        var row = Plugin.DataManager.GetExcelSheet<Lumina.Excel.Sheets.Item>().GetRowOrDefault(id);
        v = row is { } r ? (r.Icon, r.Name.ExtractText()) : (0u, string.Empty);
        ItemCache[id] = v;
        return v;
    }

    private static uint StainColor(byte id)
    {
        if (StainCache.TryGetValue(id, out var c)) return c;
        var row = Plugin.DataManager.GetExcelSheet<Lumina.Excel.Sheets.Stain>().GetRowOrDefault(id);
        var rgb = row?.Color ?? 0;
        c = 0xFF000000u | ((rgb & 0xFF) << 16) | (rgb & 0xFF00) | ((rgb >> 16) & 0xFF);
        StainCache[id] = c;
        return c;
    }

    /// <summary>Item icons with dye dots, in rows of <paramref name="perRow"/>. Returns the height used.</summary>
    private static float DrawGear(ImDrawListPtr dl, List<GearSlot> gear, Vector2 pos, float width, int perRow, bool measureOnly, List<(Vector2 Min, Vector2 Max, string Tip)>? tips = null)
    {
        var s = PhoneUi.Scale;
        var shown = gear.Where(g => g.Item != 0 && ItemInfo(g.Item).Icon != 0).ToList();
        if (shown.Count == 0) return 0;
        var gap = 5 * s;
        var cell = Math.Min(34 * s, (width - gap * (perRow - 1)) / perRow);
        var dot = Math.Max(3 * s, cell * 0.16f);
        var rowH = cell + dot * 2 + 4 * s;
        var rows = (shown.Count + perRow - 1) / perRow;
        if (measureOnly) return rows * rowH;
        for (var i = 0; i < shown.Count; i++)
        {
            var g = shown[i];
            var cmin = pos + new Vector2(i % perRow * (cell + gap), i / perRow * rowH);
            var (icon, name) = ItemInfo(g.Item);
            var tex = Plugin.TextureProvider.GetFromGameIcon(new GameIconLookup(icon)).GetWrapOrEmpty();
            dl.AddRectFilled(cmin, cmin + new Vector2(cell), PhoneUi.U32(new Vector4(1, 1, 1, 0.1f)), 7 * s);
            dl.AddImageRounded(tex.Handle, cmin + new Vector2(2 * s), cmin + new Vector2(cell - 2 * s), Vector2.Zero, Vector2.One, 0xFFFFFFFF, 6 * s);
            var dots = new[] { g.Stain1, g.Stain2 }.Where(d => d != 0).ToArray();
            var dx = cmin.X + cell / 2 - (dots.Length * (dot * 2 + 2 * s) - 2 * s) / 2 + dot;
            foreach (var d in dots)
            {
                var c = new Vector2(dx, cmin.Y + cell + dot + 3 * s);
                dl.AddCircleFilled(c, dot, StainColor(d));
                dl.AddCircle(c, dot, 0x66000000, 12, 1);
                dx += dot * 2 + 2 * s;
            }
            tips?.Add((cmin, cmin + new Vector2(cell), name));
        }
        return rows * rowH;
    }

    private void DrawBackRow(string label, Action back)
    {
        if (ImGui.Button($"{label}##back", new Vector2(ImGui.GetContentRegionAvail().X, 0))) back();
    }

    private void DrawDetail(Look look, float s)
    {
        DrawBackRow("All looks", () => { screen = Screen.List; message = string.Empty; });

        var name = look.Name;
        ImGui.SetNextItemWidth(-1);
        if (ImGui.InputText("##lookname", ref name, 40)) look.Name = name.Length > 0 ? name : look.Name;
        if (ImGui.IsItemDeactivatedAfterEdit()) file.Save();

        FolderPicker(look, s);
        using (var wc = new Card())
        {
            var wi = look.ShowWeapon == null ? 0 : look.ShowWeapon.Value ? 1 : 2;
            var before = wi;
            wc.Segmented("Sheathed weapon", new[] { "Leave", "Show", "Hide" }, ref wi);
            if (wi != before)
            {
                look.ShowWeapon = wi == 0 ? null : wi == 1;
                file.Save();
            }
        }

        DrawPhotoWithButtons(look, s, Screen.Detail, ImGui.GetContentRegionAvail().X * 1.0f);

        // Gear strip.
        if (look.Gear.Any(g => g.Item != 0))
        {
            using var card = new Card();
            card.Custom((pos, w) =>
            {
                var tips = new List<(Vector2, Vector2, string)>();
                var h = DrawGear(ImGui.GetWindowDrawList(), look.Gear, pos, w, 6, false, tips);
                var mouse = ImGui.GetMousePos();
                foreach (var (a, b, tip) in tips)
                    if (ImGui.IsWindowHovered() && mouse.X >= a.X && mouse.Y >= a.Y && mouse.X < b.X && mouse.Y < b.Y && tip.Length > 0)
                        ImGui.SetTooltip(tip);
                ImGui.Dummy(new Vector2(w, h));
                return h;
            });
        }

        var bw = (ImGui.GetContentRegionAvail().X - 12 * s) / 3;
        var bh = ImGui.GetFrameHeight() + 4 * s;
        if (Pill("Wear", new Vector2(bw, bh), PhoneUi.WithAlpha(Accent, 0.7f))) Wear(look);
        ImGui.SameLine(0, 6 * s);
        if (Pill(trying == look ? "Trying..." : "Try on", new Vector2(bw, bh), Soft) && trying != look) TryOn(look);
        ImGui.SameLine(0, 6 * s);
        if (Pill("Update", new Vector2(bw, bh), Soft))
        {
            parts.Capture(look);
            file.Save();
            var got = new List<string>();
            if (look.Glamourer != null) got.Add("Glamourer");
            if (look.Mods.Count > 0) got.Add($"{look.Mods.Count} mod{(look.Mods.Count == 1 ? "" : "s")}");
            if (look.CustomizePlus != null) got.Add("Customize+");
            if (look.Heels != null) got.Add("heels");
            if (look.HonorificTitle != null) got.Add("title");
            if (look.Moodles != null) got.Add("moodles");
            message = (got.Count > 0 ? "Updated: " + string.Join(", ", got) + "." : "Nothing to update.")
                      + (parts.LastProblem.Length > 0 ? " " + parts.LastProblem : string.Empty);
        }
        // Edit toggle: unlock to change it in Glamourer / Penumbra, tap again to lock it into the look.
        var isEditing = editing == look;
        var full = ImGui.GetContentRegionAvail().X;
        if (Pill(isEditing ? "Lock it (update this look)##edit" : "Edit outfit (unlock)##edit", new Vector2(full, bh),
                isEditing ? PhoneUi.WithAlpha(Accent, 0.85f) : Soft))
        {
            if (isEditing) EndEdit(keep: true); else StartEdit(look);
        }
        if (ImGui.IsItemHovered())
            ImGui.SetTooltip(isEditing ? "Save what you're wearing now into this look and lock it again (or use the bar below)"
                : "Wears this look and unlocks its mods, so you can change it freely in Glamourer and Penumbra");
        DrawMessage();
        ImGui.Dummy(new Vector2(1, 2 * s));

        // Take just one piece over what you have on.
        if (look.Glamourer != null)
        {
            ImGui.SetCursorPosX(ImGui.GetCursorPosX() + 12 * s);
            ImGui.TextColored(PhoneUi.TextDim, "TAKE JUST ONE PART");
            var pw = (ImGui.GetContentRegionAvail().X - 6 * s) / 2;
            using (ImRaii.Disabled(!parts.HasGlamourer))
            {
                for (var i = 0; i < Pieces.Length; i++)
                {
                    if (i % 2 == 1) ImGui.SameLine(0, 6 * s);
                    if (Pill($"{Pieces[i].Label}##piece{i}", new Vector2(pw, 0), Soft)) TakePiece(look, i);
                    if (ImGui.IsItemHovered()) ImGui.SetTooltip($"{Pieces[i].Tip}, from this look, on top of what you wear now.");
                }
            }
            ImGui.Dummy(new Vector2(1, 4 * s));
        }

        if (DrawPartsCard(look, "What this look sets")) file.Save();
        if (Plugin.Config.PhoneBodies.Count > 0)
        {
            ImGui.SetNextItemWidth(-1);
            if (ImGui.BeginCombo("##phonebody", "Use a body saved in the Body app..."))
            {
                foreach (var body in Plugin.Config.PhoneBodies)
                    if (ImGui.Selectable(body.Name))
                    {
                        look.CustomizePlus = body.Json;
                        look.CustomizePlusName = body.Name + " (phone)";
                        look.CustomizePlusId = null;
                        look.UseCustomizePlus = true;
                        file.Save();
                    }
                ImGui.EndCombo();
            }
        }
        if (Plugin.Config.CameraPresets.Count > 0)
            CameraApp.PresetCombo("Camera preset when worn", look.CameraPreset, v => { look.CameraPreset = v; file.Save(); });
        if (parts.HasCustomizePlus && look.UseCustomizePlus)
        {
            ImGui.PushTextWrapPos();
            ImGui.TextColored(PhoneUi.TextDim, "Wearing this switches your saved Customize+ profile, so you can still edit it in Customize+.");
            ImGui.PopTextWrapPos();
            if (Pill("Release body profile", new Vector2(ImGui.GetContentRegionAvail().X, 0), Soft))
                parts.ReleaseBodyProfile();
        }

        if (!confirmDelete)
        {
            if (Pill("Delete look", new Vector2(ImGui.GetContentRegionAvail().X, 0), PhoneUi.WithAlpha(PhoneUi.Danger, 0.35f))) confirmDelete = true;
        }
        else
        {
            var half = (ImGui.GetContentRegionAvail().X - 6 * s) / 2;
            if (Pill("Delete it", new Vector2(half, 0), PhoneUi.WithAlpha(PhoneUi.Danger, 0.8f)))
            {
                if (file.Wearing == look.Id) file.Wearing = null;
                file.Looks.Remove(look);
                LookPhotos.Delete(look.Photo);
                file.Save();
                open = null;
                screen = Screen.List;
                return;
            }
            ImGui.SameLine(0, 6 * s);
            if (Pill("Keep it", new Vector2(half, 0), Soft)) confirmDelete = false;
        }
        ImGui.Dummy(new Vector2(1, 8 * s));
    }

    private void DrawPhotoWithButtons(Look look, float s, Screen back, float width)
    {
        var dl = ImGui.GetWindowDrawList();
        var p = ImGui.GetCursorScreenPos();
        var size = new Vector2(width, width * 0.95f);
        ImGui.Dummy(size);
        DrawPhoto(dl, look, p, p + size, 14 * s, small: false);

        // "Best in GPose" tag.
        var tag = "Best in GPose";
        var tw = ImGui.CalcTextSize(tag).X;
        var tp = new Vector2(p.X + size.X - tw - 16 * s, p.Y + 8 * s);
        dl.AddRectFilled(tp, tp + new Vector2(tw + 10 * s, ImGui.GetTextLineHeight() + 4 * s), PhoneUi.U32(new Vector4(0, 0, 0, 0.45f)), 6 * s);
        dl.AddText(tp + new Vector2(5 * s, 2 * s), PhoneUi.U32(Vector4.One), tag);

        // Retake / Screenshot / Upload on the bottom of the photo.
        var bh = ImGui.GetFrameHeight();
        var gap = 5 * s;
        var bw = (size.X - 16 * s - gap * 2) / 3;
        var y = p.Y + size.Y - bh - 8 * s;
        var after = ImGui.GetCursorScreenPos();
        var dark = new Vector4(0, 0, 0, 0.6f);
        ImGui.SetCursorScreenPos(new Vector2(p.X + 8 * s, y));
        if (Pill("Retake##rt", new Vector2(bw, bh), dark)) TakePhoto(look);
        if (ImGui.IsItemHovered()) ImGui.SetTooltip("Takes a new photo of you now (plugin windows are left out).\nIn GPose the game's HUD is hidden too.");
        ImGui.SameLine(0, gap);
        if (Pill("Screenshot##ls", new Vector2(bw, bh), dark)) UseLatestScreenshot(look, back);
        if (ImGui.IsItemHovered()) ImGui.SetTooltip("Use your newest game screenshot.");
        ImGui.SameLine(0, gap);
        if (Pill("Upload##up", new Vector2(bw, bh), dark)) PickFile(look, back);
        if (ImGui.IsItemHovered()) ImGui.SetTooltip("Pick any PNG, JPG or WebP on your PC.\nIt is copied and shrunk; your file is not changed.");
        ImGui.SetCursorScreenPos(after);
        ImGui.Dummy(new Vector2(1, 4 * s));
    }

    /// <summary>The switches for each part of a look. Returns true when one changed.</summary>
    private bool DrawPartsCard(Look look, string title)
    {
        var changed = false;
        var mods = look.Mods.Count == 0 ? "none in use"
            : $"{look.Mods.Count}: " + string.Join(", ", look.Mods.Select(m => m.Name));
        using (var card = new Card(title))
        {
            changed |= PartRow(card, "Glamourer design", look.Glamourer != null ? "gear, dyes and body" : "nothing saved", parts.HasGlamourer, look.Glamourer != null, () => look.UseGlamourer, v => look.UseGlamourer = v);
            changed |= PartRow(card, "Penumbra mods", mods, parts.HasPenumbra, look.Mods.Count > 0, () => look.UseMods, v => look.UseMods = v);
            if (look.UseMods)
                foreach (var m in look.Mods.ToList())
                    if (card.Button($"   {m.Name}##lm{m.Dir}", "Leave out", PhoneUi.WithAlpha(PhoneUi.Danger, 0.45f)))
                    {
                        // Wearing a look lifts its mods above others; leaving one out lets your normal mod order decide it.
                        look.Mods.Remove(m);
                        changed = true;
                    }
            changed |= PartRow(card, "Customize+ profile", look.CustomizePlusName ?? "none active", parts.HasCustomizePlus, look.CustomizePlus != null, () => look.UseCustomizePlus, v => look.UseCustomizePlus = v);
            changed |= PartRow(card, "Simple Heels", look.Heels != null ? (look.UseHeels ? "locks your offset (temp offsets won't work)" : "offset saved, not used") : "none", parts.HasHeels, look.Heels != null, () => look.UseHeels, v => look.UseHeels = v);
            changed |= PartRow(card, "Honorific title", look.HonorificTitle ?? "none", parts.HasHonorific, look.Honorific != null, () => look.UseHonorific, v => look.UseHonorific = v);
            changed |= PartRow(card, "Moodles", look.Moodles != null ? "moodles saved" : "none", parts.HasMoodles, look.Moodles != null, () => look.UseMoodles, v => look.UseMoodles = v);
            var emoteOk = EmoteCommands.IsValid(look.Emote);
            changed |= PartRow(card, "Emote when worn", look.Emote.Length == 0 ? "type one below, e.g. /dance" : emoteOk ? look.Emote : "not an emote", true, true, () => look.UseEmote, v => look.UseEmote = v);
            if (look.UseEmote)
            {
                card.Custom((pos, w) =>
                {
                    var e = look.Emote;
                    ImGui.SetNextItemWidth(w);
                    if (ImGui.InputTextWithHint("##emote", "/dance", ref e, 40)) look.Emote = e;
                    if (ImGui.IsItemDeactivatedAfterEdit()) changed = true;
                    return ImGui.GetFrameHeight();
                });
            }
        }
        return changed;
    }

    private static bool PartRow(Card card, string name, string value, bool installed, bool hasData, Func<bool> get, Action<bool> set)
    {
        var changed = false;
        card.Custom((pos, w) =>
        {
            var s = PhoneUi.Scale;
            var dl = ImGui.GetWindowDrawList();
            var h = ImGui.GetFrameHeight() * 0.95f;
            var sw = h * 1.75f;
            var line = ImGui.GetTextLineHeight();
            var rowH = Math.Max(h, line * 2 + 2 * s);
            var on = get() && installed && hasData;
            var note = !installed ? "plugin not loaded" : value;
            var col = installed && hasData ? Vector4.One : PhoneUi.TextDim;
            dl.AddText(pos, PhoneUi.U32(col), PhoneUi.Ellipsize(name, w - sw - 10 * s));
            dl.AddText(pos + new Vector2(0, line + 2 * s), PhoneUi.U32(PhoneUi.TextDim), PhoneUi.Ellipsize(note, w - sw - 10 * s));
            ImGui.SetCursorScreenPos(new Vector2(pos.X + w - sw, pos.Y + (rowH - h) / 2));
            using (ImRaii.Disabled(!installed || !hasData))
            {
                if (PhoneUi.ToggleSwitch("##part" + name, ref on)) { set(on); changed = true; }
            }
            return rowH;
        });
        return changed;
    }

    private void DrawSave(Look look, float s)
    {
        var w = ImGui.GetContentRegionAvail().X;
        var bw = 70 * s;
        if (Pill("Cancel", new Vector2(bw, 0), Soft))
        {
            if (photoFor != look) LookPhotos.Delete(look.Photo);
            draft = null;
            screen = Screen.List;
            return;
        }
        ImGui.SameLine();
        var title = "Save look";
        ImGui.SetCursorPosX((w - ImGui.CalcTextSize(title).X) / 2);
        ImGui.TextUnformatted(title);
        ImGui.SameLine(w - bw);
        using (ImRaii.Disabled(photoFor == look))
        {
            if (Pill("Save", new Vector2(bw, 0), PhoneUi.WithAlpha(Accent, 0.8f)))
            {
                look.Saved = DateTime.Now;
                file.Looks.Insert(0, look);
                file.Save();
                draft = null;
                if (editing != null)
                {
                    // Saved as new: wear the new look (locked); the old one keeps what it had.
                    parts.DropUnlocked();
                    editing = null;
                    parts.ClearOurs();
                    parts.Apply(look, glamourer: false, emote: false);
                    file.Wearing = look.Id;
                    file.Save();
                }
                open = look;
                message = $"Saved {look.Name}.";
                screen = Screen.Detail;
                return;
            }
        }

        ImGui.Dummy(new Vector2(1, 4 * s));
        var name = look.Name;
        ImGui.SetNextItemWidth(-1);
        if (ImGui.InputTextWithHint("##draftname", "Name", ref name, 40)) look.Name = name;

        // Photo preview with the three photo choices beside it.
        var dl = ImGui.GetWindowDrawList();
        var p = ImGui.GetCursorScreenPos();
        var pw = 110 * s;
        var psize = new Vector2(pw, pw / LookPhotos.Aspect);
        DrawPhoto(dl, look, p, p + psize, 12 * s, small: true);
        var x = p.X + pw + 10 * s;
        var bwide = w - pw - 10 * s;
        ImGui.SetCursorScreenPos(new Vector2(x, p.Y + 2 * s));
        ImGui.PushTextWrapPos(x + bwide);
        ImGui.TextColored(PhoneUi.TextDim, photoError.Length > 0 ? photoError : "Photo taken just now, cropped around you.");
        ImGui.PopTextWrapPos();
        ImGui.SetCursorScreenPos(new Vector2(x, ImGui.GetCursorScreenPos().Y + 4 * s));
        if (Pill("Retake", new Vector2(bwide, 0), Soft)) TakePhoto(look);
        ImGui.SetCursorScreenPos(new Vector2(x, ImGui.GetCursorScreenPos().Y));
        if (Pill("Use latest screenshot", new Vector2(bwide, 0), Soft)) UseLatestScreenshot(look, Screen.Save);
        ImGui.SetCursorScreenPos(new Vector2(x, ImGui.GetCursorScreenPos().Y));
        if (Pill("Upload photo...", new Vector2(bwide, 0), Soft)) PickFile(look, Screen.Save);
        ImGui.SetCursorScreenPos(new Vector2(p.X, Math.Max(ImGui.GetCursorScreenPos().Y, p.Y + psize.Y) + 8 * s));

        if (parts.LastProblem.Length > 0) ImGui.TextColored(PhoneUi.TextDim, parts.LastProblem);
        DrawPartsCard(look, "Include in this look");
    }

    private void DrawCrop(float s)
    {
        var look = cropFor!;
        var w = ImGui.GetContentRegionAvail().X;
        var bw = 80 * s;
        if (Pill("Cancel", new Vector2(bw, 0), Soft)) { screen = cropBack; return; }
        ImGui.SameLine();
        var title = "Crop photo";
        ImGui.SetCursorPosX((w - ImGui.CalcTextSize(title).X) / 2);
        ImGui.TextUnformatted(title);
        ImGui.SameLine(w - bw);

        var tex = Plugin.TextureProvider.GetFromFileAbsolute(cropPath).GetWrapOrDefault();
        var area = new Vector2(w, Math.Min(ImGui.GetContentRegionAvail().Y - 120 * s, w * 1.35f));
        var frameH = area.Y - 30 * s;
        var frame = new Vector2(frameH * LookPhotos.Aspect, frameH);
        if (frame.X > w - 20 * s) frame = new Vector2(w - 20 * s, (w - 20 * s) / LookPhotos.Aspect);

        Vector2 uv0 = Vector2.Zero, uv1 = Vector2.One;
        Vector2 drawn = Vector2.One;
        if (tex != null)
        {
            var img = new Vector2(tex.Width, tex.Height);
            var cover = Math.Max(frame.X / img.X, frame.Y / img.Y);
            drawn = img * cover * cropZoom;
            var maxPan = (drawn - frame) / 2;
            cropPan = Vector2.Clamp(cropPan, -maxPan, maxPan);
            var rel0 = drawn / 2 - cropPan - frame / 2; // frame top-left inside the drawn image
            uv0 = rel0 / drawn;
            uv1 = (rel0 + frame) / drawn;
        }

        using (ImRaii.Disabled(tex == null || photoFor == look))
        {
            if (Pill("Use photo", new Vector2(bw, 0), PhoneUi.WithAlpha(Accent, 0.8f)) && tex != null)
            {
                photoError = string.Empty;
                photoFor = look;
                photoJob = LookPhotos.FromFile(cropPath, uv0, uv1, look.Id);
                screen = cropBack;
                return;
            }
        }

        ImGui.Dummy(new Vector2(1, 4 * s));
        var dl = ImGui.GetWindowDrawList();
        var p = ImGui.GetCursorScreenPos();
        ImGui.InvisibleButton("##croparea", area);
        var active = ImGui.IsItemActive();
        var hovered = ImGui.IsItemHovered();
        var center = p + area / 2;
        var fmin = center - frame / 2;
        var fmax = center + frame / 2;
        dl.PushClipRect(p, p + area, true);
        dl.AddRectFilled(p, p + area, PhoneUi.U32(new Vector4(0, 0, 0, 0.6f)), 12 * s);
        if (tex == null)
        {
            PhoneUi.TextCentered(dl, "Loading picture...", center, ImGui.GetFontSize(), PhoneUi.U32(PhoneUi.TextDim));
        }
        else
        {
            if (active && ImGui.IsMouseDragging(ImGuiMouseButton.Left, 0))
                cropPan += ImGui.GetIO().MouseDelta;
            if (hovered && ImGui.GetIO().MouseWheel != 0)
                cropZoom = Math.Clamp(cropZoom * (1 + ImGui.GetIO().MouseWheel * 0.1f), 1f, 5f);
            var imin = center + cropPan - drawn / 2;
            dl.AddImage(tex.Handle, imin, imin + drawn);
            // Dim what falls outside the frame.
            var dim = PhoneUi.U32(new Vector4(0, 0, 0, 0.55f));
            dl.AddRectFilled(p, new Vector2(p.X + area.X, fmin.Y), dim);
            dl.AddRectFilled(new Vector2(p.X, fmax.Y), p + area, dim);
            dl.AddRectFilled(new Vector2(p.X, fmin.Y), new Vector2(fmin.X, fmax.Y), dim);
            dl.AddRectFilled(new Vector2(fmax.X, fmin.Y), new Vector2(p.X + area.X, fmax.Y), dim);
            dl.AddRect(fmin, fmax, PhoneUi.U32(Vector4.One), 10 * s, ImDrawFlags.None, 2 * s);
            PhoneUi.TextCentered(dl, "Drag to move, scroll to zoom", new Vector2(center.X, p.Y + area.Y - 10 * s), ImGui.GetFontSize() * 0.85f, PhoneUi.U32(new Vector4(1, 1, 1, 0.85f)));
        }
        dl.PopClipRect();

        ImGui.Dummy(new Vector2(1, 4 * s));
        using (var card = new Card())
            card.Slider("Zoom", ref cropZoom, 1f, 5f, "%.1fx");
        ImGui.PushTextWrapPos();
        ImGui.TextColored(PhoneUi.TextDim, $"{Path.GetFileName(cropPath)} is copied into PocketPhone's own folder and shrunk. Your file is not changed.");
        ImGui.PopTextWrapPos();
    }

    private void DrawTryOnBar(float s, float barH)
    {
        var look = trying!;
        var dl = ImGui.GetWindowDrawList();
        var p = ImGui.GetCursorScreenPos() + new Vector2(0, 4 * s);
        var w = ImGui.GetContentRegionAvail().X;
        var h = barH - 8 * s;
        dl.AddRectFilled(p, p + new Vector2(w, h), PhoneUi.U32(new Vector4(0.14f, 0.15f, 0.19f, 0.97f)), 14 * s);

        // Countdown ring.
        var left = Math.Max(0, (tryEnds - DateTime.Now).TotalSeconds);
        var r = h * 0.32f;
        var c = p + new Vector2(10 * s + r, h / 2);
        dl.AddCircle(c, r, PhoneUi.U32(new Vector4(1, 1, 1, 0.15f)), 32, 3 * s);
        var frac = (float)(left / TryOnSeconds);
        if (frac > 0)
        {
            dl.PathArcTo(c, r, -MathF.PI / 2, -MathF.PI / 2 + MathF.Tau * frac, 32);
            dl.PathStroke(PhoneUi.U32(Accent), ImDrawFlags.None, 3 * s);
        }
        PhoneUi.TextCentered(dl, $"{Math.Ceiling(left):0}", c, ImGui.GetFontSize() * 0.9f, PhoneUi.U32(Vector4.One));

        var bh = ImGui.GetFrameHeight();
        var bw = 52 * s;
        var tx = c.X + r + 10 * s;
        var textW = w - (tx - p.X) - bw * 2 - 18 * s;
        var line = ImGui.GetTextLineHeight();
        dl.AddText(new Vector2(tx, p.Y + h / 2 - line), PhoneUi.U32(Vector4.One), PhoneUi.Ellipsize($"Trying on {look.Name}", textW));
        dl.AddText(new Vector2(tx, p.Y + h / 2), PhoneUi.U32(PhoneUi.TextDim), PhoneUi.Ellipsize("Goes back on its own", textW));

        ImGui.SetCursorScreenPos(new Vector2(p.X + w - bw * 2 - 14 * s, p.Y + (h - bh) / 2));
        if (Pill("Undo##try", new Vector2(bw, bh), Soft)) EndTryOn(undo: true);
        ImGui.SameLine(0, 6 * s);
        if (Pill("Keep##try", new Vector2(bw, bh), PhoneUi.WithAlpha(Accent, 0.85f))) EndTryOn(undo: false);
    }
}
