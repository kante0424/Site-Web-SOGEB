"""Bandeau affiché en haut de chaque rubrique de l'administration : où l'on est, à quoi sert la rubrique, et un
bouton pour revenir au tableau de bord. Les rubriques sont reconnues par le début de l'adresse (/gestion/...)."""
import re

# (motif d'adresse, titre, explication). Le premier motif qui correspond l'emporte.
RUBRIQUES = [
    (r"^pages/add/", "Nouvelle page",
     "Remplissez au moins le titre, puis cliquez sur « Publier » en bas de l'écran, ou sur « Enregistrer le "
     "brouillon » pour terminer plus tard. Rien n'est visible sur le site avant la publication."),
    (r"^pages/\d+/edit/", "Modifier une page",
     "Modifiez les champs, onglet par onglet. « Aperçu » montre le rendu avant publication. Cliquez sur « Publier » "
     "en bas pour mettre en ligne, ou sur « Enregistrer le brouillon ». L'historique permet de revenir en arrière."),
    (r"^pages/\d+/history/", "Historique de la page",
     "Toutes les versions de la page. Choisissez une ancienne version pour la comparer ou la rétablir."),
    (r"^pages/\d+/(delete|move|copy|unpublish)/", "Action sur une page",
     "Vérifiez bien avant de confirmer. Une page supprimée disparaît du site avec ses sous-pages."),
    (r"^pages/", "Pages du site",
     "Toutes les pages du site, rangées comme dans le menu. Cliquez sur un titre pour le modifier, sur la flèche pour "
     "voir les sous-pages, sur « ⋯ » pour ajouter une page dessous, la déplacer ou la retirer du site."),
    (r"^images/multiple/add/", "Ajouter des photos",
     "Glissez une ou plusieurs photos (JPG, PNG ou WebP, 10 Mo au plus). Donnez à chacune un titre qui la décrit : "
     "il est lu aux personnes malvoyantes et aide Google."),
    (r"^images/", "Photos et images",
     "La photothèque du site. Une photo ajoutée ici peut ensuite être choisie dans n'importe quelle page. Cliquez "
     "sur une photo pour changer son titre ou choisir la zone importante (point focal)."),
    (r"^documents/", "Documents",
     "PDF, Word, Excel ou PowerPoint à proposer en téléchargement. Ajoutez-les ici, puis insérez-les dans une page "
     "avec le bloc « Documents »."),
    (r"^snippets/core/chiffrecle/", "Chiffres clés",
     "Les chiffres affichés sous la bannière de l'accueil (4 365 km, 44 préfectures…). L'ordre fixe leur position."),
    (r"^snippets/core/valeur/", "Valeurs",
     "Les valeurs de la SOGEB affichées sur l'accueil et la page « La SOGEB »."),
    (r"^snippets/", "Chiffres et valeurs",
     "Les éléments communs réutilisés sur plusieurs pages : chiffres clés et valeurs."),
    (r"^forms/", "Messages reçus",
     "Les messages envoyés par le formulaire de contact. Ils arrivent aussi par courriel. Vous pouvez les "
     "télécharger au format tableur."),
    (r"^settings/core/sitesettings/", "Coordonnées et textes communs",
     "Téléphone, courriel, adresse, réseaux sociaux, mission et vision, textes de l'en-tête et du pied de page : "
     "modifiés ici, ils changent sur toutes les pages à la fois."),
    (r"^settings/", "Réglages", "Réglages communs à tout le site."),
    (r"^users/", "Comptes et accès",
     "Créez un compte pour chaque personne (jamais de compte partagé) et choisissez son rôle dans l'onglet "
     "« Rôles ». Désactivez le compte d'une personne qui part."),
    (r"^groups/", "Rôles",
     "Ce que chaque rôle a le droit de faire. Les trois rôles prévus (Communication – Publication, Communication – "
     "Rédaction, DSSI) suffisent dans la plupart des cas."),
    (r"^redirects/", "Redirections",
     "Renvoie une ancienne adresse (par exemple de l'ancien site WordPress) vers la bonne page, pour éviter les "
     "liens cassés."),
    (r"^workflows/", "Circuits de validation",
     "Qui doit relire une page avant publication. Le circuit « Validation communication » est actif sur tout le site."),
    (r"^reports/", "Rapports", "Historique des actions, pages verrouillées, pages en attente de validation."),
    (r"^etat-du-site/", None, None),  # la page a déjà son propre en-tête explicatif
    (r"^account/", "Mon compte",
     "Votre nom, votre mot de passe, votre photo, la langue et le thème (clair ou sombre) de l'administration."),
    (r"^2fa/", "Double authentification",
     "Scannez le code QR avec l'application de votre téléphone (Google ou Microsoft Authenticator), puis saisissez "
     "le code à 6 chiffres affiché pour confirmer."),
    (r"^collections/", "Dossiers", "Dossiers de rangement des images et documents."),
    (r"^sites/", "Sites", "Nom de domaine du site. À modifier uniquement lors de la mise en ligne."),
    (r"^searchpicks/|^search/", "Recherche", "Résultats de recherche dans les pages du site."),
]


def rubrique_pour(chemin):
    """Renvoie {titre, aide} pour une adresse de l'administration, ou None (tableau de bord, connexion)."""
    reste = chemin.split("/gestion/", 1)[-1] if "/gestion/" in chemin else ""
    if reste in ("", "login/", "logout/", "password_reset/") or reste.startswith(("login", "password_reset")):
        return None
    for motif, titre, aide in RUBRIQUES:
        if re.search(motif, reste):
            return {"titre": titre, "aide": aide} if titre else {"titre": None, "aide": None}
    return {"titre": None, "aide": None}
