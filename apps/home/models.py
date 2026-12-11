from django.db import models
from wagtail.admin.panels import FieldPanel, MultiFieldPanel, ObjectList, TabbedInterface
from wagtail.fields import StreamField
from wagtail.models import Page

from apps.core.blocks import CorpsBlock, MissionBlock, PhotoBlock  # noqa: F401 (MissionBlock : référencé par les migrations)


class HomePage(Page):
    surtitre = models.CharField(max_length=60, default="Infrastructure numérique nationale", blank=True,
                                help_text="Petite ligne dorée au-dessus du titre.")
    accroche = models.CharField(
        max_length=120,
        help_text="Titre principal de la page d'accueil (H1). Entourer un mot d'astérisques pour le mettre en "
                  "couleur, par exemple : Le réseau qui *relie* la Guinée.",
    )
    sous_titre = models.TextField(max_length=300, blank=True)
    image_banniere = models.ForeignKey(
        "wagtailimages.Image", null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
        help_text="Photographie réelle d'une infrastructure SOGEB, format paysage, 1920 px de large au minimum.",
    )
    bouton_texte = models.CharField(max_length=40, default="Découvrir nos services")
    bouton_page = models.ForeignKey("wagtailcore.Page", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    backbone_titre = models.CharField(max_length=80, default="Backbone national")
    backbone_texte = models.TextField(max_length=400, blank=True)
    backbone_page = models.ForeignKey("wagtailcore.Page", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    datacenter_titre = models.CharField(max_length=80, default="Data center Tier III")
    datacenter_texte = models.TextField(max_length=400, blank=True)
    datacenter_page = models.ForeignKey("wagtailcore.Page", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    presentation_titre = models.CharField(
        "Titre", max_length=120, blank=True, default="Un acteur stratégique du numérique en Guinée")
    presentation_texte = models.TextField(
        "Texte", max_length=700, blank=True,
        default="La SOGEB gère et exploite le Backbone national à fibre optique, qui relie les 10 régions, "
                "les 44 préfectures et plus de 45 localités. Avec son data center Tier III, elle accompagne "
                "opérateurs, entreprises et institutions dans la transformation numérique de la Guinée.")
    presentation_points = models.TextField(
        "Points forts", max_length=400, blank=True,
        default="Infrastructure publique au service de l'État\nRéseau interconnecté aux pays voisins\n"
                "Data center Tier III supervisé 24 h/24",
        help_text="Un point par ligne.")
    presentation_image = models.ForeignKey(
        "wagtailimages.Image", null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
        verbose_name="Image", help_text="Photo des équipes ou d'une infrastructure. Vide : illustration par défaut.")
    bouton_secondaire = models.CharField("Texte du second bouton", max_length=40, default="Le Backbone national",
                                         blank=True, help_text="Mène à la page Backbone. Vide : bouton masqué.")
    points_confiance = models.TextField(
        "Points de confiance", max_length=200, blank=True,
        default="Infrastructure publique\nCouverture nationale\nSupervision 24h/24",
        help_text="Petites lignes sous les boutons de la bannière. Une par ligne, trois au plus.")
    carte_titre = models.CharField("Titre de la carte", max_length=60, default="Réseau Backbone – vue d'ensemble")
    badge_titre = models.CharField("Badge : titre", max_length=20, blank=True, default="Tier III",
                                   help_text="Pastille dorée sur la photo de présentation. Vide : masquée.")
    badge_texte = models.CharField("Badge : texte", max_length=40, blank=True, default="Data center national")
    missions_titre = models.CharField("Titre de la section missions", max_length=80, default="Nos missions")
    piliers_titre = models.CharField("Titre de la section", max_length=80, default="Transport & hébergement de données")
    services_titre = models.CharField("Titre de la section services", max_length=80, default="Nos services")
    services_intro = models.CharField(
        "Phrase d'introduction", max_length=200, blank=True,
        default="Des solutions pour les opérateurs, les FAI, les entreprises et les institutions.")
    appel_titre = models.CharField("Titre", max_length=100, default="Un projet de connectivité ou d'hébergement ?")
    appel_texte = models.CharField(
        "Texte", max_length=240, blank=True,
        default="Nos équipes étudient votre besoin et vous proposent une offre adaptée. Tarifs sur demande.")
    appel_bouton = models.CharField("Texte du bouton", max_length=40, default="Nous contacter")
    galerie_titre = models.CharField("Titre de la mosaïque", max_length=80, blank=True,
                                     default="Nos infrastructures en images")
    galerie = StreamField([("photo", PhotoBlock())], blank=True, max_num=6, verbose_name="Photos",
                          help_text="Six photos au plus. La première est affichée en grand.")
    simandou_afficher = models.BooleanField("Afficher la section Simandou 2040", default=True)
    simandou_titre = models.CharField("Titre", max_length=100, default="Simandou 2040")
    simandou_texte = models.TextField(
        "Texte", max_length=600, blank=True,
        default="Simandou 2040 est le programme national de transformation économique et sociale de la Guinée. "
                "Il structure 122 méga-projets autour de cinq piliers. Le pilier « Infrastructures, transports et "
                "technologies » vise une couverture numérique de 95 % du territoire d'ici 2040 : le Backbone "
                "national et le data center de la SOGEB en sont des fondations.")
    simandou_piliers = models.TextField(
        "Piliers", max_length=500, blank=True,
        default="Agriculture, industrie alimentaire et commerce\nÉducation et culture\n"
                "Infrastructures, transports et technologies\nÉconomie, finance et assurance\nSanté et bien-être",
        help_text="Un pilier par ligne. Le pilier qui contient « technologies » est mis en avant.")
    simandou_partenaires = models.CharField(
        "Phrase sur les partenaires", max_length=200, blank=True,
        default="La liste des partenaires associés sera publiée prochainement.")
    simandou_page = models.ForeignKey("wagtailcore.Page", null=True, blank=True, on_delete=models.SET_NULL,
                                      related_name="+", verbose_name="Page détaillée")
    missions = StreamField([("mission", MissionBlock())], blank=True, max_num=4,
                           help_text="Les quatre missions affichées sous les chiffres clés.")
    corps = StreamField(CorpsBlock(), blank=True, help_text="Contenus complémentaires, affichés avant les actualités.")

    # Formulaire de modification en onglets, dans l'ordre de la page
    content_panels = Page.content_panels + [
        MultiFieldPanel([FieldPanel("surtitre"), FieldPanel("accroche"), FieldPanel("sous_titre"),
                         FieldPanel("image_banniere")], heading="Titre et image"),
        MultiFieldPanel([FieldPanel("bouton_texte"), FieldPanel("bouton_page"), FieldPanel("bouton_secondaire")],
                        heading="Boutons"),
        FieldPanel("points_confiance"),
        FieldPanel("carte_titre"),
    ]
    presentation_panels = [
        MultiFieldPanel([FieldPanel("presentation_titre"), FieldPanel("presentation_texte"),
                         FieldPanel("presentation_points"), FieldPanel("presentation_image")],
                        heading="Qui sommes-nous"),
        MultiFieldPanel([FieldPanel("badge_titre"), FieldPanel("badge_texte")], heading="Pastille sur la photo"),
        MultiFieldPanel([FieldPanel("missions_titre"), FieldPanel("missions")], heading="Nos missions"),
        MultiFieldPanel([FieldPanel("galerie_titre"), FieldPanel("galerie")], heading="Mosaïque de photos"),
    ]
    simandou_panels = [
        FieldPanel("simandou_afficher"),
        MultiFieldPanel([FieldPanel("simandou_titre"), FieldPanel("simandou_texte"), FieldPanel("simandou_piliers"),
                         FieldPanel("simandou_partenaires"), FieldPanel("simandou_page")], heading="Section Simandou 2040"),
    ]
    offre_panels = [
        MultiFieldPanel([FieldPanel("piliers_titre"), FieldPanel("backbone_titre"), FieldPanel("backbone_texte"),
                         FieldPanel("backbone_page"), FieldPanel("datacenter_titre"), FieldPanel("datacenter_texte"),
                         FieldPanel("datacenter_page")], heading="Les deux piliers"),
        MultiFieldPanel([FieldPanel("services_titre"), FieldPanel("services_intro")], heading="Nos services",
                        help_text="Les six fiches affichées sont les premières pages de la rubrique Services."),
        MultiFieldPanel([FieldPanel("appel_titre"), FieldPanel("appel_texte"), FieldPanel("appel_bouton")],
                        heading="Bandeau d'appel en bas de page"),
        FieldPanel("corps"),
    ]
    edit_handler = TabbedInterface([
        ObjectList(content_panels, heading="Bannière"),
        ObjectList(presentation_panels, heading="Présentation et missions"),
        ObjectList(offre_panels, heading="Offre et contact"),
        ObjectList(simandou_panels, heading="Simandou 2040"),
        ObjectList(Page.promote_panels, heading="Référencement"),
        ObjectList(Page.settings_panels, heading="Réglages"),
    ])

    max_count = 1
    parent_page_types = ["wagtailcore.Page"]

    class Meta:
        verbose_name = "Page d'accueil"

    def get_context(self, request, *args, **kwargs):
        from apps.actualites.models import NewsPage
        from apps.contact.models import ContactPage
        from apps.services.models import ServiceIndexPage, ServicePage

        context = super().get_context(request, *args, **kwargs)
        context["page_services"] = ServiceIndexPage.objects.live().public().first()
        context["services"] = ServicePage.objects.live().public().order_by("path")[:6]
        context["page_contact"] = ContactPage.objects.live().public().first()
        enfants = self.get_children().live().public()
        context["page_sogeb"] = enfants.filter(slug="la-sogeb").first()
        context["page_missions"] = Page.objects.live().public().filter(slug="missions").descendant_of(self).first()
        context["points_presentation"] = [p.strip() for p in self.presentation_points.splitlines() if p.strip()]
        context["piliers_simandou"] = [p.strip() for p in self.simandou_piliers.splitlines() if p.strip()]
        context["points_confiance"] = [p.strip() for p in self.points_confiance.splitlines() if p.strip()][:3]
        context["dernieres_actualites"] = (
            NewsPage.objects.live().public().exclude(categorie="vie").order_by("-date_publication")[:3]
        )
        return context
