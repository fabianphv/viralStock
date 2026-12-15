import csv
from http.client import HTTPException
from io import BytesIO, TextIOWrapper
from pathlib import Path
from urllib.request import urlopen

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from marketdata.odepa import RESOURCE_2026, discover_resource, read_prices, store_prices


class Command(BaseCommand):
    help = "Importa referencias semanales de precios al consumidor de ODEPA."

    def add_arguments(self, parser):
        parser.add_argument("--year", type=int, default=timezone.localdate().year)
        parser.add_argument("--region", type=int, choices=range(1, 17))
        parser.add_argument("--csv", type=Path, help="Copia local del CSV oficial de ODEPA de 2026.")
        parser.add_argument("--dry-run", action="store_true", help="Valida e informa sin escribir en la base.")

    def handle(self, *args, year, region, dry_run, **options):
        local_file = options["csv"]
        try:
            if local_file:
                if year != 2026:
                    raise ValueError("Para --csv especifica --year 2026.")
                resource_id = RESOURCE_2026
                with local_file.open(encoding="utf-8-sig", newline="") as stream:
                    prices, coverage, rejected, duplicates = read_prices(stream, year, region)
            else:
                resource_id, url = discover_resource(year)
                with urlopen(url, timeout=90) as response:
                    downloaded = response.read()
                with TextIOWrapper(BytesIO(downloaded), encoding="utf-8-sig", newline="") as stream:
                    prices, coverage, rejected, duplicates = read_prices(stream, year, region)
        except (OSError, HTTPException, ValueError, KeyError, csv.Error) as error:
            raise CommandError(f"No se pudo leer ODEPA: {error}") from error

        for reason, count in rejected.most_common(5):
            self.stderr.write(f"{count} filas inválidas: {reason}")
        if rejected:
            raise CommandError(f"{rejected.total()} filas inválidas. No se escribió en la base.")
        self.stdout.write(f"Observaciones válidas: {len(prices)}. Duplicados idénticos: {duplicates}.")
        for code, count in sorted(coverage.items(), key=lambda item: (item[0] != 6, item[0])):
            self.stdout.write(f"Región {code:02d}: {count}")
        if not coverage.get(6) and region in (None, 6):
            self.stdout.write("El recurso seleccionado no contiene observaciones para O’Higgins (06).")
        if not prices or dry_run:
            return
        created, total = store_prices(prices, year, resource_id)
        self.stdout.write(self.style.SUCCESS(f"Nuevas: {created}. Total del recurso en la base: {total}."))
