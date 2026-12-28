using System;
using System.Collections.Generic;
using System.Numerics;
using Dalamud.Bindings.ImGui;

namespace PocketPhone.Phone;

/// <summary>Home screen wallpapers, drawn in code: a gradient plus drifting soft glows.</summary>
public static class Wallpapers
{
    public sealed record Preset(string Name, Vector4 Top, Vector4 Bottom, Vector4[] Glows);

    private static Vector4 C(int r, int g, int b) => new(r / 255f, g / 255f, b / 255f, 1f);

    public static readonly IReadOnlyList<Preset> All = new[]
    {
        new Preset("Dusk", C(58, 36, 102), C(14, 16, 38), new[] { C(255, 120, 170), C(120, 110, 255), C(255, 190, 110) }),
        new Preset("Lagoon", C(14, 92, 120), C(8, 22, 40), new[] { C(80, 230, 220), C(70, 140, 255), C(180, 255, 200) }),
        new Preset("Grove", C(30, 86, 56), C(10, 26, 20), new[] { C(160, 240, 120), C(60, 200, 160), C(250, 230, 130) }),
        new Preset("Ember", C(120, 36, 28), C(28, 10, 14), new[] { C(255, 150, 60), C(255, 80, 90), C(255, 215, 120) }),
        new Preset("Graphite", C(52, 56, 66), C(14, 15, 18), new[] { C(150, 170, 200), C(110, 120, 140), C(200, 200, 215) }),
    };

    public static Preset Get(int index) => All[Math.Clamp(index, 0, All.Count - 1)];

    // Glow layout: x, y (0-1 of screen), radius (fraction of width), drift phase.
    private static readonly (float X, float Y, float R, float Phase)[] Layout =
    {
        (0.20f, 0.30f, 0.85f, 0.0f),
        (0.85f, 0.58f, 0.75f, 2.1f),
        (0.35f, 0.88f, 0.70f, 4.2f),
    };

    public static void Draw(ImDrawListPtr dl, Vector2 min, Vector2 max, float rounding, int index, bool animate)
    {
        var wp = Get(index);
        PhoneUi.RoundedGradientSeamless(dl, min, max, wp.Top, wp.Bottom, rounding);

        var size = max - min;
        var t = animate ? (float)ImGui.GetTime() : 0f;
        // Glows are clipped to the screen box; the phone frame drawn afterwards hides the rounded corners.
        dl.PushClipRect(min, max, true);
        for (var i = 0; i < Layout.Length; i++)
        {
            var (x, y, r, ph) = Layout[i];
            var drift = new Vector2(MathF.Sin(t * 0.13f + ph) * 0.06f, MathF.Cos(t * 0.11f + ph) * 0.04f);
            var c = min + size * (new Vector2(x, y) + drift);
            PhoneUi.Glow(dl, c, size.X * r * 1.0f, wp.Glows[i % wp.Glows.Length], 0.9f);
        }
        dl.PopClipRect();
    }
}
