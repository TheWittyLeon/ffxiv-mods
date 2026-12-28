using System;
using System.Collections.Generic;
using CraftPlanner.Planning;
using Dalamud.Plugin.Ipc;

namespace CraftPlanner.Links;

/// <summary>
/// Hands crafts to Artisan through its IPC, one recipe at a time, intermediates first.
/// Found in Artisan 5.0.4.0: "Artisan.CraftItem" (ushort recipeId, int amount) action and "Artisan.IsBusy" () -> bool.
/// Only ever started by the user's button press. Everything here runs on the framework thread.
/// </summary>
public sealed class ArtisanLink
{
    private enum Phase { Idle, WaitIdle, WaitStart, WaitDone }

    private readonly Plugin plugin;
    private readonly ICallGateSubscriber<ushort, int, object> craftItem;
    private readonly ICallGateSubscriber<bool> isBusy;

    private readonly Queue<CraftStep> queue = new();
    private Phase phase = Phase.Idle;
    private CraftStep? step;
    private DateTime phaseStarted;
    private DateTime idleSince;
    private DateTime nextTick = DateTime.MinValue;
    private DateTime nextProbe = DateTime.MinValue;
    private bool startRequested;
    private bool stopRequested;
    private string planTitle = string.Empty;
    private int stepIndex;
    private int stepTotal;

    public bool Available { get; private set; }
    public bool Running => phase != Phase.Idle;
    public string Status { get; private set; } = string.Empty;

    public ArtisanLink(Plugin plugin)
    {
        this.plugin = plugin;
        craftItem = Plugin.PluginInterface.GetIpcSubscriber<ushort, int, object>("Artisan.CraftItem");
        isBusy = Plugin.PluginInterface.GetIpcSubscriber<bool>("Artisan.IsBusy");
    }

    /// <summary>UI thread: asks for crafting to start on the next framework tick.</summary>
    public void RequestStart() => startRequested = true;

    public void RequestStop() => stopRequested = true;

    private bool? Busy()
    {
        try { return isBusy.InvokeFunc(); }
        catch { return null; }
    }

    public void Update()
    {
        var now = DateTime.Now;
        if (!Running && now >= nextProbe)
        {
            nextProbe = now.AddSeconds(5);
            Available = Busy() != null;
        }

        if (stopRequested)
        {
            stopRequested = false;
            startRequested = false;
            if (Running)
            {
                queue.Clear();
                phase = Phase.Idle;
                Status = "Stopped. If Artisan is still on a craft, stop it in Artisan.";
                Plugin.Log.Information("CraftPlanner: Artisan hand-off stopped by the user");
            }
        }

        if (startRequested)
        {
            startRequested = false;
            Start();
        }

        if (!Running || now < nextTick) return;
        nextTick = now.AddSeconds(0.5);

        var busy = Busy();
        if (busy == null)
        {
            Finish("Artisan isn't answering any more (unloaded?). Crafting stopped.", false);
            return;
        }

        switch (phase)
        {
            case Phase.WaitIdle:
                if (busy.Value) return;
                if (queue.Count == 0)
                {
                    Finish($"Done crafting {planTitle}.", true);
                    return;
                }
                step = queue.Dequeue();
                stepIndex++;
                try
                {
                    craftItem.InvokeAction((ushort)step.RecipeId, step.Crafts);
                }
                catch (Exception e)
                {
                    Plugin.Log.Warning(e, "Artisan.CraftItem failed");
                    Finish($"Artisan refused the craft for {step.Name}.", false);
                    return;
                }
                Plugin.Log.Information($"CraftPlanner: asked Artisan to craft {step.Name} x{step.Crafts} (recipe {step.RecipeId})");
                Status = $"Step {stepIndex}/{stepTotal}: {step.Job} crafting {step.Name} x{step.Crafts}...";
                phase = Phase.WaitStart;
                phaseStarted = now;
                break;

            case Phase.WaitStart:
                if (busy.Value)
                {
                    phase = Phase.WaitDone;
                    idleSince = DateTime.MaxValue;
                }
                else if (now - phaseStarted > TimeSpan.FromSeconds(20))
                {
                    Finish($"Artisan didn't start crafting {step?.Name}. Check you have {step?.Job} at level {step?.Level}+ and that Artisan isn't paused.", false);
                }
                break;

            case Phase.WaitDone:
                if (busy.Value) { idleSince = DateTime.MaxValue; return; }
                if (idleSince == DateTime.MaxValue) idleSince = now;
                // Artisan can drop "busy" for a moment between synths: wait for it to stay idle.
                if (now - idleSince > TimeSpan.FromSeconds(3)) phase = Phase.WaitIdle;
                break;
        }
    }

    private void Start()
    {
        if (Running) return;
        if (Busy() == null)
        {
            Available = false;
            Status = "Artisan isn't loaded. Start the crafts by hand.";
            return;
        }
        // Re-check the bags right now before crafting anything.
        var plan = plugin.Plans.BuildNow();
        if (plan == null) { Status = "Pick something to craft first."; return; }
        if (!plan.Ready)
        {
            Status = $"Still missing {plan.MissingCount} material{(plan.MissingCount == 1 ? "" : "s")}.";
            return;
        }
        foreach (var s in plan.Steps)
        {
            if (s.RecipeId > ushort.MaxValue)
            {
                Status = $"Artisan can't take recipe {s.RecipeId} ({s.Name}). Craft it by hand.";
                return;
            }
        }
        queue.Clear();
        foreach (var s in plan.Steps) queue.Enqueue(s);
        planTitle = plan.Title;
        stepIndex = 0;
        stepTotal = queue.Count;
        phase = Phase.WaitIdle;
        Status = Busy() == true ? "Waiting for Artisan to finish what it's doing..." : "Starting...";
        Plugin.Log.Information($"CraftPlanner: handing {plan.Title} to Artisan ({stepTotal} steps)");
    }

    private void Finish(string message, bool ok)
    {
        queue.Clear();
        phase = Phase.Idle;
        Status = message;
        plugin.Phone.Notify(ok ? "Crafting done" : "Crafting stopped", message);
    }
}
