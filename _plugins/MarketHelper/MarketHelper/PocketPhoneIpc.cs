// PocketPhoneIpc.cs: drop this one file into your Dalamud plugin to talk to PocketPhone.
// Everything is optional: if PocketPhone isn't installed, every call quietly does nothing.
// PocketPhone API version 1.
using System;
using System.Numerics;
using Dalamud.Plugin;
using Dalamud.Plugin.Ipc;

namespace PocketPhoneApi;

public sealed class PocketPhoneIpc : IDisposable
{
    private readonly IDalamudPluginInterface pi;
    private readonly string appId;

    private readonly ICallGateSubscriber<int> apiVersion;
    private readonly ICallGateSubscriber<object> ready;
    private readonly ICallGateSubscriber<string, string, string, bool> notify;
    private readonly ICallGateSubscriber<string, string, bool> setBadge;
    private readonly ICallGateSubscriber<string, string, string, uint, bool> registerApp;
    private readonly ICallGateSubscriber<string, bool> unregisterApp;
    private readonly ICallGateSubscriber<string, float, bool> registerWidget;
    private readonly ICallGateSubscriber<string, bool> openApp;

    private ICallGateProvider<float, float, float, float, float, object>? drawGate;
    private ICallGateProvider<float, float, float, float, float, object>? widgetGate;

    private (string Name, string Icon, uint Rgba)? app;
    private float widgetHeight;
    private string badge = string.Empty;

    /// <param name="appId">Your app's id on the phone: letters, digits, '-', '_' or '.', e.g. "myplugin".</param>
    public PocketPhoneIpc(IDalamudPluginInterface pluginInterface, string appId)
    {
        pi = pluginInterface;
        this.appId = appId;
        apiVersion = pi.GetIpcSubscriber<int>("PocketPhone.ApiVersion");
        ready = pi.GetIpcSubscriber<object>("PocketPhone.Ready");
        notify = pi.GetIpcSubscriber<string, string, string, bool>("PocketPhone.Notify");
        setBadge = pi.GetIpcSubscriber<string, string, bool>("PocketPhone.SetBadge");
        registerApp = pi.GetIpcSubscriber<string, string, string, uint, bool>("PocketPhone.RegisterApp");
        unregisterApp = pi.GetIpcSubscriber<string, bool>("PocketPhone.UnregisterApp");
        registerWidget = pi.GetIpcSubscriber<string, float, bool>("PocketPhone.RegisterWidget");
        openApp = pi.GetIpcSubscriber<string, bool>("PocketPhone.OpenApp");
        // When PocketPhone loads (or reloads) after us, put our app back on the phone.
        ready.Subscribe(OnReady);
    }

    /// <summary>True when PocketPhone is loaded and speaks API version 1 or later.</summary>
    public bool Available
    {
        get
        {
            try { return apiVersion.InvokeFunc() >= 1; }
            catch { return false; }
        }
    }

    /// <summary>Shows a banner on the phone (and in chat if the phone is closed and the user wants that).</summary>
    public bool Notify(string title, string body = "") => Try(() => notify.InvokeFunc(appId, title, body));

    /// <summary>Sets the little red badge on your app's tile; empty clears it. Up to 3 characters.</summary>
    public bool SetBadge(string text)
    {
        badge = text ?? string.Empty;
        return Try(() => setBadge.InvokeFunc(appId, badge));
    }

    /// <summary>
    /// Adds your app tile. <paramref name="icon"/> is a Dalamud FontAwesomeIcon name (e.g. "Skull"),
    /// <paramref name="rgba"/> its colour as 0xRRGGBBAA. <paramref name="draw"/> draws the app's screen with
    /// ImGui: it gets the top-left corner, the size and the phone's scale, with the cursor already placed.
    /// </summary>
    public bool RegisterApp(string name, string icon, uint rgba, Action<Vector2, Vector2, float> draw)
    {
        drawGate ??= pi.GetIpcProvider<float, float, float, float, float, object>($"{appId}.PocketPhone.Draw");
        drawGate.UnregisterAction();
        drawGate.RegisterAction((x, y, w, h, s) => draw(new Vector2(x, y), new Vector2(w, h), s));
        app = (name, icon, rgba);
        return Reregister();
    }

    /// <summary>Adds a home-screen widget (call after RegisterApp). Height is in unscaled pixels (30-200).</summary>
    public bool RegisterWidget(float height, Action<Vector2, Vector2, float> draw)
    {
        widgetGate ??= pi.GetIpcProvider<float, float, float, float, float, object>($"{appId}.PocketPhone.DrawWidget");
        widgetGate.UnregisterAction();
        widgetGate.RegisterAction((x, y, w, h, s) => draw(new Vector2(x, y), new Vector2(w, h), s));
        widgetHeight = height;
        return Try(() => registerWidget.InvokeFunc(appId, height));
    }

    /// <summary>Opens the phone on your app.</summary>
    public bool OpenApp() => Try(() => openApp.InvokeFunc(appId));

    private void OnReady() => Reregister();

    private bool Reregister()
    {
        if (app is not { } a) return false;
        var ok = Try(() => registerApp.InvokeFunc(appId, a.Name, a.Icon, a.Rgba));
        if (ok && widgetHeight > 0) Try(() => registerWidget.InvokeFunc(appId, widgetHeight));
        if (ok && badge.Length > 0) Try(() => setBadge.InvokeFunc(appId, badge));
        return ok;
    }

    private static bool Try(Func<bool> call)
    {
        try { return call(); }
        catch { return false; }
    }

    public void Dispose()
    {
        try { ready.Unsubscribe(OnReady); } catch { /* PocketPhone not there */ }
        if (app != null) Try(() => unregisterApp.InvokeFunc(appId));
        drawGate?.UnregisterAction();
        widgetGate?.UnregisterAction();
    }
}
