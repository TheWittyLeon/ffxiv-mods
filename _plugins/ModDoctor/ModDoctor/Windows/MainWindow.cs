using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface.Utility.Raii;
using Dalamud.Interface.Windowing;

namespace ModDoctor.Windows;

public sealed class MainWindow : Window
{
    private readonly Views views;

    public MainWindow(Views views) : base("ModDoctor##main")
    {
        this.views = views;
        SizeConstraints = new WindowSizeConstraints { MinimumSize = new Vector2(560, 380), MaximumSize = new Vector2(4000, 4000) };
        Size = new Vector2(820, 600);
        SizeCondition = ImGuiCond.FirstUseEver;
    }

    public override void Draw()
    {
        using var tabs = ImRaii.TabBar("##tabs");
        if (!tabs) return;
        using (var t = ImRaii.TabItem("Model check"))
            if (t) views.DrawModelCheck();
        using (var t = ImRaii.TabItem("Who wins"))
            if (t) views.DrawWhoWins();
        using (var t = ImRaii.TabItem("Layer order"))
            if (t) views.DrawLayerOrder();
    }
}
