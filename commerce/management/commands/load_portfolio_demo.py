from django.core.management import call_command
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Carga referencias públicas de ODEPA para explorar la instalación de portafolio."

    def add_arguments(self, parser):
        parser.add_argument("--year", type=int, default=2026)
        parser.add_argument("--region", type=int, choices=range(1, 17), default=13)

    def handle(self, *, year, region, **options):
        call_command("import_odepa", year=year, region=region, stdout=self.stdout, stderr=self.stderr)
