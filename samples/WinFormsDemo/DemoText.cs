namespace WinFormsDemo;

/// <summary>Captions (en/fr). Captions and "name required" differ by language; ids (Control.Name) never do.</summary>
public sealed class DemoText
{
    public static readonly DemoText English = new()
    {
        Title = "Deskcheck Demo", Active = "Options", ActiveCheck = "Active", Small = "Small", Large = "Large",
        Save = "Save", Ask = "Ask", Edit = "Edit...", Open = "Open...",
        General = "General", Details = "Details",
        Colours = new[] { "red", "green", "blue" },
        ColName = "Name", ColPhone = "Phone",
        EditTitle = "Edit value", Ok = "OK", Cancel = "Cancel",
        Question = "Save changes?", NameRequired = "name required", OpenFilter = "Text files (*.txt)|*.txt|All files (*.*)|*.*",
        Over = "Over", Under = "Under", Hidden = "Hidden", Clipped = "Clipped", Anon = "Unnamed",
    };

    public static readonly DemoText French = new()
    {
        Title = "Démo Deskcheck", Active = "Options", ActiveCheck = "Actif", Small = "Petit", Large = "Grand",
        Save = "Enregistrer", Ask = "Demander", Edit = "Modifier...", Open = "Ouvrir...",
        General = "Général", Details = "Détails",
        Colours = new[] { "rouge", "vert", "bleu" },
        ColName = "Nom", ColPhone = "Téléphone",
        EditTitle = "Modifier la valeur", Ok = "OK", Cancel = "Annuler",
        Question = "Enregistrer les modifications ?", NameRequired = "nom requis", OpenFilter = "Fichiers texte (*.txt)|*.txt|Tous les fichiers (*.*)|*.*",
        Over = "Dessus", Under = "Dessous", Hidden = "Masqué", Clipped = "Rogné", Anon = "Sans nom",
    };

    public string Title { get; init; } = "";
    public string Active { get; init; } = "";
    public string ActiveCheck { get; init; } = "";
    public string Small { get; init; } = "";
    public string Large { get; init; } = "";
    public string Save { get; init; } = "";
    public string Ask { get; init; } = "";
    public string Edit { get; init; } = "";
    public string Open { get; init; } = "";
    public string General { get; init; } = "";
    public string Details { get; init; } = "";
    public string[] Colours { get; init; } = Array.Empty<string>();
    public string ColName { get; init; } = "";
    public string ColPhone { get; init; } = "";
    public string EditTitle { get; init; } = "";
    public string Ok { get; init; } = "";
    public string Cancel { get; init; } = "";
    public string Question { get; init; } = "";
    public string NameRequired { get; init; } = "";
    public string OpenFilter { get; init; } = "";
    public string Over { get; init; } = "";
    public string Under { get; init; } = "";
    public string Hidden { get; init; } = "";
    public string Clipped { get; init; } = "";
    public string Anon { get; init; } = "";

    // --data: contents only.
    public static string[] Items(bool alt) => alt
        ? new[] { "delta", "epsilon", "zeta", "eta", "theta" }
        : new[] { "alpha", "beta", "gamma" };

    public static string[][] Contacts(bool alt) => alt
        ? new[] { new[] { "Dana", "201" }, new[] { "Eli", "202" }, new[] { "Finn", "203" }, new[] { "Gwen", "204" } }
        : new[] { new[] { "Ada", "101" }, new[] { "Ben", "102" }, new[] { "Cleo", "103" } };
}
