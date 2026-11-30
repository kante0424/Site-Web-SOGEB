from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.core"
    verbose_name = "Éléments communs"

    def ready(self):
        from apps.core.cache import connecter_signaux

        connecter_signaux()
