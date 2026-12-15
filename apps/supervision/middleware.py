import time

from django.conf import settings


class MesureDureeMiddleware:
    """Mesure le temps de chaque réponse et signale les pages trop lentes (avant qu'elles ne bloquent le site)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        debut = time.monotonic()
        response = self.get_response(request)
        duree = time.monotonic() - debut
        if duree > settings.SUPERVISION_SEUIL_LENT and not request.path.startswith("/static/"):
            try:
                from apps.supervision.models import Incident

                Incident.signaler(Incident.ATTENTION, "lenteur", "Page lente", f"{duree:.1f} s (seuil : "
                                  f"{settings.SUPERVISION_SEUIL_LENT:g} s), méthode {request.method}", request.path)
            except Exception:  # noqa: BLE001
                pass
        return response


try:
    from wagtail_2fa.middleware import VerifyUserMiddleware
except ImportError:  # pragma: no cover
    VerifyUserMiddleware = None


class DoubleAuthentificationMiddleware(VerifyUserMiddleware):
    """Double authentification exigée pour l'administration (/gestion/) uniquement.

    Le site public reste consultable normalement par une personne connectée qui n'a pas encore saisi son code."""

    def _require_verified_user(self, request):
        return request.path_info.startswith("/gestion/") and super()._require_verified_user(request)
