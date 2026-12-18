import os

from django.conf import settings
from django.contrib.staticfiles import finders
from django.templatetags.static import static
from django import template
from django.utils.safestring import mark_safe
from wagtail.models import Site

from django.core.cache import cache

from apps.core.cache import version_contenu
from apps.core.models import ChiffreCle, Valeur

register = template.Library()


@register.simple_tag(takes_context=True)
def menu_principal(context):
    """Pages enfants de l'accueil cochées « Afficher dans les menus »."""
    site = Site.find_for_request(context["request"])
    if not site:
        return []
    return site.root_page.get_children().live().in_menu().specific()


@register.simple_tag(takes_context=True)
def accueil(context):
    site = Site.find_for_request(context["request"])
    return site.root_page if site else None


@register.simple_tag
def infrastructures():
    """Pages « Backbone national » et « Data center » publiées, pour le pied de page (titres modifiables
    dans l'administration)."""
    from apps.pages.models import InfrastructurePage

    return InfrastructurePage.objects.live().public().order_by("path")


@register.simple_tag
def version_cache():
    """Numéro de version du contenu, à placer dans les clés {% cache %} des gabarits."""
    return version_contenu()


@register.simple_tag
def chiffres_cles():
    return cache.get_or_set(f"chiffres:{version_contenu()}", lambda: list(ChiffreCle.objects.all()))


@register.simple_tag
def valeurs():
    return cache.get_or_set(f"valeurs:{version_contenu()}", lambda: list(Valeur.objects.all()))


@register.filter
def est_dans(page, courante):
    """Vrai si la page courante est cette page ou l'une de ses descendantes (menu actif)."""
    return courante is not None and courante.path.startswith(page.path)


# Icônes au trait (style Feather/Lucide), dessinées en SVG dans la page : aucun fichier externe.
ICONES = {
    "fleche": '<path d="M5 12h14M13 5l7 7-7 7"/>',
    "bouclier": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
    "globe": '<circle cx="12" cy="12" r="10"/><path d="M2 12h20M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/>',
    "activite": '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
    "telephone": '<path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1.9.4 1.8.7 2.7a2 2 0 0 1-.5 2.1L8 9.8a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.4c.9.3 1.8.6 2.7.7a2 2 0 0 1 1.7 2z"/>',
    "courriel": '<rect x="2" y="4" width="20" height="16" rx="2"/><path d="m22 6-10 7L2 6"/>',
    "lieu": '<path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0z"/><circle cx="12" cy="10" r="3"/>',
    "reseau": '<circle cx="12" cy="5" r="3"/><circle cx="5" cy="19" r="3"/><circle cx="19" cy="19" r="3"/><path d="M12 8v4M12 12l-5 5M12 12l5 5"/>',
    "serveur": '<rect x="2" y="2" width="20" height="8" rx="2"/><rect x="2" y="14" width="20" height="8" rx="2"/><path d="M6 6h.01M6 18h.01"/>',
    "reglages": '<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6"/>',
    "poignee": '<path d="m11 17 2 2a1 1 0 1 0 3-3"/><path d="m14 14 2.5 2.5a1 1 0 1 0 3-3l-3.9-3.9a3 3 0 0 0-4.2 0l-.9.9a1 1 0 1 1-3-3l2.8-2.8a5.8 5.8 0 0 1 7.1-.9l.5.3a2 2 0 0 0 1.4.2L21 3"/><path d="m21 3 1 11h-2M3 3 2 14l6.5 6.5a1 1 0 1 0 3-3M3 4h8"/>',
    "antenne": '<path d="M4.9 19.1a10 10 0 0 1 0-14.2M7.8 16.2a6 6 0 0 1 0-8.4M16.2 7.8a6 6 0 0 1 0 8.4M19.1 4.9a10 10 0 0 1 0 14.2"/><circle cx="12" cy="12" r="2"/>',
    "wifi": '<path d="M5 12.6a10 10 0 0 1 14 0M8.5 16.1a5 5 0 0 1 7 0M2 8.8a15 15 0 0 1 20 0M12 20h.01"/>',
    "batiment": '<rect x="4" y="2" width="16" height="20" rx="2"/><path d="M9 22v-4h6v4M8 6h.01M16 6h.01M12 6h.01M12 10h.01M12 14h.01M16 10h.01M16 14h.01M8 10h.01M8 14h.01"/>',
    "institution": '<path d="M3 22h18M6 18v-7M10 18v-7M14 18v-7M18 18v-7M12 2l9 5H3z"/>',
    "journal": '<path d="M4 22h16a2 2 0 0 0 2-2V4a2 2 0 0 0-2-2H8a2 2 0 0 0-2 2v16a2 2 0 0 1-2 2zm0 0a2 2 0 0 1-2-2v-9c0-1.1.9-2 2-2h2"/><path d="M18 14h-8M15 18h-5M10 6h8v4h-8z"/>',
    "image": '<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="m21 15-5-5L5 21"/>',
    "nuage": '<path d="M17.5 19H9a7 7 0 1 1 6.7-9h1.8a4.5 4.5 0 1 1 0 9z"/>',
    "cadenas": '<rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
    "eclair": '<path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"/>',
    "coeur": '<path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1-1.1a5.5 5.5 0 0 0-7.8 7.8l1 1.1L12 21l7.8-7.5 1-1.1a5.5 5.5 0 0 0 0-7.8z"/>',
    "casque": '<path d="M3 18v-6a9 9 0 0 1 18 0v6"/><path d="M21 19a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3zM3 19a2 2 0 0 0 2 2h1a2 2 0 0 0 2-2v-3a2 2 0 0 0-2-2H3z"/>',
    "flamme": '<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.4-.5-2-1-3-1.1-2.1-.2-4 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.2.4-2.3 1-3.3.3 1.6 1.4 2.8 2.5 2.8z"/>',
    "mains": '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8"/>',
    "feuille": '<path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.5 19 2c1 2 2 4.2 2 8 0 5.5-4.8 10-10 10z"/><path d="M2 21c0-3 1.9-5.4 5.1-6 2.4-.5 4.9-2 5.9-4"/>',
    "linkedin": '<path d="M16 8a6 6 0 0 1 6 6v7h-4v-7a2 2 0 0 0-4 0v7h-4v-7a6 6 0 0 1 6-6zM2 9h4v12H2z"/><circle cx="4" cy="4" r="2"/>',
    "facebook": '<path d="M18 2h-3a5 5 0 0 0-5 5v3H7v4h3v8h4v-8h3l1-4h-4V7a1 1 0 0 1 1-1h3z"/>',
    "instagram": '<rect x="2" y="2" width="20" height="20" rx="5"/><path d="M16 11.4A4 4 0 1 1 12.6 8 4 4 0 0 1 16 11.4zM17.5 6.5h.01"/>',
}

# Icône associée à chaque valeur de la SOGEB
ICONES_VALEURS = {"passion": "flamme", "disponibilite": "casque", "rapidite": "eclair",
                  "fiabilite": "bouclier", "solidarite": "mains", "responsabilite": "feuille"}


@register.simple_tag
def icone(nom, taille=24):
    from django.utils.html import format_html
    from django.utils.safestring import mark_safe

    nom = ICONES_VALEURS.get(nom, nom)
    trace = ICONES.get(nom, ICONES["fleche"])
    return format_html(
        '<svg class="icone" width="{0}" height="{0}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">{1}</svg>',
        taille, mark_safe(trace),
    )


@register.filter
def mise_en_avant(texte):
    """Met en couleur les mots entourés d'astérisques : « Le réseau qui *relie* la Guinée »."""
    import re

    from django.utils.html import escape
    from django.utils.safestring import mark_safe

    return mark_safe(re.sub(r"\*(.+?)\*", r"<em>\1</em>", escape(texte)))


@register.filter
def sans_asterisques(texte):
    return (texte or "").replace("*", "")


@register.filter
def est_contact(page):
    """Vrai pour la page Contact, affichée en bouton à part dans l'en-tête."""
    return type(page).__name__ == "ContactPage"


@register.simple_tag
def static_frais(chemin):
    """URL d'un fichier statique qui change dès que le fichier change, pour que le navigateur ne garde pas
    une ancienne version en cache (poste de développement, lien de démonstration). En production, les noms de fichiers
    contiennent déjà une empreinte (ManifestStaticFilesStorage) : on ne touche à rien."""
    url = static(chemin)
    if "Manifest" not in settings.STORAGES["staticfiles"]["BACKEND"]:
        fichier = finders.find(chemin)
        if fichier:
            url = f"{url}?v={int(os.path.getmtime(fichier))}"
    return url


def _etoile(cx, cy, r, couleur):
    """Étoile à cinq branches (polygone SVG)."""
    import math
    pts = []
    for i in range(10):
        rayon = r if i % 2 == 0 else r * 0.382
        angle = math.radians(-90 + i * 36)
        pts.append(f"{cx + rayon * math.cos(angle):.2f},{cy + rayon * math.sin(angle):.2f}")
    return f'<polygon fill="{couleur}" points="{" ".join(pts)}"/>'


def _verticales(*couleurs):
    return "".join(f'<rect x="{i * 10}" width="10" height="20" fill="{c}"/>' for i, c in enumerate(couleurs))


def _horizontales(*couleurs):
    h = 20 / len(couleurs)
    return "".join(f'<rect y="{i * h:.2f}" width="30" height="{h:.2f}" fill="{c}"/>' for i, c in enumerate(couleurs))


def _liberia():
    bandes = "".join(f'<rect y="{i * 20 / 11:.2f}" width="30" height="{20 / 11:.2f}" fill="{"#bf0a30" if i % 2 == 0 else "#fff"}"/>'
                     for i in range(11))
    return bandes + '<rect width="9.1" height="9.1" fill="#002868"/>' + _etoile(4.55, 4.7, 3.2, "#fff")


DRAPEAUX = {
    "guinee": _verticales("#ce1126", "#fcd116", "#009460"),
    "senegal": _verticales("#00853f", "#fdef42", "#e31b23") + _etoile(15, 10, 3.6, "#00853f"),
    "mali": _verticales("#14b53a", "#fcd116", "#ce1126"),
    "cote d'ivoire": _verticales("#f77f00", "#fff", "#009e60"),
    "guinee-bissau": ('<rect width="30" height="10" fill="#fcd116"/><rect y="10" width="30" height="10" fill="#009e49"/>'
                      '<rect width="10" height="20" fill="#ce1126"/>' + _etoile(5, 10, 3.4, "#000")),
    "sierra leone": _horizontales("#1eb53a", "#fff", "#0072c6"),
    "liberia": _liberia(),
}


@register.simple_tag
def drapeau(pays, largeur=48):
    """Drapeau simplifié d'un pays voisin (SVG en ligne, sans image externe). Chaîne vide si inconnu."""
    import unicodedata
    cle = "".join(c for c in unicodedata.normalize("NFD", str(pays).lower()) if unicodedata.category(c) != "Mn")
    cle = cle.replace("’", "'").strip()
    trace = DRAPEAUX.get(cle)
    if not trace:
        return ""
    hauteur = round(largeur * 2 / 3)
    return mark_safe(f'<svg class="drapeau" viewBox="0 0 30 20" width="{largeur}" height="{hauteur}" aria-hidden="true" '
                     f'focusable="false">{trace}</svg>')


@register.simple_tag(takes_context=True)
def image_partage(context, page=None):
    """Adresse complète de l'image montrée quand un lien est partagé (WhatsApp, Facebook, LinkedIn…) :
    la photo de la page si elle en a une, sinon l'image aux couleurs de la SOGEB."""
    request = context.get("request")
    if request is None:
        return ""
    image = getattr(getattr(page, "specific", None), "image", None) if page else None
    if image is not None and hasattr(image, "get_rendition"):
        try:
            url = image.get_rendition("fill-1200x630|format-jpeg|jpegquality-80").url
        except Exception:  # fichier absent ou illisible : on garde l'image par défaut
            url = static("img/partage-sogeb.jpg")
    else:
        url = static("img/partage-sogeb.jpg")
    return request.build_absolute_uri(url)


# Icône propre à chaque service (par son adresse) ; à défaut, celle de son pilier
ICONES_SERVICES = {
    "liaisons-louees-nationales": "reseau",
    "capacite-internationale-transit-ip": "globe",
    "colocation-partage-infrastructures": "batiment",
    "colocation-racks": "serveur",
    "cloud-virtualisation": "nuage",
    "hebergement-services-collaboratifs": "courriel",
    "services-manages-soc-noc": "cadenas",
}


@register.filter
def icone_service(service):
    return ICONES_SERVICES.get(service.slug, "serveur" if getattr(service, "pilier", "") == "datacenter" else "reseau")
