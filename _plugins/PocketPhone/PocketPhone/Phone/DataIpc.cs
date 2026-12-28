using System;
using System.Linq;
using Dalamud.Plugin.Ipc;
using PocketPhone.Apps;

namespace PocketPhone.Phone;

/// <summary>
/// Lets Leon's other plugins use the phone's Farm list and Looks without copying their code.
/// Everything runs on the framework thread (Dalamud IPC calls arrive on the caller's thread: call from Framework.Update).
///
/// Farm list
///   PocketPhone.Farm.List      () -> string   JSON [{itemId,name,goal,have,source,timed,done}]
///   PocketPhone.Farm.Add       (uint itemId, int goal, string source) -> bool
///                              source "gather" | "fish" | "mob" | "duty" | "" (first known way). Already listed: goal is raised, never lowered.
///   PocketPhone.Farm.Run       () -> bool     starts the list (false if already running / nothing to do)
///   PocketPhone.Farm.Stop      () -> bool
///   PocketPhone.Farm.IsRunning () -> bool
///   PocketPhone.Farm.Windows   (uint itemId) -> string  JSON {itemId, windows:[[startEtMinute, lengthEtMinutes]], territory}, "" if untimed
/// Looks
///   PocketPhone.Looks.List     () -> string   JSON [{id,name,folder,wearing}]
///   PocketPhone.Looks.Wearing  () -> string   look id or ""
///   PocketPhone.Looks.Wear     (string id) -> bool   refused in combat, duties, loading screens and during a try-on
/// </summary>
public sealed class DataIpc : IDisposable
{
    private readonly ICallGateProvider<string> farmList, looksList, looksWearing;
    private readonly ICallGateProvider<uint, int, string, bool> farmAdd;
    private readonly ICallGateProvider<bool> farmRun, farmStop, farmRunning;
    private readonly ICallGateProvider<uint, string> farmWindows;
    private readonly ICallGateProvider<string, bool> looksWear;

    public DataIpc()
    {
        var pi = Plugin.PluginInterface;
        farmList = pi.GetIpcProvider<string>("PocketPhone.Farm.List");
        farmAdd = pi.GetIpcProvider<uint, int, string, bool>("PocketPhone.Farm.Add");
        farmRun = pi.GetIpcProvider<bool>("PocketPhone.Farm.Run");
        farmStop = pi.GetIpcProvider<bool>("PocketPhone.Farm.Stop");
        farmRunning = pi.GetIpcProvider<bool>("PocketPhone.Farm.IsRunning");
        farmWindows = pi.GetIpcProvider<uint, string>("PocketPhone.Farm.Windows");
        looksList = pi.GetIpcProvider<string>("PocketPhone.Looks.List");
        looksWearing = pi.GetIpcProvider<string>("PocketPhone.Looks.Wearing");
        looksWear = pi.GetIpcProvider<string, bool>("PocketPhone.Looks.Wear");

        farmList.RegisterFunc(() => Farm?.ApiList() ?? "[]");
        farmAdd.RegisterFunc((i, g, s) => Farm?.ApiAdd(i, g, s) ?? false);
        farmRun.RegisterFunc(() => Farm?.ApiRun() ?? false);
        farmStop.RegisterFunc(() => { Farm?.ApiStop(); return true; });
        farmRunning.RegisterFunc(() => Farm?.IsRunning ?? false);
        farmWindows.RegisterFunc(i => Farm?.ApiWindows(i) ?? string.Empty);
        looksList.RegisterFunc(() => Looks?.ApiList() ?? "[]");
        looksWearing.RegisterFunc(() => Looks?.ApiWearing() ?? string.Empty);
        looksWear.RegisterFunc(id => Looks?.ApiWear(id) ?? false);
    }

    private static FarmApp? Farm => Plugin.Instance?.Apps.BuiltIn.OfType<FarmApp>().FirstOrDefault();
    private static LooksApp? Looks => Plugin.Instance?.Apps.BuiltIn.OfType<LooksApp>().FirstOrDefault();

    public void Dispose()
    {
        farmList.UnregisterFunc();
        farmAdd.UnregisterFunc();
        farmRun.UnregisterFunc();
        farmStop.UnregisterFunc();
        farmRunning.UnregisterFunc();
        farmWindows.UnregisterFunc();
        looksList.UnregisterFunc();
        looksWearing.UnregisterFunc();
        looksWear.UnregisterFunc();
    }
}
