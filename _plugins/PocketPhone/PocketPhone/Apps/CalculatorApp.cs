using System;
using System.Globalization;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface;
using Dalamud.Interface.Utility.Raii;
using PocketPhone.Phone;

namespace PocketPhone.Apps;

/// <summary>A pocket calculator. Number keys and + - * / Enter Backspace work while the phone is focused.</summary>
public sealed class CalculatorApp : PhoneApp
{
    public CalculatorApp(Plugin plugin) : base(plugin) { }

    public override string Id => "calc";
    public override string Name => "Calculator";
    public override FontAwesomeIcon Icon => FontAwesomeIcon.Calculator;
    public override Vector4 Accent => new(0.98f, 0.62f, 0.15f, 1f);

    private string display = "0";
    private double? stored;
    private char? op;
    private bool fresh = true; // next digit starts a new number
    private string history = string.Empty;

    private static readonly string[,] Keys =
    {
        { "C", "±", "%", "÷" },
        { "7", "8", "9", "×" },
        { "4", "5", "6", "-" },
        { "1", "2", "3", "+" },
        { "0", ".", "⌫", "=" },
    };

    private double Value => double.TryParse(display, NumberStyles.Float, CultureInfo.InvariantCulture, out var v) ? v : 0;

    private static string Format(double v)
    {
        if (double.IsNaN(v) || double.IsInfinity(v)) return "Error";
        var r = Math.Round(v, 10);
        var text = r.ToString("0.##########", CultureInfo.InvariantCulture);
        return text.Length > 14 ? r.ToString("G8", CultureInfo.InvariantCulture) : text;
    }

    private void Press(string key)
    {
        switch (key)
        {
            case "C":
                display = "0"; stored = null; op = null; fresh = true; history = string.Empty;
                break;
            case "±":
                if (display != "0") display = display.StartsWith('-') ? display[1..] : "-" + display;
                break;
            case "%":
                display = Format(stored is { } b && op is '+' or '-' ? b * Value / 100 : Value / 100);
                fresh = true;
                break;
            case "⌫":
                if (fresh) break;
                display = display.Length > 1 && !(display.Length == 2 && display[0] == '-') ? display[..^1] : "0";
                break;
            case ".":
                if (fresh) { display = "0."; fresh = false; }
                else if (!display.Contains('.')) display += ".";
                break;
            case "=":
                if (stored is { } a && op is { } o)
                {
                    var bv = Value;
                    var result = Apply(a, o, bv);
                    history = $"{Format(a)} {o} {Format(bv)} =";
                    display = Format(result);
                    stored = null;
                    op = null;
                    fresh = true;
                }
                break;
            case "+" or "-" or "×" or "÷":
                if (stored is { } a2 && op is { } o2 && !fresh)
                    display = Format(Apply(a2, o2, Value));
                stored = Value;
                op = key[0];
                history = $"{display} {key}";
                fresh = true;
                break;
            default: // digit
                if (display == "Error") display = "0";
                if (fresh || display == "0") { display = key; fresh = false; }
                else if (display.Length < 15) display += key;
                break;
        }
    }

    private static double Apply(double a, char op, double b) => op switch
    {
        '+' => a + b,
        '-' => a - b,
        '×' => a * b,
        '÷' => b == 0 ? double.NaN : a / b,
        _ => b,
    };

    private void HandleKeyboard()
    {
        if (!ImGui.IsWindowFocused(ImGuiFocusedFlags.RootAndChildWindows) || ImGui.IsAnyItemActive()) return;
        for (var i = 0; i <= 9; i++)
            if (ImGui.IsKeyPressed(ImGuiKey.Key0 + i, false) || ImGui.IsKeyPressed(ImGuiKey.Keypad0 + i, false))
                Press(i.ToString());
        if (ImGui.IsKeyPressed(ImGuiKey.KeypadAdd, false)) Press("+");
        if (ImGui.IsKeyPressed(ImGuiKey.KeypadSubtract, false) || ImGui.IsKeyPressed(ImGuiKey.Minus, false)) Press("-");
        if (ImGui.IsKeyPressed(ImGuiKey.KeypadMultiply, false)) Press("×");
        if (ImGui.IsKeyPressed(ImGuiKey.KeypadDivide, false) || ImGui.IsKeyPressed(ImGuiKey.Slash, false)) Press("÷");
        if (ImGui.IsKeyPressed(ImGuiKey.Enter, false) || ImGui.IsKeyPressed(ImGuiKey.KeypadEnter, false) || ImGui.IsKeyPressed(ImGuiKey.Equal, false)) Press("=");
        if (ImGui.IsKeyPressed(ImGuiKey.Backspace, false)) Press("⌫");
        if (ImGui.IsKeyPressed(ImGuiKey.Period, false) || ImGui.IsKeyPressed(ImGuiKey.KeypadDecimal, false)) Press(".");
        if (ImGui.IsKeyPressed(ImGuiKey.Delete, false)) Press("C");
    }

    public override void Draw(AppRect rect)
    {
        var s = PhoneUi.Scale;
        HandleKeyboard();
        var dl = ImGui.GetWindowDrawList();

        // Display.
        var origin = ImGui.GetCursorScreenPos();
        var w = ImGui.GetContentRegionAvail().X;
        var gap = 10 * s;
        var keyW = (w - gap * 3) / 4;
        var keysH = keyW * 5 + gap * 4;
        var dispH = Math.Max(90 * s, ImGui.GetContentRegionAvail().Y - keysH - 10 * s);
        var right = origin.X + w - 6 * s;
        if (history.Length > 0)
        {
            var hs = ImGui.GetFontSize();
            var hw = ImGui.CalcTextSize(history).X;
            dl.AddText(new Vector2(right - hw, origin.Y + dispH - 64 * s - hs), PhoneUi.U32(PhoneUi.TextDim), history);
        }
        var size = display.Length > 9 ? 36 * s : 56 * s;
        var tw = PhoneUi.TextWidth(display, size);
        PhoneUi.Text(dl, display, new Vector2(right - tw, origin.Y + dispH - size - 6 * s), size, PhoneUi.U32(Vector4.One));

        // Keys.
        var top = origin.Y + dispH + 10 * s;
        for (var r = 0; r < 5; r++)
        for (var c = 0; c < 4; c++)
        {
            var key = Keys[r, c];
            var min = new Vector2(origin.X + c * (keyW + gap), top + r * (keyW + gap));
            ImGui.SetCursorScreenPos(min);
            if (ImGui.InvisibleButton($"##k{r}{c}", new Vector2(keyW))) Press(key);
            var hov = ImGui.IsItemHovered();
            var held = ImGui.IsItemActive();
            Vector4 col;
            if (c == 3) col = op is { } o && o == key[0] && fresh ? Vector4.One : Accent;
            else if (r == 0) col = new Vector4(0.65f, 0.66f, 0.70f, 1f);
            else col = new Vector4(0.22f, 0.23f, 0.27f, 1f);
            if (hov) col = Vector4.Lerp(col, Vector4.One, 0.15f);
            if (held) col = Vector4.Lerp(col, Vector4.One, 0.35f);
            var center = min + new Vector2(keyW / 2);
            dl.AddCircleFilled(center, keyW / 2, PhoneUi.U32(col), 40);
            var textCol = c == 3 && op is { } o2 && o2 == key[0] && fresh ? Accent : r == 0 && c < 3 ? new Vector4(0.05f, 0.05f, 0.06f, 1f) : Vector4.One;
            if (key == "⌫")
                PhoneUi.IconCentered(dl, FontAwesomeIcon.Backspace, center, keyW * 0.36f, PhoneUi.U32(textCol));
            else
                PhoneUi.TextCentered(dl, key, center, keyW * 0.42f, PhoneUi.U32(textCol));
        }
        ImGui.SetCursorScreenPos(new Vector2(origin.X, top + keysH));
        ImGui.Dummy(Vector2.Zero);
    }
}
