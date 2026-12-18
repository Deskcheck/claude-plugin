using System;
using System.IO;
using System.Text;

namespace WinFormsDemo;

// The application's own record of what it did: one line per outcome in out\events.log beside the exe, so a
// check outside the GUI can read it. Nothing puts out\ back during a run (no [app_folders] here).
internal static class EventLog
{
    public static void Append(string line)
    {
        var folder = Path.Combine(AppContext.BaseDirectory, "out");
        Directory.CreateDirectory(folder);
        File.AppendAllText(Path.Combine(folder, "events.log"), line + "\r\n", new UTF8Encoding(false));
    }
}
