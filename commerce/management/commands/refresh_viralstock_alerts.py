from django.core.management.base import BaseCommand

from commerce.alerts import refresh_alerts
from commerce.models import WatchSettings


class Command(BaseCommand):
    help = "Actualiza las alertas internas de las cuentas que han configurado el módulo."

    def handle(self, **options):
        count = 0
        for settings in WatchSettings.objects.select_related("user").iterator(chunk_size=200):
            refresh_alerts(settings.user, settings)
            count += 1
        self.stdout.write(self.style.SUCCESS(f"Cuentas revisadas: {count}."))

