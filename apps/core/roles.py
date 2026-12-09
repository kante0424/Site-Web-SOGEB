"""Rôles de l'administration et circuit de validation. Idempotent : peut être relancé à chaque mise à jour.

| Groupe                              | Pour qui                    | Droits                                                    |
|-------------------------------------|-----------------------------|-----------------------------------------------------------|
| Communication – Publication         | Direction communication     | Rédiger, publier, images, documents, coordonnées, chiffres |
| Communication – Rédaction           | Contributeurs occasionnels  | Rédiger et soumettre à validation, sans publier           |
| DSSI – Administration technique     | DSSI                        | Tout le contenu + comptes, rôles, réglages, état du site  |

Le superutilisateur reste réservé à la maintenance (une ou deux personnes).
"""
from django.contrib.auth.models import Group, Permission
from wagtail.models import (
    Collection, GroupApprovalTask, GroupCollectionPermission, GroupPagePermission, Page, Workflow, WorkflowPage,
    WorkflowTask,
)

PUBLICATION = "Communication – Publication"
REDACTION = "Communication – Rédaction"
DSSI = "DSSI – Administration technique"
ANCIENS_NOMS = {"Éditeurs": PUBLICATION, "Contributeurs": REDACTION}


def _perm(app, codename):
    return Permission.objects.get(content_type__app_label=app, codename=codename)


def _groupe(nom):
    for ancien, nouveau in ANCIENS_NOMS.items():
        if nouveau == nom and not Group.objects.filter(name=nom).exists():
            Group.objects.filter(name=ancien).update(name=nom)  # garde les membres et le circuit de validation
    return Group.objects.get_or_create(name=nom)[0]


def configurer_roles(accueil=None):
    accueil = accueil or Page.objects.filter(depth=2).first()
    if accueil is None:
        return None
    publication, redaction, dssi = _groupe(PUBLICATION), _groupe(REDACTION), _groupe(DSSI)
    acces_admin = _perm("wagtailadmin", "access_admin")
    for groupe in (publication, redaction, dssi):
        groupe.permissions.add(acces_admin)

    # Pages
    pages_redaction = ["add_page", "change_page"]
    pages_publication = pages_redaction + ["publish_page", "lock_page", "unlock_page", "bulk_delete_page"]
    for groupe, codes in ((redaction, pages_redaction), (publication, pages_publication),
                          (dssi, pages_publication)):
        for code in codes:
            GroupPagePermission.objects.get_or_create(group=groupe, page=accueil, permission=_perm("wagtailcore", code))

    # Images et documents
    racine = Collection.get_first_root_node()
    base = [("wagtailimages", "add_image"), ("wagtailimages", "choose_image"),
            ("wagtaildocs", "add_document"), ("wagtaildocs", "choose_document")]
    complet = base + [("wagtailimages", "change_image"), ("wagtailimages", "delete_image"),
                      ("wagtaildocs", "change_document"), ("wagtaildocs", "delete_document")]
    dossiers = [("wagtailcore", f"{a}_collection") for a in ("add", "change", "delete")]
    for groupe, liste in ((redaction, base), (publication, complet), (dssi, complet + dossiers)):
        for app, code in liste:
            GroupCollectionPermission.objects.get_or_create(group=groupe, collection=racine, permission=_perm(app, code))

    # Contenus communs : coordonnées, chiffres clés, valeurs, redirections des anciennes adresses
    contenus = [
        _perm("core", "change_sitesettings"),
        *[_perm("core", f"{a}_{m}") for m in ("chiffrecle", "valeur") for a in ("add", "change", "delete", "view")],
        *[_perm("wagtailredirects", f"{a}_redirect") for a in ("add", "change", "delete")],
    ]
    publication.permissions.add(*contenus)

    # DSSI : en plus, comptes et rôles, sites, circuits de validation, état du site
    dssi.permissions.add(
        *contenus,
        *[_perm("auth", f"{a}_user") for a in ("add", "change", "delete")],
        *[_perm("auth", f"{a}_group") for a in ("add", "change", "delete")],
        *[_perm("wagtailcore", f"{a}_site") for a in ("add", "change")],
        *[_perm("wagtailcore", f"{a}_{m}") for m in ("workflow", "task") for a in ("add", "change")],
        _perm("wagtailcore", "view_logentry") if Permission.objects.filter(codename="view_logentry").exists()
        else acces_admin,
        _perm("supervision", "voir_etat_site"),
        _perm("supervision", "change_incident"),
    )

    # Circuit de validation : ce qu'un rédacteur soumet est relu par la communication (ou la DSSI)
    tache = GroupApprovalTask.objects.filter(name="Relecture par la communication").first()
    if tache is None:
        tache = GroupApprovalTask.objects.create(name="Relecture par la communication")
        workflow = Workflow.objects.create(name="Validation communication")
        WorkflowTask.objects.create(workflow=workflow, task=tache.task_ptr, sort_order=0)
        WorkflowPage.objects.update_or_create(page=accueil, defaults={"workflow": workflow})
    tache.groups.set([publication, dssi])

    # Groupes anglais créés d'office par Wagtail (« Editors », « Moderators ») : retirés s'ils sont vides,
    # pour que la liste des rôles reste claire. Le circuit par défaut associé est désactivé.
    for nom in ("Editors", "Moderators"):
        Group.objects.filter(name=nom, user__isnull=True).delete()
    for tache_defaut in GroupApprovalTask.objects.filter(name="Moderators approval"):
        if not tache_defaut.groups.exists():
            Workflow.objects.filter(name="Moderators approval").update(active=False)
    return publication, redaction, dssi
