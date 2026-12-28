using System;
using System.Collections.Generic;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface;
using Dalamud.Interface.ManagedFontAtlas;

namespace PocketPhone.Phone;

/// <summary>Drawing helpers shared by the phone frame and apps.</summary>
public static class PhoneUi
{
    public static readonly Vector4 Bezel = new(0.07f, 0.07f, 0.08f, 1f);
    public static readonly Vector4 BezelEdge = new(0.32f, 0.32f, 0.36f, 1f);
    public static readonly Vector4 Screen = new(0.10f, 0.11f, 0.14f, 1f);
    public static readonly Vector4 CardBg = new(1f, 1f, 1f, 0.065f);
    public static readonly Vector4 Separator = new(1f, 1f, 1f, 0.08f);
    public static readonly Vector4 TextDim = new(0.70f, 0.72f, 0.78f, 1f);
    public static readonly Vector4 Danger = new(0.90f, 0.28f, 0.30f, 1f);

    /// <summary>Current phone scale (Settings → Phone size). Set by the phone window every frame.</summary>
    public static float Scale { get; internal set; } = 1f;
    /// <summary>Accent colour of the app being drawn (or a neutral blue on the home screen).</summary>
    public static Vector4 Accent { get; internal set; } = new(0.35f, 0.55f, 1f, 1f);
    /// <summary>True when Settings → Reduce motion is on. Apps should skip decorative animation.</summary>
    public static bool ReduceMotion { get; internal set; }

    /// <summary>Fonts built for the phone. Set by the plugin.</summary>
    internal static PhoneFonts? Fonts { get; set; }
    private const float BigFontThreshold = 21f;

    /// <summary>Pushes the large font when a size is big enough to need it (dispose to pop).</summary>
    private static IDisposable? BigFor(float size) =>
        size >= BigFontThreshold && Fonts?.Large is { Available: true } f ? f.Push() : null;

    /// <summary>Pushes the phone-scaled icon font, or the normal one while it is being built.</summary>
    private static IDisposable PushIcons() =>
        Fonts?.ReadyIcons is { } f ? f.Push() : Plugin.PluginInterface.UiBuilder.IconFontHandle.Push();

    /// <summary>Clock-style text in a light weight (Segoe UI Light), centred on a point.</summary>
    public static void ClockText(ImDrawListPtr dl, string text, Vector2 center, float size, uint col)
    {
        using var thin = Fonts?.Thin is { Available: true } f ? f.Push() : BigFor(size);
        var sz = ImGui.CalcTextSize(text) * (size / ImGui.GetFontSize());
        dl.AddText(ImGui.GetFont(), size, center - sz / 2, col, text);
    }

    public static uint U32(Vector4 c) => ImGui.GetColorU32(c);
    public static Vector4 WithAlpha(Vector4 c, float a) => new(c.X, c.Y, c.Z, a);
    public static float EaseOutCubic(float t) => 1 - MathF.Pow(1 - Math.Clamp(t, 0, 1), 3);
    public static float EaseInOutCubic(float t)
    {
        t = Math.Clamp(t, 0, 1);
        return t < 0.5f ? 4 * t * t * t : 1 - MathF.Pow(-2 * t + 2, 3) / 2;
    }

    /// <summary>Draws a FontAwesome glyph centred on a point, at any pixel size.</summary>
    public static void IconCentered(ImDrawListPtr dl, FontAwesomeIcon icon, Vector2 center, float size, uint col)
    {
        using (PushIcons())
        {
            var text = icon.ToIconString();
            var sz = ImGui.CalcTextSize(text) * (size / ImGui.GetFontSize());
            dl.AddText(ImGui.GetFont(), size, center - sz / 2, col, text);
        }
    }

    /// <summary>Draws text with the default font at a given pixel size, centred on a point.</summary>
    public static void TextCentered(ImDrawListPtr dl, string text, Vector2 center, float size, uint col)
    {
        using var big = BigFor(size);
        var sz = ImGui.CalcTextSize(text) * (size / ImGui.GetFontSize());
        dl.AddText(ImGui.GetFont(), size, center - sz / 2, col, text);
    }

    /// <summary>Text at a pixel size, top-left anchored.</summary>
    public static void Text(ImDrawListPtr dl, string text, Vector2 pos, float size, uint col)
    {
        using var big = BigFor(size);
        dl.AddText(ImGui.GetFont(), size, pos, col, text);
    }

    /// <summary>Width of text drawn at a pixel size (matches <see cref="Text"/>).</summary>
    public static float TextWidth(string text, float size)
    {
        using var big = BigFor(size);
        return ImGui.CalcTextSize(text).X * (size / ImGui.GetFontSize());
    }

    /// <summary>An icon-only button using the FontAwesome font.</summary>
    public static bool IconButton(FontAwesomeIcon icon, string id, Vector2 size = default)
    {
        using (PushIcons())
            return ImGui.Button($"{icon.ToIconString()}##{id}", size);
    }

    /// <summary>Trims text with "..." so it fits in maxWidth at the current font size.</summary>
    public static string Ellipsize(string text, float maxWidth)
    {
        if (ImGui.CalcTextSize(text).X <= maxWidth) return text;
        var len = text.Length;
        while (len > 0 && ImGui.CalcTextSize(text[..len] + "...").X > maxWidth) len--;
        return text[..len] + "...";
    }

    /// <summary>
    /// One line of text in maxWidth: cut off with "..." normally, and scrolling sideways while <paramref name="scroll"/>
    /// (usually: hovered) so the whole text can be read.
    /// </summary>
    public static void Marquee(ImDrawListPtr dl, Vector2 pos, uint col, string text, float maxWidth, bool scroll)
    {
        var full = ImGui.CalcTextSize(text).X;
        if (full <= maxWidth || !scroll)
        {
            dl.AddText(pos, col, full <= maxWidth ? text : Ellipsize(text, maxWidth));
            return;
        }
        // Pause at the start, glide to the end, pause, jump back.
        var travel = full - maxWidth;
        var speed = 40f * Dalamud.Interface.Utility.ImGuiHelpers.GlobalScale; // pixels per second
        var move = travel / speed;
        const float hold = 1.0f;
        var t = (float)(ImGui.GetTime() % (move + hold * 2));
        var off = t < hold ? 0 : t < hold + move ? (t - hold) * speed : travel;
        var h = ImGui.GetTextLineHeight();
        dl.PushClipRect(pos, pos + new Vector2(maxWidth, h), true);
        dl.AddText(pos - new Vector2(off, 0), col, text);
        dl.PopClipRect();
    }

    /// <summary>Fills a rounded rectangle with a vertical gradient.</summary>
    public static void RoundedGradient(ImDrawListPtr dl, Vector2 min, Vector2 max, Vector4 top, Vector4 bottom, float rounding)
    {
        var h = max.Y - min.Y;
        rounding = Math.Min(rounding, h / 2);
        if (rounding <= 0.5f)
        {
            dl.AddRectFilledMultiColor(min, max, U32(top), U32(top), U32(bottom), U32(bottom));
            return;
        }
        var t1 = rounding / h;
        var c1 = Vector4.Lerp(top, bottom, t1);
        var c2 = Vector4.Lerp(top, bottom, 1 - t1);
        dl.AddRectFilled(min, new Vector2(max.X, min.Y + rounding * 2), U32(Vector4.Lerp(top, c1, 0.5f)), rounding, ImDrawFlags.RoundCornersTop);
        dl.AddRectFilled(new Vector2(min.X, max.Y - rounding * 2), max, U32(Vector4.Lerp(c2, bottom, 0.5f)), rounding, ImDrawFlags.RoundCornersBottom);
        dl.AddRectFilledMultiColor(new Vector2(min.X, min.Y + rounding), new Vector2(max.X, max.Y - rounding), U32(c1), U32(c1), U32(c2), U32(c2));
    }

    /// <summary>
    /// Vertical gradient in a rounded rectangle with no seams (one triangle fan with vertex colours).
    /// The edge has no anti-aliasing, so use it where a frame covers the edge (the phone screen).
    /// </summary>
    public static void RoundedGradientSeamless(ImDrawListPtr dl, Vector2 min, Vector2 max, Vector4 top, Vector4 bottom, float rounding)
    {
        const int arc = 12;
        var h = max.Y - min.Y;
        rounding = Math.Clamp(rounding, 0, Math.Min(h, max.X - min.X) / 2);
        Span<Vector2> corners = [
            new(max.X - rounding, min.Y + rounding), new(max.X - rounding, max.Y - rounding),
            new(min.X + rounding, max.Y - rounding), new(min.X + rounding, min.Y + rounding)];
        var n = 4 * (arc + 1);
        var uv = ImGui.GetFontTexUvWhitePixel();
        dl.PrimReserve(n * 3, n + 1);
        var baseIdx = (uint)dl.VtxBuffer.Size - (uint)(n + 1);
        uint Col(float y) => U32(Vector4.Lerp(top, bottom, Math.Clamp((y - min.Y) / h, 0, 1)));
        var center = (min + max) / 2;
        dl.PrimWriteVtx(center, uv, Col(center.Y));
        for (var c = 0; c < 4; c++)
        {
            var start = -MathF.PI / 2 + c * MathF.PI / 2;
            for (var i = 0; i <= arc; i++)
            {
                var a = start + i * (MathF.PI / 2) / arc;
                var pt = corners[c] + new Vector2(MathF.Cos(a), MathF.Sin(a)) * rounding;
                dl.PrimWriteVtx(pt, uv, Col(pt.Y));
            }
        }
        for (var i = 0; i < n; i++)
        {
            dl.PrimWriteIdx((ushort)baseIdx);
            dl.PrimWriteIdx((ushort)(baseIdx + 1 + i));
            dl.PrimWriteIdx((ushort)(baseIdx + 1 + (i + 1) % n));
        }
    }

    /// <summary>A soft glow: a radial gradient (vertex colours), so there are no visible rings.</summary>
    public static void Glow(ImDrawListPtr dl, Vector2 center, float radius, Vector4 color, float alpha)
    {
        // Rings from the centre outwards: (radius fraction, alpha fraction). Smooth-ish falloff curve.
        ReadOnlySpan<(float R, float A)> rings = [(0f, 1f), (0.25f, 0.78f), (0.5f, 0.42f), (0.75f, 0.14f), (1f, 0f)];
        const int seg = 48;
        var uv = ImGui.GetFontTexUvWhitePixel();
        var ringCount = rings.Length - 1; // ring 0 is the centre point
        var vtxCount = 1 + ringCount * seg;
        var idxCount = seg * 3 + (ringCount - 1) * seg * 6;
        dl.PrimReserve(idxCount, vtxCount);
        var baseIdx = (uint)dl.VtxBuffer.Size - (uint)vtxCount;
        dl.PrimWriteVtx(center, uv, U32(WithAlpha(color, alpha)));
        for (var r = 1; r <= ringCount; r++)
        {
            var col = U32(WithAlpha(color, alpha * rings[r].A));
            var rad = radius * rings[r].R;
            for (var i = 0; i < seg; i++)
            {
                var ang = i * MathF.Tau / seg;
                dl.PrimWriteVtx(center + new Vector2(MathF.Cos(ang), MathF.Sin(ang)) * rad, uv, col);
            }
        }
        // Centre fan.
        for (var i = 0; i < seg; i++)
        {
            dl.PrimWriteIdx((ushort)baseIdx);
            dl.PrimWriteIdx((ushort)(baseIdx + 1 + i));
            dl.PrimWriteIdx((ushort)(baseIdx + 1 + (i + 1) % seg));
        }
        // Ring quads.
        for (var r = 1; r < ringCount; r++)
        {
            var inner = baseIdx + 1 + (uint)((r - 1) * seg);
            var outer = inner + seg;
            for (var i = 0; i < seg; i++)
            {
                var j = (uint)((i + 1) % seg);
                dl.PrimWriteIdx((ushort)(inner + i));
                dl.PrimWriteIdx((ushort)(outer + i));
                dl.PrimWriteIdx((ushort)(outer + j));
                dl.PrimWriteIdx((ushort)(inner + i));
                dl.PrimWriteIdx((ushort)(outer + j));
                dl.PrimWriteIdx((ushort)(inner + j));
            }
        }
    }

    /// <summary>A rounded app-tile square with the app's icon, as on the home screen.</summary>
    public static void AppTile(ImDrawListPtr dl, Vector2 min, float size, Vector4 accent, FontAwesomeIcon icon, float alpha = 1f, bool hovered = false, bool held = false)
    {
        var max = min + new Vector2(size);
        var top = Vector4.Lerp(accent, Vector4.One, hovered ? 0.32f : 0.18f);
        var bottom = held ? Vector4.Lerp(accent, new Vector4(0, 0, 0, 1), 0.25f) : accent;
        RoundedGradient(dl, min, max, WithAlpha(top, alpha), WithAlpha(bottom, alpha), size * 0.24f);
        IconCentered(dl, icon, (min + max) / 2, size * 0.46f, U32(WithAlpha(Vector4.One, alpha)));
    }

    // ---- iOS-style toggle switch -------------------------------------------------------------

    private static readonly Dictionary<uint, float> ToggleAnim = new();

    /// <summary>A pill switch. Returns true when flipped.</summary>
    public static bool ToggleSwitch(string id, ref bool value, Vector4? accent = null)
    {
        var s = Scale;
        var h = ImGui.GetFrameHeight() * 0.95f;
        var w = h * 1.75f;
        var pos = ImGui.GetCursorScreenPos();
        var changed = ImGui.InvisibleButton(id, new Vector2(w, h));
        if (changed) value = !value;
        var hovered = ImGui.IsItemHovered();

        var key = ImGui.GetID(id);
        ToggleAnim.TryGetValue(key, out var a);
        var target = value ? 1f : 0f;
        a = ReduceMotion ? target : a + Math.Clamp(target - a, -ImGui.GetIO().DeltaTime * 8f, ImGui.GetIO().DeltaTime * 8f);
        ToggleAnim[key] = a;

        var dl = ImGui.GetWindowDrawList();
        var on = accent ?? Accent;
        var off = new Vector4(1, 1, 1, hovered ? 0.22f : 0.16f);
        dl.AddRectFilled(pos, pos + new Vector2(w, h), U32(Vector4.Lerp(off, on, EaseInOutCubic(a))), h / 2);
        var r = h / 2 - 2.5f * s;
        var kx = pos.X + h / 2 + (w - h) * EaseInOutCubic(a);
        dl.AddCircleFilled(new Vector2(kx, pos.Y + h / 2 + 1 * s), r, U32(new Vector4(0, 0, 0, 0.25f)), 24);
        dl.AddCircleFilled(new Vector2(kx, pos.Y + h / 2), r, U32(Vector4.One), 24);
        return changed;
    }
}

/// <summary>
/// A rounded "card" of settings-style rows: label on the left, control on the right, separators between.
/// <code>
/// using (var card = new Card("Display"))
/// {
///     card.Toggle("24-hour clock", ref value);
///     if (card.Link("About")) ...
/// }
/// </code>
/// </summary>
public sealed class Card : IDisposable
{
    private readonly ImDrawListPtr dl;
    private readonly Vector2 start;
    private readonly float width;
    private readonly float s;
    private readonly Vector4 accent;
    private float y;
    private int rows;

    public float Width => width;
    public float InnerLeft => start.X + Pad;
    public float InnerRight => start.X + width - Pad;
    private float Pad => 14f * s;
    private float RowH => ImGui.GetFrameHeight() + 14f * s;

    public Card(string? title = null, Vector4? accent = null)
    {
        s = PhoneUi.Scale;
        this.accent = accent ?? PhoneUi.Accent;
        if (!string.IsNullOrEmpty(title))
        {
            ImGui.SetCursorPosX(ImGui.GetCursorPosX() + 12 * s);
            ImGui.TextColored(PhoneUi.TextDim, title.ToUpperInvariant());
        }
        start = ImGui.GetCursorScreenPos();
        width = ImGui.GetContentRegionAvail().X;
        y = start.Y;
        dl = ImGui.GetWindowDrawList();
        dl.ChannelsSplit(2);
        dl.ChannelsSetCurrent(1);
    }

    private (Vector2 Min, Vector2 Max) BeginRow(float? height = null)
    {
        var h = height ?? RowH;
        if (rows > 0)
            dl.AddLine(new Vector2(start.X + Pad, y), new Vector2(start.X + width, y), PhoneUi.U32(PhoneUi.Separator), 1f);
        rows++;
        return (new Vector2(start.X, y), new Vector2(start.X + width, y + h));
    }

    private void EndRow(Vector2 max)
    {
        y = max.Y;
        ImGui.SetCursorScreenPos(new Vector2(start.X, y));
    }

    private void Label(string label, Vector2 min, Vector2 max, Vector4? color = null, float maxWidth = float.MaxValue)
    {
        var text = PhoneUi.Ellipsize(label, maxWidth);
        var ty = min.Y + (max.Y - min.Y - ImGui.GetTextLineHeight()) / 2;
        dl.AddText(new Vector2(start.X + Pad, ty), PhoneUi.U32(color ?? Vector4.One), text);
    }

    private static string Visible(string label)
    {
        var i = label.IndexOf("##", StringComparison.Ordinal);
        return i < 0 ? label : label[..i];
    }

    private void PlaceRight(Vector2 min, Vector2 max, float controlWidth, float controlHeight) =>
        ImGui.SetCursorScreenPos(new Vector2(InnerRight - controlWidth, min.Y + (max.Y - min.Y - controlHeight) / 2));

    /// <summary>Label + toggle switch.</summary>
    public bool Toggle(string label, ref bool value)
    {
        var (min, max) = BeginRow();
        var h = ImGui.GetFrameHeight() * 0.95f;
        Label(Visible(label), min, max, null, width - Pad * 3 - h * 1.75f);
        PlaceRight(min, max, h * 1.75f, h);
        var changed = PhoneUi.ToggleSwitch("##t" + label, ref value, accent);
        EndRow(max);
        return changed;
    }

    /// <summary>Label + slider that never overlaps the label.</summary>
    public bool Slider(string label, ref float value, float min, float max, string format = "%.2f")
    {
        var (rmin, rmax) = BeginRow();
        var vis = Visible(label);
        var labelW = ImGui.CalcTextSize(vis).X + 18 * s;
        var w = Math.Max(60 * s, width - Pad * 2 - labelW);
        Label(vis, rmin, rmax, null, width - Pad * 2 - w - 8 * s);
        PlaceRight(rmin, rmax, w, ImGui.GetFrameHeight());
        ImGui.SetNextItemWidth(w);
        // A slim, see-through grab so the value text stays readable.
        using var grab = Dalamud.Interface.Utility.Raii.ImRaii.PushStyle(ImGuiStyleVar.GrabMinSize, 6 * s);
        using var grabCol = Dalamud.Interface.Utility.Raii.ImRaii.PushColor(ImGuiCol.SliderGrab, PhoneUi.WithAlpha(PhoneUi.Accent, 0.6f))
            .Push(ImGuiCol.SliderGrabActive, PhoneUi.WithAlpha(PhoneUi.Accent, 0.85f));
        var changed = ImGui.SliderFloat("##s" + label, ref value, min, max, format);
        EndRow(rmax);
        return changed;
    }

    private static string? stepperEditing;
    private static int stepperValue;
    private static bool stepperFocus;

    /// <summary>Label + [-] value [+] stepper. The value can be clicked to type a number.</summary>
    public bool Stepper(string label, ref int value, int min, int max, int step = 1, Func<int, string>? format = null)
    {
        var (rmin, rmax) = BeginRow();
        var b = ImGui.GetFrameHeight();
        var valW = 64 * s;
        Label(Visible(label), rmin, rmax, null, width - Pad * 3 - b * 2 - valW);
        var total = b * 2 + valW;
        PlaceRight(rmin, rmax, total, b);
        var changed = false;
        var p = ImGui.GetCursorScreenPos();
        using (Dalamud.Interface.Utility.Raii.ImRaii.Disabled(value <= min))
            if (PhoneUi.IconButton(FontAwesomeIcon.Minus, "m" + label, new Vector2(b))) { value = Math.Max(min, value - step); changed = true; }
        // The number itself: click it to type a value.
        ImGui.SetCursorScreenPos(new Vector2(p.X + b, p.Y));
        var id = "##sv" + label;
        if (stepperEditing == id)
        {
            ImGui.SetNextItemWidth(valW);
            if (stepperFocus) { ImGui.SetKeyboardFocusHere(); stepperFocus = false; }
            ImGui.InputInt(id, ref stepperValue, 0, 0, default, ImGuiInputTextFlags.AutoSelectAll);
            if (ImGui.IsItemDeactivated())
            {
                stepperEditing = null;
                var v = Math.Clamp(stepperValue, min, max);
                if (v != value) { value = v; changed = true; }
            }
        }
        else
        {
            var text = format?.Invoke(value) ?? value.ToString();
            var tw = ImGui.CalcTextSize(text).X;
            if (ImGui.InvisibleButton(id, new Vector2(valW, b))) { stepperEditing = id; stepperValue = value; stepperFocus = true; }
            if (ImGui.IsItemHovered())
            {
                ImGui.SetTooltip("Click to type a number");
                dl.AddRectFilled(new Vector2(p.X + b, p.Y), new Vector2(p.X + b + valW, p.Y + b), PhoneUi.U32(new Vector4(1, 1, 1, 0.08f)), 6 * s);
            }
            dl.AddText(new Vector2(p.X + b + (valW - tw) / 2, p.Y + (b - ImGui.GetTextLineHeight()) / 2), PhoneUi.U32(Vector4.One), text);
        }
        ImGui.SetCursorScreenPos(new Vector2(p.X + b + valW, p.Y));
        using (Dalamud.Interface.Utility.Raii.ImRaii.Disabled(value >= max))
            if (PhoneUi.IconButton(FontAwesomeIcon.Plus, "p" + label, new Vector2(b))) { value = Math.Min(max, value + step); changed = true; }
        EndRow(rmax);
        return changed;
    }

    /// <summary>Label + a small button on the right. Returns true when the button is pressed.</summary>
    public bool Button(string label, string buttonText, Vector4? color = null)
    {
        var (min, max) = BeginRow();
        var bw = ImGui.CalcTextSize(Visible(buttonText)).X + ImGui.GetStyle().FramePadding.X * 2 + 8 * s;
        Label(Visible(label), min, max, null, width - Pad * 3 - bw);
        PlaceRight(min, max, bw, ImGui.GetFrameHeight());
        using var c = Dalamud.Interface.Utility.Raii.ImRaii.PushColor(ImGuiCol.Button, color ?? PhoneUi.WithAlpha(accent, 0.55f), true);
        var pressed = ImGui.Button($"{buttonText}##b{label}", new Vector2(bw, 0));
        EndRow(max);
        return pressed;
    }

    /// <summary>A whole-row button: label (and optional value) with a chevron. Returns true when clicked.</summary>
    public bool Link(string label, string? value = null, Vector4? labelColor = null, FontAwesomeIcon? icon = null)
    {
        var (min, max) = BeginRow();
        ImGui.SetCursorScreenPos(min);
        var clicked = ImGui.InvisibleButton("##l" + label, max - min);
        if (ImGui.IsItemHovered())
            dl.AddRectFilled(min, max, PhoneUi.U32(new Vector4(1, 1, 1, 0.05f)), rows == 1 ? 12 * s : 0);
        var x = start.X + Pad;
        if (icon is { } ic)
        {
            var sz = ImGui.GetFrameHeight();
            PhoneUi.AppTile(dl, new Vector2(x, min.Y + (max.Y - min.Y - sz) / 2), sz, accent, ic);
            x += sz + 10 * s;
        }
        var vis = Visible(label);
        var ty = min.Y + (max.Y - min.Y - ImGui.GetTextLineHeight()) / 2;
        var chevW = 14 * s;
        var valText = value ?? string.Empty;
        var valW = valText.Length > 0 ? Math.Min(ImGui.CalcTextSize(valText).X, width * 0.45f) : 0;
        dl.AddText(new Vector2(x, ty), PhoneUi.U32(labelColor ?? Vector4.One), PhoneUi.Ellipsize(vis, InnerRight - x - valW - chevW - 12 * s));
        if (valW > 0)
            dl.AddText(new Vector2(InnerRight - chevW - valW, ty), PhoneUi.U32(PhoneUi.TextDim), PhoneUi.Ellipsize(valText, valW));
        PhoneUi.IconCentered(dl, FontAwesomeIcon.ChevronRight, new Vector2(InnerRight - 4 * s, (min.Y + max.Y) / 2), ImGui.GetFontSize() * 0.75f, PhoneUi.U32(PhoneUi.TextDim));
        EndRow(max);
        return clicked;
    }

    /// <summary>Label + read-only value on the right.</summary>
    public void Value(string label, string value, Vector4? valueColor = null)
    {
        var (min, max) = BeginRow();
        var vw = Math.Min(ImGui.CalcTextSize(value).X, width * 0.6f);
        Label(Visible(label), min, max, null, width - Pad * 3 - vw);
        var ty = min.Y + (max.Y - min.Y - ImGui.GetTextLineHeight()) / 2;
        dl.AddText(new Vector2(InnerRight - vw, ty), PhoneUi.U32(valueColor ?? PhoneUi.TextDim), PhoneUi.Ellipsize(value, vw + 1));
        EndRow(max);
    }

    /// <summary>A segmented control (one choice of a few) under a label.</summary>
    public bool Segmented(string label, string[] options, ref int index)
    {
        var vis = Visible(label);
        var segH = ImGui.GetFrameHeight();
        var hasLabel = vis.Length > 0;
        var h = (hasLabel ? ImGui.GetTextLineHeightWithSpacing() + 4 * s : 0) + segH + 18 * s;
        var (min, max) = BeginRow(h);
        var top = min.Y + 9 * s;
        if (hasLabel)
        {
            dl.AddText(new Vector2(start.X + Pad, top), PhoneUi.U32(Vector4.One), vis);
            top += ImGui.GetTextLineHeightWithSpacing() + 4 * s;
        }
        var w = width - Pad * 2;
        var segW = w / options.Length;
        var p0 = new Vector2(start.X + Pad, top);
        dl.AddRectFilled(p0, p0 + new Vector2(w, segH), PhoneUi.U32(new Vector4(0, 0, 0, 0.25f)), 8 * s);
        var changed = false;
        for (var i = 0; i < options.Length; i++)
        {
            var a = p0 + new Vector2(segW * i, 0);
            ImGui.SetCursorScreenPos(a);
            if (ImGui.InvisibleButton($"##seg{label}{i}", new Vector2(segW, segH)) && index != i) { index = i; changed = true; }
            var hov = ImGui.IsItemHovered();
            if (i == index)
                dl.AddRectFilled(a + new Vector2(2 * s), a + new Vector2(segW, segH) - new Vector2(2 * s), PhoneUi.U32(PhoneUi.WithAlpha(accent, 0.75f)), 7 * s);
            else if (hov)
                dl.AddRectFilled(a + new Vector2(2 * s), a + new Vector2(segW, segH) - new Vector2(2 * s), PhoneUi.U32(new Vector4(1, 1, 1, 0.08f)), 7 * s);
            PhoneUi.TextCentered(dl, PhoneUi.Ellipsize(options[i], segW - 6 * s), a + new Vector2(segW, segH) / 2, ImGui.GetFontSize(), PhoneUi.U32(Vector4.One));
        }
        EndRow(max);
        return changed;
    }

    /// <summary>Label + row of colour swatches.</summary>
    public bool Swatches(string label, IReadOnlyList<(Vector4 Top, Vector4 Bottom)> swatches, ref int index)
    {
        var (min, max) = BeginRow();
        var d = ImGui.GetFrameHeight() * 0.85f;
        var gap = 8 * s;
        var total = swatches.Count * d + (swatches.Count - 1) * gap;
        Label(Visible(label), min, max, null, width - Pad * 3 - total);
        var x = InnerRight - total;
        var cy = (min.Y + max.Y) / 2;
        var changed = false;
        for (var i = 0; i < swatches.Count; i++)
        {
            var c = new Vector2(x + d / 2, cy);
            ImGui.SetCursorScreenPos(c - new Vector2(d / 2));
            if (ImGui.InvisibleButton($"##sw{label}{i}", new Vector2(d)) && index != i) { index = i; changed = true; }
            PhoneUi.RoundedGradientSeamless(dl, c - new Vector2(d / 2), c + new Vector2(d / 2), swatches[i].Top, swatches[i].Bottom, d / 2);
            if (i == index) dl.AddCircle(c, d / 2 + 3 * s, PhoneUi.U32(Vector4.One), 32, 2 * s);
            else if (ImGui.IsItemHovered()) dl.AddCircle(c, d / 2 + 2 * s, PhoneUi.U32(new Vector4(1, 1, 1, 0.4f)), 32, 1.5f * s);
            x += d + gap;
        }
        EndRow(max);
        return changed;
    }

    /// <summary>
    /// A free-form row. The callback gets the row's top-left corner and inner width, with the ImGui cursor
    /// placed inside the padding; it returns the height it used.
    /// </summary>
    public void Custom(Func<Vector2, float, float> draw)
    {
        var (min, _) = BeginRow(0);
        var inner = new Vector2(start.X + Pad, min.Y + 10 * s);
        ImGui.SetCursorScreenPos(inner);
        var used = draw(inner, width - Pad * 2);
        EndRow(new Vector2(start.X + width, inner.Y + used + 10 * s));
    }

    public void Dispose()
    {
        dl.ChannelsSetCurrent(0);
        dl.AddRectFilled(start, new Vector2(start.X + width, y), PhoneUi.U32(PhoneUi.CardBg), 12 * s);
        dl.ChannelsMerge();
        ImGui.SetCursorScreenPos(new Vector2(start.X, y));
        ImGui.Dummy(new Vector2(width, 12 * s));
    }
}
