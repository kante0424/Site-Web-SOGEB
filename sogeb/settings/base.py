"""Réglages communs à tous les environnements (développement, recette, production)."""
import os
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent.parent

INSTALLED_APPS = [
    # Applications du site SOGEB
    "apps.core",
    "apps.home",
    "apps.pages",
    "apps.services",
    "apps.actualites",
    "apps.medias",
    "apps.contact",
    "apps.supervision",
    # Wagtail
    "wagtail.contrib.forms",
    "wagtail.contrib.redirects",
    "wagtail.contrib.settings",
    "wagtail.contrib.sitemaps",
    "wagtail.embeds",
    "wagtail.sites",
    "wagtail.users",
    "wagtail.snippets",
    "wagtail.documents",
    "wagtail.images",
    "wagtail.search",
    "wagtail.admin",
    "wagtail",
    "modelcluster",
    "taggit",
    # Sécurité : blocage après échecs de connexion, double authentification de l'administration
    "axes",
    "wagtail_2fa",
    "django_otp",
    "django_otp.plugins.otp_totp",
    # Django
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sitemaps",
]

MIDDLEWARE = [
    # Repère les pages lentes et les note dans le tableau de bord « État du site »
    "apps.supervision.middleware.MesureDureeMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "apps.supervision.middleware.DoubleAuthentificationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "wagtail.contrib.redirects.middleware.RedirectMiddleware",
    "axes.middleware.AxesMiddleware",
]

AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",
    "django.contrib.auth.backends.ModelBackend",
]

ROOT_URLCONF = "sogeb.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "wagtail.contrib.settings.context_processors.settings",
            ],
        },
    },
]

WSGI_APPLICATION = "sogeb.wsgi.application"

# Base de données : PostgreSQL via DATABASE_URL ; SQLite par défaut pour le développement.
# Connexions réutilisées (et vérifiées avant usage) pour tenir la charge sans en ouvrir une à chaque visite.
DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}", conn_max_age=600, conn_health_checks=True
    )
}
if DATABASES["default"]["ENGINE"] == "django.db.backends.sqlite3":
    # SQLite (poste de développement, lien de démonstration) : plusieurs personnes peuvent lire et écrire en même
    # temps sans erreur « database is locked » (journal WAL, attente jusqu'à 20 s, écritures sérialisées).
    DATABASES["default"]["OPTIONS"] = {
        "timeout": 20,
        "transaction_mode": "IMMEDIATE",
        "init_command": "PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;",
    }

# Cache : Redis en production (partagé entre tous les processus Gunicorn), mémoire locale sinon.
# Il garde l'en-tête, le pied de page, les chiffres clés et les images redimensionnées, et sert aussi aux sessions.
REDIS_URL = os.environ.get("REDIS_URL", "")
if REDIS_URL:
    CACHES = {
        "default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": REDIS_URL,
                    "KEY_PREFIX": "sogeb", "TIMEOUT": 600},
        "renditions": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": REDIS_URL,
                       "KEY_PREFIX": "sogeb-img", "TIMEOUT": 86400},
    }
    SESSION_ENGINE = "django.contrib.sessions.backends.cached_db"
else:
    CACHES = {
        "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "sogeb", "TIMEOUT": 600},
        "renditions": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "sogeb-img"},
    }

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "fr"
TIME_ZONE = "Africa/Conakry"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(os.environ.get("MEDIA_ROOT", BASE_DIR / "media"))

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Wagtail
WAGTAIL_SITE_NAME = "SOGEB"
WAGTAILADMIN_BASE_URL = os.environ.get("WAGTAILADMIN_BASE_URL", "http://localhost:8000")
WAGTAIL_I18N_ENABLED = False  # version anglaise prévue en phase 2
WAGTAIL_ENABLE_UPDATE_CHECK = False  # l'administration ne contacte pas de serveur extérieur
WAGTAIL_GRAVATAR_PROVIDER_URL = None  # pas d'avatar Gravatar : aucune adresse électronique envoyée à l'extérieur
WAGTAILSEARCH_BACKENDS = {"default": {"BACKEND": "wagtail.search.backends.database"}}
WAGTAILIMAGES_EXTENSIONS = ["jpg", "jpeg", "png", "webp"]  # pas de SVG ni de GIF
WAGTAILIMAGES_MAX_UPLOAD_SIZE = 10 * 1024 * 1024
WAGTAILDOCS_EXTENSIONS = ["pdf", "docx", "xlsx", "pptx"]
WAGTAILDOCS_SERVE_METHOD = "redirect"
WAGTAILIMAGES_JPEG_QUALITY = 80
WAGTAILIMAGES_WEBP_QUALITY = 78
DATA_UPLOAD_MAX_MEMORY_SIZE = 12 * 1024 * 1024
FILE_UPLOAD_PERMISSIONS = 0o644

# Blocage temporaire après 5 échecs de connexion (1 heure)
AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = 1
AXES_RESET_ON_SUCCESS = True
AXES_LOCKOUT_PARAMETERS = ["username", "ip_address"]

# Double authentification : obligatoire pour tous les comptes de l'administration (désactivable sur un poste de
# développement uniquement, avec SOGEB_2FA=0). Chaque personne enregistre son téléphone à la première connexion.
WAGTAIL_2FA_REQUIRED = os.environ.get("SOGEB_2FA", "1") != "0"
WAGTAIL_2FA_OTP_TOTP_NAME = "SOGEB – Administration"

# Tableau de bord « État du site »
# Une page est signalée comme lente au-delà de ce délai (en secondes)
SUPERVISION_SEUIL_LENT = float(os.environ.get("SUPERVISION_SEUIL_LENT", "2"))
# Dossier où scripts/sauvegarde.sh dépose les sauvegardes (pour vérifier leur fraîcheur)
SUPERVISION_DOSSIER_SAUVEGARDES = Path(os.environ.get("SUPERVISION_DOSSIER_SAUVEGARDES", BASE_DIR / "backups"))
# Recherche des vulnérabilités connues des bibliothèques (données OSV publiées par pypi.org), deux fois par jour.
# Seuls les noms et numéros de version des bibliothèques sont envoyés. Mettre 0 si le serveur n'a pas accès à Internet.
SUPERVISION_VERIFIER_EN_LIGNE = os.environ.get("SUPERVISION_VERIFIER_EN_LIGNE", "1") != "0"

# Formulaire de contact : au plus 5 messages par adresse IP toutes les 10 minutes (anti-abus)
CONTACT_LIMITE_ENVOIS = 5
CONTACT_FENETRE_SECONDES = 600

# Sessions : déconnexion après 8 heures, cookies inaccessibles au JavaScript
SESSION_COOKIE_AGE = 8 * 60 * 60
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"

# Courriel (formulaire de contact, notifications de validation)
EMAIL_BACKEND = os.environ.get("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = os.environ.get("EMAIL_HOST", "")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "true").lower() == "true"
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "site-web@localhost")
WAGTAILADMIN_NOTIFICATION_FROM_EMAIL = DEFAULT_FROM_EMAIL

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {
        "console": {"class": "logging.StreamHandler"},
        # Journal des incidents, consultable dans l'administration (État du site)
        "journal": {"class": "apps.supervision.journal.JournalIncidents", "level": "WARNING"},
    },
    "root": {"handlers": ["console"], "level": "WARNING"},
    # Erreurs serveur, tentatives suspectes (hôte non autorisé, jeton CSRF invalide…) et blocages de connexion :
    # toujours journalisés, et repris dans le tableau de bord « État du site »
    "loggers": {
        "django.request": {"handlers": ["console", "journal"], "level": "WARNING", "propagate": False},
        "django.security": {"handlers": ["console", "journal"], "level": "WARNING", "propagate": False},
        "axes": {"handlers": ["console", "journal"], "level": "WARNING", "propagate": False},
    },
}
