"""Mise en cache des éléments communs à toutes les pages (en-tête, pied de page, chiffres clés, valeurs).

Ces éléments demandent plusieurs requêtes à la base de données à chaque visite alors qu'ils changent rarement.
Ils sont gardés en cache sous un numéro de version : dès qu'une page est publiée, retirée, déplacée ou supprimée,
ou que les paramètres du site, les chiffres clés ou les valeurs changent, le numéro augmente et tout est recalculé.
Les modifications faites dans l'administration apparaissent donc immédiatement sur le site.
"""
from django.core.cache import cache

CLE_VERSION = "contenu:version"


def version_contenu():
    version = cache.get(CLE_VERSION)
    if version is None:
        version = 1
        cache.add(CLE_VERSION, version, timeout=None)
    return version


def invalider(*args, **kwargs):
    """Récepteur de signaux : rend obsolète tout ce qui est en cache."""
    try:
        cache.incr(CLE_VERSION)
    except ValueError:  # clé absente (cache vidé ou redémarré)
        cache.set(CLE_VERSION, 2, timeout=None)


def connecter_signaux():
    from django.db.models.signals import post_delete, post_save
    from wagtail.signals import page_published, page_unpublished, post_page_move

    from apps.core.models import ChiffreCle, SiteSettings, Valeur

    for signal in (page_published, page_unpublished, post_page_move):
        signal.connect(invalider, dispatch_uid=f"sogeb-cache-{signal}")
    from wagtail.models import Page, Site

    for modele in (Page, Site, SiteSettings, ChiffreCle, Valeur):
        post_save.connect(invalider, sender=modele, dispatch_uid=f"sogeb-cache-save-{modele.__name__}")
        post_delete.connect(invalider, sender=modele, dispatch_uid=f"sogeb-cache-delete-{modele.__name__}")
