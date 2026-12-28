using System;
using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface;

namespace PocketPhone.Phone;

/// <summary>
/// Home screen with a layout you arrange: pages of apps, a dock, an All apps page, and widgets you can
/// reorder or hide. Edit mode (hold a tile, or Settings) jiggles the tiles: drag to move, "-" to hide.
/// Also the lock switch on the left edge and the resize grip in the bottom-right corner.
/// </summary>
public sealed partial class PhoneWindow
{
    private const int PageCap = 20;
    private const int DockCap = 4;
    private const float LongPress = 0.5f;

    private int page;
    private bool editing;
    /// <summary>Set (e.g. from Settings) to start editing the home screen next frame.</summary>
    public static bool EditRequested { get; set; }

    private string? pressId;
    private double pressTime;
    private Vector2 pressPos;
    private bool suppressClick;
    private string? dragId;
    private double edgeSince = -1;
    private Vector2? swipeStart;
    private string? pendingHide;
    private int swipeStartPage;
    private bool swiping;
    private float pagePos;
    private Vector2 swipeMin, swipeMax;
    private bool swipeValid;

    // Geometry from this frame's draw, for dropping.
    private Vector2 gridOrigin;
    private float gridCellW, gridCellH;
    private List<int> gridVisible = new();
    private Vector2 dockMin, dockMax;
    private bool gridShown;
    private bool sideControlHovered; // lock switch or resize grip, from the last frame (the mini phone checks it)

    private bool MouseOverHomeSwipeArea()
    {
        if (!swipeValid || current != null) return false;
        var m = ImGui.GetMousePos();
        return m.X >= swipeMin.X && m.X <= swipeMax.X && m.Y >= swipeMin.Y && m.Y <= swipeMax.Y;
    }

    // ---- layout bookkeeping --------------------------------------------------------------------

    private Dictionary<string, IPhoneApp> Normalize()
    {
        var c = plugin.Config;
        var all = plugin.Apps.All;
        var byId = new Dictionary<string, IPhoneApp>();
        foreach (var a in all) byId.TryAdd(a.Id, a);
        var changed = false;
        if (!c.HomeLayoutSet)
        {
            c.HomePages.Clear();
            c.Dock.Clear();
            c.HiddenApps.Clear();
            foreach (var id in new[] { "clock", "notes", "looks", "settings" })
                if (byId.ContainsKey(id)) c.Dock.Add(id);
            c.HomeLayoutSet = true;
            changed = true;
        }
        if (c.HomePages.Count == 0) { c.HomePages.Add(new List<string>()); changed = true; }
        var known = new HashSet<string>(c.HomePages.SelectMany(x => x).Concat(c.Dock).Concat(c.HiddenApps));
        foreach (var a in all)
        {
            if (known.Contains(a.Id)) continue;
            PlaceInFirstFree(a.Id);
            known.Add(a.Id);
            changed = true;
        }
        if (changed) c.Save();
        return byId;
    }

    private void PlaceInFirstFree(string id)
    {
        var pages = plugin.Config.HomePages;
        var target = pages.FirstOrDefault(pg => pg.Count < PageCap);
        if (target == null) { target = new List<string>(); pages.Add(target); }
        target.Add(id);
    }

    /// <summary>Takes an app out of wherever it is. Returns (where, index) so a swap can put something back there.</summary>
    private (List<string>? List, int Index) TakeOut(string id)
    {
        var c = plugin.Config;
        foreach (var pg in c.HomePages)
        {
            var i = pg.IndexOf(id);
            if (i >= 0) { pg.RemoveAt(i); return (pg, i); }
        }
        var d = c.Dock.IndexOf(id);
        if (d >= 0) { c.Dock.RemoveAt(d); return (c.Dock, d); }
        c.HiddenApps.Remove(id);
        return (null, -1);
    }

    private void Cascade(int from)
    {
        var pages = plugin.Config.HomePages;
        for (var i = from; i < pages.Count; i++)
        {
            while (pages[i].Count > PageCap)
            {
                if (i + 1 >= pages.Count) pages.Add(new List<string>());
                var last = pages[i][^1];
                pages[i].RemoveAt(pages[i].Count - 1);
                pages[i + 1].Insert(0, last);
            }
        }
    }

    private void ExitEdit()
    {
        var wasEditing = editing;
        editing = false;
        dragId = null;
        pressId = null;
        var pages = plugin.Config.HomePages;
        var wasLibrary = wasEditing ? page >= pages.Count + 1 : page >= pages.Count;
        pages.RemoveAll(pg => pg.Count == 0);
        if (pages.Count == 0) pages.Add(new List<string>());
        page = wasLibrary ? pages.Count : Math.Min(page, pages.Count - 1);
        plugin.Config.Save();
    }

    /// <summary>Back to the default home screen layout (everything shown, default dock, widgets back).</summary>
    public void ResetLayout()
    {
        var c = plugin.Config;
        c.HomeLayoutSet = false;
        c.HomePages.Clear();
        c.Dock.Clear();
        c.HiddenApps.Clear();
        c.WidgetOrder.Clear();
        c.HiddenWidgets.Clear();
        page = 0;
        c.Save();
    }

    // ---- home screen -------------------------------------------------------------------------------

    private sealed record HomeWidget(string Id, string Name, float Height, Func<Vector2, Vector2, bool> Draw);

    private List<HomeWidget> Widgets()
    {
        var list = new List<HomeWidget>();
        foreach (var app in plugin.Apps.InstalledBuiltIn)
            if (app is IHomeWidget hw && hw.WidgetHeight > 0)
                list.Add(new HomeWidget(app.Id, app.Name, hw.WidgetHeight, (a, b) => { hw.DrawWidget(a, b); return true; }));
        if (plugin.Ipc != null)
            foreach (var w in plugin.Ipc.Apps)
                if (w.WidgetHeight > 0)
                    list.Add(new HomeWidget(w.Id, w.Name, w.WidgetHeight, w.DrawWidget));
        var c = plugin.Config;
        list.RemoveAll(w => c.HiddenWidgets.Contains(w.Id));
        return list.OrderBy(w => { var i = c.WidgetOrder.IndexOf(w.Id); return i < 0 ? int.MaxValue : i; }).ToList();
    }

    private void DrawHome(ImDrawListPtr dl, Vector2 min, Vector2 max, float s, bool interactive)
    {
        var byId = Normalize();
        var c = plugin.Config;
        var now = ImGui.GetTime();
        var mouse = ImGui.GetMousePos();
        if (EditRequested) { EditRequested = false; editing = true; }

        var pageCount = c.HomePages.Count + (editing ? 1 : 0); // an empty page to drop onto while editing
        var libPage = pageCount;
        page = Math.Clamp(page, 0, libPage);
        var pad = 16f * s;

        // Dock and page dots at the bottom.
        var dockTile = 44f * s;
        dockMax = new Vector2(max.X - pad * 0.6f, max.Y - 2 * s);
        dockMin = new Vector2(min.X + pad * 0.6f, dockMax.Y - dockTile - 16 * s);
        var dotsY = dockMin.Y - 11 * s;
        var areaMax = dotsY - 8 * s;
        swipeMin = min;
        swipeMax = new Vector2(max.X, areaMax);
        swipeValid = true;
        gridShown = false;

        // Pages slide like a phone's: pagePos follows the mouse while swiping, then eases to the page.
        var width = max.X - min.X;
        if (!swiping)
        {
            if (ReduceMotionNow) pagePos = page;
            else
            {
                pagePos += (page - pagePos) * Math.Min(1f, ImGui.GetIO().DeltaTime * 14f);
                if (Math.Abs(page - pagePos) < 0.002f) pagePos = page;
            }
        }
        var settled = !swiping && Math.Abs(pagePos - page) < 0.01f;
        dl.PushClipRect(min, new Vector2(max.X, areaMax + 6 * s), true);
        try
        {
            var first = (int)MathF.Floor(pagePos);
            for (var i = first; i <= first + 1; i++)
            {
                if (i < 0 || i > libPage) continue;
                var shift = (i - pagePos) * width;
                if (Math.Abs(shift) >= width - 0.5f) continue;
                var o = new Vector2(shift, 0);
                DrawPage(dl, byId, i, libPage, min + o, max + o, s, pad, interactive && settled && i == page, areaMax, now, mouse);
            }
        }
        finally { dl.PopClipRect(); }
        if (pendingHide is { } hide)
        {
            pendingHide = null;
            TakeOut(hide);
            plugin.Config.HiddenApps.Add(hide);
            plugin.Config.Save();
        }
        DrawDock(dl, byId, s, interactive, now, mouse, dockTile);
        DrawDots(dl, min, max, s, dotsY, libPage, interactive);

        if (editing)
        {
            var bw = 58 * s;
            var bmin = new Vector2(max.X - pad - bw, min.Y + 4 * s);
            dl.AddRectFilled(bmin, bmin + new Vector2(bw, 24 * s), PhoneUi.U32(new Vector4(1, 1, 1, 0.22f)), 12 * s);
            PhoneUi.TextCentered(dl, "Done", bmin + new Vector2(bw / 2, 12 * s), 13 * s, PhoneUi.U32(Vector4.One));
            ImGui.SetCursorScreenPos(bmin);
            if (interactive && ImGui.InvisibleButton("##editdone", new Vector2(bw, 24 * s))) ExitEdit();
            if (page != libPage)
                PhoneUi.Text(dl, "Drag to move · tap - to hide", new Vector2(min.X + pad, min.Y + 9 * s), 11 * s, PhoneUi.U32(new Vector4(1, 1, 1, 0.75f)));
        }

        if (interactive) HandleHomeInput(dl, byId, min, max, s, libPage, now, mouse);
    }

    private void DrawPage(ImDrawListPtr dl, Dictionary<string, IPhoneApp> byId, int i, int libPage, Vector2 min, Vector2 max,
        float s, float pad, bool interactive, float areaMax, double now, Vector2 mouse)
    {
        var c = plugin.Config;
        float gridTop;
        if (i == 0)
        {
            var clockC = new Vector2((min.X + max.X) / 2, min.Y + 52 * s);
            var big = c.Use24HourClock ? DateTime.Now.ToString("HH:mm") : DateTime.Now.ToString("h:mm");
            PhoneUi.ClockText(dl, big, clockC, 64 * s, PhoneUi.U32(Vector4.One));
            PhoneUi.TextCentered(dl, DateTime.Now.ToString("dddd, d MMMM"), clockC + new Vector2(0, 42 * s), 15 * s, PhoneUi.U32(new Vector4(1, 1, 1, 0.85f)));
            PhoneUi.TextCentered(dl, "Eorzea " + EorzeaTime.Format(c.Use24HourClock), clockC + new Vector2(0, 62 * s), 15 * s, PhoneUi.U32(new Vector4(1, 1, 1, 0.7f)));
            gridTop = DrawWidgets(dl, min, max, s, pad, interactive, min.Y + 140 * s);
        }
        else gridTop = min.Y + (i == libPage ? 34 : 14) * s;

        if (i == libPage) DrawLibrary(dl, byId, min, max, s, pad, interactive, gridTop, areaMax, now, mouse);
        else
        {
            var ids = i < c.HomePages.Count ? c.HomePages[i] : new List<string>();
            DrawGrid(dl, byId, ids, i, min, max, s, pad, interactive, gridTop, areaMax, now, mouse);
        }
    }

    private float DrawWidgets(ImDrawListPtr dl, Vector2 min, Vector2 max, float s, float pad, bool interactive, float top)
    {
        var c = plugin.Config;
        var widgets = Widgets();
        for (var i = 0; i < widgets.Count; i++)
        {
            var w = widgets[i];
            var wMin = new Vector2(min.X + pad, top - 8 * s);
            var wSize = new Vector2(max.X - min.X - pad * 2, w.Height * s);
            dl.AddRectFilled(wMin, wMin + wSize, PhoneUi.U32(new Vector4(0.08f, 0.09f, 0.12f, 0.55f)), 16 * s);
            if (editing)
            {
                PhoneUi.Text(dl, w.Name, wMin + new Vector2(14 * s, wSize.Y / 2 - 7 * s), 14 * s, PhoneUi.U32(new Vector4(1, 1, 1, 0.85f)));
                var b = 24 * s;
                var x = wMin.X + wSize.X - b - 8 * s;
                var y = wMin.Y + (wSize.Y - b) / 2;
                if (interactive)
                {
                    ImGui.SetCursorScreenPos(new Vector2(x, y));
                    if (PhoneUi.IconButton(FontAwesomeIcon.Times, "wx" + w.Id, new Vector2(b)))
                    {
                        c.HiddenWidgets.Add(w.Id);
                        c.Save();
                    }
                    if (ImGui.IsItemHovered()) ImGui.SetTooltip("Hide this widget (Settings brings it back)");
                    if (i > 0)
                    {
                        ImGui.SetCursorScreenPos(new Vector2(x - b - 4 * s, y));
                        if (PhoneUi.IconButton(FontAwesomeIcon.ArrowUp, "wu" + w.Id, new Vector2(b)))
                        {
                            c.WidgetOrder = widgets.Select(x2 => x2.Id).ToList();
                            (c.WidgetOrder[i - 1], c.WidgetOrder[i]) = (c.WidgetOrder[i], c.WidgetOrder[i - 1]);
                            c.Save();
                        }
                        if (ImGui.IsItemHovered()) ImGui.SetTooltip("Move up");
                    }
                }
            }
            else if (!interactive)
                PhoneUi.Text(dl, w.Name, wMin + new Vector2(14 * s, wSize.Y / 2 - 7 * s), 14 * s, PhoneUi.U32(new Vector4(1, 1, 1, 0.6f)));
            else
            {
                ImGui.SetCursorScreenPos(wMin);
                try
                {
                    if (!w.Draw(wMin, wSize))
                        PhoneUi.TextCentered(dl, w.Name, wMin + wSize / 2, 14 * s, PhoneUi.U32(PhoneUi.TextDim));
                }
                catch (Exception e) { Plugin.Log.Debug(e, "Home widget failed"); }
            }
            top += wSize.Y + 10 * s;
        }
        return top;
    }

    private void DrawGrid(ImDrawListPtr dl, Dictionary<string, IPhoneApp> byId, List<string> ids, int pageIndex,
        Vector2 min, Vector2 max, float s, float pad, bool interactive, float gridTop, float areaMax, double now, Vector2 mouse)
    {
        var cellW = (max.X - min.X - pad * 2) / Columns;
        var visible = new List<int>();
        for (var i = 0; i < ids.Count; i++) if (byId.ContainsKey(ids[i])) visible.Add(i);
        if (pageIndex == page) gridVisible = visible;
        var tile = Math.Min(56f * s, cellW - 12 * s);
        var rows = Math.Max(1, (visible.Count + Columns - 1) / Columns);
        var room = areaMax - gridTop;
        if ((tile + 30 * s) * rows > room) tile = Math.Max(30 * s, room / rows - 30 * s);
        var cellH = tile + 30 * s;
        if (pageIndex == page)
        {
            gridOrigin = new Vector2(min.X + pad, gridTop);
            gridCellW = cellW;
            gridCellH = cellH;
            gridShown = true;
        }

        if (visible.Count == 0 && editing)
            PhoneUi.TextCentered(dl, "Drop apps here for a new page", new Vector2((min.X + max.X) / 2, gridTop + 60 * s), 13 * s, PhoneUi.U32(new Vector4(1, 1, 1, 0.7f)));

        for (var v = 0; v < visible.Count; v++)
        {
            var app = byId[ids[visible[v]]];
            var tMin = new Vector2(min.X + pad + v % Columns * cellW + (cellW - tile) / 2, gridTop + v / Columns * cellH);
            DrawTile(dl, app, tMin, tile, s, interactive, true, removable: true, seed: v, now, mouse);
        }
    }

    private void DrawLibrary(ImDrawListPtr dl, Dictionary<string, IPhoneApp> byId, Vector2 min, Vector2 max, float s, float pad,
        bool interactive, float gridTop, float areaMax, double now, Vector2 mouse)
    {
        var c = plugin.Config;
        PhoneUi.Text(dl, "All apps", new Vector2(min.X + pad, min.Y + 8 * s), 17 * s, PhoneUi.U32(Vector4.One));
        var apps = byId.Values.OrderBy(a => a.Name, StringComparer.OrdinalIgnoreCase).ToList();
        var cellW = (max.X - min.X - pad * 2) / Columns;
        var tile = Math.Min(48f * s, cellW - 14 * s);
        var rows = Math.Max(1, (apps.Count + Columns - 1) / Columns);
        var room = areaMax - gridTop;
        if ((tile + 28 * s) * rows > room) tile = Math.Max(26 * s, room / rows - 28 * s);
        var cellH = tile + 28 * s;
        for (var i = 0; i < apps.Count; i++)
        {
            var app = apps[i];
            var tMin = new Vector2(min.X + pad + i % Columns * cellW + (cellW - tile) / 2, gridTop + i / Columns * cellH);
            var hidden = c.HiddenApps.Contains(app.Id);
            DrawTile(dl, app, tMin, tile, s, interactive, true, removable: false, seed: i, now, mouse, library: true, hidden: hidden);
        }
        if (c.HiddenApps.Count > 0)
            PhoneUi.Text(dl, editing ? "Tap a dimmed app to put it back" : $"{c.HiddenApps.Count} hidden from home",
                new Vector2(min.X + pad + 90 * s, min.Y + 12 * s), 11 * s, PhoneUi.U32(new Vector4(1, 1, 1, 0.65f)));
    }

    private void DrawDock(ImDrawListPtr dl, Dictionary<string, IPhoneApp> byId, float s, bool interactive, double now, Vector2 mouse, float tile)
    {
        var c = plugin.Config;
        dl.AddRectFilled(dockMin, dockMax, PhoneUi.U32(new Vector4(1, 1, 1, editing ? 0.2f : 0.14f)), 22 * s);
        var ids = c.Dock.Where(byId.ContainsKey).ToList();
        if (ids.Count == 0)
        {
            PhoneUi.TextCentered(dl, editing ? "Drop up to 4 apps here" : "", (dockMin + dockMax) / 2, 12 * s, PhoneUi.U32(new Vector4(1, 1, 1, 0.6f)));
            return;
        }
        var w = dockMax.X - dockMin.X;
        var step = w / ids.Count;
        for (var i = 0; i < ids.Count; i++)
        {
            var cx = dockMin.X + step * (i + 0.5f);
            var tMin = new Vector2(cx - tile / 2, (dockMin.Y + dockMax.Y) / 2 - tile / 2);
            DrawTile(dl, byId[ids[i]], tMin, tile, s, interactive, false, removable: true, seed: 40 + i, now, mouse);
        }
    }

    private void DrawDots(ImDrawListPtr dl, Vector2 min, Vector2 max, float s, float y, int libPage, bool interactive)
    {
        var n = libPage + 1;
        var gap = 13 * s;
        var x0 = (min.X + max.X) / 2 - gap * (n - 1) / 2;
        for (var i = 0; i < n; i++)
        {
            var cpos = new Vector2(x0 + gap * i, y);
            var on = i == page;
            var col = PhoneUi.U32(new Vector4(1, 1, 1, on ? 0.95f : 0.4f));
            if (i == libPage)
            {
                // The All apps page: a tiny grid instead of a dot.
                var r = 1.3f * s;
                for (var gx = -1; gx <= 1; gx += 2)
                    for (var gy = -1; gy <= 1; gy += 2)
                        dl.AddCircleFilled(cpos + new Vector2(gx, gy) * 2.2f * s, r, col);
            }
            else dl.AddCircleFilled(cpos, 3.2f * s, col);
            if (!interactive) continue;
            ImGui.SetCursorScreenPos(cpos - new Vector2(gap / 2, 7 * s));
            if (ImGui.InvisibleButton($"##dot{i}", new Vector2(gap, 14 * s))) page = i;
            if (ImGui.IsItemHovered()) ImGui.SetTooltip(i == libPage ? "All apps" : $"Page {i + 1}");
        }
    }

    private void DrawTile(ImDrawListPtr dl, IPhoneApp app, Vector2 tMin, float tile, float s, bool interactive, bool label,
        bool removable, int seed, double now, Vector2 mouse, bool library = false, bool hidden = false)
    {
        var id = (library ? "lib_" : "") + app.Id;
        var draw = tMin;
        if (editing && !library && !ReduceMotionNow)
            draw += new Vector2(MathF.Sin((float)now * 17 + seed * 1.7f) * 0.9f * s, MathF.Cos((float)now * 13 + seed) * 0.7f * s);
        if (!library) tileRects[app.Id] = (tMin, tile);

        var minusC = draw + new Vector2(2 * s, 2 * s);
        var hovered = false;
        var held = false;
        if (interactive)
        {
            // The "-" badge goes first so it wins the click over the tile under it.
            if (editing && removable)
            {
                ImGui.SetCursorScreenPos(minusC - new Vector2(9 * s));
                if (ImGui.InvisibleButton($"##hide_{id}", new Vector2(18 * s)))
                {
                    pendingHide = app.Id; // applied after drawing, so the page list isn't changed mid-loop
                    return;
                }
                if (ImGui.IsItemHovered()) ImGui.SetTooltip("Hide from home (it stays in All apps)");
            }
            ImGui.SetCursorScreenPos(tMin);
            var clicked = ImGui.InvisibleButton($"##tile_{id}", new Vector2(tile));
            hovered = ImGui.IsItemHovered();
            held = ImGui.IsItemActive();
            if (ImGui.IsItemActivated()) { pressId = id; pressTime = now; pressPos = mouse; suppressClick = false; }
            if (held && pressId == id)
            {
                var moved = Vector2.Distance(mouse, pressPos) > 6 * s;
                if (!editing && !moved && now - pressTime > LongPress && !library) { editing = true; suppressClick = true; }
                if (editing && moved && dragId == null && !library) dragId = app.Id;
            }
            if (clicked && !suppressClick && dragId == null)
            {
                if (!editing) OpenApp(app);
                else if (library && hidden)
                {
                    plugin.Config.HiddenApps.Remove(app.Id);
                    PlaceInFirstFree(app.Id);
                    plugin.Config.Save();
                }
            }
        }

        var alpha = animApp == app || dragId == app.Id && !library ? 0.25f : hidden ? 0.4f : 1f;
        dl.AddRectFilled(draw + new Vector2(0, 3 * s), draw + new Vector2(tile, tile + 3 * s), PhoneUi.U32(new Vector4(0, 0, 0, 0.25f * alpha)), tile * 0.24f);
        PhoneUi.AppTile(dl, draw, tile, app.Accent, app.Icon, alpha, hovered, held && !editing);

        if (app.External)
        {
            var mc = new Vector2(draw.X + 3 * s, draw.Y + tile - 3 * s);
            dl.AddCircleFilled(mc, 7 * s, PhoneUi.U32(new Vector4(0.1f, 0.1f, 0.12f, 0.95f * alpha)));
            PhoneUi.IconCentered(dl, FontAwesomeIcon.Link, mc, 8 * s, PhoneUi.U32(PhoneUi.WithAlpha(Vector4.One, alpha)));
        }
        if (app.Badge is { Length: > 0 } badge && !editing)
        {
            var bc = new Vector2(draw.X + tile - 2 * s, draw.Y + 2 * s);
            var bsz = 12.5f * s;
            var br = Math.Max(9 * s, ImGui.CalcTextSize(badge).X * (bsz / ImGui.GetFontSize()) / 2 + 5 * s);
            dl.AddCircleFilled(bc, br, PhoneUi.U32(new Vector4(0.92f, 0.22f, 0.26f, 1f)));
            PhoneUi.TextCentered(dl, badge, bc, bsz, PhoneUi.U32(Vector4.One));
        }
        if (editing && removable && dragId != app.Id)
        {
            dl.AddCircleFilled(minusC, 8 * s, PhoneUi.U32(new Vector4(0.2f, 0.2f, 0.24f, 0.95f)));
            dl.AddLine(minusC - new Vector2(4 * s, 0), minusC + new Vector2(4 * s, 0), PhoneUi.U32(Vector4.One), 1.8f * s);
        }
        if (editing && library && hidden)
        {
            var pc = draw + new Vector2(tile - 2 * s, 2 * s);
            dl.AddCircleFilled(pc, 8 * s, PhoneUi.U32(new Vector4(0.25f, 0.65f, 0.35f, 1f)));
            dl.AddLine(pc - new Vector2(4 * s, 0), pc + new Vector2(4 * s, 0), PhoneUi.U32(Vector4.One), 1.8f * s);
            dl.AddLine(pc - new Vector2(0, 4 * s), pc + new Vector2(0, 4 * s), PhoneUi.U32(Vector4.One), 1.8f * s);
        }
        if (label)
        {
            var ls = Math.Min(13f * s, tile * 0.26f + 2 * s);
            var lc = new Vector2(draw.X + tile / 2, draw.Y + tile + 5 * s + ls / 2);
            var text = PhoneUi.Ellipsize(app.Name, tile + 18 * s);
            PhoneUi.TextCentered(dl, text, lc + new Vector2(0, 1 * s), ls, PhoneUi.U32(new Vector4(0, 0, 0, 0.5f * alpha)));
            PhoneUi.TextCentered(dl, text, lc, ls, PhoneUi.U32(PhoneUi.WithAlpha(Vector4.One, alpha)));
        }
    }

    private bool ReduceMotionNow => plugin.Config.ReduceMotion;

    private void HandleHomeInput(ImDrawListPtr dl, Dictionary<string, IPhoneApp> byId, Vector2 min, Vector2 max, float s, int libPage, double now, Vector2 mouse)
    {
        if (ImGui.IsMouseReleased(ImGuiMouseButton.Left)) pressId = null;

        // Dragging a tile in edit mode.
        if (dragId != null)
        {
            if (!byId.TryGetValue(dragId, out var app)) { dragId = null; return; }
            // Hold at the left / right edge to go to the next page.
            var dir = mouse.X < min.X + 14 * s ? -1 : mouse.X > max.X - 14 * s ? 1 : 0;
            if (dir != 0 && page + dir >= 0 && page + dir < libPage)
            {
                if (edgeSince < 0) edgeSince = now;
                else if (now - edgeSince > 0.6) { page += dir; edgeSince = now; }
            }
            else edgeSince = -1;

            if (ImGui.IsMouseReleased(ImGuiMouseButton.Left) || !ImGui.IsMouseDown(ImGuiMouseButton.Left))
            {
                Drop(dragId, mouse, s);
                dragId = null;
                edgeSince = -1;
                return;
            }
            var t = 58 * s;
            var at = mouse - new Vector2(t / 2);
            var fg = ImGui.GetForegroundDrawList();
            fg.AddRectFilled(at + new Vector2(0, 5 * s), at + new Vector2(t, t + 5 * s), PhoneUi.U32(new Vector4(0, 0, 0, 0.3f)), t * 0.24f);
            PhoneUi.AppTile(fg, at, t, app.Accent, app.Icon);
            return;
        }

        // Swipe between pages like a phone: the page follows the mouse and snaps (a quick flick is enough).
        // Starts on empty space, or on a tile you drag sideways. Tap empty space to leave edit mode; the wheel pages too.
        var width = max.X - min.X;
        var inArea = mouse.X >= swipeMin.X && mouse.X <= swipeMax.X && mouse.Y >= swipeMin.Y && mouse.Y <= swipeMax.Y;
        if (inArea && !swiping && ImGui.IsWindowHovered() && ImGui.GetIO().MouseWheel is var wheel && wheel != 0)
            page = Math.Clamp(page - Math.Sign(wheel), 0, libPage);
        if (ImGui.IsMouseClicked(ImGuiMouseButton.Left) && inArea && ImGui.IsWindowHovered() && !ImGui.IsAnyItemHovered())
        {
            swipeStart = mouse;
            swipeStartPage = page;
        }
        if (swipeStart == null && !editing && pressId != null && ImGui.IsMouseDown(ImGuiMouseButton.Left)
            && Math.Abs(mouse.X - pressPos.X) > 10 * s)
        {
            swipeStart = pressPos;
            swipeStartPage = page;
            suppressClick = true;
        }
        if (swipeStart is { } st)
        {
            var dx = mouse.X - st.X;
            if (ImGui.IsMouseDown(ImGuiMouseButton.Left))
            {
                if (!swiping && Math.Abs(dx) > 6 * s) swiping = true;
                if (swiping)
                {
                    var pos = swipeStartPage - dx / width;
                    if (pos < 0) pos *= 0.3f;                                   // rubber band at the ends
                    else if (pos > libPage) pos = libPage + (pos - libPage) * 0.3f;
                    pagePos = pos;
                }
            }
            else
            {
                if (swiping)
                {
                    var flick = ImGui.GetIO().MouseDelta.X;
                    var target = swipeStartPage;
                    if (dx < -width * 0.18f || flick < -10 * s) target++;
                    else if (dx > width * 0.18f || flick > 10 * s) target--;
                    page = Math.Clamp(target, 0, libPage);
                    swiping = false;
                }
                else if (editing) ExitEdit();
                swipeStart = null;
            }
        }
    }

    private void Drop(string id, Vector2 mouse, float s)
    {
        var c = plugin.Config;
        var inDock = mouse.X >= dockMin.X && mouse.X <= dockMax.X && mouse.Y >= dockMin.Y - 6 * s && mouse.Y <= dockMax.Y + 6 * s;
        if (inDock)
        {
            var fromDock = c.Dock.Contains(id);
            var slots = Math.Clamp(c.Dock.Count + (fromDock ? 0 : 1), 1, DockCap);
            var slot = Math.Clamp((int)((mouse.X - dockMin.X) / ((dockMax.X - dockMin.X) / slots)), 0, slots - 1);
            var (src, srcIndex) = TakeOut(id);
            if (c.Dock.Count >= DockCap)
            {
                // Full dock: swap with the app in that slot, which goes where this one came from.
                var displaced = c.Dock[slot];
                c.Dock[slot] = id;
                if (src != null && src != c.Dock) src.Insert(Math.Min(srcIndex, src.Count), displaced);
                else PlaceInFirstFree(displaced);
            }
            else c.Dock.Insert(Math.Min(slot, c.Dock.Count), id);
            c.Save();
            return;
        }
        if (!gridShown || mouse.Y < gridOrigin.Y - 10 * s || mouse.Y > dockMin.Y) return; // dropped nowhere: stays put
        var col = Math.Clamp((int)((mouse.X - gridOrigin.X) / gridCellW), 0, Columns - 1);
        var row = Math.Max(0, (int)((mouse.Y - gridOrigin.Y) / gridCellH));
        var cell = row * Columns + col;
        while (c.HomePages.Count <= page) c.HomePages.Add(new List<string>());
        var list = c.HomePages[page];
        var index = cell < gridVisible.Count ? gridVisible[cell] : list.Count;
        var (from, fromIndex) = TakeOut(id);
        if (from == list && fromIndex < index) index--;
        list.Insert(Math.Clamp(index, 0, list.Count), id);
        Cascade(page);
        c.Save();
    }

    // ---- lock switch (left edge) and resize grip ----------------------------------------------------

    private void DrawLockButton(ImDrawListPtr dl, Vector2 p, Vector2 size, float s, bool mini)
    {
        var locked = plugin.Config.PositionLocked;
        var top = mini ? p.Y + size.Y * 0.28f : p.Y + 120 * s;
        var h = mini ? size.Y * 0.12f : 34 * s;
        var edge = p.X;
        ImGui.SetCursorScreenPos(new Vector2(edge - SideRoom * s, top - 4 * s));
        if (ImGui.InvisibleButton("##lock", new Vector2((SideRoom + 2) * s, h + 8 * s)))
        {
            plugin.Config.PositionLocked = !locked;
            plugin.Config.Save();
            plugin.Notifications.Push(null, locked ? "Unlocked" : "Position locked",
                locked ? "Drag the frame to move, the corner to resize." : "The phone stays put until you flip the switch again.");
        }
        var hovered = ImGui.IsItemHovered();
        sideControlHovered = hovered;
        if (hovered) ImGui.SetTooltip(locked ? "Locked: click to let the phone move and resize" : "Click to lock the phone's place and size");
        var depth = (mini ? 3f : 4f) * s;
        var min = new Vector2(edge - depth, top);
        var max = new Vector2(edge + 2 * s, top + h);
        var r = Math.Min(depth, 3 * s);
        var col = hovered ? new Vector4(0.50f, 0.51f, 0.57f, 1) : new Vector4(0.40f, 0.41f, 0.46f, 1);
        dl.AddRectFilled(min - new Vector2(1 * s, -1 * s), max - new Vector2(1 * s, -1 * s), PhoneUi.U32(new Vector4(0, 0, 0, 0.35f)), r);
        dl.AddRectFilled(min, max, PhoneUi.U32(col), r);
        dl.AddLine(new Vector2(min.X + 1.2f * s, top + r), new Vector2(min.X + 1.2f * s, max.Y - r), PhoneUi.U32(new Vector4(1, 1, 1, 0.28f)), 1f * s);
        // The switch's little coloured window: orange when locked, like a mute switch.
        var knobH = h * 0.38f;
        var ky = locked ? top + h * 0.12f : top + h - h * 0.12f - knobH;
        dl.AddRectFilled(new Vector2(min.X + 0.8f * s, ky), new Vector2(edge, ky + knobH),
            PhoneUi.U32(locked ? new Vector4(1f, 0.55f, 0.15f, 1) : new Vector4(0.22f, 0.23f, 0.27f, 1)), 1.5f * s);
    }

    private void DrawResizeGrip(ImDrawListPtr dl, Vector2 p, Vector2 size, float s, bool mini)
    {
        if (plugin.Config.PositionLocked && !resizing) return;
        var lockHovered = sideControlHovered;
        var g = (mini ? 10 : 14) * s;
        var corner = p + size - new Vector2((mini ? 7 : 16) * s);
        var gMin = corner - new Vector2(g);
        ImGui.SetCursorScreenPos(gMin);
        ImGui.InvisibleButton("##resize", new Vector2(g));
        var hovered = ImGui.IsItemHovered();
        var active = ImGui.IsItemActive();
        sideControlHovered = lockHovered || hovered || active;
        var mouse = ImGui.GetMousePos();
        if (ImGui.IsItemActivated())
        {
            resizing = true;
            resizeStartScale = mini ? MS : S;
            resizeFontScale = S;
            resizeStartMouse = mouse;
            resizeStartSize = size;
        }
        if (active && resizing)
        {
            var d = mouse - resizeStartMouse;
            var f = ((resizeStartSize.X + d.X) / resizeStartSize.X + (resizeStartSize.Y + d.Y) / resizeStartSize.Y) / 2;
            var ns = MathF.Round(Math.Clamp(resizeStartScale * f, MinScale, MaxScale) / 0.05f) * 0.05f;
            if (mini) plugin.Config.MiniScale = ns; else plugin.Config.Scale = ns;
            ImGui.SetTooltip($"{ns:0.00}x");
        }
        else if (resizing && !active)
        {
            resizing = false;
            plugin.Config.Save();
        }
        else if (hovered) ImGui.SetTooltip("Drag to resize");
        if (hovered || active) ImGui.SetMouseCursor(ImGuiMouseCursor.ResizeNwse);
        var col = PhoneUi.U32(new Vector4(1, 1, 1, hovered || active ? 0.75f : 0.3f));
        for (var i = 1; i <= 3; i++)
        {
            var o = g * i / 4f;
            dl.AddLine(corner - new Vector2(o, 0), corner - new Vector2(0, o), col, 1.4f * s);
        }
    }
}
