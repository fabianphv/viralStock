import csv
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from commerce.models import CommercialSource, TrendObservation, TrendSeries


class Command(BaseCommand):
    help = "Carga semanas normalizadas de una serie autorizada. No descarga datos externos."

    def add_arguments(self, parser):
        parser.add_argument("--series", type=int, required=True)
        parser.add_argument("--file", type=Path, required=True)
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, **options):
        try:
            series = TrendSeries.objects.select_related("source").get(pk=options["series"])
        except TrendSeries.DoesNotExist as error:
            raise CommandError("La serie debe estar registrada por un administrador.") from error
        if not series.source.usable:
            raise CommandError("La fuente carece de autorización documentada vigente.")

        observations = {}
        try:
            with options["file"].open(encoding="utf-8-sig", newline="") as stream:
                rows = csv.DictReader(stream, strict=True)
                if rows.fieldnames != ["week_end", "value", "active_listings"]:
                    raise ValueError("Columnas esperadas: week_end,value,active_listings")
                for row in rows:
                    if None in row or None in row.values():
                        raise ValueError(f"Cantidad de columnas inválida en la línea {rows.line_num}.")
                    week = date.fromisoformat(row["week_end"])
                    if week in observations:
                        raise ValueError(f"Semana duplicada: {week}.")
                    observation = TrendObservation(
                        series=series, week_end=week, value=Decimal(row["value"]),
                        active_listings=int(row["active_listings"]) if row["active_listings"] else None,
                    )
                    observation.full_clean(validate_unique=False, validate_constraints=False)
                    observations[week] = observation
        except (OSError, ValueError, InvalidOperation, ValidationError, csv.Error) as error:
            raise CommandError(f"CSV rechazado: {error}") from error

        if not options["dry_run"] and observations:
            with transaction.atomic():
                source = CommercialSource.objects.select_for_update().get(pk=series.source_id)
                if not source.usable:
                    raise CommandError("Los permisos dejaron de estar vigentes durante la validación.")
                TrendObservation.objects.bulk_create(
                    observations.values(), batch_size=200, update_conflicts=True,
                    update_fields=["value", "active_listings"], unique_fields=["series", "week_end"],
                )
        self.stdout.write(f"Semanas validadas: {len(observations)}. Solo validación: {options['dry_run']}.")

