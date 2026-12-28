using System;
using System.Collections.Generic;
using System.Numerics;
using Dalamud.Bindings.ImGui;
using Dalamud.Interface;
using PocketPhone.Phone;

namespace PocketPhone.Apps;

/// <summary>
/// Star Catcher: move the basket with the mouse (or A/D, arrow keys) to catch falling stars.
/// Gold stars are worth 5. Bombs cost a life. It speeds up as you score.
/// </summary>
public sealed class StarCatcherApp : PhoneApp
{
    public StarCatcherApp(Plugin plugin) : base(plugin) { }

    public override string Id => "stars";
    public override string Name => "Star Catcher";
    public override FontAwesomeIcon Icon => FontAwesomeIcon.Star;
    public override Vector4 Accent => new(0.40f, 0.45f, 0.98f, 1f);

    private enum Kind { Star, Gold, Bomb, Heart }
    private sealed class Drop
    {
        public Kind Kind;
        public Vector2 Pos;   // 0-1 of the play field
        public float Speed;   // field heights per second
        public float Spin;
    }
    private sealed class Pop
    {
        public Vector2 Pos;
        public string Text = string.Empty;
        public Vector4 Color;
        public float Age;
    }

    private enum State { Ready, Playing, Paused, Over }

    private State state = State.Ready;
    private readonly List<Drop> drops = new();
    private readonly List<Pop> pops = new();
    private readonly Random rng = new();
    private float basketX = 0.5f;
    private float spawnTimer;
    private float elapsed;
    private float hurtFlash;
    private int score;
    private int lives;
    private bool newBest;

    private const float BasketW = 0.2f;
    private const int MaxLives = 3;

    public override void OnClosed()
    {
        if (state == State.Playing) state = State.Paused;
    }

    private void Start()
    {
        drops.Clear();
        pops.Clear();
        score = 0;
        lives = MaxLives;
        elapsed = 0;
        spawnTimer = 0.5f;
        basketX = 0.5f;
        newBest = false;
        state = State.Playing;
    }

    private float Difficulty => 1f + elapsed / 45f + score / 120f;

    private void Spawn()
    {
        var roll = rng.NextDouble();
        var bombChance = Math.Min(0.35, 0.12 + elapsed / 300.0);
        var kind = roll < bombChance ? Kind.Bomb
            : roll < bombChance + 0.08 ? Kind.Gold
            : roll < bombChance + 0.095 && lives < MaxLives ? Kind.Heart
            : Kind.Star;
        drops.Add(new Drop
        {
            Kind = kind,
            Pos = new Vector2(0.06f + (float)rng.NextDouble() * 0.88f, -0.05f),
            Speed = (0.22f + (float)rng.NextDouble() * 0.12f) * Difficulty * (kind == Kind.Gold ? 1.25f : 1f),
            Spin = (float)rng.NextDouble() * 6f,
        });
    }

    private void Step(float dt, Vector2 fieldMin, Vector2 fieldSize)
    {
        elapsed += dt;
        hurtFlash = Math.Max(0, hurtFlash - dt * 2.5f);

        // Input: mouse over the field steers; keys nudge.
        var mouse = ImGui.GetMousePos();
        if (ImGui.IsWindowHovered() && mouse.X >= fieldMin.X && mouse.X <= fieldMin.X + fieldSize.X)
            basketX = (mouse.X - fieldMin.X) / fieldSize.X;
        var move = 0f;
        if (ImGui.IsKeyDown(ImGuiKey.LeftArrow) || ImGui.IsKeyDown(ImGuiKey.A)) move -= 1;
        if (ImGui.IsKeyDown(ImGuiKey.RightArrow) || ImGui.IsKeyDown(ImGuiKey.D)) move += 1;
        basketX = Math.Clamp(basketX + move * dt * 1.2f, BasketW / 2, 1 - BasketW / 2);

        spawnTimer -= dt;
        if (spawnTimer <= 0)
        {
            Spawn();
            spawnTimer = Math.Max(0.28f, 0.95f / Difficulty) * (0.7f + (float)rng.NextDouble() * 0.6f);
        }

        const float basketY = 0.9f;
        for (var i = drops.Count - 1; i >= 0; i--)
        {
            var d = drops[i];
            var prevY = d.Pos.Y;
            d.Pos.Y += d.Speed * dt;
            d.Spin += dt * 3;
            var caught = prevY < basketY && d.Pos.Y >= basketY - 0.02f && Math.Abs(d.Pos.X - basketX) < BasketW / 2 + 0.03f;
            if (caught)
            {
                drops.RemoveAt(i);
                switch (d.Kind)
                {
                    case Kind.Star: score += 1; AddPop(d.Pos, "+1", new Vector4(1f, 0.95f, 0.6f, 1)); break;
                    case Kind.Gold: score += 5; AddPop(d.Pos, "+5", new Vector4(1f, 0.8f, 0.2f, 1)); break;
                    case Kind.Heart: lives = Math.Min(MaxLives, lives + 1); AddPop(d.Pos, "+life", new Vector4(1f, 0.45f, 0.6f, 1)); break;
                    case Kind.Bomb: Hurt(d.Pos); break;
                }
                continue;
            }
            if (d.Pos.Y > 1.05f) drops.RemoveAt(i);
        }

        for (var i = pops.Count - 1; i >= 0; i--)
        {
            pops[i].Age += dt;
            if (pops[i].Age > 0.8f) pops.RemoveAt(i);
        }
    }

    private void AddPop(Vector2 pos, string text, Vector4 color) =>
        pops.Add(new Pop { Pos = pos, Text = text, Color = color });

    private void Hurt(Vector2 pos)
    {
        lives--;
        hurtFlash = 1f;
        AddPop(pos, "Ouch!", PhoneUi.Danger);
        if (lives > 0) return;
        state = State.Over;
        if (score > Plugin.Config.StarCatcherBest)
        {
            newBest = true;
            Plugin.Config.StarCatcherBest = score;
            Plugin.Config.Save();
            Plugin.Notifications.Push(this, "New best score!", $"You caught {score} points of stars.");
        }
    }

    public override void Draw(AppRect rect)
    {
        var s = PhoneUi.Scale;
        var dl = ImGui.GetWindowDrawList();
        var origin = ImGui.GetCursorScreenPos();
        var size = ImGui.GetContentRegionAvail();

        // HUD.
        var hudH = 28 * s;
        dl.AddText(origin + new Vector2(4 * s, 4 * s), PhoneUi.U32(Vector4.One), $"Score {score}");
        var best = $"Best {Math.Max(Plugin.Config.StarCatcherBest, score)}";
        var bw = ImGui.CalcTextSize(best).X;
        dl.AddText(new Vector2(origin.X + size.X / 2 - bw / 2, origin.Y + 4 * s), PhoneUi.U32(PhoneUi.TextDim), best);
        for (var i = 0; i < MaxLives; i++)
            PhoneUi.IconCentered(dl, FontAwesomeIcon.Heart, new Vector2(origin.X + size.X - 10 * s - i * 18 * s, origin.Y + 4 * s + ImGui.GetTextLineHeight() / 2),
                14 * s, PhoneUi.U32(i < lives || state == State.Ready ? new Vector4(1f, 0.35f, 0.5f, 1) : new Vector4(1, 1, 1, 0.15f)));

        // Field.
        var fMin = origin + new Vector2(0, hudH);
        var fSize = new Vector2(size.X, size.Y - hudH);
        var fMax = fMin + fSize;
        PhoneUi.RoundedGradient(dl, fMin, fMax, new Vector4(0.06f, 0.07f, 0.20f, 1), new Vector4(0.13f, 0.10f, 0.28f, 1), 14 * s);
        if (hurtFlash > 0) dl.AddRectFilled(fMin, fMax, PhoneUi.U32(PhoneUi.WithAlpha(PhoneUi.Danger, hurtFlash * 0.3f)), 14 * s);
        // Background twinkles.
        var t = (float)ImGui.GetTime();
        for (var i = 0; i < 24; i++)
        {
            var px = (i * 0.618f) % 1f;
            var py = (i * 0.377f + 0.13f) % 1f;
            var a = PhoneUi.ReduceMotion ? 0.3f : 0.15f + 0.2f * (0.5f + 0.5f * MathF.Sin(t * 1.7f + i));
            dl.AddCircleFilled(fMin + fSize * new Vector2(px, py), 1.2f * s, PhoneUi.U32(new Vector4(1, 1, 1, a)));
        }

        ImGui.SetCursorScreenPos(fMin);
        ImGui.InvisibleButton("##field", fSize);
        var clicked = ImGui.IsItemClicked();

        if (state == State.Playing)
        {
            Step(Math.Min(ImGui.GetIO().DeltaTime, 0.05f), fMin, fSize);
            if (ImGui.IsKeyPressed(ImGuiKey.P, false) || ImGui.IsKeyPressed(ImGuiKey.Space, false)) state = State.Paused;
        }

        dl.PushClipRect(fMin, fMax, true);
        var unit = fSize.X / 12f;
        foreach (var d in drops)
        {
            var c = fMin + fSize * d.Pos;
            switch (d.Kind)
            {
                case Kind.Star:
                    PhoneUi.Glow(dl, c, unit * 0.7f, new Vector4(1f, 0.95f, 0.6f, 1), 0.35f);
                    PhoneUi.IconCentered(dl, FontAwesomeIcon.Star, c, unit * 0.8f, PhoneUi.U32(new Vector4(1f, 0.95f, 0.65f, 1)));
                    break;
                case Kind.Gold:
                    PhoneUi.Glow(dl, c, unit, new Vector4(1f, 0.75f, 0.2f, 1), 0.5f);
                    PhoneUi.IconCentered(dl, FontAwesomeIcon.Star, c, unit * 1.05f, PhoneUi.U32(new Vector4(1f, 0.78f, 0.2f, 1)));
                    break;
                case Kind.Heart:
                    PhoneUi.IconCentered(dl, FontAwesomeIcon.Heart, c, unit * 0.8f, PhoneUi.U32(new Vector4(1f, 0.4f, 0.55f, 1)));
                    break;
                case Kind.Bomb:
                    PhoneUi.IconCentered(dl, FontAwesomeIcon.Bomb, c, unit * 0.85f, PhoneUi.U32(new Vector4(0.85f, 0.85f, 0.95f, 1)));
                    break;
            }
        }
        foreach (var p in pops)
        {
            var c = fMin + fSize * p.Pos - new Vector2(0, p.Age * 40 * s);
            PhoneUi.TextCentered(dl, p.Text, c, ImGui.GetFontSize() * 1.1f, PhoneUi.U32(PhoneUi.WithAlpha(p.Color, 1 - p.Age / 0.8f)));
        }

        // Basket.
        var bc = new Vector2(fMin.X + fSize.X * basketX, fMin.Y + fSize.Y * 0.9f);
        var half = fSize.X * BasketW / 2;
        dl.AddRectFilled(new Vector2(bc.X - half, bc.Y), new Vector2(bc.X + half, bc.Y + 12 * s), PhoneUi.U32(Accent), 6 * s);
        dl.AddRectFilled(new Vector2(bc.X - half, bc.Y), new Vector2(bc.X + half, bc.Y + 4 * s), PhoneUi.U32(Vector4.Lerp(Accent, Vector4.One, 0.4f)), 3 * s);
        dl.PopClipRect();

        // Overlays.
        var center = (fMin + fMax) / 2;
        var big = 30 * s;
        var fs = ImGui.GetFontSize();
        switch (state)
        {
            case State.Ready:
                PhoneUi.TextCentered(dl, "Star Catcher", center - new Vector2(0, 40 * s), big, PhoneUi.U32(Vector4.One));
                PhoneUi.TextCentered(dl, "Catch stars, dodge bombs.", center, fs, PhoneUi.U32(PhoneUi.TextDim));
                PhoneUi.TextCentered(dl, "Mouse, A/D or arrows to move.", center + new Vector2(0, fs * 1.4f), fs, PhoneUi.U32(PhoneUi.TextDim));
                PhoneUi.TextCentered(dl, "Click to start", center + new Vector2(0, fs * 3.4f), fs * 1.1f, PhoneUi.U32(Accent));
                if (clicked) Start();
                break;
            case State.Paused:
                dl.AddRectFilled(fMin, fMax, PhoneUi.U32(new Vector4(0, 0, 0, 0.45f)), 14 * s);
                PhoneUi.TextCentered(dl, "Paused", center, big, PhoneUi.U32(Vector4.One));
                PhoneUi.TextCentered(dl, "Click to carry on", center + new Vector2(0, 32 * s), fs, PhoneUi.U32(PhoneUi.TextDim));
                if (clicked) state = State.Playing;
                break;
            case State.Over:
                dl.AddRectFilled(fMin, fMax, PhoneUi.U32(new Vector4(0, 0, 0, 0.5f)), 14 * s);
                PhoneUi.TextCentered(dl, "Game over", center - new Vector2(0, 36 * s), big, PhoneUi.U32(Vector4.One));
                PhoneUi.TextCentered(dl, $"Score {score}", center, fs * 1.3f, PhoneUi.U32(newBest ? new Vector4(1f, 0.8f, 0.2f, 1) : Vector4.One));
                if (newBest) PhoneUi.TextCentered(dl, "New best!", center + new Vector2(0, fs * 1.6f), fs, PhoneUi.U32(new Vector4(1f, 0.8f, 0.2f, 1)));
                PhoneUi.TextCentered(dl, "Click to play again", center + new Vector2(0, fs * 3.4f), fs * 1.1f, PhoneUi.U32(Accent));
                if (clicked) Start();
                break;
        }
    }
}
