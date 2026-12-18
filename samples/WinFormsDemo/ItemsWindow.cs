namespace WinFormsDemo;

/// <summary>
/// WinForms-only fixture for a list-view item located by its caption (DIP 1.14 locateItem; not part of the
/// shared demo contract): lvItems is a details list view of 25 items in two groups, Stock (Stock 01..12 and Archive)
/// and Orders (Archive and Order 01..11), so "Archive" is one caption twice and Order 11 starts below the fold.
/// Selecting an item writes "item: &lt;caption&gt;" to lblItems. Opened by Ctrl+I on MainWindow, so MainWindow's
/// catalogue does not change; Esc closes it. Captions are fixed English text: the fixture is not translated.
/// </summary>
public sealed class ItemsWindow : Form
{
    public ItemsWindow()
    {
        Name = "ItemsWindow";
        Text = "Items";
        AutoScaleMode = AutoScaleMode.None;
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = false;
        MinimizeBox = false;
        ShowInTaskbar = false;
        StartPosition = FormStartPosition.CenterParent;
        ClientSize = new Size(270, 190);
        KeyPreview = true;

        var lvItems = new ListView
        {
            Name = "lvItems", Location = new Point(10, 10), Size = new Size(240, 120), View = View.Details,
            FullRowSelect = true, HideSelection = false, MultiSelect = false, HeaderStyle = ColumnHeaderStyle.None,
        };
        lvItems.Columns.Add("Name", 200);
        var stock = new ListViewGroup("Stock");
        var orders = new ListViewGroup("Orders");
        lvItems.Groups.AddRange([stock, orders]);
        for (var i = 1; i <= 12; i++) lvItems.Items.Add(new ListViewItem($"Stock {i:00}", stock));
        lvItems.Items.Add(new ListViewItem("Archive", stock));
        lvItems.Items.Add(new ListViewItem("Archive", orders));
        for (var i = 1; i <= 11; i++) lvItems.Items.Add(new ListViewItem($"Order {i:00}", orders));

        var lblItems = new Label { Name = "lblItems", Location = new Point(10, 150), Size = new Size(240, 23), Text = "ready" };
        lvItems.SelectedIndexChanged += (_, _) =>
        {
            if (lvItems.SelectedItems.Count == 1) lblItems.Text = "item: " + lvItems.SelectedItems[0].Text;
        };
        KeyDown += (_, e) =>
        {
            if (e.KeyCode == Keys.Escape)
            {
                e.Handled = true;
                Close();
            }
        };

        Controls.Add(lvItems);
        Controls.Add(lblItems);
    }
}
