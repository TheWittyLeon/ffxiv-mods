using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Game.ClientState.Objects.Enums;
using Dalamud.Game.ClientState.Objects.Types;

namespace DropBuddy.Windows;

/// <summary>Draws a marker over nearby mobs that drop something you are looking for.</summary>
public sealed class Overlay
{
    private readonly Plugin plugin;

    public Overlay(Plugin plugin) => this.plugin = plugin;

    /// <summary>Mob name ids to highlight: the farm list, the selected search item and the active farm targets.</summary>
    public HashSet<uint> Wanted()
    {
        var set = new HashSet<uint>(plugin.Farmer.TargetNames);
        foreach (var e in plugin.Config.FarmList.Where(e => e.Enabled))
            foreach (var m in plugin.Db.MobsForItem(e.ItemId)) set.Add(m.NameId);
        if (MainWindow.SelectedItem != 0)
            foreach (var m in plugin.Db.MobsForItem(MainWindow.SelectedItem)) set.Add(m.NameId);
        set.UnionWith(Pointed());
        return set;
    }

    /// <summary>Mobs you asked to find (marked, or an open kill goal): these also get an arrow when out of view.</summary>
    public HashSet<uint> Pointed()
    {
        var set = new HashSet<uint>(plugin.Config.MarkedMobs);
        foreach (var g in plugin.Config.MobGoals.Where(g => g.Enabled && g.Killed < g.Goal)) set.Add(g.NameId);
        return set;
    }

    public void Draw()
    {
        if (Plugin.GameGui.GameUiHidden) return;
        var player = Plugin.ObjectTable.LocalPlayer;
        if (player == null) return;
        // Marked mobs and kill goals always show; the rest only with "Circle wanted mobs" on.
        var wanted = plugin.Config.HighlightMobs ? Wanted() : Pointed();
        if (wanted.Count == 0) return;

        var pointed = Pointed();
        var dl = ImGui.GetForegroundDrawList();
        var vp = ImGui.GetMainViewport();
        var nearestOff = new Dictionary<uint, (IBattleNpc Mob, float Dist)>();
        var seenOnScreen = new HashSet<uint>();
        foreach (var o in Plugin.ObjectTable)
        {
            if (o is not IBattleNpc b || b.BattleNpcKind != BattleNpcSubKind.Combatant || b.IsDead || !wanted.Contains(b.NameId)) continue;
            var dist = Vector3.Distance(player.Position, b.Position);
            var marked = pointed.Contains(b.NameId);
            var onScreen = Plugin.GameGui.WorldToScreen(b.Position + new Vector3(0, 0.2f, 0), out var screen)
                           && screen.X >= vp.Pos.X && screen.Y >= vp.Pos.Y && screen.X <= vp.Pos.X + vp.Size.X && screen.Y <= vp.Pos.Y + vp.Size.Y;
            if (!onScreen)
            {
                if (marked && (!nearestOff.TryGetValue(b.NameId, out var n) || dist < n.Dist)) nearestOff[b.NameId] = (b, dist);
                continue;
            }
            if (marked) seenOnScreen.Add(b.NameId);
            var col = ImGui.GetColorU32(marked ? new Vector4(1f, 0.75f, 0.25f, 0.95f) : new Vector4(0.35f, 1f, 0.45f, 0.9f));
            dl.AddCircle(screen, marked ? 18f : 14f, col, 24, 3f);
            var label = $"{b.Name.TextValue} ({dist:0}y)";
            dl.AddText(screen + new Vector2(20, -8), col, label);
        }

        // Out of view: one arrow per marked mob type, at the screen edge, pointing the way to the closest one.
        if (!plugin.Config.EdgeArrows || nearestOff.Count == 0) return;
        if (!Plugin.GameGui.WorldToScreen(player.Position, out var me)) me = vp.Pos + vp.Size / 2;
        var center = vp.Pos + vp.Size / 2;
        var radius = new Vector2(vp.Size.X * 0.42f, vp.Size.Y * 0.40f);
        foreach (var (nameId, (mob, dist)) in nearestOff)
        {
            if (seenOnScreen.Contains(nameId)) continue;
            // Direction on screen: project a point 2 yalms from you towards the mob.
            var flat = mob.Position - player.Position;
            flat.Y = 0;
            if (flat.LengthSquared() < 0.01f) continue;
            if (!Plugin.GameGui.WorldToScreen(player.Position + Vector3.Normalize(flat) * 2f, out var step)) continue;
            var dir = step - me;
            if (dir.LengthSquared() < 0.0001f) continue;
            dir = Vector2.Normalize(dir);
            var tip = center + new Vector2(dir.X * radius.X, dir.Y * radius.Y);
            var col = ImGui.GetColorU32(new Vector4(1f, 0.75f, 0.25f, 0.95f));
            var side = new Vector2(-dir.Y, dir.X);
            dl.AddTriangleFilled(tip + dir * 14f, tip - dir * 8f + side * 10f, tip - dir * 8f - side * 10f, col);
            var text = $"{mob.Name.TextValue} {dist:0}y";
            var ts = ImGui.CalcTextSize(text);
            var at = tip - dir * 26f - ts / 2;
            dl.AddRectFilled(at - new Vector2(4, 2), at + ts + new Vector2(4, 2), ImGui.GetColorU32(new Vector4(0, 0, 0, 0.55f)), 4f);
            dl.AddText(at, col, text);
        }
    }
}
