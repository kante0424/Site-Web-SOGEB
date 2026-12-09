"""Administration : tableau de bord d'accueil (raccourcis, état du site), page « État du site », couleurs SOGEB."""
from django.templatetags.static import static
from django.urls import path, reverse
from django.utils.html import format_html
from wagtail import hooks
from wagtail.admin.menu import MenuItem
from wagtail.admin.ui.components import Component

from apps.supervision import views


@hooks.register("register_admin_urls")
def urls_supervision():
    return [
        path("etat-du-site/", views.etat_du_site, name="supervision_etat"),
        path("etat-du-site/incident/<int:pk>/resolu/", views.marquer_resolu, name="supervision_resolu"),
        path("etat-du-site/tout-resoudre/", views.tout_resoudre, name="supervision_tout_resoudre"),
        path("etat-du-site/debloquer/<int:pk>/", views.debloquer, name="supervision_debloquer"),
    ]


class MenuEtatDuSite(MenuItem):
    def is_shown(self, request):
        return views.peut_voir(request.user)


@hooks.register("register_admin_menu_item")
def menu_etat_du_site():
    return MenuEtatDuSite("État du site", reverse("supervision_etat"), icon_name="warning", order=50)


@hooks.register("insert_global_admin_css")
def couleurs_sogeb():
    return format_html('<link rel="stylesheet" href="{}">', static("css/admin-sogeb.css"))


class PanneauRaccourcis(Component):
    """Grandes tuiles pour les actions courantes : publier, ajouter des photos, lire les messages…"""
    name = "sogeb_raccourcis"
    template_name = "supervision/panneau_raccourcis.html"
    order = 10

    def get_context_data(self, parent_context):
        from apps.actualites.models import NewsIndexPage
        from apps.contact.models import ContactPage
        from apps.home.models import HomePage

        request = parent_context["request"]
        user = request.user
        tuiles = []
        actualites = NewsIndexPage.objects.first()
        if actualites and actualites.permissions_for_user(user).can_add_subpage():
            tuiles.append(("Publier une actualité", "Rédiger un article ou un communiqué",
                           reverse("wagtailadmin_pages:add", args=["actualites", "newspage", actualites.pk]), "doc-full"))
        from wagtail.images.permissions import permission_policy as droits_images

        if droits_images.user_has_permission(user, "add"):
            tuiles.append(("Ajouter des photos", "Téléverser une ou plusieurs images",
                           reverse("wagtailimages:add_multiple"), "image"))
        accueil = HomePage.objects.first()
        if accueil and accueil.permissions_for_user(user).can_edit():
            tuiles.append(("Modifier l'accueil", "Textes, bannière, missions",
                           reverse("wagtailadmin_pages:edit", args=[accueil.pk]), "home"))
        tuiles.append(("Toutes les pages", "Parcourir l'arborescence du site", reverse("wagtailadmin_explore_root"),
                       "folder-open-inverse"))
        contact = ContactPage.objects.first()
        if contact and contact.permissions_for_user(user).can_edit():
            tuiles.append(("Messages reçus", "Formulaire de contact du site",
                           reverse("wagtailforms:list_submissions", args=[contact.pk]), "mail"))
        if user.has_perm("core.change_sitesettings"):
            tuiles.append(("Coordonnées", "Téléphone, courriel, réseaux sociaux",
                           reverse("wagtailsettings:edit", args=["core", "sitesettings"]), "cog"))
        if user.has_perm("auth.add_user"):
            tuiles.append(("Comptes et accès", "Créer un accès, changer un rôle", reverse("wagtailusers_users:index"),
                           "user"))
        return {"tuiles": tuiles, "prenom": user.first_name or user.get_username()}


class PanneauEtatDuSite(Component):
    name = "sogeb_etat"
    template_name = "supervision/panneau_etat.html"
    order = 20

    def render_html(self, parent_context=None):
        if not views.peut_voir(parent_context["request"].user):
            return ""
        return super().render_html(parent_context)

    def get_context_data(self, parent_context):
        bilan, a_traiter = views.resume_pour_tableau_de_bord()
        return {"bilan": bilan, "a_traiter": a_traiter, "url": reverse("supervision_etat")}


class PanneauAide(Component):
    name = "sogeb_aide"
    template_name = "supervision/panneau_aide.html"
    order = 400

    def get_context_data(self, parent_context):
        return {"gere_comptes": parent_context["request"].user.has_perm("auth.add_user")}


@hooks.register("construct_homepage_panels")
def panneaux_accueil(request, panels):
    panels[:0] = [PanneauRaccourcis(), PanneauEtatDuSite()]
    panels.append(PanneauAide())



@hooks.register("register_admin_menu_item")
def menu_tableau_de_bord():
    return MenuItem("Tableau de bord", reverse("wagtailadmin_home"), icon_name="home", order=1)


# Libellés plus parlants que ceux de Wagtail, et menu allégé selon le rôle
LIBELLES_MENU = {"snippets": "Chiffres et valeurs", "forms": "Messages reçus", "images": "Photos et images"}


@hooks.register("construct_main_menu")
def menu_simplifie(request, menu_items):
    dssi = views.peut_voir(request.user)
    garder = []
    for item in menu_items:
        if item.name == "help":  # « Nouveautés de Wagtail » : sans intérêt pour les équipes
            continue
        if item.name == "reports" and not dssi:
            continue
        if item.name in LIBELLES_MENU:
            item.label = LIBELLES_MENU[item.name]
        garder.append(item)
    menu_items[:] = garder
