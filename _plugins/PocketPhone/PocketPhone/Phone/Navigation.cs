using System;
using System.Linq;
using System.Numerics;
using Dalamud.Game.Text.SeStringHandling.Payloads;
using FFXIVClientStructs.FFXIV.Client.Game.UI;
using Lumina.Excel.Sheets;

namespace PocketPhone.Phone;

/// <summary>
/// Shared "go somewhere" helpers for apps: flag a spot on the map, walk there with vnavmesh,
/// or teleport to the nearest aetheryte (through Lifestream when it is loaded).
/// Only the map flag touches the game by itself; walking and teleporting happen when the user presses a button.
/// </summary>
public static class Navigation
{
    private static double lastCheck = -10;
    private static bool walkReady;
    private static bool lifestream;

    /// <summary>Opens the map with a flag at a world position.</summary>
    public static void Flag(uint territory, uint map, Vector3 world)
    {
        try { Plugin.GameGui.OpenMapWithMapLink(territory, map, world); }
        catch (Exception e) { Plugin.Log.Warning(e, "Could not open the map"); }
    }

    /// <summary>Opens the map with a flag at map coordinates (the X/Y the game shows).</summary>
    public static void FlagMapCoords(uint territory, uint map, float x, float y)
    {
        try { Plugin.GameGui.OpenMapWithMapLink(new MapLinkPayload(territory, map, x, y)); }
        catch (Exception e) { Plugin.Log.Warning(e, "Could not open the map"); }
    }

    /// <summary>World position to the map X/Y the game shows.</summary>
    public static Vector2 ToMapCoords(Vector3 world, uint mapId)
    {
        if (!Plugin.DataManager.GetExcelSheet<Lumina.Excel.Sheets.Map>().TryGetRow(mapId, out var map)) return Vector2.Zero;
        return Dalamud.Utility.MapUtil.WorldToMap(new Vector2(world.X, world.Z), map);
    }

    private static void Refresh()
    {
        var now = Environment.TickCount64 / 1000.0;
        if (now - lastCheck < 1.0) return;
        lastCheck = now;
        try { walkReady = Plugin.PluginInterface.GetIpcSubscriber<bool>("vnavmesh.Nav.IsReady").InvokeFunc(); }
        catch { walkReady = false; }
        lifestream = Plugin.PluginInterface.InstalledPlugins.Any(p => p.InternalName == "Lifestream" && p.IsLoaded);
    }

    /// <summary>True when vnavmesh is loaded and has a mesh for this zone.</summary>
    public static bool CanWalk { get { Refresh(); return walkReady; } }

    /// <summary>Asks vnavmesh to walk (or fly) to a world position in the current zone.</summary>
    public static bool WalkTo(Vector3 world, bool fly = false)
    {
        try { return Plugin.PluginInterface.GetIpcSubscriber<Vector3, bool, bool>("vnavmesh.SimpleMove.PathfindAndMoveTo").InvokeFunc(world, fly); }
        catch (Exception e) { Plugin.Log.Warning(e, "vnavmesh walk failed"); return false; }
    }

    public static bool HasLifestream { get { Refresh(); return lifestream; } }

    /// <summary>Teleports to an aetheryte: through Lifestream when it is loaded, otherwise the game's own teleport.</summary>
    public static unsafe bool Teleport(uint aetheryteId)
    {
        if (HasLifestream)
        {
            try
            {
                if (Plugin.PluginInterface.GetIpcSubscriber<uint, byte, bool>("Lifestream.Teleport").InvokeFunc(aetheryteId, 0))
                    return true;
            }
            catch (Exception e) { Plugin.Log.Debug(e, "Lifestream teleport not available, using the game's teleport"); }
        }
        try
        {
            var telepo = Telepo.Instance();
            return telepo != null && telepo->Teleport(aetheryteId, 0);
        }
        catch (Exception e) { Plugin.Log.Warning(e, "Teleport failed"); return false; }
    }

    /// <summary>The aetheryte in a zone closest to a world position, if the zone has one (from the zone map's markers).</summary>
    public static (uint Id, string Name)? NearestAetheryte(uint territory, Vector3 world)
    {
        var data = Plugin.DataManager;
        if (!data.GetExcelSheet<TerritoryType>().TryGetRow(territory, out var terr) || terr.Map.ValueNullable is not { } map) return null;
        if (!data.GetSubrowExcelSheet<MapMarker>().TryGetRow(map.MapMarkerRange, out var markers)) return null;
        var scale = map.SizeFactor / 100f;
        var aetherytes = data.GetExcelSheet<Aetheryte>();
        (uint, string)? best = null;
        var bestD = float.MaxValue;
        foreach (var m in markers)
        {
            if (m.DataType != 3 || !aetherytes.TryGetRow(m.DataKey.RowId, out var a) || !a.IsAetheryte) continue;
            // Marker X/Y are map-texture pixels (2048 wide); turn them back into world X/Z.
            var wx = (m.X - 1024f) / scale - map.OffsetX;
            var wz = (m.Y - 1024f) / scale - map.OffsetY;
            var d = Vector2.Distance(new Vector2(wx, wz), new Vector2(world.X, world.Z));
            if (d >= bestD) continue;
            bestD = d;
            best = (a.RowId, a.PlaceName.ValueNullable?.Name.ExtractText() ?? "Aetheryte");
        }
        return best;
    }

    /// <summary>The local player's position, or null when not logged in.</summary>
    public static Vector3? PlayerPosition => Plugin.ObjectTable.LocalPlayer?.Position;
}
