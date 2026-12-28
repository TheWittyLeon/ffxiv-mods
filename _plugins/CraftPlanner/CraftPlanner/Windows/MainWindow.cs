using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface.Windowing;

namespace CraftPlanner.Windows;

public sealed class MainWindow : Window
{
    private readonly Plugin plugin;

    public MainWindow(Plugin plugin) : base("CraftPlanner##main")
    {
        this.plugin = plugin;
        SizeConstraints = new WindowSizeConstraints { MinimumSize = new Vector2(480, 380), MaximumSize = new Vector2(4000, 4000) };
        Size = new Vector2(720, 620);
        SizeCondition = ImGuiCond.FirstUseEver;
    }

    public override void Draw() => plugin.Ui.DrawFull();
}
