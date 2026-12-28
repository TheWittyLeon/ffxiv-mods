using System;
using System.IO;
using Dalamud.Interface;
using Dalamud.Interface.ManagedFontAtlas;

namespace PocketPhone.Phone;

/// <summary>
/// Real fonts built at the sizes the phone needs, so text is sharp at any phone size instead of
/// being scaled up from the normal UI font.
/// </summary>
public sealed class PhoneFonts : IDisposable
{
    private const float LargePx = 72f;
    private static readonly string ThinFontPath = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Fonts), "segoeuil.ttf");

    /// <summary>Large default font for big numbers and headings (drawn downscaled).</summary>
    public IFontHandle Large { get; }
    /// <summary>Light-weight large font for clocks (Segoe UI Light if Windows has it).</summary>
    public IFontHandle Thin { get; }
    /// <summary>Body text at the current phone scale; null until built.</summary>
    public IFontHandle? Body { get; private set; }
    /// <summary>FontAwesome icons at the current phone scale; null until built.</summary>
    public IFontHandle? Icons { get; private set; }

    private float builtScale = -1;
    private IFontHandle? oldBody;
    private IFontHandle? oldIcons;

    private static IFontAtlas Atlas => Plugin.PluginInterface.UiBuilder.FontAtlas;

    public PhoneFonts()
    {
        Large = Atlas.NewDelegateFontHandle(e => e.OnPreBuild(tk => tk.AddDalamudDefaultFont(LargePx)));
        Thin = Atlas.NewDelegateFontHandle(e => e.OnPreBuild(tk =>
        {
            if (File.Exists(ThinFontPath))
            {
                try
                {
                    tk.AddFontFromFile(ThinFontPath, new SafeFontConfig { SizePx = LargePx });
                    return;
                }
                catch (Exception ex)
                {
                    Plugin.Log.Warning(ex, "Could not load Segoe UI Light; using the default font for clocks");
                }
            }
            tk.AddDalamudDefaultFont(LargePx);
        }));
    }

    /// <summary>
    /// Makes sure the body and icon fonts match the phone scale. Call outside any font push.
    /// The previous handles are kept one more rebuild so nothing pushed is ever disposed.
    /// </summary>
    public void EnsureScale(float scale)
    {
        if (Math.Abs(scale - builtScale) < 0.005f) return;
        builtScale = scale;
        oldBody?.Dispose();
        oldIcons?.Dispose();
        oldBody = Body;
        oldIcons = Icons;
        var px = UiBuilder.DefaultFontSizePx * scale;
        Body = Atlas.NewDelegateFontHandle(e => e.OnPreBuild(tk => tk.AddDalamudDefaultFont(px)));
        Icons = Atlas.NewDelegateFontHandle(e => e.OnPreBuild(tk => tk.AddFontAwesomeIconFont(new SafeFontConfig { SizePx = px })));
    }

    /// <summary>The body font if it is built, otherwise the previous one (still at the old size).</summary>
    public IFontHandle? ReadyBody => Body is { Available: true } ? Body : null;
    public IFontHandle? ReadyIcons => Icons is { Available: true } ? Icons : null;

    public void Dispose()
    {
        Large.Dispose();
        Thin.Dispose();
        Body?.Dispose();
        Icons?.Dispose();
        oldBody?.Dispose();
        oldIcons?.Dispose();
    }
}
