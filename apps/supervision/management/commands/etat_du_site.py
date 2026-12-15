"""Affiche le bilan de santé du site dans un terminal. Code de sortie 2 si un point est à corriger, 1 si à surveiller.

Exemple de planification (toutes les heures, courriel à la DSSI si problème) :
    0 * * * * cd /opt/sogeb-site && docker compose exec -T app python manage.py etat_du_site --silencieux || mail ...
"""
from django.core.management.base import BaseCommand

from apps.supervision.verifications import ATTENTION, CRITIQUE, OK, bilan, executer_controles

SYMBOLES = {OK: "[ OK ]", "info": "[INFO]", ATTENTION: "[ !! ]", CRITIQUE: "[KO!!]"}


class Command(BaseCommand):
    help = "Contrôle l'état de santé du site (sécurité, base, cache, disque, sauvegardes, erreurs, vulnérabilités)."

    def add_arguments(self, parser):
        parser.add_argument("--silencieux", action="store_true", help="N'affiche que les points à traiter.")

    def handle(self, *args, silencieux=False, **options):
        resultats = executer_controles(forcer=True)
        for r in resultats:
            if silencieux and r.statut in (OK, "info"):
                continue
            self.stdout.write(f"{SYMBOLES[r.statut]} {r.categorie} › {r.nom} : {r.resume}")
            if r.conseil:
                self.stdout.write(f"         → {r.conseil}")
            for d in r.details if r.statut in (ATTENTION, CRITIQUE) else []:
                self.stdout.write(f"           - {d}")
        b = bilan(resultats)
        self.stdout.write(f"\nBilan : {b['statut'].upper()} ({b['compte'][CRITIQUE]} à corriger, "
                          f"{b['compte'][ATTENTION]} à surveiller)")
        if b["statut"] != OK:
            raise SystemExit(2 if b["statut"] == CRITIQUE else 1)
