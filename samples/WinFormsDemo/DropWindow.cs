namespace WinFormsDemo;

/// <summary>
/// WinForms-only fixture for `drop` onto an OLE drop target (not part of the shared demo contract). A WinForms control
/// with AllowDrop registers an OLE drop target, so Explorer calls its Drop synchronously, where a Delphi VCL control
/// with WS_EX_ACCEPTFILES gets a posted WM_DROPFILES. Opened by Ctrl+D on MainWindow, so MainWindow's catalogue does
/// not change.
/// lstDropMove takes the files as a move: it moves each file into a folder of this window under %TEMP% (deleted when the
/// window closes) and answers Move. The target moves them itself, as the shell's optimized move does: answering Move
/// alone leaves the dropped file where it was (measured on the fleet). lstDropBox asks the "Save changes?" box (the
/// same box as btnAsk) inside its DragDrop handler, while Explorer still waits in its drag loop. Each list shows the
/// dropped file names; lblDrop shows "move: a.txt b.txt (moved)" once the drop arrived and this window moved the
/// files, "box yes: a.txt" (or "box no: ..."), or "move failed after 1 of 2: ..." when a move throws; the files moved
/// before it stay moved. A killed application leaves its folder under %TEMP%; the lane's revert removes it.
/// Captions are fixed English text, apart from the box, which uses the demo's text.
/// </summary>
public sealed class DropWindow : Form
{
    private readonly Label _lblDrop;
    private readonly string _keep = Path.Combine(Path.GetTempPath(), "WinFormsDemo-drops-" + Guid.NewGuid().ToString("N"));

    public DropWindow(DemoText text)
    {
        Name = "DropWindow";
        Text = "Drop";
        AutoScaleMode = AutoScaleMode.None;
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = false;
        MinimizeBox = false;
        ShowInTaskbar = false;
        StartPosition = FormStartPosition.CenterParent;
        ClientSize = new Size(340, 200);

        var lstDropMove = new ListBox { Name = "lstDropMove", Location = new Point(10, 10), Size = new Size(150, 140), AllowDrop = true };
        var lstDropBox = new ListBox { Name = "lstDropBox", Location = new Point(180, 10), Size = new Size(150, 140), AllowDrop = true };
        _lblDrop = new Label { Name = "lblDrop", Location = new Point(10, 165), Size = new Size(320, 23), Text = "ready" };

        lstDropMove.DragEnter += (_, e) => e.Effect = Offers(e, DragDropEffects.Move);
        lstDropMove.DragDrop += (_, e) =>
        {
            var files = Files(e);
            var moved = 0;
            try
            {
                Directory.CreateDirectory(_keep);
                foreach (var file in files)
                {
                    File.Move(file, Path.Combine(_keep, Path.GetFileName(file)), overwrite: true);
                    moved++;
                }
            }
            catch (Exception ex)
            {
                // Any exception thrown here would end inside Explorer's synchronous Drop call; the label says it
                // instead, with how many files had moved already.
                e.Effect = DragDropEffects.None;
                _lblDrop.Text = $"move failed after {moved} of {files.Length}: {ex.Message}";
                return;
            }

            e.Effect = DragDropEffects.Move;
            Note(lstDropMove, "move", files);
            _lblDrop.Text += " (moved)";
        };

        lstDropBox.DragEnter += (_, e) => e.Effect = Offers(e, DragDropEffects.Copy);
        lstDropBox.DragDrop += (_, e) =>
        {
            var files = Files(e);
            e.Effect = DragDropEffects.Copy;
            var r = MessageBox.Show(this, text.Question, text.Title, MessageBoxButtons.YesNo);
            Note(lstDropBox, r == DialogResult.Yes ? "box yes" : "box no", files);
        };

        Controls.AddRange(new Control[] { lstDropMove, lstDropBox, _lblDrop });
        FormClosed += (_, _) =>
        {
            try { Directory.Delete(_keep, recursive: true); } catch (IOException) { } catch (UnauthorizedAccessException) { }
        };
    }

    private static DragDropEffects Offers(DragEventArgs e, DragDropEffects wanted) =>
        e.Data?.GetDataPresent(DataFormats.FileDrop) == true && (e.AllowedEffect & wanted) != 0 ? wanted : DragDropEffects.None;

    private static string[] Files(DragEventArgs e) => e.Data?.GetData(DataFormats.FileDrop) as string[] ?? [];

    private void Note(ListBox list, string how, string[] files)
    {
        var names = files.Select(Path.GetFileName).ToArray();
        list.Items.AddRange(names!);
        _lblDrop.Text = how + ": " + string.Join(' ', names);
    }
}
