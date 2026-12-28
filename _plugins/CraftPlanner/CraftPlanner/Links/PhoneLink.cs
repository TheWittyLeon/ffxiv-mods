using System;
using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using CraftPlanner.Planning;
using Dalamud.Plugin.Ipc;
using PocketPhoneApi;

namespace CraftPlanner.Links;

/// <summary>
/// Optional link to PocketPhone: the CraftPlanner app tile, a badge with missing materials, a banner when
/// everything is in, and the phone's Farm list ("PocketPhone.Farm.Add" / "PocketPhone.Farm.Run").
/// Works quietly without the phone. IPC calls only happen in Update (framework thread).
/// </summary>
public sealed class PhoneLink : IDisposable
{
    private readonly Plugin plugin;
    private readonly PocketPhoneIpc phone;
    private readonly ICallGateSubscriber<uint, int, string, bool> farmAdd;
    private readonly ICallGateSubscriber<bool> farmRun;
    private readonly ICallGateSubscriber<bool> farmRunning;

    private string lastBadge = "?";
    private int lastVersion = -1;
    private bool lastReady = true;
    private DateTime nextProbe = DateTime.MinValue;
    private bool addRequested;
    private bool runRequested;

    public bool Available { get; private set; }
    public bool FarmRunning { get; private set; }
    public string FarmMessage { get; private set; } = string.Empty;
    /// <summary>Missing items the phone couldn't put on its Farm list (vendor items, etc.).</summary>
    public List<RawLine> NotFarmable { get; private set; } = new();

    public PhoneLink(Plugin plugin)
    {
        this.plugin = plugin;
        var pi = Plugin.PluginInterface;
        phone = new PocketPhoneIpc(pi, "craftplanner");
        phone.RegisterApp("CraftPlanner", "Hammer", 0xB87333FF, DrawApp);
        farmAdd = pi.GetIpcSubscriber<uint, int, string, bool>("PocketPhone.Farm.Add");
        farmRun = pi.GetIpcSubscriber<bool>("PocketPhone.Farm.Run");
        farmRunning = pi.GetIpcSubscriber<bool>("PocketPhone.Farm.IsRunning");
    }

    public void Dispose() => phone.Dispose();

    public void Notify(string title, string body) => phone.Notify(title, body);

    public void OpenApp() => phone.OpenApp();

    public void RequestAddMissing() => addRequested = true;

    public void RequestRunFarm() => runRequested = true;

    /// <summary>Forget the "buy these" list when the plan changes.</summary>
    public void ClearFarmResult()
    {
        FarmMessage = string.Empty;
        NotFarmable = new List<RawLine>();
    }

    /// <summary>Framework thread.</summary>
    public void Update()
    {
        var now = DateTime.Now;
        if (now >= nextProbe)
        {
            nextProbe = now.AddSeconds(3);
            Available = phone.Available;
            if (Available)
            {
                try { FarmRunning = farmRunning.InvokeFunc(); }
                catch { FarmRunning = false; }
            }
        }

        var plan = plugin.Plans.Current;

        // Badge: missing materials for the current plan, empty when ready.
        var badge = plan == null || plan.Ready ? string.Empty : Math.Min(plan.MissingCount, 999).ToString();
        if (badge != lastBadge)
        {
            lastBadge = badge;
            phone.SetBadge(badge);
        }

        // Banner when the last material comes in (only for the same plan, not when switching plans).
        if (plan != null)
        {
            if (plan.Request.Version == lastVersion && !lastReady && plan.Ready)
            {
                phone.Notify("Materials ready", $"Materials ready for {plan.Title}");
                Plugin.Log.Information($"CraftPlanner: materials ready for {plan.Title}");
            }
            lastVersion = plan.Request.Version;
            lastReady = plan.Ready;
        }

        if (addRequested)
        {
            addRequested = false;
            AddMissing(plan);
        }
        if (runRequested)
        {
            runRequested = false;
            try
            {
                var ok = farmRun.InvokeFunc();
                FarmMessage = ok ? "Farming started on the phone." : "The phone's Farm list is already running or has nothing to do.";
            }
            catch
            {
                FarmMessage = "PocketPhone isn't loaded, so farming can't start from here.";
            }
        }
    }

    private void AddMissing(Plan? plan)
    {
        if (plan == null) return;
        var missing = plan.Raw.Where(r => r.Missing > 0).ToList();
        if (missing.Count == 0)
        {
            FarmMessage = "Nothing is missing.";
            NotFarmable = new List<RawLine>();
            return;
        }

        var added = 0;
        var failed = new List<RawLine>();
        foreach (var r in missing)
        {
            bool ok;
            try { ok = farmAdd.InvokeFunc(r.ItemId, r.Have + r.Missing, string.Empty); }
            catch
            {
                FarmMessage = "PocketPhone isn't loaded. Use \"Copy as text\" instead.";
                NotFarmable = new List<RawLine>();
                return;
            }
            if (ok) added++;
            else failed.Add(r);
        }
        NotFarmable = failed;
        FarmMessage = failed.Count == 0
            ? $"Added {added} item{(added == 1 ? "" : "s")} to the phone's Farm list."
            : $"Added {added} to the Farm list. {failed.Count} can't be farmed (see below).";
        Plugin.Log.Information($"CraftPlanner: added {added} materials to the phone's Farm list for {plan.Title}, {failed.Count} not farmable");
        if (added > 0) phone.Notify("Added to Farm list", $"{added} material{(added == 1 ? "" : "s")} for {plan.Title}");
    }

    private void DrawApp(Vector2 pos, Vector2 size, float scale) => plugin.Ui.DrawCompact(scale);
}
