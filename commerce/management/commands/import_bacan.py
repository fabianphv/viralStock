from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from commerce.bacan import LIMIT, download_snapshot, import_snapshot
from commerce.source_log import record


class Command(BaseCommand):
    help = "Importa la versión histórica verificada de precios en línea de Bacán."

    def add_arguments(self, parser):
        parser.add_argument("--file", type=Path)
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, **options):
        def run():
            if options["file"]:
                with options["file"].open("rb") as stream:
                    raw = stream.read(LIMIT + 1)
            else:
                raw = download_snapshot()
            result = import_snapshot(raw, dry_run=options["dry_run"])
            result["detail"] = f"Filas validadas: {result['read']}; filas ya presentes: {result['duplicates']}."
            return result

        try:
            result = record("bacan", "validación" if options["dry_run"] else "importación", run)
        except (OSError, ValueError) as error:
            raise CommandError(str(error)) from error
        self.stdout.write(f"Nuevas: {result['added']}. {result['detail']}")

