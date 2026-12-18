namespace WinFormsDemo;

/// <summary>
/// WinForms-only fixture for a window that closes late (not part of the shared demo contract): btnCommit disables
/// itself and closes the window 3 s later, like a wizard whose commit has not returned yet, so the window stays on
/// top of MainWindow for those 3 s. Opened modally by Ctrl+K on MainWindow, so MainWindow's catalogue does not
/// change; MainWindow shows "committed" in lblStatus once it closed. Captions are fixed English text.
/// </summary>
public sealed class LateCloseWindow : Form
{
    private readonly System.Windows.Forms.Timer _timer = new() { Interval = 3000 };

    public LateCloseWindow()
    {
        Name = "LateCloseWindow";
        Text = "Late close";
        AutoScaleMode = AutoScaleMode.None;
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = false;
        MinimizeBox = false;
        ShowInTaskbar = false;
        StartPosition = FormStartPosition.CenterParent;
        ClientSize = new Size(240, 90);

        var btnCommit = new Button { Name = "btnCommit", Text = "Commit", Location = new Point(70, 30), Size = new Size(100, 28) };
        btnCommit.Click += (_, _) =>
        {
            btnCommit.Enabled = false;
            _timer.Start();
        };
        _timer.Tick += (_, _) =>
        {
            _timer.Stop();
            DialogResult = DialogResult.OK;
        };
        Controls.Add(btnCommit);
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing) _timer.Dispose();
        base.Dispose(disposing);
    }
}
