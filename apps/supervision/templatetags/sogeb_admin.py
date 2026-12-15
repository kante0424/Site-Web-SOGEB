from django import template

from apps.supervision.rubriques import rubrique_pour

register = template.Library()


@register.simple_tag(takes_context=True)
def rubrique_admin(context):
    requete = context.get("request")
    return rubrique_pour(requete.path) if requete is not None else None
