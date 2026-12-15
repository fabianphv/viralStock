from datetime import date
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from commerce.procurement_bulk import PROVIDER, refresh
from commerce.source_log import record


class Command(BaseCommand):
    help = "Importa un archivo masivo oficial sin persistir sus líneas individuales."

    def add_arguments(self, parser):
        parser.add_argument("kind", choices=["oc", "lic"])
        parser.add_argument("month", type=lambda value: date.fromisoformat(value + "-01"))
        parser.add_argument("--file", type=Path)

    def handle(self, **options):
        try:
            outcome = record(PROVIDER, "archivo mensual", lambda: refresh(
                options["kind"], options["month"], local=options["file"], force=True,
            ))
        except (ValueError, OSError) as error:
            raise CommandError(str(error)) from error
        self.stdout.write(outcome["detail"])

