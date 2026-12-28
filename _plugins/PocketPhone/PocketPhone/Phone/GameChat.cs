using System;
using FFXIVClientStructs.FFXIV.Client.System.String;
using FFXIVClientStructs.FFXIV.Client.UI;

namespace PocketPhone.Phone;

/// <summary>Runs fixed game text commands (like /gpose) as if typed in chat.</summary>
public static class GameChat
{
    /// <summary>
    /// Sends one text command. Only call this with commands written in code, never with free text from
    /// players or other plugins.
    /// </summary>
    public static unsafe void Command(string command)
    {
        if (!command.StartsWith('/') || command.Contains('\n') || command.Length > 200)
            throw new ArgumentException("Not a single text command", nameof(command));
        var ui = UIModule.Instance();
        if (ui == null) return;
        var str = Utf8String.FromString(command);
        try { ui->ProcessChatBoxEntry(str); }
        finally { str->Dtor(true); }
    }

    /// <summary>Runs a command registered by a Dalamud plugin if it exists. Returns false if not installed.</summary>
    public static bool PluginCommand(string command)
    {
        var name = command.Split(' ', 2)[0];
        if (!Plugin.CommandManager.Commands.ContainsKey(name)) return false;
        return Plugin.CommandManager.ProcessCommand(command);
    }

    public static bool HasPluginCommand(string name) => Plugin.CommandManager.Commands.ContainsKey(name);
}
