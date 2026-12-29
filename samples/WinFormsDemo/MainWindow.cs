namespace WinFormsDemo;

/// <summary>
/// The shared demo contract window (same ids and behaviour as the Delphi demo). Fixed pixel layout, no anchoring.
/// WinForms exposes Control.Name as the UIA AutomationId, so every contract control is named and nothing in pnlAnon is.
/// lblEvents holds a plain integer: the count of every button click, text change, selection change, check change
/// and page change the app handled. lblEvents counts user-caused events only: nothing counts before a user action
/// (the DataGridView selects its first cell when its handle is created, so grid selection counts only while the
/// grid has focus, and the selection is cleared once the handle exists). lblStatus values are fixed strings (not
/// translated) except "name required", Save's refusal of an empty name, which follows --lang like the captions.
/// </summary>
public sealed class MainWindow : Form
{
    private int _events;

    private readonly Label _lblStatus, _lblEvents;
    private readonly TextBox _edtName, _memNotes;
    private readonly CheckBox _chkActive;
    private readonly RadioButton _rbSmall, _rbLarge;
    private readonly ComboBox _cmbColour;
    private readonly ListBox _lstItems;
    private readonly DataGridView _grdContacts;
    private readonly TabControl _pgcMain;

    public MainWindow() : this(DemoText.English, false) { }

    public MainWindow(DemoText text, bool altData)
    {
        Name = "MainWindow";
        Text = text.Title;
        AutoScaleMode = AutoScaleMode.None;
        FormBorderStyle = FormBorderStyle.FixedSingle;
        MaximizeBox = false;
        StartPosition = FormStartPosition.CenterScreen;
        ClientSize = new Size(700, 560);

        // --- pgcMain: (10,10) 680x300 ---
        _pgcMain = new TabControl { Name = "pgcMain", Location = new Point(10, 10), Size = new Size(680, 300) };
        var tabGeneral = new TabPage { Name = "tabGeneral", Text = text.General };
        var tabDetails = new TabPage { Name = "tabDetails", Text = text.Details };
        _pgcMain.TabPages.Add(tabGeneral);
        _pgcMain.TabPages.Add(tabDetails);

        _edtName = new TextBox { Name = "edtName", Location = new Point(10, 10), Size = new Size(200, 23) };
        _memNotes = new TextBox { Name = "memNotes", Location = new Point(10, 45), Size = new Size(200, 80), Multiline = true };
        var grpOptions = new GroupBox { Name = "grpOptions", Text = text.Active, Location = new Point(230, 10), Size = new Size(200, 120) };
        _chkActive = new CheckBox { Name = "chkActive", Text = text.ActiveCheck, Location = new Point(10, 22), Size = new Size(170, 24) };
        _rbSmall = new RadioButton { Name = "rbSmall", Text = text.Small, Location = new Point(10, 52), Size = new Size(170, 24) };
        _rbLarge = new RadioButton { Name = "rbLarge", Text = text.Large, Location = new Point(10, 82), Size = new Size(170, 24) };
        grpOptions.Controls.AddRange(new Control[] { _chkActive, _rbSmall, _rbLarge });
        _cmbColour = new ComboBox { Name = "cmbColour", Location = new Point(450, 10), Size = new Size(150, 23), DropDownStyle = ComboBoxStyle.DropDownList };
        _cmbColour.Items.AddRange(text.Colours);
        _cmbColour.SelectedIndex = 0;

        var btnSave = Btn("btnSave", text.Save, 10, 150, 100);
        var btnAsk = Btn("btnAsk", text.Ask, 120, 150, 100);
        var btnEdit = Btn("btnEdit", text.Edit, 230, 150, 100);
        var btnOpen = Btn("btnOpen", text.Open, 340, 150, 100);
        tabGeneral.Controls.AddRange(new Control[] { _edtName, _memNotes, grpOptions, _cmbColour, btnSave, btnAsk, btnEdit, btnOpen });

        _lstItems = new ListBox { Name = "lstItems", Location = new Point(10, 10), Size = new Size(200, 120) };
        _lstItems.Items.AddRange(DemoText.Items(altData));
        _grdContacts = new DataGridView
        {
            Name = "grdContacts", Location = new Point(230, 10), Size = new Size(430, 200),
            AllowUserToAddRows = false, AllowUserToDeleteRows = false, ReadOnly = true, RowHeadersVisible = false,
            AllowUserToResizeColumns = false, AllowUserToResizeRows = false, AutoSizeColumnsMode = DataGridViewAutoSizeColumnsMode.None,
            SelectionMode = DataGridViewSelectionMode.FullRowSelect,
        };
        _grdContacts.Columns.Add("colName", text.ColName);
        _grdContacts.Columns.Add("colPhone", text.ColPhone);
        _grdContacts.Columns[0].Width = 200;
        _grdContacts.Columns[1].Width = 150;
        foreach (var row in DemoText.Contacts(altData)) _grdContacts.Rows.Add(row[0], row[1]);
        tabDetails.Controls.AddRange(new Control[] { _lstItems, _grdContacts });

        // --- pnlHit: (10,320) 680x170 - the hit-testing fixture. Child rects below are in pnlHit client
        // coordinates (x,y,w,h); add the panel origin and border when computing screen points. ---
        var pnlHit = new Panel { Name = "pnlHit", Location = new Point(10, 320), Size = new Size(680, 170), BorderStyle = BorderStyle.FixedSingle };

        // btnUnder (10,10,120,40) spans x 10..130, y 10..50. btnOver covers it where x 70..130, y 25..50
        // (60 x 25 px). Point (30,30) is uncovered btnUnder; point (100,38) is in the overlap and belongs to btnOver.
        var btnUnder = Btn("btnUnder", text.Under, 10, 10, 120, 40);
        // btnHidden: Visible=false, (20,15,80,30) = x 20..100, y 15..45, lies over btnUnder (above it in z-order,
        // below btnOver). It is hidden, so a point such as (40,30) must resolve to btnUnder.
        var btnHidden = Btn("btnHidden", text.Hidden, 20, 15, 80, 30);
        btnHidden.Visible = false;
        // btnOver (70,25,120,40) spans x 70..190, y 25..65, top of the z-order. Its uncovered part is x 131..190.
        var btnOver = Btn("btnOver", text.Over, 70, 25, 120, 40);

        // pnlClip (220,10,100,50) spans x 220..320, y 10..60. btnClipped (50,15,120,30) in pnlClip coordinates
        // spans x 50..170, i.e. 70 px past the panel's right edge. Its visible part is pnlClip x 50..100
        // (pnlHit x 270..320). The whole overhang (pnlHit x 320..390, y 25..55) lies over bare pnlHit (pnlAnon starts at
        // x 420), so a point such as (340,40) is in btnClipped's clipped-away area and resolves to pnlHit.
        var pnlClip = new Panel { Name = "pnlClip", Location = new Point(220, 10), Size = new Size(100, 50), BorderStyle = BorderStyle.FixedSingle };
        var btnClipped = Btn("btnClipped", text.Clipped, 50, 15, 120, 30);
        pnlClip.Controls.Add(btnClipped);

        // pnlAnon (420,10,200,60) spans x 420..620, y 10..70, NO Name (unidentifiable). lblAnonText (10,10,150,23)
        // spans pnlHit x 430..580, y 20..43, NO Name either: a point on it climbs two unnamed levels up to pnlHit.
        var pnlAnon = new Panel { Location = new Point(420, 10), Size = new Size(200, 60), BackColor = Color.LightGray };
        var lblAnonText = new Label { Text = text.Anon, Location = new Point(10, 10), Size = new Size(150, 23), BackColor = Color.White };
        pnlAnon.Controls.Add(lblAnonText);

        pnlHit.Controls.AddRange(new Control[] { btnUnder, btnHidden, btnOver, pnlClip, pnlAnon });
        // Explicit z-order (index 0 = top): btnOver, btnHidden, btnUnder.
        pnlHit.Controls.SetChildIndex(btnUnder, 2);
        pnlHit.Controls.SetChildIndex(btnHidden, 1);
        pnlHit.Controls.SetChildIndex(btnOver, 0);

        // --- status row ---
        _lblStatus = new Label { Name = "lblStatus", Location = new Point(10, 505), Size = new Size(500, 23), Text = "" };
        _lblEvents = new Label { Name = "lblEvents", Location = new Point(520, 505), Size = new Size(170, 23), Text = "0" };

        Controls.AddRange(new Control[] { _pgcMain, pnlHit, _lblStatus, _lblEvents });

        // btnHidden is invisible, so UIA lists it as absent/not shown and hit tests skip it (an invisible control over
        // btnUnder that never receives a hit).

        // --- behaviour (wired last so construction raises no counted event) ---
        _chkActive.CheckedChanged += (_, _) => { Count(); SetStatus(_chkActive.Checked ? "active" : "inactive"); };
        _rbSmall.CheckedChanged += (_, _) => { Count(); if (_rbSmall.Checked) SetStatus("small"); };
        _rbLarge.CheckedChanged += (_, _) => { Count(); if (_rbLarge.Checked) SetStatus("large"); };
        _edtName.TextChanged += (_, _) => Count();
        _memNotes.TextChanged += (_, _) => Count();
        _cmbColour.SelectedIndexChanged += (_, _) => Count();
        _lstItems.SelectedIndexChanged += (_, _) => Count();
        _grdContacts.HandleCreated += (_, _) => _grdContacts.BeginInvoke(new Action(() => _grdContacts.ClearSelection()));
        _grdContacts.SelectionChanged += (_, _) => { if (_grdContacts.Focused) Count(); };
        _pgcMain.SelectedIndexChanged += (_, _) => Count();

        btnSave.Click += (_, _) =>
        {
            Count();
#if DEFECT_VALUE
            // The known-defect build "value" (-p:DeskcheckDefect=value): the name is saved in capitals.
            SetStatus(_edtName.Text.Length == 0 ? text.NameRequired : "saved: " + _edtName.Text.ToUpperInvariant());
#else
            SetStatus(_edtName.Text.Length == 0 ? text.NameRequired : "saved: " + _edtName.Text);
#endif
#if DEFECT_FINALBOX
            // The known-defect build "finalbox" (-p:DeskcheckDefect=finalbox): the label is right, then an error box stands in
            // front - a Windows message box the last action raises.
            MessageBox.Show(this, "Could not write the order.", "Error");
#endif
        };
        btnAsk.Click += (_, _) =>
        {
            Count();
            var r = MessageBox.Show(this, text.Question, text.Title, MessageBoxButtons.YesNo);
            SetStatus(r == DialogResult.Yes ? "yes" : "no");
        };
        btnEdit.Click += (_, _) =>
        {
            Count();
            using var dlg = new EditDialog(text, _edtName.Text);
            if (dlg.ShowDialog(this) == DialogResult.OK) _edtName.Text = dlg.EdtValue.Text;
        };
        btnOpen.Click += (_, _) =>
        {
            Count();
            using var dlg = new OpenFileDialog { Filter = text.OpenFilter };
            if (dlg.ShowDialog(this) == DialogResult.OK) SetStatus(dlg.FileName);
        };
        btnUnder.Click += (_, _) => Count();
        btnOver.Click += (_, _) => Count();
        btnClipped.Click += (_, _) => Count();

        // Ctrl+T opens the WinForms-only control-naming fixture (ToolsWindow); its result goes to lblStatus.
        // Ctrl+D opens the WinForms-only OLE drop fixture (DropWindow).
        // Ctrl+K opens the WinForms-only late-close fixture (LateCloseWindow).
        // Ctrl+F opens the WinForms-only text-field fixture (FieldsWindow).
        // Ctrl+M shows the WinForms-only task-dialog fixture; its answer goes to lblStatus.
        // Ctrl+P loads DemoPlugin.dll beside the exe, Ctrl+Shift+P the one in ..\elsewhere (samples\run-proof puts them there).
        KeyPreview = true;
        KeyDown += (_, e) =>
        {
            if (e.Control && e.KeyCode == Keys.T)
            {
                e.Handled = true;
                var tools = new ToolsWindow();
                tools.FormClosed += (_, _) => SetStatus(tools.Result);
                tools.Show(this);
            }
            else if (e.Control && e.KeyCode == Keys.I)
            {
                // The list-view fixture: one ItemsWindow at a time (a second would carry the same name).
                e.Handled = true;
                if (OwnedForms.OfType<ItemsWindow>().FirstOrDefault() is { } open) open.Activate();
                else new ItemsWindow().Show(this);
            }
            else if (e.Control && e.KeyCode == Keys.K)
            {
                // The late-close fixture: modal, closes itself 3 s after its button; lblStatus then reads "committed".
                e.Handled = true;
                using var late = new LateCloseWindow();
                if (late.ShowDialog(this) == DialogResult.OK) SetStatus("committed");
            }
            else if (e.Control && e.KeyCode == Keys.F)
            {
                // The text-field fixture: modal, so there is one at a time.
                e.Handled = true;
                using var fields = new FieldsWindow();
                fields.ShowDialog(this);
            }
            else if (e.Control && e.KeyCode == Keys.D)
            {
                // One DropWindow at a time: a second one would carry the same name.
                e.Handled = true;
                if (OwnedForms.OfType<DropWindow>().FirstOrDefault() is { } open) open.Activate();
                else new DropWindow(text).Show(this);
            }
            else if (e.Control && e.KeyCode == Keys.P)
            {
                // A library loaded partway, for a run that lists what the application loaded. It stays loaded.
                e.Handled = true;
                var folder = e.Shift ? Path.Combine(AppContext.BaseDirectory, "..", "elsewhere") : AppContext.BaseDirectory;
                var library = Path.GetFullPath(Path.Combine(folder, "DemoPlugin.dll"));
                SetStatus(System.Runtime.InteropServices.NativeLibrary.TryLoad(library, out nint _) ? "library loaded" : "library not loaded");
            }
            else if (e.Control && e.KeyCode == Keys.M)
            {
                // The task-dialog fixture: a Windows task dialog (TaskDialogIndirect: #32770 with a
                // DirectUIHWND and no Button children) with the text "Save changes to the order?",
                // Yes/No/Cancel, Yes the default, for the UIA adapter to read.
                e.Handled = true;
                var yes = TaskDialogButton.Yes;
                var no = TaskDialogButton.No;
                var page = new TaskDialogPage
                {
                    Caption = Text,
                    Text = "Save changes to the order?",
                    Buttons = { yes, no, TaskDialogButton.Cancel },
                    DefaultButton = yes,
                };
                var r = TaskDialog.ShowDialog(this, page);
                SetStatus(r == yes ? "confirm yes" : r == no ? "confirm no" : "confirm cancel");
            }
        };
    }

    private static Button Btn(string name, string caption, int x, int y, int w, int h = 28) =>
        new() { Name = name, Text = caption, Location = new Point(x, y), Size = new Size(w, h) };

    // Shows an action's outcome in the status label and appends it as one line to out\events.log beside the
    // exe (UTF-8), so a check outside the GUI can read what the application did.
    private void SetStatus(string text)
    {
        _lblStatus.Text = text;
        EventLog.Append(text);
    }

    private void Count()
    {
        _events++;
        _lblEvents.Text = _events.ToString(System.Globalization.CultureInfo.InvariantCulture);
    }
}
