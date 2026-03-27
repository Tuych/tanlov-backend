from django.apps import AppConfig


class CommonConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.common"

    def ready(self):
        # Ilova ishga tushganda signallarni o'qib oladi
        import apps.common.signals
