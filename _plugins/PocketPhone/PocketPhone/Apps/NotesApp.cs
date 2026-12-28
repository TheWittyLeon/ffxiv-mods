using System;
using System.Linq;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface;
using Dalamud.Interface.Utility.Raii;
using PocketPhone.Phone;

namespace PocketPhone.Apps;

/// <summary>Simple notes saved in the plugin configuration.</summary>
public sealed class NotesApp : PhoneApp
{
    public NotesApp(Plugin plugin) : base(plugin) { }

    public override string Id => "notes";
    public override string Name => "Notes";
    public override FontAwesomeIcon Icon => FontAwesomeIcon.StickyNote;
    public override Vector4 Accent => new(0.98f, 0.80f, 0.25f, 1f);

    private Note? editing;
    private bool dirty;
    private bool confirmDelete;
    private string filter = string.Empty;

    public override void OnClosed()
    {
        SaveIfDirty();
        editing = null;
        confirmDelete = false;
    }

    private void SaveIfDirty()
    {
        if (!dirty) return;
        dirty = false;
        Plugin.Config.Save();
    }

    public override void Draw(AppRect rect)
    {
        if (editing != null) DrawEditor(rect);
        else DrawList(rect);
    }

    private void DrawList(AppRect rect)
    {
        var s = PhoneUi.Scale;
        var notes = Plugin.Config.Notes;
        var spacing = ImGui.GetStyle().ItemSpacing.X;
        var newW = 70 * s;

        ImGui.SetNextItemWidth(rect.Size.X - newW - spacing);
        ImGui.InputTextWithHint("##filter", "Search notes", ref filter, 100);
        ImGui.SameLine();
        if (ImGui.Button("+ New", new Vector2(newW, 0)))
        {
            var n = new Note();
            notes.Insert(0, n);
            dirty = true;
            SaveIfDirty();
            editing = n;
            return;
        }
        ImGui.Spacing();

        if (notes.Count == 0)
        {
            ImGui.Spacing();
            ImGui.TextWrapped("No notes yet. Press \"+ New\" to write one.");
            return;
        }

        using var list = ImRaii.Child("##notes", new Vector2(-1, -1), false);
        if (!list) return;
        var shown = 0;
        using (var card = new Card())
        {
            foreach (var note in notes.OrderByDescending(n => n.Modified).ToList())
            {
                var title = string.IsNullOrWhiteSpace(note.Title) ? FirstLine(note.Body) : note.Title;
                if (string.IsNullOrWhiteSpace(title)) title = "New note";
                if (filter.Length > 0
                    && !title.Contains(filter, StringComparison.OrdinalIgnoreCase)
                    && !note.Body.Contains(filter, StringComparison.OrdinalIgnoreCase))
                    continue;
                var date = note.Modified.Date == DateTime.Today ? note.Modified.ToString("t") : note.Modified.ToString("d MMM");
                if (card.Link($"{title}##{note.Id}", date))
                {
                    editing = note;
                    confirmDelete = false;
                }
                shown++;
            }
            if (shown == 0) card.Value("No matches", string.Empty);
        }
    }

    private void DrawEditor(AppRect rect)
    {
        var note = editing!;
        var s = PhoneUi.Scale;
        var spacing = ImGui.GetStyle().ItemSpacing.X;

        var title = note.Title;
        ImGui.SetNextItemWidth(rect.Size.X);
        if (ImGui.InputTextWithHint("##title", "Title", ref title, 120))
        {
            note.Title = title;
            Touch(note);
        }

        var body = note.Body;
        var bodyH = ImGui.GetContentRegionAvail().Y - ImGui.GetFrameHeightWithSpacing() - 4 * s;
        if (ImGui.InputTextMultiline("##body", ref body, 20000, new Vector2(rect.Size.X, bodyH)))
        {
            note.Body = body;
            Touch(note);
        }
        // Save when the user stops typing in a field, not on every keystroke.
        if (ImGui.IsItemDeactivatedAfterEdit()) SaveIfDirty();

        var w = (rect.Size.X - spacing) / 2;
        if (ImGui.Button("Done", new Vector2(w, 30 * s)))
        {
            if (string.IsNullOrWhiteSpace(note.Title) && string.IsNullOrWhiteSpace(note.Body))
            {
                Plugin.Config.Notes.Remove(note);
                dirty = true;
            }
            SaveIfDirty();
            editing = null;
            return;
        }
        ImGui.SameLine();
        using (ImRaii.PushColor(ImGuiCol.Button, new Vector4(0.75f, 0.22f, 0.25f, confirmDelete ? 1f : 0.6f)))
        using (ImRaii.PushColor(ImGuiCol.ButtonHovered, new Vector4(0.85f, 0.28f, 0.30f, 1f)))
        {
            if (ImGui.Button(confirmDelete ? "Really delete?" : "Delete", new Vector2(w, 30 * s)))
            {
                if (!confirmDelete) confirmDelete = true;
                else
                {
                    Plugin.Config.Notes.Remove(note);
                    dirty = true;
                    SaveIfDirty();
                    editing = null;
                    confirmDelete = false;
                }
            }
        }
    }

    private void Touch(Note note)
    {
        note.Modified = DateTime.Now;
        dirty = true;
    }

    private static string FirstLine(string text)
    {
        var i = text.IndexOf('\n');
        return (i < 0 ? text : text[..i]).Trim();
    }
}
