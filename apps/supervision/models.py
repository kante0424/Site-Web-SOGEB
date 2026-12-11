"""Journal des incidents du site : erreurs serveur, pages lentes, alertes de sécurité.

Les incidents identiques sont regroupés (même catégorie, même titre, même adresse) : on compte les occurrences au lieu
d'ajouter une ligne à chaque fois. La base ne peut donc pas être remplie par un robot qui répète la même attaque.
"""
import hashlib

from django.conf import settings
from django.core.cache import cache
from django.db import IntegrityError, models, transaction
from django.db.models import F
from django.utils import timezone


class Incident(models.Model):
    CRITIQUE, ERREUR, ATTENTION, INFO = "critique", "erreur", "attention", "info"
    NIVEAUX = [(CRITIQUE, "Critique"), (ERREUR, "Erreur"), (ATTENTION, "Attention"), (INFO, "Information")]
    CATEGORIES = [("erreur", "Erreur du site"), ("lenteur", "Page lente"), ("securite", "Sécurité"),
                  ("connexion", "Connexion à l'administration")]

    cle = models.CharField(max_length=64, unique=True, editable=False)
    niveau = models.CharField(max_length=10, choices=NIVEAUX, default=ERREUR)
    categorie = models.CharField("Catégorie", max_length=12, choices=CATEGORIES, db_index=True)
    titre = models.CharField(max_length=300)
    detail = models.TextField("Détail", blank=True)
    chemin = models.CharField("Adresse", max_length=300, blank=True)
    occurrences = models.PositiveIntegerField(default=1)
    premiere = models.DateTimeField("Première fois", auto_now_add=True)
    derniere = models.DateTimeField("Dernière fois", default=timezone.now, db_index=True)
    resolu = models.BooleanField("Résolu", default=False, db_index=True)
    resolu_le = models.DateTimeField(null=True, blank=True)
    resolu_par = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+")

    class Meta:
        ordering = ["resolu", "-derniere"]
        verbose_name = "Incident"
        permissions = [("voir_etat_site", "Voir l'état de santé du site et traiter les incidents")]

    def __str__(self):
        return self.titre

    @classmethod
    def signaler(cls, niveau, categorie, titre, detail="", chemin=""):
        """Enregistre un incident, ou ajoute une occurrence s'il est déjà connu (et le rouvre s'il était résolu).

        Une même alerte n'est écrite en base qu'une fois toutes les 30 secondes au plus."""
        titre, chemin = titre[:300], chemin[:300]
        cle = hashlib.sha256(f"{categorie}|{titre}|{chemin}".encode()).hexdigest()
        if not cache.add(f"incident:{cle}", 1, timeout=30):
            return
        maintenant = timezone.now()
        mises_a_jour = cls.objects.filter(cle=cle).update(
            occurrences=F("occurrences") + 1, derniere=maintenant, niveau=niveau, detail=detail[:8000],
            resolu=False, resolu_le=None, resolu_par=None)
        if not mises_a_jour:
            try:
                with transaction.atomic():
                    cls.objects.create(cle=cle, niveau=niveau, categorie=categorie, titre=titre,
                                       detail=detail[:8000], chemin=chemin, derniere=maintenant)
            except IntegrityError:  # créé entre-temps par un autre processus
                cls.objects.filter(cle=cle).update(occurrences=F("occurrences") + 1, derniere=maintenant)
