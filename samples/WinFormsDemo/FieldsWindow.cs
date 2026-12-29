namespace WinFormsDemo;

/// <summary>
/// WinForms-only fixture for the clear action (not part of the shared demo contract): edtPlain holds a text longer than
/// half the field, mskCode a code under the mask 99-99, edtFixed a read-only text. lblEdits counts edtPlain's text
/// changes, so a case sees that a text went key by key and not in one step. Opened by Ctrl+F on MainWindow, modal, so
/// MainWindow's catalogue does not change; Esc closes it. The texts are fixed English: the fixture is not translated.
/// </summary>
public sealed class FieldsWindow : Form
{
    private int _edits;

    public FieldsWindow()
    {
        Name = "FieldsWindow";
        Text = "Fields";
        AutoScaleMode = AutoScaleMode.None;
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = false;
        MinimizeBox = false;
        ShowInTaskbar = false;
        StartPosition = FormStartPosition.CenterParent;
        ClientSize = new Size(270, 145);
        KeyPreview = true;

        var edtPlain = new TextBox
        {
            Name = "edtPlain", Location = new Point(10, 10), Size = new Size(240, 23),
            Text = "The quick brown fox jumps over the lazy dog",
        };
        var mskCode = new MaskedTextBox
        {
            Name = "mskCode", Location = new Point(10, 43), Size = new Size(240, 23), Mask = "99-99", Text = "12-34",
        };
        var edtFixed = new TextBox
        {
            Name = "edtFixed", Location = new Point(10, 76), Size = new Size(240, 23), ReadOnly = true, Text = "fixed",
        };
        var lblEdits = new Label { Name = "lblEdits", Location = new Point(10, 109), Size = new Size(240, 23), Text = "edits: 0" };

        edtPlain.TextChanged += (_, _) =>
        {
            _edits++;
            lblEdits.Text = "edits: " + _edits.ToString(System.Globalization.CultureInfo.InvariantCulture);
        };
        KeyDown += (_, e) =>
        {
            if (e.KeyCode == Keys.Escape)
            {
                e.Handled = true;
                Close();
            }
        };

        Controls.AddRange(new Control[] { edtPlain, mskCode, edtFixed, lblEdits });
    }
}
