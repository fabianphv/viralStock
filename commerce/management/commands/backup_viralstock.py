import sqlite3
import tempfile
import os
from contextlib import closing
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone


class Command(BaseCommand):
    help = "Crea una copia SQLite verificada, con tres copias semanales rotativas."

    def add_arguments(self, parser):
        parser.add_argument("--weekly", action="store_true")

    def handle(self, *args, **options):
        config = settings.DATABASES["default"]
        if config["ENGINE"] != "django.db.backends.sqlite3":
            raise CommandError("Este comando de respaldo requiere SQLite.")
        source = Path(config["NAME"]).resolve()
        local = os.getenv("LOCALAPPDATA") if os.name == "nt" else None
        default = Path(local) / "ViralStock" / "Respaldos" if local else settings.BASE_DIR / "backups"
        directory = Path(os.getenv("VIRALSTOCK_BACKUP_DIR") or default)
        directory.mkdir(parents=True, exist_ok=True)
        recent = timezone.now().timestamp() - timedelta(days=7).total_seconds()
        if options["weekly"] and any(path.stat().st_mtime >= recent for path in directory.glob("viralstock-*.sqlite3")):
            self.stdout.write("Ya existe una copia de seguridad reciente.")
            return

        number = (timezone.localdate().toordinal() // 7) % 3
        destination = directory / f"viralstock-{number}.sqlite3"
        try:
            with tempfile.TemporaryDirectory(prefix="verify-", dir=directory) as temporary:
                staging = Path(temporary) / "copy.sqlite3"
                with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as original:
                    with closing(sqlite3.connect(staging)) as backup:
                        original.backup(backup, pages=500)
                        if backup.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
                            raise CommandError("El respaldo no pasó la comprobación de integridad.")
                staging.replace(destination)
        except (sqlite3.Error, OSError) as error:
            raise CommandError(f"No pudo completarse la copia: {error}") from error
        self.stdout.write(f"Copia verificada: {destination.name}")

