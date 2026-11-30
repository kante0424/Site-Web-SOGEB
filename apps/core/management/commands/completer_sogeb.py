"""Ajoute au site les pages prévues après l'initialisation et applique les valeurs officielles.

La commande peut être lancée autant de fois qu'on veut : elle ne crée une page que si elle manque, ne remplace
l'organigramme que s'il est encore provisoire et ne corrige que les anciennes valeurs (voir apps/core/contenu_officiel.py).
Elle est appelée par LANCER_LE_SITE.bat, par scripts/deployer.sh et à la fin de initialiser_sogeb.
"""
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.core.contenu_officiel import corriger_contenus
from apps.home.contenu_par_defaut import MISSIONS
from apps.pages.models import OrganigrammePage, StandardPage


PHOTO_SIEGE = Path(__file__).resolve().parents[2] / "ressources" / "siege-sogeb.jpg"
TITRE_PHOTO_SIEGE = "Siège de la SOGEB"


def _direction(intitule, *services):
    return {"type": "direction",
            "value": {"intitule": intitule, "sigle": "", "responsable": "", "photo": None, "services": list(services)}}


def _entite(intitule):
    return {"type": "entite", "value": {"intitule": intitule, "sigle": "", "responsable": "", "photo": None}}


# Organigramme officiel transmis par la Direction (mise à jour du 18/12/2025). Les noms des responsables ne sont
# pas publiés : ils peuvent être ajoutés dans l'administration une fois la publication autorisée.
ORGANIGRAMME = dict(
    search_description="L'organisation de la SOGEB : Conseil d'administration, Direction générale, "
                       "directions et départements techniques.",
    introduction="La SOGEB est administrée par un Conseil d'administration. La Direction générale, appuyée par la "
                 "Direction générale adjointe, coordonne huit directions et trois départements techniques.",
    dg_intitule="Direction générale",
    rattachements=[_entite("Direction générale adjointe"), _entite("Direction du contrôle de gestion")],
    directions=[
        _direction("Direction technique", "Qualité de service (QoS)", "Service énergie", "Département Backbone",
                   "Département Datacenter", "Département Systèmes de sécurité et d'information"),
        _direction("Direction commerciale", "Division gestion de capacité et facturation", "Division recouvrement"),
        _direction("Direction marketing et communication", "Division communication et marketing"),
        _direction("Direction des finances et de la comptabilité", "Comptabilité", "Trésorerie"),
        _direction("Direction des ressources humaines", "Ressources humaines", "Hygiène, sécurité et environnement (HSE)"),
        _direction("Direction des affaires juridiques et de la conformité", "Affaires juridiques", "Conformité"),
        _direction("Direction des achats, de l'approvisionnement, de la logistique et du patrimoine",
                   "Logistique et patrimoine", "Magasin"),
    ],
)


def _section(titre, *paragraphes):
    return ("section", {"titre": titre, "texte": "".join(f"<p>{p}</p>" for p in paragraphes)})


def _texte_image(titre, texte, illustration, a_droite=True):
    return ("texte_image", {"titre": titre, "texte": f"<p>{texte}</p>", "image": None,
                            "illustration": illustration, "image_a_droite": a_droite})


class Command(BaseCommand):
    help = ("Ajoute les pages « Nos missions » et « Organigramme » sous « La SOGEB » si elles manquent, "
            "puis applique les chiffres et coordonnées officiels.")

    @transaction.atomic
    def handle(self, *args, **options):
        sogeb = StandardPage.objects.filter(slug="la-sogeb").first()
        if not sogeb:
            self.stdout.write("Page « La SOGEB » introuvable : rien à compléter.")
            return
        enfants = sogeb.get_children()

        if not enfants.filter(slug="missions").exists():
            missions = StandardPage(
                title="Nos missions", slug="missions", show_in_menus=True,
                seo_title="Missions de la SOGEB – Backbone national et data center",
                search_description="Gérer, exploiter, commercialiser et connecter : les missions de la SOGEB au "
                                   "service de la connectivité de la Guinée.",
                introduction="La SOGEB a pour rôle de faire du Backbone national à fibre optique une infrastructure "
                             "fiable, ouverte et utile à tout le pays.",
                corps=[
                    ("missions", {"titre": "", "missions": [
                        {"icone": i, "titre": t, "texte": x} for i, t, x in MISSIONS]}),
                    _texte_image(
                        "Gérer et exploiter le Backbone national",
                        "La SOGEB assure la gestion, l'exploitation et la maintenance du réseau de fibre optique qui "
                        "relie les 10 régions, les 44 préfectures et plus de 45 localités, ainsi que les liaisons "
                        "vers les pays voisins.", "fibre", True),
                    _texte_image(
                        "Héberger et protéger les données",
                        "Avec son data center Tier III, la SOGEB offre aux opérateurs, aux entreprises et aux "
                        "institutions un hébergement sécurisé et des services cloud supervisés en continu.",
                        "datacenter", False),
                    _texte_image(
                        "Accompagner la transformation numérique",
                        "En commercialisant les capacités du réseau auprès des opérateurs et fournisseurs d'accès, "
                        "la SOGEB contribue à rendre les services numériques accessibles sur tout le territoire.",
                        "reseau", True),
                ],
            )
            sogeb.add_child(instance=missions)
            missions.save_revision().publish()
            self.stdout.write(self.style.SUCCESS("Page « Nos missions » créée et publiée."))

        organigramme = OrganigrammePage.objects.first()
        if not organigramme:
            organigramme = OrganigrammePage(
                title="Organigramme", slug="organigramme", show_in_menus=True,
                seo_title="Organigramme de la SOGEB", **ORGANIGRAMME)
            sogeb.add_child(instance=organigramme)
            organigramme.save_revision().publish()
            self.stdout.write(self.style.SUCCESS("Page « Organigramme » créée et publiée (organigramme officiel)."))
        elif _organigramme_provisoire(organigramme):
            # Remplace le brouillon provisoire (deux directions sans services) par l'organigramme officiel
            version = organigramme.get_latest_revision_as_object()
            for champ, valeur in ORGANIGRAMME.items():
                setattr(version, champ, valeur)
            version.save_revision(log_action=True).publish()
            self.stdout.write(self.style.SUCCESS("Page « Organigramme » complétée et publiée (organigramme officiel)."))

        self.ajouter_photo_siege(sogeb)

        for element in corriger_contenus():
            self.stdout.write(self.style.SUCCESS(f"Mis à jour avec les valeurs officielles : {element}"))

    def ajouter_photo_siege(self, sogeb):
        """Photo du siège (provisoire, en attendant les photos officielles) en tête de la page « La SOGEB ».

        Ajoutée une seule fois : si elle est ensuite remplacée ou retirée dans l'administration, on n'y touche plus."""
        from django.core.files.images import ImageFile
        from wagtail.images import get_image_model

        Image = get_image_model()
        if Image.objects.filter(title=TITRE_PHOTO_SIEGE).exists():
            return
        with open(PHOTO_SIEGE, "rb") as f:
            photo = Image(title=TITRE_PHOTO_SIEGE)
            photo.file.save("siege-sogeb.jpg", ImageFile(f, name="siege-sogeb.jpg"), save=False)
            photo.save()
        page = sogeb.specific
        version = page.get_latest_revision_as_object()
        if version.image_id is None:
            a_publier = page.live and not page.has_unpublished_changes
            version.image = photo
            revision = version.save_revision(log_action=True)
            if a_publier:
                revision.publish()
            self.stdout.write(self.style.SUCCESS("Photo du siège ajoutée à la page « La SOGEB »."))


def _organigramme_provisoire(page):
    version = page.get_latest_revision_as_object()
    directions = version.directions.get_prep_value()
    return len(directions) <= 2 and not any(d["value"].get("services") for d in directions)
