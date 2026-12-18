namespace WinFormsDemo;

internal static class Program
{
    [STAThread]
    private static void Main(string[] args)
    {
        bool french = false, alt = false;
        for (int i = 0; i < args.Length; i++)
        {
            if (args[i] == "--lang" && i + 1 < args.Length) french = args[++i] == "fr";
            else if (args[i] == "--data" && i + 1 < args.Length) alt = args[++i] == "alt";
        }

#if DEMO_DPI_UNAWARE
        // WinFormsDemo.InApp's DPI-unaware build (-p:DemoDpiMode=Unaware): the process stays DPI unaware.
        Application.SetHighDpiMode(HighDpiMode.DpiUnaware);
#else
        // DIP rule 6: per-monitor DPI v2, before any window exists.
        Application.SetHighDpiMode(HighDpiMode.PerMonitorV2);
#endif
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
#if DESKCHECK
        // The DESKCHECK build (samples/WinFormsDemo.InApp) answers DIP from inside the process.
        Deskcheck.Adapters.WinForms.DeskcheckWinForms.Start();
#endif
        Application.Run(new MainWindow(french ? DemoText.French : DemoText.English, alt));
    }
}
