using System;
using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface;
using Dalamud.Plugin.Ipc;

namespace PocketPhone.Phone;

/// <summary>
/// An app tile that belongs to another plugin. PocketPhone draws the frame; the other plugin draws the
/// content through its own call gate "&lt;id&gt;.PocketPhone.Draw" (x, y, width, height, scale).
/// </summary>
public sealed class ExternalApp : IPhoneApp
{
    private readonly ICallGateSubscriber<float, float, float, float, float, object> draw;
    private readonly ICallGateSubscriber<float, float, float, float, float, object> drawWidget;

    public ExternalApp(string id, string name, FontAwesomeIcon icon, Vector4 accent)
    {
        Id = id;
        Name = name;
        Icon = icon;
        Accent = accent;
        draw = Plugin.PluginInterface.GetIpcSubscriber<float, float, float, float, float, object>($"{id}.PocketPhone.Draw");
        drawWidget = Plugin.PluginInterface.GetIpcSubscriber<float, float, float, float, float, object>($"{id}.PocketPhone.DrawWidget");
    }

    public string Id { get; }
    public string Name { get; set; }
    public FontAwesomeIcon Icon { get; set; }
    public Vector4 Accent { get; set; }
    public string? Badge { get; set; }
    public bool External => true;

    /// <summary>Height of the home-screen widget in unscaled pixels, or 0 for none.</summary>
    public float WidgetHeight { get; set; }

    /// <summary>False once the owning plugin has gone away (its draw gate is gone).</summary>
    public bool Alive
    {
        get
        {
            try { return draw.HasAction; }
            catch { return false; }
        }
    }

    private string error = string.Empty;

    public void Draw(AppRect rect)
    {
        if (!Alive)
        {
            ImGui.TextColored(PhoneUi.TextDim, $"{Name} is not running.");
            return;
        }
        try
        {
            draw.InvokeAction(rect.Min.X, rect.Min.Y, rect.Size.X, rect.Size.Y, PhoneUi.Scale);
            error = string.Empty;
        }
        catch (Exception e)
        {
            if (error.Length == 0) Plugin.Log.Warning(e, $"{Id}: external app draw failed");
            error = "This app hit a problem while drawing.";
        }
        if (error.Length > 0) ImGui.TextColored(PhoneUi.Danger, error);
    }

    /// <summary>Draws the widget in the given box. Returns false if the owner could not draw it.</summary>
    public bool DrawWidget(Vector2 min, Vector2 size)
    {
        try
        {
            if (!drawWidget.HasAction) return false;
            drawWidget.InvokeAction(min.X, min.Y, size.X, size.Y, PhoneUi.Scale);
            return true;
        }
        catch (Exception e)
        {
            Plugin.Log.Debug(e, $"{Id}: external widget draw failed");
            return false;
        }
    }
}

/// <summary>
/// PocketPhone's public IPC (API version 1). Other plugins can post banners, set tile badges,
/// add their own app and home-screen widget, and open apps. See the README.
/// </summary>
public sealed class PhoneIpc : IDisposable
{
    public const int Version = 1;

    private readonly Plugin plugin;
    private readonly Dictionary<string, ExternalApp> apps = new(StringComparer.OrdinalIgnoreCase);

    private readonly ICallGateProvider<int> apiVersion;
    private readonly ICallGateProvider<object> ready;
    private readonly ICallGateProvider<object> disposed;
    private readonly ICallGateProvider<string, string, string, bool> notify;
    private readonly ICallGateProvider<string, string, bool> setBadge;
    private readonly ICallGateProvider<string, string, string, uint, bool> registerApp;
    private readonly ICallGateProvider<string, bool> unregisterApp;
    private readonly ICallGateProvider<string, float, bool> registerWidget;
    private readonly ICallGateProvider<string, bool> unregisterWidget;
    private readonly ICallGateProvider<string, bool> openApp;
    private readonly ICallGateProvider<bool> isOpen;

    public IEnumerable<ExternalApp> Apps => apps.Values;

    public PhoneIpc(Plugin plugin)
    {
        this.plugin = plugin;
        var pi = Plugin.PluginInterface;
        apiVersion = pi.GetIpcProvider<int>("PocketPhone.ApiVersion");
        ready = pi.GetIpcProvider<object>("PocketPhone.Ready");
        disposed = pi.GetIpcProvider<object>("PocketPhone.Disposed");
        notify = pi.GetIpcProvider<string, string, string, bool>("PocketPhone.Notify");
        setBadge = pi.GetIpcProvider<string, string, bool>("PocketPhone.SetBadge");
        registerApp = pi.GetIpcProvider<string, string, string, uint, bool>("PocketPhone.RegisterApp");
        unregisterApp = pi.GetIpcProvider<string, bool>("PocketPhone.UnregisterApp");
        registerWidget = pi.GetIpcProvider<string, float, bool>("PocketPhone.RegisterWidget");
        unregisterWidget = pi.GetIpcProvider<string, bool>("PocketPhone.UnregisterWidget");
        openApp = pi.GetIpcProvider<string, bool>("PocketPhone.OpenApp");
        isOpen = pi.GetIpcProvider<bool>("PocketPhone.IsOpen");

        apiVersion.RegisterFunc(() => Version);
        notify.RegisterFunc(Notify);
        setBadge.RegisterFunc(SetBadge);
        registerApp.RegisterFunc(RegisterApp);
        unregisterApp.RegisterFunc(id => apps.Remove(Clean(id)));
        registerWidget.RegisterFunc((id, h) =>
        {
            if (!apps.TryGetValue(Clean(id), out var a)) return false;
            a.WidgetHeight = Math.Clamp(h, 30, 200);
            return true;
        });
        unregisterWidget.RegisterFunc(id =>
        {
            if (!apps.TryGetValue(Clean(id), out var a)) return false;
            a.WidgetHeight = 0;
            return true;
        });
        openApp.RegisterFunc(id =>
        {
            var app = plugin.Apps.Find(id);
            if (app == null) return false;
            plugin.ShowApp(app);
            return true;
        });
        isOpen.RegisterFunc(() => plugin.PhoneOpen);

        // Tell plugins that loaded before us that the phone is here.
        try { ready.SendMessage(); }
        catch (Exception e) { Plugin.Log.Debug(e, "PocketPhone.Ready failed"); }
    }

    private static string Clean(string id) => (id ?? string.Empty).Trim();

    private static bool ValidId(string id) =>
        id.Length is > 0 and <= 40 && id.All(c => char.IsLetterOrDigit(c) || c is '_' or '-' or '.');

    private static string Short(string? s, int max)
    {
        s = (s ?? string.Empty).Replace('\n', ' ').Replace('\r', ' ').Trim();
        return s.Length > max ? s[..max] : s;
    }

    private bool Notify(string source, string title, string body)
    {
        title = Short(title, 80);
        if (title.Length == 0) return false;
        body = Short(body, 200);
        var app = plugin.Apps.Find(Clean(source));
        if (app == null && !string.IsNullOrWhiteSpace(source))
            body = body.Length > 0 ? $"{Short(source, 30)}: {body}" : Short(source, 30);
        plugin.Notifications.Push(app, title, body);
        return true;
    }

    private bool SetBadge(string id, string badge)
    {
        if (!apps.TryGetValue(Clean(id), out var a)) return false;
        badge = Short(badge, 3);
        a.Badge = badge.Length > 0 ? badge : null;
        return true;
    }

    private bool RegisterApp(string id, string name, string icon, uint rgba)
    {
        id = Clean(id);
        if (!ValidId(id)) return false;
        // Built-in apps keep their ids.
        if (plugin.Apps.BuiltIn.Any(a => a.Id.Equals(id, StringComparison.OrdinalIgnoreCase))) return false;
        if (!Enum.TryParse<FontAwesomeIcon>(icon, true, out var fa)) fa = FontAwesomeIcon.PuzzlePiece;
        var accent = new Vector4(((rgba >> 24) & 0xFF) / 255f, ((rgba >> 16) & 0xFF) / 255f, ((rgba >> 8) & 0xFF) / 255f, 1f);
        name = Short(name, 16);
        if (name.Length == 0) name = id;
        if (apps.TryGetValue(id, out var existing))
        {
            existing.Name = name;
            existing.Icon = fa;
            existing.Accent = accent;
        }
        else
        {
            apps[id] = new ExternalApp(id, name, fa, accent);
        }
        return true;
    }

    private DateTime nextCheck = DateTime.MinValue;

    /// <summary>Drops apps whose plugin has gone away. Call every frame (cheap).</summary>
    public void Update()
    {
        if (DateTime.Now < nextCheck) return;
        nextCheck = DateTime.Now.AddSeconds(2);
        foreach (var id in apps.Where(kv => !kv.Value.Alive).Select(kv => kv.Key).ToList())
        {
            if (plugin.CurrentApp == apps[id]) plugin.CloseCurrentApp();
            apps.Remove(id);
        }
    }

    public void Dispose()
    {
        try { disposed.SendMessage(); }
        catch (Exception e) { Plugin.Log.Debug(e, "PocketPhone.Disposed failed"); }
        apiVersion.UnregisterFunc();
        notify.UnregisterFunc();
        setBadge.UnregisterFunc();
        registerApp.UnregisterFunc();
        unregisterApp.UnregisterFunc();
        registerWidget.UnregisterFunc();
        unregisterWidget.UnregisterFunc();
        openApp.UnregisterFunc();
        isOpen.UnregisterFunc();
        apps.Clear();
    }
}
