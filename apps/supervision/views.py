from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import connection
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from apps.supervision.models import Incident
from apps.supervision.verifications import CRITIQUE, bilan, executer_controles

PERMISSION = "supervision.voir_etat_site"


def peut_voir(user):
    return user.is_active and (user.is_superuser or user.has_perm(PERMISSION))


def _verifier(request):
    if not peut_voir(request.user):
        raise PermissionDenied


def etat_du_site(request):
    _verifier(request)
    if request.GET.get("actualiser") == "1":
        # Relance complète (y compris la recherche de vulnérabilités), puis retour à la page avec un message
        b = bilan(executer_controles(forcer=True))
        messages.success(request, f"Contrôles relancés à {timezone.localtime():%H:%M} : "
                                  f"{b['compte'][CRITIQUE]} à corriger, {b['compte']['attention']} à surveiller.")
        return redirect("supervision_etat")
    resultats = executer_controles()
    filtre = request.GET.get("statut", "")
    filtres = {"bons": ("ok", "info"), "attention": ("attention",), "critique": (CRITIQUE,)}
    categories = {}
    for r in resultats:
        if filtre in filtres and r.statut not in filtres[filtre]:
            continue
        categories.setdefault(r.categorie, []).append(r)
    afficher_resolus = request.GET.get("resolus") == "1"
    incidents = Incident.objects.all() if afficher_resolus else Incident.objects.filter(resolu=False)
    return TemplateResponse(request, "supervision/etat_du_site.html", {
        "categories": categories,
        "filtre": filtre if filtre in filtres else "",
        "libelle_filtre": {"bons": "contrôles bons", "attention": "points à surveiller",
                           "critique": "points à corriger"}.get(filtre, ""),
        "nombre_affiches": sum(len(c) for c in categories.values()),
        "bilan": bilan(resultats),
        "incidents": incidents.select_related("resolu_par")[:100],
        "afficher_resolus": afficher_resolus,
        "nombre_resolus": Incident.objects.filter(resolu=True).count(),
        "maintenant": timezone.now(),
        "comptes_bloques": _comptes_bloques(),
        "header_icon": "warning",
    })


def _comptes_bloques():
    from axes.models import AccessAttempt
    from django.conf import settings

    return AccessAttempt.objects.filter(failures_since_start__gte=settings.AXES_FAILURE_LIMIT).order_by("-attempt_time")[:50]


@require_POST
def debloquer(request, pk):
    from axes.models import AccessAttempt

    _verifier(request)
    tentative = get_object_or_404(AccessAttempt, pk=pk)
    nom = tentative.username or tentative.ip_address
    tentative.delete()
    messages.success(request, f"Accès débloqué : {nom}.")
    return redirect("supervision_etat")


@require_POST
def marquer_resolu(request, pk):
    _verifier(request)
    incident = get_object_or_404(Incident, pk=pk)
    incident.resolu, incident.resolu_le, incident.resolu_par = True, timezone.now(), request.user
    incident.save(update_fields=["resolu", "resolu_le", "resolu_par"])
    messages.success(request, f"« {incident.titre} » marqué comme résolu.")
    return redirect("supervision_etat")


@require_POST
def tout_resoudre(request):
    _verifier(request)
    nombre = Incident.objects.filter(resolu=False).update(resolu=True, resolu_le=timezone.now(), resolu_par=request.user)
    messages.success(request, f"{nombre} incident(s) marqué(s) comme résolu(s).")
    return redirect("supervision_etat")


@never_cache
def sante(request):
    """Adresse publique pour un outil de surveillance (ex. Uptime Kuma de la DSSI) : 200 si tout répond, 503 sinon.

    Ne divulgue aucun détail technique."""
    from django.core.cache import cache

    try:
        with connection.cursor() as c:
            c.execute("SELECT 1")
        cache.set("supervision:sante", 1, 5)
        ok = cache.get("supervision:sante") == 1
    except Exception:  # noqa: BLE001
        ok = False
    return JsonResponse({"statut": "ok" if ok else "indisponible"}, status=200 if ok else 503)


def resume_pour_tableau_de_bord():
    """Version légère pour la page d'accueil de l'administration (sans recherche en ligne si pas en cache)."""
    resultats = executer_controles()
    b = bilan(resultats)
    a_traiter = [r for r in resultats if r.statut in (CRITIQUE, "attention")]
    return b, a_traiter[:5]
