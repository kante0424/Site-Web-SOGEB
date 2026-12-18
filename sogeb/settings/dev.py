"""Poste de développement : mode débogage, SQLite, courriels affichés dans le terminal.

Avec SOGEB_TUNNEL=1 (posé par LANCER_TUNNEL.bat), le site est servi pour un lien public temporaire
https://….trycloudflare.com : le mode débogage est coupé pour ne pas afficher le détail des erreurs
à l'extérieur, et seules les adresses du tunnel sont acceptées en plus du poste local.
"""
import os

from .base import *  # noqa: F401,F403

TUNNEL = os.environ.get("SOGEB_TUNNEL") == "1"

DEBUG = not TUNNEL

# La double authentification reste active sur le poste (le lien tunnel expose l'administration).
# Pour la couper le temps d'un essai local : définir SOGEB_2FA=0 avant de lancer le site.


def _cle_secrete_locale():
    """Clé propre à ce poste, créée au premier lancement dans un fichier non versionné.

    Le dépôt GitHub est public : une clé écrite dans le code permettrait de fabriquer de faux cookies de session et
    d'entrer dans l'administration dès que le site est exposé par le tunnel."""
    import secrets
    from pathlib import Path

    if os.environ.get("DJANGO_SECRET_KEY"):
        return os.environ["DJANGO_SECRET_KEY"]
    fichier = Path(__file__).resolve().parent.parent.parent / ".cle_secrete_locale"
    if not fichier.exists():
        fichier.write_text(secrets.token_urlsafe(50), encoding="utf-8")
    return fichier.read_text(encoding="utf-8").strip()


SECRET_KEY = _cle_secrete_locale()
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]"]

if TUNNEL:
    # Services de lien public sans compte : Cloudflare (trycloudflare.com) ou, en secours, localhost.run (lhr.life), serveo ou pinggy
    ALLOWED_HOSTS += [".trycloudflare.com", ".lhr.life", ".serveousercontent.com", ".pinggy.link", ".pinggy.net", ".pinggy-free.link"]
    CSRF_TRUSTED_ORIGINS = ["https://*.trycloudflare.com", "https://*.lhr.life", "https://*.serveousercontent.com", "https://*.pinggy.link", "https://*.pinggy.net", "https://*.pinggy-free.link"]
    # Le tunnel arrive en HTTP sur le poste mais le visiteur est en HTTPS.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    # Toutes les requêtes du tunnel viennent de 127.0.0.1 : on lit la vraie adresse du visiteur
    # pour que le blocage après 5 échecs de connexion ne bloque pas tout le monde.
    AXES_IPWARE_META_PRECEDENCE_ORDER = ["HTTP_CF_CONNECTING_IP", "REMOTE_ADDR"]
