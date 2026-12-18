from django.conf import settings
from django.core.cache import cache
from django.db import models
from django.http import HttpResponse
from django.template.loader import render_to_string
from modelcluster.fields import ParentalKey
from wagtail.admin.panels import FieldPanel, FieldRowPanel, InlinePanel, MultiFieldPanel
from wagtail.contrib.forms.models import AbstractEmailForm, AbstractFormField
from wagtail.contrib.forms.panels import FormSubmissionsPanel

# Champ piège invisible : un humain le laisse vide, un robot le remplit
CHAMP_PIEGE = "site_web"

# Saisie automatique du navigateur pour les champs usuels (accessibilité, WCAG 1.3.5)
SAISIE_AUTO = {"nom_et_prenom": "name", "organisation": "organization", "courriel": "email", "telephone": "tel"}


def adresse_ip(request):
    """Adresse réelle du visiteur : transmise par Nginx (X-Real-IP) ou par le tunnel, sinon REMOTE_ADDR."""
    for entete in getattr(settings, "AXES_IPWARE_META_PRECEDENCE_ORDER", ["REMOTE_ADDR"]):
        valeur = request.META.get(entete, "").split(",")[0].strip()
        if valeur:
            return valeur
    return request.META.get("REMOTE_ADDR", "")


def trop_d_envois(request):
    """Vrai si cette adresse IP a déjà envoyé le nombre maximal de messages dans la fenêtre de temps."""
    cle = f"contact:envois:{adresse_ip(request)}"
    fenetre = settings.CONTACT_FENETRE_SECONDES
    cache.add(cle, 0, timeout=fenetre)
    try:
        envois = cache.incr(cle)
    except ValueError:
        cache.set(cle, 1, timeout=fenetre)
        envois = 1
    return envois > settings.CONTACT_LIMITE_ENVOIS


class FormField(AbstractFormField):
    page = ParentalKey("ContactPage", on_delete=models.CASCADE, related_name="form_fields")


class ContactPage(AbstractEmailForm):
    introduction = models.TextField(max_length=500, blank=True)
    texte_confirmation = models.TextField(default="Merci, votre message a bien été transmis. Nous vous répondrons dans les meilleurs délais.")

    content_panels = AbstractEmailForm.content_panels + [
        FormSubmissionsPanel(),
        FieldPanel("introduction"),
        InlinePanel("form_fields", label="Champs du formulaire"),
        FieldPanel("texte_confirmation"),
        MultiFieldPanel([
            FieldRowPanel([FieldPanel("from_address", classname="col6"), FieldPanel("to_address", classname="col6")]),
            FieldPanel("subject"),
        ], heading="Envoi par courriel"),
    ]
    landing_page_template = "contact/contact_page_confirmation.html"
    subpage_types = []
    max_count = 1

    class Meta:
        verbose_name = "Page contact"

    def get_form(self, *args, **kwargs):
        """Formulaire avec les attributs d'accessibilité : champ obligatoire, saisie automatique,
        et, après un envoi incomplet, lien entre chaque champ en erreur et son message."""
        form = super().get_form(*args, **kwargs)
        erreurs = form.errors if form.is_bound else {}
        for nom, champ in form.fields.items():
            attrs = champ.widget.attrs
            if champ.required:
                attrs["aria-required"] = "true"
            if nom in SAISIE_AUTO:
                attrs["autocomplete"] = SAISIE_AUTO[nom]
            if nom in erreurs:
                attrs["aria-invalid"] = "true"
                attrs["aria-describedby"] = f"erreur-{nom}"
        return form

    def serve(self, request, *args, **kwargs):
        if request.method == "POST" and request.POST.get(CHAMP_PIEGE):
            # Robot détecté : on affiche la confirmation sans rien enregistrer ni envoyer
            return self.render_landing_page(request, None, *args, **kwargs)
        if request.method == "POST" and trop_d_envois(request):
            contenu = render_to_string("contact/trop_de_messages.html", {"page": self}, request=request)
            return HttpResponse(contenu, status=429)
        return super().serve(request, *args, **kwargs)
