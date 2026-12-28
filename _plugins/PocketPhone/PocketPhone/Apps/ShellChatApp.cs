using System;
using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using System.Text.RegularExpressions;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface;
using Dalamud.Interface.Utility.Raii;
using PocketPhone.Phone;

namespace PocketPhone.Apps;

/// <summary>
/// Syncshell chat for Loporrit Sync. Sending runs Loporrit's own /ssN command (only when you press Send or Enter).
/// Receiving reads the lines Loporrit prints into game chat ("[SSn]&lt;Name&gt; text"); kept in memory only.
/// </summary>
public sealed class ShellChatApp : PhoneApp, IDisposable
{
    public ShellChatApp(Plugin plugin) : base(plugin)
    {
        Plugin.ChatGui.ChatMessage += OnChat;
    }

    public override string Id => "shellchat";
    public override string Name => "Shell Chat";
    public override FontAwesomeIcon Icon => FontAwesomeIcon.Comments;
    public override Vector4 Accent => new(0.62f, 0.55f, 1f, 1f);

    /// <summary>Set by the Sync app to open a shell's tab.</summary>
    public static int? OpenShell;

    private sealed record Line(DateTime At, string Sender, string Text, bool Mine);
    private const int Keep = 300;
    private readonly Dictionary<int, List<Line>> history = new();
    private readonly Dictionary<int, int> unread = new();
    private int tab = 1;
    private string draft = string.Empty;
    private string status = string.Empty;
    private bool open;
    private bool scrollDown;
    private int? renaming;
    private string renameText = string.Empty;

    // Loporrit prints shell chat as "[SS2]<Name> text" (or [LSS2] when its /ss commands were taken).
    // The label may be "SS2"/"LSS2" or the shell's name, so any "[label]<Name> text" line is read and matched to a shell.
    private static readonly Regex Pattern = new(@"^\[([^\]]{1,40})\]\s*<([^>]{1,60})>\s?(.*)$", RegexOptions.Compiled | RegexOptions.Singleline);
    private static readonly Regex Numbered = new(@"^L?SS\s*#?(\d+)$", RegexOptions.Compiled | RegexOptions.IgnoreCase);

    /// <summary>Which shell a printed label means: "SS2" → 2, or a shell whose note / your label / ID matches; 0 if unknown.</summary>
    private int ShellOf(string label)
    {
        label = label.Trim();
        var m = Numbered.Match(label);
        if (m.Success && int.TryParse(m.Groups[1].Value, out var n)) return n;
        foreach (var sh in Loporrit.Shells())
            if (label.Equals(sh.Note, StringComparison.OrdinalIgnoreCase) || label.Equals(sh.Gid, StringComparison.OrdinalIgnoreCase)
                || label.Equals(Label(Plugin.Config, sh), StringComparison.OrdinalIgnoreCase))
                return sh.Number;
        return 0;
    }

    public override string? Badge
    {
        get
        {
            var n = unread.Values.Sum();
            return n == 0 ? null : n > 99 ? "99+" : n.ToString();
        }
    }

    public void Dispose() => Plugin.ChatGui.ChatMessage -= OnChat;

    /// <summary>Your label for a shell: set on the phone, else your Loporrit note, else "Shell N".</summary>
    public static string Label(Configuration c, Loporrit.Shell s)
        => c.ShellLabels.TryGetValue(s.Number, out var l) && l.Length > 0 ? l : s.Note.Length > 0 ? s.Note : $"Shell {s.Number}";

    private void OnChat(Dalamud.Game.Chat.IHandleableChatMessage msg)
    {
        try
        {
            if (!Plugin.Apps.IsInstalled(this)) return; // not installed: no capture, banner or badge
            var text = msg.Message.TextValue;
            if (text.Length < 6 || text[0] != '[') return;
            var m = Pattern.Match(text);
            if (!m.Success) return;
            var n = ShellOf(m.Groups[1].Value);
            if (n == 0) Plugin.Log.Debug($"Shell Chat: label [{m.Groups[1].Value}] didn't match a shell number, filed under Other");
            var who = m.Groups[2].Value.Trim();
            var me = Plugin.ObjectTable.LocalPlayer?.Name.TextValue;
            var mine = me != null && who.StartsWith(me, StringComparison.OrdinalIgnoreCase);
            Add(n, new Line(DateTime.Now, who, m.Groups[3].Value, mine));
            if (mine) return;
            if (!(open && tab == n)) unread[n] = unread.GetValueOrDefault(n) + 1;
            if (Plugin.Config.ShellChatBanners && !(open && tab == n))
                Plugin.Notifications.Push(this, $"#{n} {who}", m.Groups[3].Value, echoToChat: false);
        }
        catch (Exception e) { Plugin.Log.Debug(e, "Shell Chat: couldn't read a chat line"); }
    }

    private void Add(int n, Line l)
    {
        if (!history.TryGetValue(n, out var list)) history[n] = list = new List<Line>();
        list.Add(l);
        if (list.Count > Keep) list.RemoveRange(0, list.Count - Keep);
        if (n == tab) scrollDown = true;
    }

    public override void OnOpened()
    {
        open = true;
        if (OpenShell is { } s) { tab = s; OpenShell = null; }
        unread.Remove(tab);
        scrollDown = true;
    }

    public override void OnClosed() => open = false;

    private void Send(int n)
    {
        // One line, trimmed to FFXIV's chat length; sent through Loporrit's own command handler (not the game chat box).
        var text = string.Join(' ', draft.Split('\r', '\n')).Trim();
        if (text.Length == 0) return;
        if (text.Length > 400) text = text[..400];
        var cmd = Loporrit.Command(n);
        if (cmd == null) { status = $"Loporrit has no {"/ss" + n} command (is the shell's chat on?)."; return; }
        status = GameChat.PluginCommand($"{cmd} {text}") ? string.Empty : "Loporrit didn't take the message.";
        if (status.Length == 0) draft = string.Empty;
    }

    public override void Draw(AppRect rect)
    {
        var s = PhoneUi.Scale;
        if (OpenShell is { } os) { tab = os; OpenShell = null; }
        if (!Loporrit.Loaded)
        {
            using var c = new Card();
            c.Value("Loporrit Sync isn't loaded", string.Empty, PhoneUi.TextDim);
            return;
        }
        var shells = Loporrit.Shells();
        var numbers = shells.Select(x => x.Number).Union(history.Keys).Distinct().OrderBy(x => x).ToList();
        if (numbers.Count == 0) numbers.Add(1);
        if (!numbers.Contains(tab)) tab = numbers[0];
        unread.Remove(tab);

        // Tabs: one per shell number.
        foreach (var n in numbers)
        {
            var sh = shells.FirstOrDefault(x => x.Number == n);
            var label = n == 0 ? "Other" : sh != null ? Label(Plugin.Config, sh) : $"Shell {n}";
            var u = unread.GetValueOrDefault(n);
            using (ImRaii.PushColor(ImGuiCol.Button, n == tab ? PhoneUi.WithAlpha(Accent, 0.6f) : new Vector4(1, 1, 1, 0.08f)))
                if (ImGui.Button($"{n} {Trim(label, 10)}{(u > 0 ? $" ({u})" : "")}##sct{n}")) { tab = n; scrollDown = true; }
            if (ImGui.IsItemHovered()) ImGui.SetTooltip($"{label} · right-click to rename");
            if (ImGui.IsItemClicked(ImGuiMouseButton.Right)) { renaming = n; renameText = label; }
            ImGui.SameLine(0, 4 * s);
        }
        ImGui.NewLine();

        if (renaming is { } rn)
        {
            ImGui.SetNextItemWidth(ImGui.GetContentRegionAvail().X * 0.6f);
            var enter = ImGui.InputText("##scren", ref renameText, 40, ImGuiInputTextFlags.EnterReturnsTrue);
            ImGui.SameLine();
            if (ImGui.Button("Save##scren") || enter)
            {
                if (renameText.Trim().Length == 0) Plugin.Config.ShellLabels.Remove(rn);
                else Plugin.Config.ShellLabels[rn] = renameText.Trim();
                Plugin.Config.Save();
                renaming = null;
            }
            ImGui.SameLine();
            if (ImGui.Button("Cancel##scren")) renaming = null;
        }

        // Messages.
        var bottom = ImGui.GetFrameHeight() * 2 + 14 * s + (status.Length > 0 ? ImGui.GetTextLineHeightWithSpacing() : 0);
        using (var child = ImRaii.Child("##scmsgs", new Vector2(-1, -bottom), true))
        {
            if (child)
            {
                var lines = history.GetValueOrDefault(tab);
                if (lines == null || lines.Count == 0)
                {
                    ImGui.PushTextWrapPos();
                    ImGui.TextColored(PhoneUi.TextDim, "No messages since the phone loaded. New shell messages show up here (only kept while the game is running).");
                    ImGui.PopTextWrapPos();
                }
                else
                {
                    ImGui.PushTextWrapPos();
                    foreach (var l in lines)
                    {
                        ImGui.TextColored(l.Mine ? Accent : new Vector4(0.75f, 0.85f, 1f, 1f), $"{l.At:HH:mm} {l.Sender}");
                        ImGui.TextUnformatted(l.Text);
                        ImGui.Spacing();
                    }
                    ImGui.PopTextWrapPos();
                }
                if (scrollDown) { ImGui.SetScrollHereY(1f); scrollDown = false; }
            }
        }

        // Send box: sends only on Send or Enter.
        ImGui.SetNextItemWidth(ImGui.GetContentRegionAvail().X - 64 * s);
        var go = ImGui.InputTextWithHint("##scdraft", $"Message to #{tab}", ref draft, 400, ImGuiInputTextFlags.EnterReturnsTrue);
        ImGui.SameLine();
        using (ImRaii.Disabled(draft.Trim().Length == 0 || tab == 0))
            if (ImGui.Button("Send##scsend", new Vector2(-1, 0)) || go)
            {
                Send(tab);
                ImGui.SetKeyboardFocusHere(-1);
            }
        var banners = Plugin.Config.ShellChatBanners;
        if (ImGui.Checkbox("Banners for new messages##scb", ref banners)) { Plugin.Config.ShellChatBanners = banners; Plugin.Config.Save(); }
        if (status.Length > 0) ImGui.TextColored(PhoneUi.Danger, status);
    }

    private static string Trim(string t, int n) => t.Length <= n ? t : t[..(n - 1)] + "…";
}
