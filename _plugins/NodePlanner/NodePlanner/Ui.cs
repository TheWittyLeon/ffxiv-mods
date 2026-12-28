using System;
using System.Collections.Generic;
using System.Numerics;
using Dalamud.Bindings.ImGui;

namespace NodePlanner;

/// <summary>Drawing bits shared by the main window and the phone app.</summary>
public static class Ui
{
    public static readonly Vector4 Dim = new(0.70f, 0.72f, 0.78f, 1f);
    public static readonly Vector4 Green = new(0.45f, 0.85f, 0.45f, 1f);
    public static readonly Vector4 Amber = new(0.96f, 0.65f, 0.14f, 1f);

    /// <summary>A small coloured square in the item's colour, on the current line.</summary>
    public static void Dot(uint color, float scale)
    {
        var size = ImGui.GetTextLineHeight();
        var p = ImGui.GetCursorScreenPos();
        var r = 4f * scale;
        ImGui.GetWindowDrawList().AddRectFilled(new Vector2(p.X + 1, p.Y + size / 2 - r), new Vector2(p.X + 1 + 2 * r, p.Y + size / 2 + r), color, 2f * scale);
        ImGui.Dummy(new Vector2(2 * r + 2, size));
        ImGui.SameLine();
    }

    /// <summary>
    /// A 24-hour Eorzea strip: one row per item with its windows as coloured bars, hour marks and a "now" line.
    /// <paramref name="labelWidth"/> 0 draws no names (phone).
    /// </summary>
    public static void Timeline(IReadOnlyList<Tracked> items, float labelWidth, float rowHeight, float scale)
    {
        var dl = ImGui.GetWindowDrawList();
        var origin = ImGui.GetCursorScreenPos();
        var w = ImGui.GetContentRegionAvail().X;
        var header = ImGui.GetTextLineHeight() + 2 * scale;
        var rows = Math.Max(1, items.Count);
        var x0 = origin.X + labelWidth;
        var x1 = origin.X + w - 2 * scale;
        var top = origin.Y + header;
        var bottom = top + rows * rowHeight;
        if (x1 - x0 < 40) { ImGui.Dummy(new Vector2(w, header)); return; }
        float X(double m) => x0 + (float)(m / 1440.0 * (x1 - x0));

        dl.AddRectFilled(new Vector2(x0, top), new Vector2(x1, bottom), 0x28FFFFFF, 3 * scale);
        var step = x1 - x0 > 300 * scale ? 3 : 6;
        for (var hr = 0; hr <= 24; hr += step)
        {
            var x = X(hr * 60);
            dl.AddLine(new Vector2(x, top), new Vector2(x, bottom), 0x30FFFFFF, 1f);
            if (hr < 24) dl.AddText(new Vector2(x + 2 * scale, origin.Y), 0xFFB0B0B0, $"{hr:00}");
        }

        var mouse = ImGui.GetMousePos();
        for (var i = 0; i < items.Count; i++)
        {
            var t = items[i];
            var y = top + i * rowHeight;
            if (labelWidth > 0)
            {
                dl.PushClipRect(new Vector2(origin.X, y), new Vector2(x0 - 4 * scale, y + rowHeight), true);
                dl.AddText(new Vector2(origin.X, y + (rowHeight - ImGui.GetTextLineHeight()) / 2), t.Up ? 0xFF70DA70 : 0xFFFFFFFF, t.Name);
                dl.PopClipRect();
            }
            var pad = Math.Min(2 * scale, rowHeight * 0.2f);
            foreach (var (st, len) in t.Windows)
            {
                Bar(st, Math.Min(st + len, 1440));
                if (st + len > 1440) Bar(0, st + len - 1440);
            }
            void Bar(double a, double b) =>
                dl.AddRectFilled(new Vector2(X(a), y + pad), new Vector2(Math.Max(X(b), X(a) + 2), y + rowHeight - pad), t.Color, 2 * scale);

            if (mouse.X >= origin.X && mouse.X <= x1 && mouse.Y >= y && mouse.Y < y + rowHeight && ImGui.IsWindowHovered())
                ImGui.SetTooltip($"{t.Name} ({t.Zone})\n{t.Status}\n{string.Join("\n", t.Views.ConvertAll(v => v.Text))}");
        }

        var now = EorzeaClock.Minute;
        var nx = X(now);
        dl.AddLine(new Vector2(nx, top - 2 * scale), new Vector2(nx, bottom + 2 * scale), 0xFF4040FF, 2 * scale);
        ImGui.Dummy(new Vector2(w, header + rows * rowHeight + 4 * scale));
    }

    /// <summary>The "Next up" list.</summary>
    public static void NextUp(IReadOnlyList<Tracked> items, float scale, bool compact)
    {
        foreach (var t in items)
        {
            Dot(t.Color, scale);
            ImGui.TextUnformatted(t.Name);
            ImGui.SameLine();
            ImGui.TextColored(t.Up ? Green : Amber, t.Status);
            if (!compact)
            {
                ImGui.SameLine();
                ImGui.TextColored(Dim, $"  {t.Zone}{(t.FromFarm ? "  · Farm list" : "")}{(t.FromPin ? "  · pinned" : "")}");
                ImGui.Indent(14 * scale);
                foreach (var v in t.Views) ImGui.TextColored(v.UpNow ? Green : Dim, v.Text);
                ImGui.Unindent(14 * scale);
                ImGui.Spacing();
            }
            else
            {
                ImGui.Indent(14 * scale);
                ImGui.TextColored(Dim, t.Zone);
                ImGui.Unindent(14 * scale);
            }
        }
    }
}
