from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase


class AccessibiliteFormulaireTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("initialiser_sogeb", verbosity=0)

    def setUp(self):
        cache.clear()

    def test_champs_en_erreur_relies_a_leur_message(self):
        reponse = self.client.post("/contact/", {"nom_et_prenom": "", "courriel": "pas-un-courriel"})
        self.assertContains(reponse, 'role="alert"')
        self.assertContains(reponse, 'aria-invalid="true"')
        self.assertContains(reponse, 'aria-describedby="erreur-courriel"')
        self.assertContains(reponse, 'id="erreur-courriel"')

    def test_saisie_automatique(self):
        reponse = self.client.get("/contact/")
        self.assertContains(reponse, 'autocomplete="email"')
        self.assertContains(reponse, 'aria-required="true"')
        self.assertNotContains(reponse, 'role="alert"')
