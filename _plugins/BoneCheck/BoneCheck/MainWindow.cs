using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface.Utility.Raii;
using Dalamud.Interface.Windowing;

namespace BoneCheck;

public sealed class MainWindow : Window
{
    private readonly Plugin plugin;

    public MainWindow(Plugin plugin) : base("BoneCheck##main")
    {
        this.plugin = plugin;
        SizeConstraints = new WindowSizeConstraints { MinimumSize = new Vector2(380, 260), MaximumSize = new Vector2(4000, 4000) };
        Size = new Vector2(520, 520);
        SizeCondition = ImGuiCond.FirstUseEver;
    }

    public override void OnOpen() => plugin.Checker.Now();

    public override void Draw()
    {
        using (var child = ImRaii.Child("##report", new Vector2(0, -ImGui.GetFrameHeightWithSpacing() * 3.4f)))
        {
            if (child) plugin.View.Draw(false);
        }

        ImGui.Separator();
        var cfg = plugin.Config;
        var banners = cfg.PhoneBanners;
        if (ImGui.Checkbox("Banner on the phone when a new problem shows up", ref banners)) { cfg.PhoneBanners = banners; cfg.Save(); }
        var chat = cfg.ChatWhenNoPhone;
        if (ImGui.Checkbox("Tell me in chat when no phone banner can be shown", ref chat)) { cfg.ChatWhenNoPhone = chat; cfg.Save(); }
        var odd = cfg.WarnOddScale;
        if (ImGui.Checkbox("Also warn about bones scaled to 0 or more than 10x", ref odd)) { cfg.WarnOddScale = odd; cfg.Save(); plugin.Checker.Now(); }
    }
}
