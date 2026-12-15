from django.conf import settings
from django.urls import include, path
from wagtail import urls as wagtail_urls
from wagtail.admin import urls as wagtailadmin_urls
from wagtail.contrib.sitemaps.views import sitemap
from wagtail.documents import urls as wagtaildocs_urls

from apps.core.views import robots_txt
from apps.supervision.views import sante

urlpatterns = [
    # Administration à une adresse non standard (cahier des charges, 6.3)
    path("gestion/", include(wagtailadmin_urls)),
    path("documents/", include(wagtaildocs_urls)),
    path("sitemap.xml", sitemap),
    path("robots.txt", robots_txt),
    # Pour l'outil de surveillance de la DSSI : 200 si le site et la base répondent, 503 sinon
    path("sante/", sante),
]

if settings.DEBUG:
    from django.conf.urls.static import static
    from django.contrib.staticfiles.urls import staticfiles_urlpatterns

    urlpatterns += staticfiles_urlpatterns()
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

elif getattr(settings, "TUNNEL", False):
    # Lien public temporaire depuis un poste (LANCER_TUNNEL.bat) : pas de Nginx devant, Django sert lui-même
    # les photos envoyées dans l'administration (les fichiers statiques le sont par « runserver --insecure »).
    from django.views.static import serve
    from django.urls import re_path

    urlpatterns += [re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT})]

# Toutes les autres adresses sont gérées par l'arbre de pages Wagtail
urlpatterns += [path("", include(wagtail_urls))]
