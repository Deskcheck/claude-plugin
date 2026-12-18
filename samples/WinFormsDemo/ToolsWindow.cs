namespace WinFormsDemo;

/// <summary>
/// WinForms-only fixture for control names (not part of the shared demo contract): a toolbar whose
/// buttons UIA shows by caption only (it does not expose ToolStripItem.Name; the in-app adapter of
/// samples/WinFormsDemo.InApp names them tsbGreet and tsbClose), and two nested panels with the same Name with a
/// nameless panel between them (its AutomationId is its window handle). Opened by Ctrl+T on MainWindow, so
/// MainWindow's catalogue does not change. Result lists what was clicked; MainWindow shows it on close.
/// The menus have no AutomationId under UIA (ToolStripMenuItem), so its cases name them by caption path: msTools'
/// "Tools" opens "Greet" (the Greet button's handler) and "More", whose "Close" closes the window; lblTools'
/// popup menu cmsTools holds "Clear", which clears the list and lblTools.
/// Captions are fixed English text: the fixture is not translated.
/// </summary>
public sealed class ToolsWindow : Form
{
    private readonly List<string> _clicked = [];
    private readonly Label _lblTools;

    public string Result => string.Join(' ', _clicked);

    public ToolsWindow()
    {
        Name = "ToolsWindow";
        Text = "Tools";
        AutoScaleMode = AutoScaleMode.None;
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = false;
        MinimizeBox = false;
        ShowInTaskbar = false;
        StartPosition = FormStartPosition.CenterParent;
        ClientSize = new Size(340, 254);

        var msTools = new MenuStrip { Name = "msTools", Dock = DockStyle.Top };
        var mnuTools = new ToolStripMenuItem { Name = "mnuTools", Text = "Tools" };
        var mnuToolsGreet = new ToolStripMenuItem { Name = "mnuToolsGreet", Text = "Greet" };
        var mnuToolsMore = new ToolStripMenuItem { Name = "mnuToolsMore", Text = "More" };
        var mnuToolsMoreClose = new ToolStripMenuItem { Name = "mnuToolsMoreClose", Text = "Close" };
        mnuToolsGreet.Click += (_, _) => Note("greet");
        mnuToolsMoreClose.Click += (_, _) => Close();
        mnuToolsMore.DropDownItems.Add(mnuToolsMoreClose);
        mnuTools.DropDownItems.AddRange(new ToolStripItem[] { mnuToolsGreet, mnuToolsMore });
        msTools.Items.Add(mnuTools);
        MainMenuStrip = msTools;

        var tsTools = new ToolStrip { Name = "tsTools", GripStyle = ToolStripGripStyle.Hidden, Dock = DockStyle.Top };
        var greet = new ToolStripButton { Name = "tsbGreet", Text = "Greet", DisplayStyle = ToolStripItemDisplayStyle.Text };
        var close = new ToolStripButton { Name = "tsbClose", Text = "Close", DisplayStyle = ToolStripItemDisplayStyle.Text };
        greet.Click += (_, _) => Note("greet");
        close.Click += (_, _) => Close();
        tsTools.Items.AddRange(new ToolStripItem[] { greet, close });

        var outer = new Panel { Name = "pnlBox", Location = new Point(10, 64), Size = new Size(300, 150), BorderStyle = BorderStyle.FixedSingle };
        var middle = new Panel { Location = new Point(10, 10), Size = new Size(280, 130), BackColor = Color.LightGray };
        // Inner stays off the outer panel's centre, so a click on /pnlBox lands on the nameless middle panel.
        var inner = new Panel { Name = "pnlBox", Location = new Point(10, 10), Size = new Size(100, 40), BackColor = Color.White };
        outer.Click += (_, _) => Note("outer");
        middle.Click += (_, _) => Note("outer");
        inner.Click += (_, _) => Note("inner");
        middle.Controls.Add(inner);
        outer.Controls.Add(middle);

        _lblTools = new Label { Name = "lblTools", Location = new Point(10, 224), Size = new Size(300, 23), Text = "ready" };

        var cmsTools = new ContextMenuStrip { Name = "cmsTools" };
        var cmiToolsClear = new ToolStripMenuItem { Name = "cmiToolsClear", Text = "Clear" };
        cmiToolsClear.Click += (_, _) =>
        {
            _clicked.Clear();
            _lblTools.Text = "";
        };
        cmsTools.Items.Add(cmiToolsClear);
        _lblTools.ContextMenuStrip = cmsTools;

        Controls.Add(outer);
        Controls.Add(_lblTools);
        // Docked last = docked first: the menu bar above the toolbar.
        Controls.Add(tsTools);
        Controls.Add(msTools);
    }

    private void Note(string what)
    {
        _clicked.Add(what);
        _lblTools.Text = Result;
        EventLog.Append("tools: " + Result);
    }
}
