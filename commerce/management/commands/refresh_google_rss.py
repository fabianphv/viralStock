from django.core.management.base import BaseCommand, CommandError

from commerce.source_log import record
from commerce.trends_rss import PROVIDER, refresh


class Command(BaseCommand):
    help = "Actualiza las señales comerciales atribuidas al RSS oficial de Google Trends Chile."

    def handle(self, **options):
        try:
            result = record(PROVIDER, "actualización", refresh)
        except (OSError, ValueError) as error:
            raise CommandError(str(error)) from error
        self.stdout.write(f"Nuevas: {result['added']}. {result['detail']}")

