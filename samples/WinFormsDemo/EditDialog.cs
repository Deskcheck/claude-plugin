namespace WinFormsDemo;

/// <summary>Modal edit dialog: edtValue, btnOk (OK), btnCancel (Cancel).</summary>
public sealed class EditDialog : Form
{
    public TextBox EdtValue { get; }

    public EditDialog(DemoText text, string initial)
    {
        Name = "EditDialog";
        Text = text.EditTitle;
        AutoScaleMode = AutoScaleMode.None;
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = false;
        MinimizeBox = false;
        ShowInTaskbar = false;
        StartPosition = FormStartPosition.CenterParent;
        ClientSize = new Size(320, 110);

        EdtValue = new TextBox { Name = "edtValue", Location = new Point(10, 15), Size = new Size(300, 23), Text = initial };
        var ok = new Button { Name = "btnOk", Text = text.Ok, Location = new Point(130, 70), Size = new Size(85, 28), DialogResult = DialogResult.OK };
        var cancel = new Button { Name = "btnCancel", Text = text.Cancel, Location = new Point(225, 70), Size = new Size(85, 28), DialogResult = DialogResult.Cancel };
        Controls.Add(EdtValue);
        Controls.Add(ok);
        Controls.Add(cancel);
        AcceptButton = ok;
        CancelButton = cancel;
    }
}
