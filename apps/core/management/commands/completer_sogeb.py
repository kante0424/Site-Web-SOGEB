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


PHOTO_SIEGE = Path(__file__).resolve().parents[2] / "ressources" / "siege-sogeb.jpg"
TITRE_PHOTO_SIEGE = "Siège de la SOGEB"
# Photos du data center retouchées (novembre 2026) ; le titre sert aussi de texte alternatif
DOSSIER_PHOTOS = PHOTO_SIEGE.parent / "datacenter"
PHOTOS_DATACENTER = [
    ("baies.jpg", "Allée des baies serveurs du data center SOGEB"),
    ("incendie.jpg", "Système d'extinction automatique d'incendie du data center"),
    ("batteries.jpg", "Salle des batteries assurant la continuité électrique"),
    ("conteneurs.jpg", "Conteneurs techniques d'énergie du data center"),
]

# Photos publiées par la SOGEB sur sa page Facebook (décembre 2026). Les visuels générés par IA ne sont pas repris.
DOSSIER_BACKBONE = PHOTO_SIEGE.parent / "backbone"
PHOTOS_BACKBONE = [
    ("chantier-fibre.jpg", "Déroulage de la fibre optique sur un chantier du Backbone national"),
    ("supervision-reseau.jpg", "Écran de supervision du réseau Backbone"),
    ("carte-backbone-2020.jpg", "Carte du Backbone national de Guinée (janvier 2020)"),
]
PHOTOS_DATACENTER_SUPPLEMENT = [
    ("supervision-energie.jpg", "Supervision de l'énergie et de l'environnement du data center"),
    ("architecture-services.jpg", "Architecture des services du data center SOGEB"),
]

# Simandou 2040 : faits publics (loi-plan adoptée par le CNT le 5 mars 2026, site officiel simandou2040.gn).
# La liste des partenaires n'est pas encore connue : une phrase d'attente la remplace.
SIMANDOU = dict(
    title="Simandou 2040", slug="simandou-2040", show_in_menus=True,
    seo_title="Simandou 2040 et le numérique – SOGEB",
    search_description="Simandou 2040, le programme de transformation de la Guinée, et la place du Backbone national "
                       "et du data center de la SOGEB dans son pilier infrastructures et technologies.",
    introduction="Simandou 2040 est le programme national de transformation économique et sociale de la Guinée à "
                 "l'horizon 2040. Le numérique y figure dans le pilier « Infrastructures, transports et technologies ».",
)


def _corps_simandou():
    return [
        ("chiffres", {"titre": "Le programme en chiffres", "chiffres": [
            {"valeur": "200", "unite": "Md $", "libelle": "d'investissements prévus"},
            {"valeur": "122", "unite": "", "libelle": "méga-projets"},
            {"valeur": "5", "unite": "", "libelle": "piliers stratégiques"},
            {"valeur": "95", "unite": "%", "libelle": "de couverture numérique visée en 2040"},
        ]}),
        _section("Un programme national",
                 "Issu des orientations données en Conseil des ministres le 30 mai 2024, Simandou 2040 a été remis au "
                 "Président de la République le 28 octobre 2025. Le Conseil national de la transition a adopté la "
                 "loi-plan 2026-2040 et la loi-programme 2026-2030 le 5 mars 2026.",
                 "Le programme s'organise en trois phases : les infrastructures (2025-2030), la transformation "
                 "industrielle (2030-2035), puis la diversification et l'intégration régionale (2035-2040)."),
        ("liste", {"titre": "Les cinq piliers", "elements": [
            "Agriculture, industrie alimentaire et commerce", "Éducation et culture",
            "Infrastructures, transports et technologies", "Économie, finance et assurance", "Santé et bien-être"]}),
        _section("La place du numérique",
                 "Le pilier « Infrastructures, transports et technologies » vise une couverture numérique de 95 % du "
                 "territoire d'ici 2040. Le Backbone national à fibre optique, qui relie déjà les 10 régions et les "
                 "44 préfectures, et le data center Tier III que la SOGEB gère et exploite constituent le socle de "
                 "cette ambition."),
        _section("Nos partenaires",
                 "La liste des partenaires associés à la SOGEB dans le cadre de Simandou 2040 sera publiée "
                 "prochainement."),
        ("bouton", {"texte": "Site officiel Simandou 2040", "page": None,
                    "lien_externe": "https://www.simandou2040.gn/"}),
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

        self.ajouter_photo_siege(sogeb)
        self.ajouter_photos_datacenter()
        self.completer_album_datacenter()
        simandou = self.ajouter_page_simandou(sogeb.get_parent())
        if self.ajouter_photos_backbone():
            self.garnir_accueil(simandou)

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

    def ajouter_photo_siege(self, sogeb):
        """Photo du siège (provisoire, en attendant les photos officielles) en tête de la page « La SOGEB »."""
        photo = _importer_photo(TITRE_PHOTO_SIEGE, PHOTO_SIEGE)
        if not photo:
            return

        def placer(version):
            if version.image_id is not None:
                return False
            version.image = photo
            return True

        if _modifier_page(sogeb, placer):
            self.stdout.write(self.style.SUCCESS("Photo du siège ajoutée à la page « La SOGEB »."))

    def ajouter_photos_datacenter(self):
        """Photos du data center : la première en tête de page, toutes dans un album en fin de page."""
        from apps.pages.models import InfrastructurePage

        page = InfrastructurePage.objects.filter(slug="data-center").first()
        if not page:
            return
        photos = [p for p in (_importer_photo(t, DOSSIER_PHOTOS / f) for f, t in PHOTOS_DATACENTER) if p]
        if not photos:
            return  # déjà importées : si elles ont été changées dans l'administration, on n'y touche plus

        def completer(version):
            if version.image_id is None:
                version.image = photos[0]
            blocs = version.corps.get_prep_value()
            if not any(b["type"] == "galerie" for b in blocs):
                blocs.append({"type": "galerie", "value": {"titre": "Le data center en images",
                                                           "images": [p.pk for p in photos]}})
                version.corps = blocs
            return True

        _modifier_page(page, completer)
        self.stdout.write(self.style.SUCCESS("Photos du data center ajoutées (en-tête et album)."))

    def completer_album_datacenter(self):
        """Ajoute les captures de supervision et d'architecture à l'album du data center (une seule fois)."""
        from apps.pages.models import InfrastructurePage

        page = InfrastructurePage.objects.filter(slug="data-center").first()
        if not page:
            return
        photos = [p for p in (_importer_photo(t, DOSSIER_PHOTOS / f) for f, t in PHOTOS_DATACENTER_SUPPLEMENT) if p]
        if not photos:
            return

        def completer(version):
            blocs = version.corps.get_prep_value()
            album = next((b for b in blocs if b["type"] == "galerie"), None)
            if album:
                album["value"]["images"] = list(album["value"]["images"]) + [p.pk for p in photos]
            else:
                blocs.append({"type": "galerie", "value": {"titre": "Le data center en images",
                                                           "images": [p.pk for p in photos]}})
            version.corps = blocs
            return True

        _modifier_page(page, completer)
        self.stdout.write(self.style.SUCCESS("Album du data center complété (supervision, architecture)."))

    def ajouter_photos_backbone(self):
        """Photos du Backbone : le chantier en tête de page, toutes dans un album. Renvoie True au premier import."""
        from apps.pages.models import InfrastructurePage

        photos = [p for p in (_importer_photo(t, DOSSIER_BACKBONE / f) for f, t in PHOTOS_BACKBONE) if p]
        if not photos:
            return False
        page = InfrastructurePage.objects.filter(slug="backbone-national").first()
        if page:
            def completer(version):
                if version.image_id is None:
                    version.image = photos[0]
                blocs = version.corps.get_prep_value()
                if not any(b["type"] == "galerie" for b in blocs):
                    blocs.append({"type": "galerie", "value": {"titre": "Le Backbone en images",
                                                               "images": [p.pk for p in photos]}})
                    version.corps = blocs
                return True

            _modifier_page(page, completer)
            self.stdout.write(self.style.SUCCESS("Photos du Backbone ajoutées (en-tête et album)."))
        return True

    def ajouter_page_simandou(self, accueil):
        """Page « Simandou 2040 » au premier niveau du menu, si elle n'existe pas encore."""
        existante = StandardPage.objects.filter(slug=SIMANDOU["slug"]).first()
        if existante or accueil is None:
            return existante
        page = StandardPage(corps=_corps_simandou(), **SIMANDOU)
        accueil.specific.add_child(instance=page)
        page.save_revision().publish()
        self.stdout.write(self.style.SUCCESS("Page « Simandou 2040 » créée et publiée."))
        return page

    def garnir_accueil(self, simandou):
        """Accueil : photo du siège dans « Qui sommes-nous », mosaïque de six photos, lien vers Simandou 2040.
        Appelée une seule fois (au premier import des photos du Backbone) : un choix fait ensuite dans
        l'administration n'est jamais écrasé."""
        from wagtail.images import get_image_model

        from apps.home.models import HomePage

        accueil = HomePage.objects.first()
        if not accueil:
            return
        Image = get_image_model()
        par_titre = {i.title: i for i in Image.objects.filter(title__in=[
            TITRE_PHOTO_SIEGE, *(t for _, t in PHOTOS_DATACENTER), *(t for _, t in PHOTOS_BACKBONE)])}
        pages = {p.slug: p for p in accueil.get_descendants().filter(
            slug__in=["la-sogeb", "backbone-national", "data-center"])}
        mosaique = [
            (PHOTOS_DATACENTER[0][1], "Le data center Tier III", "data-center"),
            (PHOTOS_BACKBONE[0][1], "Déploiement de la fibre", "backbone-national"),
            (TITRE_PHOTO_SIEGE, "Le siège de la SOGEB", "la-sogeb"),
            (PHOTOS_BACKBONE[1][1], "Supervision du réseau 24 h/24", "backbone-national"),
            (PHOTOS_DATACENTER[2][1], "Énergie sécurisée", "data-center"),
            (PHOTOS_DATACENTER[3][1], "Conteneurs d'énergie", "data-center"),
        ]

        def garnir(version):
            if version.presentation_image_id is None and TITRE_PHOTO_SIEGE in par_titre:
                version.presentation_image = par_titre[TITRE_PHOTO_SIEGE]
            if not len(version.galerie):
                version.galerie = [("photo", {"image": par_titre[t], "legende": legende, "lien": pages.get(slug)})
                                   for t, legende, slug in mosaique if t in par_titre]
            if version.simandou_page_id is None and simandou:
                version.simandou_page = simandou
            return True

        _modifier_page(accueil, garnir)
        self.stdout.write(self.style.SUCCESS("Accueil : photo du siège, mosaïque de photos et lien Simandou 2040."))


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
