"""Ajoute au site les pages prévues après l'initialisation et applique les valeurs officielles.

La commande peut être lancée autant de fois qu'on veut : elle ne crée une page que si elle manque, ne remplace
l'organigramme que s'il est encore provisoire et ne corrige que les anciennes valeurs (voir apps/core/contenu_officiel.py).
Elle est appelée par LANCER_LE_SITE.bat, par scripts/deployer.sh et à la fin de initialiser_sogeb.
"""
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.core.contenu_officiel import corriger_contenus
from apps.core.roles import configurer_roles
from apps.home.contenu_par_defaut import MISSIONS
from apps.pages.models import OrganigrammePage, StandardPage


RESSOURCES = Path(__file__).resolve().parents[2] / "ressources"

# Photos officielles transmises par la Direction (décembre 2026) : une seule photo par page, en tête.
# Le titre sert aussi de texte alternatif. Les galeries détaillées viendront plus tard dans les actualités.
PHOTOS = {
    "data-center": ("photos/data-center.jpg", "Allée des baies du data center SOGEB"),
    "backbone-national": ("photos/backbone.jpg", "Déploiement de la fibre optique du Backbone national"),
    "la-sogeb": ("photos/siege.jpg", "Siège de la SOGEB"),
}
# Photos importées par les versions précédentes, remplacées par les officielles ci-dessus
ANCIENNES_PHOTOS = [
    "Siège de la SOGEB", "Allée des baies serveurs du data center SOGEB",
    "Système d'extinction automatique d'incendie du data center", "Salle des batteries assurant la continuité électrique",
    "Conteneurs techniques d'énergie du data center",
    "Supervision de l'énergie et de l'environnement du data center", "Architecture des services du data center SOGEB",
    "Déroulage de la fibre optique sur un chantier du Backbone national", "Écran de supervision du réseau Backbone",
    "Carte du Backbone national de Guinée (janvier 2020)",
]
TITRE_PHOTO_SIEGE = PHOTOS["la-sogeb"][1]
# Accueil, « Qui sommes-nous » : grande photo et vignette
VISUEL_SALLE = "Salle des baies du data center Tier III"
VISUEL_FIBRE = "La fibre du Backbone national"
# Page « Nos missions » : une image par mission (choix de la Direction, 15/12/2026)
IMAGES_MISSIONS = [
    ("Gérer et exploiter le Backbone national", "photos/missions-exploiter.jpg", "Technicien SOGEB au brassage de la fibre"),
    ("Héberger et protéger les données", "photos/missions-heberger.jpg", "Salle des batteries du data center"),
    ("Accompagner la transformation numérique", "photos/missions-transformation.jpg", "La fibre optique au service de la Guinée"),
]
# Page Backbone : une image à droite de trois sections (captures recadrées, sans bandeaux ni logos incrustés)
IMAGES_BACKBONE = [
    ("Une architecture redondante", "photos/architecture-services.jpg", "Architecture des services de la SOGEB"),
    ("Une énergie sécurisée", "photos/supervision-energie.jpg", "Supervision de l'énergie et de l'environnement"),
    ("Sécurité et supervision", "photos/supervision-reseau.jpg", "Supervision du réseau Backbone"),
]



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
    introduction="La SOGEB est administrée par un Conseil d'administration. La Direction générale, placée sous "
                 "son autorité, coordonne huit directions et trois départements techniques.",
    dg_intitule="Direction générale",
    rattachements=[_entite("Direction du contrôle de gestion")],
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
    help = ("Met à jour les rôles, ajoute les pages « Nos missions » et « Organigramme » sous « La SOGEB » si elles manquent, "
            "puis applique les chiffres et coordonnées officiels.")

    @transaction.atomic
    def handle(self, *args, **options):
        # Rôles à jour (Communication – Publication / Rédaction, DSSI – Administration technique)
        if configurer_roles():
            self.stdout.write("Rôles de l'administration à jour (Communication, DSSI).")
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

        elif self.retirer_direction_adjointe(organigramme):
            self.stdout.write(self.style.SUCCESS("Organigramme : Direction générale adjointe retirée."))

        self.retirer_page_simandou()
        self.mettre_photos_officielles()
        self.illustrer_page_backbone()
        self.galerie_data_center()
        self.visuels_accueil()
        self.illustrer_page_missions()
        self.montage_mission_exploiter()
        self.mission_exploiter_image_unique()
        self.mission_exploiter_pose_fibre()
        self.en_tete_missions()
        self.image_page_services()
        self.image_services_backbone()

        for element in corriger_contenus():
            self.stdout.write(self.style.SUCCESS(f"Mis à jour avec les valeurs officielles : {element}"))

    def retirer_direction_adjointe(self, organigramme):
        """Le Conseil d'administration coiffe directement la Direction générale : plus de Direction générale
        adjointe dans les rattachements (demande de la Direction, décembre 2026)."""
        def retirer(version):
            blocs = version.rattachements.get_prep_value()
            restants = [b for b in blocs if "adjoint" not in b["value"].get("intitule", "").lower()]
            if len(restants) == len(blocs):
                return False
            version.rattachements = restants
            version.introduction = version.introduction.replace(
                ", appuyée par la Direction générale adjointe,", ", placée sous son autorité,")
            return True

        return _modifier_page(organigramme, retirer)

    def retirer_page_simandou(self):
        """La rubrique « Simandou 2040 » ajoutée le 11/12/2026 est remplacée par le logo du programme sur l'accueil."""
        from wagtail.models import Page

        for page in Page.objects.filter(slug="simandou-2040"):
            page.delete()
            self.stdout.write(self.style.SUCCESS("Rubrique « Simandou 2040 » retirée (logo affiché sur l'accueil)."))

    def mettre_photos_officielles(self):
        """Une photo officielle en tête des pages Data center, Backbone et La SOGEB, et la photo du siège sur
        l'accueil. Remplace les anciennes photos importées (et leurs albums), puis les supprime de la médiathèque.
        Ne fait rien si c'est déjà fait : une photo choisie ensuite dans l'administration n'est jamais écrasée."""
        from wagtail.images import get_image_model
        from wagtail.models import Page

        from apps.home.models import HomePage

        Image = get_image_model()
        if Image.objects.filter(title__in=[t for f, t in PHOTOS.values() if t not in ANCIENNES_PHOTOS]).exists():
            return
        anciennes = list(Image.objects.filter(title__in=ANCIENNES_PHOTOS))
        ids_anciens = {i.pk for i in anciennes}
        # Libère les titres pour que les nouvelles photos puissent les reprendre
        for image in anciennes:
            image.title = f"{image.title} (ancienne)"
            image.save(update_fields=["title"])
        nouvelles = {slug: _importer_photo(titre, RESSOURCES / fichier) for slug, (fichier, titre) in PHOTOS.items()}
        if nouvelles.get("data-center"):
            # Point d'intérêt sous le logo incrusté en haut à droite : les recadrages le laissent hors champ
            photo = nouvelles["data-center"]
            photo.focal_point_x, photo.focal_point_y = photo.width // 2, round(photo.height * 0.62)
            photo.focal_point_width = photo.focal_point_height = photo.width // 3
            photo.save()

        def ancienne_ou_vide(image_id):
            return image_id is None or image_id in ids_anciens

        for slug, photo in nouvelles.items():
            page = Page.objects.filter(slug=slug).first()
            if not page or not photo:
                continue

            def remplacer(version, photo=photo):
                if ancienne_ou_vide(version.image_id):
                    version.image = photo
                if hasattr(version, "corps"):
                    blocs = version.corps.get_prep_value()
                    gardes = [b for b in blocs if not (b["type"] == "galerie" and set(b["value"]["images"]) <= ids_anciens)]
                    if len(gardes) != len(blocs):
                        version.corps = gardes
                return True

            _modifier_page(page, remplacer)

        accueil = HomePage.objects.first()
        if accueil and nouvelles.get("la-sogeb"):
            def accueil_photo(version):
                if not ancienne_ou_vide(version.presentation_image_id):
                    return False
                version.presentation_image = nouvelles["la-sogeb"]
                return True

            _modifier_page(accueil, accueil_photo)

        for image in anciennes:
            image.delete()
        self.stdout.write(self.style.SUCCESS("Photos officielles en place (data center, Backbone, siège)."))


    def galerie_data_center(self):
        _ajouter_galerie_data_center(self)

    def illustrer_page_backbone(self):
        """Transforme les trois sections de la page Backbone en « texte et image », image à droite. Une seule fois."""
        from apps.pages.models import InfrastructurePage

        page = InfrastructurePage.objects.filter(slug="backbone-national").first()
        if not page:
            return
        images = {titre: _importer_photo(alt, RESSOURCES / fichier) for titre, fichier, alt in IMAGES_BACKBONE}
        if not any(images.values()):
            return  # déjà fait

        def illustrer(version):
            blocs = version.corps.get_prep_value()
            for bloc in blocs:
                image = images.get(bloc["value"].get("titre")) if bloc["type"] == "section" else None
                if image:
                    bloc["type"] = "texte_image"
                    bloc["value"] = {"titre": bloc["value"]["titre"], "texte": bloc["value"]["texte"],
                                     "image": image.pk, "illustration": "reseau", "image_a_droite": True}
            version.corps = blocs
            return True

        _modifier_page(page, illustrer)
        self.stdout.write(self.style.SUCCESS("Page Backbone : trois images ajoutées à droite du texte."))

    def visuels_accueil(self):
        """Accueil, bloc « Qui sommes-nous » : la salle des baies en grande photo (avec la pastille Tier III) et la
        fibre du Backbone en vignette (visuels choisis par la Direction). Une seule fois.
        Défait aussi la version du 11/12/2026 qui avait placé ces deux visuels sur la page « La SOGEB »."""
        from wagtail.images import get_image_model

        from apps.home.models import HomePage

        salle = _importer_photo(VISUEL_SALLE, RESSOURCES / "photos/accueil-datacenter.jpg")
        Image = get_image_model()
        fibre = Image.objects.filter(title=VISUEL_FIBRE).first() or _importer_photo(
            VISUEL_FIBRE, RESSOURCES / "photos/accueil-fibre.jpg")
        if not salle:
            return  # déjà fait

        sogeb = StandardPage.objects.filter(slug="la-sogeb").first()
        if sogeb:
            def remettre_section(version):
                blocs = version.corps.get_prep_value()
                illustres = [b for b in blocs if b["type"] == "texte_image"
                             and b["value"].get("titre") in ("Qui sommes-nous", "Un data center Tier III")]
                if not illustres:
                    return False
                texte = "".join(b["value"]["texte"] for b in illustres)
                nouveaux, place = [], False
                for b in blocs:
                    if b in illustres:
                        if not place:
                            nouveaux.append({"type": "section", "value": {"titre": "Qui sommes-nous", "texte": texte}})
                            place = True
                    else:
                        nouveaux.append(b)
                version.corps = nouveaux
                return True

            _modifier_page(sogeb, remettre_section)
        Image.objects.filter(title="Le data center Tier III de la SOGEB").delete()

        accueil = HomePage.objects.first()
        if accueil:
            def placer(version):
                actuelle = version.presentation_image
                if actuelle is None or actuelle.title == TITRE_PHOTO_SIEGE:
                    version.presentation_image = salle
                if version.presentation_vignette_id is None and fibre:
                    version.presentation_vignette = fibre
                return True

            _modifier_page(accueil, placer)
        self.stdout.write(self.style.SUCCESS("Accueil : salle des baies (Tier III) et fibre du Backbone dans « Qui sommes-nous »."))
    def illustrer_page_missions(self):
        """Page « Nos missions » : une photo à la place de l'illustration de chaque bloc. Une seule fois ; une image
        déjà choisie dans l'administration n'est pas remplacée."""
        page = StandardPage.objects.filter(slug="missions").first()
        if not page:
            return
        images = {titre: _importer_photo(alt, RESSOURCES / fichier) for titre, fichier, alt in IMAGES_MISSIONS}
        if not any(images.values()):
            return  # déjà fait

        def illustrer(version):
            blocs = version.corps.get_prep_value()
            for b in blocs:
                image = images.get(b["value"].get("titre")) if b["type"] == "texte_image" else None
                if image and not b["value"].get("image"):
                    b["value"]["image"] = image.pk
            version.corps = blocs
            return True

        _modifier_page(page, illustrer)
        self.stdout.write(self.style.SUCCESS("Page « Nos missions » : trois photos ajoutées."))

    def montage_mission_exploiter(self):
        """« Gérer et exploiter le Backbone national » : le technicien et la pose de fibre côte à côte (15/12/2026).
        Remplace seulement la photo du technicien posée automatiquement."""
        from wagtail.images import get_image_model

        page = StandardPage.objects.filter(slug="missions").first()
        if not page:
            return
        montage = _importer_photo("Exploitation et déploiement du Backbone par les équipes SOGEB",
                                  RESSOURCES / "photos/missions-exploiter-duo.jpg")
        if not montage:
            return  # déjà fait
        ancienne = get_image_model().objects.filter(title=IMAGES_MISSIONS[0][2]).first()

        def remplacer(version):
            blocs = version.corps.get_prep_value()
            for b in blocs:
                if (b["type"] == "texte_image" and b["value"].get("titre") == IMAGES_MISSIONS[0][0]
                        and b["value"].get("image") in (None, getattr(ancienne, "pk", None))):
                    b["value"]["image"] = montage.pk
            version.corps = blocs
            return True

        _modifier_page(page, remplacer)
        self.stdout.write(self.style.SUCCESS("Page « Nos missions » : montage technicien et pose de fibre."))

    def mission_exploiter_image_unique(self):
        """Le montage technicien + pose de fibre rognait trop les deux photos : on revient à la seule photo du
        technicien, entière (demande du 15/12/2026). Ne touche pas une photo choisie dans l'administration."""
        from wagtail.images import get_image_model

        page = StandardPage.objects.filter(slug="missions").first()
        Image = get_image_model()
        montage = Image.objects.filter(title="Exploitation et déploiement du Backbone par les équipes SOGEB").first()
        technicien = Image.objects.filter(title=IMAGES_MISSIONS[0][2]).first()
        if not (page and montage and technicien):
            return

        def remettre(version):
            blocs = version.corps.get_prep_value()
            change = False
            for b in blocs:
                if b["type"] == "texte_image" and b["value"].get("image") == montage.pk:
                    b["value"]["image"] = technicien.pk
                    change = True
            version.corps = blocs
            return change

        if _modifier_page(page, remettre):
            self.stdout.write(self.style.SUCCESS("Page « Nos missions » : une seule photo (technicien) pour le Backbone."))

    def mission_exploiter_pose_fibre(self):
        """« Gérer et exploiter le Backbone national » : la pose de la fibre en bord de route, seule et entière, à la
        place du technicien (demande du 15/12/2026). Ne touche pas une photo choisie dans l'administration."""
        from wagtail.images import get_image_model

        page = StandardPage.objects.filter(slug="missions").first()
        if not page:
            return
        pose = _importer_photo("Pose de la fibre du Backbone en bord de route",
                               RESSOURCES / "photos/missions-exploiter-pose.jpg")
        if not pose:
            return  # déjà fait
        Image = get_image_model()
        remplacables = {None} | set(Image.objects.filter(title__in=[
            IMAGES_MISSIONS[0][2], "Exploitation et déploiement du Backbone par les équipes SOGEB"]).values_list("pk", flat=True))

        def placer(version):
            blocs = version.corps.get_prep_value()
            change = False
            for b in blocs:
                if (b["type"] == "texte_image" and b["value"].get("titre") == IMAGES_MISSIONS[0][0]
                        and b["value"].get("image") in remplacables):
                    b["value"]["image"] = pose.pk
                    change = True
            version.corps = blocs
            return change

        if _modifier_page(page, placer):
            self.stdout.write(self.style.SUCCESS("Page « Nos missions » : pose de la fibre pour le Backbone."))

    def en_tete_missions(self):
        """En-tête de « Nos missions » : la vue aérienne de la ville connectée au lieu de l'illustration fibre
        (demande du 15/12/2026). Ne remplace pas une image choisie dans l'administration."""
        page = StandardPage.objects.filter(slug="missions").first()
        if not page:
            return
        image = _importer_photo("Ville connectée par le Backbone national", RESSOURCES / "photos/missions-ville.jpg")
        if not image:
            return  # déjà fait

        def placer(version):
            if version.image_id is not None:
                return False
            version.image = image
            return True

        if _modifier_page(page, placer):
            self.stdout.write(self.style.SUCCESS("Page « Nos missions » : vue de la ville connectée en en-tête."))

    def image_page_services(self):
        """Page « Services » : la fibre et l'allée des baies côte à côte en tête de page (choix du 15/12/2026)."""
        from apps.services.models import ServiceIndexPage

        page = ServiceIndexPage.objects.first()
        if not page:
            return
        image = _importer_photo("Fibre optique et data center de la SOGEB", RESSOURCES / "photos/services.jpg")
        if not image:
            return  # déjà fait

        def placer(version):
            if version.image_id is not None:
                return False
            version.image = image
            return True

        _modifier_page(page, placer)
        self.stdout.write(self.style.SUCCESS("Page « Services » : image fibre et data center en tête."))

    def image_services_backbone(self):
        """Page « Services » : l'image du Backbone (câble et carte) en principale et le technicien en vignette dans
        l'angle bas (choix du 15/12/2026). Remplace seulement l'image fibre + baies posée automatiquement."""
        from wagtail.images import get_image_model

        from apps.services.models import ServiceIndexPage

        page = ServiceIndexPage.objects.first()
        if not page:
            return
        principale = _importer_photo("Le Backbone national de la SOGEB", RESSOURCES / "photos/services-backbone.jpg")
        if not principale:
            return  # déjà fait
        vignette = _importer_photo("Technicien SOGEB en salle des baies", RESSOURCES / "photos/services-technicien.jpg")
        ancienne = get_image_model().objects.filter(title="Fibre optique et data center de la SOGEB").first()

        def placer(version):
            if version.image_id not in (None, getattr(ancienne, "pk", None)):
                return False
            version.image = principale
            if version.vignette_id is None:
                version.vignette = vignette
            return True

        if _modifier_page(page, placer):
            self.stdout.write(self.style.SUCCESS("Page « Services » : image du Backbone et vignette du technicien."))


GALERIE_DATA_CENTER = "Le data center en images"
# Photos transmises par la Communication (11/12/2026), ajoutées en album le 18/12/2026.
# Titres distincts de ANCIENNES_PHOTOS pour ne pas être retirées par mettre_photos_officielles.
IMAGES_GALERIE_DATA_CENTER = [
    ("photos/galerie-dc-baies.jpg", "Couloir des baies sécurisées du data center"),
    ("photos/galerie-dc-incendie.jpg", "Détection et extinction automatiques d'incendie"),
    ("photos/galerie-dc-batteries.jpg", "Salle des batteries de secours"),
    ("photos/galerie-dc-conteneurs.jpg", "Conteneurs d'énergie du data center"),
]


def _ajouter_galerie_data_center(commande):
    """Ajoute l'album « Le data center en images » à la fin de la page Data center. Une seule fois : si les photos
    sont déjà dans la médiathèque, rien n'est fait (un album retiré dans l'administration n'est donc pas remis)."""
    from apps.pages.models import InfrastructurePage

    page = InfrastructurePage.objects.filter(slug="data-center").first()
    if not page:
        return
    photos = [_importer_photo(titre, RESSOURCES / fichier) for fichier, titre in IMAGES_GALERIE_DATA_CENTER]
    if not all(photos):
        return  # déjà fait

    def ajouter(version):
        # Un album du même titre dont toutes les photos ont disparu de la médiathèque est remplacé
        from wagtail.images import get_image_model

        existantes = set(get_image_model().objects.values_list("pk", flat=True))
        blocs = [b for b in version.corps.get_prep_value()
                 if not (b["type"] == "galerie" and b["value"].get("titre") == GALERIE_DATA_CENTER
                         and not existantes.intersection(b["value"].get("images") or []))]
        blocs.append({"type": "galerie", "value": {"titre": GALERIE_DATA_CENTER, "images": [p.pk for p in photos]}})
        version.corps = blocs
        return True

    if _modifier_page(page, ajouter):
        commande.stdout.write(commande.style.SUCCESS("Page Data center : album de 4 photos ajouté."))


def _importer_photo(titre, chemin):
    """Importe une photo dans la médiathèque Wagtail, une seule fois. Renvoie None si elle y est déjà (par son
    titre) : une photo remplacée ou retirée dans l'administration n'est donc jamais remise."""
    from django.core.files.images import ImageFile
    from wagtail.images import get_image_model

    Image = get_image_model()
    if Image.objects.filter(title=titre).exists():
        return None
    with open(chemin, "rb") as f:
        photo = Image(title=titre)
        photo.file.save(Path(chemin).name, ImageFile(f, name=Path(chemin).name), save=False)
        photo.save()
    return photo


def _modifier_page(page, modifier):
    """Applique `modifier` à la dernière version de la page, puis publie si la page était publiée sans brouillon
    en attente. `modifier` renvoie True si quelque chose a changé."""
    page = page.specific
    version = page.get_latest_revision_as_object()
    a_publier = page.live and not page.has_unpublished_changes
    if not modifier(version):
        return False
    revision = version.save_revision(log_action=True)
    if a_publier:
        revision.publish()
    return True

def _organigramme_provisoire(page):
    version = page.get_latest_revision_as_object()
    directions = version.directions.get_prep_value()
    return len(directions) <= 2 and not any(d["value"].get("services") for d in directions)
