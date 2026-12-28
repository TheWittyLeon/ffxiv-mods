using System;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Threading.Tasks;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface.Textures;
using Dalamud.Interface.Textures.TextureWraps;

namespace PocketPhone.Phone;

/// <summary>
/// Look photos: grabbing the game frame around your character, and copying a picture from disk.
/// Pictures are always copied, cropped and shrunk into the plugin's own folder; originals are never touched.
/// </summary>
public static class LookPhotos
{
    public const int Width = 360;
    public const int Height = 480;
    public const float Aspect = (float)Width / Height;

    public static string PathOf(string file) => Path.Combine(LooksFile.Folder, file);

    private static Guid PngContainer() =>
        Plugin.TextureReadback.GetSupportedImageEncoderInfos()
            .First(e => e.Extensions.Any(x => x.Equals(".png", StringComparison.OrdinalIgnoreCase))).ContainerGuid;

    private static async Task<string> Save(IDalamudTextureWrap source, TextureModificationArgs crop, Guid lookId)
    {
        Directory.CreateDirectory(LooksFile.Folder);
        crop.NewWidth = Width;
        crop.NewHeight = Height;
        crop.MakeOpaque = true;
        using var small = await Plugin.TextureProvider.CreateFromExistingTextureAsync(source, crop, true);
        // A new name each time, so the phone never shows an old cached picture.
        var file = $"{lookId:N}_{DateTime.Now:yyyyMMddHHmmssfff}.png";
        await Plugin.TextureReadback.SaveToFileAsync(small, PngContainer(), PathOf(file), null, true);
        return file;
    }

    /// <summary>
    /// Takes a photo of the game frame (drawn before any plugin windows, so the phone is not in it),
    /// cropped to a portrait around your character. Call from the draw thread.
    /// </summary>
    public static Task<string> Capture(Guid lookId)
    {
        var vp = ImGui.GetMainViewport();
        var (uv0, uv1) = CropAroundPlayer(vp.Pos, vp.Size);
        var args = new ImGuiViewportTextureArgs { ViewportId = vp.ID, TakeBeforeImGuiRender = true, KeepTransparency = false };
        return Task.Run(async () =>
        {
            using var shot = await Plugin.TextureProvider.CreateFromImGuiViewportAsync(args);
            return await Save(shot, new TextureModificationArgs { Uv0 = uv0, Uv1 = uv1 }, lookId);
        });
    }

    private static (Vector2, Vector2) CropAroundPlayer(Vector2 vpPos, Vector2 vpSize)
    {
        // In GPose, the posed copy of you is the one on screen.
        var who = Plugin.ClientState.IsGPosing ? Plugin.ObjectTable[201] ?? Plugin.ObjectTable.LocalPlayer : Plugin.ObjectTable.LocalPlayer;
        Vector2 top, bottom;
        if (who != null
            && Plugin.GameGui.WorldToScreen(who.Position, out var feet)
            && Plugin.GameGui.WorldToScreen(who.Position + new Vector3(0, BodyHeight(who), 0), out var head)
            && feet.Y - head.Y > 20)
        {
            var h = feet.Y - head.Y;
            top = head - new Vector2(0, h * 0.10f);
            bottom = feet + new Vector2(0, h * 0.06f);
        }
        else
        {
            top = vpPos + new Vector2(vpSize.X / 2, vpSize.Y * 0.1f);
            bottom = vpPos + new Vector2(vpSize.X / 2, vpSize.Y * 0.9f);
        }

        var height = Math.Min(bottom.Y - top.Y, vpSize.Y);
        var width = Math.Min(height * Aspect, vpSize.X);
        height = width / Aspect;
        var cx = (top.X + bottom.X) / 2 - vpPos.X;
        var cy = (top.Y + bottom.Y) / 2 - vpPos.Y;
        var x0 = Math.Clamp(cx - width / 2, 0, vpSize.X - width);
        var y0 = Math.Clamp(cy - height / 2, 0, vpSize.Y - height);
        return (new Vector2(x0, y0) / vpSize, new Vector2(x0 + width, y0 + height) / vpSize);
    }

    private static float BodyHeight(Dalamud.Game.ClientState.Objects.Types.IGameObject who)
    {
        if (who is Dalamud.Game.ClientState.Objects.Types.ICharacter c)
        {
            return c.Customize[0] switch
            {
                3 => 1.05f, // Lalafell
                5 or 7 => 2.15f, // Roegadyn, Hrothgar
                _ => 1.8f,
            };
        }
        return 1.8f;
    }

    /// <summary>Copies the chosen part of a picture on disk (uv0..uv1) into a new look photo.</summary>
    public static Task<string> FromFile(string sourcePath, Vector2 uv0, Vector2 uv1, Guid lookId) =>
        Task.Run(async () =>
        {
            using var wrap = await Plugin.TextureProvider.GetFromFileAbsolute(sourcePath).RentAsync();
            return await Save(wrap, new TextureModificationArgs { Uv0 = uv0, Uv1 = uv1 }, lookId);
        });

    /// <summary>The game's screenshot folder (from the game's own settings file), or null.</summary>
    public static string? ScreenshotFolder()
    {
        var gameDocs = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments), "My Games", "FINAL FANTASY XIV - A Realm Reborn");
        try
        {
            var cfg = Path.Combine(gameDocs, "FFXIV.cfg");
            if (File.Exists(cfg))
            {
                foreach (var line in File.ReadLines(cfg))
                {
                    if (!line.StartsWith("ScreenShotDir", StringComparison.Ordinal)) continue;
                    var value = line["ScreenShotDir".Length..].Trim().Trim('"');
                    if (value.Length > 0 && Directory.Exists(value)) return value;
                }
            }
        }
        catch (Exception e)
        {
            Plugin.Log.Debug(e, "Looks: could not read the game's screenshot folder setting");
        }
        var fallback = Path.Combine(gameDocs, "screenshots");
        return Directory.Exists(fallback) ? fallback : null;
    }

    public static readonly string[] PictureExtensions = { ".png", ".jpg", ".jpeg", ".webp", ".bmp" };

    public static bool IsPicture(string path) =>
        PictureExtensions.Contains(Path.GetExtension(path), StringComparer.OrdinalIgnoreCase);

    /// <summary>Newest picture in the game's screenshot folder, or null.</summary>
    public static string? LatestScreenshot()
    {
        var dir = ScreenshotFolder();
        if (dir == null) return null;
        try
        {
            return new DirectoryInfo(dir).EnumerateFiles()
                .Where(f => IsPicture(f.Name))
                .OrderByDescending(f => f.LastWriteTimeUtc)
                .FirstOrDefault()?.FullName;
        }
        catch
        {
            return null;
        }
    }

    public static void Delete(string? file)
    {
        if (string.IsNullOrEmpty(file)) return;
        try
        {
            var p = PathOf(file);
            // Only ever delete our own photos, inside our own folder.
            if (Path.GetFullPath(p).StartsWith(Path.GetFullPath(LooksFile.Folder), StringComparison.OrdinalIgnoreCase) && File.Exists(p))
                File.Delete(p);
        }
        catch (Exception e)
        {
            Plugin.Log.Debug(e, "Looks: could not delete an old photo");
        }
    }
}
