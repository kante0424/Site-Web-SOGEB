"""Informations saisies une seule fois et affichées sur tout le site."""
from django.db import models
from wagtail.admin.panels import FieldPanel, MultiFieldPanel, ObjectList, TabbedInterface
from wagtail.contrib.settings.models import BaseSiteSetting, register_setting
from wagtail.snippets.models import register_snippet

MISSION = ("Être le socle de la transformation digitale et du développement de l'économie numérique "
           "en République de Guinée.")
VISION = ("Leader du transport des données en République de Guinée, notre vision est d'être "
          "l'entreprise publique la plus performante de la République de Guinée.")


@register_setting(icon="site")
class SiteSettings(BaseSiteSetting):
    nom_complet = models.CharField("Nom complet de l'entreprise", max_length=120,
                                   default="Société de Gestion et d'Exploitation du Backbone National",
                                   help_text="Affiché à côté du logo et dans le pied de page.")
    mention_haut = models.CharField("Mention en haut de page", max_length=100,
                                    default="République de Guinée · Site officiel de la SOGEB",
                                    help_text="Petite ligne tout en haut, sur fond vert foncé.")
    tutelle = models.CharField(
        "Ministère de tutelle", max_length=160, blank=True,
        default="Ministère de la Communication, de l'Économie numérique et de l'Innovation",
        help_text="Affiché dans le pied de page, sur l'accueil et sur la page « La SOGEB ». Vide : masqué.")
    tutelle_lien = models.URLField("Site du ministère", blank=True,
                                   help_text="Facultatif : rend le nom du ministère cliquable.")
    signature = models.CharField(max_length=120, default="Transport & Hébergement de données",
                                 help_text="Slogan doré dans le pied de page.")
    pied_backbone = models.CharField("Lien Backbone", max_length=80, default="Backbone national à fibre optique")
    pied_datacenter = models.CharField("Lien Data center", max_length=80, default="Data center Tier III")
    pied_interconnexions = models.CharField("Lien Interconnexions", max_length=80, default="Interconnexions régionales",
                                            help_text="Mène à la liste des pays voisins sur la page Backbone.")
    droits = models.CharField("Mention de droits", max_length=100, default="SOGEB S.A · Tous droits réservés",
                              help_text="Précédée automatiquement de « © » et de l'année.")
    adresse = models.TextField("Adresse du siège", blank=True)
    telephone_principal = models.CharField("Téléphone principal", max_length=40, blank=True)
    telephone_secondaire = models.CharField("Téléphone secondaire", max_length=40, blank=True)
    email_contact = models.EmailField("Courriel affiché", blank=True)
    horaires = models.CharField("Horaires d'ouverture", max_length=120, blank=True)
    lien_carte = models.URLField("Lien vers le plan d'accès", blank=True, help_text="Ex. : lien Google Maps ou OpenStreetMap.")
    facebook = models.URLField(blank=True)
    instagram = models.URLField(blank=True)
    linkedin = models.URLField(blank=True)
    mission = models.TextField(
        "Notre mission", blank=True, default=MISSION,
        help_text="Affichée avec la vision et les valeurs sur l'accueil et la page « La SOGEB ».")
    vision = models.TextField("Notre vision", blank=True, default=VISION)
    verification_google = models.CharField(
        "Code de validation Google", max_length=120, blank=True,
        help_text="Google Search Console, validation par balise HTML : coller la ligne entière "
                  "<meta name=\"google-site-verification\" content=\"…\"> ou seulement le code.")
    verification_bing = models.CharField(
        "Code de validation Bing", max_length=120, blank=True,
        help_text="Bing Webmaster Tools, validation par balise : ligne entière ou seulement le code.")

    def save(self, *args, **kwargs):
        # Ne garde que le code si la ligne <meta ... content="..."> entière a été collée
        import re
        for champ in ("verification_google", "verification_bing"):
            valeur = getattr(self, champ).strip()
            trouve = re.search(r'content=["\']([^"\']+)["\']', valeur)
            setattr(self, champ, trouve.group(1) if trouve else valeur)
        super().save(*args, **kwargs)

    edit_handler = TabbedInterface([
        ObjectList([
            MultiFieldPanel(
                [FieldPanel("adresse"), FieldPanel("telephone_principal"), FieldPanel("telephone_secondaire"),
                 FieldPanel("email_contact"), FieldPanel("horaires"), FieldPanel("lien_carte")],
                heading="Coordonnées officielles"),
            MultiFieldPanel([FieldPanel("facebook"), FieldPanel("instagram"), FieldPanel("linkedin")],
                            heading="Réseaux sociaux", help_text="Vide : l'icône n'est pas affichée."),
        ], heading="Coordonnées"),
        ObjectList([
            MultiFieldPanel([FieldPanel("nom_complet"), FieldPanel("mention_haut")], heading="En-tête"),
            MultiFieldPanel([FieldPanel("tutelle"), FieldPanel("tutelle_lien")], heading="Tutelle"),
            MultiFieldPanel([FieldPanel("signature"), FieldPanel("pied_backbone"), FieldPanel("pied_datacenter"),
                             FieldPanel("pied_interconnexions"), FieldPanel("droits")], heading="Pied de page"),
        ], heading="En-tête et pied de page"),
        ObjectList([FieldPanel("mission"), FieldPanel("vision")], heading="Mission et vision"),
        ObjectList([FieldPanel("verification_google"), FieldPanel("verification_bing")],
                   heading="Référencement"),
    ])

    class Meta:
        verbose_name = "Paramètres du site"


@register_snippet
class ChiffreCle(models.Model):
    valeur = models.CharField(max_length=20, help_text="Ex. : 4 500")
    unite = models.CharField("Unité", max_length=20, blank=True, help_text="Ex. : km")
    libelle = models.CharField("Libellé", max_length=80, help_text="Ex. : de fibre optique")
    ordre = models.PositiveSmallIntegerField(default=0)

    panels = [FieldPanel("valeur"), FieldPanel("unite"), FieldPanel("libelle"), FieldPanel("ordre")]

    class Meta:
        ordering = ["ordre"]
        verbose_name = "Chiffre clé"
        verbose_name_plural = "Chiffres clés"

    def __str__(self):
        return f"{self.valeur} {self.unite} {self.libelle}".strip()


@register_snippet
class Valeur(models.Model):
    ICONES = [
        ("passion", "Flamme"), ("disponibilite", "Casque"), ("rapidite", "Éclair"),
        ("fiabilite", "Bouclier"), ("solidarite", "Mains"), ("responsabilite", "Globe"),
    ]
    nom = models.CharField(max_length=60)
    description = models.CharField(max_length=160)
    icone = models.CharField("Icône", max_length=20, choices=ICONES)
    ordre = models.PositiveSmallIntegerField(default=0)

    panels = [FieldPanel("nom"), FieldPanel("description"), FieldPanel("icone"), FieldPanel("ordre")]

    class Meta:
        ordering = ["ordre"]
        verbose_name = "Valeur"
        verbose_name_plural = "Valeurs"

    def __str__(self):
        return self.nom
