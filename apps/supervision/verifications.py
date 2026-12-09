"""Contrôles de l'état de santé du site, affichés dans l'administration (État du site) et par la commande
« python manage.py etat_du_site ».

Chaque contrôle renvoie un statut (ok, attention, critique ou info), un résumé lisible par une personne non
technicienne et, si besoin, un conseil pour corriger. Aucun contrôle ne modifie quoi que ce soit.
"""
import json
import shutil
import time
import urllib.request
from dataclasses import dataclass, field
from datetime import date, timedelta
from importlib import metadata

from django.conf import settings
from django.core.cache import cache
from django.db import connection
from django.utils import timezone

OK, ATTENTION, CRITIQUE, INFO = "ok", "attention", "critique", "info"
GRAVITE = {OK: 0, INFO: 0, ATTENTION: 1, CRITIQUE: 2}

# Fin du support de sécurité des composants principaux (sources : djangoproject.com, wagtail.org)
FIN_SUPPORT = {
    "django": {"5.2": date(2028, 4, 30), "6.0": date(2027, 4, 30)},
    "wagtail": {"7.4": date(2027, 11, 2), "7.0": date(2026, 11, 1)},
}

# Bibliothèques dont on cherche les vulnérabilités connues (dépendances directes et principales indirectes)
BIBLIOTHEQUES_SURVEILLEES = [
    "Django", "wagtail", "django-axes", "wagtail-2fa", "django-otp", "gunicorn", "psycopg", "redis",
    "dj-database-url", "Pillow", "qrcode", "Willow", "django-modelcluster", "django-taggit", "django-treebeard",
    "djangorestframework", "beautifulsoup4", "requests", "urllib3", "certifi", "anyascii", "openpyxl",
    "django-filter", "draftjs-exporter", "laces", "telepath", "sqlparse", "asgiref",
]


# Explication affichée quand on clique sur un contrôle : ce qui est vérifié et pourquoi c'est important
EXPLICATIONS = {
    "Mode débogage": "Vérifie que le site n'affiche jamais le détail technique des erreurs aux visiteurs. Activé en "
                     "production, il révélerait le code, les réglages et les chemins du serveur à un attaquant.",
    "Clé secrète": "La clé secrète signe les sessions et les formulaires. Si elle est faible ou connue, quelqu'un peut "
                   "fabriquer une fausse session et entrer dans l'administration.",
    "HTTPS": "Vérifie que toutes les connexions sont chiffrées et que les cookies ne circulent jamais en clair, pour que "
             "les mots de passe ne puissent pas être interceptés (Wi-Fi public, réseau d'opérateur).",
    "Contrôle de sécurité Django": "Lance le contrôle officiel de Django pour la mise en production : en-têtes de "
                                   "sécurité, cookies, protection contre l'intégration du site dans une autre page…",
    "Double authentification": "Avec la double authentification, un mot de passe volé ne suffit pas : il faut aussi "
                               "le code à 6 chiffres affiché sur le téléphone de la personne.",
    "Comptes": "Recense les administrateurs complets et les comptes qui ne se sont pas connectés depuis 90 jours. Un "
               "compte oublié (personne partie, prestataire) est une porte d'entrée : il faut le désactiver.",
    "Tentatives de connexion": "Compte les mots de passe erronés sur 24 h. Après 5 erreurs, le compte et l'adresse sont "
                               "bloqués une heure. Une forte hausse signale une tentative d'intrusion.",
    "Django et Wagtail": "Django et Wagtail sont les fondations du site. Tant que leur version reçoit des correctifs de "
                         "sécurité (LTS), les failles découvertes sont corrigées par une simple mise à jour.",
    "Vulnérabilités connues": "Compare les versions des bibliothèques installées avec la base publique des failles de "
                              "sécurité (OSV, via pypi.org), deux fois par jour. Une faille listée ici doit être "
                              "corrigée en mettant à jour la bibliothèque concernée.",
    "Connexion": "Mesure si la base de données répond et en combien de temps. Si elle ne répond plus, le site ne peut "
                 "plus afficher ses pages (le cache de Nginx prend alors le relais quelques minutes).",
    "Structure": "Vérifie que la structure de la base correspond au code installé. Après une mise à jour, une "
                 "migration oubliée provoque des erreurs sur certaines pages.",
    "Cache": "Le cache garde en mémoire l'en-tête, le pied de page et les chiffres clés. Sans lui, chaque visite "
             "sollicite davantage la base et le site ralentit lors des pics de fréquentation.",
    "Temps de réponse": "Chaque page qui met plus de 2 secondes à se construire est notée. Des lenteurs répétées "
                        "annoncent souvent une panne : mieux vaut les traiter avant.",
    "Espace disque": "Photos, documents et base de données ont besoin de place. Un disque plein empêche d'ajouter des "
                     "images et peut arrêter la base.",
    "Sauvegardes": "Vérifie l'âge de la dernière sauvegarde (base et médias). Sans sauvegarde récente, une panne de "
                   "disque ou une erreur de manipulation ferait perdre des contenus.",
    "Erreurs du site": "Compte les erreurs serveur non traitées. Le visiteur ne voit qu'une page « Le site rencontre "
                       "un problème » ; le détail technique est dans le journal plus bas, pour le développeur.",
    "Formulaire de contact": "Vérifie qu'une adresse reçoit les messages du formulaire et que l'envoi de courriels "
                             "est configuré, pour qu'aucune demande de client ne se perde.",
    "Contenus": "Signale les pages qui attendent une validation et celles qui n'ont pas de description pour Google "
                "(onglet « Promotion » de la page).",
}


@dataclass
class Controle:
    categorie: str
    nom: str
    statut: str
    resume: str
    conseil: str = ""
    details: list = field(default_factory=list)

    @property
    def explication(self):
        return EXPLICATIONS.get(self.nom, "")

    @property
    def a_traiter(self):
        return self.statut in (ATTENTION, CRITIQUE)


def _production():
    return not settings.DEBUG


# ---------------------------------------------------------------- sécurité
def controle_debug():
    if settings.DEBUG:
        return Controle("Sécurité", "Mode débogage", ATTENTION,
                        "Activé : normal sur un poste de développement, interdit en production.",
                        "En production, utiliser les réglages « sogeb.settings.production ».")
    return Controle("Sécurité", "Mode débogage", OK, "Désactivé : les détails techniques des erreurs restent cachés.")


def controle_cle_secrete():
    cle = settings.SECRET_KEY or ""
    if len(cle) < 40 or cle in {"build", "changeme"} or cle.startswith("django-insecure"):
        return Controle("Sécurité", "Clé secrète", CRITIQUE, "Trop courte ou connue.",
                        "Générer une nouvelle clé (voir .env.example) puis redémarrer le site.")
    return Controle("Sécurité", "Clé secrète", OK, "Longue et propre à ce serveur.")


def controle_https():
    if not _production():
        return Controle("Sécurité", "HTTPS", INFO, "Non exigé sur un poste de développement.")
    manques = [n for n, v in [("redirection HTTPS", settings.SECURE_SSL_REDIRECT),
                              ("cookies de session sécurisés", settings.SESSION_COOKIE_SECURE),
                              ("cookies CSRF sécurisés", settings.CSRF_COOKIE_SECURE),
                              ("HSTS", settings.SECURE_HSTS_SECONDS)] if not v]
    if manques:
        return Controle("Sécurité", "HTTPS", CRITIQUE, "Réglages manquants : " + ", ".join(manques) + ".")
    return Controle("Sécurité", "HTTPS", OK, "Connexions chiffrées imposées, cookies protégés, HSTS actif.")


def controle_django_deploy():
    from django.core.checks import run_checks

    try:
        messages = [m for m in run_checks(include_deployment_checks=True) if not m.is_silenced()]
    except Exception as exc:  # noqa: BLE001
        return Controle("Sécurité", "Contrôle de sécurité Django", ATTENTION, f"Contrôle impossible : {exc}")
    if settings.DEBUG:
        # Sur un poste de développement, les avertissements « production » sont attendus
        messages = [m for m in messages if not m.id.startswith("security.")]
    graves = [m for m in messages if m.level >= 40]
    avertissements = [m for m in messages if 30 <= m.level < 40 and m.id != "security.W021"]  # HSTS preload : facultatif
    details = [f"{m.id} : {m.msg}" for m in graves + avertissements]
    if graves:
        return Controle("Sécurité", "Contrôle de sécurité Django", CRITIQUE, f"{len(graves)} erreur(s).", details=details)
    if avertissements:
        return Controle("Sécurité", "Contrôle de sécurité Django", ATTENTION,
                        f"{len(avertissements)} avertissement(s).", details=details)
    return Controle("Sécurité", "Contrôle de sécurité Django", OK, "Aucun problème détecté.")


def controle_double_authentification():
    from django.contrib.auth import get_user_model
    from django_otp.plugins.otp_totp.models import TOTPDevice

    if not settings.WAGTAIL_2FA_REQUIRED:
        statut = CRITIQUE if _production() else ATTENTION
        return Controle("Sécurité", "Double authentification", statut, "Désactivée.",
                        "Retirer SOGEB_2FA=0 de la configuration.")
    comptes = get_user_model().objects.filter(is_active=True)
    equipes = set(TOTPDevice.objects.filter(confirmed=True).values_list("user_id", flat=True))
    sans = [u.get_username() for u in comptes if u.has_perm("wagtailadmin.access_admin") and u.pk not in equipes]
    if sans:
        return Controle("Sécurité", "Double authentification", INFO,
                        f"Obligatoire. {len(sans)} compte(s) l'activeront à leur prochaine connexion.", details=sans)
    return Controle("Sécurité", "Double authentification", OK, "Obligatoire et activée sur tous les comptes.")


def controle_comptes():
    from django.contrib.auth import get_user_model

    User = get_user_model()
    actifs = User.objects.filter(is_active=True)
    supers = list(actifs.filter(is_superuser=True).values_list("username", flat=True))
    limite = timezone.now() - timedelta(days=90)
    dormants = [u.username for u in actifs.exclude(is_superuser=False, groups=None)
                if (u.last_login or u.date_joined) < limite]
    details = [f"Administrateurs complets : {', '.join(supers) or 'aucun'}"]
    if dormants:
        details.append("Sans connexion depuis plus de 90 jours : " + ", ".join(dormants))
    if len(supers) > 3 or dormants:
        return Controle("Sécurité", "Comptes", ATTENTION,
                        f"{len(supers)} administrateur(s) complet(s), {len(dormants)} compte(s) inutilisé(s).",
                        "Désactiver les comptes qui ne servent plus et limiter les administrateurs complets à 2 ou 3.",
                        details)
    return Controle("Sécurité", "Comptes", OK, f"{actifs.count()} compte(s) actif(s), dont {len(supers)} "
                    "administrateur(s) complet(s).", details=details)


def controle_tentatives_connexion():
    from axes.models import AccessAttempt, AccessFailureLog

    depuis = timezone.now() - timedelta(hours=24)
    echecs = AccessFailureLog.objects.filter(attempt_time__gte=depuis).count()
    bloques = AccessAttempt.objects.filter(failures_since_start__gte=settings.AXES_FAILURE_LIMIT).count()
    resume = f"{echecs} échec(s) de connexion en 24 h, {bloques} blocage(s) en cours."
    if echecs >= 50 or bloques >= 5:
        return Controle("Sécurité", "Tentatives de connexion", ATTENTION, resume,
                        "Possible tentative d'intrusion : vérifier les adresses dans Paramètres › Axes.")
    return Controle("Sécurité", "Tentatives de connexion", OK, resume)


# ---------------------------------------------------------------- mises à jour et vulnérabilités
def controle_versions():
    aujourd_hui = date.today()
    details, statut = [], OK
    for paquet in ("django", "wagtail"):
        version = metadata.version(paquet)
        branche = ".".join(version.split(".")[:2])
        fin = FIN_SUPPORT[paquet].get(branche)
        if fin is None:
            details.append(f"{paquet} {version} : date de fin de support inconnue")
            statut = max(statut, ATTENTION, key=GRAVITE.get)
            continue
        reste = (fin - aujourd_hui).days
        details.append(f"{paquet.capitalize()} {version} : corrections de sécurité jusqu'au {fin:%d/%m/%Y}")
        if reste < 0:
            statut = CRITIQUE
        elif reste < 180:
            statut = max(statut, ATTENTION, key=GRAVITE.get)
    resume = {OK: "Versions suivies (LTS).", ATTENTION: "Fin de support proche : prévoir la montée de version.",
              CRITIQUE: "Version plus suivie : mettre à jour sans attendre."}[statut]
    return Controle("Mises à jour", "Django et Wagtail", statut, resume, details=details)


def _versions_installees():
    versions = {}
    for nom in BIBLIOTHEQUES_SURVEILLEES:
        try:
            versions[nom] = metadata.version(nom)
        except metadata.PackageNotFoundError:
            pass
    return versions


def _vulnerabilites_pypi(nom, version):
    """Vulnérabilités publiées pour cette version, d'après PyPI (qui reprend la base OSV)."""
    url = f"https://pypi.org/pypi/{nom}/{version}/json"
    req = urllib.request.Request(url, headers={"User-Agent": "site-web-sogeb", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=6) as rep:  # noqa: S310 (adresse fixe en https)
        donnees = json.load(rep)
    trouvees, deja_vues = [], set()
    for v in donnees.get("vulnerabilities") or []:
        noms = {v.get("id", "?"), *(v.get("aliases") or [])}
        if v.get("withdrawn") or noms & deja_vues:  # même faille publiée sous plusieurs identifiants
            continue
        deja_vues |= noms
        trouvees.append({"bibliotheque": nom, "version": version, "id": v.get("id", "?"),
                         "corrige_en": ", ".join(v.get("fixed_in") or []) or "pas encore corrigée",
                         "lien": v.get("link") or f"https://osv.dev/vulnerability/{v.get('id', '')}"})
    return trouvees


def rechercher_vulnerabilites(forcer=False):
    """Interroge PyPI pour chaque bibliothèque surveillée ; résultat gardé 12 heures. Renvoie None si hors ligne."""
    from concurrent.futures import ThreadPoolExecutor

    cle = "supervision:vulnerabilites"
    if not forcer and (resultat := cache.get(cle)) is not None:
        return resultat
    versions = _versions_installees()
    trouvees, erreurs = [], 0
    with ThreadPoolExecutor(max_workers=8) as pool:
        futurs = [pool.submit(_vulnerabilites_pypi, n, v) for n, v in versions.items()]
        for futur in futurs:
            try:
                trouvees += futur.result()
            except Exception:  # noqa: BLE001
                erreurs += 1
    if erreurs == len(versions):
        return None
    resultat = {"date": timezone.now().isoformat(), "nombre_verifiees": len(versions) - erreurs,
                "vulnerabilites": trouvees}
    cache.set(cle, resultat, timeout=12 * 3600)
    return resultat


def controle_vulnerabilites(forcer=False):
    if not settings.SUPERVISION_VERIFIER_EN_LIGNE:
        return Controle("Mises à jour", "Vulnérabilités connues", INFO,
                        "Recherche en ligne désactivée sur ce serveur.",
                        "Lancer « pip-audit » régulièrement depuis un poste connecté.")
    resultat = rechercher_vulnerabilites(forcer)
    if resultat is None:
        return Controle("Mises à jour", "Vulnérabilités connues", INFO,
                        "Base des vulnérabilités (PyPI) injoignable pour le moment (pas d'accès Internet ?). "
                        "Nouvel essai plus tard.")
    vulns = resultat["vulnerabilites"]
    if vulns:
        details = [f"{v['bibliotheque']} {v['version']} : {v['id']}, corrigée en {v['corrige_en']} ({v['lien']})"
                   for v in vulns]
        return Controle("Mises à jour", "Vulnérabilités connues", CRITIQUE,
                        f"{len(vulns)} vulnérabilité(s) publiée(s) touchent les versions installées.",
                        "Mettre à jour les bibliothèques citées dans requirements.txt puis redéployer.", details)
    return Controle("Mises à jour", "Vulnérabilités connues", OK,
                    f"Aucune vulnérabilité publiée pour les {resultat['nombre_verifiees']} bibliothèques vérifiées.")


# ---------------------------------------------------------------- base de données
def controle_base():
    try:
        debut = time.monotonic()
        with connection.cursor() as c:
            c.execute("SELECT 1")
        ms = (time.monotonic() - debut) * 1000
    except Exception as exc:  # noqa: BLE001
        return Controle("Base de données", "Connexion", CRITIQUE, f"Base injoignable : {exc}",
                        "Vérifier que le service PostgreSQL tourne (docker compose ps).")
    moteur = "PostgreSQL" if connection.vendor == "postgresql" else "SQLite" if connection.vendor == "sqlite" \
        else connection.vendor
    taille = ""
    try:
        with connection.cursor() as c:
            if connection.vendor == "postgresql":
                c.execute("SELECT pg_database_size(current_database())")
                taille = _octets(c.fetchone()[0])
            elif connection.vendor == "sqlite":
                c.execute("PRAGMA page_count")
                pages = c.fetchone()[0]
                c.execute("PRAGMA page_size")
                taille = _octets(pages * c.fetchone()[0])
    except Exception:  # noqa: BLE001
        pass
    resume = f"{moteur}, réponse en {ms:.0f} ms" + (f", taille {taille}" if taille else "") + "."
    if _production() and connection.vendor == "sqlite":
        return Controle("Base de données", "Connexion", ATTENTION, resume,
                        "En production, utiliser PostgreSQL (DATABASE_URL).")
    if ms > 300:
        return Controle("Base de données", "Connexion", ATTENTION, resume, "Base lente : vérifier la charge du serveur.")
    return Controle("Base de données", "Connexion", OK, resume)


def controle_migrations():
    from django.db.migrations.executor import MigrationExecutor

    try:
        plan = MigrationExecutor(connection).migration_plan(MigrationExecutor(connection).loader.graph.leaf_nodes())
    except Exception as exc:  # noqa: BLE001
        return Controle("Base de données", "Structure", ATTENTION, f"Vérification impossible : {exc}")
    if plan:
        return Controle("Base de données", "Structure", CRITIQUE, f"{len(plan)} mise(s) à jour de structure en attente.",
                        "Lancer « python manage.py migrate ».", [f"{m.app_label}.{m.name}" for m, _ in plan])
    return Controle("Base de données", "Structure", OK, "À jour.")


# ---------------------------------------------------------------- performance et stockage
def controle_cache():
    backend = settings.CACHES["default"]["BACKEND"].rsplit(".", 1)[-1]
    try:
        cache.set("supervision:test", "ok", 10)
        fonctionne = cache.get("supervision:test") == "ok"
    except Exception:  # noqa: BLE001
        fonctionne = False
    if not fonctionne:
        return Controle("Performance", "Cache", CRITIQUE, f"Cache {backend} injoignable : le site ralentit.",
                        "Vérifier le service Redis (docker compose ps).")
    if _production() and "Redis" not in backend:
        return Controle("Performance", "Cache", ATTENTION, "Cache en mémoire locale (non partagé entre processus).",
                        "Renseigner REDIS_URL.")
    return Controle("Performance", "Cache", OK, "Redis opérationnel." if "Redis" in backend else
                    "Cache local opérationnel (poste de développement).")


def controle_lenteurs():
    from apps.supervision.models import Incident

    depuis = timezone.now() - timedelta(hours=24)
    lentes = Incident.objects.filter(categorie="lenteur", resolu=False, derniere__gte=depuis)
    nombre = lentes.count()
    if nombre:
        return Controle("Performance", "Temps de réponse", ATTENTION, f"{nombre} page(s) lente(s) en 24 h.",
                        "Voir le journal ci-dessous. Si cela se répète, signaler à la DSSI.",
                        [f"{i.chemin} ({i.occurrences} fois)" for i in lentes[:10]])
    return Controle("Performance", "Temps de réponse", OK,
                    f"Aucune page au-delà de {settings.SUPERVISION_SEUIL_LENT:g} s sur 24 h.")


def controle_disque():
    dossier = settings.MEDIA_ROOT
    dossier.mkdir(parents=True, exist_ok=True)
    total, utilise, libre = shutil.disk_usage(dossier)
    part = libre / total * 100
    resume = f"{_octets(libre)} libres sur {_octets(total)} ({part:.0f} %)."
    if part < 5:
        return Controle("Stockage", "Espace disque", CRITIQUE, resume, "Libérer de l'espace ou agrandir le disque.")
    if part < 15:
        return Controle("Stockage", "Espace disque", ATTENTION, resume, "Prévoir de libérer de l'espace.")
    return Controle("Stockage", "Espace disque", OK, resume)


def controle_sauvegardes():
    dossier = settings.SUPERVISION_DOSSIER_SAUVEGARDES
    fichiers = [f for f in dossier.glob("**/*") if f.is_file() and not f.name.endswith(".log")] \
        if dossier.exists() else []
    if not fichiers:
        return Controle("Stockage", "Sauvegardes", ATTENTION, "Aucune sauvegarde trouvée sur ce serveur.",
                        "Mettre en place la sauvegarde automatique (scripts/sauvegarde.sh).")
    recent = max(fichiers, key=lambda f: f.stat().st_mtime)
    age = (time.time() - recent.stat().st_mtime) / 3600
    resume = f"Dernière sauvegarde il y a {age:.0f} h ({recent.name})."
    if age > 72:
        return Controle("Stockage", "Sauvegardes", CRITIQUE, resume, "La sauvegarde automatique ne tourne plus.")
    if age > 26:
        return Controle("Stockage", "Sauvegardes", ATTENTION, resume, "La sauvegarde de la nuit a été manquée.")
    return Controle("Stockage", "Sauvegardes", OK, resume)


# ---------------------------------------------------------------- fonctionnement
def controle_erreurs():
    from apps.supervision.models import Incident

    ouvertes = Incident.objects.filter(categorie="erreur", resolu=False)
    nombre = ouvertes.count()
    if nombre:
        recentes = ouvertes.filter(derniere__gte=timezone.now() - timedelta(hours=24)).count()
        return Controle("Fonctionnement", "Erreurs du site", CRITIQUE if recentes else ATTENTION,
                        f"{nombre} erreur(s) non résolue(s), dont {recentes} dans les dernières 24 h.",
                        "Ouvrir le détail ci-dessous et le transmettre au développeur, puis marquer comme résolu.")
    return Controle("Fonctionnement", "Erreurs du site", OK, "Aucune erreur en attente.")


def controle_messagerie():
    from apps.contact.models import ContactPage

    console = settings.EMAIL_BACKEND.endswith("console.EmailBackend")
    page = ContactPage.objects.live().first()
    details = []
    if page and not page.to_address:
        details.append("Aucune adresse destinataire sur la page Contact.")
    if console and _production():
        details.append("Serveur de messagerie non configuré (EMAIL_BACKEND).")
    if details:
        return Controle("Fonctionnement", "Formulaire de contact", ATTENTION,
                        "Les messages des visiteurs risquent de ne pas arriver.", "Compléter la configuration.", details)
    if console:
        return Controle("Fonctionnement", "Formulaire de contact", INFO,
                        "Courriels affichés dans le terminal (poste de développement).")
    return Controle("Fonctionnement", "Formulaire de contact", OK, f"Messages envoyés à {page.to_address}."
                    if page else "Messagerie configurée.")


def controle_contenus():
    from wagtail.models import Page, WorkflowState

    en_attente = WorkflowState.objects.filter(status=WorkflowState.STATUS_IN_PROGRESS).count()
    sans_description = Page.objects.live().filter(depth__gt=1, search_description="").count()
    details = []
    if en_attente:
        details.append(f"{en_attente} page(s) attendent une validation.")
    if sans_description:
        details.append(f"{sans_description} page(s) publiée(s) sans description pour les moteurs de recherche "
                       "(onglet « Promotion »).")
    return Controle("Fonctionnement", "Contenus", INFO if details else OK,
                    " ".join(details) or "Rien en attente.")


CONTROLES = [
    controle_debug, controle_cle_secrete, controle_https, controle_django_deploy, controle_double_authentification,
    controle_comptes, controle_tentatives_connexion, controle_versions, controle_vulnerabilites, controle_base,
    controle_migrations, controle_cache, controle_lenteurs, controle_disque, controle_sauvegardes, controle_erreurs,
    controle_messagerie, controle_contenus,
]


def executer_controles(forcer=False):
    resultats = []
    for fonction in CONTROLES:
        try:
            resultats.append(fonction(forcer) if fonction is controle_vulnerabilites else fonction())
        except Exception as exc:  # noqa: BLE001 — un contrôle en échec ne doit pas masquer les autres
            resultats.append(Controle("Fonctionnement", fonction.__name__.replace("controle_", "").capitalize(),
                                      ATTENTION, f"Contrôle impossible : {exc}"))
    return resultats


def bilan(resultats):
    """Statut global et nombre de contrôles par statut."""
    pire = max((r.statut for r in resultats), key=GRAVITE.get, default=OK)
    if pire == INFO:
        pire = OK
    compte = {s: sum(1 for r in resultats if r.statut == s) for s in (OK, INFO, ATTENTION, CRITIQUE)}
    return {"statut": pire, "compte": compte}


def _octets(n):
    for unite in ("o", "Ko", "Mo", "Go", "To"):
        if n < 1024:
            return f"{n:.0f} {unite}" if unite == "o" else f"{n:.1f} {unite}"
        n /= 1024
    return f"{n:.1f} Po"
