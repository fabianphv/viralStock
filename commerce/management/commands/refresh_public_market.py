import subprocess
from datetime import date, timedelta
from zipfile import BadZipFile

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from commerce import procurement, procurement_bulk, wholesale
from commerce.models import ProcurementArchive
from commerce.source_log import record


def backfill(current):
    targets = []
    for _ in range(12):
        current = (current - timedelta(days=1)).replace(day=1)
        targets.append(current)
    available = set(ProcurementArchive.objects.filter(month__in=targets, has_local_projection=True)
                    .values_list("kind", "month"))
    for month in targets:
        for kind in ("oc", "lic"):
            if (kind, month) not in available:
                return procurement_bulk.refresh(kind, month)
    return {"added": 0, "detail": "Doce meses de historia masiva disponibles."}


class Command(BaseCommand):
    help = "Actualiza fuentes oficiales de mercado sin cuentas ni servicios de pago."

    def add_arguments(self, parser):
        parser.add_argument("--source", choices=["all", "wholesale", "procurement", "bulk"], default="all")
        parser.add_argument("--month", type=lambda value: date.fromisoformat(value + "-01"))
        parser.add_argument("--batch", type=int, choices=range(1, 31), default=18)

    def handle(self, **options):
        current = timezone.localdate().replace(day=1)
        previous = (current - timedelta(days=1)).replace(day=1)
        month = options["month"] or previous
        tasks = {
            "wholesale": (wholesale.PROVIDER, wholesale.refresh),
            "procurement": (procurement.PROVIDER, lambda: procurement.refresh(
                month=options["month"], batch=options["batch"],
            )),
            "bulk-orders": (procurement_bulk.PROVIDER, lambda: procurement_bulk.refresh("oc", month)),
            "bulk-awards": (procurement_bulk.PROVIDER, lambda: procurement_bulk.refresh("lic", month)),
            "bulk-open": (procurement_bulk.PROVIDER, lambda: procurement_bulk.refresh("lic", current)),
        }
        if options["month"] is None:
            tasks["bulk-backfill"] = (procurement_bulk.PROVIDER, lambda: backfill(current))
        errors = []
        for name, (provider, callback) in tasks.items():
            source = options["source"]
            if not (source == name or name.startswith("bulk-") and source in ("all", "bulk")
                    or source == "all" and name == "wholesale"):
                continue
            try:
                result = record(provider, "actualización", callback)
            except (ValueError, OSError, KeyError, TypeError, ArithmeticError, BadZipFile, subprocess.TimeoutExpired) as error:
                errors.append(provider)
                self.stderr.write(f"{provider}: {error}")
            else:
                self.stdout.write(f"{provider}: {result['added']} nuevas. {result['detail']}")
        if options["source"] == "all":
            try:
                call_command("backup_viralstock", weekly=True, stdout=self.stdout, stderr=self.stderr)
            except CommandError as error:
                errors.append("respaldo")
                self.stderr.write(str(error))
        if errors:
            raise CommandError("Falló la actualización de " + ", ".join(errors))

