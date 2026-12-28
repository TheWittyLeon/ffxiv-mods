using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface.Utility;
using Dalamud.Interface.Windowing;

namespace ModTestBench;

public sealed class MainWindow : Window
{
    private readonly Plugin plugin;

    public MainWindow(Plugin plugin) : base("Mod Test Bench##modtestbench")
    {
        this.plugin = plugin;
        SizeConstraints = new WindowSizeConstraints { MinimumSize = new Vector2(320, 360), MaximumSize = new Vector2(2000, 3000) };
        Size = new Vector2(420, 640);
        SizeCondition = ImGuiCond.FirstUseEver;
    }

    public override void OnOpen()
    {
        plugin.Bench.RequestModList();
    }

    public override void OnClose()
    {
        if (plugin.Config.UndoWhenClosed && (plugin.Bench.Active || plugin.Bench.Hidden.Count > 0))
            plugin.Bench.RequestPutBack("Put back because the window was closed.");
    }

    public override void Draw()
    {
        plugin.Bench.RequestModListOnce();
        plugin.Ui.Draw(ImGuiHelpers.GlobalScale, small: false, "win");
    }
}
