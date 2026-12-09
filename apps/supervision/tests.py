"""Tests du tableau de bord « État du site », des rôles et de la double authentification."""
import logging
from unittest import mock

from django.contrib.auth.models import Group, User
from django.core.cache import cache
from django.core.management import call_command
from django.test import RequestFactory, TestCase, override_settings

from apps.core.roles import DSSI, PUBLICATION, REDACTION
from apps.supervision.models import Incident
from apps.supervision.verifications import bilan, controle_vulnerabilites, executer_controles

MOT_DE_PASSE = "motdepasse-solide-2026"


@override_settings(AXES_ENABLED=False, WAGTAIL_2FA_REQUIRED=False, SUPERVISION_VERIFIER_EN_LIGNE=False)
class SupervisionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("initialiser_sogeb", verbosity=0)

    def setUp(self):
        cache.clear()

    def compte(self, nom, groupe):
        user = User.objects.create_user(nom, password=MOT_DE_PASSE)
        user.groups.add(Group.objects.get(name=groupe))
        return user

    def test_sante(self):
        reponse = self.client.get("/sante/")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.json(), {"statut": "ok"})

    def test_etat_du_site_reserve_a_la_dssi(self):
        self.client.force_login(self.compte("dssi", DSSI))
        reponse = self.client.get("/gestion/etat-du-site/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Journal des incidents")
        self.assertContains(reponse, "Ce qui est vérifié")  # explication au clic sur chaque contrôle
        filtre = self.client.get("/gestion/etat-du-site/?statut=bons")
        self.assertContains(filtre, "Affichage")
        self.assertRedirects(self.client.get("/gestion/etat-du-site/?actualiser=1"), "/gestion/etat-du-site/")
        self.assertContains(self.client.get("/gestion/"), "État du site")

        self.client.force_login(self.compte("com", PUBLICATION))
        self.assertEqual(self.client.get("/gestion/etat-du-site/").status_code, 302)  # refusé
        accueil = self.client.get("/gestion/")
        self.assertContains(accueil, "Publier une actualité")
        self.assertNotContains(accueil, "Voir le détail")

    def test_droits_des_roles(self):
        dssi, com, redac = self.compte("d", DSSI), self.compte("c", PUBLICATION), self.compte("r", REDACTION)
        self.assertTrue(dssi.has_perm("auth.add_user"))
        self.assertTrue(dssi.has_perm("supervision.voir_etat_site"))
        self.assertFalse(com.has_perm("auth.add_user"))
        self.assertFalse(com.has_perm("supervision.voir_etat_site"))
        self.assertTrue(com.has_perm("core.change_sitesettings"))
        self.assertFalse(redac.has_perm("core.change_sitesettings"))
        from wagtail.models import Page

        page = Page.objects.get(slug="la-sogeb")
        self.assertTrue(page.permissions_for_user(com).can_publish())
        self.assertTrue(page.permissions_for_user(dssi).can_publish())
        self.assertFalse(page.permissions_for_user(redac).can_publish())

    def test_roles_renommes_sans_perdre_les_membres(self):
        from apps.core.roles import configurer_roles

        groupe = Group.objects.get(name=PUBLICATION)
        groupe.name = "Éditeurs"  # ancien nom
        groupe.save()
        membre = User.objects.create_user("ancien", password=MOT_DE_PASSE)
        membre.groups.add(groupe)
        configurer_roles()
        self.assertTrue(membre.groups.filter(name=PUBLICATION).exists())
        self.assertFalse(Group.objects.filter(name="Éditeurs").exists())

    def test_journal_des_erreurs_regroupe_les_repetitions(self):
        requete = RequestFactory().get("/page-en-panne/")
        try:
            raise ValueError("panne simulée")
        except ValueError:
            import sys

            infos = sys.exc_info()
        for _ in range(2):
            logging.getLogger("django.request").error("Internal Server Error: /page-en-panne/", exc_info=infos,
                                                      extra={"status_code": 500, "request": requete})
            cache.clear()  # lève la limite d'une écriture toutes les 30 secondes
        incident = Incident.objects.get()
        self.assertEqual(incident.categorie, "erreur")
        self.assertEqual(incident.occurrences, 2)
        self.assertEqual(incident.chemin, "/page-en-panne/")
        self.assertIn("panne simulée", incident.detail)
        # Les pages introuvables (404) ne sont pas des incidents
        logging.getLogger("django.request").warning("Not Found: /x/", extra={"status_code": 404, "request": requete})
        self.assertEqual(Incident.objects.count(), 1)

    def test_page_lente_signalee(self):
        with self.settings(SUPERVISION_SEUIL_LENT=-1):
            self.client.get("/")
        self.assertTrue(Incident.objects.filter(categorie="lenteur", chemin="/").exists())

    def test_marquer_resolu(self):
        Incident.signaler(Incident.ERREUR, "erreur", "Erreur serveur (500)", "", "/x/")
        self.client.force_login(self.compte("dssi", DSSI))
        incident = Incident.objects.get()
        self.client.post(f"/gestion/etat-du-site/incident/{incident.pk}/resolu/")
        incident.refresh_from_db()
        self.assertTrue(incident.resolu)

    def test_controles(self):
        resultats = executer_controles()
        self.assertGreater(len(resultats), 15)
        self.assertIn(bilan(resultats)["statut"], {"ok", "attention", "critique"})

    @override_settings(SUPERVISION_VERIFIER_EN_LIGNE=True)
    def test_vulnerabilites_signalees(self):
        faille = [{"bibliotheque": "Django", "version": "0", "id": "GHSA-test", "corrige_en": "9.9",
                   "lien": "https://osv.dev/vulnerability/GHSA-test"}]
        with mock.patch("apps.supervision.verifications._vulnerabilites_pypi",
                        side_effect=lambda nom, v: faille if nom == "Django" else []):
            controle = controle_vulnerabilites(forcer=True)
        self.assertEqual(controle.statut, "critique")
        self.assertIn("GHSA-test", controle.details[0])
        with mock.patch("apps.supervision.verifications._vulnerabilites_pypi", side_effect=OSError):
            self.assertEqual(controle_vulnerabilites(forcer=True).statut, "info")  # hors ligne

    def test_commande_etat_du_site(self):
        with self.assertRaises(SystemExit):  # pas de sauvegarde en test : « à surveiller »
            call_command("etat_du_site", verbosity=0)


@override_settings(AXES_ENABLED=False, WAGTAIL_2FA_REQUIRED=True)
class DoubleAuthentificationTests(TestCase):
    def test_double_authentification_exigee(self):
        user = User.objects.create_superuser("admin2fa", password=MOT_DE_PASSE)
        self.client.force_login(user)
        reponse = self.client.get("/gestion/")
        self.assertEqual(reponse.status_code, 302)
        self.assertIn("/gestion/2fa/devices/new", reponse["Location"])
        self.assertEqual(self.client.get("/").status_code, 200)  # le site public n'est pas concerné
