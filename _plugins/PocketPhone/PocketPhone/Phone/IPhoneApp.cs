using System.Numerics;
using Dalamud.Interface;

namespace PocketPhone.Phone;

/// <summary>The screen area an app may draw in, in screen coordinates.</summary>
public readonly record struct AppRect(Vector2 Min, Vector2 Size)
{
    public Vector2 Max => Min + Size;
}

/// <summary>
/// One app on the phone. To add an app: write a class implementing this
/// (or deriving from <see cref="PhoneApp"/>) and add one line to <see cref="AppRegistry"/>.
/// </summary>
public interface IPhoneApp
{
    /// <summary>Stable id, also used by "/pphone &lt;id&gt;". Lowercase, no spaces.</summary>
    string Id { get; }
    string Name { get; }
    FontAwesomeIcon Icon { get; }
    /// <summary>Tile and header colour (RGBA, 0-1).</summary>
    Vector4 Accent { get; }
    /// <summary>Optional badge on the home tile (e.g. a count); null for none.</summary>
    string? Badge => null;
    /// <summary>True for tiles added by another plugin or by the user (shortcuts).</summary>
    bool External => false;

    void OnOpened() { }
    void OnClosed() { }

    /// <summary>The app was removed in the Store: stop anything it started (it gets no more Update calls).</summary>
    void OnUninstalled() { }
    /// <summary>Called every frame, even while the phone is closed. Keep it cheap.</summary>
    void Update() { }
    /// <summary>Draw the app. The ImGui cursor is at rect.Min inside a child region of rect.Size.</summary>
    void Draw(AppRect rect);
}

/// <summary>Convenience base class holding a reference to the plugin.</summary>
public abstract class PhoneApp : IPhoneApp
{
    protected readonly Plugin Plugin;
    protected PhoneApp(Plugin plugin) => Plugin = plugin;

    public abstract string Id { get; }
    public abstract string Name { get; }
    public abstract FontAwesomeIcon Icon { get; }
    public abstract Vector4 Accent { get; }
    public virtual string? Badge => null;
    public virtual bool External => false;

    public virtual void OnOpened() { }
    public virtual void OnClosed() { }
    public virtual void OnUninstalled() { }
    public virtual void Update() { }
    public abstract void Draw(AppRect rect);
}

/// <summary>A built-in app that can show a small card on the home screen, under the clock.</summary>
public interface IHomeWidget
{
    /// <summary>Height in unscaled pixels; 0 hides the widget.</summary>
    float WidgetHeight { get; }
    void DrawWidget(Vector2 min, Vector2 size);
}
