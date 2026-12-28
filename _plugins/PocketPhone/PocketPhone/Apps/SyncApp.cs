using System;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface;
using PocketPhone.Phone;

namespace PocketPhone.Apps;

/// <summary>Loporrit Sync at a glance: who's being synced near you, and your syncshells with your notes.</summary>
public sealed class SyncApp : PhoneApp
{
    public SyncApp(Plugin plugin) : base(plugin) { }

    public override string Id => "sync";
    public override string Name => "Sync";
    public override FontAwesomeIcon Icon => FontAwesomeIcon.Sync;
    public override Vector4 Accent => new(0.55f, 0.75f, 1f, 1f);

    private int? synced;
    private DateTime nextAsk = DateTime.MinValue;

    public override void Draw(AppRect rect)
    {
        if (!Loporrit.Loaded)
        {
            using var c = new Card();
            c.Value("Loporrit Sync isn't loaded", string.Empty, PhoneUi.TextDim);
            return;
        }
        if (DateTime.Now >= nextAsk) { synced = Loporrit.SyncedNearby(); nextAsk = DateTime.Now.AddSeconds(2); }
        using (var c = new Card())
            c.Value("Synced near you", synced?.ToString() ?? "can't ask");

        var shells = Loporrit.Shells();
        using (var c = new Card("Your syncshells"))
        {
            if (shells.Count == 0) c.Value("None saved yet", string.Empty, PhoneUi.TextDim);
            foreach (var s in shells)
            {
                var label = ShellChatApp.Label(Plugin.Config, s);
                if (c.Link($"#{s.Number}  {label}##sync{s.Gid}", s.Enabled ? Loporrit.Command(s.Number) ?? "" : "chat off", null, FontAwesomeIcon.Comments))
                {
                    ShellChatApp.OpenShell = s.Number;
                    Plugin.OpenAppById("shellchat");
                }
            }
        }
        ImGui.PushTextWrapPos();
        ImGui.TextColored(PhoneUi.TextDim, "Names, members and pausing are in Loporrit's own window: the phone only reads what Loporrit shares. Tap a shell to chat in Shell Chat.");
        ImGui.PopTextWrapPos();
    }
}
