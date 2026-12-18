"""Chiffres et coordonnées officiels de la SOGEB, et correction des anciennes valeurs déjà enregistrées.

Valeurs transmises par la Direction marketing et communication (novembre 2026) :
4 365 km de fibre optique, 10 régions, 44 préfectures, téléphone 629 00 18 74.
Courriel : infosogeb@sogeb.net.gn (décembre 2026 ; info@sogeb.net.gn n'existe pas sur la messagerie et est remplacé).

`corriger_contenus()` remplace les anciennes valeurs (4 500 km, 8 gouvernorats, 33 préfectures) partout où elles
figurent encore : chiffres clés, paramètres du site et pages. Elle ne touche à rien d'autre et peut être relancée
sans effet si tout est déjà à jour. Elle est appelée par la commande « completer_sogeb ».
"""
import re

TELEPHONE = "+224 629 00 18 74"
COURRIEL = "infosogeb@sogeb.net.gn"
ANCIEN_COURRIEL = "info@sogeb.net.gn"

_ESPACE = r"[\s  ]"

# Corrections dans les textes (l'ordre compte : « près de 4 500 km » devient « 4 365 km », le chiffre étant exact)
_TEXTES = [
    (re.compile(rf"(?i)(\bpr[èe]s de{_ESPACE}+)(4{_ESPACE}?500{_ESPACE}+km)"), lambda m: "4 365 km"),
    (re.compile(rf"\b4{_ESPACE}?500({_ESPACE}+km)"), lambda m: "4 365" + m.group(1)),
    (re.compile(rf"\b8({_ESPACE}+)gouvernorats"), lambda m: f"10{m.group(1)}régions"),
    (re.compile(rf"\b33({_ESPACE}+)préfectures"), lambda m: f"44{m.group(1)}préfectures"),
    (re.compile(r"(?<![\w.@-])info@sogeb\.net\.gn"), lambda m: COURRIEL),
    # Décembre 2026 : 5 pays voisins interconnectés (la Guinée-Bissau n'est pas reliée)
    (re.compile(r"Guinée-Bissau,\s*"), lambda m: ""),
    (re.compile(r"\bsix pays voisins"), lambda m: "cinq pays voisins"),
    # Rubrique « Transport » de l'accueil : mention de la colocation et du partage d'infrastructures
    (re.compile(r"(interconnecté aux pays voisins)\.(?=\s*$)"),
     lambda m: m.group(1) + ", avec des services de colocalisation et de partage d'infrastructures."),
    (re.compile(r"services de colocation et de partage d'infrastructures"),
     lambda m: "services de colocalisation et de partage d'infrastructures"),
    (re.compile(r"^(Le Backbone national est le réseau de transport à fibre optique) qui relie les grandes villes "
                r"de Guinée entre elles et aux pays voisins\.$"),
     lambda m: m.group(1) + ", de colocalisation et de partage d'infrastructures qui relie les grandes villes "
                            "de Guinée et les pays voisins."),
]

def corriger_texte(texte):
    for motif, remplacement in _TEXTES:
        texte = motif.sub(remplacement, texte)
    return texte


def _corriger_chiffre(bloc):
    """Bloc « chiffre » (valeur / unité / libellé) d'un StreamField ou d'un chiffre clé."""
    valeur = re.sub(_ESPACE, " ", str(bloc.get("valeur", ""))).strip()
    libelle = str(bloc.get("libelle", "")).lower()
    if valeur == "4 500" and "fibre" in libelle:
        bloc["valeur"] = "4 365"
    elif valeur == "8" and "gouvernorat" in libelle:
        bloc["valeur"], bloc["libelle"] = "10", "régions"
    elif valeur == "33" and "préfecture" in libelle:
        bloc["valeur"] = "44"
    elif valeur == "6" and "pays voisins" in libelle:
        bloc["valeur"] = "5"


def corriger_donnees(obj):
    """Parcourt une structure JSON (StreamField) et corrige textes et chiffres. Renvoie la structure corrigée."""
    if isinstance(obj, str):
        return corriger_texte(obj)
    if isinstance(obj, list):
        return [corriger_donnees(x) for x in obj]
    if isinstance(obj, dict):
        obj = {k: corriger_donnees(v) for k, v in obj.items()}
        if "valeur" in obj and "libelle" in obj:
            _corriger_chiffre(obj)
        if "interconnexion" in str(obj.get("titre", "")).lower() and isinstance(obj.get("elements"), list):
            obj["elements"] = [e for e in obj["elements"] if e != "Guinée-Bissau"]
        return obj
    return obj


def _corriger_page(page):
    """Corrige les champs texte et StreamField d'une page. Renvoie True si quelque chose a changé."""
    from django.db import models
    from wagtail.fields import StreamField

    change = False
    for champ in page._meta.concrete_fields:
        if champ.name in ("path", "url_path", "slug", "draft_title", "latest_revision_created_at"):
            continue
        if isinstance(champ, StreamField):
            avant = getattr(page, champ.name).get_prep_value()
            apres = corriger_donnees(avant)
            if apres != avant:
                setattr(page, champ.name, apres)
                change = True
        elif isinstance(champ, (models.CharField, models.TextField)):
            avant = getattr(page, champ.name)
            if isinstance(avant, str):
                apres = corriger_texte(avant)
                if apres != avant:
                    setattr(page, champ.name, apres)
                    change = True
    return change


def corriger_contenus():
    """Applique les valeurs officielles à la base existante. Renvoie la liste des éléments corrigés."""
    from wagtail.models import Page, Site

    from apps.contact.models import ContactPage
    from apps.core.models import ChiffreCle, SiteSettings

    corriges = []

    for chiffre in ChiffreCle.objects.all():
        donnees = {"valeur": chiffre.valeur, "libelle": chiffre.libelle}
        _corriger_chiffre(donnees)
        if (donnees["valeur"], donnees["libelle"]) != (chiffre.valeur, chiffre.libelle):
            chiffre.valeur, chiffre.libelle = donnees["valeur"], donnees["libelle"]
            chiffre.save()
            corriges.append(f"Chiffre clé : {chiffre}")

    for site in Site.objects.all():
        reglages = SiteSettings.for_site(site)
        modifie = False
        if not reglages.telephone_principal.strip():
            reglages.telephone_principal = TELEPHONE
            modifie = True
        # Décembre 2026 : séparateurs « · » retirés des mentions d'en-tête et de pied de page
        if reglages.mention_haut == "République de Guinée · Site officiel de la SOGEB":
            reglages.mention_haut = "Site officiel de la SOGEB, République de Guinée"
            modifie = True
        if reglages.droits == "SOGEB S.A · Tous droits réservés":
            reglages.droits = "SOGEB S.A, tous droits réservés"
            modifie = True
        if reglages.email_contact.strip() in ("", ANCIEN_COURRIEL):
            reglages.email_contact = COURRIEL
            modifie = True
        if modifie:
            reglages.save()
            corriges.append("Paramètres du site : coordonnées et mentions")

    for page in Page.objects.all().specific().iterator():
        # On repart de la dernière version enregistrée (brouillon compris) pour ne rien perdre
        a_publier = page.live and not page.has_unpublished_changes
        version = page.get_latest_revision_as_object() if page.has_unpublished_changes else page
        if not _corriger_page(version):
            continue
        if isinstance(version, ContactPage) and version.to_address in ("", ANCIEN_COURRIEL):
            version.to_address = COURRIEL
        revision = version.save_revision(log_action=True)
        if a_publier:
            revision.publish()
        corriges.append(f"Page : {page.title}")

    contact = ContactPage.objects.filter(to_address__in=["", ANCIEN_COURRIEL]).first()
    if contact:
        a_publier = contact.live and not contact.has_unpublished_changes
        contact.to_address = COURRIEL
        revision = contact.save_revision(log_action=True)
        if a_publier:
            revision.publish()
        corriges.append("Formulaire de contact : messages envoyés à " + COURRIEL)

    return corriges
