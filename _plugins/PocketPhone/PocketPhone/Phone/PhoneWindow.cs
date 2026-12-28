using System;
using System.Linq;
using System.Collections.Generic;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface;
using Dalamud.Interface.Utility.Raii;
using Dalamud.Interface.Windowing;

namespace PocketPhone.Phone;

/// <summary>The phone itself: frame, status bar, wallpaper, home screen, app navigation and banners.</summary>
public sealed partial class PhoneWindow : Window
{
    // Base size of the phone at scale 1 (roughly a 9:19.5 handset).
    public static readonly Vector2 BaseSize = new(320, 660);
    private const int Columns = 4;
    private const float AnimDuration = 0.22f;
    private const float BannerSlide = 0.28f;
    private const float BannerShow = 4.5f;

    private readonly Plugin plugin;
    private IPhoneApp? current;
    private bool positionDirty;

    // Open/close animation.
    private IPhoneApp? animApp;
    private bool animOpening;
    private double animStart;
    private readonly Dictionary<string, (Vector2 Min, float Size)> tileRects = new();

    // Notification banner.
    private NotificationService.Notice? banner;
    private double bannerStart;
    private double bannerHoverTime;

    // Power button / mini mode.
    public static readonly Vector2 MiniSize = new(94, 192);

    /// <summary>Transparent room on the right of the body for the side button, which sticks out of the frame.</summary>
    public const float SideRoom = 6f;
    private const float HoldToPowerOff = 1.0f;
    private const float ShutdownFade = 0.4f;
    private double pressStart = -1;      // power button (or mini pill) held since
    private double shutdownStart = -1;   // power-off fade running since
    private Vector2? pendingPosition;    // forced move for one frame (mode switch)
    private Vector2? miniPressPos;

    public bool Minimized => plugin.Config.Minimized;

    /// <summary>Set to move the phone back to the middle of the screen on the next frame.</summary>
    public static bool RecenterRequested { get; set; }

    public PhoneWindow(Plugin plugin)
        : base("PocketPhone##phone",
            ImGuiWindowFlags.NoTitleBar | ImGuiWindowFlags.NoResize | ImGuiWindowFlags.NoScrollbar |
            ImGuiWindowFlags.NoScrollWithMouse | ImGuiWindowFlags.NoBackground | ImGuiWindowFlags.NoCollapse |
            ImGuiWindowFlags.NoSavedSettings)
    {
        this.plugin = plugin;
        RespectCloseHotkey = false; // Esc is handled ourselves: back first, then close.
        SizeCondition = ImGuiCond.Always;
        if (plugin.Config.WindowPosition is { } pos)
        {
            Position = pos;
            PositionCondition = ImGuiCond.Appearing;
        }
    }

    public IPhoneApp? Current => current;
    private float S => Math.Clamp(plugin.Config.Scale, MinScale, MaxScale);
    private float MS => Math.Clamp(plugin.Config.MiniScale, MinScale, MaxScale);
    public const float MinScale = 0.75f, MaxScale = 2f;
    private const ImGuiWindowFlags BaseFlags = ImGuiWindowFlags.NoTitleBar | ImGuiWindowFlags.NoResize | ImGuiWindowFlags.NoScrollbar |
        ImGuiWindowFlags.NoScrollWithMouse | ImGuiWindowFlags.NoBackground | ImGuiWindowFlags.NoCollapse | ImGuiWindowFlags.NoSavedSettings;

    // Drag-to-resize (bottom-right corner).
    private bool resizing;
    private float resizeStartScale;
    private float resizeFontScale;
    private Vector2 resizeStartMouse;
    private Vector2 resizeStartSize;
    private bool Animate => !plugin.Config.ReduceMotion;

    public void OpenApp(IPhoneApp app)
    {
        if (current == app) return;
        CloseApp(false);
        current = app;
        if (Animate && IsOpen)
        {
            animApp = app;
            animOpening = true;
            animStart = ImGui.GetTime();
        }
        try { app.OnOpened(); }
        catch (Exception e) { Plugin.Log.Error(e, $"{app.Id}: OnOpened failed"); }
    }

    public void CloseApp(bool animate = true)
    {
        if (current == null) return;
        var app = current;
        current = null;
        if (animate && Animate && IsOpen)
        {
            animApp = app;
            animOpening = false;
            animStart = ImGui.GetTime();
        }
        else animApp = null;
        try { app.OnClosed(); }
        catch (Exception e) { Plugin.Log.Error(e, $"{app.Id}: OnClosed failed"); }
    }

    /// <summary>Shrinks the phone to the mini pill (or restores it). The two forms remember their own positions.</summary>
    public void SetMinimized(bool mini)
    {
        if (mini == Minimized) return;
        var c = plugin.Config;
        if (mini)
        {
            // Start the pill at the top of the phone, centred, unless it has a place of its own.
            var full = c.WindowPosition ?? ImGui.GetMainViewport().GetCenter();
            pendingPosition = c.MiniPosition ?? full + new Vector2((BaseSize.X - MiniSize.X) * S, 0);
        }
        else
        {
            pendingPosition = c.WindowPosition;
        }
        c.Minimized = mini;
        c.Save();
        pressStart = -1;
    }

    /// <summary>Power off: fade the screen to black, then close.</summary>
    public void PowerOff()
    {
        if (shutdownStart >= 0) return;
        shutdownStart = ImGui.GetTime();
        pressStart = -1;
        if (plugin.Config.ReduceMotion) FinishPowerOff();
    }

    private void FinishPowerOff()
    {
        shutdownStart = -1;
        IsOpen = false;
    }

    public override void OnOpen()
    {
        RaceCheck.Refresh();
        shutdownStart = -1;
        pressStart = -1;
        if (plugin.Config.StartMinimized != Minimized) SetMinimized(plugin.Config.StartMinimized);
    }

    public override void PreDraw()
    {
        Size = Minimized ? (MiniSize + new Vector2(SideRoom * 2, 0)) * MS : (BaseSize + new Vector2(SideRoom * 2, 0)) * S;
        // While resizing, keep the fonts built at the starting size (rebuilt once on release).
        PhoneUi.Fonts?.EnsureScale(resizing && !Minimized ? resizeFontScale : S);
        // Locked: nothing moves. Unlocked: drag by the frame; swiping on the home screen pages instead.
        Flags = BaseFlags;
        if (plugin.Config.PositionLocked || resizing || (!Minimized && MouseOverHomeSwipeArea())) Flags |= ImGuiWindowFlags.NoMove;
        if (pendingPosition is { } forced)
        {
            Position = forced;
            PositionCondition = ImGuiCond.Always;
            pendingPosition = null;
        }
        else if (!Minimized && (RecenterRequested || plugin.Config.WindowPosition == null))
        {
            // Position is applied by the Window base class; Always for one frame forces the move.
            Position = ImGui.GetMainViewport().GetCenter() - Size.Value / 2;
            PositionCondition = RecenterRequested ? ImGuiCond.Always : ImGuiCond.Appearing;
            RecenterRequested = false;
        }
        ImGui.PushStyleVar(ImGuiStyleVar.WindowPadding, Vector2.Zero);
        ImGui.PushStyleVar(ImGuiStyleVar.WindowBorderSize, 0f);
        // Fully transparent window: only the phone shape we draw should show.
        ImGui.PushStyleColor(ImGuiCol.WindowBg, Vector4.Zero);
        ImGui.PushStyleColor(ImGuiCol.Border, Vector4.Zero);
        ImGui.PushStyleColor(ImGuiCol.BorderShadow, Vector4.Zero);
    }

    public override void PostDraw()
    {
        ImGui.PopStyleColor(3);
        ImGui.PopStyleVar(2);
    }

    public override void OnClose()
    {
        if (editing) ExitEdit();
        CloseApp(false);
        animApp = null;
        if (positionDirty)
        {
            positionDirty = false;
            plugin.Config.Save();
        }
    }

    public override void Draw()
    {
        var s = Minimized ? MS : S;
        PhoneUi.Scale = s;
        PhoneUi.ReduceMotion = plugin.Config.ReduceMotion;
        // Sharp text: push the body font built at this scale. Until it is ready, scale the normal font.
        using var bodyFont = PhoneUi.Fonts?.ReadyBody?.Push();
        if (bodyFont == null) ImGui.SetWindowFontScale(s); // child windows inherit this
        else ImGui.SetWindowFontScale(resizing && !Minimized ? s / resizeFontScale : 1f);

        var style = ImGui.GetStyle();
        using var styleVars = ImRaii.PushStyle(ImGuiStyleVar.FramePadding, style.FramePadding * s)
            .Push(ImGuiStyleVar.ItemSpacing, style.ItemSpacing * s)
            .Push(ImGuiStyleVar.ItemInnerSpacing, style.ItemInnerSpacing * s)
            .Push(ImGuiStyleVar.ScrollbarSize, Math.Max(6f, style.ScrollbarSize * 0.7f * s))
            .Push(ImGuiStyleVar.GrabMinSize, style.GrabMinSize * s)
            .Push(ImGuiStyleVar.FrameRounding, 8f * s)
            .Push(ImGuiStyleVar.GrabRounding, 8f * s)
            .Push(ImGuiStyleVar.ScrollbarRounding, 8f * s)
            .Push(ImGuiStyleVar.PopupRounding, 8f * s);

        var winPos = ImGui.GetWindowPos();
        // The phone body; the side buttons stick out into the transparent room on both sides.
        var p = winPos + new Vector2(SideRoom * s, 0);
        var size = ImGui.GetWindowSize() - new Vector2(SideRoom * 2 * s, 0);
        TrackPosition(winPos);
        swipeValid = false;
        var dl = ImGui.GetWindowDrawList();
        var now = ImGui.GetTime();

        if (shutdownStart >= 0 && now - shutdownStart >= ShutdownFade)
        {
            FinishPowerOff();
            return;
        }

        if (Minimized)
        {
            DrawMini(dl, p, size, s, now);
            DrawLockButton(dl, p, size, s, true);
            DrawResizeGrip(dl, p, size, s, true);
            PositionCondition = ImGuiCond.Appearing;
            return;
        }

        // Animation progress.
        var animT = 1f;
        if (animApp != null)
        {
            animT = (float)((now - animStart) / AnimDuration);
            if (animT >= 1f) { animApp = null; animT = 1f; }
        }

        // Body and screen.
        var bezel = 10f * s;
        var screenR = 36f * s;
        dl.AddRectFilled(p, p + size, PhoneUi.U32(PhoneUi.Bezel), 46f * s);
        dl.AddRect(p, p + size, PhoneUi.U32(PhoneUi.BezelEdge), 46f * s, ImDrawFlags.None, 2f * s);
        var scrMin = p + new Vector2(bezel);
        var scrMax = p + size - new Vector2(bezel);

        var showingApp = current != null && animApp == null;
        if (showingApp)
        {
            var top = Vector4.Lerp(PhoneUi.Screen, current!.Accent, 0.12f);
            PhoneUi.RoundedGradientSeamless(dl, scrMin, scrMax, top, PhoneUi.Screen, screenR);
        }
        else
        {
            Wallpapers.Draw(dl, scrMin, scrMax, screenR, plugin.Config.Wallpaper, Animate);
        }

        var statusH = 34f * s;
        var homeH = 26f * s;
        var contentMin = new Vector2(scrMin.X, scrMin.Y + statusH);
        var contentMax = new Vector2(scrMax.X, scrMax.Y - homeH);

        if (showingApp)
        {
            PhoneUi.Accent = current!.Accent;
            DrawApp(dl, current!, contentMin, contentMax, s);
        }
        else
        {
            PhoneUi.Accent = Wallpapers.Get(plugin.Config.Wallpaper).Glows[1];
            DrawHome(dl, contentMin, contentMax, s, interactive: current == null && animApp == null);
            if (animApp != null) DrawZoom(dl, animApp, animOpening ? animT : 1 - animT, scrMin, scrMax, screenR, s);
        }

        // Frame over the screen edge: covers glow corners and gives the screen a clean rounded edge.
        var ring = bezel / 2 + 1 * s;
        dl.AddRect(scrMin - new Vector2(ring), scrMax + new Vector2(ring), PhoneUi.U32(PhoneUi.Bezel), screenR + ring, ImDrawFlags.None, bezel + 2 * s);
        dl.AddRect(p, p + size, PhoneUi.U32(PhoneUi.BezelEdge), 46f * s, ImDrawFlags.None, 2f * s);

        DrawStatusBar(dl, scrMin, scrMax, statusH, s);
        DrawHomeIndicator(dl, scrMin, scrMax, homeH, s);
        DrawBanner(scrMin, scrMax, statusH, s, now);
        DrawPowerButton(dl, p, size, s, now);
        DrawLockButton(dl, p, size, s, false);
        DrawResizeGrip(dl, p, size, s, false);
        DrawPowerOverlay(scrMin, scrMax, screenR, s, now);
        HandleEscape();
        PositionCondition = ImGuiCond.Appearing;
    }

    // ---- Power button ------------------------------------------------------------------------

    /// <summary>The side button on the right edge. Tap: minimise. Hold: power off.</summary>
    private void DrawPowerButton(ImDrawListPtr dl, Vector2 p, Vector2 size, float s, double now)
    {
        var top = p.Y + 150 * s;
        var h = 64 * s;
        var edge = p.X + size.X; // right edge of the body
        var hitMin = new Vector2(edge - 2 * s, top - 4 * s);
        ImGui.SetCursorScreenPos(hitMin);
        ImGui.InvisibleButton("##power", new Vector2((SideRoom + 2) * s, h + 8 * s));
        var hovered = ImGui.IsItemHovered();
        HandlePress(ImGui.IsItemActivated(), ImGui.IsItemActive(), ImGui.IsItemDeactivated(), hovered, now);
        if (hovered && pressStart < 0) ImGui.SetTooltip("Power button\nClick: shrink to mini phone\nHold: power off");

        var held = pressStart >= 0;
        var col = held ? new Vector4(0.55f, 0.56f, 0.62f, 1) : hovered ? new Vector4(0.50f, 0.51f, 0.57f, 1) : new Vector4(0.40f, 0.41f, 0.46f, 1);
        DrawSideButton(dl, edge, top, h, (held ? 3.5f : 4.5f) * s, col, s);
    }

    /// <summary>A raised metal button sticking out of the frame's right edge.</summary>
    private static void DrawSideButton(ImDrawListPtr dl, float edge, float top, float h, float depth, Vector4 col, float s)
    {
        var min = new Vector2(edge - 2 * s, top);
        var max = new Vector2(edge + depth, top + h);
        var r = Math.Min(depth, 3 * s);
        dl.AddRectFilled(min + new Vector2(1 * s, 1 * s), max + new Vector2(1 * s, 1 * s), PhoneUi.U32(new Vector4(0, 0, 0, 0.35f)), r); // shadow
        dl.AddRectFilled(min, max, PhoneUi.U32(col), r);
        // Highlight along the outer face and a darker inner seam where it meets the frame.
        dl.AddLine(new Vector2(max.X - 1.2f * s, top + r), new Vector2(max.X - 1.2f * s, max.Y - r), PhoneUi.U32(new Vector4(1, 1, 1, 0.28f)), 1f * s);
        dl.AddLine(new Vector2(edge, top + 1 * s), new Vector2(edge, max.Y - 1 * s), PhoneUi.U32(new Vector4(0, 0, 0, 0.45f)), 1f * s);
    }

    /// <summary>Shared tap / hold logic for the side button and the mini pill.</summary>
    private void HandlePress(bool activated, bool active, bool released, bool hovered, double now)
    {
        if (activated) pressStart = now;
        if (pressStart < 0) return;
        if (active && now - pressStart >= HoldToPowerOff)
        {
            PowerOff();
            return;
        }
        if (released)
        {
            var tap = now - pressStart < HoldToPowerOff && hovered;
            pressStart = -1;
            if (tap) SetMinimized(!Minimized);
        }
    }

    /// <summary>Hold progress ring and the power-off fade, drawn over everything on the screen.</summary>
    private void DrawPowerOverlay(Vector2 scrMin, Vector2 scrMax, float screenR, float s, double now)
    {
        var hold = pressStart >= 0 ? (float)((now - pressStart) / HoldToPowerOff) : 0f;
        var fade = shutdownStart >= 0 ? (float)((now - shutdownStart) / ShutdownFade) : 0f;
        if (hold < 0.15f && fade <= 0) return;

        ImGui.SetCursorScreenPos(scrMin);
        using var child = ImRaii.Child("##powerOverlay", scrMax - scrMin, false,
            ImGuiWindowFlags.NoInputs | ImGuiWindowFlags.NoBackground | ImGuiWindowFlags.NoScrollbar);
        if (!child) return;
        var dl = ImGui.GetWindowDrawList();
        if (fade > 0)
        {
            dl.AddRectFilled(scrMin, scrMax, PhoneUi.U32(new Vector4(0, 0, 0, Math.Clamp(fade * 1.2f, 0, 1))), screenR);
            return;
        }
        var k = Math.Clamp((hold - 0.15f) / 0.85f, 0, 1);
        dl.AddRectFilled(scrMin, scrMax, PhoneUi.U32(new Vector4(0, 0, 0, 0.55f * PhoneUi.EaseOutCubic(Math.Min(1, k * 3)))), screenR);
        var c = (scrMin + scrMax) / 2;
        var r = 34 * s;
        dl.AddCircle(c, r, PhoneUi.U32(new Vector4(1, 1, 1, 0.2f)), 48, 4 * s);
        dl.PathArcTo(c, r, -MathF.PI / 2, -MathF.PI / 2 + MathF.Tau * k, 48);
        dl.PathStroke(PhoneUi.U32(PhoneUi.Danger), ImDrawFlags.None, 4 * s);
        PhoneUi.IconCentered(dl, FontAwesomeIcon.PowerOff, c, 26 * s, PhoneUi.U32(Vector4.One));
        PhoneUi.TextCentered(dl, "Keep holding to power off", c + new Vector2(0, r + 22 * s), ImGui.GetFontSize(), PhoneUi.U32(Vector4.One));
    }

    // ---- Mini phone --------------------------------------------------------------------------

    private void DrawMini(ImDrawListPtr dl, Vector2 p, Vector2 size, float s, double now)
    {
        var fade = shutdownStart >= 0 ? (float)((now - shutdownStart) / ShutdownFade) : 0f;
        var hold = pressStart >= 0 ? (float)((now - pressStart) / HoldToPowerOff) : 0f;
        var twentyFour = plugin.Config.Use24HourClock;

        // Click (without dragging) restores; hold powers off. Dragging moves it as usual.
        var hovered = ImGui.IsWindowHovered() && !sideControlHovered && !resizing;
        var mouse = ImGui.GetMousePos();
        var activated = hovered && ImGui.IsMouseClicked(ImGuiMouseButton.Left);
        if (activated) miniPressPos = mouse;
        var dragged = miniPressPos is { } mp && Vector2.Distance(mp, mouse) > 4 * s;
        if (dragged) pressStart = -1;
        var active = miniPressPos != null && ImGui.IsMouseDown(ImGuiMouseButton.Left) && !dragged;
        var released = miniPressPos != null && ImGui.IsMouseReleased(ImGuiMouseButton.Left);
        if (activated) pressStart = now;
        if (!dragged) HandlePress(false, active, released, hovered, now);
        if (released) { miniPressPos = null; pressStart = -1; }
        if (hovered && pressStart < 0 && miniPressPos == null) ImGui.SetTooltip("Click: open phone\nHold: power off\nDrag: move");

        // Body: thin bezel, side button, screen with the wallpaper (slightly dimmed).
        var bodyR = 20f * s;
        var bezel = 4f * s;
        var bodyMax = p + size;
        dl.AddRectFilled(p, bodyMax, PhoneUi.U32(PhoneUi.Bezel), bodyR);
        var btnTop = p.Y + size.Y * 0.28f;
        DrawSideButton(dl, bodyMax.X, btnTop, size.Y * 0.16f, (pressStart >= 0 ? 2.5f : 3.5f) * s,
            pressStart >= 0 ? new Vector4(0.55f, 0.56f, 0.62f, 1) : new Vector4(0.40f, 0.41f, 0.46f, 1), s);

        var scrMin = p + new Vector2(bezel);
        var scrMax = bodyMax - new Vector2(bezel);
        var scrR = bodyR - bezel;
        Wallpapers.Draw(dl, scrMin, scrMax, scrR, plugin.Config.Wallpaper, Animate);
        PhoneUi.RoundedGradientSeamless(dl, scrMin, scrMax, new Vector4(0, 0, 0, 0.10f), new Vector4(0, 0, 0, 0.35f), scrR);
        var ring = bezel / 2 + 0.5f * s;
        dl.AddRect(scrMin - new Vector2(ring), scrMax + new Vector2(ring), PhoneUi.U32(PhoneUi.Bezel), scrR + ring, ImDrawFlags.None, bezel + 1 * s);
        dl.AddRect(p, bodyMax, PhoneUi.U32(PhoneUi.BezelEdge), bodyR, ImDrawFlags.None, 1.2f * s);

        var w = scrMax.X - scrMin.X;
        var cx = (scrMin.X + scrMax.X) / 2;
        var white = PhoneUi.U32(Vector4.One);
        var soft = PhoneUi.U32(new Vector4(1, 1, 1, 0.8f));

        // Notch.
        var notchC = new Vector2(cx, scrMin.Y + 7 * s);
        dl.AddRectFilled(notchC - new Vector2(13 * s, 3.5f * s), notchC + new Vector2(13 * s, 3.5f * s), PhoneUi.U32(new Vector4(0, 0, 0, 1)), 3.5f * s);

        // Lock screen: date, big clock, status row.
        PhoneUi.TextCentered(dl, DateTime.Now.ToString("dddd d"), new Vector2(cx, scrMin.Y + 22 * s), 10 * s, soft);
        var time = twentyFour ? DateTime.Now.ToString("HH:mm") : DateTime.Now.ToString("h:mm");
        PhoneUi.ClockText(dl, time, new Vector2(cx, scrMin.Y + 42 * s), 30 * s, white);

        var unread = plugin.Notifications.PendingCount;
        var app = current;
        var statusY = scrMin.Y + 64 * s;
        if (app != null)
        {
            var t = 13 * s;
            PhoneUi.AppTile(dl, new Vector2(cx - t / 2 - (unread > 0 ? 9 * s : 0), statusY - t / 2), t, app.Accent, app.Icon);
        }
        if (unread > 0 || app == null)
        {
            var bx = app != null ? cx + 9 * s : cx - 5 * s;
            PhoneUi.IconCentered(dl, FontAwesomeIcon.Bell, new Vector2(bx - 3 * s, statusY), 9 * s, soft);
            PhoneUi.Text(dl, unread.ToString(), new Vector2(bx + 3 * s, statusY - 5.5f * s), 11 * s, unread > 0 ? PhoneUi.U32(new Vector4(1f, 0.55f, 0.55f, 1)) : soft);
        }

        // Frosted card: a notification if there is one, otherwise Eorzea time.
        var cardMin = new Vector2(scrMin.X + 7 * s, scrMin.Y + (scrMax.Y - scrMin.Y) * 0.50f);
        var cardMax = new Vector2(scrMax.X - 7 * s, scrMax.Y - 18 * s);
        dl.AddRectFilled(cardMin, cardMax, PhoneUi.U32(new Vector4(1, 1, 1, 0.13f)), 10 * s);
        dl.AddRect(cardMin, cardMax, PhoneUi.U32(new Vector4(1, 1, 1, 0.18f)), 10 * s, ImDrawFlags.None, 1f * s);
        var cardC = (cardMin + cardMax) / 2;
        var cardW = cardMax.X - cardMin.X - 8 * s;

        if (banner == null)
        {
            banner = plugin.Notifications.TakeNext();
            if (banner != null) { bannerStart = now; bannerHoverTime = 0; }
        }
        if (banner != null && now - bannerStart < BannerShow + BannerSlide)
        {
            PhoneUi.AppTile(dl, new Vector2(cardC.X - 8 * s, cardMin.Y + 7 * s), 16 * s, banner.App?.Accent ?? Wallpapers.Get(plugin.Config.Wallpaper).Glows[1], banner.Icon);
            PhoneUi.TextCentered(dl, Fit(banner.Title, cardW, 10 * s), new Vector2(cardC.X, cardMin.Y + 34 * s), 10 * s, white);
            if (banner.Body.Length > 0)
                PhoneUi.TextCentered(dl, Fit(banner.Body, cardW, 9 * s), new Vector2(cardC.X, cardMin.Y + 47 * s), 9 * s, soft);
        }
        else if (plugin.Apps.Find("aether") is PocketPhone.Apps.AetherCurrentsApp { LeftHere: > 0 } aether && (int)(now / 6) % 2 == 1)
        {
            // Every other few seconds in an unfinished flying zone: how many currents are left here.
            banner = null;
            PhoneUi.IconCentered(dl, FontAwesomeIcon.Wind, new Vector2(cardC.X, cardMin.Y + 13 * s), 11 * s, PhoneUi.U32(aether.Accent));
            PhoneUi.ClockText(dl, aether.LeftHere.ToString(), new Vector2(cardC.X, cardMin.Y + 32 * s), 20 * s, white);
            PhoneUi.TextCentered(dl, aether.LeftHere == 1 ? "current left" : "currents left", new Vector2(cardC.X, cardMin.Y + 48 * s), 9 * s, soft);
            PhoneUi.TextCentered(dl, "here", new Vector2(cardC.X, cardMin.Y + 58 * s), 9 * s, soft);
        }
        else
        {
            banner = null;
            var (bell, _) = EorzeaTime.Now();
            var day = bell is >= 6 and < 18;
            PhoneUi.IconCentered(dl, day ? FontAwesomeIcon.Sun : FontAwesomeIcon.Moon, new Vector2(cardC.X, cardMin.Y + 13 * s), 11 * s,
                PhoneUi.U32(day ? new Vector4(1f, 0.85f, 0.45f, 1) : new Vector4(0.8f, 0.85f, 1f, 1)));
            PhoneUi.TextCentered(dl, "Eorzea", new Vector2(cardC.X, cardMin.Y + 29 * s), 10 * s, soft);
            var et = EorzeaTime.Format(twentyFour);
            PhoneUi.ClockText(dl, et, new Vector2(cardC.X, cardMin.Y + 46 * s), (et.Length > 5 ? 15 : 18) * s, white);
        }

        // Home bar.
        var homeC = new Vector2(cx, scrMax.Y - 7 * s);
        dl.AddRectFilled(homeC - new Vector2(w * 0.22f, 1.5f * s), homeC + new Vector2(w * 0.22f, 1.5f * s), PhoneUi.U32(new Vector4(1, 1, 1, hovered ? 0.95f : 0.75f)), 1.5f * s);

        // Hold to power off: ring over the screen, then fade.
        if (hold > 0.15f)
        {
            var k = Math.Clamp((hold - 0.15f) / 0.85f, 0, 1);
            dl.AddRectFilled(scrMin, scrMax, PhoneUi.U32(new Vector4(0, 0, 0, 0.5f * Math.Min(1, k * 3))), scrR);
            var c = (scrMin + scrMax) / 2;
            var rr = 16 * s;
            dl.AddCircle(c, rr, PhoneUi.U32(new Vector4(1, 1, 1, 0.2f)), 40, 3 * s);
            dl.PathArcTo(c, rr, -MathF.PI / 2, -MathF.PI / 2 + MathF.Tau * k, 40);
            dl.PathStroke(PhoneUi.U32(PhoneUi.Danger), ImDrawFlags.None, 3 * s);
            PhoneUi.IconCentered(dl, FontAwesomeIcon.PowerOff, c, 13 * s, white);
        }
        if (fade > 0) dl.AddRectFilled(p, bodyMax, PhoneUi.U32(new Vector4(0, 0, 0, Math.Clamp(fade * 1.2f, 0, 1))), bodyR);
    }

    /// <summary>Ellipsizes text so it fits a width when drawn at a pixel size.</summary>
    private static string Fit(string text, float maxWidth, float size)
    {
        if (PhoneUi.TextWidth(text, size) <= maxWidth) return text;
        var len = text.Length;
        while (len > 0 && PhoneUi.TextWidth(text[..len] + "...", size) > maxWidth) len--;
        return text[..len] + "...";
    }

    private void DrawStatusBar(ImDrawListPtr dl, Vector2 scrMin, Vector2 scrMax, float statusH, float s)
    {
        var textY = scrMin.Y + (statusH - ImGui.GetTextLineHeight()) / 2 + 2 * s;
        var et = "ET " + EorzeaTime.Format(plugin.Config.Use24HourClock);
        var lt = plugin.Config.Use24HourClock ? DateTime.Now.ToString("HH:mm") : DateTime.Now.ToString("h:mm tt");
        dl.AddText(new Vector2(scrMin.X + 26 * s, textY), PhoneUi.U32(Vector4.One), lt);
        var etW = ImGui.CalcTextSize(et).X;
        dl.AddText(new Vector2(scrMax.X - 26 * s - etW, textY), PhoneUi.U32(Vector4.One), et);
        var pillC = new Vector2((scrMin.X + scrMax.X) / 2, scrMin.Y + statusH / 2 + 1 * s);
        dl.AddRectFilled(pillC - new Vector2(40 * s, 9 * s), pillC + new Vector2(40 * s, 9 * s), PhoneUi.U32(new Vector4(0, 0, 0, 1)), 9 * s);
        if (plugin.Config.PositionLocked)
            PhoneUi.IconCentered(dl, FontAwesomeIcon.Lock, pillC + new Vector2(28 * s, 0), 9 * s, PhoneUi.U32(new Vector4(1, 1, 1, 0.8f)));
    }

    private void DrawHomeIndicator(ImDrawListPtr dl, Vector2 scrMin, Vector2 scrMax, float homeH, float s)
    {
        var homeC = new Vector2((scrMin.X + scrMax.X) / 2, scrMax.Y - homeH / 2);
        var homeHalf = new Vector2(55 * s, 2.5f * s);
        ImGui.SetCursorScreenPos(homeC - new Vector2(70 * s, homeH / 2));
        if (ImGui.InvisibleButton("##home", new Vector2(140 * s, homeH)))
        {
            if (current != null) CloseApp();
            else if (editing) ExitEdit();
        }
        var hover = ImGui.IsItemHovered();
        dl.AddRectFilled(homeC - homeHalf, homeC + homeHalf, PhoneUi.U32(PhoneUi.WithAlpha(Vector4.One, hover ? 1f : 0.75f)), 3 * s);
    }

    private void TrackPosition(Vector2 pos)
    {
        if (pendingPosition != null) return;
        if (Minimized)
        {
            if (plugin.Config.MiniPosition is { } m && Vector2.DistanceSquared(m, pos) < 0.25f) return;
            plugin.Config.MiniPosition = pos;
            Position = pos;
            positionDirty = true;
            return;
        }
        if (plugin.Config.WindowPosition is { } old && Vector2.DistanceSquared(old, pos) < 0.25f) return;
        plugin.Config.WindowPosition = pos;
        Position = pos;
        positionDirty = true;
    }

    private void HandleEscape()
    {
        if (!ImGui.IsWindowFocused(ImGuiFocusedFlags.RootAndChildWindows)) return;
        if (!ImGui.IsKeyPressed(ImGuiKey.Escape, false)) return;
        // Esc while typing only leaves the text box.
        if (ImGui.IsAnyItemActive()) return;
        if (current != null) CloseApp();
        else if (editing) ExitEdit();
        else IsOpen = false;
    }

    // ---- Home screen --------------------------------------------------------------------------

    /// <summary>The tile-to-screen zoom. t: 0 = tile, 1 = full screen.</summary>
    private void DrawZoom(ImDrawListPtr dl, IPhoneApp app, float t, Vector2 scrMin, Vector2 scrMax, float screenR, float s)
    {
        var e = PhoneUi.EaseOutCubic(t);
        var (tMin, tSize) = tileRects.TryGetValue(app.Id, out var r)
            ? r
            : ((scrMin + scrMax) / 2 - new Vector2(28 * s), 56 * s);
        var min = Vector2.Lerp(tMin, scrMin, e);
        var max = Vector2.Lerp(tMin + new Vector2(tSize), scrMax, e);
        var rounding = float.Lerp(tSize * 0.24f, screenR, e);
        var top = Vector4.Lerp(app.Accent, Vector4.Lerp(PhoneUi.Screen, app.Accent, 0.12f), e);
        var bottom = Vector4.Lerp(app.Accent, PhoneUi.Screen, e);
        PhoneUi.RoundedGradient(dl, min, max, top, bottom, rounding);
        var iconSize = float.Lerp(tSize * 0.46f, tSize * 0.9f, e);
        PhoneUi.IconCentered(dl, app.Icon, (min + max) / 2, iconSize, PhoneUi.U32(PhoneUi.WithAlpha(Vector4.One, 1 - e)));
    }

    // ---- App screen ---------------------------------------------------------------------------

    private void DrawApp(ImDrawListPtr dl, IPhoneApp app, Vector2 min, Vector2 max, float s)
    {
        var headerH = 36f * s;
        var pad = 12f * s;
        ImGui.SetCursorScreenPos(new Vector2(min.X + pad - 2 * s, min.Y + (headerH - ImGui.GetFrameHeight()) / 2));
        using (ImRaii.PushColor(ImGuiCol.Button, Vector4.Zero))
        using (ImRaii.PushColor(ImGuiCol.ButtonHovered, PhoneUi.WithAlpha(app.Accent, 0.35f)))
        using (ImRaii.PushColor(ImGuiCol.Text, app.Accent))
        {
            if (PhoneUi.IconButton(FontAwesomeIcon.ChevronLeft, "back")) { CloseApp(); return; }
        }
        if (ImGui.IsItemHovered()) ImGui.SetTooltip("Back (Esc)");
        PhoneUi.TextCentered(dl, app.Name, new Vector2((min.X + max.X) / 2, min.Y + headerH / 2), ImGui.GetFontSize() * 1.15f, PhoneUi.U32(Vector4.One));

        var rect = new AppRect(new Vector2(min.X + pad, min.Y + headerH + 4 * s), new Vector2(max.X - min.X - pad * 2, max.Y - min.Y - headerH - 8 * s));
        ImGui.SetCursorScreenPos(rect.Min);
        using var colors = ImRaii.PushColor(ImGuiCol.Button, PhoneUi.WithAlpha(app.Accent, 0.55f))
            .Push(ImGuiCol.ButtonHovered, PhoneUi.WithAlpha(app.Accent, 0.75f))
            .Push(ImGuiCol.ButtonActive, app.Accent)
            .Push(ImGuiCol.FrameBg, new Vector4(1, 1, 1, 0.08f))
            .Push(ImGuiCol.FrameBgHovered, new Vector4(1, 1, 1, 0.12f))
            .Push(ImGuiCol.FrameBgActive, new Vector4(1, 1, 1, 0.16f))
            .Push(ImGuiCol.CheckMark, app.Accent)
            .Push(ImGuiCol.SliderGrab, app.Accent)
            .Push(ImGuiCol.SliderGrabActive, Vector4.Lerp(app.Accent, Vector4.One, 0.3f))
            .Push(ImGuiCol.Header, PhoneUi.WithAlpha(app.Accent, 0.30f))
            .Push(ImGuiCol.HeaderHovered, PhoneUi.WithAlpha(app.Accent, 0.45f))
            .Push(ImGuiCol.HeaderActive, PhoneUi.WithAlpha(app.Accent, 0.6f))
            .Push(ImGuiCol.ScrollbarBg, Vector4.Zero)
            .Push(ImGuiCol.ChildBg, Vector4.Zero);
        using var child = ImRaii.Child($"##app_{app.Id}", rect.Size, false);
        if (!child) return;
        var sw = System.Diagnostics.Stopwatch.StartNew();
        try { app.Draw(rect); }
        catch (Exception e)
        {
            Plugin.Log.Error(e, $"{app.Id}: Draw failed");
            ImGui.TextColored(PhoneUi.Danger, "This app crashed. See /xllog.");
        }
        // Find what makes the game stutter: note any app frame that takes long.
        if (sw.ElapsedMilliseconds > 40) Plugin.Log.Information($"{app.Id}: slow frame ({sw.ElapsedMilliseconds} ms)");
    }

    // ---- Notification banner ------------------------------------------------------------------

    private void DrawBanner(Vector2 scrMin, Vector2 scrMax, float statusH, float s, double now)
    {
        if (banner == null)
        {
            banner = plugin.Notifications.TakeNext();
            if (banner == null) return;
            bannerStart = now;
            bannerHoverTime = 0;
        }

        var elapsed = (float)(now - bannerStart - bannerHoverTime);
        float slide;
        if (elapsed < BannerSlide) slide = Animate ? PhoneUi.EaseOutCubic(elapsed / BannerSlide) : 1f;
        else if (elapsed < BannerSlide + BannerShow) slide = 1f;
        else if (elapsed < BannerSlide * 2 + BannerShow) slide = Animate ? 1 - PhoneUi.EaseInOutCubic((elapsed - BannerSlide - BannerShow) / BannerSlide) : 0f;
        else { banner = null; return; }

        var n = banner;
        var h = 62f * s;
        var x0 = scrMin.X + 8 * s;
        var w = scrMax.X - scrMin.X - 16 * s;
        var restY = scrMin.Y + statusH + 2 * s;
        var y = float.Lerp(scrMin.Y - h, restY, slide);

        ImGui.SetCursorScreenPos(new Vector2(x0, y));
        using var child = ImRaii.Child("##banner", new Vector2(w, h), false, ImGuiWindowFlags.NoScrollbar | ImGuiWindowFlags.NoScrollWithMouse | ImGuiWindowFlags.NoBackground);
        if (!child) return;
        var dl = ImGui.GetWindowDrawList();
        var min = new Vector2(x0, y);
        var max = min + new Vector2(w, h);
        dl.PushClipRect(new Vector2(scrMin.X, scrMin.Y + 4 * s), scrMax, true);

        ImGui.SetCursorScreenPos(min);
        var clicked = ImGui.InvisibleButton("##bannerBtn", new Vector2(w, h));
        var hovered = ImGui.IsItemHovered();
        if (hovered && elapsed > BannerSlide) bannerHoverTime += ImGui.GetIO().DeltaTime; // hold while hovered

        dl.AddRectFilled(min + new Vector2(0, 3 * s), max + new Vector2(0, 3 * s), PhoneUi.U32(new Vector4(0, 0, 0, 0.35f)), 16 * s);
        dl.AddRectFilled(min, max, PhoneUi.U32(hovered ? new Vector4(0.24f, 0.25f, 0.30f, 0.97f) : new Vector4(0.18f, 0.19f, 0.23f, 0.96f)), 16 * s);
        var icon = 34 * s;
        var iconMin = new Vector2(min.X + 12 * s, min.Y + (h - icon) / 2);
        PhoneUi.AppTile(dl, iconMin, icon, n.App?.Accent ?? new Vector4(0.4f, 0.5f, 0.9f, 1), n.Icon);
        var tx = iconMin.X + icon + 10 * s;
        var textW = max.X - tx - 12 * s;
        var appName = (n.App?.Name ?? "PocketPhone").ToUpperInvariant();
        var small = ImGui.GetFontSize() * 0.8f;
        PhoneUi.Text(dl, appName, new Vector2(tx, min.Y + 8 * s), small, PhoneUi.U32(PhoneUi.TextDim));
        var when = "now";
        var ww = ImGui.CalcTextSize(when).X * 0.8f;
        PhoneUi.Text(dl, when, new Vector2(max.X - 12 * s - ww, min.Y + 8 * s), small, PhoneUi.U32(PhoneUi.TextDim));
        dl.AddText(new Vector2(tx, min.Y + 8 * s + small + 2 * s), PhoneUi.U32(Vector4.One), PhoneUi.Ellipsize(n.Title, textW));
        if (n.Body.Length > 0)
            dl.AddText(new Vector2(tx, min.Y + 8 * s + small + 2 * s + ImGui.GetTextLineHeight()), PhoneUi.U32(PhoneUi.TextDim), PhoneUi.Ellipsize(n.Body, textW));
        dl.PopClipRect();

        if (clicked)
        {
            banner = null;
            if (n.App != null) OpenApp(n.App);
        }
    }
}
