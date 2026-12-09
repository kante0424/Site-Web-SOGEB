"""Envoie les alertes du journal de Django vers le tableau de bord « État du site »."""
import logging
import threading
import traceback

_local = threading.local()


def _titre_securite(record):
    nom = record.name.rsplit(".", 1)[-1]
    return {
        "DisallowedHost": "Adresse de site non autorisée (robot ou erreur de configuration)",
        "csrf": "Formulaire refusé : jeton de sécurité invalide",
        "SuspiciousFileOperation": "Tentative d'accès à un fichier interdit",
        "SuspiciousOperation": "Requête suspecte bloquée",
        "TooManyFieldsSent": "Requête anormalement volumineuse bloquée",
        "RequestDataTooBig": "Envoi trop volumineux bloqué",
    }.get(nom, "Alerte de sécurité")


class JournalIncidents(logging.Handler):
    """Ne fait jamais échouer la requête : toute erreur d'enregistrement est ignorée."""

    def emit(self, record):
        if getattr(_local, "actif", False):
            return
        _local.actif = True
        try:
            from apps.supervision.models import Incident

            requete = getattr(record, "request", None)
            chemin = getattr(requete, "path", "") if requete is not None else ""
            message = record.getMessage()
            if record.name == "django.request":
                if record.levelno < logging.ERROR:  # 404 et autres réponses normales : rien à signaler
                    return
                code = getattr(record, "status_code", 500)
                exception = record.exc_info[1] if record.exc_info else None
                titre = f"Erreur serveur ({code})"
                if exception is not None:
                    titre += f" : {type(exception).__name__}"
                detail = "".join(traceback.format_exception(*record.exc_info)) if record.exc_info else message
                Incident.signaler(Incident.ERREUR, "erreur", titre, detail, chemin)
            elif record.name.startswith("django.security"):
                Incident.signaler(Incident.ATTENTION, "securite", _titre_securite(record), message, chemin)
            elif record.name.startswith("axes"):
                niveau = Incident.ATTENTION if "lock" in message.lower() else Incident.INFO
                Incident.signaler(niveau, "connexion", "Compte bloqué après plusieurs échecs de connexion"
                                  if niveau == Incident.ATTENTION else "Échec de connexion à l'administration",
                                  message, "/gestion/login/")
        except Exception:  # noqa: BLE001 — le journal ne doit jamais casser le site
            pass
        finally:
            _local.actif = False
