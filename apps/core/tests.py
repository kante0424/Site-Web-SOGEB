"""Tests de base : lancer avec « python manage.py test »."""
import tempfile

from django.contrib.auth.models import Group, User
from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from wagtail.contrib.forms.models import FormSubmission
from wagtail.models import Page, Workflow

from apps.contact.models import ContactPage


# Les images créées pendant les tests vont dans un dossier temporaire, pas dans media/
MEDIA_TESTS = tempfile.mkdtemp(prefix="sogeb-tests-")


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", AXES_ENABLED=False,
                   MEDIA_ROOT=MEDIA_TESTS)
class SiteTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("initialiser_sogeb", verbosity=0)

    def test_pages_publiques(self):
        for url in ["/", "/la-sogeb/", "/backbone-national/", "/data-center/", "/services/",
                    "/services/liaisons-louees-nationales/", "/actualites/", "/contact/", "/sitemap.xml", "/robots.txt"]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_brouillons_non_publies(self):
        for url in ["/mentions-legales/", "/confidentialite/", "/documents-medias/"]:
            self.assertEqual(self.client.get(url).status_code, 404)

    def test_un_seul_h1_par_page(self):
        for url in ["/", "/la-sogeb/", "/services/", "/contact/"]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).content.decode().count("<h1"), 1)

    def setUp(self):
        from django.core.cache import cache

        cache.clear()

    def test_formulaire_contact(self):
        page = ContactPage.objects.get()
        page.to_address = "communication@example.org"
        page.save_revision().publish()
        donnees = {"nom_et_prenom": "Test", "courriel": "test@example.org",
                   "objet_de_la_demande": "Demande d'information", "message": "Bonjour"}
        reponse = self.client.post("/contact/", donnees)
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(FormSubmission.objects.count(), 1)
        self.assertEqual(len(mail.outbox), 1)

    def test_champ_piege_bloque_les_robots(self):
        self.client.post("/contact/", {"nom_et_prenom": "Robot", "courriel": "r@example.org",
                                       "objet_de_la_demande": "Autre", "message": "spam", "site_web": "http://spam"})
        self.assertEqual(FormSubmission.objects.count(), 0)

    def test_limite_envois_formulaire(self):
        from django.core.cache import cache

        cache.clear()
        donnees = {"nom_et_prenom": "Test", "courriel": "test@example.org",
                   "objet_de_la_demande": "Demande d'information", "message": "Bonjour"}
        with self.settings(CONTACT_LIMITE_ENVOIS=2):
            codes = [self.client.post("/contact/", donnees).status_code for _ in range(3)]
        self.assertEqual(codes, [200, 200, 429])
        self.assertEqual(FormSubmission.objects.count(), 2)
        cache.clear()

    def test_cache_mis_a_jour_apres_publication(self):
        from apps.pages.models import StandardPage

        self.assertContains(self.client.get("/"), "La SOGEB")
        page = StandardPage.objects.get(slug="la-sogeb")
        page.title = "Qui sommes-nous"
        page.save_revision().publish()
        self.assertContains(self.client.get("/"), "Qui sommes-nous")

    def test_roles_et_validation(self):
        from apps.core.roles import DSSI, PUBLICATION, REDACTION

        for nom in (PUBLICATION, REDACTION, DSSI):
            self.assertTrue(Group.objects.filter(name=nom).exists())
        self.assertFalse(Group.objects.filter(name__in=["Editors", "Moderators"]).exists())
        accueil = Page.objects.get(slug="accueil")
        self.assertEqual(accueil.get_workflow(), Workflow.objects.get(name="Validation communication"))

    def test_contributeur_ne_peut_pas_publier(self):
        user = User.objects.create_user("contrib", password="motdepasse-solide-2026")
        user.groups.add(Group.objects.get(name="Communication – Rédaction"))
        page = Page.objects.get(slug="la-sogeb")
        perms = page.permissions_for_user(user)
        self.assertTrue(perms.can_edit())
        self.assertFalse(perms.can_publish())

    def test_missions_et_organigramme(self):
        from apps.pages.models import OrganigrammePage

        call_command("completer_sogeb", verbosity=0)  # relancer ne doit rien dupliquer
        self.assertEqual(OrganigrammePage.objects.count(), 1)
        self.assertEqual(self.client.get("/la-sogeb/missions/").status_code, 200)
        organigramme = OrganigrammePage.objects.get()
        self.assertTrue(organigramme.live)  # organigramme officiel transmis par la Direction
        reponse = self.client.get("/la-sogeb/organigramme/")
        self.assertContains(reponse, "Direction générale")
        self.assertContains(reponse, "Conseil d&#x27;administration")
        self.assertContains(reponse, "Direction technique")
        self.assertContains(reponse, "<h1", count=1)

    def test_chiffres_et_coordonnees_officiels(self):
        from apps.core.contenu_officiel import COURRIEL

        import html

        accueil = html.unescape(self.client.get("/").content.decode())
        for attendu in ["4 365", "Société de Gestion et d'Exploitation du Backbone National", COURRIEL,
                        "629 00 18 74", "tel:+224629001874"]:
            with self.subTest(attendu=attendu):
                self.assertIn(attendu, accueil)
        for ancien in ["4 500", "gouvernorats", "33 préfectures"]:
            for url in ["/", "/la-sogeb/", "/la-sogeb/missions/", "/backbone-national/"]:
                with self.subTest(ancien=ancien, url=url):
                    self.assertNotIn(ancien, self.client.get(url).content.decode())

    def test_hierarchie_des_titres(self):
        """Aucun niveau de titre sauté (h1 puis h3, par exemple) : exigence d'accessibilité."""
        import re

        for url in ["/", "/la-sogeb/", "/la-sogeb/missions/", "/la-sogeb/organigramme/", "/backbone-national/",
                    "/data-center/", "/services/", "/services/liaisons-louees-nationales/", "/actualites/", "/contact/"]:
            niveaux = [int(n) for n in re.findall(r"<h([1-6])", self.client.get(url).content.decode())]
            with self.subTest(url=url):
                self.assertEqual([(a, b) for a, b in zip(niveaux, niveaux[1:]) if b > a + 1], [])

    def test_photo_du_siege(self):
        from apps.pages.models import StandardPage

        page = StandardPage.objects.get(slug="la-sogeb")
        self.assertEqual(page.image.title, "Siège de la SOGEB")
        self.assertContains(self.client.get("/la-sogeb/"), "bandeau__visuel")
        page.image = None
        page.save_revision().publish()
        call_command("completer_sogeb", verbosity=0)  # retirée dans l'administration : on ne la remet pas
        page.refresh_from_db()
        self.assertIsNone(page.image)

    def test_photos_officielles(self):
        """Une photo officielle en tête de page et l'album de 4 photos (18/12/2026) ; les anciennes sont remplacées."""
        from wagtail.images import get_image_model

        from apps.home.models import HomePage
        from apps.pages.models import InfrastructurePage

        Image = get_image_model()
        datacenter = InfrastructurePage.objects.get(slug="data-center")
        self.assertEqual(datacenter.image.title, "Allée des baies du data center SOGEB")
        albums = [b for b in datacenter.corps if b.block_type == "galerie"]
        self.assertEqual(len(albums), 1)
        self.assertEqual(len(albums[0].value["images"]), 4)
        self.assertTrue(InfrastructurePage.objects.get(slug="backbone-national").image.title.startswith("Déploiement"))
        self.assertEqual(Image.objects.count(), 21)  # 3 de tête + 3 Backbone + 2 accueil + 6 missions + 3 services + 4 album
        call_command("completer_sogeb", verbosity=0)  # relancer n'importe rien de plus
        self.assertEqual(Image.objects.count(), 21)
        self.assertEqual(len([b for b in InfrastructurePage.objects.get(slug="data-center").corps
                              if b.block_type == "galerie"]), 1)
        self.assertNotContains(self.client.get("/"), 'class="mosaique"')
        from apps.pages.models import StandardPage
        missions = StandardPage.objects.get(slug="missions")
        self.assertTrue(all(b.value["image"] for b in missions.corps if b.block_type == "texte_image"))
        accueil = HomePage.objects.first()
        self.assertEqual(accueil.presentation_image.title, "Salle des baies du data center Tier III")
        self.assertEqual(accueil.presentation_vignette.title, "La fibre du Backbone national")
        backbone = InfrastructurePage.objects.get(slug="backbone-national")
        self.assertEqual([b.value["titre"] for b in backbone.corps if b.block_type == "texte_image"],
                         ["Une architecture redondante", "Une énergie sécurisée", "Sécurité et supervision"])

    def test_anciennes_photos_remplacees(self):
        """Base d'une version précédente : ancienne photo + ancien album → photo officielle, ancien album retiré,
        nouvel album en place."""
        from wagtail.images import get_image_model
        from wagtail.images.tests.utils import get_test_image_file

        from apps.core.management.commands import completer_sogeb
        from apps.pages.models import InfrastructurePage

        Image = get_image_model()
        Image.objects.all().delete()
        ancienne = Image.objects.create(title="Conteneurs techniques d'énergie du data center", file=get_test_image_file())
        page = InfrastructurePage.objects.get(slug="data-center")
        page.image = ancienne
        page.corps = list(page.corps.get_prep_value()) + [
            {"type": "galerie", "value": {"titre": "Le data center en images", "images": [ancienne.pk]}}]
        page.save_revision().publish()
        call_command("completer_sogeb", verbosity=0)
        page.refresh_from_db()
        self.assertEqual(page.image.title, completer_sogeb.PHOTOS["data-center"][1])
        albums = [b for b in page.corps if b.block_type == "galerie"]
        self.assertEqual(len(albums), 1)
        self.assertTrue(all(albums[0].value["images"]))
        self.assertNotIn(ancienne.pk, [i.pk for i in albums[0].value["images"]])
        self.assertFalse(Image.objects.filter(pk=ancienne.pk).exists())

    def test_tutelle_simandou_et_interconnexions(self):
        tutelle = "Ministère de la Communication, de l&#x27;Économie numérique et de l&#x27;Innovation"
        accueil = self.client.get("/")
        self.assertContains(accueil, "logo-mceni")
        self.assertContains(accueil, tutelle)
        self.assertContains(accueil, "logo-simandou-2040")
        self.assertContains(self.client.get("/la-sogeb/"), tutelle)
        # Pas de rubrique Simandou 2040 : juste le logo
        self.assertEqual(self.client.get("/simandou-2040/").status_code, 404)
        self.assertContains(accueil, 'class="international"')
        self.assertNotContains(self.client.get("/backbone-national/"), 'class="carte-guinee"')
        backbone = self.client.get("/backbone-national/")
        self.assertContains(backbone, 'class="drapeau"', count=5)
        self.assertContains(backbone, "5 pays voisins sont reliés")
        self.assertNotContains(backbone, "Bissau</title>")

    def test_organigramme_sans_direction_generale_adjointe(self):
        from apps.pages.models import OrganigrammePage
        page = OrganigrammePage.objects.first()
        version = page.get_latest_revision_as_object()
        version.rattachements = list(version.rattachements.get_prep_value()) + [
            {"type": "entite", "value": {"intitule": "Direction générale adjointe", "sigle": "", "responsable": "",
                                         "photo": None}}]
        version.save_revision().publish()
        self.assertContains(self.client.get(page.url), "Direction générale adjointe")
        call_command("completer_sogeb", verbosity=0)
        reponse = self.client.get(page.url)
        self.assertNotContains(reponse, "adjointe")
        self.assertContains(reponse, "Conseil d&#x27;administration")
        self.assertContains(reponse, "Direction du contrôle de gestion")

    def test_liens_infrastructures_du_pied_de_page(self):
        accueil = self.client.get("/")
        self.assertContains(accueil, 'href="/backbone-national/"')
        self.assertContains(accueil, 'href="/data-center/"')
        self.assertContains(accueil, 'href="/backbone-national/#interconnexions-internationales"')
        self.assertContains(self.client.get("/backbone-national/"), 'id="interconnexions-internationales"')

    def test_correction_des_anciennes_valeurs(self):
        from apps.core.contenu_officiel import corriger_contenus
        from apps.core.models import ChiffreCle
        from apps.pages.models import StandardPage

        page = StandardPage.objects.get(slug="la-sogeb")
        page.introduction = "Près de 4 500 km reliant les 8 gouvernorats et les 33 préfectures."
        page.save_revision().publish()
        ChiffreCle.objects.filter(unite="km").update(valeur="4 500")
        self.assertTrue(corriger_contenus())
        page.refresh_from_db()
        self.assertEqual(page.introduction, "4 365 km reliant les 10 régions et les 44 préfectures.")
        self.assertEqual(ChiffreCle.objects.get(unite="km").valeur, "4 365")
        self.assertEqual(corriger_contenus(), [])  # relancer ne change plus rien


class VerificationMoteursTests(TestCase):
    def test_balise_google_collee_entiere_affichee(self):
        from wagtail.models import Site
        from apps.core.models import SiteSettings
        call_command("initialiser_sogeb", verbosity=0)
        site = Site.objects.get(is_default_site=True)
        reglages = SiteSettings.for_site(site)
        reglages.verification_google = '<meta name="google-site-verification" content="AbC-123_x" />'
        reglages.save()
        self.assertEqual(SiteSettings.for_site(site).verification_google, "AbC-123_x")
        reponse = self.client.get("/", HTTP_HOST=site.hostname)
        self.assertContains(reponse, '<meta name="google-site-verification" content="AbC-123_x">')


class InterconnexionsTests(TestCase):
    def test_guinee_bissau_retiree_et_colocation_mentionnee(self):
        from apps.core.contenu_officiel import corriger_donnees, corriger_texte
        donnees = [{"type": "chiffres", "value": {"elements": [
                       {"unite": "", "valeur": "6", "libelle": "pays voisins interconnectés"}]}},
                   {"type": "liste", "value": {"titre": "Interconnexions internationales",
                                               "elements": ["Guinée-Bissau", "Sénégal", "Mali"]}}]
        corrige = corriger_donnees(donnees)
        self.assertEqual(corrige[0]["value"]["elements"][0]["valeur"], "5")
        self.assertEqual(corrige[1]["value"]["elements"], ["Sénégal", "Mali"])
        self.assertEqual(corriger_texte("pays voisins : Guinée-Bissau, Sénégal et six pays voisins"),
                         "pays voisins : Sénégal et cinq pays voisins")
        texte = corriger_texte("Un réseau qui relie les régions, interconnecté aux pays voisins.")
        self.assertIn("colocalisation et de partage d'infrastructures.", texte)
        self.assertEqual(corriger_texte(texte), texte)
        self.assertEqual(corriger_texte("Réseau interconnecté aux pays voisins"), "Réseau interconnecté aux pays voisins")

    def test_introduction_backbone(self):
        from apps.core.contenu_officiel import corriger_texte
        avant = ("Le Backbone national est le réseau de transport à fibre optique qui relie les grandes villes "
                 "de Guinée entre elles et aux pays voisins.")
        self.assertEqual(corriger_texte(avant),
                         "Le Backbone national est le réseau de transport à fibre optique, de colocalisation et de "
                         "partage d'infrastructures qui relie les grandes villes de Guinée et les pays voisins.")


class PartageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("initialiser_sogeb", verbosity=0)

    def test_balises_de_partage_et_donnees_structurees(self):
        import json
        import re
        accueil = self.client.get("/").content.decode()
        self.assertRegex(accueil, r'<meta property="og:image" content="http://[^"]+partage-sogeb[^"]*\.jpg">')
        donnees = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', accueil, re.S).group(1))
        self.assertEqual(donnees["@type"], "Organization")
        self.assertIn('property="og:url"', self.client.get("/contact/").content.decode())
